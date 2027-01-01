"""Optional CPU acceleration. Training and the portable parser share the reference code."""

import os
from functools import cache

from .model import _UNITS, COMPOUNDS, SURNAMES, TAGS, TITLES, _weights, predict
from .regions import Hit, _index, matches
from .text import MARKERS, NUMBER, SEPARATORS, TEL


@cache
def _extension():
    try:
        import _cn_address_native as extension
    except (ImportError, OSError):
        return None
    if getattr(extension, "API_VERSION", None) == 2 and getattr(extension, "TAGS", None) == TAGS:
        return extension
    return None


def available_backends() -> tuple[str, ...]:
    """Return only the backends usable on this CPU, in order of preference."""
    native = _extension()
    return (*native.backends(), "python") if native else ("python",)


@cache
def get_backend() -> str:
    """Select once per process. A forced backend must actually be available."""
    requested = os.getenv("CN_ADDRESS_BACKEND", "auto").strip().lower()
    if requested == "python":
        return requested
    choices = available_backends()
    if requested == "auto":
        return choices[0]
    if requested not in choices:
        raise RuntimeError(f"无法使用推理后端 {requested!r}，当前可用后端为 {', '.join(choices)}")
    return requested


def _reference(text):
    hits = matches(text)
    return hits, predict(text, hits)


def _native(name):
    # Send each spelling to the native prefix index once. Preserve all homonyms
    # and their order in Python for the shared hierarchy/ambiguity resolver.
    spellings = []
    entries = []
    ids = {}
    for word, areas in _index()[0].items():
        options = [(area, word == area.name) for area in areas]
        mask = 0
        affiliations = []
        for area, full in options:
            province = ids.setdefault(area.province, len(ids))
            city = ids.setdefault(area.city, len(ids))
            affiliations.append(("PCD".index(area.level), province, city))
            mask |= 1 << ("PCD".index(area.level) + (0 if full else 3))
        spellings.append((word, mask, affiliations))
        entries.append((len(word), options))
    engine = _extension().Engine(
        name,
        *_weights(),
        spellings,
        set(COMPOUNDS),
        set(TITLES),
        {
            "markers": MARKERS,
            "separators": SEPARATORS,
            "units": "".join(_UNITS),
            "surnames": SURNAMES,
            "phone": NUMBER + TEL,
        },
    )
    limit = engine.max_length

    def run(text):
        # Python integers are unbounded. Do not truncate unusually long records
        # or let them overflow the native signed 32-bit path scores.
        if len(text) > limit:
            return _reference(text)
        spans, tags = engine(text)
        hits = {}
        for start, index in spans:
            size, options = entries[index]
            group = hits.setdefault(start, [])
            for area, full in options:
                group.append(Hit(start, start + size, area, full))
        return hits, tags

    return run


@cache
def _analyzer():
    name = get_backend()
    return _reference if name == "python" else _native(name)


def analyze(text: str) -> tuple[dict[int, list[Hit]], str]:
    return _analyzer()(text)
