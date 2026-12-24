"""Publish only a fresh, checked native artifact. Run through the Makefile."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def build(destination, command):
    if os.path.lexists(f"{destination}.axioms"):
        raise SystemExit(f"Unexpected assumption file for {destination}. Inspect it before rebuilding.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        candidate = Path(folder) / destination.name
        # The proof driver derives theorem names from the crate, not the target.
        subprocess.run([*command, "--work", Path(folder) / "proofs", candidate], check=True)
        if (not candidate.is_file() or candidate.is_symlink() or not candidate.stat().st_size
                or os.path.lexists(f"{candidate}.axioms")):
            raise SystemExit("Expected a fresh nonempty library without an axioms file")
        if destination.suffix == ".dylib":
            subprocess.run(["codesign", "--verify", "--strict", candidate], check=True)
        candidate.replace(destination)


if __name__ == "__main__":
    build(Path(sys.argv[1]), sys.argv[2:])
