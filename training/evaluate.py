"""Run external Hugging Face evaluations, leaving all samples in the local cache."""

import json
from collections import Counter

from address_parser import parse
from address_parser.regions import aliases

from .fetch import ROOT


def read(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def split_addresses():
    for example in read("seed_v2.jsonl"):
        if example["response"].startswith("{"):
            gold = json.loads(example["response"])
            yield (
                example["instruction"].rsplit("：", 1)[1],
                {
                    "province": gold["province"],
                    "city": gold["city"],
                    "district": gold["county"],
                    "detail": gold["township"] + gold["detail"],
                    "name": "",
                    "mobile": "",
                },
            )


def normalizations():
    for example in read("seed_v2.jsonl"):
        if example["response"].startswith("标准地址为："):
            yield (
                example["instruction"].rsplit("：", 1)[1],
                {"normalized": example["response"].split("：", 1)[1]},
            )


def contacts(file):
    for row in read(file):
        if sorted(e["type"] for e in row["entities"]) != ["address", "person", "phone"]:
            continue
        spans = {e["type"]: e["text"] for e in row["entities"]}
        yield (
            row["text"],
            {"name": spans["person"], "mobile": spans["phone"], "address": spans["address"]},
        )


def joined_addresses():
    """Recombine annotated spans from a separate split, omitting the surrounding letter."""
    labels = ["SURNAME", "GIVENNAME", "CITY", "STREET", "BUILDINGNUM", "DATE", "TELEPHONENUM"]
    for row in read("test_rule_zh.jsonl"):
        if [tag for _, _, tag in row["spans"]] != labels:
            continue
        family, given, region, road, building, _, phone = (
            row["text"][a:b] for a, b, _ in row["spans"]
        )
        name = family + given
        city, _, district = region.partition("市")
        detail = road + building
        landline = phone if phone.startswith("0") else ""
        mobile = "" if landline else phone.removeprefix("+86").replace(" ", "").replace("-", "")
        yield (
            region + detail + name + phone,
            {
                "city": city + "市",
                "district": district,
                "detail": detail,
                "name": name,
                "mobile": mobile,
                "landline": landline,
            },
        )


def compare(result, expected):
    p, c, d, tail = (result[key] for key in ("province", "city", "district", "detail"))
    if "normalized" in expected:
        return {"normalized": p + (c if c != p else "") + d + tail == expected["normalized"]}
    checks = {k: v == result.get(k) for k, v in expected.items()}
    if "address" in expected:
        # The formal subset explicitly repeats municipalities. Chat examples only
        # give a short district and detail, without a gold province or city.
        gold = expected["address"]
        checks["address"] = gold == p + c + d + tail or (
            bool(d) and any(gold == a + tail for a in (d, *aliases(d)))
        )
    return checks


def report(label, examples):
    hits = Counter()
    n = 0
    for text, expected in examples:
        flags = compare(parse(text), expected)
        hits.update(flags)
        hits["all"] += all(flags.values())
        n += 1
    if n == 0:
        raise ValueError(f"No rows loaded for {label}")
    print(label, n, " ".join(f"{k}={v}/{n} ({v / n:.2%})" for k, v in hits.items()))


if __name__ == "__main__":
    report("PandiChang split", split_addresses())
    report("PandiChang normalized", normalizations())
    report("PII Bench ZH formal", contacts("pii_bench_zh.jsonl"))
    report("PII Bench ZH chat", contacts("pii_bench_zh_chat.jsonl"))
    report("CheezOne joined", joined_addresses())
