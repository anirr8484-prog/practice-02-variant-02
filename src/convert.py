import argparse
import subprocess
import sys
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

MAX_INPUT = 16 * 1024 * 1024
MAX_OUTPUT = 24 * 1024 * 1024
TIMEOUT = 90


def avi_to_webm(path):
    """Transcode one AVI file and return WebM bytes."""
    if path.stat().st_size > MAX_INPUT:
        raise ValueError("AVI exceeds the 16 MiB limit")
    command = [
        get_ffmpeg_exe(), "-nostdin", "-v", "error", "-f", "avi",
        "-protocol_whitelist", "file,pipe", "-i", str(path.resolve()),
        "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libvpx-vp9",
        "-pix_fmt", "yuv420p", "-c:a", "libopus", "-fs", str(MAX_OUTPUT),
        "-f", "webm", "pipe:1",
    ]
    completed = subprocess.run(
        command, capture_output=True, timeout=TIMEOUT, check=False
    )
    if completed.returncode:
        raise ValueError(completed.stderr.decode(errors="replace").strip())
    if len(completed.stdout) >= MAX_OUTPUT:
        raise ValueError("WebM exceeds the 24 MiB limit")
    return completed.stdout


def main():
    parser = argparse.ArgumentParser(description="Convert AVI to WebM")
    parser.add_argument("input", type=Path)
    arguments = parser.parse_args()
    try:
        sys.stdout.buffer.write(avi_to_webm(arguments.input))
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Conversion failed: {error}\n")


if __name__ == "__main__":
    main()
