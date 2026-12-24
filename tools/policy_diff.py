"""Compare two v1 policy snapshots for review. No decisions are executed."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentguard import _read_rows, KEYS


def compare(before, after):
    changes = []
    for key in sorted(KEYS):
        for index, span in enumerate(("1", "2-255")):
            old, new = before[key][index], after[key][index]
            if old == new:
                continue
            changes.append({"request": key, "count": span, "before": old, "after": new,
                            "affected": 254 if index else 1,
                            "new_allow": new.startswith("allow ") and not old.startswith("allow ")})
    return {"changes": changes,
            "affected": sum(c["affected"] for c in changes),
            "new_allows": sum(c["affected"] for c in changes if c["new_allow"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        report = compare(_read_rows(args.before), _read_rows(args.after))
    except (OSError, ValueError, RecursionError):
        parser.error("both inputs must be complete v1 snapshots")
    print(json.dumps(report, indent=2))
    return int(bool(report["changes"]))


if __name__ == "__main__":
    sys.exit(main())
