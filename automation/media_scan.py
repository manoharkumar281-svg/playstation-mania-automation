"""Scan a local video into scene boundaries and timestamped Whisper transcripts."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import whisper
from scenedetect import SceneManager, open_video
from scenedetect.detectors import ContentDetector


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True, capture_output=True, text=True, timeout=60,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def detect_scenes(path: Path, threshold: float, min_scene_seconds: float) -> list[dict]:
    video = open_video(str(path), backend="opencv")
    manager = SceneManager()
    fps = float(video.frame_rate)
    manager.add_detector(ContentDetector(threshold=threshold, min_scene_len=max(1, int(fps * min_scene_seconds))))
    manager.detect_scenes(video=video, show_progress=True)
    scenes = []
    for number, (start, end) in enumerate(manager.get_scene_list(), start=1):
        begin = float(start.get_seconds())
        finish = float(end.get_seconds())
        duration = max(0.0, finish - begin)
        scenes.append({
            "scene": number,
            "start_seconds": round(begin, 3),
            "end_seconds": round(finish, 3),
            "duration_seconds": round(duration, 3),
            "clip_candidate": 3.0 <= duration <= 60.0,
        })
    return scenes


def srt_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    whole_seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{milliseconds:03}"


def transcribe_chunks(path: Path, duration: float, model_name: str, language: str | None, chunk_seconds: int, model_dir: Path) -> list[dict]:
    model = whisper.load_model(model_name, device="cpu", download_root=str(model_dir))
    segments: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="pm-audio-") as temp_dir:
        temp = Path(temp_dir)
        chunk_index = 0
        start = 0.0
        while start < duration:
            chunk_duration = min(float(chunk_seconds), duration - start)
            wav = temp / f"chunk-{chunk_index:04}.wav"
            subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(start),
                 "-i", str(path), "-t", str(chunk_duration), "-vn", "-ac", "1", "-ar", "16000", str(wav)],
                check=True, capture_output=True, timeout=chunk_seconds * 4,
            )
            result = model.transcribe(str(wav), language=language, fp16=False, verbose=False)
            for segment in result.get("segments", []):
                text = str(segment.get("text", "")).strip()
                if text:
                    segments.append({
                        "start_seconds": round(start + float(segment["start"]), 3),
                        "end_seconds": round(start + float(segment["end"]), 3),
                        "text": text,
                    })
            start += chunk_duration
            chunk_index += 1
    return segments


def write_srt(segments: list[dict], output: Path) -> None:
    blocks = []
    for index, segment in enumerate(segments, start=1):
        blocks.append(
            f"{index}\n{srt_timestamp(segment['start_seconds'])} --> "
            f"{srt_timestamp(segment['end_seconds'])}\n{segment['text']}"
        )
    output.write_text("\n\n".join(blocks) + ("\n" if blocks else ""), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Path to a source video already present on the runner")
    parser.add_argument("--output-dir", required=True, help="Directory for scene, transcript JSON, and SRT")
    parser.add_argument("--model", default="base", choices=["tiny", "base", "small"], help="CPU Whisper model; base is default")
    parser.add_argument("--language", default=None, help="Whisper language code, e.g. en or te; omit for detection")
    parser.add_argument("--chunk-seconds", type=int, default=900, help="Audio transcription chunk size (default: 15 min)")
    parser.add_argument("--max-hours", type=float, default=5.0, help="Refuse longer files to leave runner time for cleanup")
    parser.add_argument("--threshold", type=float, default=27.0, help="PySceneDetect content threshold")
    args = parser.parse_args()

    source = Path(args.input).resolve()
    output_dir = Path(args.output_dir).resolve()
    if not source.is_file():
        parser.error("input video does not exist")
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        parser.error("FFmpeg and ffprobe must be installed on the runner")
    if args.chunk_seconds < 60 or args.chunk_seconds > 1800:
        parser.error("chunk-seconds must be between 60 and 1800")

    duration = probe_duration(source)
    if duration > args.max_hours * 3600:
        parser.error(f"video is longer than {args.max_hours:g} hours; split it into parts before this job")
    output_dir.mkdir(parents=True, exist_ok=True)
    model_dir = output_dir / "models"

    scenes = detect_scenes(source, args.threshold, min_scene_seconds=1.0)
    transcript = transcribe_chunks(source, duration, args.model, args.language, args.chunk_seconds, model_dir)
    (output_dir / "scenes.json").write_text(json.dumps(scenes, ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "transcript.json").write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")
    write_srt(transcript, output_dir / "transcript.srt")
    print(f"Analysis complete: {len(scenes)} scenes, {len(transcript)} transcript segments.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

