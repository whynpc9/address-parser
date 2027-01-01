"""Build the offline region code index from yescallop/areacodes' data directory."""

import argparse
import gzip
import hashlib
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "python" / "address_parser" / "data"
YEARS = range(1981, 2026)
# Annual files at 325ae56384fd00cb7debd1889e6118449d11e66b, in order with LF endings.
SHA256 = "f74191237e6f49cb76aba053ba598ba463638e7cf2a4d8cf66ebd3615d575f0f"


def build(source: Path) -> None:
    digest = hashlib.sha256()
    periods = {}
    for year in YEARS:
        text = (source / f"{year}.txt").read_text("utf-8")
        digest.update(text.encode())
        if year == YEARS[-1] and text != (DATA / "areas.txt").read_text("utf-8"):
            raise ValueError(f"{year}.txt does not match the parser snapshot")
        names = dict(line.split() for line in text.splitlines())
        seen = set()
        for code, name in names.items():
            province = code[:2] + "0000"
            city = code[:4] + "00"
            # A municipality or directly administered county has no prefecture row.
            parent = "-" if code == province else province
            if city != code and city in names:
                parent = city
            key = (parent, name, not code.endswith("00"))
            if key in seen or province not in names:
                raise ValueError(f"Invalid hierarchy in {year}: {code} {name}")
            seen.add(key)
            spans = periods.setdefault((code, parent, name), [])
            if spans and spans[-1][1] == year - 1:
                spans[-1][1] = year
            else:
                spans.append([year, year])

    if digest.hexdigest() != SHA256:
        raise ValueError("Annual files do not match the pinned source")

    # Keep only contiguous runs. The same code and name can reappear after a gap.
    with (
        (DATA / "region_codes.txt.gz").open("wb") as out,
        gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as archive,
    ):
        for (code, parent, name), spans in sorted(periods.items()):
            for start, end in spans:
                archive.write(f"{start} {end} {code} {parent} {name}\n".encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory containing 1981.txt through 2025.txt")
    build(parser.parse_args().source)
