using System.Text.Json;

namespace CnAddressParser.Tests;

public sealed class ParserTests
{
    [Fact]
    public void JoinedFieldsAndStructuredForms()
    {
        Assert.Equal(new AddressResult("广东省", "深圳市", "南山区", "粤海街道科苑路15号A栋302室", "王小明",
            "13800138000", AdCode: "440305"),
            AddressParser.Parse("王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室"));

        Assert.Equal(new AddressResult("浙江省", "杭州市", "西湖区", "文新街道文三路90号", "欧阳娜娜",
            "13800138000", Postcode: "310012", AdCode: "330106"),
            AddressParser.Parse("""
                【收件人】欧阳娜娜
                手机号码：＋８６ １３８－００１３－８０００
                所在地区：浙江省 / 杭州市 / 西湖区
                详细地址：文新街道 文三路９０号
                邮政编码：３１００１２
                """));

        Assert.Equal(new AddressResult("广东省", "深圳市", "南山区", "科技园", "张三", "13800138000", AdCode: "440305"),
            AddressParser.Parse("省:广东省市:深圳市区:南山区地址:科技园 13800138000 张三"));
        Assert.Equal(new AddressResult("上海市", "上海市", "黄浦区", "南京东路18号(北门)", "张三",
            "13800138000", AdCode: "310101"),
            AddressParser.Parse("收货地址：中国上海市 上海市 黄浦区 南京东路18号（北门），张三（收），13800138000"));
    }

    [Theory]
    [InlineData("北京海淀花园路8号", "北京市", "北京市", "海淀区", "花园路8号", "110108")]
    [InlineData("安徽/黄山/黄山/人和街道8号", "安徽省", "黄山市", "黄山区", "人和街道8号", "341003")]
    [InlineData("海淀区上地十街10号", "北京市", "北京市", "海淀区", "上地十街10号", "110108")]
    [InlineData("\u001c广东省\u001d深圳市\u001e南山区\u001f科技园1号\u001c", "广东省", "深圳市", "南山区", "科技园1号", "440305")]
    [InlineData("朝阳区建国路1号", "", "", "朝阳区", "建国路1号", "")]
    [InlineData("朝阳区望京街道阜通东大街1号", "北京市", "北京市", "朝阳区", "望京街道阜通东大街1号", "110105")]
    [InlineData("朝阳区南湖街道前进大街88号", "吉林省", "长春市", "朝阳区", "南湖街道前进大街88号", "220104")]
    [InlineData("西湖区", "", "", "西湖区", "", "")]
    [InlineData("广东东莞虎门镇太沙路12号", "广东省", "东莞市", "", "虎门镇太沙路12号", "441900")]
    [InlineData("湖北省仙桃市干河街道解放路1号", "湖北省", "", "仙桃市", "干河街道解放路1号", "429004")]
    [InlineData("云南大理州大理市下关镇建设路1号", "云南省", "大理白族自治州", "大理市", "下关镇建设路1号", "532901")]
    [InlineData("河南郑州市管城区紫荆山路1号", "河南省", "郑州市", "管城回族区", "紫荆山路1号", "410104")]
    [InlineData("山东省青岛市南京路58号", "山东省", "青岛市", "", "南京路58号", "370200")]
    [InlineData("山东省青岛市南区香港中路12号", "山东省", "青岛市", "市南区", "香港中路12号", "370202")]
    [InlineData("苏州工业园区星海街1号", "江苏省", "苏州市", "苏州工业园区", "星海街1号", "")]
    [InlineData("重庆市渝北区龙溪街道红锦大道1号", "重庆市", "重庆市", "渝北区", "龙溪街道红锦大道1号", "")]
    [InlineData("订单号：SF13800138000，四川成都高新区天府三街88号 备注：请放门口", "四川省", "成都市", "高新区", "天府三街88号", "")]
    public void ResolvesHierarchyAndAmbiguity(string text, string province, string city,
        string district, string detail, string code)
    {
        Assert.Equal(new AddressResult(province, city, district, detail, AdCode: code), AddressParser.Parse(text));
    }

