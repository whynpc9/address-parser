"""Build an offline, single-file command line application from the local package."""

from pathlib import Path
from shutil import copytree, ignore_patterns
from tempfile import TemporaryDirectory
from zipapp import create_archive

BASE = Path(__file__).resolve().parents[1]


def build(target: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        copytree(
            BASE / "address_parser",
            Path(tmp) / "address_parser",
            ignore=ignore_patterns("__pycache__", "*.pyc"),
        )
        create_archive(tmp, target, main="address_parser.__main__:main", compressed=True)


if __name__ == "__main__":
    target = BASE / "dist" / "address-parser.pyz"
    build(target)
    print(f"{target} ({target.stat().st_size} bytes)")
