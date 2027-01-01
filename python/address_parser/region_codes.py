"""Look up six-digit administrative codes in year-end snapshots."""

import gzip
from collections import defaultdict
from collections.abc import Mapping
from functools import cache

from ._resources import DATA
from .regions import MUNICIPALITIES

_FIRST_YEAR = 1981
_LAST_YEAR = 2025


@cache
def _index():
    entries = defaultdict(list)
    with (
        (DATA / "region_codes.txt.gz").open("rb") as source,
        gzip.open(source, "rt", encoding="utf-8") as rows,
    ):
        for row in rows:
            first, last, code, parent, name = row.split()
            entries[parent, name, not code.endswith("00")].append((int(first), int(last), code))
    return dict(entries)


def get_region_codes(result: Mapping[str, str], year: int = _LAST_YEAR) -> dict[str, str]:
    """Map canonical province, city and district names to six-digit codes for 1981–2025.

    Missing or unmatched levels stay empty. The input and its current adcode are unchanged.
    """
    if not isinstance(year, int) or isinstance(year, bool):
        raise TypeError("year must be an integer")
    if not _FIRST_YEAR <= year <= _LAST_YEAR:
        raise ValueError(f"year must be between {_FIRST_YEAR} and {_LAST_YEAR}")
    if not isinstance(result, Mapping):
        raise TypeError("result must be a mapping")
    province, city, district = (result.get(key, "") for key in ("province", "city", "district"))
    if not all(isinstance(name, str) for name in (province, city, district)):
        raise TypeError("province, city and district must be strings")

    def lookup(parent, name, is_district=False):
        if parent and name:
            for start, end, code in _index().get((parent, name, is_district), ()):
                if start <= year <= end:
                    return code
        return ""

    province_code = lookup("-", province)
    if city == province and province in MUNICIPALITIES:
        city_code = province_code
    else:
        city_code = lookup(province_code, city)
    # Only a missing city permits a direct county. Never skip a conflicting parent.
    district_code = lookup(city_code if city else province_code, district, True)
    return {
        "province_code": province_code,
        "city_code": city_code,
        "district_code": district_code,
    }
