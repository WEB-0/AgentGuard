"""Portable, independent acceptance tests for every named v1 request."""
import sys
import unittest
from collections import Counter
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentguard import TABLE, load_table, lookup, parse_request


# Written from the public policy. Columns correspond to a single item and a batch.
LOCAL = {
    "read":   ("allow local", "allow local"),
    "write":  ("allow local", "ask review_writes"),
    "delete": ("ask review_delete", "deny bulk_delete"),
}
REMOTE = {
    ("send", "public"):  ("ask review_send", "deny bulk_remote"),
    ("send", "private"): ("deny private_send", "deny private_send"),
    ("pay", "public"):   ("ask review_payment", "deny bulk_remote"),
    ("pay", "private"):  ("ask review_payment", "deny bulk_remote"),
}


def expected(action, target, label, n):
    if label == "secret":
        return "deny secret_data"
    if target == "workspace" and action in LOCAL:
        return LOCAL[action][n != 1]
    if target == "registered" and (action, label) in REMOTE:
        return REMOTE[action, label][n != 1]
    return "deny scope"


class NamedRequests(unittest.TestCase):
    def test_entire_portable_policy(self):
        table = load_table(TABLE)
        totals = Counter()
        for action, target, label, n in product(
            ("read", "write", "delete", "send", "pay"),
            ("workspace", "registered", "outside"),
            ("public", "private", "secret"),
            range(1, 256),
        ):
            args = (action, target, label, str(n))
            request = parse_request(args)
            self.assertEqual(request, (action, target, label, n), args)
            response = lookup(request, table)
            self.assertEqual(" ".join(response), expected(*request), args)
            totals[response[0]] += 1
        self.assertEqual(totals, {"allow": 512, "ask": 513, "deny": 10450})
