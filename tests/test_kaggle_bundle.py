"""Kaggle dataset layout regressions without GPU or network access."""
import tempfile
import unittest
import zipfile
from pathlib import Path
from ml_pipeline.kaggle_bundle import locate_bundle, _REQUIRED


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.inputs = self.root / "input"
        self.inputs.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def extracted(self, name):
        folder = self.inputs / name
        for filename in _REQUIRED:
            path = folder / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture")
        return folder

    def test_kaggle_extracted_dataset(self):
        folder = self.extracted("datasets/thejasan/lecture-adapter-bundle")
        self.assertEqual(locate_bundle(self.inputs, self.root / "work"), folder)

    def test_zip_and_nested_wrapper(self):
        with zipfile.ZipFile(self.inputs / "lecture_adapter_bundle.zip", "w") as archive:
            for name in _REQUIRED:
                archive.writestr("wrapper/" + name, "fixture")
        result = locate_bundle(self.inputs, self.root / "work")
        self.assertTrue((result / "adapter/adapter_config.json").is_file())

    def test_ambiguous_folders(self):
        self.extracted("first")
        self.extracted("second")
        with self.assertRaisesRegex(ValueError, "Multiple"):
            locate_bundle(self.inputs, self.root / "work")

    def test_missing_data_is_actionable(self):
        with self.assertRaisesRegex(FileNotFoundError, "Required files"):
            locate_bundle(self.inputs, self.root / "work")

    def test_rejects_zip_traversal(self):
        with zipfile.ZipFile(self.inputs / "lecture_adapter_bundle.zip", "w") as archive:
            archive.writestr("../escape.txt", "invalid")
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            locate_bundle(self.inputs, self.root / "work")
