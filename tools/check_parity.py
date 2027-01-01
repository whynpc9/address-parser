"""Compare the two public parsers on offline examples, one field at a time."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from address_parser import parse
from address_parser.__main__ import CHINESE_KEYS
from address_parser.regions import aliases, areas
from address_parser.text import ADDRESS, NAME, NUMBER, POSTCODE, TEL, ZIP
from training import evaluate
from training.samples import samples

MULTILINE_FORM = "收件人：欧阳小雨\n联系电话：+86 138-0013-8000\n所在地区：浙江省 / 杭州市 / 西湖区\n详细地址：文三路90号"


def local_records():
    yield from (
        "",
        " ",
        "朝阳区",
        "安徽/黄山/黄山/人和街道8号",
        "北京海淀花园路8号",
        "深圳市南山区幸福小区张三",
        "深圳市南山区学府路1号老刘车行13800138000",
        "浙江省杭州市西湖区文三路38号吴氏茶庄马娟红13800138000",
        "王小明收广东省深圳市南山区学府路1号",
        "收件人王小明收|13800138000",
        "\x1c广东省\x1d深圳市\x1e南山区\x1f科技园1号\x1c",
        "🌟王小明 📱13800138000 𠮷野家上海市浦东新区世纪大道100号",
    )
    for province, city, district, _ in areas():
        parts = (province, city if province != city else "", district)
        yield "王小明13800138000" + "".join(parts) + "幸福路88号"
        short = "".join((aliases(s) or (s,))[0] for s in parts if s)
        yield short + "南京东路1号A座202 欧阳小雨 139-1111-2222"

    # Expand the training placeholders before either parser sees the record.
    fields = str.maketrans(
        {
            NAME: "收件人：",
            ADDRESS: "地址：",
            TEL: "手机：",
            ZIP: "邮编：",
            NUMBER: "13800138000",
            POSTCODE: "010010",
            "\n": " ",
        }
    )
    for text, _ in samples(1024, seed=4209, use_hf=False):
        yield text.translate(fields)


def external_records():
    for group in (
        evaluate.split_addresses(),
        evaluate.normalizations(),
        evaluate.contacts("pii_bench_zh.jsonl"),
        evaluate.contacts("pii_bench_zh_chat.jsonl"),
        evaluate.joined_addresses(),
    ):
        for text, _ in group:
            yield text


def check(command, records, *options):
    stdin = (
        records[0] if "--multiline" in options else "".join(s + "\n" for s in records)
    )
    run = subprocess.run(
        [*command, *options],
        input=stdin,
        stdout=subprocess.PIPE,
        encoding="utf-8",
        check=True,
    )
    rows = run.stdout.splitlines()
    if len(records) != len(rows):
        raise AssertionError(
            f"Expected {len(records)} JSON records, received {len(rows)}"
        )
    for i, (text, line) in enumerate(zip(records, rows), 1):
        expected = parse(text)
        if "--zh" in options:
            expected = {CHINESE_KEYS[k]: v for k, v in expected.items()}
        actual = json.loads(line)
        if expected != actual:
            keys = sorted(
                k
                for k in expected.keys() | actual.keys()
                if expected.get(k) != actual.get(k)
            )
            raise AssertionError(f"Record {i} differs in {keys}")
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--eval", action="store_true", help="also use the cached evaluation data"
    )
    parser.add_argument(
        "--cli",
        type=Path,
        help="test an existing executable, such as a NativeAOT build",
    )
    args = parser.parse_args()
    if args.cli:
        command = [args.cli.resolve()]
    else:
        project = ROOT / "dotnet" / "samples" / "CnAddressParser.Cli"
        subprocess.run(
            ["dotnet", "build", "-c", "Release", "--nologo"], cwd=project, check=True
        )
        command = ["dotnet", project / "bin" / "Release" / "net10.0" / "cn-address.dll"]

    records = list(local_records())
    if args.eval:
        records.extend(external_records())
    count = check(command, records)
    count += check(command, [MULTILINE_FORM], "--multiline", "--zh")
    print(f"{count} records matched across all nine fields.")


if __name__ == "__main__":
    main()
