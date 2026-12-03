"""Build an 8–15 minute landscape highlight video from selected source moments."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path


def run(command: list[str], timeout: int = 3600) -> None:
    subprocess.run(command, check=True, timeout=timeout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--clips", required=True, help="JSON with clips array of start_seconds/end_seconds/title")
    parser.add_argument("--output", required=True)
    parser.add_argument("--min-minutes", type=float, default=8)
    parser.add_argument("--max-minutes", type=float, default=15)
    args = parser.parse_args()
    if not shutil.which("ffmpeg"):
        parser.error("FFmpeg is required")
    source, manifest, output = Path(args.input).resolve(), Path(args.clips).resolve(), Path(args.output).resolve()
    if not source.is_file() or not manifest.is_file():
        parser.error("source video and clip manifest must exist")
    clips = json.loads(manifest.read_text(encoding="utf-8")).get("clips", [])
    if not clips:
        parser.error("clip manifest has no clips")
    total = sum(float(item["end_seconds"]) - float(item["start_seconds"]) for item in clips)
    if total < args.min_minutes * 60 or total > args.max_minutes * 60:
        parser.error(f"selected moments total {total / 60:.1f} min; target is {args.min_minutes:g}–{args.max_minutes:g} min")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pm-long-") as temp_name:
        temp = Path(temp_name)
        parts = []
        chapters = []
        cursor = 0.0
        for index, clip in enumerate(clips, start=1):
            start, end = float(clip["start_seconds"]), float(clip["end_seconds"])
            duration = end - start
            if start < 0 or duration < 3 or duration > 300:
                raise ValueError(f"clip {index} must be 3–300 seconds with non-negative start")
            part = temp / f"part-{index:04}.mp4"
            run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(start),
                "-i", str(source), "-t", str(duration), "-vf",
                "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,setsar=1",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", str(part),
            ], timeout=max(300, int(duration * 15)))
            parts.append(part)
            chapters.append({
                "title": str(clip.get("title", f"Highlight {index}"))[:100],
                "start_seconds": round(cursor, 3),
                "end_seconds": round(cursor + duration, 3),
                "source_start_seconds": start,
                "source_end_seconds": end,
            })
            cursor += duration

        concat_list = temp / "concat.txt"
        concat_list.write_text("".join(f"file '{part.as_posix()}'\n" for part in parts), encoding="utf-8")
        run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list), "-c", "copy", "-movflags", "+faststart", str(output),
        ])

    (output.with_suffix(".chapters.json")).write_text(json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Created {output} ({total / 60:.1f} minutes, {len(chapters)} chapters)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

