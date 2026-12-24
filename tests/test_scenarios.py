import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


class ScenarioRunner(unittest.TestCase):
    def test_examples_and_exit_codes(self):
        def run(path):
            return subprocess.run([sys.executable, "-I", ROOT / "tools/scenarios.py", path],
                                  text=True, capture_output=True, timeout=10)

        self.assertEqual(run(ROOT / "examples/scenarios.txt").returncode, 0)
        with TemporaryDirectory() as folder:
            path = Path(folder, "cases.txt")
            path.write_bytes(b"read workspace public 1 allow local\ndelete workspace public 1 allow local\n")
            result = run(path)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Line 2", result.stderr)
            self.assertIn("ask review_delete", result.stderr)
            for bad in (b"", b"private-example workspace public 1 allow local",
                        b"read workspace public 1 allow unknown", b"read workspace public 0 deny scope"):
                path.write_bytes(bad)
                result = run(path)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("private-example", result.stderr + result.stdout)
