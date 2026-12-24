"""Compare two v1 policy snapshots for review. No decisions are executed."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentguard import _read_rows, KEYS, table_digest

PERMISSION = {"deny": 0, "ask": 1, "allow": 2}


def compare(before, after):
    changes = []
    for key in sorted(KEYS):
        for index, span in enumerate(("1", "2-255")):
            old, new = before[key][index], after[key][index]
            if old == new:
                continue
            delta = PERMISSION[new.split()[0]] - PERMISSION[old.split()[0]]
            kind = "relaxed" if delta > 0 else "tightened" if delta < 0 else "reason_only"
            changes.append({"kind": kind, "request": key, "count": span,
                            "before": old, "after": new,
                            "affected": 254 if index else 1,
                            "new_allow": new.startswith("allow ") and not old.startswith("allow ")})
    return {"changes": changes,
            "before_sha256": table_digest(before), "after_sha256": table_digest(after),
            "relaxed": sum(c["affected"] for c in changes if c["kind"] == "relaxed"),
            "affected": sum(c["affected"] for c in changes),
            "new_allows": sum(c["affected"] for c in changes if c["new_allow"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--fail-on", choices=("change", "relaxation"), default="change")
    args = parser.parse_args()
    try:
        report = compare(_read_rows(args.before), _read_rows(args.after))
    except (OSError, ValueError, RecursionError):
        parser.error("both inputs must be complete v1 snapshots")
    print(json.dumps(report, indent=2))
    return int(bool(report["relaxed" if args.fail_on == "relaxation" else "changes"]))


if __name__ == "__main__":
    sys.exit(main())
