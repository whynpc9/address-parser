"""Compare accelerated results against the portable implementation on the same CPU."""

import os
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from address_parser import available_backends, backends, get_backend
from address_parser.regions import aliases, areas
from address_parser.text import prepare
from training.samples import samples


class DispatchTest(unittest.TestCase):
    def query(self, name):
        flags = ["-S"] if sys.flags.no_site else []
        return subprocess.run(
            [sys.executable, *flags, "-m", "address_parser", "--show-backend"],
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "CN_ADDRESS_BACKEND": name},
        )

    def test_auto_uses_supported_backend(self):
        choices = available_backends()
        self.assertEqual(choices[-1], "python")
        self.assertEqual(self.query("auto").stdout.strip(), choices[0])
        self.assertIn(get_backend(), choices)
        for name in choices:
            self.assertEqual(self.query(name).stdout.strip(), name)

    def test_does_not_force_unsupported_instructions(self):
        unsupported = {"avx2", "neon", "unknown"} - set(available_backends())
        for name in unsupported:
            run = self.query(name)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("无法使用推理后端", run.stderr)

    def test_old_extension_cannot_ignore_hierarchy_features(self):
        legacy = SimpleNamespace(API_VERSION=1, TAGS="PCDABIEO")
        backends._extension.cache_clear()
        self.addCleanup(backends._extension.cache_clear)
        with patch.dict(sys.modules, {"_cn_address_native": legacy}):
            self.assertEqual(available_backends(), ("python",))

    def test_missing_extension(self):
        get_backend.cache_clear()
        self.addCleanup(get_backend.cache_clear)
        with patch.object(backends, "_extension", return_value=None):
            self.assertEqual(available_backends(), ("python",))
            with patch.dict(os.environ, CN_ADDRESS_BACKEND="auto"):
                self.assertEqual(get_backend(), "python")


@unittest.skipUnless("generic" in available_backends(), "optional native extension not installed")
class NativeParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analyzers = {
            name: backends._native(name) for name in available_backends() if name != "python"
        }

    def compare(self, text):
        expected = backends._reference(text)
        for name, analyze in self.analyzers.items():
            # Compare all candidate spans (including homonyms) and the full tag
            # sequence. Final field comparisons alone can hide a decoder bug.
            self.assertEqual(analyze(text), expected, (name, text))

    def test_every_short_region_path(self):
        for province, city, district, _ in areas():
            parts = (province, city if city != province else "", district)
            short = "".join((aliases(s) or (s,))[0] for s in parts if s)
            self.compare(prepare(short + "南京东路1号A座202 欧阳小雨 139-1111-2222").text)

    def test_generated_and_unusual_inputs(self):
        for text, _ in samples(512, 4209, use_hf=False):
            self.compare(text)
        for text in (
            "",
            "王",
            "朝阳区",
            "安徽/黄山/黄山/人和街道8号",
            "广东 / 深圳南山区",
            "广东杭州",
            "广东13800138000深圳",
            "北京市北京朝阳区望京街道",
            "张朝阳\0中山路²１０号𠮷野家",
            "aA³۹ß\ud800",
            "臺北市大安區信義路",
            "【收件人】李女士\n手机 +86 138 0013 8000 详细地址：上海浦东新区1栋",
        ):
            self.compare(text)
            self.compare(prepare(text).text)

    def test_ties_use_lowest_predecessor(self):
        zeros = [0] * 8
        transitions = [zeros for _ in range(8)]
        # Only the final character favors tag 7. Every predecessor is tied.
        with patch.object(backends, "_weights", return_value=({"c末": [0] * 7 + [1]}, transitions)):
            for name in self.analyzers:
                self.assertEqual(backends._native(name)("相同末")[1], "PPO")

    def test_score_limit_falls_back_without_truncation(self):
        # Simulate large weights so the safe int32 length is only one character.
        weights = {"b": [40_000_000] * 8}
        with patch.object(backends, "_weights", return_value=(weights, [[0] * 8] * 8)):
            run = backends._native("generic")
        text = "深圳市南山区科苑路15号"
        expected = backends._reference(text)
        with patch.object(backends, "_reference", wraps=backends._reference) as reference:
            self.assertEqual(run("李")[1], "P")
            reference.assert_not_called()
            self.assertEqual(run(text), expected)
            reference.assert_called_once_with(text)
