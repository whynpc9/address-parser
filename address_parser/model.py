"""Character CRF features shared between training and standard-library inference."""

import gzip
import json
from functools import cache

from .regions import DATA, Hit
from .text import MARKERS, NUMBER, SEPARATORS, TEL

# Province, city, district, detail, beginning/interior/end of a name, other.
TAGS = "PCDABIEO"
MODEL_PATH = DATA / "crf.json.gz"
SURNAMES = (
    "王李张刘陈杨黄赵吴周徐孙马朱胡郭何林高罗郑梁谢宋唐许韩冯邓曹彭曾肖田董潘袁蔡蒋余于杜叶"
    "程魏苏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏韦付方白邹孟熊秦邱江尹薛闫段雷龙史陶黎贺顾毛"
    "郝龚邵万钱严赖覃洪武莫孔汤向常温康施文牛樊葛邢安齐易乔伍庞颜倪庄聂章鲁岳翟殷詹申欧耿关"
    "兰焦俞左柳甘祝包宁尚符舒阮柯纪梅童凌毕单季裴霍涂成苗谷盛曲翁冉骆蓝路游辛靳封戴华费邰虞"
    "穆卫诸邬满岑尉闵鲍宣连萧沙阎邝晏蒲席管司屈蒙冷明谌仇巫商敖傅缪鞠车项乐佟冼栗柴卞祁禹滕"
    "窦卓茅匡尤柏酆褚昌廉殳强娄危荣池贲支昝广禄屠戚解应宗郁杭滑荀羊於惠甄家芮羿储汲邴糜松井"
    "富乌巴弓牧隗侯宓郗全班仲秋宫栾厉祖景束幸韶郜蓟薄印宿怀从鄂索咸籍蔺阴胥能苍双闻党贡劳逄"
    "扶堵宰郦雍桑寿畅饶燕濮别瞿充慕茹习艾鱼容古慎戈庾终暨居衡步都弘国寇阙东沃利蔚越夔隆师巩"
    "晁勾融訾简空养须丰巢蒯相查后荆红竺权逯盖益桓公区帅苑丘迟佘台原靖姬楼房尧朴"
)
COMPOUNDS = (
    "欧阳",
    "上官",
    "司马",
    "诸葛",
    "夏侯",
    "司徒",
    "东方",
    "皇甫",
    "慕容",
    "南宫",
    "令狐",
    "司空",
    "尉迟",
    "宇文",
    "端木",
    "公孙",
    "闻人",
    "长孙",
    "独孤",
    "钟离",
    "西门",
)
SURNAME_SET = frozenset(SURNAMES)
TITLES = ("先生", "女士", "小姐", "师傅", "老师", "经理", "同学", "阿姨")
_UNITS = frozenset(
    "路街道弄巷村镇乡里号栋室层楼单元幢座铺排组院门房园店苑厦站厂校馆仓场庭湾坊区市省县旗盟州桥寨港队"
)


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
    for group in hits.values():
        for start, end, area, full in group:
            key = ("g" if full else "a") + area.level
            for i in range(start, end):
                f = key + ("B" if i == start else "E" if i == end - 1 else "I")
                if f not in rows[i]:
                    rows[i].append(f)
            if start and "before" not in rows[start - 1]:
                rows[start - 1].append("before")
            if end < len(text) and "after" not in rows[end]:
                rows[end].append("after")
    return rows


@cache
def _weights():
    model = json.loads(gzip.decompress(MODEL_PATH.read_bytes()))
    if model["tags"] != TAGS:
        raise ValueError("CRF 标签与解析器版本不匹配")
    return model["emissions"], model["transitions"]


def predict(text: str, hits: dict[int, list[Hit]]) -> str:
    """Viterbi decoding with quantized integer weights."""
    if not text:
        return ""
    weights, transitions = _weights()
    states = range(len(TAGS))
    previous = None
    paths = []
    for row in features(text, hits):
        scores = [0] * len(TAGS)
        for feature in row:
            w = weights.get(feature)
            if w:
                for j in states:
                    scores[j] += w[j]
        if previous is not None:
            back = []
            for j in states:
                choices = [previous[k] + transitions[k][j] for k in states]
                best = max(choices)
                scores[j] += best
                back.append(choices.index(best))
            paths.append(back)
        previous = scores
    state = previous.index(max(previous))
    result = [TAGS[state]]
    for back in reversed(paths):
        state = back[state]
        result.append(TAGS[state])
    return "".join(reversed(result))
