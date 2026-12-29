"""Chinese address to JSON on the command line."""

import argparse
import json
import sys

from . import get_backend, parse_many

CHINESE_KEYS = {
    "province": "省",
    "city": "市",
    "district": "区县",
    "detail": "详细地址",
    "name": "联系人",
    "mobile": "手机",
    "landline": "座机",
    "postcode": "邮编",
    "adcode": "行政区划代码",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="离线解析中文收件地址，每条输出一行 JSON。")
    parser.add_argument("text", nargs="*", help="每个参数为一条地址，省略时逐行读取标准输入")
    parser.add_argument("--multiline", action="store_true", help="将标准输入的多行视作一条记录")
    parser.add_argument("--zh", action="store_true", help="使用中文 JSON 字段名")
    parser.add_argument("--show-backend", action="store_true", help="显示当前推理后端并退出")
    args = parser.parse_args()
    try:
        backend = get_backend()
    except RuntimeError as exc:
        parser.error(str(exc))
    if args.show_backend:
        print(backend)
        return
    if args.multiline and args.text:
        parser.error("--multiline 只用于标准输入")
    records = args.text or ([sys.stdin.read()] if args.multiline else sys.stdin)
    for result in parse_many(records):
        if args.zh:
            result = {CHINESE_KEYS[k]: value for k, value in result.items()}
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
