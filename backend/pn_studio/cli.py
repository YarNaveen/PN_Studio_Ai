"""Command-line tool:  python -m pn_studio.cli <command> ...

Commands
  samples  [--out DIR] [--count N]                      make dummy test photos
  reel     --photos DIR|FILES... [options] --out FILE   template video (no AI)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pn_studio.core.config import get_settings
from pn_studio.core.logging import setup_logging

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

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
