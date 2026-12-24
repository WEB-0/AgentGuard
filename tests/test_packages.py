import hashlib
import sys
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.packages import FILES, package


class Packages(unittest.TestCase):
    def test_repeatable_allowlisted_archives(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for source in (*FILES["macos-arm64"], ".toolchain/cache", "build/unrelated"):
                path = root / source
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(source.encode())
            output = root / "out"
            package(root, output, "dev")
            manifest = (output / "SHA256SUMS").read_bytes()
            package(root, output, "dev")
            self.assertEqual((output / "SHA256SUMS").read_bytes(), manifest)
            self.assertEqual(len(manifest.splitlines()), 2)
            for line in manifest.decode().splitlines():
                digest, name = line.split()
                self.assertEqual(hashlib.sha256((output / name).read_bytes()).hexdigest(), digest)
                with zipfile.ZipFile(output / name) as archive:
                    names = [n.split("/", 1)[1] for n in archive.namelist()]
                    self.assertNotIn(".toolchain/cache", names)
                    self.assertNotIn("build/unrelated", names)
                    self.assertIn("README.txt", names)
                    self.assertEqual("build/libagentguard.dylib" in names, "macos-arm64" in name)
            with self.assertRaises(ValueError):
                package(root, output, "../bad")
            sidecar = root / "build/libagentguard.dylib.axioms"
            sidecar.symlink_to("missing")
            with self.assertRaisesRegex(ValueError, "sidecar"):
                package(root, output, "dev")
            sidecar.unlink()
            (root / "LICENSE").unlink()
            with self.assertRaises(ValueError):
                package(root, output, "dev")
            self.assertEqual((output / "SHA256SUMS").read_bytes(), manifest)

    def test_validation_rejects_drift_before_running_any_code(self):
        from tools.check_packages import unpack
        with TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "out"
            for source in FILES["macos-arm64"]:
                path = root / source
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(source.encode())
            package(root, output, "dev")
            copies = unpack(root, output, root / "copies", "dev")
            self.assertEqual((copies["preview"] / "agentguard.py").read_bytes(), b"agentguard.py")
            (root / "agentguard.py").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "differs from local build"):
                unpack(root, output, root / "drift", "dev")
            (output / "SHA256SUMS").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "checksums"):
                unpack(root, output, root / "bad", "dev")

    def test_preview_alone_needs_no_compiler_artifacts(self):
        from tools.check_packages import unpack
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for source in FILES["preview"]:
                path = root / source
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / source).read_bytes())
            package(root, root / "out", "dev", preview_only=True)
            copies = unpack(root, root / "out", root / "copies", "dev", preview_only=True)
            self.assertEqual(list(copies), ["preview"])
            self.assertFalse((copies["preview"] / "build").exists())
            self.assertEqual((copies["preview"] / "policy.json").read_bytes(), (ROOT / "policy.json").read_bytes())

    def test_archive_mode_drift_and_late_sidecar(self):
        from tools.check_packages import unpack
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for source in FILES["macos-arm64"]:
                path = root / source
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
            output = root / "out"
            package(root, output, "dev")
            (root / "build/libagentguard.dylib.axioms").touch()
            with self.assertRaisesRegex(ValueError, "sidecar"):
                unpack(root, output, root / "copies", "dev")
            package(root, output, "dev", preview_only=True)
            path = output / "AgentGuard-dev-preview.zip"
            with zipfile.ZipFile(path) as source_zip:
                files = [(entry, source_zip.read(entry)) for entry in source_zip.infolist()]
            with zipfile.ZipFile(path, "w") as changed:
                for entry, data in files:
                    if entry.filename.endswith("/agentguard.py"):
                        entry.external_attr = 0o100644 << 16
                    changed.writestr(entry, data)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            (output / "SHA256SUMS").write_bytes(f"{digest}  {path.name}\n".encode())
            with self.assertRaisesRegex(ValueError, "permissions"):
                unpack(root, output, root / "copies", "dev", preview_only=True)

    def test_versioned_outputs_do_not_displace_an_earlier_manifest(self):
        from tools.packages import output_directory
        with TemporaryDirectory() as folder:
            base = Path(folder)
            first = output_directory(base, "1.0.0", True)
            package(ROOT, first, "1.0.0", preview_only=True)
            manifest = (first / "SHA256SUMS").read_bytes()
            second = output_directory(base, "1.1.0", True)
            package(ROOT, second, "1.1.0", preview_only=True)
            self.assertEqual(manifest, (first / "SHA256SUMS").read_bytes())
            self.assertNotEqual(manifest, (second / "SHA256SUMS").read_bytes())
            self.assertEqual(output_directory(base, "dev", False), base / "build/packages")
            with self.assertRaises(ValueError):
                output_directory(base, "../bad", False)
