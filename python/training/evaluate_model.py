"""Measure CRF and field-boundary errors separately on reproducible synthetic data."""

import re
from collections import Counter

from address_parser.backends import analyze
from address_parser.parser import _person
from address_parser.regions import resolve

from .samples import samples


def evaluate(examples):
    errors = Counter()
    for text, gold in examples:
        hits, tags = analyze(text)
        names = [m.span() for m in re.finditer("BI*E", gold)]
        predicted = [m.span() for m in re.finditer("BI*E", tags)]
        errors["records"] += 1
        errors["sequence"] += tags != gold
        errors["region_tags"] += re.sub("[^PCD]", "_", tags) != re.sub("[^PCD]", "_", gold)
        errors["name_spans"] += predicted != names
        errors["invalid_name"] += bool(re.search("[BIE]", re.sub("BI*E", "", tags)))

        # Samples already use the internal phone and label tokens. Compare
        # offsets here, before name cleanup or expansion of abbreviated places.
        region = resolve(text, tags, hits)
        match = re.search("[PCD].*[PCD]", gold)
        wrong_region = (region.start, region.end) != (match.span() if match else (0, 0))
        wrong_person = _person(text, tags, region) != (names[0] if names else (0, 0))
        errors["resolved_region"] += wrong_region
        errors["resolved_name"] += wrong_person
        errors["either_boundary"] += wrong_region or wrong_person
    return dict(errors)


if __name__ == "__main__":
    print(evaluate(samples(50000, 20270102, use_hf=True)))
