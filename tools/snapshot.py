"""Export exact native answers for portable demos. Run with make snapshot."""
import ctypes as c
import json
import sys
from itertools import product
from pathlib import Path

ACTIONS = ("read", "write", "delete", "send", "pay")
TARGETS = ("workspace", "registered", "outside")
LABELS = ("public", "private", "secret")
EFFECTS = ("deny", "allow", "ask")
RULES = ("invalid_input", "local", "review_writes", "review_delete", "review_send",
         "review_payment", "scope", "secret_data", "bulk_delete", "private_send", "bulk_remote")


def export(path):
    lib = c.CDLL(str(path.resolve()))
    for fn in (lib.agentguard_rule, lib.agentguard_decide):
        fn.argtypes = [c.c_uint8] * 4
        fn.restype = c.c_uint8
    table = {}
    for a, t, l in product(enumerate(ACTIONS, 1), enumerate(TARGETS, 1), enumerate(LABELS, 1)):
        key = " ".join([a[1], t[1], l[1]])
        row = []
        for n in range(1, 256):
            args = (a[0], t[0], l[0], n)
            decision = EFFECTS[lib.agentguard_decide(*args)]
            reason = RULES[lib.agentguard_rule(*args)]
            answer = f"{decision} {reason}"
            if n <= 2:
                row.append(answer)
            elif row[1] != answer:
                raise ValueError(f"Cannot group batch counts for {key} at {n}")
        table[key] = row
    return table


if __name__ == "__main__":
    rows = export(Path(sys.argv[1]))
    print("{")
    print(",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in rows.items()))
    print("}")
