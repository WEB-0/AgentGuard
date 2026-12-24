import sys
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentguard import check


class TypedPreview(unittest.TestCase):
    def test_only_allow_is_truthy(self):
        for action, count, expected in (("read", 1, "allow"), ("delete", 1, "ask"), ("delete", 2, "deny")):
            result = check(action, "workspace", "private", count)
            self.assertEqual(result.decision, expected)
            self.assertEqual(result.allowed, expected == "allow")
            self.assertEqual(bool(result), result.allowed)
            with self.assertRaises(FrozenInstanceError):
                result.decision = "allow"

    def test_no_coercion(self):
        for count in (True, 0, 256, 10 ** 5000, 1.0, "1", None):
            self.assertEqual(check("read", "workspace", "public", count).reason, "invalid_input")
        with patch("agentguard.native_path", side_effect=OSError) as path:
            self.assertFalse(check("read", "workspace", "public", 1, native="yes"))
            path.assert_not_called()
            self.assertEqual(check("read", "workspace", "public", 1, native=True).reason, "native_error")

    def test_native_version_mismatch_denies_before_policy_use(self):
        from unittest.mock import Mock
        library = Mock()
        library.agentguard_abi_version.return_value = 99
        for incompatible in (library, object()):
            with patch("agentguard.native_path", return_value=Path(__file__)), \
                    patch("ctypes.CDLL", return_value=incompatible):
                self.assertEqual(check("read", "workspace", "public", 1, native=True).reason, "native_error")
        library.agentguard_decide_checked.assert_not_called()

    def test_session_reuses_policy_without_carrying_over_decisions(self):
        from agentguard import Evaluator, load_table
        with patch("agentguard.load_table", wraps=load_table) as load:
            session = Evaluator(read_only=True)
            self.assertFalse(session.check("write", "workspace", "public", 1))
            self.assertTrue(session.check_parts("read", "workspace", [("public", 1), ("private", 1)]))
            self.assertFalse(session.check("read", "workspace", "public", True))
            load.assert_called_once()
        with patch("agentguard.load_table", side_effect=OSError) as load:
            session = Evaluator()
            self.assertFalse(session.check("read", "workspace", "public", 1))
            self.assertEqual(session.check_parts("read", "workspace", [("public", 1)]).reason, "table_error")
            load.assert_called_once()

    def test_serialized_request_keeps_jsonl_guards(self):
        from agentguard import Evaluator
        session = Evaluator(read_only=True)
        row = b'{"action":"read","target":"workspace","label":"private","count":1}'
        self.assertTrue(session.check_json(row + b"\r\n"))
        self.assertTrue(session.check_json(row.rjust(4096)))
        self.assertEqual(session.check_json(row.replace(b"read", b"write")).reason, "read_only")
        for bad in (row.decode(), {}, b"", row + b"\n" + row, row + b"\n\n", row.rjust(4097),
                    row[:-1] + b',"\\u0063ount":1}', row.replace(b"1", b"true"), row + b"\xff"):
            self.assertEqual(session.check_json(bad).reason, "invalid_input")

    def test_source_count_is_independent_of_effect_count(self):
        from agentguard import Evaluator
        session = Evaluator()
        labels = ["public"] * 300
        self.assertEqual(session.check_derived("send", "registered", labels, 1).reason, "review_send")
        self.assertEqual(session.check_derived("send", "registered", labels, 2).reason, "bulk_remote")
        for mixed in (["private", "public"], ["public", "private"]):
            self.assertEqual(session.check_derived("send", "registered", mixed, 1).reason, "private_send")
        for unknown in (None, [], "public", ["public", ""], ["private", "secret"], [1]):
            self.assertEqual(session.check_derived("read", "workspace", unknown, 1).reason, "secret_data")

    def test_session_settings_and_validated_cells_are_read_only(self):
        from agentguard import Evaluator
        session = Evaluator(read_only=True)
        self.assertTrue(session.check("read", "workspace", "public", 1))
        for key, value in (("native", True), ("read_only", False), ("table", None),
                           ("backend", {}), ("failure", None)):
            with self.assertRaises(AttributeError):
                setattr(session, key, value)
        key = "read workspace secret"
        with self.assertRaises(TypeError):
            session.backend[key][0] = "allow local"
        with self.assertRaises(TypeError):
            session.backend[key] = ["allow local"] * 2
        self.assertFalse(session.check("read", "workspace", "secret", 1))
        self.assertFalse(session.check("write", "workspace", "public", 1))
