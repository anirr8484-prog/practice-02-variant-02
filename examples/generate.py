import subprocess
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

SAMPLES = ("red", "green", "blue", "white")


def generate(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for index, color in enumerate(SAMPLES, 1):
        output = directory / f"{index}-{color}.avi"
        subprocess.run(
            [get_ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i",
             f"color={color}:size=64x48:rate=5:duration=1",
             "-c:v", "mpeg4", str(output)],
            check=True,
        )


if __name__ == "__main__":
    generate(Path("samples"))
