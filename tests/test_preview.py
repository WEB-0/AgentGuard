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

    def test_malformed_table_fails_closed_even_outside_selected_cell(self):
        raw = (ROOT / "policy.json").read_text(encoding="utf-8")
        args = ["read", "workspace", "public", "1"]
        with TemporaryDirectory() as folder:
            table = Path(folder, "policy.json")
            for content in [
                raw.replace("allow local", "allow secret_data", 1),
                raw.replace("deny bulk_remote", "deny made_up"),
                raw.replace('"deny bulk_delete"', 'null'),
                raw.replace("pay outside private", "other outside private"),
                raw.replace("{", '{"read workspace public": [],', 1),
                "[" * 2000 + "]" * 2000, raw + " " * 16384,
            ]:
                with self.subTest(sample=content[:45]):
                    table.write_text(content, encoding="utf-8")
                    self.assertEqual(preview(args, table), ("deny", "table_error"))

    def test_bad_api_types_never_reach_the_table(self):
        for args in (None, "read", [None, "workspace", "private", "1"],
                     ["read", "workspace", "public", 1], ["pay", "outside", "public", True]):
            self.assertEqual(preview(args), ("deny", "invalid_input"))

    def test_native_mode_never_silently_falls_back(self):
        from unittest.mock import patch
        from agentguard import native_preview
        with patch("agentguard.native_path", side_effect=OSError):
            self.assertEqual(native_preview("read workspace public 1".split()), ("deny", "native_error"))
        self.assertEqual(preview("replace workspace public 1".split()), ("deny", "invalid_input"))

    def test_reordered_table_and_substituted_answer(self):
        rows = json.loads((ROOT / "policy.json").read_text(encoding="utf-8"))
        args = "send registered secret 1".split()
        with TemporaryDirectory() as folder:
            table = Path(folder, "policy.json")
            table.write_text(json.dumps(rows, sort_keys=True), encoding="ascii")
            self.assertEqual(preview(args, table), ("deny", "secret_data"))
            rows["send registered secret"][0] = "allow local"
            table.write_text(json.dumps(rows), encoding="ascii")
            self.assertEqual(preview(args, table), ("deny", "table_error"))
