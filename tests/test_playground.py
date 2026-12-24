import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.playground import PAGE, refresh


class Playground(unittest.TestCase):
    def test_demo_uses_the_current_policy_and_explanations(self):
        html = PAGE.read_text(encoding="utf-8")
        self.assertTrue(refresh(html) == html, "Run python3 -I tools/playground.py --write")
        stale = html.replace('"ask review_send"', '"allow local"', 1)
        self.assertNotEqual(stale, html)
        self.assertEqual(refresh(stale), html)

    def test_missing_or_duplicate_policy_blocks_are_rejected(self):
        html = PAGE.read_text(encoding="utf-8")
        for broken in ("", html + html):
            with self.assertRaises(ValueError):
                refresh(broken)
