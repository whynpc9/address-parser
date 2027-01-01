namespace CnAddressParser.Tests;

public sealed class RegionCodeTests
{
    [Fact]
    public void SelectsTheYearWithoutChangingTheParseResult()
    {
        var result = AddressParser.Parse("江苏南通崇川区幸福路1号");
        Assert.Equal(new RegionCodes("320000", "320600", "320602"), result.GetRegionCodes(2019));
        Assert.Equal(new RegionCodes("320000", "320600", "320613"), result.GetRegionCodes(2020));
        Assert.Equal(result.GetRegionCodes(2025), AddressParser.GetRegionCodes(result));
        Assert.Equal("320613", result.AdCode);
    }

    [Theory]
    [InlineData("重庆市渝北区龙溪街道", 1996, "", "", "")]
    [InlineData("重庆市渝北区龙溪街道", 2024, "500000", "500000", "500112")]
    [InlineData("重庆市渝北区龙溪街道", 2025, "500000", "500000", "")]
    [InlineData("吉林长春农安县", 1981, "220000", "220100", "220122")]
    [InlineData("吉林长春农安县", 1982, "220000", "220100", "")]
    [InlineData("吉林长春农安县", 1983, "220000", "220100", "220122")]
    [InlineData("新疆伊犁州奎屯市", 1983, "650000", "652400", "652402")]
    [InlineData("新疆伊犁州奎屯市", 1984, "650000", "654000", "654001")]
    [InlineData("新疆伊犁州奎屯市", 2001, "650000", "654000", "654003")]
    [InlineData("湖北仙桃市", 2025, "420000", "", "429004")]
    [InlineData("朝阳区望京街道", 2025, "110000", "110000", "110105")]
    [InlineData("吉林长春朝阳区", 2025, "220000", "220100", "220104")]
    [InlineData("江苏苏州工业园区", 2025, "320000", "320500", "")]
    [InlineData("四川成都高新区", 2025, "510000", "510100", "")]
    [InlineData("香港九龙油尖旺区", 2025, "810000", "", "")]
    [InlineData("河北省桥西区", 2025, "130000", "", "")]
    [InlineData("朝阳区", 2025, "", "", "")]
    [InlineData("", 2025, "", "", "")]
    public void MatchesOnlyConsistentLevels(string text, int year, string province, string city, string district)
    {
        Assert.Equal(new RegionCodes(province, city, district), AddressParser.Parse(text).GetRegionCodes(year));
    }

    [Fact]
    public void AcceptsFormerNamesAndRespectsTheSuppliedParent()
    {
        var former = new AddressResult("四川省", "重庆市", "渝北区");
        Assert.Equal(new RegionCodes("510000", "510200", "510218"), former.GetRegionCodes(1996));
        Assert.Equal(new RegionCodes("510000"), former.GetRegionCodes(1997));
        Assert.Equal(new RegionCodes("460000", "", "460001"),
            new AddressResult("海南省", "", "通什市").GetRegionCodes(1988));
        Assert.Equal(new RegionCodes("460000"),
            new AddressResult("海南省", "不存在的市", "通什市").GetRegionCodes(1988));
    }

    [Fact]
    public void CurrentSnapshotAgreesWithAllCanonicalPaths()
    {
        foreach (var area in Gazetteer.ReadAreas())
        {
            var codes = new AddressResult(area.Province, area.City, area.District).GetRegionCodes();
            Assert.Equal(area.Code, area.District != "" ? codes.DistrictCode
                : area.City != "" ? codes.CityCode : codes.ProvinceCode);
        }
    }

    [Fact]
    public void RejectsUnsupportedYearsAndNull()
    {
        Assert.Throws<ArgumentNullException>(() => AddressParser.GetRegionCodes(null!));
        Assert.Throws<ArgumentOutOfRangeException>(() => new AddressResult().GetRegionCodes(1980));
        Assert.Throws<ArgumentOutOfRangeException>(() => new AddressResult().GetRegionCodes(2026));
    }
}
