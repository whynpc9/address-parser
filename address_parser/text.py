"""Turn field labels and numbers into single tokens, preserving address spelling."""

import re
from typing import NamedTuple

# Private-use characters keep offsets identical in the model and the display text.
NAME, ADDRESS, TEL, ZIP, NUMBER, POSTCODE = (chr(0xE000 + i) for i in range(6))
MARKERS = NAME + ADDRESS + TEL + ZIP + NUMBER + POSTCODE
SEPARATORS = " \t\r\n,，;；:：、|/\\。=【】[]-"
TRIM = SEPARATORS + "—_~!?…"

_WIDTH = {i: i - 0xFEE0 for i in range(0xFF01, 0xFF5F)}
_WIDTH.update({ord(c): None for c in "\u200b\u200c\u200d\ufeff\ufe0f" + MARKERS})
_WIDTH.update(str.maketrans("　 －–—", "  ---"))
# Only the model sees these replacements. Names and detail retain their script.
_TRADITIONAL = str.maketrans(
    "臺灣區縣鄉鎮門號樓棟單層鄰巷裡華萬東廣龍劉陳張趙黃楊葉許蘇鄭吳馮謝羅鄧鄒蕭鄺"
    "園義內橋莊樹峽鶯蘆貢雙烏壢龜觀復霧岡勢豐後棲關廟將軍學營鹽鳳鳥頭彌蓮瑪愛"
    "島離龍風順聖濟別豐長樂慶雲貴寧陝蘭濱漢賽紹濰蘇濟無錫瀋遼寧陽運圍",
    "台湾区县乡镇门号楼栋单层邻巷里华万东广龙刘陈张赵黄杨叶许苏郑吴冯谢罗邓邹萧邝"
    "园义内桥庄树峡莺芦贡双乌坜龟观复雾冈势丰后栖关庙将军学营盐凤鸟头弥莲玛爱"
    "岛离龙风顺圣济别丰长乐庆云贵宁陕兰滨汉赛绍潍苏济无锡沈辽宁阳运围",
)
_LABELS = re.compile(
    r"[【\[]?(?:"
    r"(?P<address>(?:收货人?|收件人?|寄件人?|收件人所在|寄送|邮寄|配送|送货|送达|取件|"
    r"通讯|详细|联系|收貨人?|詳細|聯絡)?地\s*址(?:是|为)?|所在地区|所在區域|所在区域|(?<![一-鿿])地区(?=[\s:=])|"
    r"所在省市区|省市区(?:县)?(?=\s*[:=])|(?:请|麻烦)?(?:快递|包裹|外卖|帮我|给我)?"
    r"(?:邮寄|寄送|寄|送|发|配送)(?:到|至|往)|居住在|住在)"
    r"|(?P<tel>(?:收货人?|收件人?|联系|移动|固定|聯絡)?(?:手机(?:号码?)?|電話|电话(?:号码?)?|"
    r"手機(?:號碼?)?|座机|固话|联系方式|号码|(?i:tel|mobile))(?=[\s:=\]】(\d+]))"
    r"|(?P<name>(?:收货人|收件人|收貨人|联系人|聯絡人|收件者|签收人|寄件人)(?:姓名)?(?:是|为)?|"
    r"收货姓名|姓\s*名|(?:名字|联系)(?=\s*[:=])|联系(?=[㐀-鿿·]{2,6}\s*[+0-9]))"
    r"|(?P<zip>邮政编码|邮编|郵遞區號)"
    r")[】\]]?\s*[:=]?\s*"
)
_KEYS = {"name": NAME, "address": ADDRESS, "tel": TEL, "zip": ZIP}
_AREA_LABEL = re.compile(
    r"(?:(?<![㐀-鿿])|(?<=[省市区县]))"
    r"(?:省份?|地市|城市|市|区县|县区|区|县|街道|乡镇)\s*[:=]\s*"
)
_DIGITS = str.maketrans("零〇一幺二两三四五六七八九", "0011223456789")
_SPOKEN_MOBILE = re.compile(
    r"(?<![0-9])[1一幺][3-9三四五六七八九][0-9零〇一幺二两三四五六七八九]"
    r"(?:[ -]?[0-9零〇一幺二两三四五六七八九]{4}){2}(?![0-9])"
)
_MOBILE = re.compile(
    r"(?<![0-9])(?:\(?\+?(?:0086|86)\)?[ -]*)?"
    r"(1[3-9][0-9])[ -]?([0-9]{4}|\*{4})[ -]?([0-9]{4})(?![0-9])"
)
_ROOM_AND_MOBILE = re.compile(
    r"(?<=[楼栋座室房层幢元号梯弄-])([0-9]{1,5})(?=1[3-9][0-9]{9}(?![0-9]))"
)
_TW_MOBILE = re.compile(
    r"(?<![0-9])(?:(?:\+|00)886[ -]?0?|0)(9[0-9]{2})[ -]?([0-9]{3})[ -]?([0-9]{3})(?![0-9])"
)
_HK_MO_MOBILE = re.compile(
    r"(?<![0-9])(?:\+|00)(85[23])[ -]?([4-9][0-9]{3})[ -]?([0-9]{4})(?![0-9])"
)
_LANDLINE = re.compile(
    r"(?<![0-9])\(?(0(?:10|2[0-9]|[3-9][0-9]{2}))\)?[ -]?([0-9]{7,8})(?![0-9])"
    r"(?:[ ]*(?:转|#|-)[ ]*([0-9]{1,6})(?![0-9]))?"
)
_ZIP = re.compile(r"(?<![0-9A-Za-z])[0-9]{6}(?![0-9A-Za-z号室栋楼层弄单幢座房])")
_GREETING = re.compile(
    r"^(?:您好|你好|嗯+|唔|诶|好[的吧]?|OK|哦|啊|嘿|额|呃|哈+|那个|就是|然后|em+|麻烦了?)[,!\s]+",
    re.IGNORECASE,
)
_EMOJI = re.compile(r"[\u2600-\u27bf\U0001f000-\U0001faff]")
_NOTE = re.compile(r"(?:^|[,;\n\s])(?:备注\s*[:=]|请放|请勿|送前请)[^\n,;]*")


