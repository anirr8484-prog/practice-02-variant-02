import base64
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time

from src.convert import MAX_INPUT, TIMEOUT

MAX_ARGUMENT = (MAX_INPUT + 2) // 3 * 4
SUBPROCESS_GRACE = 5


def run_converter(argument):
    """Execute the CLI with decoded AVI data in a temporary directory."""
    if len(argument) > MAX_ARGUMENT:
        raise ValueError("AVI exceeds the 16 MiB limit")
    data = base64.b64decode(argument, validate=True)
    with TemporaryDirectory() as directory:
        path = Path(directory) / "input.avi"
        path.write_bytes(data)
        result = subprocess.run(
            [sys.executable, "-m", "src.convert", str(path)],
            capture_output=True, timeout=TIMEOUT + SUBPROCESS_GRACE,
            check=False,
        )
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip())
    return base64.b64encode(result.stdout).decode("ascii")


def test_converter(argument):
    """Return a deterministic result without calling FFmpeg."""
    return argument


def make_reply(instruction, converter):
    reply = dict(
        id=instruction["id"], instruction=instruction["id"],
        created=int(time()), stage="done", response="", error="", cache_hit=0,
    )
    try:
        reply["response"] = converter(instruction["argument"])
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        reply.update(stage="error", error=str(error))
    return reply


def execute(store, instruction, converter):
    instruction = dict(instruction, launched=int(time()), stage="processing")
    store.put("instruction", instruction)
    reply = make_reply(instruction, converter)
    store.finish(instruction, reply)