    [Fact]
    public void AllCanonicalPathsKeepRoomNumber()
    {
        int count = 0;
        foreach (var area in Gazetteer.ReadAreas())
        {
            string city = area.City == area.Province ? "" : area.City;
            string input = area.Province + city + area.District + "幸福路88号";
            Assert.Equal(new AddressResult(area.Province, area.City, area.District, "幸福路88号", AdCode: area.Code),
                AddressParser.Parse(input));
            count++;
        }
        Assert.Equal(3569, count);
    }

    [Theory]
    [InlineData("南京支路5号")]
    [InlineData("南山工业区中山支路15号")]
    [InlineData("南京东路123号")]
    [InlineData("中山路5号")]
    [InlineData("北京大学")]
    [InlineData("中国人民大学")]
    [InlineData("陈记牛肉面")]
    [InlineData("光明路1号A栋123456室")]
    public void LeavesStreetAndMerchantNamesInDetail(string text) =>
        Assert.Equal(new AddressResult(Detail: text), AddressParser.Parse(text));

    [Theory]
    [InlineData("王家面馆")]
    [InlineData("陈记烧腊")]
    [InlineData("丰巢柜")]
    [InlineData("老刘车行")]
    [InlineData("赵家大院")]
    [InlineData("恒通商行")]
    public void PhoneAfterBusinessDoesNotImplyContact(string place) =>
        Assert.Equal(new AddressResult("广东省", "深圳市", "南山区", "学府路1号" + place,
            Mobile: "13800138000", AdCode: "440305"),
            AddressParser.Parse($"深圳市南山区学府路1号{place}13800138000"));

    [Fact]
    public void ContactsAfterPlacesAndBeforeReceiptMarkers()
    {
        Assert.Equal(new AddressResult("浙江省", "杭州市", "西湖区", "文三路38号吴氏茶庄", "马娟红", "13800138000", AdCode: "330106"),
            AddressParser.Parse("浙江省杭州市西湖区文三路38号吴氏茶庄马娟红13800138000"));
        Assert.Equal(new AddressResult("广东省", "深圳市", "南山区", "幸福小区", "张三", AdCode: "440305"),
            AddressParser.Parse("深圳市南山区幸福小区张三"));
        Assert.Equal(new AddressResult("上海市", "上海市", "浦东新区", "海天苑", "欧阳小雨", AdCode: "310115"),
            AddressParser.Parse("上海市浦东新区海天苑欧阳小雨"));
        Assert.Equal(new AddressResult("广东省", "深圳市", "南山区", "学府路1号", "王小明", AdCode: "440305"),
            AddressParser.Parse("王小明收广东省深圳市南山区学府路1号"));
        Assert.Equal(new AddressResult(Name: "王小明", Mobile: "13800138000"), AddressParser.Parse("收件人王小明收|13800138000"));
        Assert.Equal(new AddressResult(Name: "李丰收", Mobile: "13800138000"), AddressParser.Parse("收件人李丰收 手机13800138000"));
    }

    [Fact]
    public void ContactBoundariesAndSpelling()
    {
        Assert.Equal(new AddressResult("北京市", "北京市", "西城区", "和平南路18号", "万里", "13800001111", AdCode: "110102"),
            AddressParser.Parse("北京市西城区和平南路18号万里13800001111"));
        Assert.Equal(new AddressResult("北京市", "北京市", "海淀区", "上地十街10号", "李小雨", "13800138000", AdCode: "110108"),
            AddressParser.Parse("李小雨在北京市海淀区上地十街10号，手机号13800138000，谢谢"));
        Assert.Equal(new AddressResult("广东省", "深圳市", "南山区", "科技园", "Mary Wang", "13511112222", AdCode: "440305"),
            AddressParser.Parse("收件人: Mary Wang 手机: 13511112222 广东深圳南山科技园"));
        Assert.Equal(new AddressResult("广东省", "深圳市", "南山区", "学府路一号二栋三单元", "张三", "13800138000", AdCode: "440305"),
            AddressParser.Parse("收件人：张 三 手机幺三八 零零一三 八零零零 广东深圳南山区学府路一号二栋三单元"));
        Assert.Equal(new AddressResult("北京市", "北京市", "西城区", "西长安街1号", "艾力·买买提", "13812345678", AdCode: "110102"),
            AddressParser.Parse("北京市西城区西长安街1号 艾力·买买提 13812345678"));
    }

