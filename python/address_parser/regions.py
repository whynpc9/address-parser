"""Administrative names and hierarchical matches for Chinese delivery addresses."""

import re
from collections import defaultdict
from functools import cache
from typing import NamedTuple

from ._resources import DATA, LEXICON
from .text import ADDRESS, MARKERS, NAME, SEPARATORS

MUNICIPALITIES = {"北京市", "天津市", "上海市", "重庆市"}


class Area(NamedTuple):
    province: str
    city: str = ""
    district: str = ""
    code: str = ""

    @property
    def level(self) -> str:
        if self.district:
            return "D"
        return "C" if self.city and self.city != self.province else "P"

    @property
    def name(self) -> str:
        return self.district or self.city or self.province


def areas():
    names = dict(line.split() for line in (DATA / "areas.txt").read_text("utf-8").splitlines())
    for code, name in names.items():
        province = names[code[:2] + "0000"]
        city = "" if code.endswith("0000") else names.get(code[:4] + "00", "")
        if province in MUNICIPALITIES:
            city = province
        yield Area(province, city, "" if code.endswith("00") else name, code)
    for filename in ("extra.txt", "delivery.txt"):
        for line in (DATA / filename).read_text("utf-8").splitlines():
            province, city, *districts = line.split()
            if filename == "extra.txt":
                yield Area(province, city)
            for district in districts:
                yield Area(province, city, district)


# Long ethnic designations are commonly abbreviated, e.g. 恩施州、延边、长阳县.
_AUTONOMY = re.compile(
    r"(?<=..)(?:土家|土|苗|彝|白|回|侗|布依|壮|傣|藏|羌|朝鲜|蒙古|哈尼|哈萨克|黎|满|"
    r"维吾尔|仡佬|瑶|畲|傈僳|景颇|柯尔克孜|毛南|仫佬|拉祜|佤|布朗|普米|"
    r"东乡|保安|撒拉|裕固|达斡尔|纳西|水|锡伯|独龙|塔吉克|各)族?"
    r".*自治[区县州旗]$"
)
_SHORT = {name: tuple(values) for name, values in LEXICON["aliases"].items()}


def aliases(name: str) -> tuple[str, ...]:
    if name in _SHORT:
        return _SHORT[name]
    if name.endswith(("回族区", "达斡尔族区")):
        stem = name.removesuffix("回族区").removesuffix("达斡尔族区")
        return stem, stem + "区", name[:-1]
    if "自治" in name:
        stem = _AUTONOMY.sub("", name)
        if len(stem) >= 2 and stem != name:
            return stem, stem + name[-1], name[:-1]
        return ()
    if name.endswith("地区"):
        return (name[:-2],)
    if len(name) > 2 and name[-1] in "省市区县旗盟":
        return (name[:-1],)
    return ()


class Hit(NamedTuple):
    start: int
    end: int
    area: Area
    full: bool


@cache
def _index():
    # A prefix index avoids trying every place name at every position.
    entries = defaultdict(list)
    sizes = defaultdict(set)
    for area in areas():
        for name in (area.name, *aliases(area.name)):
            entries[name].append(area)
            sizes[name[:2]].add(len(name))
    return dict(entries), {p: sorted(lengths, reverse=True) for p, lengths in sizes.items()}


def matches(text: str) -> dict[int, list[Hit]]:
    entries, sizes = _index()
    found = {}
    for i in range(len(text) - 1):
        for length in sizes.get(text[i : i + 2], ()):
            if i + length > len(text):
                continue
            name = text[i : i + length]
            for area in entries.get(name, ()):
                found.setdefault(i, []).append(Hit(i, i + length, area, area.name == name))
    return found


class Region(NamedTuple):
    area: Area
    start: int
    end: int


@cache
def _towns():
    towns = {}
    for line in (DATA / "towns.txt").read_text("utf-8").splitlines():
        code, *names = line.split()
        towns[code] = tuple(names)
    return towns


# An abbreviation inside a street or POI must stay in the detail, e.g. 中山路.
_ROAD = re.compile(
    r"(?:[东西南北中一二三四五六七八九十0-9]?(?:大道|大街|支路|路|街|巷|胡同|弄)|"
    r"镇|乡|村|社区|小区|花园|大学|学院|小学|中学|医院|大厦|广场|机场|公园|大桥|"
    r"(?:理工|交通|科技|财经|工业|电子科技|师范|农业|邮电|外国语)大学)"
)
_GAP = re.compile(
    r"[\s,/\\;:|、-]*(?:(?:市辖区|省直辖县级行政区划|自治区直辖县级行政区划)[\s,/-]*)?"
)
_ADDRESS_BODY = re.compile(r"[一-鿿]{2,10}(?:路|街|村|镇|乡|大道|花园|小区|大厦|园区|[0-9]+号)")
_ZONE = re.compile(r"高新区|经开区|高新技术(?:产业)?开发区|经济(?:技术)?开发区|工业园区")


