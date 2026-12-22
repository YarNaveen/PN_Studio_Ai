"""API + queue + worker tests. Throwaway SQLite DB and data folder; mock AI engine; no GPU."""

from __future__ import annotations

import io
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.engine import Engine
from sqlmodel import Session

from pn_studio.core.config import Secrets, Settings, load_settings
from pn_studio.core.tools import find_tool
from pn_studio.db.models import Job, JobStatus
from pn_studio.db.session import init_db, make_engine
from pn_studio.engines.mock_engine import MockVideoEngine
from pn_studio.main import create_app
from pn_studio.safety.face_check import FaceCheckResult
from pn_studio.services.cleanup import cleanup_old_jobs
from pn_studio.services.storage import Storage
from pn_studio.services.uploads import save_photo
from pn_studio.worker import Engines, Worker

KEY = "test-key-123"
H = {"X-API-Key": KEY}
needs_ffmpeg = pytest.mark.skipif(find_tool("ffmpeg") is None, reason="ffmpeg not installed")


class PassingFaceChecker:
    available = True
    has_face = True

    def photo_has_face(self, photo: Path) -> bool:
        return self.has_face

    def check(self, photo: Path, clip: Path, samples: int = 5) -> FaceCheckResult:
        return FaceCheckResult(True, 0.8, samples)


def make_settings(tmp: Path, **secrets: Any) -> Settings:
    s = load_settings(secrets=Secrets(database_url="", pn_api_key=KEY, **secrets))
    for key in ("data", "uploads", "previews", "outputs", "temp", "logs", "db"):
        rel = s.raw["paths"][key].removeprefix("data").lstrip("/")
        s.raw["paths"][key] = str(tmp / "data" / rel)
    s.raw["database"]["sqlite_file"] = str(tmp / "data" / "db" / "test.db")
    return s


@pytest.fixture()
def env(tmp_path: Path) -> Iterator[tuple[TestClient, Settings, Engine]]:
    s = make_settings(tmp_path)
    db = make_engine(s.database_url)
    init_db(db)
    with TestClient(create_app(s, db)) as client:
        yield client, s, db


def jpeg(color: tuple[int, int, int] = (200, 120, 90), size: tuple[int, int] = (640, 480)) -> bytes:
    """A small photo with a fake GPS EXIF block."""
    im = Image.new("RGB", size, color)
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (12.0, 58.0, 0.0)}  # GPSInfo
    exif[0x010F] = "PhoneMaker"
    buf = io.BytesIO()
    im.save(buf, "JPEG", exif=exif.tobytes())
    return buf.getvalue()


def upload(
    client: TestClient, n: int = 2, headers: dict[str, str] | None = None, **form: Any
) -> Any:
    files = [("photos", (f"p{i}.jpg", jpeg((40 * i, 100, 150)), "image/jpeg")) for i in range(n)]
    data = {"occasion": "birthday", "consent": "true", "names": "Asha", "duration": "15"}
    data.update({k: str(v) for k, v in form.items()})
    return client.post("/api/v1/jobs", files=files, data=data, headers=headers or H)


def mock_worker(s: Settings, db: Engine, **mock: int) -> Worker:
    from pn_studio.engines.talking import MockTalkingEngine
    from tests.test_pipeline import SineTTS

    engines = Engines(
        video=lambda _s, _a: MockVideoEngine(**mock),
        face_checker=lambda _s: PassingFaceChecker(),  # type: ignore[arg-type,return-value]
        tts=lambda _s: SineTTS(),  # type: ignore[arg-type,return-value]
        talking=lambda _s: MockTalkingEngine(),
    )
    return Worker(s, db, engines)


# ---------------- uploads ----------------
def test_save_photo_strips_gps_and_rotates(tmp_path: Path) -> None:
    im = Image.new("RGB", (600, 300), (10, 20, 30))
    exif = Image.Exif()
    exif[0x0112] = 6  # orientation: rotate 90°
    exif[0x8825] = {1: "N"}
    buf = io.BytesIO()
    im.save(buf, "JPEG", exif=exif.tobytes())
    saved = save_photo(buf.getvalue(), "x.jpg", tmp_path / "out.jpg")
    assert (saved.width, saved.height) == (300, 600)  # turned upright
    with Image.open(saved.path) as out:
        assert len(out.getexif()) == 0  # no GPS, no camera data


@pytest.mark.parametrize(
    "data,msg",
    [(b"not an image", "not a photo"), (b"", "empty"), (b"GIF89a" + b"\0" * 50, "not a photo")],
)
def test_save_photo_rejects_bad_files(tmp_path: Path, data: bytes, msg: str) -> None:
    from pn_studio.core.errors import ValidationError

    with pytest.raises(ValidationError, match=msg):
        save_photo(data, "bad.jpg", tmp_path / "o.jpg")


