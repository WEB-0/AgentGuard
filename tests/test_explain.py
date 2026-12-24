import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentguard import EXPLANATIONS, RULES


def run_cli(*args):
    return subprocess.run([sys.executable, "-I", ROOT / "agentguard.py", *args],
                          capture_output=True, encoding="utf-8")


class Explanations(unittest.TestCase):
    def test_all_reasons_have_both_languages(self):
        extra = {"table_error", "native_error", "review_replace", "read_only", "mixed_operation",
                 "count_overflow", "incomplete_operation", "write_mode_required"}
        self.assertEqual(set(EXPLANATIONS), set(RULES) | extra)
        for en, ko in EXPLANATIONS.values():
            self.assertTrue(en.strip() and ko.strip() and en != ko)

    def test_only_the_explanation_changes(self):
        for action in ("read", "delete", "send"):
            args = [action, "workspace", "public", "1"]
            plain = run_cli(*args)
            base = json.loads(plain.stdout)
            for language in ("en", "ko"):
                result = run_cli("--explain", language, *args)
                self.assertEqual(result.returncode, plain.returncode)
                payload = json.loads(result.stdout)
                self.assertTrue(payload.pop("explanation"))
                self.assertEqual(payload, base)

    def test_invalid_flags_and_no_reflection(self):
        for flags in (["--explain", "xx"], ["--explain", "ko", "--explain", "en"]):
            self.assertEqual(run_cli(*flags, "read", "workspace", "public", "1").returncode, 1)
        bad = run_cli("--explain", "ko", "sensitive-example", "workspace", "public", "1")
        self.assertEqual(bad.returncode, 1)
        self.assertNotIn("sensitive-example", bad.stdout + bad.stderr)
        self.assertIn("건수", json.loads(bad.stdout)["explanation"])
