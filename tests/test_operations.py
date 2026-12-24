import json
import sys
import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from agentguard import ACTIONS, LABELS, TARGETS, Decision, Evaluator, batch_requests, check, check_parts
from test_batch import batch


class Operations(unittest.TestCase):
    def test_full_count_and_highest_label_across_multiple_parts(self):
        parts = [("public", 1), ("private", 1)]
        for action, target, decision, reason in (
                ("delete", "workspace", "deny", "bulk_delete"),
                ("write", "workspace", "ask", "review_writes"),
                ("read", "workspace", "allow", "local"),
                ("pay", "registered", "deny", "bulk_remote"),
                ("send", "registered", "deny", "private_send")):
            for ordered in (parts, parts[::-1]):
                self.assertEqual(check_parts(action, target, ordered), Decision(decision, reason))
            self.assertEqual(check_parts(action, target, parts + [("secret", 1)]).reason, "secret_data")
        self.assertEqual(check_parts("write", "workspace", parts, read_only=True).reason, "read_only")
        self.assertTrue(check_parts("read", "workspace", parts + [("private", 253)]).allowed)
        self.assertEqual(check_parts("read", "workspace", parts + [("private", 254)]).reason, "count_overflow")

    def test_bad_parts_never_authorize_a_valid_prefix(self):
        for parts in ([], None, 3, [("public", 1), ()], [("public", 1), "bad"],
                      [("private", True)], [("public", "1")], [("public", 0)], [("public", 256)],
                      [("unknown", 1)], [("public", 1)] * 256):
            self.assertFalse(check_parts("read", "workspace", parts))
        for option in (0, 1, None, "false"):
            self.assertEqual(check("read", "workspace", "public", 1, read_only=option).reason,
                             "invalid_input")

    def test_aggregation_is_explicit_and_emits_one_answer(self):
        data = b"delete workspace public 1\ndelete workspace private 1\n"
        self.assertEqual([r["decision"] for r in batch(data)[1]], ["ask", "ask"])
        self.assertEqual(batch(data, "--aggregate"), (1, [{"decision": "deny", "reason": "bulk_delete"}]))
        rows = [dict(action="write", target="workspace", label=label, count=1)
                for label in ("public", "private")]
        data = b"\n".join(json.dumps(row).encode() for row in rows)
        code, rows = batch(data, "--aggregate", "--explain", "ko", mode="--jsonl")
        self.assertEqual((code, len(rows), rows[0]["reason"]), (2, 1, "review_writes"))
        self.assertIn("파일", rows[0]["explanation"])

    def test_aggregate_rejects_mixed_malformed_and_overflowing_input(self):
        valid = b"read workspace private 1\n"
        for tail, reason in ((b"write workspace private 1", "mixed_operation"),
                             (b"read outside private 1", "mixed_operation"),
                             (b"read workspace public 255\n" + valid, "count_overflow"),
                             (b"\n", "invalid_input"), (b"\xff\n", "invalid_input"),
                             (b"x" * 4100 + valid, "invalid_input")):
            self.assertEqual(batch(valid + tail, "--aggregate"), (1, [{"decision": "deny", "reason": reason}]))
        self.assertEqual(batch(b"", "--aggregate")[0], 1)
        for flag in ("--stop-on-block", "--summary", "--aggregate", "--jsonl"):
            self.assertEqual(batch(valid, "--aggregate", flag)[0], 1)

    def test_failed_stream_cannot_commit_a_partial_result(self):
        stream = Mock()
        stream.readline.side_effect = [b"read workspace public 1\n", OSError("interrupted")]
        evaluate = Evaluator()
        self.assertEqual(evaluate.operation(batch_requests(stream)), ("deny", "invalid_input"))
        self.assertEqual(evaluate(["read", "workspace", "public", "1"]), ("allow", "local"))

    def test_inspection_cannot_approve_or_ask_for_side_effects(self):
        evaluate = Evaluator(read_only=True)
        for a, t, label, n in product(ACTIONS, TARGETS, LABELS, ("1", "2", "255")):
            allowed = a == "read" and t == "workspace" and label != "secret"
            self.assertEqual(evaluate([a, t, label, n])[0], "allow" if allowed else "deny")
        self.assertEqual(check("write", "workspace", "secret", 1, read_only=True).reason, "secret_data")
        data = b"write workspace private 1\nread workspace public 1"
        self.assertEqual(batch(data, "--read-only", "--summary")[1][0]["reasons"], {"local": 1, "read_only": 1})
        self.assertEqual(batch(data, "--read-only", "--stop-on-block"),
                         (1, [{"decision": "deny", "reason": "read_only"}]))

    def test_invalid_native_artifacts_never_reach_the_loader(self):
        with TemporaryDirectory() as folder, patch("ctypes.CDLL") as loader:
            lib = Path(folder, "library")
            link = Path(folder, "link")
            link.symlink_to(lib)
            lib.write_bytes(b"example")
            sidecar = Path(f"{lib}.axioms")
            for path in (link, lib):
                if path == lib:
                    sidecar.touch()
                with patch("agentguard.native_path", return_value=path):
                    self.assertEqual(check("read", "workspace", "public", 1, native=True).reason, "native_error")
            sidecar.unlink()
            sidecar.symlink_to("missing")
            with patch("agentguard.native_path", return_value=lib):
                self.assertFalse(check("read", "workspace", "public", 1, native=True))
            loader.assert_not_called()

    def test_native_helper_disagreement_cannot_fall_back_to_preview(self):
        lib = Mock()
        lib.agentguard_abi_version.return_value = 1
        lib.agentguard_decide_checked.return_value = lib.agentguard_rule.return_value = 1
        lib.agentguard_read_only.return_value = 0
        lib.agentguard_add_count.return_value = 1
        lib.agentguard_join_label_checked.return_value = 1
        with patch("agentguard.native_path", return_value=Path(__file__)), patch("ctypes.CDLL", return_value=lib):
            self.assertEqual(check("read", "workspace", "public", 1, native=True, read_only=True).reason,
                             "native_error")
            parts = [("public", 1), ("public", 1)]
            self.assertEqual(check_parts("read", "workspace", parts, native=True).reason, "native_error")
            lib.agentguard_add_count.return_value = 2
            del lib.agentguard_join_label_checked
            self.assertEqual(check_parts("read", "workspace", parts, native=True).reason, "native_error")

    def test_host_total_is_item_count_and_must_match_exactly(self):
        data = b"read workspace private 2\nread workspace public 1\n"
        for n, expected in (("2", 1), ("3", 0), ("4", 1), ("03", 1), ("256", 1), ("0", 1)):
            self.assertEqual(batch(data, "--aggregate", "--expect-total", n)[0], expected)
        self.assertEqual(batch(data, "--expect-total", "3")[0], 1)
        parts = [("private", 1)]
        for n in (True, "1", 0, 256):
            self.assertFalse(check_parts("read", "workspace", parts, expected_total=n))
        self.assertEqual(check_parts("write", "workspace", parts, expected_total=2).reason,
                         "incomplete_operation")

    def test_ambiguous_writes_can_be_disabled_by_the_host(self):
        self.assertTrue(check("write", "workspace", "private", 1))
        for n in (1, 2):
            result = check("write", "workspace", "private", n, require_write_mode=True)
            self.assertEqual(result, Decision("deny", "write_mode_required"))
        self.assertFalse(check_parts("write", "workspace", [("public", 1)], require_write_mode=True))
        self.assertEqual(batch(b"write workspace public 1\n", "--require-write-mode")[0], 1)
        self.assertTrue(check("read", "workspace", "private", 1, require_write_mode=True))
        self.assertFalse(check("read", "workspace", "private", 1, require_write_mode=1))
