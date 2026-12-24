"""Check fictional v1 requests against expected decisions and reasons."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentguard import ANSWERS, Evaluator, batch_requests, parse_request


def run(stream, *, native=False):
    evaluate = Evaluator(native=native)
    failures = checked = 0
    for line, fields in enumerate(batch_requests(stream), start=1):
        request = fields[:4]
        expected = fields[4:]
        if (len(fields) != 6 or parse_request(request) is None
                or " ".join(expected) not in ANSWERS):
            print(f"Line {line} has an invalid scenario", file=sys.stderr)
            return 2
        checked += 1
        result = evaluate(request)
        if result != tuple(expected):
            failures += 1
            print(f"Line {line} expected {' '.join(expected)}, got {' '.join(result)}", file=sys.stderr)
    if not checked:
        print("No scenarios provided", file=sys.stderr)
        return 2
    print(f"{checked} scenarios checked, {failures} mismatches")
    return int(failures > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    try:
        with args.file.open("rb") as stream:
            sys.exit(run(stream, native=args.native))
    except OSError:
        parser.error("could not open the scenario file")
