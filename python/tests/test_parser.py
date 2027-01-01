"""End-to-end tests using fabricated contacts and addresses."""

import json
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor

from address_parser import parse, parse_many

FIELDS = [
    "province",
    "city",
    "district",
    "detail",
    "name",
    "mobile",
    "landline",
    "postcode",
    "adcode",
]


class AddressTest(unittest.TestCase):
    def check(self, text, *values, **fields):
        expected = dict.fromkeys(FIELDS, "")
        expected.update(zip(FIELDS, values))
        expected.update(fields)
        self.assertEqual(parse(text), expected)

    def test_joined_text(self):
        self.check(
            "王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室",
            "广东省",
            "深圳市",
            "南山区",
            "粤海街道科苑路15号A栋302室",
            "王小明",
            "13800138000",
            adcode="440305",
        )
        self.check(
            "北京市朝阳区建国路88号SOHO现代城A座1201王小明13800138000",
            "北京市",
            "北京市",
            "朝阳区",
            "建国路88号SOHO现代城A座1201",
            "王小明",
            "13800138000",
            adcode="110105",
        )
        self.check(
            "上海市浦东新区世纪大道100号张三13800009999",
            "上海市",
            "上海市",
            "浦东新区",
            "世纪大道100号",
            "张三",
            "13800009999",
            adcode="310115",
        )

    def test_structured_form(self):
        self.check(
            "【收件人】欧阳娜娜\n手机号码：＋８６ １３８－００１３－８０００\n"
            "所在地区：浙江省 / 杭州市 / 西湖区\n详细地址：文新街道 文三路９０号\n邮政编码：３１００１２",
            "浙江省",
            "杭州市",
            "西湖区",
            "文新街道文三路90号",
            "欧阳娜娜",
            "13800138000",
            postcode="310012",
            adcode="330106",
        )
        self.check(
            "收货人: 陈小红 电话: 131 1234 5678 省份: 广东省 城市: 深圳市 区县: 南山区 详细地址: 南头街道101号",
            "广东省",
            "深圳市",
            "南山区",
            "南头街道101号",
            "陈小红",
            "13112345678",
            adcode="440305",
        )

    def test_punctuation_country_and_repeated_city(self):
        self.check(
            "收货地址：中国上海市 上海市 黄浦区 南京东路18号（北门），张三（收），13800138000",
            "上海市",
            "上海市",
            "黄浦区",
            "南京东路18号(北门)",
            "张三",
            "13800138000",
            adcode="310101",
        )
        self.check(
            "北京市市辖区海淀区中关村南大街5号（李雷 13800138000）",
            "北京市",
            "北京市",
            "海淀区",
            "中关村南大街5号",
            "李雷",
            "13800138000",
            adcode="110108",
        )

    def test_partial_addresses(self):
        self.check(
            "海淀区上地十街10号", "北京市", "北京市", "海淀区", "上地十街10号", adcode="110108"
        )
        self.check("朝阳区建国路1号", district="朝阳区", detail="建国路1号")
        self.check("西湖区", district="西湖区")
        self.check("广东省", province="广东省", adcode="440000")
        self.check("陈先生 13800138000", name="陈先生", mobile="13800138000")
        self.check("详细地址：幸福小区2栋301", detail="幸福小区2栋301")
        self.check(
            "浙江杭州西湖文三路90号", "浙江省", "杭州市", "西湖区", "文三路90号", adcode="330106"
        )

    def test_homonyms(self):
        for text, province, city, district, detail, code in (
            (
                "朝阳区望京街道阜通东大街1号",
                "北京市",
                "北京市",
                "朝阳区",
                "望京街道阜通东大街1号",
                "110105",
            ),
            (
                "朝阳区南湖街道前进大街88号",
                "吉林省",
                "长春市",
                "朝阳区",
                "南湖街道前进大街88号",
                "220104",
            ),
            ("南山区粤海街道科技园", "广东省", "深圳市", "南山区", "粤海街道科技园", "440305"),
            ("杭州市西湖区西溪路1号", "浙江省", "杭州市", "西湖区", "西溪路1号", "330106"),
            ("南昌市西湖区孺子路1号", "江西省", "南昌市", "西湖区", "孺子路1号", "360103"),
        ):
            with self.subTest(text=text):
                self.check(text, province, city, district, detail, adcode=code)

    def test_non_standard_levels(self):
        self.check(
            "广东东莞虎门镇太沙路12号", "广东省", "东莞市", "", "虎门镇太沙路12号", adcode="441900"
        )
        self.check(
            "湖北省仙桃市干河街道解放路1号",
            "湖北省",
            "",
            "仙桃市",
            "干河街道解放路1号",
            adcode="429004",
        )
        self.check(
            "云南大理州大理市下关镇建设路1号",
            "云南省",
            "大理白族自治州",
            "大理市",
            "下关镇建设路1号",
            adcode="532901",
        )
        self.check(
            "内蒙古呼和浩特市新城区新华东街5号",
            "内蒙古自治区",
            "呼和浩特市",
            "新城区",
            "新华东街5号",
            adcode="150102",
        )
        self.check(
            "广西南宁青秀区民族大道1号",
            "广西壮族自治区",
            "南宁市",
            "青秀区",
            "民族大道1号",
            adcode="450103",
        )
        self.check(
            "新疆阿克苏地区 阿克苏市 友谊路8号",
            "新疆维吾尔自治区",
            "阿克苏地区",
            "阿克苏市",
            "友谊路8号",
            adcode="652901",
        )
        self.check(
            "浙江金华义乌市稠城街道", "浙江省", "金华市", "义乌市", "稠城街道", adcode="330782"
        )

    def test_delivery_zones_have_no_invented_code(self):
        self.check("四川成都高新区天府三街88号", "四川省", "成都市", "高新区", "天府三街88号")
        self.check("苏州工业园区星海街1号", "江苏省", "苏州市", "苏州工业园区", "星海街1号")
        self.check(
            "重庆市渝北区龙溪街道红锦大道1号", "重庆市", "重庆市", "渝北区", "龙溪街道红锦大道1号"
        )

    def test_street_names_are_not_cities(self):
        for detail in (
            "南京东路123号",
            "长安街1号",
            "中山路5号",
            "北京大学",
            "中国人民大学",
            "陈记牛肉面",
        ):
            with self.subTest(detail=detail):
                self.check(detail, detail=detail)
        self.check(
            "南京市鼓楼区北京西路1号", "江苏省", "南京市", "鼓楼区", "北京西路1号", adcode="320106"
        )
        self.check("山东省青岛市南京路58号", "山东省", "青岛市", "", "南京路58号", adcode="370200")
        self.check(
            "青岛市市南区香港中路12号",
            "山东省",
            "青岛市",
            "市南区",
            "香港中路12号",
            adcode="370202",
        )
        self.check(
            "广东省深圳市深圳湾科技生态园",
            "广东省",
            "深圳市",
            "",
            "深圳湾科技生态园",
            adcode="440300",
        )

    def test_phone_boundaries(self):
        self.check(
            "邮编 010010 电话 (010) 12345678转666 手机 0086-139-8888-7777",
            mobile="13988887777",
            landline="010-12345678-666",
            postcode="010010",
        )
        self.check("13812345678 手机：13911112222", mobile="13911112222")
        self.check("王** 138****5678", name="王**", mobile="138****5678")
        self.check("科苑路8号A栋30113800138000", detail="科苑路8号A栋301", mobile="13800138000")
        for text in ("123456789012345678", "快递单号SF13800138000", "12300000000", "138001380001"):
            with self.subTest(text=text):
                self.assertEqual(parse(text)["mobile"], "")
        self.assertEqual(parse("电话：123456")["postcode"], "")
        self.check("光明路1号A栋123456室", detail="光明路1号A栋123456室")

    def test_contact_positions(self):
        for person, record in (
            ("张朝阳", "北京市西城区西长安街1号 张朝阳 13812345678"),
            ("孙女士", "孙女士 13812345678 北京市西城区西长安街1号"),
            ("阿依古丽", "13812345678 阿依古丽 北京市西城区西长安街1号"),
            ("艾力·买买提", "北京市西城区西长安街1号 艾力·买买提 13812345678"),
            ("李四", "请寄到北京市西城区西长安街1号 联系人李四 手机13812345678，谢谢"),
        ):
            with self.subTest(person=person):
                self.check(
                    record,
                    "北京市",
                    "北京市",
                    "西城区",
                    "西长安街1号",
                    person,
                    "13812345678",
                    adcode="110102",
                )

    def test_traditional_and_local_phones(self):
        self.check(
            "聯絡人：陳小姐 手機：+886 912 345 678 地址：臺北市大安區信義路三段5號3樓",
            "台湾省",
            "台北市",
            "大安区",
            "信義路三段5號3樓",
            "陳小姐",
            "0912345678",
        )
        self.check(
            "香港九龍油尖旺區彌敦道100號 +852 6123 4567",
            "香港特别行政区",
            "九龙",
            "油尖旺区",
            "彌敦道100號",
            mobile="+85261234567",
        )

    def test_field_separators_and_contact_spelling(self):
        self.check(
            "省:广东省市:深圳市区:南山区地址:科技园 13800138000 张三",
            "广东省",
            "深圳市",
            "南山区",
            "科技园",
            "张三",
            "13800138000",
            adcode="440305",
        )
        self.check(
            "北京市北京朝阳区建国路1号",
            "北京市",
            "北京市",
            "朝阳区",
            "建国路1号",
            adcode="110105",
        )
        self.check(
            "河南郑州市管城区紫荆山路1号",
            "河南省",
            "郑州市",
            "管城回族区",
            "紫荆山路1号",
            adcode="410104",
        )
        self.check(
            "赵六-13712345678-河南省郑州市金水区花园路36号1-2-301",
            "河南省",
            "郑州市",
            "金水区",
            "花园路36号1-2-301",
            "赵六",
            "13712345678",
            adcode="410105",
        )
        self.check(
            "收件人：张 三 手机幺三八 零零一三 八零零零 广东深圳南山区学府路一号二栋三单元",
            "广东省",
            "深圳市",
            "南山区",
            "学府路一号二栋三单元",
            "张三",
            "13800138000",
            adcode="440305",
        )
        self.check(
            "收件人: Mary Wang 手机: 13511112222 广东深圳南山科技园",
            "广东省",
            "深圳市",
            "南山区",
            "科技园",
            "Mary Wang",
            "13511112222",
            adcode="440305",
        )
        self.check(
            "北京市西城区和平南路18号万里13800001111",
            "北京市",
            "北京市",
            "西城区",
            "和平南路18号",
            "万里",
            "13800001111",
            adcode="110102",
        )

    def test_merchant_names_with_phone(self):
        for detail in ("王记牛肉面", "刘家药房", "老张五金店", "吉祥生鲜超市"):
            with self.subTest(detail=detail):
                self.check(
                    f"杭州市拱墅区湖墅南路1号{detail} 13812345678",
                    "浙江省",
                    "杭州市",
                    "拱墅区",
                    "湖墅南路1号" + detail,
                    mobile="13812345678",
                    adcode="330105",
                )

    def test_place_and_contact_boundaries(self):
        for detail in ("王家面馆", "陈记烧腊", "丰巢柜", "老刘车行", "赵家大院", "恒通商行"):
            with self.subTest(detail=detail):
                self.check(
                    f"深圳市南山区学府路1号{detail}13800138000",
                    "广东省",
                    "深圳市",
                    "南山区",
                    "学府路1号" + detail,
                    mobile="13800138000",
                    adcode="440305",
                )
        self.check(
            "浙江省杭州市西湖区文三路38号吴氏茶庄马娟红13800138000",
            "浙江省",
            "杭州市",
            "西湖区",
            "文三路38号吴氏茶庄",
            "马娟红",
            "13800138000",
            adcode="330106",
        )
        self.check(
            "深圳市南山区幸福小区张三",
            "广东省",
            "深圳市",
            "南山区",
            "幸福小区",
            "张三",
            adcode="440305",
        )
        self.check(
            "上海市浦东新区海天苑欧阳小雨",
            "上海市",
            "上海市",
            "浦东新区",
            "海天苑",
            "欧阳小雨",
            adcode="310115",
        )

    def test_receipt_boundaries(self):
        self.check("收件人王小明收|13800138000", name="王小明", mobile="13800138000")
        self.check("收件人李丰收 手机13800138000", name="李丰收", mobile="13800138000")
        self.check(
            "王小明收广东省深圳市南山区学府路1号",
            "广东省",
            "深圳市",
            "南山区",
            "学府路1号",
            "王小明",
            adcode="440305",
        )

    def test_short_place_or_street(self):
        self.check("南京支路5号", detail="南京支路5号")
        self.check("南山工业区中山支路15号", detail="南山工业区中山支路15号")
        self.check("北京海淀花园路8号", "北京市", "北京市", "海淀区", "花园路8号", adcode="110108")
        self.check(
            "安徽/黄山/黄山/人和街道8号",
            "安徽省",
            "黄山市",
            "黄山区",
            "人和街道8号",
            adcode="341003",
        )

    def test_api_contract(self):
        for s in ("", " ", "\n\t", "\u200b", "地址："):
            self.check(s)
        with self.assertRaises(TypeError):
            parse(None)
        inputs = ["张三 13800138000", "上海市黄浦区南京东路18号", "", "西湖区"]
        expected = [parse(s) for s in inputs]
        self.assertEqual(list(parse_many(iter(inputs))), expected)
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(parse, inputs * 10)), expected * 10)

    def test_cli(self):
        def run(args=(), stdin=""):
            proc = subprocess.run(
                [sys.executable, "-m", "address_parser", *args],
                input=stdin,
                text=True,
                check=True,
                capture_output=True,
            )
            return [json.loads(line) for line in proc.stdout.splitlines()]

        rows = ["王五 13812345678", "四川省成都市武侯区天府大道1号"]
        self.assertEqual(run(rows), list(parse_many(rows)))
        self.assertEqual(run(stdin="\n".join(rows)), list(parse_many(rows)))
        self.assertEqual(run(["--multiline"], "\n".join(rows)), [parse(" ".join(rows))])
        self.assertEqual(
            run(["--zh", rows[0]])[0],
            {
                "省": "",
                "市": "",
                "区县": "",
                "详细地址": "",
                "联系人": "王五",
                "手机": "13812345678",
                "座机": "",
                "邮编": "",
                "行政区划代码": "",
            },
        )
