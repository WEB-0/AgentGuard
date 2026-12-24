"""Run after the native library is built, via make verify."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

CLI = Path(__file__).resolve().parents[1] / "agentguard.py"


class NativeCLI(unittest.TestCase):
    def test_native_report_classification(self):
        sys.path.insert(0, str(CLI.parent))
        from agentguard import Evaluator
        session = Evaluator(native=True)
        for labels, expected in ((["public", "public"], "review_send"),
                                 (["public", "private"], "private_send"),
                                 (["unknown"], "secret_data")):
            self.assertEqual(session.check_derived("send", "registered", labels, 1).reason, expected)

    def test_native_and_preview_agree_on_inspection(self):
        from itertools import product
        sys.path.insert(0, str(CLI.parent))
        from agentguard import ACTIONS, TARGETS, LABELS, Evaluator

        native = Evaluator(native=True, read_only=True)
        preview = Evaluator(read_only=True)
        for a, t, label, n in product(ACTIONS, TARGETS, LABELS, range(1, 256)):
            args = [a, t, label, str(n)]
            self.assertEqual(native(args), preview(args), args)

    def test_aggregation_agrees_with_two_part_rattle_entry_point(self):
        import ctypes as c
        from itertools import product
        sys.path.insert(0, str(CLI.parent))
        from agentguard import ACTIONS, TARGETS, LABELS, EFFECTS, Evaluator, Native, native_path

        decide = Native(native_path()).lib.agentguard_decide_parts
        decide.argtypes = [c.c_uint64] * 6
        decide.restype = c.c_uint8
        sizes = (1, 2, 3, 127, 128, 254, 255)
        native, preview = Evaluator(native=True), Evaluator()
        for a, t, l, r, m, n in product(ACTIONS, TARGETS, LABELS, LABELS, sizes, sizes):
            parts = [[a, t, l, str(m)], [a, t, r, str(n)]]
            result = native.operation(parts)
            self.assertEqual(result, preview.operation(parts), parts)
            effect = decide(ACTIONS.index(a) + 1, TARGETS.index(t) + 1,
                            LABELS.index(l) + 1, m, LABELS.index(r) + 1, n)
            self.assertEqual(result[0], EFFECTS[effect], parts)

    def test_explicit_write_intent(self):
        sys.path.insert(0, str(CLI.parent))
        from agentguard import Evaluator
        session = Evaluator(native=True, require_write_mode=True)
        for action, reason in (("create", "local"), ("replace", "review_replace"),
                               ("write", "write_mode_required")):
            self.assertEqual(session.check(action, "workspace", "private", 1).reason, reason)
            self.assertEqual(session.check(action, "workspace", "secret", 1).reason, "secret_data")

    def test_native_write_modes_in_restricted_sessions(self):
        for mode in ("create", "replace"):
            row = f"{mode} workspace private 1\n"
            for flags, status, reason in ((["--read-only"], 1, "read_only"),
                                          ([], 2, "review_replace" if mode == "replace" else "review_writes")):
                proc = subprocess.run([sys.executable, "-I", CLI, "--native", "--batch", "--aggregate", *flags],
                                      input=row * 2, text=True, capture_output=True, timeout=10)
                self.assertEqual(proc.returncode, status, proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["reason"], reason)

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
