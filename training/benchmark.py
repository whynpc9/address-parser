"""Single-process latency and throughput for representative synthetic records."""

import argparse
import platform
from itertools import cycle, islice
from statistics import median, quantiles
from time import perf_counter_ns

from address_parser import parse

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


def benchmark(count):
    # Imports are already complete. The first parse includes the lazy data load.
    start = perf_counter_ns()
    parse(EXAMPLES[0])
    first = perf_counter_ns() - start
    for record in EXAMPLES:
        parse(record)
    times = []
    start = perf_counter_ns()
    for record in islice(cycle(EXAMPLES), count):
        t = perf_counter_ns()
        parse(record)
        times.append(perf_counter_ns() - t)
    elapsed = perf_counter_ns() - start
    p95 = quantiles(times, n=100, method="inclusive")[94]
    print(f"Python {platform.python_version()}, {count} records, first call {first / 1e6:.2f} ms")
    print(
        f"p50 {median(times) / 1e6:.3f} ms, p95 {p95 / 1e6:.3f} ms, {count * 1e9 / elapsed:.0f} records/s"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=10000)
    args = parser.parse_args()
    if args.count < 2:
        parser.error("count must be at least 2")
    benchmark(args.count)
