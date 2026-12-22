"""The worker: takes one job at a time from the DB queue and renders it.

Run (from the project root):
    .venv\\Scripts\\python -m pn_studio.worker            # loop forever
    .venv\\Scripts\\python -m pn_studio.worker --once     # handle one job, then exit

Only ONE worker should run per GPU (6 GB VRAM = one AI job at a time).
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.engine import Engine
from sqlmodel import Session

from pn_studio.core.config import Settings, check_backends, get_settings
from pn_studio.core.errors import PNStudioError
from pn_studio.core.logging import get_logger, job_context, setup_logging
from pn_studio.core.tools import probe_duration, probe_video, run_ffmpeg
from pn_studio.db.models import Job, JobStatus, ModelRun, Render, utcnow
from pn_studio.db.session import get_engine, init_db
from pn_studio.engines import registry
from pn_studio.engines.base import TemplateEngine, TTSEngine, VideoEngine
from pn_studio.engines.mock_engine import MockVideoEngine
from pn_studio.engines.talking import MockTalkingEngine, TalkingEngine
from pn_studio.pipeline.cinematic import FilmSpec, Shot, make_film
from pn_studio.pipeline.final import make_final
from pn_studio.pipeline.job_input import JobInput
from pn_studio.pipeline.preview import make_previews
from pn_studio.pipeline.talking import make_talking_photo
from pn_studio.safety.face_check import FaceChecker
from pn_studio.services import credits
from pn_studio.services import jobs as job_service
from pn_studio.services.cleanup import cleanup_old_jobs, retention_days
from pn_studio.services.storage import Storage

log = get_logger(__name__)
CLEANUP_EVERY_S = 3600


class CinematicUnavailable(PNStudioError):
    user_message = "Cinematic videos need the AI engine, which isn't running right now."


class JobCancelled(Exception):
    pass


@dataclass
class Engines:
    """How the worker builds its engines. Tests swap in the mock engine."""

    template: Callable[[Settings], TemplateEngine] = registry.template_engine
    video: Callable[[Settings, str], VideoEngine | None] = field(
        default=lambda s, aspect: registry.video_engine(s, aspect=aspect)
    )
    face_checker: Callable[[Settings], FaceChecker | None] = registry.face_checker
    tts: Callable[[Settings], TTSEngine | None] = registry.tts_engine
    talking: Callable[[Settings], TalkingEngine] = registry.talking_engine


class Worker:
    def __init__(self, settings: Settings, engine: Engine, engines: Engines | None = None) -> None:
        self.settings = settings
        self.db = engine
        self.engines = engines or Engines()
        self.storage = Storage(settings)
        self._last_cleanup = 0.0

    # ---------- helpers ----------
    def _progress(self, job_id: str) -> Callable[[int, str], None]:
        """Progress callback: saves % + message, and stops if the user cancelled."""
        last = {"pct": -1, "t": 0.0}

        def update(pct: int, msg: str) -> None:
            now = time.monotonic()
            if pct != 100 and pct - last["pct"] < 3 and now - last["t"] < 2:
                return  # don't hammer the (remote) DB
            last["pct"], last["t"] = pct, now
            with Session(self.db) as s:
                job = s.get(Job, job_id)
                if job is None or job.status == JobStatus.CANCELLED:
                    raise JobCancelled()
                job.progress = max(1, min(99, pct))
                job.progress_message = msg
                job.updated_at = utcnow()
                s.add(job)
                s.commit()

        return update

    def _thumbnail(self, video: Path) -> Path | None:
        thumb = video.with_suffix(".jpg")
        try:
            run_ffmpeg(
                ["-ss", "1", "-i", str(video), "-frames:v", "1", "-vf", "scale=360:-2", str(thumb)],
                timeout_s=60,
            )
            return thumb
        except PNStudioError:
            log.warning("thumbnail failed for %s", video.name)
            return None

    def _render_row(self, job_id: str, kind: str, path: Path, style: str) -> Render:
        info = probe_video(path)
        thumb = self._thumbnail(path)
        return Render(
            job_id=job_id,
            kind=kind,
            style=style,
            path=self.storage.rel(path),
            thumbnail_path=self.storage.rel(thumb) if thumb else None,
            duration_s=round(probe_duration(path), 2),
            resolution=f"{info.get('width', '?')}x{info.get('height', '?')}",
        )

    def _cinematic(self, job: Job, inp: JobInput) -> None:
        """Cinematic mode: AI shots + camera moves + film look (pipeline/cinematic.py)."""
        params = json.loads(job.params or "{}")
        video = self.engines.video(self.settings, job.aspect)
        if video is None or not video.is_available():
            raise CinematicUnavailable("AI engine not installed")
        photo = inp.photos[0] if inp.photos else None
        seed = job.seed or 7
        shots = [
            Shot(
                prompt=str(sh["prompt"]),
                image=photo,
                camera=str(sh["camera"]),
                look=str(params.get("look", "blockbuster")),
                seconds=float(params.get("seconds", 4.0)),
                seed=seed + i,
            )
            for i, sh in enumerate(params.get("shots", []))
        ]
        qualities = self.settings.raw.get("cinematic", {}).get("qualities", {})
        q = dict(qualities.get(params.get("quality", "hd"), qualities.get("hd", {})))
        extra = {"temporal_upsampling": "rife*2"} if q.get("smooth") else {}
        if q.get("upscale"):
            extra["spatial_upsampling"] = str(q["upscale"])
        spec = FilmSpec(
            shots,
            aspect=job.aspect,
            height=int(q.get("height", 720)),
            ai_resolution=int(q.get("ai_resolution", 720)),
            fps=0 if q.get("smooth") else 24,
            engine_extra=extra,
            letterbox=bool(params.get("letterbox", True)),
            continuous=bool(params.get("length")),
            length=float(params.get("length") or 0),
        )
        guard = None
        engine: VideoEngine = video
        if photo is not None:
            # Real AI motion from the photo (like Flow / Higgsfield), never a slideshow zoom.
            # Faces stay real: with a face we check it afterwards (re-take, then gentle move).
            # A photo without faces (landscape, temple, product) has nothing to protect.
            checker = self.engines.face_checker(self.settings)
            if checker is None or not checker.available:
                log.info("cinematic: face checker missing -> photo motion only (faces stay real)")
                engine = MockVideoEngine()
            elif checker.photo_has_face(photo):
                fc = checker

                def guard(p: Path, clip: Path) -> tuple[bool, float | None]:
                    r = fc.check(p, clip)
                    return r.passed, r.score

            else:
                log.info("cinematic: no face in the photo -> full AI motion, no face check")

        update = self._progress(job.id)
        out = self.storage.job_dir("outputs", job.id) / "cinematic.mp4"
        result = make_film(
            engine,
            spec,
            self.storage.work_dir(job.id),
            out,
            progress=lambda i, n: update(
                5 + int(85 * i / max(n, 1)),
                "Filming your video in one take..."
                if spec.continuous
                else f"Filming shot {i + 1} of {n}...",
            ),
            face_guard=guard,
            fallback=MockVideoEngine(),  # gentle zoom on the real photo
        )
        update(95, "Adding the film look...")
        with Session(self.db) as s:
            row = self._render_row(job.id, "final", result.video, str(params.get("look", "")))
            row.ai_clips = result.ai_shots
            row.ai_fallbacks = "; ".join(result.fallbacks)[:1000]
            row.gpu_seconds = round(result.gpu_seconds, 1)
            row.engine_used = f"cinematic:{engine.model_name}"
            if result.face_scores:
                row.face_score = round(min(result.face_scores), 3)
            s.add(row)
            fresh = job_service.get_job(s, job.id)
            credits.settle(s, fresh, used=result.ai_shots > 0)
            if fresh.status != JobStatus.CANCELLED:
                fresh.status, fresh.progress = JobStatus.DONE, 100
                fresh.progress_message = "Your cinematic video is ready!"
                fresh.updated_at = utcnow()
            s.add(fresh)
            s.commit()

    def _talking(self, job: Job, inp: JobInput) -> None:
        """Talking photo: the face in the photo says the message (pipeline/talking.py)."""
        params = json.loads(job.params or "{}")
        if not inp.photos:
            raise PNStudioError("talking photo job has no photo")
        photo = inp.photos[0]
        engine = self.engines.talking(self.settings)
        face_check = None
        checker = self.engines.face_checker(self.settings)
        if engine.name != "mock":
            # Faces stay real: AI only when we can verify the face afterwards.
            if checker is not None and checker.available and checker.photo_has_face(photo):
                fc = checker

                def face_check(p: Path, clip: Path) -> tuple[bool, float]:
                    r = fc.check(p, clip)
                    return r.passed, float(r.score or 0.0)

                from pn_studio.engines.local_wangp import stop_all_servers

                stop_all_servers()  # one GPU tool at a time on small GPUs
            else:
                log.info("talking: no verifiable face in the photo -> still photo + voice")
                engine = MockTalkingEngine()
        audio = params.get("audio")
        update = self._progress(job.id)
        out = self.storage.job_dir("outputs", job.id) / "talking.mp4"
        result = make_talking_photo(
            engine,
            photo,
            out,
            self.storage.work_dir(job.id),
            text=params.get("text"),
            language=str(params.get("language", job.language or "en")),
            tts=self.engines.tts(self.settings),
            audio=self.storage.abs(audio) if audio else None,
            face_check=face_check,
            progress=update,
        )
        with Session(self.db) as s:
            row = self._render_row(job.id, "final", result.path, "talking")
            row.ai_clips = 1 if result.ai else 0
            row.ai_fallbacks = result.note[:1000]
            row.engine_used = f"talking:{engine.name}"
            if result.face_score is not None:
                row.face_score = round(result.face_score, 3)
            s.add(row)
            fresh = job_service.get_job(s, job.id)
            credits.settle(s, fresh, used=result.ai)
            if fresh.status != JobStatus.CANCELLED:
                fresh.status, fresh.progress = JobStatus.DONE, 100
                fresh.progress_message = "Your talking photo is ready!"
                fresh.updated_at = utcnow()
            s.add(fresh)
            s.commit()

    def _job_input(self, s: Session, job: Job) -> JobInput:
        photos = [self.storage.abs(a.path) for a in job_service.photos_of(s, job.id)]
        return JobInput(
            photos=photos,
            occasion=job.occasion,
            title_text=job.title_text,
            names=job.names,
            date_text=job.date_text,
            language=job.language,
            duration_s=job.duration,
            aspect=job.aspect,
            seed=job.seed,
            job_id=job.id,
            voiceover=bool(job.voiceover),
        )

    # ---------- the two stages ----------
    def _previews(self, job: Job, inp: JobInput) -> None:
        p = self.settings.raw["pipeline"]
        results = make_previews(
            self.engines.template(self.settings),
            inp,
            self.storage.job_dir("previews", job.id),
            job.preview_round,
            watermark=p["watermark_text"],
            made_with=p["outro_text"],
            progress=self._progress(job.id),
        )
        with Session(self.db) as s:
            for r in results:
                row = self._render_row(job.id, "preview", r.path, r.style)
                row.option, row.preview_round = r.option, job.preview_round
                s.add(row)
            fresh = job_service.get_job(s, job.id)
            if fresh.status != JobStatus.CANCELLED:
                fresh.status, fresh.progress = JobStatus.AWAITING_CHOICE, 100
                fresh.progress_message = "Your two previews are ready! Pick one."
                fresh.updated_at = utcnow()
                s.add(fresh)
            s.commit()

    def _final(self, job: Job, inp: JobInput) -> None:
        p = self.settings.raw["pipeline"]
        presets, order = registry.load_presets()
        paid = job.paid is not False  # free version: photo motion only + watermark
        video = self.engines.video(self.settings, job.aspect) if paid else None
        if video is not None and not video.is_available():
            log.warning("video engine not available -> Ken Burns only")
            video = None
        style = job.chosen_style or "memories"
        out_dir = self.storage.job_dir("outputs", job.id)
        out = out_dir / f"final_{style}.mp4"
        result = make_final(
            self.engines.template(self.settings),
            video,
            self.engines.face_checker(self.settings) if video is not None else None,
            inp,
            style,
            out,
            self.storage.work_dir(job.id),
            presets,
            order,
            max_ai_clips=int(p["max_ai_clips_per_video"]) if paid else 0,
            watermark=None if paid else str(p.get("free_watermark_text", "PN Studio AI")),
            start_preset=str(self.settings.raw["gpu"].get("default_preset", "dev")),
            face_retry_max=int(p["face_retry_max"]),
            require_face_check=bool(p.get("face_check_required", True)),
            made_with=p["outro_text"],
            progress=self._progress(job.id),
            tts=self.engines.tts(self.settings) if job.voiceover else None,
            voice_max_chars=int(self.settings.raw.get("tts", {}).get("max_chars", 220)),
            poster_path=out_dir / "greeting_card.png",
        )
        with Session(self.db) as s:
            if result.poster is not None:
                s.add(
                    Render(
                        job_id=job.id,
                        kind="poster",
                        style=style,
                        path=self.storage.rel(result.poster),
                        thumbnail_path=self.storage.rel(result.poster),
                        resolution="1080x1350",
                    )
                )
            row = self._render_row(job.id, "final", result.path, style)
            row.option = job.chosen_option
            row.ai_clips = result.ai_clips
            row.ai_fallbacks = "; ".join(result.fallbacks)[:1000]
            row.gpu_seconds = round(result.gpu_seconds, 1)
            row.engine_used = "local_ai+template" if result.ai_clips else "template_ffmpeg"
            if result.face_scores:
                row.face_score = round(min(result.face_scores), 3)  # worst clip counts
            s.add(row)
            s.flush()  # the Render row must exist before its ModelRun rows (foreign key)
            for run in result.runs:
                s.add(
                    ModelRun(
                        render_id=row.id,
                        engine=run.engine,
                        model_name=run.model_name,
                        seconds_requested=run.seconds_requested,
                        gpu_seconds=round(run.gpu_seconds, 2),
                        vram_peak_mb=run.vram_peak_mb,
                        seed=run.seed,
                        success=run.success,
                        error=run.error,
                    )
                )
            fresh = job_service.get_job(s, job.id)
            # Credits: kept only if AI motion was really used (else given back).
            credits.settle(s, fresh, used=result.ai_clips > 0)
            s.add(fresh)
            if fresh.status != JobStatus.CANCELLED:
                fresh.status, fresh.progress = JobStatus.DONE, 100
                fresh.progress_message = "Your video is ready!"
                fresh.updated_at = utcnow()
                s.add(fresh)
            s.commit()

    # ---------- main entry points ----------
    def process(self, job_id: str) -> None:
        with job_context(job_id):
            started = time.monotonic()
            try:
                with Session(self.db) as s:
                    job = job_service.get_job(s, job_id)
                    inp = self._job_input(s, job)
                    s.expunge(job)
                log.info("job start: %s (round %d)", job.status, job.preview_round)
                if job.status == JobStatus.RENDERING_PREVIEW:
                    self._previews(job, inp)
                elif job.status == JobStatus.RENDERING_FINAL and job.occasion == "cinematic":
                    self._cinematic(job, inp)
                elif job.status == JobStatus.RENDERING_FINAL and job.occasion == "talking":
                    self._talking(job, inp)
                elif job.status == JobStatus.RENDERING_FINAL:
                    self._final(job, inp)
                log.info("job stage done in %.1f s", time.monotonic() - started)
            except JobCancelled:
                log.info("job cancelled by user")
                self._release_credits(job_id)
            except Exception as exc:
                log.exception("job failed")
                msg = exc.user_message if isinstance(exc, PNStudioError) else None
                with Session(self.db) as s:
                    j = job_service.get_job(s, job_id)
                    if j.status != JobStatus.CANCELLED:
                        credits.settle(s, j, used=False)
                        j.status = JobStatus.FAILED
                        j.error_message = msg or "We couldn't create this video. Please try again."
                        j.progress_message = j.error_message
                        j.updated_at = utcnow()
                        s.add(j)
                        s.commit()

    def _release_credits(self, job_id: str) -> None:
        with Session(self.db) as s:
            j = job_service.get_job(s, job_id)
            credits.settle(s, j, used=False)
            s.add(j)
            s.commit()

    def run_once(self) -> bool:
        """Handle at most one job. Returns True if a job was processed."""
        self._maybe_cleanup()
        job_id = job_service.claim_next(self.db)
        if job_id is None:
            return False
        self.process(job_id)
        return True

    def _maybe_cleanup(self) -> None:
        if time.monotonic() - self._last_cleanup < CLEANUP_EVERY_S and self._last_cleanup:
            return
        self._last_cleanup = time.monotonic()
        try:
            cleanup_old_jobs(self.db, self.storage, retention_days(self.settings))
        except Exception:
            log.exception("cleanup failed")

    def run_forever(self, poll_s: float = 2.0) -> None:
        n = job_service.requeue_stuck(self.db)
        if n:
            log.info("re-queued %d jobs left running by a previous worker", n)
        log.info("worker ready (one job at a time)")
        while True:
            try:
                if not self.run_once():
                    time.sleep(poll_s)
            except KeyboardInterrupt:
                raise
            except Exception:  # e.g. DB unreachable (Supabase paused) -> wait and retry
                log.exception("worker loop error; retrying in 15 s")
                time.sleep(15)


def main() -> int:
    ap = argparse.ArgumentParser(description="PN Studio AI worker")
    ap.add_argument("--once", action="store_true", help="process one job then exit")
    ap.add_argument("--engine", choices=["config", "mock"], default="config")
    args = ap.parse_args()
    s = get_settings()
    check_backends(s)
    setup_logging(s.path("logs"))
    db = get_engine()
    init_db(db)
    engines = Engines()
    if args.engine == "mock":
        engines.video = lambda _s, _a: MockVideoEngine()
        engines.talking = lambda _s: MockTalkingEngine()
    w = Worker(s, db, engines)
    try:
        if args.once:
            w.run_once()
        else:
            w.run_forever()
    except KeyboardInterrupt:
        log.info("worker stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
