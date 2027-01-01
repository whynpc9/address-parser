"""Generate the same offline cases as the .NET comparison, using pure Python."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "tools")]
from address_parser import get_region_codes, parse
from check_parity import MULTILINE_FORM, local_records

records = [*local_records(), MULTILINE_FORM]
cases = []
for i, text in enumerate(records):
    year = 1981 + i % 45  # Exercise every snapshot across the offline corpus.
    result = parse(text)
    cases.append([text, year, result, get_region_codes(result, year)])
json.dump(cases, sys.stdout)
