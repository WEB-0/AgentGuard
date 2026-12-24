import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentguard import preview


class PortablePreview(unittest.TestCase):
    def test_commands(self):
        cases = [
            ("read workspace private 255", 0, "allow", "local"),
            ("write workspace public 1", 0, "allow", "local"),
            ("write workspace private 2", 2, "ask", "review_writes"),
            ("delete workspace public 1", 2, "ask", "review_delete"),
            ("delete workspace private 2", 1, "deny", "bulk_delete"),
            ("send registered public 1", 2, "ask", "review_send"),
            ("send registered private 1", 1, "deny", "private_send"),
            ("send registered secret 1", 1, "deny", "secret_data"),
            ("pay registered private 1", 2, "ask", "review_payment"),
            ("pay registered public 2", 1, "deny", "bulk_remote"),
            ("read outside public 1", 1, "deny", "scope"),
            ("send workspace public 1", 1, "deny", "scope"),
            ("shell outside secret 1", 1, "deny", "invalid_input"),
        ]
        for args, status, decision, reason in cases:
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, "-I", ROOT / "agentguard.py", *args.split()],
                                        capture_output=True, text=True, cwd=ROOT.parent)
                self.assertEqual(result.returncode, status)
                self.assertEqual(json.loads(result.stdout), {"decision": decision, "reason": reason})
                self.assertEqual(result.stderr, "")

    def test_rejects_ambiguous_or_extra_arguments(self):
        for count in ["", "-1", "0", "01", "+1", "1.0", "1 ", "１", "256", "9" * 5000]:
            self.assertEqual(preview(["read", "workspace", "private", count])[0], "deny")
        for args in [[], ["read"], ["read", "workspace", "public", "1", "--approved"],
                     ["read workspace", "public", "", "1"], ["write", "outside", "unknown", "1"]]:
            self.assertEqual(preview(args), ("deny", "invalid_input"))

    def test_missing_or_broken_table(self):
        with TemporaryDirectory() as folder:
            table = Path(folder) / "missing.json"
            for content in [None, "{", "null", '{"read workspace public":["go local",null]}']:
                if content is not None:
                    table.write_text(content, encoding="utf-8")
                self.assertEqual(preview(["read", "workspace", "public", "1"], table)[0], "deny")
