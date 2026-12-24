"""Export exact native answers for portable demos. Run with make snapshot."""
import argparse
import json
import tempfile
import sys
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentguard import ACTIONS, TARGETS, LABELS, Native, table_digest, TABLE_SHA256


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


def render(rows):
    lines = (f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in rows.items())
    return ("{\n" + ",\n".join(lines) + "\n}\n").encode("ascii")


def save(path, rows, *, check=False):
    data = render(rows)
    digest = table_digest(rows)
    if check:
        if path.read_bytes() != data or digest != TABLE_SHA256:
            raise SystemExit(f"Snapshot or TABLE_SHA256 differs from native policy ({digest})")
        return
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder) / path.name
        temp.write_bytes(data)
        temp.replace(path)
    print(f"Review the policy diff and TABLE_SHA256 = {digest}", file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", type=Path)
    mode.add_argument("--write", type=Path)
    args = parser.parse_args()
    rows = export(args.library)
    if args.check or args.write:
        save(args.check or args.write, rows, check=args.check is not None)
    else:
        sys.stdout.buffer.write(render(rows))
