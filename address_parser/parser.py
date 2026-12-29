"""Decode one shipping record at a time, with no network or model runtime dependency."""

import re
from collections.abc import Iterable, Iterator

from .model import COMPOUNDS, SURNAME_SET, predict
from .regions import Region, matches, resolve
from .text import ADDRESS, MARKERS, NAME, NUMBER, SEPARATORS, TEL, TRIM, prepare

_PERSON = re.compile(r"[㐀-鿿A-Za-z·•*]{1,24}")
_LATIN_NAME = re.compile(r"[A-Za-z]{1,32}(?:[ .'-][A-Za-z]{1,32}){0,3}")
_SPACED_NAME = re.compile(r"[㐀-鿿] [㐀-鿿]{1,2}(?![㐀-鿿])")
_TITLE = ("先生", "女士", "小姐", "经理", "师傅", "老师", "同学", "阿姨")
_BOUNDARIES = SEPARATORS + MARKERS + "()"
_MIDDLE_DOT = re.compile(r"(?<![㐀-鿿])[㐀-鿿]{1,8}[·•][㐀-鿿]{1,8}(?![㐀-鿿])")
_RECEIPT = re.compile(r"\s*(?:\((?:收|先生|女士|小姐)\)|收(?=$|[\s,;]|" + NUMBER + "))")
_ISOLATED = re.compile(r"(?:(?<![㐀-鿿])|(?<=[号栋室层座楼幢]))(?=([㐀-鿿*]{2,4})(?![㐀-鿿]))")
_PLACE_END = (
    "路",
    "村",
    "街",
    "镇",
    "乡",
    "区",
    "县",
    "市",
    "楼",
    "室",
    "号",
    "栋",
    "店",
    "厂",
    "校",
    "园",
    "门",
    "车站",
    "物流",
    "单元",
    "公司",
    "商场",
    "广场",
    "大厦",
    "物业",
    "小卖部",
    "中心",
    "前台",
    "驿站",
    "医院",
    "学校",
    "大学",
    "代收",
    "收发室",
    "快递",
    "工作室",
    "办公室",
    "别墅",
    "客栈",
    "项目部",
    "服务部",
    "总经理",
    "仓库",
    "国际",
    "公寓",
    "收货",
    "保安室",
    "餐馆",
    "餐厅",
    "饭馆",
    "酒店",
    "超市",
    "药房",
    "生鲜",
    "干果",
    "牛肉面",
    "房地产",
    "集团",
    "建材",
    "汽修",
    "五金",
    "服饰",
    "管理处",
    "印象",
    "物流园",
    "办事处",
)
_COUNTRY = re.compile(r"(?:中华人民共和国|中国大陆|中国)[\s,/-]*$")


def _person(text: str, tags: str, region: Region) -> tuple[int, int]:
    """Prefer labeled contacts, then model spans, then isolated surnames near a phone."""
    for key in re.finditer(NAME, text):
        start = key.end()
        stop = region.start if start < region.start else len(text)
        latin = _LATIN_NAME.match(text, start, stop)
        if latin and (latin.end() == stop or text[latin.end()] in _BOUNDARIES):
            return latin.span()
        m = _SPACED_NAME.match(text, start, stop) or _PERSON.match(text, start, stop)
        if m:
            end = m.end()
            if end - start > 4 and "E" in tags[start:end] and "·" not in m[0]:
                end = tags.index("E", start, end) + 1
            return start, end

    # Overlapping candidates allow 万里 to follow the 号 in 18号万里.
    spans = {m.span(1): 0 for m in _ISOLATED.finditer(text)}
    spans.update((m.span(), 3) for m in re.finditer("BI*E", tags))
    spans.update((m.span(), 3) for m in _MIDDLE_DOT.finditer(text))
    best, choice = 0, (0, 0)
    for (start, end), evidence in spans.items():
        if start < region.end and end > region.start:
            continue
        value = text[start:end]
        if not (_PERSON.fullmatch(value) or _SPACED_NAME.fullmatch(value)) or value.endswith(
            _PLACE_END
        ):
            continue
        if value.startswith(("管委", "管理")) or value in ("中国", "中国大陆"):
            continue
        title = value.endswith(_TITLE)
        if len(value) > 4 and "·" not in value and not title:
            continue
        signed = bool(_RECEIPT.match(text, end))
        if end < len(text) and text[end] not in _BOUNDARIES and end != region.start and not signed:
            continue
        isolated = start == region.end or start == 0 or text[start - 1] in _BOUNDARIES
        family = value[0] in SURNAME_SET or value.startswith(COMPOUNDS + ("老", "小", "阿"))
        phone = text[end : end + 6].lstrip(SEPARATORS).startswith((NUMBER, TEL)) or (
            text[max(0, start - 6) : start].rstrip(SEPARATORS).endswith(NUMBER)
        )
        if not evidence and not (family and (phone or signed)):
            continue
        if not (family or title or phone or signed or "·" in value):
            continue
        if not (family or isolated or title or "·" in value):
            continue
        # Do not strip a plausible-looking suffix from a building or company
        # without a separator, a phone, or a preceding room number.
        if not isolated and not (
            phone
            or signed
            or title
            or text[start - 1].isdigit()
            or text[start - 1] in "号栋室层座楼幢"
        ):
            continue
        score = (
            evidence
            + 6 * phone
            + 5 * signed
            + 3 * isolated
            + 2 * title
            + family
            + 8 * (end == region.start)
        )
        if score > best:
            best, choice = score, (start, end)
    return choice


def parse(text: str) -> dict[str, str]:
    """Parse one Chinese address. Unavailable or ambiguous fields are empty strings."""
    record = prepare(text)
    # In "王小明在…", 在 separates a contact and an address, even without punctuation.
    intro = re.match(r"([㐀-鿿]{2,4})在(?=[㐀-鿿]{2})", record.text)
    if intro and intro[1][0] in SURNAME_SET:
        pos = intro.end() - 1
        record = record._replace(
            raw=record.raw[:pos] + ADDRESS + record.raw[pos + 1 :],
            text=record.text[:pos] + ADDRESS + record.text[pos + 1 :],
        )
    hits = matches(record.text)
    tags = predict(record.text, hits)
    region = resolve(record.text, tags, hits)
    country = _COUNTRY.search(record.raw, 0, region.start)
    if country:
        region = region._replace(start=country.start())
    start, end = _person(record.text, tags, region)
    name = record.raw[start:end]
    if _SPACED_NAME.fullmatch(name):
        name = name.replace(" ", "")
    raw = record.raw
    if name:
        tail = _RECEIPT.match(raw, end)
        if tail:
            end = tail.end()
    keep = list(raw)
    for left, right in ((start, end), (region.start, region.end)):
        keep[left:right] = [" "] * (right - left)
    detail = "".join(keep)
    detail = re.sub(f"[{MARKERS}]+", " ", detail)
    detail = re.sub(r"\([\s,;]*\)", " ", detail)
    detail = re.sub(r"[,;][\s,;]*[,;]", ",", detail)
    detail = re.sub(r"\s+", " ", detail).strip(TRIM)
    detail = re.sub(r"(?<=[㐀-鿿]) (?=[㐀-鿿])", "", detail)
    return {
        "province": region.area.province,
        "city": region.area.city,
        "district": region.area.district,
        "detail": detail,
        "name": name,
        "mobile": record.mobile,
        "landline": record.landline,
        "postcode": record.postcode,
        "adcode": region.area.code,
    }


def parse_many(records: Iterable[str]) -> Iterator[dict[str, str]]:
    """Parse lazily so that large inputs need not fit in memory."""
    for record in records:
        yield parse(record)
