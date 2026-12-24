"""Detect drift in the locally bootstrapped Rattle port before invoking it."""
import hashlib
import subprocess
import sys
from pathlib import Path

REVISION = "23e1d86d50aeb44bf79bbd6028bfda08609e6bea"
DIGESTS = {
    "rattle": "d495e2714fe033d5f216598cbd0d5310f93709d8720b687519ecd0c218fd68c6",
    "libantt_facade.dylib": "6cb1bdf3f3be88c7c9ae2adb16c582df4b65dbbc1b25bda87eb5c8999c32101e",
}


def check(root):
    for name, expected in DIGESTS.items():
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise SystemExit(f"Expected a local toolchain file at {path}")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise SystemExit(f"Unexpected digest for {path}")
    source = root / "src"
    if not (source / ".git").is_dir():
        raise SystemExit("Expected the bootstrapped source checkout")

    def git(*args):
        return subprocess.check_output(["git", "-C", source, *args], text=True).strip()

    if git("rev-parse", "HEAD") != REVISION or git("status", "--porcelain", "--untracked-files=normal"):
        raise SystemExit("Toolchain sources differ from the pinned revision. Inspect before rebuilding.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
