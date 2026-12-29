"""Bundled data shared with the managed parser, including in zipapps."""

import json
from importlib.resources import files

DATA = files("address_parser") / "data"
LEXICON = json.loads((DATA / "lexicon.json").read_text("utf-8"))
