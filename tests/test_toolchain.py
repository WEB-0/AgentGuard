import hashlib
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import check_toolchain as tc


class Toolchain(unittest.TestCase):
    def test_cache_drift(self):
        pins = {"rattle": hashlib.sha256(b"test").hexdigest()}
        with TemporaryDirectory() as folder, patch.object(tc, "DIGESTS", pins):
            root = Path(folder)
            (root / "src" / ".git").mkdir(parents=True)
            compiler = root / "rattle"
            compiler.write_bytes(b"test")
            with patch("subprocess.check_output", side_effect=[tc.REVISION, ""]):
                tc.check(root)
            for output in (["other"], [tc.REVISION, " M logic"]):
                with patch("subprocess.check_output", side_effect=output), self.assertRaises(SystemExit):
                    tc.check(root)
            compiler.write_bytes(b"other")
            with self.assertRaisesRegex(SystemExit, "digest"):
                tc.check(root)
            compiler.unlink()
            compiler.symlink_to("missing")
            with self.assertRaisesRegex(SystemExit, "local toolchain"):
                tc.check(root)
