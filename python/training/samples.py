"""Generate character-aligned shipping labels without storing any phone numbers."""

import json
import random
import re

from address_parser.model import COMPOUNDS, SURNAMES
from address_parser.regions import aliases, areas
from address_parser.text import ADDRESS, NAME, NUMBER, POSTCODE, TEL, ZIP

from .fetch import ROOT

GIVEN = (
    "一二三四五六明敏磊小晓欣芳娜红艳静伟平军杰鹏杰勇杰志浩超亮婷宇涵佳豪清林鑫"
    "东升冰云飞康利英霞梅诗华新美强峰琴倩文雅萍平天雨航晨轩辉欣彤丽建国慧春夏"
    "永雪宁刚聪艺佳泽洋博燕琪芳兰涛楠阳燕可乐心然晓萌佳玲楠怡立俊子安凯翔晨伟欢"
)
ROOTS = (  # noqa: SIM905
    "人民 中华 解放 和平 花园 南山 东湖 高新 万科 长安 同福 中山 西湖 阳光 海滨 五一 望京"
    " 朝阳 新华 上海 北京 文化 友谊 中关村 天府 滨江 滨河 西溪 科技 彩虹 东风 青年 春光"
    " 长江 广州 建国 西安 临江 金桥 和谐 民主 人和 双桥 金山 凤凰 江南 龙华 桂花 玉兰"
    " 成功 南京 武汉 湖南 长沙 东门 中心 文明 新城 迎春 西门 西山 江北 万达 创业 南湖"
    " 莲花 绿地 创新 河西 光明 江东 王家 李家 海棠 滨海 永兴 华润 宝安 小河 三里屯"
).split()
TITLES = ["先生", "女士", "小姐", "老师", "师傅", "经理", "同学", "阿姨"]


def hf_lexicons():
    """Use span annotations to extract names and streets, discarding all other fields."""
    import pyarrow.parquet as pq

    names, streets = set(), set()
    with (ROOT / "train_rule_zh.jsonl").open(encoding="utf-8") as f:
        for line in f:
            data = json.loads(line)
            spans, text = data["spans"], data["text"]
            for i, (a, b, label) in enumerate(spans):
                if label == "SURNAME" and i + 1 < len(spans):
                    c, d, following = spans[i + 1]
                    if following == "GIVENNAME" and b == c:
                        names.add(text[a:d])
                if label == "STREET":
                    streets.add(text[a:b])
    print(f"CheezOne: {len(names)} names, {len(streets)} streets")
    cn = set()
    for batch in pq.ParquetFile(ROOT / "cn.parquet").iter_batches(batch_size=8192):
        for item in batch.to_pylist():
            if item["Language"] != "zho":
                continue
            pairs = zip(item["Address"].split(), item["Tags"])
            street = "".join(word for word, tag in pairs if tag == "StreetName")
            if re.fullmatch(r"[一-鿿]{1,11}[路街道巷弄里]", street):
                cn.add(street)
    print(f"DeepParse: {len(cn)} streets")
    return sorted(names), sorted(streets | cn)


