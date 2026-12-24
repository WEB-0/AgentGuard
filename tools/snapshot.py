"""Export exact native answers for portable demos. Run with make snapshot."""
import json
import sys
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentguard import ACTIONS, TARGETS, LABELS, Native


def export(path):
    engine = Native(path)
    table = {}
    for a, t, l in product(ACTIONS, TARGETS, LABELS):
        key = " ".join((a, t, l))
        row = []
        for n in range(1, 256):
            answer = " ".join(engine.decide((a, t, l, n)))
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
