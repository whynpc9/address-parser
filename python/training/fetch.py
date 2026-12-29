"""Fetch pinned public Hugging Face data for training or external evaluation."""

import argparse
import hashlib
import os
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1] / ".datasets"
_CHEEZ = "CheezOne/pii-synthetic-chinese-japanese-korean-english/resolve/6aaac27b845637b231b5025b7869d1464aa6ea02"
_DEEPPARSE = "deepparse/worldwide-addresses/resolve/aa0c4ad133ae7fcd53e98f86aad8909edd3e6d5f"
_PANDI = "PandiChang/china-address-divisions/resolve/967d2dc01f09188b0124c6dd70acbff5a50ce09b"
_WAN = "wan9yu/pii-bench-zh/resolve/c350b94897af668517ff5de237d89f2ce2eaa6f0"

TRAIN = {
    "train_rule_zh.jsonl": (
        f"{_CHEEZ}/train_rule_zh.jsonl",
        "0d851d1534d4b360ec92b778c8aef7590c28900256c8c7e0ef5b2418a8b04e7a",
    ),
    "cn.parquet": (
        f"{_DEEPPARSE}/cn/chunk-0.parquet",
        "7f995fb1b23025d32df9b986a15e7fc1cb96d61048390c46fe94be3d5f485c1d",
    ),
}
EVAL = {
    "test_rule_zh.jsonl": (
        f"{_CHEEZ}/test_rule_zh.jsonl",
        "8920c97093ce21f9c2f6e244da67901453a7b27325ffb5f53a6b890437e2e6bb",
    ),
    "seed_v2.jsonl": (
        f"{_PANDI}/data/seed_v2.jsonl",
        "6ceb31a91fa638bfcb8475b60e89125ff5ee02f685f21bcba29f9a3decfa4443",
    ),
    "pii_bench_zh.jsonl": (
        f"{_WAN}/data/pii_bench_zh.jsonl",
        "bcaa54909fd69c6737b8e442c4d740ce1bf5b95b7d4af70b2f2692010e1ff7a5",
    ),
    "pii_bench_zh_chat.jsonl": (
        f"{_WAN}/data/pii_bench_zh_chat.jsonl",
        "4ddacd78dfac49b723032de5e1c29c432a44049245e03a8ea960c86bbf3b765c",
    ),
}


def fetch(files):
    ROOT.mkdir(exist_ok=True)
    endpoint = os.environ.get("HF_ENDPOINT", "https://huggingface.co").rstrip("/")
    for name, (path, expected) in files.items():
        out = ROOT / name
        if out.exists() and hashlib.sha256(out.read_bytes()).hexdigest() == expected:
            print(f"已验证 {name}")
            continue
        request = Request(
            f"{endpoint}/datasets/{path}",
            headers={"User-Agent": "cn-address-parser/0.1 (training data downloader)"},
        )
        with urlopen(request, timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"{name} 内容不匹配")
        out.write_bytes(data)
        print(f"已下载 {name}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("split", choices=["train", "eval", "all"])
    args = ap.parse_args()
    fetch({"train": TRAIN, "eval": EVAL, "all": TRAIN | EVAL}[args.split])