def samples(count: int, seed: int, use_hf: bool):
    rng = random.Random(seed)
    choose, chance, num = rng.choice, rng.random, rng.randint
    names, streets = hf_lexicons() if use_hf else ([], [])
    districts = [a for a in areas() if a.level == "D"]
    cities = [a for a in areas() if a.level == "C"]

    def name():
        family = choose(SURNAMES[:65] if chance() < 0.5 else SURNAMES)
        n = chance()
        if n < 0.12:
            return family + choose(TITLES)
        if n < 0.20:
            return choose(COMPOUNDS) + "".join(rng.choices(GIVEN, k=num(1, 2)))
        if n < 0.22:
            return choose(("小", "阿", "老")) + family
        if n < 0.25:
            return family + choose(("*", "**", "某某"))
        if n < 0.30:
            return choose(
                ("阿依古丽", "买买提·艾力", "小雨", "小林", "小明", "豆豆", "阿杰", "晓晓")
            )
        if n < 0.35:
            return family + choose(
                (
                    "朝阳",
                    "海宁",
                    "明",
                    "安",
                    "嘉兴",
                    "开平",
                    "金山",
                    "绍兴",
                    "东阳",
                    "光明",
                    "建华",
                    "海洋",
                    "小龙",
                )
            )
        if names and n < 0.74:
            return choose(names)
        return family + "".join(rng.choices(GIVEN, k=num(1, 2)))

    def detail():
        root = choose(ROOTS)
        road = root + choose(("路", "街", "大道", "大街", "南路", "西路", "街道", "支路", "巷"))
        if streets and chance() < 0.52:
            road = choose(streets)
        block = choose(ROOTS) + choose(
            (
                "花园",
                "小区",
                "大厦",
                "公寓",
                "广场",
                "新村",
                "城",
                "家园",
                "苑",
                "中心",
                "工业园",
                "湾",
            )
        )
        town = choose(ROOTS) + choose(
            ("镇", "乡", "街道", "社区", "开发区", "苗族乡", "村", "工业区")
        )
        room = str(num(101, 3204))
        building = str(num(1, 38)) + choose(("栋", "号楼", "幢", "座"))
        number = str(num(1, 1580)) + "号"
        unit = str(num(1, 6)) + "单元"
        if chance() < 0.11:
            return town + choose(ROOTS) + "村" + str(num(1, 15)) + "组" + number
        if chance() < 0.25:
            brand = choose(ROOTS) if chance() < 0.45 else "".join(rng.choices(GIVEN, k=num(2, 4)))
            poi = choose(
                (
                    "模具厂",
                    "维修店",
                    "集团",
                    "汽配城",
                    "公司",
                    "实业有限公司",
                    "客栈",
                    "照明",
                    "五金",
                    "便利店",
                    "专卖店",
                    "购物中心",
                    "学校",
                    "幼儿园",
                    "服饰",
                    "停车场",
                    "医院",
                    "花店",
                    "餐厅",
                    "酒店",
                    "汽车站",
                    "管理处",
                    "街道办事处",
                    "小卖部",
                    "电器",
                    "管理委员会",
                    "服务站",
                    "单元",
                    "超市",
                    "牛肉面",
                    "房地产",
                    "饭馆",
                    "药房",
                    "生鲜",
                    "大药房",
                    "物业",
                )
            )
            return choose((town, town + road, road + number, block, "")) + brand + poi
        prefix = town if chance() < 0.33 else ""
        body = choose(
            (
                road,
                road + number,
                road + number,
                road + number + block,
                road + number + choose(("院", "弄", "附3号", "甲", "写字楼")),
                road + number + " " + block,
                block,
                block,
                root + "大学",
                root + "科技有限公司",
            )
        )
        tail = choose(
            (
                "",
                "",
                "",
                building + unit + room + "室",
                building + room,
                building + room + "室",
                " " + str(num(1, 9)) + "-" + room,
                choose("ABCD") + "座" + room,
                str(num(1, 20)) + "楼",
                choose(
                    (
                        "门口",
                        "菜鸟驿站",
                        "南门",
                        "快递柜",
                        "物业",
                        "前台",
                        "东区",
                        "附近",
                        "收发室",
                        "门卫代收",
                        "对面",
                        "向南50米",
                    )
                ),
            )
        )
        return prefix + body + tail

    def address():
        a = choose(cities if chance() < 0.12 else districts)
        parts = []
        omit = chance()
        if omit < 0.52 or (a.province == a.city and omit < 0.92):
            parts.append((a.province, "P"))
        if a.city and omit < 0.85 and (a.city != a.province or chance() < 0.15):
            parts.append((a.city, "P" if a.city == a.province else "C"))
        if a.district and omit < 0.93:
            parts.append((a.district, "D"))
        sep = choose(("", "", "", "", "", "", " ", "/", "-", ","))
        chunks = []
        short = chance() < 0.48
        for value, tag in parts:
            if short and aliases(value) and chance() < (0.66 if tag == "D" else 0.8):
                value = choose(aliases(value))
            chunks.append((value, tag * len(value)))
        if not chunks or chance() < 0.93:
            value = detail()
            chunks.append((value, "A" * len(value)))
        obs = sep.join(x for x, _ in chunks)
        tags = ("O" * len(sep)).join(y for _, y in chunks)
        return obs, tags

    for _ in range(count):
        pieces = []
        labeled = chance() < 0.30
        if chance() < 0.95:
            obs, tags = address()
            pieces.append((ADDRESS + obs, "O" + tags) if labeled else (obs, tags))
        if chance() < 0.78:
            value = name()
            tags = "B" + "I" * (len(value) - 2) + "E"
            if labeled or chance() < 0.08:
                value, tags = NAME + value, "O" + tags
            if chance() < 0.06:
                value, tags = value + "收", tags + "O"
            pieces.append((value, tags))
        if chance() < 0.79 or not pieces:
            pieces.append((TEL + NUMBER, "OO") if labeled else (NUMBER, "O"))
        if chance() < 0.09:
            pieces.append((ZIP + POSTCODE, "OO"))
        rng.shuffle(pieces)
        sep = choose(("", "", "", "", " ", " ", ",", ";", "\n", "|", "-"))
        yield sep.join(x for x, _ in pieces), ("O" * len(sep)).join(y for _, y in pieces)