def _related(parent: Area, child: Area) -> bool:
    if parent.province != child.province:
        return False
    if parent.level == "P":
        return child.level != "P"
    return parent.level == "C" and child.level == "D" and parent.city == child.city


def resolve(text: str, tags: str, hits: dict[int, list[Hit]]) -> Region:
    """Find a contiguous, parent-consistent path. Keep only agreed fields on ties."""
    best = (0, 0, 0)
    winners = []

    def visit(hit, start, base, depth):
        nonlocal best, winners
        i, end, area, full = hit
        level = area.level
        votes = tags[i:end]
        supported = votes.count(level) * 2 >= len(votes)
        j = _GAP.match(text, end).end()
        town = level == "D" and text.startswith(_towns().get(area.code, ()), j)
        score = base + (7 if full else 3) + 3 * supported + 9 * town
        if not full and (level == "P" or area.code.endswith("0100")):
            score += 2
        if depth == 0:
            # A name such as 张朝阳 may contain an unrelated city alias.
            if i and text[i - 1] == NAME:
                return
            if not i or text[i - 1] in SEPARATORS + MARKERS:
                score += 3
            elif tags[i - 1] != "E":
                score -= 4
            if i and text[i - 1] == ADDRESS:
                score += 3
        # Short district names are useful after a parent, risky in isolation.
        boundary = not i or text[i - 1] in SEPARATORS + ADDRESS or tags[i - 1] == "E"
        # Generic address-body matches also occur inside POIs (南山工业区).
        # Keep the fallback for omitted district suffixes before real streets.
        local = text.startswith(("工业区", "开发区"), end) or text.startswith("族乡", end + 1)
        strong = supported or (boundary and not local and _ADDRESS_BODY.match(text, end))
        if not full and i == 0 and end == len(text) and votes[0] not in "BI":
            strong = True
        # A road name may itself start with 花园, as in 北京海淀花园路.
        nested = (
            depth and supported and text.startswith(("花园路", "花园街", "花园镇", "花园村"), end)
        )
        valid = full or town or nested or (not _ROAD.match(text, end) and (depth > 0 or strong))
        if valid:
            # Across districts the character tagger can recognize a region, but
            # it cannot reliably distinguish homonyms such as 朝阳(市/区/县).
            if (
                not full
                and level != "P"
                and not town
                and strong
                and depth == 0
                and any(other.end == end and other.area.name != area.name for other in hits[i])
            ):
                score -= 3 * supported
            rank = (score, -start, end)
            if rank > best:
                best, winners = rank, [hit]
            elif rank == best:
                winners.append(hit)

        if level == "D" or depth >= 3:
            return
        for child in hits.get(j, ()):
            # 青岛市南京路 starts with 青岛市, while 青岛市南区 has an explicit 市南区.
            if not full and not child.full and text.startswith(area.name, i):
                continue
            duplicate = (
                child.area == area
                and level == "P"
                and (
                    child.full
                    or j > end
                    or any(_related(area, later.area) for later in hits.get(child.end, ()))
                )
            )
            if _related(area, child.area) or duplicate:
                visit(child, start, score + 3, depth + 1)

    for group in hits.values():
        for hit in group:
            visit(hit, hit.start, 0, 0)
    if not winners:
        return Region(Area(""), 0, 0)
    common = winners[0].area
    start, end = -best[1], best[2]
    if len(winners) > 1:
        common = Area(
            *(
                values[0] if len(set(values)) == 1 else ""
                for values in zip(*(hit.area for hit in winners))
            )
        )
        names = {hit.area.name for hit in winners}
        if len(names) > 1 and common.name not in names:
            # If even the canonical name is ambiguous, retain the original in detail.
            end = winners[0].start
    if common.city and not common.district:
        zone = _ZONE.match(text, _GAP.match(text, end).end())
        if zone:
            # A delivery zone is useful on a label, but has no county code.
            district = zone[0]
            if common.city == "苏州市" and district == "工业园区":
                district = "苏州工业园区"
            common = Area(common.province, common.city, district)
            end = zone.end()
    return Region(common, start, end)
