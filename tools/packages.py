"""Stage local distribution archives. No upload, tagging or signing."""
import argparse
import hashlib
import re
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentguard import require_native_artifact

COMMON = ("LICENSE", "SECURITY.md", "agentguard.py", "diagnose.py", "policy.json",
          "examples/requests.txt", "examples/requests.jsonl", "examples/playground.html",
          "packaging/README.txt")
NATIVE = ("build/libagentguard.dylib", "include/agentguard.h", "examples/review.c")
FILES = {"preview": COMMON, "macos-arm64": COMMON + NATIVE}


def validate_version(version):
    if not re.fullmatch(r"dev|[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("expected dev or a three-part version")


def output_directory(root, version, preview_only):
    validate_version(version)
    base = root / "build" / ("preview" if preview_only else "packages")
    return base if version == "dev" else base / version


def archive_name(version, kind):
    validate_version(version)
    return f"AgentGuard-{version}-{kind}"


def member_name(source):
    return "README.txt" if source == "packaging/README.txt" else source


def package(root, output, version, *, preview_only=False):
    if not preview_only:
        require_native_artifact(root / "build/libagentguard.dylib")
    output.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output) as folder:
        stage = Path(folder)
        checksums = []
        for kind, sources in FILES.items():
            if preview_only and kind != "preview":
                continue
            name = archive_name(version, kind)
            path = stage / f"{name}.zip"
            with zipfile.ZipFile(path, "x") as archive:
                for source in sorted(sources):
                    src = root / source
                    if src.is_symlink() or not src.is_file() or not src.stat().st_size:
                        raise ValueError(f"Expected a regular nonempty file at {source}")
                    # Stored entries and a fixed epoch avoid clock and zlib differences.
                    info = zipfile.ZipInfo(f"{name}/{member_name(source)}", (1980, 1, 1, 0, 0, 0))
                    info.create_system = 3
                    info.external_attr = (0o100755 if source == "agentguard.py" else 0o100644) << 16
                    archive.writestr(info, src.read_bytes())
            checksums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
        manifest = stage / "SHA256SUMS"
        manifest.write_bytes("".join(checksums).encode("ascii"))
        for path in stage.glob("*.zip"):
            path.replace(output / path.name)
        manifest.replace(output / manifest.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="dev")
    parser.add_argument("--preview-only", action="store_true")
    args = parser.parse_args()
    output = output_directory(ROOT, args.version, args.preview_only)
    package(ROOT, output, args.version, preview_only=args.preview_only)
