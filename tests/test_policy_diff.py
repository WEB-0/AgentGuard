import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


class PolicyDiff(unittest.TestCase):
    def test_group_weights_reason_changes_and_bad_input(self):
        before = ROOT / "policy.json"
        rows = json.loads(before.read_bytes())
        with TemporaryDirectory() as folder:
            after = Path(folder) / "next.json"

            def diff(code):
                proc = subprocess.run([sys.executable, "-I", ROOT / "tools/policy_diff.py", before, after],
                                      capture_output=True)
                self.assertEqual(proc.returncode, code, proc.stderr)
                return proc.stdout

            after.write_text(json.dumps(rows, sort_keys=True))
            self.assertEqual(json.loads(diff(0))["changes"], [])
            rows["delete workspace private"] = ["ask review_send", "allow local"]
            after.write_text(json.dumps(rows))
            result = json.loads(diff(1))
            self.assertEqual(result["affected"], 255)
            self.assertEqual(result["new_allows"], 254)
            after.write_text("{}")
            self.assertEqual(diff(2), b"")
