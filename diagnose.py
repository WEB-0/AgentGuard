"""Offline installation check for a trusted AgentGuard distribution."""
import argparse
import json
import sys
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agentguard import ACTIONS, TARGETS, LABELS, Evaluator, TABLE_SHA256


def diagnose(native=False):
    preview = Evaluator()
    for args, expected in (
        (("read", "workspace", "public", 1), ("allow", "local")),
        (("delete", "workspace", "private", 1), ("ask", "review_delete")),
        (("send", "registered", "secret", 1), ("deny", "secret_data")),
    ):
        result = preview.check(*args)
        if (result.decision, result.reason) != expected:
            return {"ok": False, "error": "preview_check_failed"}
    report = {"ok": True, "table_sha256": TABLE_SHA256, "backend": "preview"}
    if not native:
        return report

    engine = Evaluator(native=True)
    cases = 0
    for args in product(ACTIONS, TARGETS, LABELS, range(1, 256)):
        result = engine.check(*args)
        if result.reason == "native_error":
            return {"ok": False, "error": "native_error"}
        if result != preview.check(*args):
            return {"ok": False, "error": "policy_mismatch"}
        cases += 1
    if (engine.check("replace", "workspace", "private", 1).reason != "review_replace"
            or engine.check_parts("delete", "workspace", [("public", 1)] * 2).reason != "bulk_delete"
            or Evaluator(native=True, read_only=True).check("write", "workspace", "public", 1).reason
            != "read_only"):
        return {"ok": False, "error": "native_extensions_failed"}
    return dict(report, backend="native", matched=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true", help="also check the trusted local native build")
    report = diagnose(parser.parse_args().native)
    print(json.dumps(report, sort_keys=True))
    sys.exit(0 if report["ok"] else 1)
