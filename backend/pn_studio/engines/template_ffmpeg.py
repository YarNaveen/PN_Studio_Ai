"""Template (non-AI) video engine built on FFmpeg.

What one reel contains, in order:
  [title card] → photo/clip → photo/clip → ... → [outro card]
Each photo gets gentle Ken Burns motion (zoom in / zoom out / pan) on a blurred-background
fit, segments are joined with crossfades, then the style's colour grade, an animated
overlay, a watermark and loudness-normalised music are added. Faces are never altered.

Everything runs as ONE FFmpeg command (filtergraph written to a script file).
"""

from __future__ import annotations

import shutil
import textwrap
import uuid
from dataclasses import dataclass
from pathlib import Path

from pn_studio.core.errors import EngineError
from pn_studio.core.logging import get_logger
from pn_studio.core.tools import ff_escape_path, probe_duration, run_ffmpeg
from pn_studio.engines.base import ReelSpec, TemplateEngine, TextCard, frame_size
from pn_studio.engines.fonts import font_for, font_for_text
from pn_studio.engines.music import music_for
from pn_studio.engines.overlays import overlay_clip
from pn_studio.engines.photo_prep import card_background, prepare_photo
from pn_studio.engines.styles import Style, get_style

log = get_logger(__name__)

MIN_PHOTO_S = 1.8
MAX_CLIP_S = 8.0


@dataclass
class _Unit:
    kind: str  # "card" | "photo" | "clip"
    seconds: float
    path: Path | None = None  # prepared image or clip
    card: TextCard | None = None


