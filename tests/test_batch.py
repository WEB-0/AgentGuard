import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentguard import Evaluator, load_table


def batch(data, *options):
    proc = subprocess.run([sys.executable, "-I", ROOT / "agentguard.py", "--batch", *options],
                          input=data, capture_output=True, timeout=10)
    if proc.stderr:
        raise AssertionError(proc.stderr)
    return proc.returncode, [json.loads(line) for line in proc.stdout.splitlines()]


class BatchPreview(unittest.TestCase):
    def test_order_and_strongest_exit_code(self):
        allow = b"read workspace private 1\r\n"
        ask = b"pay registered public 1\n"
        deny = b"send registered secret 1\n"
        self.assertEqual(batch(allow * 2)[0], 0)
        self.assertEqual(batch(allow + ask + allow)[0], 2)
        for data in (deny + ask, ask + deny + allow):
            self.assertEqual(batch(data)[0], 1)
        code, rows = batch(allow + deny + ask.rstrip(), "--explain", "ko")
        self.assertEqual(code, 1)
        self.assertEqual([r["decision"] for r in rows], ["allow", "deny", "ask"])
        self.assertIn("비밀", rows[1]["explanation"])

    def test_invalid_lines_do_not_desynchronize_the_stream(self):
        read = b"read workspace public 1\n"
        data = b"\xff\n\n" + b"x" * 8194 + read + read
        status, rows = batch(data)
        self.assertEqual(status, 1)
        self.assertEqual([r["reason"] for r in rows], ["invalid_input"] * 3 + ["local"])
        self.assertEqual(batch(read.rjust(4096))[0], 0)
        self.assertEqual(batch(read.rjust(4097))[0], 1)

    def test_empty_and_mixed_invocations_deny(self):
        for options in ((), ("--batch",), ("read", "workspace", "public", "1")):
            self.assertEqual(batch(b"", *options),
                             (1, [{"decision": "deny", "reason": "invalid_input"}]))

    def test_reuse_table_and_keep_load_failure_sticky(self):
        read = ["read", "workspace", "private", "1"]
        with patch("agentguard.load_table", wraps=load_table) as load:
            evaluate = Evaluator()
            self.assertEqual([evaluate(read), evaluate(read)], [("allow", "local")] * 2)
            load.assert_called_once()
        with patch("agentguard.load_table", side_effect=OSError) as load:
            evaluate = Evaluator()
            self.assertEqual([evaluate(read), evaluate(read)], [("deny", "table_error")] * 2)
            load.assert_called_once()

    def test_control_bytes_cannot_separate_fields(self):
        bad = [b"read" + bytes([b]) + b"workspace public 1\n"
               for b in (0, 11, 12, 13, 28, 29, 30, 31, 127)]
        data = b"".join(bad) + b"read\tworkspace public 1\r\nread workspace public 1\r"
        self.assertEqual([r["reason"] for r in batch(data)[1]],
                         ["invalid_input"] * len(bad) + ["local", "invalid_input"])