def test_save_photo_rejects_tiny_and_huge(tmp_path: Path) -> None:
    from pn_studio.core.errors import ValidationError

    with pytest.raises(ValidationError, match="too small"):
        save_photo(jpeg(size=(100, 100)), "t.jpg", tmp_path / "o.jpg")
    with pytest.raises(ValidationError, match="bigger than"):
        save_photo(jpeg(), "big.jpg", tmp_path / "o.jpg", max_mb=0.001)


# ---------------- auth + validation ----------------
def test_api_key_required(env: tuple[TestClient, Settings, Engine]) -> None:
    client, _, _ = env
    assert client.get("/api/v1/templates").status_code == 401
    assert client.get("/api/v1/templates", headers={"X-API-Key": "wrong"}).status_code == 401
    r = client.get("/api/v1/templates", headers=H)
    assert r.status_code == 200
    body = r.json()
    assert len(body["occasions"]) == 11 and body["durations"] == [15, 30, 60, 90]
    assert client.get("/api/v1/health").status_code == 200  # health stays open


def test_prod_without_key_refuses(tmp_path: Path) -> None:
    s = make_settings(tmp_path)
    s.secrets.pn_api_key = ""
    s.secrets.pn_env = "prod"
    db = make_engine(s.database_url)
    client = TestClient(create_app(s, db))
    assert client.get("/api/v1/templates").status_code == 503


def test_create_job_validation(env: tuple[TestClient, Settings, Engine]) -> None:
    client, _, _ = env
    assert upload(client, n=1).status_code == 422  # too few photos
    assert upload(client, consent="false").status_code == 422
    r = upload(client, occasion="halloween")
    assert r.status_code == 422 and "occasion" in r.json()["detail"]
    assert upload(client, duration=17).status_code == 422
    assert upload(client, title_text="x" * 500).status_code == 422


