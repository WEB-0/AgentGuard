"""Run after the native library is built, via make verify."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

CLI = Path(__file__).resolve().parents[1] / "agentguard.py"


class NativeCLI(unittest.TestCase):
    def test_documented_native_examples(self):
        sys.path.insert(0, str(CLI.parent / "tests"))
        from test_docs import check_examples
        check_examples(self, native=True)

    def test_jsonl_write_mode(self):
        proc = subprocess.run([sys.executable, "-I", CLI, "--native", "--jsonl"],
                              input=b'{"action":"replace","target":"workspace","label":"public","count":1}',
                              capture_output=True)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["reason"], "review_replace")

    def test_batch_uses_native_write_modes(self):
        proc = subprocess.run([sys.executable, "-I", CLI, "--native", "--batch"],
                              input="create workspace private 1\nreplace workspace private 1\n",
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual([json.loads(line)["reason"] for line in proc.stdout.splitlines()],
                         ["local", "review_replace"])

    def test_write_modes_and_existing_denials(self):
        with TemporaryDirectory() as folder:
            for args, code, decision, reason in (
                ("create workspace private 1", 0, "allow", "local"),
                ("replace workspace private 1", 2, "ask", "review_replace"),
                ("create workspace public 2", 2, "ask", "review_writes"),
                ("replace workspace secret 1", 1, "deny", "secret_data"),
                ("replace outside public 1", 1, "deny", "scope"),
                ("send registered public 1", 2, "ask", "review_send"),
                ("create workspace private 257", 1, "deny", "invalid_input"),
            ):
                with self.subTest(args=args):
                    proc = subprocess.run([sys.executable, "-I", CLI, "--native", *args.split()],
                                          cwd=folder, text=True, capture_output=True)
                    self.assertEqual(proc.returncode, code, proc.stderr)
                    self.assertEqual(json.loads(proc.stdout), {"decision": decision, "reason": reason})


if __name__ == "__main__":
    unittest.main()
