import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.snapshot import save


class Snapshot(unittest.TestCase):
    def test_check_cannot_rewrite_stale_table(self):
        rows = json.loads((ROOT / "policy.json").read_bytes())
        with TemporaryDirectory() as folder:
            path = Path(folder, "policy.json")
            path.write_bytes(b"old")
            with self.assertRaises(SystemExit):
                save(path, rows, check=True)
            self.assertEqual(path.read_bytes(), b"old")
            with patch("pathlib.Path.replace", side_effect=OSError), self.assertRaises(OSError):
                save(path, rows)
            self.assertEqual(list(path.parent.iterdir()), [path])
            self.assertEqual(path.read_bytes(), b"old")
            with patch("sys.stderr"):
                save(path, rows)
            save(path, rows, check=True)