def test_create_job_queues_preview(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, _ = env
    r = upload(client, n=3, title_text="Happy 60th!\nPapa")
    assert r.status_code == 201
    job = r.json()
    assert job["status"] == "queued_preview" and job["preview_round"] == 1
    assert job["photo_count"] == 3 and job["queue_position"] == 1
    assert job["title_text"] == "Happy 60th! Papa"  # newline removed
    photos = list((Path(s.raw["paths"]["uploads"]) / job["id"]).glob("*.jpg"))
    assert len(photos) == 3
    assert client.get("/api/v1/health").json()["queue_length"] == 1
    assert client.get("/api/v1/jobs", headers=H).json()["total"] == 1
    assert client.get("/api/v1/jobs/nope", headers=H).status_code == 404


def test_choose_before_previews_is_conflict(env: tuple[TestClient, Settings, Engine]) -> None:
    client, _, _ = env
    job_id = upload(client).json()["id"]
    r = client.post(f"/api/v1/jobs/{job_id}/choose", json={"option": "A"}, headers=H)
    assert r.status_code == 409
    assert (
        client.post(f"/api/v1/jobs/{job_id}/choose", json={"option": "C"}, headers=H).status_code
        == 422
    )


# ---------------- files ----------------
def test_file_links_are_signed_and_safe(tmp_path: Path) -> None:
    s = make_settings(tmp_path)
    st = Storage(s)
    f = st.job_dir("previews", "job1") / "a.mp4"
    f.write_bytes(b"x")
    url = st.url("previews/job1/a.mp4", "/api/v1")
    assert url and "sig=" in url
    db = make_engine(s.database_url)
    client = TestClient(create_app(s, db))
    assert client.get(url).status_code == 200
    assert client.get(url.replace("sig=", "sig=0")).status_code == 403
    bad_exp = f"/api/v1/files/previews/job1/a.mp4?exp=1&sig={st.sign('previews/job1/a.mp4', 1)}"
    assert client.get(bad_exp).status_code == 403  # expired
    for evil in ("previews/../db/test.db", "uploads/job1/photo_00.jpg", "previews/%2e%2e/x"):
        exp = int(time.time()) + 60
        assert client.get(
            f"/api/v1/files/{evil}?exp={exp}&sig={st.sign(evil, exp)}"
        ).status_code in (
            403,
            404,
        )


# ---------------- full flow with the worker ----------------
@needs_ffmpeg
def test_full_flow_preview_reject_choose_final(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, db = env
    job_id = upload(client, n=2, aspect="1:1").json()["id"]
    w = mock_worker(s, db)

    assert w.run_once() is True
    job = client.get(f"/api/v1/jobs/{job_id}", headers=H).json()
    assert job["status"] == "awaiting_choice" and job["progress"] == 100
    assert [p["option"] for p in job["previews"]] == ["A", "B"]
    assert client.get(job["previews"][0]["url"]).status_code == 200
    assert client.get(job["previews"][0]["thumbnail_url"]).status_code == 200

    # round 2 (reject), then choose B
    r = client.post(f"/api/v1/jobs/{job_id}/reject", headers=H).json()
    assert r["status"] == "queued_preview" and r["preview_round"] == 2
    assert w.run_once() is True
    job = client.get(f"/api/v1/jobs/{job_id}", headers=H).json()
    assert {p["preview_round"] for p in job["previews"]} == {2}
    # no third round allowed
    assert client.post(f"/api/v1/jobs/{job_id}/reject", headers=H).status_code == 409

    # the job is closed after the failed 3rd round attempt; start a new one for the final
    job_id = upload(client, n=2, aspect="1:1", voiceover="true").json()["id"]
    w.run_once()
    r = client.post(f"/api/v1/jobs/{job_id}/choose", json={"option": "B"}, headers=H).json()
    assert r["status"] == "queued_final"
    s.raw["pipeline"]["max_ai_clips_per_video"] = 1
    assert w.run_once() is True
    job = client.get(f"/api/v1/jobs/{job_id}", headers=H).json()
    assert job["status"] == "done", job
    final = job["final"]
    assert final["ai_generated"] is True and final["ai_clips"] == 1
    assert final["face_score"] == 0.8
    assert client.get(final["url"]).status_code == 200
    assert job["voiceover"] is True and job["poster"] is not None
    poster = client.get(job["poster"]["url"])
    assert poster.status_code == 200 and poster.headers["content-type"] == "image/png"

    stats = client.get("/api/v1/admin/stats", headers=H).json()
    assert stats["renders_final"] == 1 and stats["ai_runs"] >= 1
    assert w.run_once() is False  # queue empty


@needs_ffmpeg
def test_worker_marks_failure_and_cancel(env: tuple[TestClient, Settings, Engine]) -> None:
    client, s, db = env
    job_id = upload(client).json()["id"]
    # cancel while queued -> worker skips it
    assert client.post(f"/api/v1/jobs/{job_id}/cancel", headers=H).json()["status"] == "cancelled"
    assert client.post(f"/api/v1/jobs/{job_id}/cancel", headers=H).status_code == 409
    assert mock_worker(s, db).run_once() is False

    job_id = upload(client).json()["id"]
    with Session(db) as session:  # break the job: its photo disappears
        job = session.get(Job, job_id)
        assert job is not None
    for p in (Path(s.raw["paths"]["uploads"]) / job_id).glob("*.jpg"):
        p.unlink()
    mock_worker(s, db).run_once()
    job = client.get(f"/api/v1/jobs/{job_id}", headers=H).json()
    assert job["status"] == "failed" and job["error_message"]


def test_cleanup_deletes_old_job_files(env: tuple[TestClient, Settings, Engine]) -> None:
    from datetime import timedelta

    from pn_studio.db.models import utcnow

    client, s, db = env
    job_id = upload(client).json()["id"]
    with Session(db) as session:
        job = session.get(Job, job_id)
        assert job is not None
        job.created_at = utcnow() - timedelta(days=10)
        session.add(job)
        session.commit()
    assert cleanup_old_jobs(db, Storage(s), days=7) == 1
    assert not (Path(s.raw["paths"]["uploads"]) / job_id).exists()
    with Session(db) as session:
        job = session.get(Job, job_id)
        assert job is not None and job.status == JobStatus.EXPIRED


def test_new_columns_are_added_to_old_tables(tmp_path: Path) -> None:
    from sqlalchemy import inspect, text

    from pn_studio.db.session import add_missing_columns

    db = make_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    with db.begin() as conn:  # an "old" pn_jobs without the Phase 7 column
        conn.execute(text("CREATE TABLE pn_jobs (id VARCHAR PRIMARY KEY, occasion VARCHAR)"))
    added = add_missing_columns(db)
    assert "pn_jobs.voiceover" in added
    assert "voiceover" in {c["name"] for c in inspect(db).get_columns("pn_jobs")}
    assert add_missing_columns(db) == []  # second run: nothing to do


def test_rate_limit_and_security_headers(tmp_path: Path) -> None:
    from pn_studio.api.middleware import RateLimiter

    rl = RateLimiter([("/auth/login", "POST", 2, 60), ("", "*", 100, 60)])
    assert rl.check("1.2.3.4", "/auth/login", "POST") is None
    assert rl.check("1.2.3.4", "/auth/login", "POST") is None
    assert rl.check("1.2.3.4", "/auth/login", "POST") is not None  # 3rd within a minute
    assert rl.check("5.6.7.8", "/auth/login", "POST") is None  # other people unaffected
    assert rl.check("1.2.3.4", "/jobs", "GET") is None

    s = make_settings(tmp_path)
    client = TestClient(create_app(s, make_engine(s.database_url)))
    r = client.get("/api/v1/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["X-Request-ID"]
    big = client.post("/api/v1/jobs", headers={**H, "Content-Length": str(10**10)}, content=b"x")
    assert big.status_code == 413


def test_login_is_rate_limited(tmp_path: Path) -> None:
    s = make_settings(tmp_path)
    db = make_engine(s.database_url)
    init_db(db)
    client = TestClient(create_app(s, db))
    body = {"email": "x@example.com", "password": "wrong wrong"}
    codes = [client.post("/api/v1/auth/login", json=body, headers=H).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10 and codes[10] == 429
