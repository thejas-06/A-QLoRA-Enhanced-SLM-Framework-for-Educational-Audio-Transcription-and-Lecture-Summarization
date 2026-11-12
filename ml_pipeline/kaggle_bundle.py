"""Locate a Kaggle adapter bundle as an extracted dataset or a ZIP."""
from pathlib import Path
import zipfile

_REQUIRED = (
    "adapter/adapter_config.json", "adapter/adapter_model.safetensors",
    "legacy_data_manifest.json", "prompts.json",
    "evaluation_cases.example.jsonl", "evaluate_summaries.py",
)


def locate_bundle(input_root: Path, work: Path) -> Path:
    """Prefer a complete extracted bundle; safely unpack a ZIP when necessary."""
    input_root, work = Path(input_root), Path(work)

    def find_complete(root: Path) -> list[Path]:
        candidates = {p.parent for p in root.rglob("legacy_data_manifest.json")}
        return sorted(p for p in candidates if all((p / name).is_file() for name in _REQUIRED))

    directories = find_complete(input_root)
    if len(directories) == 1:
        return directories[0]
    if len(directories) > 1:
        raise ValueError("Multiple complete adapter bundles found. Set input_root to the intended "
                         "dataset folder: " + ", ".join(map(str, directories)))
    archives = list(input_root.rglob("lecture_adapter_bundle.zip"))
    if len(archives) != 1:
        raise FileNotFoundError(
            f"No complete extracted bundle and {len(archives)} matching ZIPs under {input_root}. "
            "Attach the lecture-adapter-bundle dataset. Required files: " + ", ".join(_REQUIRED))
    # A fresh directory avoids selecting leftovers from an earlier notebook run.
    import tempfile
    work.mkdir(parents=True, exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="bundle-", dir=work))
    with zipfile.ZipFile(archives[0]) as archive:
        for member in archive.infolist():
            target = (destination / member.filename).resolve()
            if not target.is_relative_to(destination.resolve()):
                raise ValueError("Unsafe archive path: " + member.filename)
        archive.extractall(destination)
    directories = find_complete(destination)
    if len(directories) != 1:
        raise ValueError("ZIP must contain exactly one complete adapter bundle.")
    return directories[0]