class Input(NamedTuple):
    raw: str
    text: str
    mobile: str
    landline: str
    postcode: str


def prepare(source: str) -> Input:
    if not isinstance(source, str):
        raise TypeError("地址必须是字符串")
    raw = source.translate(_WIDTH).strip()
    raw = re.sub(r"[ \t]+", " ", _EMOJI.sub(" ", raw)).strip()
    raw = _GREETING.sub("", raw)
    raw = _NOTE.sub(" ", raw)
    raw = re.sub(r"[,;\s]+(?:谢谢|多谢|辛苦了|麻烦了)[!。~\s]*$", "", raw)
    raw = re.sub(r"^(?:快递|外卖|配送|收货|寄件)(?:信息|订单|单)\s*:\s*", "", raw)
    raw = re.sub(r"(?:订单号|运单号|快递单号|订单编号)[:= ]*[a-zA-Z0-9-]+", " ", raw)
    # Convert only plausible full-length mobile numbers. Keep 二单元 and similar
    # Chinese numerals unchanged everywhere else.
    raw = _SPOKEN_MOBILE.sub(lambda m: m[0].translate(_DIGITS), raw)
    raw = _LABELS.sub(lambda m: _KEYS[m.lastgroup], raw)
    raw = _AREA_LABEL.sub(" ", raw)

    numbers = {}

    def capture(match, field, value):
        # Prefer a labeled phone over an unlabeled fallback number.
        labeled = bool(match.start() and match.string[match.start() - 1] in TEL + ZIP)
        if field not in numbers or (labeled and not numbers[field][1]):
            numbers[field] = value, labeled
        return POSTCODE if field == "postcode" else NUMBER

    def line(m):
        area, number, ext = m.groups()
        return capture(m, "landline", f"{area}-{number}" + (f"-{ext}" if ext else ""))

    def postcode(m):
        left = m.string[m.start() - 1] if m.start() else " "
        right = m.string[m.end() : m.end() + 1]
        if left == ZIP or (left in SEPARATORS + NUMBER and right in SEPARATORS + MARKERS):
            return capture(m, "postcode", m[0])
        return m[0]

    # Split a run of digits only when a building/room marker supplies a boundary.
    raw = _ROOM_AND_MOBILE.sub(r"\1 ", raw)
    raw = _MOBILE.sub(lambda m: capture(m, "mobile", "".join(m.groups())), raw)
    raw = _TW_MOBILE.sub(lambda m: capture(m, "mobile", "0" + "".join(m.groups())), raw)
    raw = _HK_MO_MOBILE.sub(lambda m: capture(m, "mobile", "+" + "".join(m.groups())), raw)
    raw = _LANDLINE.sub(line, raw)
    raw = _ZIP.sub(postcode, raw)
    raw = raw.replace("(" + NUMBER + ")", NUMBER)
    raw = re.sub(rf"({NUMBER})[\s.!?~。]*(?:[哈呵]+|ha(?:ha)+|h{{2,}})?$", r"\1", raw)
    return Input(
        raw,
        raw.translate(_TRADITIONAL),
        *(numbers.get(k, ("",))[0] for k in ("mobile", "landline", "postcode")),
    )
