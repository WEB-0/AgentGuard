"""Exercise an existing trusted library on its target host without rebuilding."""
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentguard import native_path


def check_library(lib):
    if lib.is_symlink() or not lib.is_file() or not lib.stat().st_size:
        raise SystemExit("Expected a nonempty native library under build/")
    if os.path.lexists(f"{lib}.axioms"):
        raise SystemExit("Unexpected assumption sidecar")


def main():
    lib = native_path()
    check_library(lib)

    def run(*args):
        subprocess.run(args, check=True, cwd=ROOT)

    if sys.platform == "darwin":
        run("codesign", "--verify", "--strict", lib)
    with tempfile.TemporaryDirectory(dir=lib.parent) as folder:
        binary = Path(folder) / "matrix"
        run(*shlex.split(os.environ.get("CC", "cc")), "-O3", "-std=c17", "-Wall", "-Wextra", "-Werror",
            "-Iinclude", "tests/matrix.c", lib, "-Xlinker", "-rpath", "-Xlinker", lib.parent, "-o", binary)
        run(binary)
    run(sys.executable, "-I", "tests/native_cli.py")
    run(sys.executable, "-I", "tools/snapshot.py", lib, "--check", "policy.json")


if __name__ == "__main__":
    main()
