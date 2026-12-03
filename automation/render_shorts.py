"""Render curated gameplay timestamps as 9:16 MP4 Shorts with timed captions."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path


def srt_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    whole_seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{milliseconds:03}"


def clip_subtitles(segments: list[dict], start: float, end: float) -> str:
    blocks = []
    for segment in segments:
        seg_start = float(segment.get("start_seconds", 0))
        seg_end = float(segment.get("end_seconds", 0))
        left, right = max(start, seg_start), min(end, seg_end)
        text = str(segment.get("text", "")).strip()
        if right <= left or not text:
            continue
        blocks.append(
            f"{len(blocks) + 1}\n{srt_timestamp(left-start)} --> "
            f"{srt_timestamp(right-start)}\n{text}"
        )
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def render(source: Path, output: Path, start: float, end: float, transcript: list[dict], captions: bool) -> None:
    duration = end - start
    with tempfile.TemporaryDirectory(prefix="pm-short-") as temp_dir:
        subtitle_path = Path(temp_dir) / "captions.srt"
        subtitle_text = clip_subtitles(transcript, start, end) if captions else ""
        subtitle_text = subtitle_text.replace("\ufeff", "")
        subtitle_path.write_text(subtitle_text, encoding="utf-8")
        filters = (
            "[0:v]split=2[bg][fg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,boxblur=20:10[blur];"
            "[fg]scale=1080:1920:force_original_aspect_ratio=decrease[main];"
            "[blur][main]overlay=(W-w)/2:(H-h)/2,fps=30,"
        )
        if subtitle_text:
            # CI paths are Linux paths without drive-letter colons.
            srt_path = subtitle_path.as_posix().replace("'", "\\'")
            filters += (
                f"subtitles='{srt_path}':"
                "force_style='FontName=Noto Sans,FontSize=26,Outline=2,"
                "Shadow=0,Alignment=2,MarginV=170'"
            )
        else:
            filters = filters[:-1]
        filters += "[outv]"
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", str(start), "-i", str(source), "-t", str(duration),
            "-filter_complex", filters, "-map", "[outv]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", "-shortest", str(output),
        ]
        subprocess.run(command, check=True, timeout=max(300, int(duration * 20)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Source gameplay video already present in the runner")
    parser.add_argument("--clips", required=True, help="JSON file containing a top-level clips array")
    parser.add_argument("--transcript", help="Module 6 transcript.json for timed captions")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--captions", action="store_true", help="Burn transcript captions into the video")
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None:
        parser.error("FFmpeg is required")
    source = Path(args.input).resolve()
    clips_file = Path(args.clips).resolve()
    out_dir = Path(args.output_dir).resolve()
    if not source.is_file() or not clips_file.is_file():
        parser.error("input video and clips JSON must exist")
    if args.captions and not args.transcript:
        parser.error("--captions requires --transcript")
    clips = json.loads(clips_file.read_text(encoding="utf-8")).get("clips", [])
    transcript = json.loads(Path(args.transcript).read_text(encoding="utf-8")) if args.transcript else []
    if not isinstance(clips, list) or not clips:
        parser.error("clips JSON must contain a non-empty clips array")

    out_dir.mkdir(parents=True, exist_ok=True)
    rendered = []
    for index, clip in enumerate(clips, start=1):
        start, end = float(clip["start_seconds"]), float(clip["end_seconds"])
        duration = end - start
        if start < 0 or duration < 15 or duration > 60:
            raise ValueError(f"Clip {index} must be 15–60 seconds with non-negative start")
        clip_id = "".join(c for c in str(clip.get("id", f"clip-{index:02}")) if c.isalnum() or c in "-_ ").strip().replace(" ", "-")
        clip_id = clip_id[:60] or f"clip-{index:02}"
        output = out_dir / f"{clip_id}.mp4"
        render(source, output, start, end, transcript, args.captions)
        rendered.append({
            "id": clip_id,
            "start_seconds": start,
            "end_seconds": end,
            "hook": str(clip.get("hook", ""))[:300],
            "output": output.name,
        })
    (out_dir / "rendered_manifest.json").write_text(
        json.dumps({"clips": rendered}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Rendered {len(rendered)} vertical clips to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

