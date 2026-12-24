import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentguard import Evaluator, load_table


def batch(data, *options, mode="--batch"):
    proc = subprocess.run([sys.executable, "-I", ROOT / "agentguard.py", mode, *options],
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

    def test_json_lines_require_exact_schema(self):
        good = b'{"action":"read","target":"workspace","label":"public","count":1}'
        bad = [good[:-1] + b',"count":1}', good[:-1] + b',"approved":true}',
               b"{}", b"[]", b"null", b"\xff", b"[" * 1500 + b"]" * 1500, b" " * 8192 + good]
        bad += [good.replace(b"1", n) for n in (b"true", b'"1"', b"1e0", b"1.0", b"-1", b"256", b"NaN")]
        data = b"\n".join(bad + [good])
        status, rows = batch(data, "--explain", "en", mode="--jsonl")
        self.assertEqual(status, 1)
        self.assertEqual([r["reason"] for r in rows], ["invalid_input"] * len(bad) + ["local"])
        self.assertTrue(all("explanation" in r for r in rows))
        self.assertEqual(batch(good, "--jsonl")[1][0]["reason"], "invalid_input")

    def test_summary_only_includes_fixed_counters(self):
        for mode, name in (("--batch", "requests.txt"), ("--jsonl", "requests.jsonl")):
            data = (ROOT / "examples" / name).read_bytes() + b"do-not-log\n"
            code, rows = batch(data, "--summary", mode=mode)
            self.assertEqual(code, 1)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["total"], 4)
            self.assertEqual(rows[0]["decisions"], {"allow": 1, "ask": 1, "deny": 2})
            self.assertEqual(rows[0]["reasons"]["invalid_input"], 1)
            self.assertNotIn("do-not-log", str(rows))
        self.assertEqual(batch(b"delete workspace public 1\n", "--summary")[0], 2)
        self.assertEqual(batch(b"read workspace public 1\n", "--summary")[0], 0)
        self.assertEqual(batch(b"", "--summary")[1][0]["error"], "invalid_input")
        self.assertEqual(batch(b"read workspace public 1", "--summary", "--explain", "en")[0], 1)

    def test_stop_at_review_even_if_later_input_would_deny(self):
        data = b"read workspace public 1\ndelete workspace public 1\ninvalid\n"
        code, rows = batch(data, "--stop-on-block")
        self.assertEqual((code, [r["decision"] for r in rows]), (2, ["allow", "ask"]))
        self.assertEqual(batch(data)[0], 1)
        self.assertEqual(batch(data, "--stop-on-block", "--summary")[1][0]["reason"], "invalid_input")

    def test_stop_does_not_request_another_record(self):
        import io
        from agentguard import main
        stream = io.BytesIO(b"bad\nread workspace private 1\n")
        with patch("sys.stdin") as src, patch("sys.stdout") as dst:
            src.buffer = stream
            self.assertEqual(main(["--batch", "--stop-on-block"]), 1)
            dst.buffer.write.assert_called_once()
        self.assertEqual(stream.tell(), 4)

    def test_early_deny_does_not_wait_for_an_oversized_tail(self):
        from agentguard import main
        for mode in ("--batch", "--jsonl"):
            for flag in ("--stop-on-block", "--aggregate"):
                with patch("sys.stdin") as src, patch("sys.stdout") as dst:
                    src.buffer.readline.side_effect = [b"x" * 4097, AssertionError("waited for more")]
                    self.assertEqual(main([mode, flag]), 1)
                    src.buffer.readline.assert_called_once_with(4097)
                    dst.buffer.write.assert_called_once()

    def test_long_line_drain_keeps_following_json_record(self):
        row = b'{"action":"read","target":"workspace","label":"public","count":1}\n'
        _, rows = batch(b"x" * 9000 + row + row, mode="--jsonl")
        self.assertEqual([r["reason"] for r in rows], ["invalid_input", "local"])
