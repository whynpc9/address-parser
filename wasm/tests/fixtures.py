"""Generate the same offline cases as the .NET comparison, using pure Python."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from check_parity import MULTILINE_FORM, local_records, parse

records = [*local_records(), MULTILINE_FORM]
json.dump([[text, parse(text)] for text in records], sys.stdout)
