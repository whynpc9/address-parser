"""Character CRF features shared between training and standard-library inference."""

import gzip
import json
from functools import cache
from operator import add
from struct import Struct

from ._resources import DATA, LEXICON
from .regions import Hit, _related
from .text import MARKERS, NUMBER, SEPARATORS, TEL

# Province, city, district, detail, beginning/interior/end of a name, other.
TAGS = "PCDABIEO"
MODEL_PATH = DATA / "crf.json.gz"
SURNAMES = LEXICON["surnames"]
COMPOUNDS = tuple(LEXICON["compounds"])
SURNAME_SET = frozenset(SURNAMES)
TITLES = tuple(LEXICON["titles"])
_UNITS = frozenset(LEXICON["units"])


def _kind(c: str) -> str:
    if c in MARKERS:
        return c
    if c in SEPARATORS:
        return "s"
    if c.isdigit():
        return "d"
    if c.isascii() and c.isalpha():
        return "a"
    if c in _UNITS:
        return "u"
    if c in SURNAME_SET:
        return "f"
    if "\u3400" <= c <= "\u9fff":
        return "h"
    return "x"


def features(text: str, hits: dict[int, list[Hit]]) -> list[list[str]]:
    """Sparse observation templates. Shared shape cues cover unseen characters."""
    kinds = "".join(map(_kind, text))
    chars = "".join(k if k in "sda" else c for c, k in zip(text, kinds))
    kinds, chars = "^^" + kinds + "$$", "^^" + chars + "$$"
    rows = []
    for i in range(2, len(text) + 2):
        row = [
            "b",
            "c" + chars[i],
            "<" + chars[i - 1],
            ">" + chars[i + 1],
            "k" + kinds[i],
            "l" + kinds[i - 1],
            "r" + kinds[i + 1],
            "L" + kinds[i - 2 : i],
            "R" + kinds[i + 1 : i + 3],
            "t" + kinds[i - 1 : i + 2],
        ]
        if chars[i : i + 2] in COMPOUNDS:
            row.append("compound")
        if chars[i] in SURNAME_SET:
            row.append("family")
        if chars[i : i + 2] in TITLES:
            row.append("title")
        rows.append(row)
    # Look ahead to the next field boundary, not just the next character. This
    # separates e.g. 张朝阳 + mobile from a city name inside an address.
    for start, c in enumerate(text):
        if c not in SURNAME_SET and text[start : start + 2] not in COMPOUNDS:
            continue
        for end in range(start + 2, min(len(text), start + 4) + 1):
            if kinds[end + 1] not in "hfu":
                break
            if end == len(text) or text[end] in MARKERS + SEPARATORS:
                cue = "phone" if text[end : end + 1] in (NUMBER, TEL) else "edge"
            elif end in hits:
                cue = "place"
            else:
                continue
            rows[start].append(cue + str(end - start))
            rows[end - 1].append("surname" + str(end - start))

    def mark(start, end, key):
        # Homonyms and overlapping spellings can supply the same observation.
        for i in range(start, end):
            feature = key + ("B" if i == start else "E" if i == end - 1 else "I")
            if feature not in rows[i]:
                rows[i].append(feature)

    for group in hits.values():
        for start, end, area, full in group:
            mark(start, end, ("g" if full else "a") + area.level)
            if start and "before" not in rows[start - 1]:
                rows[start - 1].append("before")
            if end < len(text) and "after" not in rows[end]:
                rows[end].append("after")
            if area.level == "D":
                continue
            # A compatible neighbour helps disambiguate short forms such as
            # 安徽/黄山/黄山. Field markers must break the chain.
            j = end
            while j < len(text) and text[j] in SEPARATORS:
                j += 1
            for child in hits.get(j, ()):
                if _related(area, child.area):
                    mark(start, end, "child" + area.level)
                    mark(j, child.end, "parent" + child.area.level)
    return rows


@cache
def _weights():
    model = json.loads(gzip.decompress(MODEL_PATH.read_bytes()))
    if model["tags"] != TAGS:
        raise ValueError("CRF 标签与解析器版本不匹配")
    return model["emissions"], model["transitions"]


# Eight signed scores share one integer, 32 bits apart, so one addition applies a
# whole feature row. The bias keeps each lane positive. It shifts every state
# equally, which leaves all comparisons and ties unchanged.
_LANES = Struct("<8I")


@cache
def _compiled():
    emissions, transitions = _weights()
    packed = {key: sum(w << 32 * j for j, w in enumerate(row)) for key, row in emissions.items()}
    peak = max(abs(w) for row in emissions.values() for w in row)
    # A position has at most 52 features (see the bound in native/module.cpp).
    bias = sum(64 * peak << 32 * j for j in range(8))
    return packed, tuple(zip(*transitions)), bias


def predict(text: str, hits: dict[int, list[Hit]]) -> str:
    """Viterbi decoding with quantized integer weights."""
    if not text:
        return ""
    weights, incoming, bias = _compiled()
    get, unpack = weights.get, _LANES.unpack
    previous = None
    paths = []
    for row in features(text, hits):
        total = bias
        for feature in row:
            total += get(feature, 0)
        scores = unpack(total.to_bytes(32, "little"))
        if previous is not None:
            p, c, d, a, b, i, e, o = previous
            scores = [
                score + max(p + tp, c + tc, d + td, a + ta, b + tb, i + ti, e + te, o + to)
                for score, (tp, tc, td, ta, tb, ti, te, to) in zip(scores, incoming)
            ]
        paths.append(scores)
        previous = scores
    # Recover predecessors only along the winning path. A tie keeps the first.
    state = previous.index(max(previous))
    result = [TAGS[state]]
    for scores in reversed(paths[:-1]):
        choices = list(map(add, scores, incoming[state]))
        state = choices.index(max(choices))
        result.append(TAGS[state])
    return "".join(reversed(result))
