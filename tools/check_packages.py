"""Validate the two local ZIPs against a trusted build, then test extracted copies."""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from packages import FILES, ROOT, archive_name, member_name, output_directory
from agentguard import require_native_artifact


def unpack(root, output, folder, version, *, preview_only=False):
    if not preview_only:
        require_native_artifact(root / "build/libagentguard.dylib")
    kinds = ("preview",) if preview_only else FILES
    archives = {kind: archive_name(version, kind) for kind in kinds}
    lines = []
    for name in archives.values():
        path = output / f"{name}.zip"
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        lines.append(f"{digest}  {path.name}\n")
    if (output / "SHA256SUMS").read_bytes() != "".join(lines).encode("ascii"):
        raise ValueError("archive checksums differ")

    for kind, name in archives.items():
        with zipfile.ZipFile(output / f"{name}.zip") as archive:
            expected = {f"{name}/{member_name(src)}": src for src in FILES[kind]}
            if sorted(archive.namelist()) != sorted(expected):
                raise ValueError("unexpected archive layout")
            for member, source in expected.items():
                src = root / source
                if src.is_symlink() or not src.is_file():
                    raise ValueError(f"invalid source at {source}")
                info = archive.getinfo(member)
                mode = 0o100755 if source == "agentguard.py" else 0o100644
                if info.create_system != 3 or info.external_attr >> 16 != mode:
                    raise ValueError(f"unexpected archive permissions at {source}")
                data = src.read_bytes()
                if not data or info.file_size != len(data) or archive.read(member) != data:
                    raise ValueError(f"archive differs from local build at {source}")
                archive.extract(member, folder)
    return {kind: folder / name for kind, name in archives.items()}


def smoke(folder, native):
    options = ["--native"] if native else []
    output = subprocess.check_output([sys.executable, "-I", "diagnose.py", *options], cwd=folder, timeout=30)
    if json.loads(output).get("ok") is not True:
        raise RuntimeError("installation check failed")
    def cli(args, code, expected, data=None):
        run = subprocess.run([sys.executable, "-I", "agentguard.py", *args.split()], cwd=folder,
                             capture_output=True, input=data, timeout=20)
        if run.returncode != code or run.stderr:
            raise RuntimeError(f"unexpected CLI exit or diagnostics for {args}")
        rows = [json.loads(line) for line in run.stdout.splitlines()]
        if [(r["decision"], r["reason"]) for r in rows] != expected:
            raise RuntimeError(f"unexpected CLI decisions for {args}")

    cli("read workspace public 1", 0, [("allow", "local")])
    cli("--batch", 1, [("allow", "local"), ("ask", "review_delete"), ("deny", "private_send")],
        (folder / "examples/requests.txt").read_bytes())
    mode = "--native " if native else ""
    cli(mode + "--batch --aggregate", 1, [("deny", "bulk_delete")],
        b"delete workspace public 1\ndelete workspace private 1\n")
    cli(mode + "--read-only write workspace private 1", 1, [("deny", "read_only")])
    cli(mode + "--jsonl --explain ko", 1,
        [("allow", "local"), ("ask", "review_delete"), ("deny", "secret_data")],
        (folder / "examples/requests.jsonl").read_bytes())
    if native:
        cli("--native replace workspace private 1", 2, [("ask", "review_replace")])
        subprocess.run(["cc", "-Iinclude", "examples/review.c", "-Lbuild", "-lagentguard",
                        "-Wl,-rpath,@executable_path/build", "-o", "review"], cwd=folder, check=True)
        subprocess.run(["./review"], cwd=folder, check=True)
    else:
        cli("--native read workspace public 1", 1, [("deny", "native_error")])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="dev")
    parser.add_argument("--preview-only", action="store_true")
    args = parser.parse_args()
    output = output_directory(ROOT, args.version, args.preview_only)
    with tempfile.TemporaryDirectory() as folder:
        copies = unpack(ROOT, output, Path(folder), args.version, preview_only=args.preview_only)
        if not args.preview_only:
            subprocess.run(["codesign", "--verify", "--strict",
                            copies["macos-arm64"] / "build/libagentguard.dylib"], check=True)
        for kind, copy in copies.items():
            smoke(copy, kind == "macos-arm64")
            print(f"{kind} passed extracted package checks")


if __name__ == "__main__":
    main()
