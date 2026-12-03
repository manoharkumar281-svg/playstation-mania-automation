"""Free offline text-to-speech helper for English and Telugu scripts."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

VOICES = {"en": "en-us", "te": "te"}
MAX_CHARS = 4000


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=VOICES, required=True, help="en for English or te for Telugu")
    parser.add_argument("--text", required=True, help="Text to synthesize; keep it short enough for a single clip")
    parser.add_argument("--output", required=True, help="Destination WAV path")
    parser.add_argument("--speed", type=int, default=145, help="Speech speed (default: 145 words/minute)")
    args = parser.parse_args()

    if not args.text.strip():
        parser.error("--text cannot be empty")
    if len(args.text) > MAX_CHARS:
        parser.error(f"--text must be {MAX_CHARS} characters or fewer")
    if not 80 <= args.speed <= 220:
        parser.error("--speed must be between 80 and 220")
    executable = shutil.which("espeak-ng")
    if not executable:
        print("eSpeak NG is missing. Install it with: sudo apt-get install espeak-ng", file=sys.stderr)
        return 2

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [executable, "-v", VOICES[args.language], "-s", str(args.speed), "-w", str(output), args.text],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=180,
        )
    except subprocess.CalledProcessError:
        print("eSpeak NG could not synthesize the selected language/text.", file=sys.stderr)
        return 1
    except subprocess.TimeoutExpired:
        print("eSpeak NG exceeded the 180-second limit.", file=sys.stderr)
        return 1

    if not output.is_file() or output.stat().st_size == 0:
        print("TTS produced no audio file.", file=sys.stderr)
        return 1
    print(f"Created WAV audio: {output} ({output.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

