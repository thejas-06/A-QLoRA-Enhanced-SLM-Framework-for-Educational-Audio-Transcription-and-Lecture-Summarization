"""Large-transfer checks use tiny local fixtures, no network."""
import json
import tempfile
import unittest
from pathlib import Path
from ml_pipeline.transfer_archive import split_archive, join_archive


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "model.zip"
        self.source.write_bytes(b"test-model" * 150000)
        self.parts = self.root / "parts"
        split_archive(self.source, self.parts, part_mib=1)

    def tearDown(self):
        self.temp.cleanup()

    def test_round_trip(self):
        output = join_archive(self.parts, self.root / "restored.zip")
        self.assertEqual(output.read_bytes(), self.source.read_bytes())

    def test_corruption_leaves_no_archive(self):
        next(self.parts.glob("*.part001")).write_bytes(b"damaged")
        output = self.root / "restored.zip"
        with self.assertRaisesRegex(ValueError, "Damaged"):
            join_archive(self.parts, output)
        self.assertFalse(output.exists())
        self.assertFalse(output.with_name(output.name + ".partial").exists())

    def test_missing_part(self):
        next(self.parts.glob("*.part002")).unlink()
        with self.assertRaisesRegex(FileNotFoundError, "Missing"):
            join_archive(self.parts, self.root / "restored.zip")

    def test_existing_destination_preserved(self):
        with self.assertRaises(FileExistsError):
            join_archive(self.parts, self.source)

    def test_unsafe_manifest(self):
        p = self.parts / "manifest.json"
        data = json.loads(p.read_text())
        data["parts"][0]["name"] = "../outside"
        p.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            join_archive(self.parts, self.root / "restored.zip")
