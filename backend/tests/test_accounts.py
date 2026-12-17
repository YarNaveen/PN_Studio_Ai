"""Phase 8: accounts, login tokens, ownership, credits (reserve/spend/release), mock purchase."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlmodel import Session

from pn_studio.core.config import Settings
from pn_studio.db.models import User
from pn_studio.db.session import init_db, make_engine
from pn_studio.main import create_app
from pn_studio.services import credits
from pn_studio.services.auth import hash_password, verify_password
from tests.test_api import KEY, make_settings, mock_worker, needs_ffmpeg, upload

H = {"X-API-Key": KEY}


@pytest.fixture()
def env(tmp_path: Path) -> Iterator[tuple[TestClient, Settings, Engine]]:
    s = make_settings(tmp_path)
    s.raw["auth"]["require_login"] = True
    db = make_engine(s.database_url)
    init_db(db)
    with TestClient(create_app(s, db)) as client:
        yield client, s, db


def account(client: TestClient, email: str = "asha@example.com") -> dict[str, str]:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct horse 1", "name": "Asha"},
        headers=H,
    )
    assert r.status_code == 201, r.text
    return {**H, "Authorization": f"Bearer {r.json()['token']}"}


def test_password_hash_roundtrip() -> None:
    h = hash_password("s3cret-pass")
    assert h.startswith("scrypt$") and "s3cret" not in h
    assert verify_password("s3cret-pass", h)
    assert not verify_password("wrong", h)
    assert not verify_password("x", None)


def test_register_login_me(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, _ = env
    auth = account(client)
    me = client.get("/api/v1/auth/me", headers=auth).json()
    assert me["logged_in"] and me["credits"] == s.raw["credits"]["signup_bonus"]
    # duplicate (case-insensitive), weak password, bad email
    dup = {"email": "ASHA@example.com", "password": "another pass 2"}
    assert client.post("/api/v1/auth/register", json=dup, headers=H).status_code == 409
    weak = {"email": "b@example.com", "password": "short"}
    assert client.post("/api/v1/auth/register", json=weak, headers=H).status_code == 422
    bad = {"email": "not-an-email", "password": "long enough 1"}
    assert client.post("/api/v1/auth/register", json=bad, headers=H).status_code == 422
    ok = {"email": "asha@example.com", "password": "correct horse 1"}
    assert client.post("/api/v1/auth/login", json=ok, headers=H).status_code == 200
    wrong = {"email": "asha@example.com", "password": "nope nope 1"}
    r = client.post("/api/v1/auth/login", json=wrong, headers=H)
    assert r.status_code == 401 and "not right" in r.json()["detail"]


def test_login_required_and_bad_token(env: tuple[TestClient, Settings, Engine]) -> None:
    client, _, _ = env
    assert client.get("/api/v1/jobs", headers=H).status_code == 401
    bad = {**H, "Authorization": "Bearer abc.def.ghi"}
    assert client.get("/api/v1/jobs", headers=bad).status_code == 401


def test_jobs_are_private(env: tuple[TestClient, Settings, Engine]) -> None:
    client, _, _ = env
    asha, ravi = account(client), account(client, "ravi@example.com")
    job_id = upload(client, headers=asha).json()["id"]
    assert client.get(f"/api/v1/jobs/{job_id}", headers=asha).status_code == 200
    assert client.get(f"/api/v1/jobs/{job_id}", headers=ravi).status_code == 404
    assert client.post(f"/api/v1/jobs/{job_id}/cancel", headers=ravi).status_code == 404
    assert client.get("/api/v1/jobs", headers=ravi).json()["total"] == 0
    assert client.get("/api/v1/admin/stats", headers=ravi).status_code == 403


def test_daily_limit(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, _ = env
    s.raw["credits"]["free_jobs_per_day"] = 1
    auth = account(client)
    assert upload(client, headers=auth).status_code == 201
    r = upload(client, headers=auth)
    assert r.status_code == 409 and "tomorrow" in r.json()["detail"]


def test_mock_purchase_and_prod_refusal(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, _ = env
    auth = account(client)
    me = client.post("/api/v1/credits/buy", json={"pack": "small"}, headers=auth).json()
    assert me["credits"] == 20 + 50
    assert (
        client.post("/api/v1/credits/buy", json={"pack": "huge"}, headers=auth).status_code == 422
    )
    s.secrets.pn_env = "prod"
    assert (
        client.post("/api/v1/credits/buy", json={"pack": "small"}, headers=auth).status_code == 409
    )
    assert client.get("/api/v1/credits/packs", headers=auth).json()["mock"] is False


def _ready_job(client: TestClient, s: Settings, db: Engine, auth: dict[str, str]) -> str:
    job_id = upload(client, n=2, aspect="1:1", headers=auth).json()["id"]
    assert mock_worker(s, db).run_once()
    return str(job_id)


@needs_ffmpeg
def test_paid_film_spends_credits(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, db = env
    s.raw["pipeline"]["max_ai_clips_per_video"] = 1
    auth = account(client)
    job_id = _ready_job(client, s, db, auth)
    r = client.post(f"/api/v1/jobs/{job_id}/choose", json={"option": "A"}, headers=auth)
    assert r.status_code == 200 and r.json()["paid"] is True
    assert client.get("/api/v1/auth/me", headers=auth).json()["credits"] == 10  # 20 - 10 held
    assert mock_worker(s, db).run_once()
    job = client.get(f"/api/v1/jobs/{job_id}", headers=auth).json()
    assert job["status"] == "done" and job["final"]["ai_clips"] == 1
    assert client.get("/api/v1/auth/me", headers=auth).json()["credits"] == 10  # spent


@needs_ffmpeg
def test_credits_come_back_when_ai_not_possible(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, db = env
    auth = account(client)
    job_id = _ready_job(client, s, db, auth)
    client.post(f"/api/v1/jobs/{job_id}/choose", json={"option": "B"}, headers=auth)
    assert mock_worker(s, db, fail_times=99).run_once()  # every AI attempt fails
    job = client.get(f"/api/v1/jobs/{job_id}", headers=auth).json()
    assert job["status"] == "done" and job["final"]["ai_clips"] == 0
    assert client.get("/api/v1/auth/me", headers=auth).json()["credits"] == 20  # released


@needs_ffmpeg
def test_free_film_and_not_enough_credits(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, db = env
    s.raw["credits"]["final_ai_cost"] = 500
    auth = account(client)
    job_id = _ready_job(client, s, db, auth)
    r = client.post(f"/api/v1/jobs/{job_id}/choose", json={"option": "A"}, headers=auth)
    assert r.status_code == 409 and "credits" in r.json()["detail"]
    body: dict[str, Any] = {"option": "A", "use_credits": False}
    r = client.post(f"/api/v1/jobs/{job_id}/choose", json=body, headers=auth)
    assert r.json()["paid"] is False
    assert mock_worker(s, db).run_once()
    job = client.get(f"/api/v1/jobs/{job_id}", headers=auth).json()
    assert job["status"] == "done" and job["final"]["ai_clips"] == 0  # free = no AI


def test_cancel_queued_final_releases(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, db = env
    auth = account(client)
    with Session(db) as session:  # fake a job waiting for its final, 10 credits held
        from pn_studio.db.models import Job, JobStatus

        user_id = client.get("/api/v1/auth/me", headers=auth).json()["id"]
        job = Job(occasion="eid", user_id=user_id, status=JobStatus.AWAITING_CHOICE)
        session.add(job)
        session.commit()
        credits.reserve(session, s, job)
        job.status = JobStatus.QUEUED_FINAL
        session.add(job)
        session.commit()
        job_id = job.id
        assert credits.balance(session, user_id) == 10
    assert client.post(f"/api/v1/jobs/{job_id}/cancel", headers=auth).status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth).json()["credits"] == 20


def test_admin_user_sees_stats(env: tuple[TestClient, Settings, Engine]) -> None:
    client, _, db = env
    auth = account(client)
    with Session(db) as session:
        user = session.get(User, client.get("/api/v1/auth/me", headers=auth).json()["id"])
        assert user is not None
        user.is_admin = True
        session.add(user)
        session.commit()
    stats = client.get("/api/v1/admin/stats", headers=auth).json()
    assert stats["users_total"] == 1 and stats["credits_by_reason"]["bonus"] == 20
