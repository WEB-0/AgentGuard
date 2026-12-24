import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


class Installation(unittest.TestCase):
    def test_diagnostics_are_offline_and_report_failures_separately(self):
        with TemporaryDirectory() as folder:
            for name in ("diagnose.py", "agentguard.py", "policy.json"):
                shutil.copy(ROOT / name, folder)

            def run(*flags):
                result = subprocess.run([sys.executable, "-I", "diagnose.py", *flags],
                                        cwd=folder, capture_output=True, timeout=10)
                self.assertFalse(result.stderr)
                self.assertNotIn(folder, result.stdout.decode())
                return result.returncode, json.loads(result.stdout)

            code, report = run()
            self.assertEqual(code, 0)
            self.assertTrue(report["ok"])
            self.assertEqual(run("--native"), (1, {"ok": False, "error": "native_error"}))
            Path(folder, "policy.json").write_text("{}")
            self.assertEqual(run(), (1, {"ok": False, "error": "preview_check_failed"}))