    [Fact]
    public void PreservesOriginalScriptAndSupplementaryCharacters()
    {
        Assert.Equal(new AddressResult("台湾省", "台北市", "大安区", "信義路三段5號3樓", "陳小姐", "0912345678"),
            AddressParser.Parse("聯絡人：陳小姐 手機：+886 912 345 678 地址：臺北市大安區信義路三段5號3樓"));
        Assert.Equal(new AddressResult("香港特别行政区", "九龙", "油尖旺区", "彌敦道100號", Mobile: "+85261234567"),
            AddressParser.Parse("香港九龍油尖旺區彌敦道100號 +852 6123 4567"));
        Assert.Equal(new AddressResult("上海市", "上海市", "浦东新区", "𠮷野家世纪大道100号", "张三", "13800138000", AdCode: "310115"),
            AddressParser.Parse("寄到 𠮷野家 上海市浦东新区世纪大道100号 张三 13800138000"));
    }

    [Fact]
    public void PhonePriorityAndBoundaries()
    {
        Assert.Equal(new AddressResult(Mobile: "13988887777", Landline: "010-12345678-666", Postcode: "010010"),
            AddressParser.Parse("邮编 010010 电话 (010) 12345678转666 手机 0086-139-8888-7777"));
        Assert.Equal(new AddressResult(Mobile: "13911112222"), AddressParser.Parse("13812345678 手机：13911112222"));
        Assert.Equal(new AddressResult(Name: "王**", Mobile: "138****5678"), AddressParser.Parse("王** 138****5678"));
        Assert.Equal(new AddressResult(Detail: "科苑路8号A栋301", Mobile: "13800138000"),
            AddressParser.Parse("科苑路8号A栋30113800138000"));
        Assert.Empty(AddressParser.Parse("快递单号SF13800138000").Mobile);
        Assert.Empty(AddressParser.Parse("138001380001").Mobile);
        Assert.Empty(AddressParser.Parse("电话：123456").Postcode);
    }

    [Theory]
    [InlineData("")]
    [InlineData("\r\n\t ")]
    [InlineData("\u200B\uFEFF\uE000\uE004")]
    [InlineData("地址：")]
    public void EmptyValuesUseEmptyStrings(string text) => Assert.Equal(new AddressResult(), AddressParser.Parse(text));

    [Fact]
    public void RejectsNull()
    {
        Assert.Throws<ArgumentNullException>(() => AddressParser.Parse(null!));
        Assert.Throws<ArgumentNullException>(() => AddressParser.ParseMany(null!));
        Assert.Throws<ArgumentNullException>(() => AddressParser.ParseMany([null!]).ToArray());
    }

    [Fact]
    public void BatchIsLazyOrderedAndThreadSafe()
    {
        string[] inputs = ["张三 13800138000", "", "上海市黄浦区南京东路18号", "西湖区"];
        var expected = inputs.Select(AddressParser.Parse).ToArray();
        int reads = 0;
        var batch = AddressParser.ParseMany(inputs.Select(text => { reads++; return text; }));
        Assert.Equal(0, reads);
        Assert.Equal(expected[0], batch.First());
        Assert.Equal(1, reads);
        Assert.Equal(expected, batch);
        Parallel.For(0, 128, i => Assert.Equal(expected[i % inputs.Length], AddressParser.Parse(inputs[i % inputs.Length])));
    }

    [Fact]
    public void JsonFieldsMatchPython()
    {
        using var doc = JsonDocument.Parse(JsonSerializer.Serialize(AddressParser.Parse("邮编 010010")));
        Assert.Equal(new[] { "province", "city", "district", "detail", "name", "mobile", "landline", "postcode", "adcode" },
            doc.RootElement.EnumerateObject().Select(p => p.Name));
        Assert.Equal("010010", doc.RootElement.GetProperty("postcode").GetString());
    }
}
