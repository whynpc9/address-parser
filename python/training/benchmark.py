"""Single-process latency and throughput for representative synthetic records."""

import argparse
import os
import platform
import subprocess
import sys
from itertools import cycle, islice
from statistics import median, quantiles
from time import perf_counter_ns

from address_parser import available_backends, get_backend, parse
from address_parser.regions import areas

EXAMPLES = (
    "王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室",
    "上海市 浦东新区 世纪大道100号9层 赵女士 139-1234-5678",
    "收件人：欧阳小雨\n联系电话：+86 138 0013 8000\n地址：浙江省杭州市西湖区文三路1号",
    "北京市朝阳区望京街道阜通东大街8号SOHO中心B座 李先生 (010) 12345678转32",
    "四川省成都市武侯区人民南路四段9号二单元602室",
    "张华，广西南宁青秀区民族大道20号，13800001111，邮编530000",
    "江苏省苏州市吴中区木渎镇花园村三组7号，孙晓晓，18688889999",
    "海淀区上地十街10号",
)


def regional_examples():
    for province, city, district, _ in areas():
        address = province + (city if city != province else "") + district
        yield "王小明13800138000" + address + "幸福路88号"


def benchmark(count, regions=False):
    records = tuple(regional_examples()) if regions else EXAMPLES
    # Imports are already complete. The first parse includes the lazy data load.
    start = perf_counter_ns()
    parse(records[0])
    first = perf_counter_ns() - start
    for record in records[:100]:
        parse(record)
    times = []
    start = perf_counter_ns()
    for record in islice(cycle(records), count):
        t = perf_counter_ns()
        parse(record)
        times.append(perf_counter_ns() - t)
    elapsed = perf_counter_ns() - start
    p95 = quantiles(times, n=100, method="inclusive")[94]
    print(
        f"Python {platform.python_version()}, {platform.machine()}, {get_backend()}, "
        f"{count} records, first call {first / 1e6:.2f} ms"
    )
    print(
        f"p50 {median(times) / 1e6:.3f} ms, p95 {p95 / 1e6:.3f} ms, {count * 1e9 / elapsed:.0f} records/s"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=10000)
    parser.add_argument("--regions", action="store_true", help="循环解析所有规范区划路径")
    parser.add_argument("--compare", action="store_true", help="在独立进程中比较所有可用后端")
    args = parser.parse_args()
    if args.count < 2:
        parser.error("count must be at least 2")
    if args.compare:
        flags = ["-S"] if sys.flags.no_site else []
        cmd = [sys.executable, *flags, "-m", "training.benchmark", "--count", str(args.count)]
        if args.regions:
            cmd.append("--regions")
        for name in reversed(available_backends()):
            subprocess.run(cmd, env={**os.environ, "CN_ADDRESS_BACKEND": name}, check=True)
    else:
        benchmark(args.count, args.regions)
