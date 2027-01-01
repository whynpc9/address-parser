using System.Linq;
using System.Runtime.InteropServices.JavaScript;
using System.Runtime.Versioning;
using System.Text.Json;
using System.Text.Json.Serialization;
using CnAddressParser;

[assembly: SupportedOSPlatform("browser")]

public static partial class BrowserParser
{
    public static void Main() { }

    [JSExport]
    public static string Parse(string text) =>
        JsonSerializer.Serialize(AddressParser.Parse(text), ResultJson.Default.AddressResult);

    [JSExport]
    public static string ParseMany(string[] records) =>
        JsonSerializer.Serialize(AddressParser.ParseMany(records).ToArray(), ResultJson.Default.AddressResultArray);

    [JSExport]
    public static string GetRegionCodes(string province, string city, string district, int year) =>
        JsonSerializer.Serialize(new AddressResult(province, city, district).GetRegionCodes(year),
            ResultJson.Default.RegionCodes);
}

[JsonSerializable(typeof(AddressResult[]))]
[JsonSerializable(typeof(RegionCodes))]
internal partial class ResultJson : JsonSerializerContext;
