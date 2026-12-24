#!/usr/bin/env python3
"""Offline preview of src/policy.rt using its generated decision table."""
import json
import sys
from pathlib import Path

TABLE = Path(__file__).with_name("policy.json")
EXIT = {"allow": 0, "deny": 1, "ask": 2}
USAGE = """usage: python3 agentguard.py ACTION TARGET LABEL COUNT
  ACTION   read | write | delete | send | pay
  TARGET   workspace | registered | outside
  LABEL    public | private | secret
  COUNT    1..255, in canonical decimal
Use trusted classifications only. This preview never executes the action."""


def preview(args, table=TABLE):
    if len(args) != 4:
        return "deny", "invalid_input"
    *names, count = args
    if not all(s.isascii() and s.isalpha() for s in names):
        return "deny", "invalid_input"
    if (not count.isascii() or not count.isdecimal() or len(count) > 3
            or count.startswith("0") or int(count) > 255):
        return "deny", "invalid_input"
    try:
        rows = json.loads(table.read_text(encoding="utf-8"))
        key = " ".join(names)
        if key not in rows:
            return "deny", "invalid_input"
        row = rows[key]
        if not isinstance(row, list) or len(row) != 2:
            return "deny", "table_error"
        decision, reason = row[int(count) > 1].split()
        if decision in EXIT and reason.isascii() and reason.replace("_", "").isalpha():
            return decision, reason
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        pass
    return "deny", "table_error"


if __name__ == "__main__":
    if sys.argv[1:] in (["--help"], ["-h"]):
        print(USAGE, file=sys.stderr)
        sys.exit(64)
    effect, rule = preview(sys.argv[1:])
    print(json.dumps({"decision": effect, "reason": rule}, separators=(",", ":")))
    sys.exit(EXIT[effect])
