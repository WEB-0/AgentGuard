#!/usr/bin/env python3
"""Offline preview of src/policy.rt using its generated decision table."""
import json
import sys
from pathlib import Path

TABLE = Path(__file__).with_name("policy.json")
EXIT = {"allow": 0, "deny": 1, "ask": 2}
USAGE = """usage: python3 agentguard.py [--native] ACTION TARGET LABEL COUNT
  ACTION   read | write | delete | send | pay
           --native also accepts create and replace
  TARGET   workspace | registered | outside
  LABEL    public | private | secret
  COUNT    1..255, in canonical decimal
Use trusted classifications only. This preview never executes the action."""


ACTIONS = ("read", "write", "delete", "send", "pay")
TARGETS = ("workspace", "registered", "outside")
LABELS = ("public", "private", "secret")
KEYS = {f"{a} {t} {l}" for a in ACTIONS for t in TARGETS for l in LABELS}
ANSWERS = {
    "allow local", "ask review_writes", "ask review_delete", "ask review_send",
    "ask review_payment", "deny scope", "deny secret_data", "deny bulk_delete",
    "deny private_send", "deny bulk_remote",
}


def unique_rows(pairs):
    rows = dict(pairs)
    if len(rows) != len(pairs):
        raise ValueError("duplicate key")
    return rows


def load_table(path):
    # Only a complete v1 table can be used. No policy decisions live in the parser.
    with path.open("rb") as stream:
        raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError("oversized table")
    rows = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_rows)
    if not isinstance(rows, dict) or rows.keys() != KEYS:
        raise ValueError("unexpected keys")
    for row in rows.values():
        if (not isinstance(row, list) or len(row) != 2
                or any(not isinstance(cell, str) or cell not in ANSWERS for cell in row)):
            raise ValueError("invalid answer")
    return rows


def parse_request(args, *, native=False):
    if (not isinstance(args, (tuple, list)) or len(args) != 4
            or not all(isinstance(s, str) for s in args)):
        return None
    action, target, label, count = args
    actions = ACTIONS + ("create", "replace") if native else ACTIONS
    if action not in actions or target not in TARGETS or label not in LABELS:
        return None
    if (len(count) > 3 or not count.isascii() or not count.isdecimal()
            or count.startswith("0") or int(count) > 255):
        return None
    return action, target, label, int(count)


def lookup(request, rows):
    action, target, label, count = request
    decision, reason = rows[f"{action} {target} {label}"][count > 1].split()
    return decision, reason


def preview(args, table=TABLE):
    request = parse_request(args)
    if request is None:
        return "deny", "invalid_input"
    try:
        rows = load_table(table)
    except (OSError, ValueError, RecursionError):
        return "deny", "table_error"
    return lookup(request, rows)


# Reason codes have the same order as enum ag_rule in include/agentguard.h.
RULES = ("invalid_input", "local", "review_writes", "review_delete", "review_send",
         "review_payment", "scope", "secret_data", "bulk_delete", "private_send", "bulk_remote")
EFFECTS = ("deny", "allow", "ask")


def native_path():
    import platform
    names = {("darwin", "arm64"): "libagentguard.dylib", ("linux", "aarch64"): "libagentguard.so"}
    name = names.get((sys.platform, platform.machine()))
    if name is None:
        raise OSError("no native build for this platform")
    return Path(__file__).resolve().parent / "build" / name


class Native:
    """Explicit opt-in to the trusted, locally built library beside this script."""

    def __init__(self, path):
        import ctypes as c
        self.lib = c.CDLL(str(path.resolve(strict=True)))
        for fn, arg in ((self.lib.agentguard_rule, c.c_uint8),
                        (self.lib.agentguard_decide_checked, c.c_uint64),
                        (self.lib.agentguard_write, c.c_uint64)):
            fn.argtypes = [arg] * 4
            fn.restype = c.c_uint8

    def decide(self, request):
        action, target, label, count = request
        if type(count) is not int or not 1 <= count <= 255:
            raise ValueError("invalid count")
        mode = {"create": 1, "replace": 2}.get(action)
        codes = (ACTIONS.index("write" if mode else action) + 1,
                 TARGETS.index(target) + 1, LABELS.index(label) + 1, count)
        effect = EFFECTS[self.lib.agentguard_decide_checked(*codes)]
        reason = RULES[self.lib.agentguard_rule(*codes)]
        if f"{effect} {reason}" not in ANSWERS:
            raise ValueError("inconsistent native result")
        if mode:
            actual = EFFECTS[self.lib.agentguard_write(*codes[1:], mode)]
            if mode == 2 and effect != "deny" and actual == "ask":
                return actual, "review_replace"
            if actual != effect or (mode == 2 and actual == "allow"):
                raise ValueError("inconsistent write result")
        return effect, reason


def native_preview(args):
    request = parse_request(args, native=True)
    if request is None:
        return "deny", "invalid_input"
    try:
        return Native(native_path()).decide(request)
    except (OSError, ImportError, AttributeError, IndexError, ValueError):
        return "deny", "native_error"


if __name__ == "__main__":
    if sys.argv[1:] in (["--help"], ["-h"]):
        print(USAGE, file=sys.stderr)
        sys.exit(64)
    if sys.argv[1:2] == ["--native"]:
        effect, rule = native_preview(sys.argv[2:])
    else:
        effect, rule = preview(sys.argv[1:])
    print(json.dumps({"decision": effect, "reason": rule}, separators=(",", ":")))
    sys.exit(EXIT[effect])