class TemplateFFmpegEngine(TemplateEngine):
    def __init__(self, temp_dir: Path, cache_dir: Path, keep_temp: bool = False) -> None:
        self.temp_dir = temp_dir
        self.cache_dir = cache_dir
        self.keep_temp = keep_temp

    # ------------------------------------------------------------------ public
    def build_reel(self, spec: ReelSpec) -> Path:
        if not spec.segments:
            raise EngineError("a reel needs at least one photo or clip")
        style = get_style(spec.style)
        size = frame_size(spec.aspect, spec.height)
        work = self.temp_dir / f"reel_{uuid.uuid4().hex[:8]}"
        work.mkdir(parents=True, exist_ok=True)
        try:
            units = self._plan_units(spec, style, size, work)
            total = sum(u.seconds for u in units) - self._xfade_s(style, units) * (len(units) - 1)
            log.info(
                "building reel: %d units, %.1fs, %dx%d, style=%s",
                len(units),
                total,
                *size,
                style.name,
            )
            args = self._ffmpeg_args(spec, style, size, units, total, work)
            spec.out_path.parent.mkdir(parents=True, exist_ok=True)
            run_ffmpeg(args, timeout_s=max(300.0, total * 30))
        finally:
            if not self.keep_temp:
                shutil.rmtree(work, ignore_errors=True)
        return spec.out_path

    # ---------------------------------------------------------------- planning
    def _xfade_s(self, style: Style, units: list[_Unit]) -> float:
        shortest = min(u.seconds for u in units)
        return round(min(style.transition_s, shortest / 2.5), 3)

    def _plan_units(
        self, spec: ReelSpec, style: Style, size: tuple[int, int], work: Path
    ) -> list[_Unit]:
        """Prepare images and decide how long every unit lasts."""
        w, h = size
        first_photo = next((s.path for s in spec.segments if s.kind == "photo"), None)
        units: list[_Unit] = []
        if spec.title:
            bg = card_background(size, style.card_color, first_photo, work / "title.jpg")
            units.append(_Unit("card", spec.title.seconds, bg, spec.title))
        for i, seg in enumerate(spec.segments):
            if seg.kind == "clip":
                secs = seg.seconds or min(probe_duration(seg.path), MAX_CLIP_S)
                units.append(_Unit("clip", secs, seg.path))
            else:
                # Prepared at 2x size so zoompan motion stays smooth (no jitter).
                img = prepare_photo(seg.path, (w * 2, h * 2), work / f"photo_{i:02d}.jpg")
                units.append(_Unit("photo", seg.seconds or 0.0, img))
        if spec.outro:
            last_photo = next(
                (s.path for s in reversed(spec.segments) if s.kind == "photo"), first_photo
            )
            bg = card_background(size, style.card_color, last_photo, work / "outro.jpg")
            units.append(_Unit("card", spec.outro.seconds, bg, spec.outro))

        # Share the remaining time between photos that have no fixed length.
        flexible = [u for u in units if u.kind == "photo" and u.seconds == 0.0]
        if flexible:
            xf = min(style.transition_s, 1.0)
            fixed = sum(u.seconds for u in units if u not in flexible)
            target_raw = spec.duration_s + xf * (len(units) - 1)
            each = max(MIN_PHOTO_S, (target_raw - fixed) / len(flexible))
            for u in flexible:
                u.seconds = round(each, 3)
        return units

    # ------------------------------------------------------------------ ffmpeg
    def _ffmpeg_args(
        self,
        spec: ReelSpec,
        style: Style,
        size: tuple[int, int],
        units: list[_Unit],
        total: float,
        work: Path,
    ) -> list[str]:
        w, h = size
        fps = spec.fps
        xf = self._xfade_s(style, units)
        inputs: list[str] = []
        graph: list[str] = []

        # 1) one input + one labelled stream [v{i}] per unit
        for i, u in enumerate(units):
            assert u.path is not None
            norm = f"fps={fps},setsar=1,format=yuv420p,settb=AVTB"
            if u.kind == "clip":
                inputs += ["-i", str(u.path)]
                graph.append(
                    f"[{i}:v]split[c{i}a][c{i}b];"
                    f"[c{i}a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                    f"boxblur=20:2,eq=brightness=-0.08[c{i}bg];"
                    f"[c{i}b]scale={w}:{h}:force_original_aspect_ratio=decrease[c{i}fg];"
                    f"[c{i}bg][c{i}fg]overlay=(W-w)/2:(H-h)/2,"
                    f"tpad=stop_mode=clone:stop_duration={u.seconds},"
                    f"trim=duration={u.seconds},setpts=PTS-STARTPTS,{norm}[v{i}]"
                )
                continue
            inputs += [
                "-loop",
                "1",
                "-framerate",
                str(fps),
                "-t",
                f"{u.seconds}",
                "-i",
                str(u.path),
            ]
            n = max(1, round(u.seconds * fps))
            if u.kind == "card":
                motion = self._motion(0, n, style.zoom_amount * 0.4)
                scale = f"scale={w * 2}:{h * 2},"
            else:
                motion = self._motion(i, n, style.zoom_amount)
                scale = ""
            text = self._card_text(u.card, style, size, work, i) if u.card else ""
            graph.append(
                f"[{i}:v]{scale}zoompan={motion}:d=1:s={w}x{h}:fps={fps}{text},"
                f"trim=duration={u.seconds},setpts=PTS-STARTPTS,{norm}[v{i}]"
            )

        # 2) crossfades
        last = "v0"
        acc = units[0].seconds
        for k in range(1, len(units)):
            trans = style.transitions[(k - 1) % len(style.transitions)]
            out = f"x{k}"
            graph.append(
                f"[{last}][v{k}]xfade=transition={trans}:duration={xf}:offset={acc - xf:.3f}[{out}]"
            )
            acc += units[k].seconds - xf
            last = out

        # 3) grade → overlay → watermark
        chain = f"[{last}]" + (style.grade + "," if style.grade else "") + "format=yuv420p[graded]"
        graph.append(chain)
        last = "graded"
        overlay_kind = style.overlay if spec.overlay == "auto" else spec.overlay
        if overlay_kind:
            ov = overlay_clip(overlay_kind, size, self.cache_dir / "overlay_cache", fps)
            idx = len(units)
            inputs += ["-stream_loop", "-1", "-i", str(ov)]
            graph.append(f"[{idx}:v]format=rgba,colorchannelmixer=aa=0.75[ovl]")
            graph.append(f"[{last}][ovl]overlay=0:0:shortest=1:format=auto[withov]")
            last = "withov"
        wm = ""
        if spec.watermark:
            wm_file = work / "watermark.txt"
            wm_file.write_text(spec.watermark, encoding="utf-8")
            font = font_for_text(spec.watermark, "sans")
            fs = max(12, int(min(w, h) * 0.032))
            wm = (
                f",drawtext=textfile='{ff_escape_path(wm_file)}':expansion=none"
                + (f":fontfile='{ff_escape_path(font)}'" if font else "")
                + f":fontsize={fs}:fontcolor=white@0.7:shadowcolor=black@0.5:shadowx=1:shadowy=1"
                f":x=w-text_w-{fs}:y=h-text_h-{fs}"
            )
        graph.append(f"[{last}]format=yuv420p{wm}[vout]")

        # 4) audio: music (or silence), optional voice-over with the music ducked under it
        audio_idx = len(units) + (1 if overlay_kind else 0)
        music_path = self._music(spec, style, total)
        if music_path is not None:
            inputs += ["-stream_loop", "-1", "-i", str(music_path)]
            fade_out = max(0.0, total - 2.5)
            graph.append(
                f"[{audio_idx}:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:d=1.5,afade=t=out:st={fade_out:.3f}:d=2.5,"
                f"aresample=44100,aformat=channel_layouts=stereo[mus]"
            )
        else:
            inputs += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
            graph.append(f"[{audio_idx}:a]anull[mus]")
        mix = "mus"
        if spec.voiceover is not None:
            inputs += ["-i", str(spec.voiceover)]
            ms = int(spec.voice_start_s * 1000)
            graph.append(
                f"[{audio_idx + 1}:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"adelay={ms}|{ms},apad=whole_dur={total:.3f},volume=1.8,asplit=2[vo][vsc]"
            )
            graph.append(
                "[mus][vsc]sidechaincompress=threshold=0.02:ratio=10:attack=30:release=500[duck]"
            )
            graph.append("[duck][vo]amix=inputs=2:duration=first:normalize=0[mixed]")
            mix = "mixed"
        graph.append(f"[{mix}]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100[aout]")

        script = work / "graph.txt"
        script.write_text(";\n".join(graph), encoding="utf-8")
        meta = {
            "comment": "Made with PN Studio AI",
            "encoder_note": "pn_studio template engine",
            **spec.metadata,
        }
        meta_args: list[str] = []
        for meta_key, meta_val in meta.items():
            meta_args += ["-metadata", f"{meta_key}={meta_val}"]
        return [
            *inputs,
            "-/filter_complex",
            str(script),
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-t",
            f"{total:.3f}",
            "-movflags",
            "+faststart",
            *meta_args,
            str(spec.out_path),
        ]

    @staticmethod
    def _motion(index: int, n: int, zoom: float) -> str:
        """zoompan expressions; motion type rotates: zoom-in, pan-right, zoom-out, pan-left."""
        center = "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        kind = index % 4
        if kind == 0:
            return f"z='1+{zoom}*on/{n}':{center}"
        if kind == 2:
            return f"z='1+{zoom}-{zoom}*on/{n}':{center}"
        if kind == 1:
            return f"z='1+{zoom}':x='(iw-iw/zoom)*on/{n}':y='ih/2-(ih/zoom/2)'"
        return f"z='1+{zoom}':x='(iw-iw/zoom)*(1-on/{n})':y='ih/2-(ih/zoom/2)'"

    @staticmethod
    def _card_text(
        card: TextCard | None, style: Style, size: tuple[int, int], work: Path, idx: int
    ) -> str:
        """drawtext filters for a title/outro card: first line big, others smaller, centred."""
        if card is None:
            return ""
        w, h = size
        base = min(w, h)
        lines: list[tuple[str, int, str]] = []  # (text, fontsize, colour)
        for n, raw in enumerate(line for line in card.lines if line.strip()):
            fs = int(base * (0.085 if n == 0 else 0.052))
            width_chars = max(8, int(w * 0.88 / (fs * 0.55)))
            for part in textwrap.wrap(raw.strip(), width_chars) or [raw.strip()]:
                lines.append((part, fs, style.text_color if n == 0 else style.accent_color))
        if not lines:
            return ""
        gap = 1.45
        total_h = sum(fs * gap for _, fs, _ in lines)
        y = (h - total_h) / 2
        filters = []
        for k, (text, fs, color) in enumerate(lines):
            txt = work / f"card{idx}_{k}.txt"
            txt.write_text(text, encoding="utf-8")
            font = font_for_text(text, "display") or font_for("sans")
            delay = 0.25 + 0.2 * k
            filters.append(
                f"drawtext=textfile='{ff_escape_path(txt)}':expansion=none"
                + (f":fontfile='{ff_escape_path(font)}'" if font else "")
                + f":fontsize={fs}:fontcolor={color}:shadowcolor=black@0.55:shadowx=2:shadowy=2"
                f":x=(w-text_w)/2:y={int(y)}:alpha='min(1,max(0,(t-{delay:.2f})/0.6))'"
            )
            y += fs * gap
        return "," + ",".join(filters)

    def _music(self, spec: ReelSpec, style: Style, total: float) -> Path | None:
        if spec.music is None:
            return None
        if isinstance(spec.music, Path):
            return spec.music
        mood = style.music_mood if spec.music == "auto" else str(spec.music)
        try:
            return music_for(mood, total, self.cache_dir / "music_cache")
        except Exception as exc:  # music must never break a render: fall back to silence
            log.warning("music failed (%s) - using silence", exc)
            return None
