import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.verified_build import build


class VerifiedBuild(unittest.TestCase):
    def test_no_reuse_of_old_output_on_failure(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "library.so"
            path.write_bytes(b"previous")
            for failure in ("crash", "missing", "empty", "axioms"):
                def prover(args, check):
                    candidate = args[-1]
                    if failure == "crash":
                        raise subprocess.CalledProcessError(2, args)
                    if failure == "empty":
                        candidate.touch()
                    if failure == "axioms":
                        candidate.write_bytes(b"unchecked")
                        Path(f"{candidate}.axioms").touch()
                with self.subTest(failure=failure), patch("subprocess.run", prover):
                    with self.assertRaises((SystemExit, subprocess.CalledProcessError)):
                        build(path, ["prover"])
                    self.assertEqual(path.read_bytes(), b"previous")
                    self.assertEqual(list(path.parent.iterdir()), [path])

    def test_rejects_existing_sidecar_and_failed_signature(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "library.dylib"
            sidecar = Path(f"{path}.axioms")
            sidecar.touch()
            with patch("subprocess.run") as run, self.assertRaises(SystemExit):
                build(path, ["prover"])
            run.assert_not_called()
            sidecar.unlink()
            sidecar.symlink_to("missing")
            with patch("subprocess.run") as run, self.assertRaises(SystemExit):
                build(path, ["prover"])
            run.assert_not_called()
            sidecar.unlink()

            def run_command(args, check):
                if args[0] == "prover":
                    args[-1].write_bytes(b"candidate")
                else:
                    raise subprocess.CalledProcessError(1, args)
            with patch("subprocess.run", run_command), self.assertRaises(subprocess.CalledProcessError):
                build(path, ["prover"])
            self.assertFalse(path.exists())

    def test_proof_intermediates_are_per_invocation(self):
        workspaces = []

        def prover(args, check):
            self.assertEqual(args.count("--work"), 1)
            work = args[args.index("--work") + 1]
            work.mkdir()
            (work / "agentguard.theorem").write_bytes(b"test")
            workspaces.append(work)
            args[-1].write_bytes(b"library")

        with TemporaryDirectory() as folder, patch("subprocess.run", prover):
            output = Path(folder) / "library.so"
            for _ in range(2):
                build(output, ["driver", "input.rt"])
                self.assertFalse(workspaces[-1].exists())
            self.assertEqual(len(set(workspaces)), 2)

    def test_runtime_check_requires_standalone_artifact(self):
        from tools.check_native import check_library
        with TemporaryDirectory() as folder:
            lib = Path(folder) / "library.so"
            with self.assertRaises(SystemExit):
                check_library(lib)
            lib.touch()
            with self.assertRaises(SystemExit):
                check_library(lib)
            lib.write_bytes(b"test")
            check_library(lib)
            Path(f"{lib}.axioms").symlink_to("missing")
            with self.assertRaises(SystemExit):
                check_library(lib)
