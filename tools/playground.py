"""Keep the offline HTML demo in sync with the validated v1 snapshot."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentguard import ACTIONS, TARGETS, LABELS, ANSWERS, EXPLANATIONS, TABLE, load_table

PAGE = ROOT / "examples/playground.html"


def refresh(html):
    marker = '<script id="policy" type="application/json">\n'
    if html.count(marker) != 1:
        raise ValueError("expected exactly one embedded policy")
    before, rest = html.split(marker)
    _, after = rest.split("\n</script>", 1)
    reasons = {answer.split()[1] for answer in ANSWERS} | {"invalid_input"}
    data = {"fields": {"action": ACTIONS, "target": TARGETS, "label": LABELS},
            "rows": dict(load_table(TABLE)), "explanations": {k: EXPLANATIONS[k] for k in reasons}}
    payload = json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    return before + marker + payload + "\n</script>" + after


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    source = PAGE.read_text(encoding="utf-8")
    current = refresh(source)
    if args.write:
        PAGE.write_text(current, encoding="utf-8")
    elif current != source:
        sys.exit("Refresh the example with python3 -I tools/playground.py --write")
