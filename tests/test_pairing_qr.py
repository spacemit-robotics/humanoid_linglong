"""The printed QR survives a mode switch; unsafe secrets must not be replaced."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from linglong_pairing_qr import provision


class PairingTest(unittest.TestCase):
    def test_stability_and_private_files(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / "pairing"
            first = provision(directory)
            self.assertEqual(provision(directory), first)
            self.assertEqual((directory / "qr.sha256").read_text().strip(), hashlib.sha256(first.encode()).hexdigest())
            for f in directory.iterdir():
                self.assertEqual(f.stat().st_mode & 0o777, 0o600)
            (directory / "qr.key").chmod(0o644)
            with self.assertRaises(ValueError):
                provision(directory)
