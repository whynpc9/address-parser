"""Map structured results against the administrative divisions of a chosen year."""

import unittest

from address_parser import get_region_codes, parse
from address_parser.regions import areas


def codes(province="", city="", district=""):
    return {"province_code": province, "city_code": city, "district_code": district}


class RegionCodesTest(unittest.TestCase):
    def test_year_overrides_current_adcode_without_mutating_result(self):
        result = parse("江苏南通崇川区幸福路1号")
        original = result.copy()
        self.assertEqual(result["adcode"], "320613")
        self.assertEqual(get_region_codes(result, 2019), codes("320000", "320600", "320602"))
        self.assertEqual(get_region_codes(result, 2020), codes("320000", "320600", "320613"))
        self.assertEqual(get_region_codes(result), get_region_codes(result, 2025))
        self.assertEqual(result, original)

    def test_city_and_district_codes_can_both_change(self):
        result = parse("新疆伊犁州奎屯市")
        for year in range(1981, 2026):
            if year < 1984:
                expected = codes("650000", "652400", "652402")
            elif year < 2001:
                expected = codes("650000", "654000", "654001")
            else:
                expected = codes("650000", "654000", "654003")
            self.assertEqual(get_region_codes(result, year), expected, year)

    def test_changes_of_jurisdiction_and_gaps(self):
        result = parse("重庆市渝北区龙溪街道")
        self.assertEqual(get_region_codes(result, 1996), codes())
        self.assertEqual(get_region_codes(result, 2024), codes("500000", "500000", "500112"))
        self.assertEqual(get_region_codes(result, 2025), codes("500000", "500000"))
        former = {"province": "四川省", "city": "重庆市", "district": "渝北区"}
        self.assertEqual(get_region_codes(former, 1996), codes("510000", "510200", "510218"))
        self.assertEqual(get_region_codes(former, 1997), codes("510000"))
        direct = {"province": "海南省", "district": "通什市"}
        self.assertEqual(get_region_codes(direct, 1988), codes("460000", "", "460001"))
        direct["city"] = "不存在的市"
        self.assertEqual(get_region_codes(direct, 1988), codes("460000"))
        result = parse("吉林长春农安县")
        for year in (1981, 1983):
            self.assertEqual(get_region_codes(result, year), codes("220000", "220100", "220122"))
        self.assertEqual(get_region_codes(result, 1982), codes("220000", "220100"))

    def test_partial_and_unofficial_paths(self):
        for text, expected in (
            ("", codes()),
            ("朝阳区", codes()),
            ("大安区", codes()),
            ("河北省桥西区", codes("130000")),
            ("广东省", codes("440000")),
            ("东莞市", codes("440000", "441900")),
            ("朝阳区望京街道", codes("110000", "110000", "110105")),
            ("吉林长春朝阳区", codes("220000", "220100", "220104")),
            ("湖北省仙桃市", codes("420000", "", "429004")),
            ("苏州工业园区", codes("320000", "320500")),
            ("四川成都高新区", codes("510000", "510100")),
            ("香港九龙油尖旺区", codes("810000")),
        ):
            with self.subTest(text=text):
                self.assertEqual(get_region_codes(parse(text)), expected)

    def test_current_snapshot_matches_all_canonical_paths(self):
        for province, city, district, code in areas():
            result = {"province": province, "city": city, "district": district}
            field = "district_code" if district else "city_code" if city else "province_code"
            self.assertEqual(get_region_codes(result)[field], code, result)

    def test_invalid_year_and_input(self):
        for year in (1980, 2026):
            with self.assertRaises(ValueError):
                get_region_codes({}, year)
        for year in (None, True, 2020.0, "2020"):
            with self.assertRaises(TypeError):
                get_region_codes({}, year)
        for invalid in (None, "", {"province": 44}):
            with self.assertRaises(TypeError):
                get_region_codes(invalid)
