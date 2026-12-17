"""Command-line tool:  python -m pn_studio.cli <command> ...

Commands
  samples  [--out DIR] [--count N]                      make dummy test photos
  reel     --photos DIR|FILES... [options] --out FILE   template video (no AI)
  job      --photos ... --occasion ID --stage preview|final [--option A|B]
           [--engine mock|local_wangp]
  cinematic --prompt TEXT... [--camera ...] [--look ...]  AI cinematic shots
  talk     --photo FILE --text TEXT [--language te]     talking photo (SadTalker)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pn_studio.core.config import get_settings
from pn_studio.core.logging import setup_logging
from pn_studio.pipeline.occasions import LANGUAGES

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def _collect_photos(items: list[str]) -> list[Path]:
    photos: list[Path] = []
    for item in items:
        p = Path(item)
        if p.is_dir():
            photos += sorted(x for x in p.iterdir() if x.suffix.lower() in IMAGE_EXT)
        elif p.exists():
            photos.append(p)
    return photos


def cmd_samples(args: argparse.Namespace) -> int:
    from pn_studio.devtools.samples import make_sample_photos

    out = Path(args.out) if args.out else get_settings().path("temp") / "samples"
    for p in make_sample_photos(out, args.count):
        print(p)
    return 0


def cmd_reel(args: argparse.Namespace) -> int:
    from pn_studio.engines.base import ReelSpec, Segment, TextCard
    from pn_studio.engines.template_ffmpeg import TemplateFFmpegEngine

    s = get_settings()
    photos = _collect_photos(args.photos)
    if not photos:
        print("No photos found.", file=sys.stderr)
        return 1
    spec = ReelSpec(
        segments=[Segment(p) for p in photos],
        out_path=Path(args.out),
        style=args.style,
        aspect=args.aspect,
        duration_s=args.duration,
        height=args.height,
        title=TextCard(args.title) if args.title else None,
        outro=None if args.no_outro else TextCard([s.raw["pipeline"]["outro_text"]], 2.5),
        watermark=args.watermark,
        music=None if args.no_music else "auto",
        overlay=None if args.overlay == "none" else args.overlay,
    )
    engine = TemplateFFmpegEngine(s.path("temp"), s.path("temp") / "cache")
    out = engine.build_reel(spec)
    print(out)
    return 0


def cmd_job(args: argparse.Namespace) -> int:
    """Run a full job without the API: previews (A/B) or the final video."""
    from pn_studio.engines import registry
    from pn_studio.engines.base import VideoEngine
    from pn_studio.pipeline.final import make_final
    from pn_studio.pipeline.job_input import JobInput
    from pn_studio.pipeline.occasions import get_recipe
    from pn_studio.pipeline.preview import make_previews

    s = get_settings()
    photos = _collect_photos(args.photos)
    if not photos:
        print("No photos found.", file=sys.stderr)
        return 1
    job = JobInput(
        photos=photos,
        occasion=args.occasion,
        title_text=args.title or "",
        names=args.names or "",
        date_text=args.date or "",
        language=args.language,
        duration_s=args.duration,
        aspect=args.aspect,
        seed=args.seed,
        voiceover=args.voice,
    )
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    template = registry.template_engine(s)

    def show(pct: int, msg: str) -> None:
        print(f"[{pct:3d}%] {msg}")

    if args.stage == "preview":
        for r in make_previews(template, job, out_dir, args.round, progress=show):
            print(f"Option {r.option} ({r.style}): {r.path}")
        return 0

    recipe = get_recipe(job.occasion)
    a, b = recipe.styles_for_round(args.round)
    style = a if args.option == "A" else b
    video: VideoEngine
    if args.engine == "mock":
        from pn_studio.engines.mock_engine import MockVideoEngine

        video = MockVideoEngine()
    else:
        video = registry.video_engine(s, aspect=job.aspect)
    presets, order = registry.load_presets()
    p = s.raw["pipeline"]
    result = make_final(
        template,
        video,
        registry.face_checker(s),
        job,
        style,
        out_dir / f"final_{style}.mp4",
        s.path("temp"),
        presets,
        order,
        max_ai_clips=args.ai_clips
        if args.ai_clips is not None
        else int(p["max_ai_clips_per_video"]),
        start_preset=args.preset,
        face_retry_max=int(p["face_retry_max"]),
        require_face_check=bool(p.get("face_check_required", True)),
        progress=show,
        tts=registry.tts_engine(s) if args.voice else None,
        poster_path=out_dir / "greeting_card.png",
    )
    print(f"Final video: {result.path}")
    print(
        f"AI clips: {result.ai_clips}  GPU seconds: {result.gpu_seconds}  voice: {result.voiceover}"
    )
    if result.poster:
        print(f"Greeting card: {result.poster}")
    for f in result.fallbacks:
        print(f"  fallback -> {f}")
    return 0


def cmd_cinematic(args: argparse.Namespace) -> int:
    """Cinematic shots from text (or a photo): AI clip + camera move + film look."""
    import time

    from pn_studio.engines import registry
    from pn_studio.engines.mock_engine import MockVideoEngine
    from pn_studio.pipeline.cinematic import FilmSpec, Shot, make_film

    s = get_settings()
    prompts = args.prompt
    cameras = (args.camera * len(prompts))[: len(prompts)]
    shots = [
        Shot(
            prompt=p,
            image=Path(args.image) if args.image else None,
            camera=cameras[i],
            look=args.look,
            seconds=args.seconds,
            seed=(args.seed or 7) + i,
        )
        for i, p in enumerate(prompts)
    ]
    spec = FilmSpec(
        shots,
        aspect=args.aspect,
        height=args.height,
        ai_resolution=args.ai_resolution,
        fps=0 if args.smooth else 24,
        engine_extra={
            k: v
            for k, v in {
                "temporal_upsampling": "rife*2" if args.smooth else "",
                "spatial_upsampling": args.upscale or "",
            }.items()
            if v
        },
        letterbox=not args.no_bars,
    )
    engine = (
        MockVideoEngine() if args.engine == "mock" else registry.video_engine(s, aspect=args.aspect)
    )
    out_dir = Path(args.out_dir)
    start = time.monotonic()
    result = make_film(
        engine,
        spec,
        out_dir / "work",
        out_dir / "cinematic.mp4",
        progress=lambda i, n: print(f"[shot {i + 1}/{n}] rendering on the GPU..."),
    )
    print(f"Film: {result.video}  ({time.monotonic() - start:.0f}s)")
    for p in result.prompts:
        print("  prompt:", p)
    return 0


def cmd_talk(args: argparse.Namespace) -> int:
    """Talking photo: the face in the photo says the text (or an audio file)."""
    import time

    from pn_studio.engines import registry
    from pn_studio.engines.talking import MockTalkingEngine
    from pn_studio.pipeline.talking import make_talking_photo

    s = get_settings()
    engine = MockTalkingEngine() if args.engine == "mock" else registry.talking_engine(s)
    out = Path(args.out)
    start = time.monotonic()
    result = make_talking_photo(
        engine,
        Path(args.photo),
        out,
        out.parent / "work_talk",
        text=args.text,
        language=args.language,
        tts=registry.tts_engine(s),
        audio=Path(args.audio) if args.audio else None,
        progress=lambda pct, msg: print(f"[{pct:3d}%] {msg}"),
    )
    kind = "AI talking photo" if result.ai else f"still photo + voice ({result.note or 'mock'})"
    print(f"Video: {result.path}  ({kind}, {time.monotonic() - start:.0f}s)")
    return 0


def main(argv: list[str] | None = None) -> int:
    setup_logging(get_settings().path("logs"))
    parser = argparse.ArgumentParser(prog="pn_studio", description="PN Studio AI tools")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("samples", help="create dummy test photos")
    p.add_argument("--out")
    p.add_argument("--count", type=int, default=6)
    p.set_defaults(func=cmd_samples)

    p = sub.add_parser("reel", help="make a template video from photos")
    p.add_argument("--photos", nargs="+", required=True, help="folder or image files")
    p.add_argument("--out", required=True)
    p.add_argument("--style", default="romantic", help="romantic|festive|memories|elegant|tribute")
    p.add_argument("--aspect", default="9:16", choices=["9:16", "16:9", "1:1"])
    p.add_argument("--duration", type=float, default=15)
    p.add_argument("--height", type=int, default=480, help="short side: 480 or 720")
    p.add_argument("--title", nargs="*", help='lines, e.g. "Happy Anniversary" "Ravi & Priya"')
    p.add_argument("--watermark")
    p.add_argument("--overlay", default="auto", help="auto|none|petals|sparkles|confetti|...")
    p.add_argument("--no-music", action="store_true")
    p.add_argument("--no-outro", action="store_true")
    p.set_defaults(func=cmd_reel)

    p = sub.add_parser("job", help="run previews or a final video for an occasion")
    p.add_argument("--photos", nargs="+", required=True)
    p.add_argument("--occasion", required=True, help="e.g. wedding_anniversary, birthday, diwali")
    p.add_argument("--stage", choices=["preview", "final"], default="preview")
    p.add_argument("--option", choices=["A", "B"], default="A")
    p.add_argument("--round", type=int, default=1)
    p.add_argument("--title")
    p.add_argument("--names")
    p.add_argument("--date")
    p.add_argument("--language", choices=list(LANGUAGES), default="en", help="e.g. te, te+en, hi")
    p.add_argument("--duration", type=int, default=15)
    p.add_argument("--aspect", default="9:16", choices=["9:16", "16:9", "1:1"])
    p.add_argument("--engine", choices=["mock", "local_wangp"], default="local_wangp")
    p.add_argument("--preset", default="dev", help="AI quality preset: final|dev|safe")
    p.add_argument("--ai-clips", type=int, help="override max AI clips (0 = none)")
    p.add_argument("--seed", type=int)
    p.add_argument("--voice", action="store_true", help="add a spoken greeting (Piper TTS)")
    p.add_argument("--out-dir", default=str(get_settings().path("outputs") / "cli"))
    p.set_defaults(func=cmd_job)

    p = sub.add_parser("cinematic", help="cinematic shots from text or a photo")
    p.add_argument("--prompt", nargs="+", required=True, help="one prompt per shot")
    p.add_argument("--image", help="optional photo = first frame of every shot")
    p.add_argument("--camera", nargs="+", default=["push_in"], help="preset per shot")
    p.add_argument("--look", default="blockbuster")
    p.add_argument("--aspect", default="16:9", choices=["9:16", "16:9", "1:1"])
    p.add_argument("--seconds", type=float, default=4.0)
    p.add_argument("--height", type=int, default=720, help="finished short side: 720 or 1080")
    p.add_argument("--no-bars", action="store_true", help="no 2.39:1 letterbox bars")
    p.add_argument("--smooth", action="store_true", help="RIFE x2: twice the frames, smoother")
    p.add_argument("--upscale", help="WanGP AI upscaler, e.g. flashvsr*1.5 or seedvr2*1.5")
    p.add_argument("--ai-resolution", type=int, default=480, help="AI filming size: 480 or 720")
    p.add_argument("--engine", choices=["mock", "local_wangp"], default="local_wangp")
    p.add_argument("--seed", type=int)
    p.add_argument("--out-dir", default=str(get_settings().path("outputs") / "cinematic"))
    p.set_defaults(func=cmd_cinematic)

    p = sub.add_parser("talk", help="talking photo: the photo says your message")
    p.add_argument("--photo", required=True, help="one clear photo of one face")
    p.add_argument("--text", help="what to say (or use --audio)")
    p.add_argument("--audio", help="a voice recording to use instead of --text")
    p.add_argument("--language", default="en", help="voice language: en, hi, te, ta, ...")
    p.add_argument("--engine", choices=["mock", "sadtalker"], default="sadtalker")
    p.add_argument("--out", default=str(get_settings().path("outputs") / "talking" / "talk.mp4"))
    p.set_defaults(func=cmd_talk)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
