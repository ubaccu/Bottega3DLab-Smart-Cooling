"""Verify local baseline against pinned official Snapmaker Git blobs."""
import hashlib
import os
from pathlib import Path
import unittest

BASE = Path(os.environ.get("COOLING_CANDIDATE_DIR", Path(__file__).resolve().parents[2]))
BLOBS = {
    "heater_fan.py.bak": (12133, "6454624b96b19ac8f967bb31c9fb93d31e1a9215"),
    "purifier.py.bak": (59590, "6f35736374a7f7f925a156612194af352345ea81"),
}

class StockProvenanceTest(unittest.TestCase):
    def test_pinned_official_blobs(self):
        for name, (size, blob) in BLOBS.items():
            with self.subTest(name=name):
                raw = (BASE / name).read_bytes()
                self.assertEqual(len(raw), size)
                header = b"blob " + str(len(raw)).encode("ascii") + b"\0"
                self.assertEqual(hashlib.sha1(header + raw).hexdigest(), blob)
