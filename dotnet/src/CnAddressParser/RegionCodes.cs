using System.Globalization;
using System.Text.Json.Serialization;

namespace CnAddressParser;

/// <summary>指定年末的六位行政区划代码。未匹配的层级为空字符串。</summary>
/// <param name="ProvinceCode">省级代码。</param>
/// <param name="CityCode">地级代码。直辖市与省级代码相同，省直辖县级单位留空。</param>
/// <param name="DistrictCode">县级代码。</param>
public sealed record RegionCodes(
    [property: JsonPropertyName("province_code")] string ProvinceCode = "",
    [property: JsonPropertyName("city_code")] string CityCode = "",
    [property: JsonPropertyName("district_code")] string DistrictCode = "");

public static partial class AddressParser
{
    /// <summary>按省、市、区县全名及当年的隶属关系查表，忽略原结果的 AdCode。</summary>
    /// <param name="result">解析结果或包含规范区划名称的记录。</param>
    /// <param name="year">区划表年份，支持 1981 至 2025 年，默认为 2025 年。</param>
    /// <exception cref="ArgumentNullException"><paramref name="result"/> 为 null。</exception>
    /// <exception cref="ArgumentOutOfRangeException">年份超出随包区划表的范围。</exception>
    public static RegionCodes GetRegionCodes(this AddressResult result, int year = 2025)
    {
        if (result is null)
            throw new ArgumentNullException(nameof(result));
        if (year is < 1981 or > 2025)
            throw new ArgumentOutOfRangeException(nameof(year), year, "年份必须在 1981 至 2025 之间。");

        string province = RegionCodeIndex.Lookup("-", result.Province, year);
        string city = result.City == result.Province && Area.IsMunicipality(result.Province)
            ? province : RegionCodeIndex.Lookup(province, result.City, year);
        // A supplied city must match. Only an absent city permits a directly administered county.
        string parent = result.City == "" ? province : city;
        string district = RegionCodeIndex.Lookup(parent, result.District, year, isDistrict: true);
        return new RegionCodes(province, city, district);
    }

    // Keep the historical table out of the normal parsing path.
    private static class RegionCodeIndex
    {
        private readonly record struct Period(int Start, int End, string Code);

        private static readonly Dictionary<(string Parent, string Name, bool IsDistrict), Period[]> Index =
            ParserData.ReadRows("region_codes.txt.gz")
                .GroupBy(row => (row[3], row[4], !row[2].EndsWith("00", StringComparison.Ordinal)),
                    row => new Period(int.Parse(row[0], CultureInfo.InvariantCulture),
                        int.Parse(row[1], CultureInfo.InvariantCulture), row[2]))
                .ToDictionary(group => group.Key, group => group.ToArray());

        internal static string Lookup(string parent, string name, int year, bool isDistrict = false)
        {
            if (parent != "" && name != "" && Index.TryGetValue((parent, name, isDistrict), out var periods))
                foreach (var period in periods)
                    if (period.Start <= year && year <= period.End)
                        return period.Code;
            return "";
        }
    }
}
