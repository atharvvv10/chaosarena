"""Publish complete local artifacts without exposing intermediate writes."""
from pathlib import Path
from tempfile import TemporaryDirectory


def replace_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as directory:
        temporary = Path(directory) / path.name
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(path)
