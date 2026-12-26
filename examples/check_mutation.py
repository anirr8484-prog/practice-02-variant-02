"""Run MBT against a temporary broken client, leaving the project unchanged."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory(prefix="avi-webm-mutation-") as temporary:
        target = Path(temporary)
        for name in ("src", "tests"):
            shutil.copytree(root / name, target / name,
                            ignore=shutil.ignore_patterns("__pycache__"))
        path = target / "src/client.py"
        source = path.read_text()
        original = 'return self.request("GET", "/api/show-report")'
        if source.count(original) != 1:
            raise RuntimeError("Cannot locate the unmodified report method")
        path.write_text(source.replace(original, "return []"))
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/test_http_model.py::TestHTTP",
             "-q", "--tb=short", "--disable-warnings"], cwd=target,
            capture_output=True, text=True, check=False,
        )
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        if result.returncode != 1 or "Failing test case" not in result.stdout:
            raise RuntimeError("Expected a minimized Hypothesis failure")
        print("Mutation detected; original client is unchanged.")


if __name__ == "__main__":
    main()