def training_samples(count: int, seed: int, use_hf: bool):
    """Reserve 6% for boundaries that resemble both contacts and businesses."""
    extra = count * 6 // 100
    yield from samples(count - extra, seed, use_hf)
    rng = random.Random(seed + 1)
    pick = rng.choice
    districts = [a for a in areas() if a.district and a.city and a.code]
    places = sorted({s for a in areas() for s in aliases(a.name) if len(s) == 2})
    for _ in range(extra):
        area = pick(districts)
        city = area.city if area.province != area.city else ""
        prefix = area.province + city + area.district
        tags = "P" * len(area.province) + "C" * len(city) + "D" * len(area.district)
        street = pick(ROOTS) + pick(("街", "路", "大道")) + str(rng.randint(1, 999)) + "号"
        family = pick(SURNAMES[:100])
        shop = (
            family
            + pick("家氏记")
            + pick(
                (
                    "卤菜",
                    "饺子",
                    "烧烤",
                    "汽修",
                    "烟酒",
                    "火锅",
                    "快餐",
                    "米粉",
                    "炒菜",
                    "诊所",
                    "点心",
                    "糕饼",
                    "眼科",
                    "童装",
                    "蛋糕",
                    "茶馆",
                    "水果",
                    "面包房",
                )
            )
        )
        stop = pick(("快递柜", "门岗", "门卫室", "自取柜", "快递点", "前台", "保安处", "收件处"))
        block = (
            pick(("金", "华", "龙", "万", "绿", "中"))
            + pick(ROOTS)
            + pick(("府", "城", "苑", "湾", "公馆", "花园"))
        )
        detail = street + pick((shop, stop, block, "", ""))
        given = "".join(rng.choices("沅熙昕汐珺洛恺玟澜颖姝皓予珏珊璇钦岚锦辰骁辰言宁", k=2))
        name = pick(SURNAMES[:100]) + pick((given, pick(places)))
        if rng.random() < 0.2:
            name = pick(COMPOUNDS) + given
        if rng.random() < 0.5:
            name = ""
        phone = NUMBER if rng.random() < 0.75 else ""
        name_tags = "B" + "I" * (len(name) - 2) + "E" if name else ""
        yield (
            prefix + detail + name + phone,
            tags + "A" * len(detail) + name_tags + "O" * len(phone),
        )
