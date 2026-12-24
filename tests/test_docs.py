"""Check documented examples without evaluating shell snippets."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ("README.md", "README.ko.md", "CONTRIBUTING.md", "SECURITY.md")
EXIT = {"allow": 0, "deny": 1, "ask": 2}


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def check_examples(test, *, native):
    for doc in DOCS[:2] if native else DOCS[:3]:
        examples = re.findall(r"^python3 agentguard\.py (.+)\n# (\{.*\})$", read(doc), re.M)
        cases = [(args.split(), json.loads(answer)) for args, answer in examples
                 if ("--native" in args.split()) == native]
        test.assertTrue(cases, doc)
        for args, expected in cases:
            with test.subTest(doc=doc, command=args):
                proc = subprocess.run([sys.executable, "-I", ROOT / "agentguard.py", *args],
                                      stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
                test.assertEqual(proc.returncode, EXIT[expected["decision"]], proc.stderr)
                test.assertEqual(json.loads(proc.stdout), expected)


class Documentation(unittest.TestCase):
    def test_portable_examples(self):
        check_examples(self, native=False)

    def test_korean_table(self):
        sys.path.insert(0, str(ROOT))
        from agentguard import preview
        outcomes = {"허용": "allow", "승인 필요": "ask", "차단": "deny"}
        cases = re.findall(r"^\| `([^`]+)` \| (허용|승인 필요|차단) \|", read("README.ko.md"), re.M)
        self.assertTrue(cases)
        for args, expected in cases:
            self.assertEqual(preview(args.split())[0], outcomes[expected], args)

    def test_local_links(self):
        for doc in DOCS:
            for href in re.findall(r"\]\(([^)]+)\)", read(doc)):
                if "://" in href:
                    continue
                name, _, anchor = href.partition("#")
                target = name or doc
                self.assertTrue((ROOT / target).is_file(), (doc, href))
                if anchor:
                    headings = re.findall(r"^#{1,6} (.+)$", read(target), re.M)
                    self.assertIn(anchor, [h.lower().replace(" ", "-") for h in headings], doc)
