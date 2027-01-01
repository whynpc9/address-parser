import itertools
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from address_parser import parse
from address_parser.model import TAGS, _weights, features, predict
from address_parser.regions import areas, matches
from address_parser.text import NUMBER
from training.package import build


class ModelTest(unittest.TestCase):
    def test_related_neighbours_only(self):
        def links(text):
            return [
                [key for key in row if key.startswith(("parent", "child"))]
                for row in features(text, matches(text))
            ]

        rows = links("广东 / 深圳南山区")
        self.assertIn("childPB", rows[0])
        self.assertIn("parentCB", rows[5])
        self.assertIn("childCB", rows[5])
        self.assertIn("parentDB", rows[7])
        for row in rows:
            self.assertEqual(len(row), len(set(row)))
        for text in ("广东杭州", "广东" + NUMBER + "深圳"):
            self.assertFalse(any(links(text)))

    def test_name_transition_penalties(self):
        weights, transitions = _weights()
        for i, tag in enumerate(TAGS):
            for j, following in enumerate(TAGS):
                if (tag in "BI") != (following in "IE"):
                    self.assertLessEqual(transitions[i][j], -4000)
            if tag in "BI":
                self.assertLessEqual(weights[">$"][i], -4000)
            if tag in "IE":
                self.assertLessEqual(weights["<^"][i], -4000)

    def test_viterbi_finds_global_maximum(self):
        weights, transitions = _weights()
        for text in ("北京", "李娜" + NUMBER, "深圳市", "文三路"):
            hits = matches(text)
            emissions = [
                [sum(weights[f][k] for f in row if f in weights) for k in range(len(TAGS))]
                for row in features(text, hits)
            ]

            def score(path, emissions=emissions):
                local = sum(row[k] for row, k in zip(emissions, path))
                return local + sum(transitions[a][b] for a, b in itertools.pairwise(path))

            paths = itertools.product(range(len(TAGS)), repeat=len(text))
            decoded = tuple(TAGS.index(tag) for tag in predict(text, hits))
            self.assertEqual(score(decoded), max(map(score, paths)))

    def test_all_canonical_paths_and_room_numbers(self):
        # Exhaustive gazetteer consistency check, not an estimate of model accuracy.
        for place in areas():
            prefix = place.province
            if place.city != place.province:
                prefix += place.city
            prefix += place.district
            with self.subTest(address=prefix):
                record = parse(prefix + "幸福路88号")
                self.assertEqual(
                    (record["province"], record["city"], record["district"], record["adcode"]),
                    place,
                )
                self.assertEqual(record["detail"], "幸福路88号")
                self.assertEqual(record["name"], "")

    def test_archive_runs_without_site_packages_or_gpu(self):
        text = "李娜 13800138000 深圳市南山区科苑路8号"
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "address-parser.pyz"
            build(path)
            cmd = [sys.executable, "-I", "-S", str(path), text]
            run = subprocess.run(
                cmd,
                check=True,
                cwd=tmp,
                capture_output=True,
                env={**os.environ, "CUDA_VISIBLE_DEVICES": "", "CN_ADDRESS_BACKEND": "auto"},
            )
            self.assertEqual(json.loads(run.stdout), parse(text))
