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
}

[JsonSerializable(typeof(AddressResult[]))]
internal partial class ResultJson : JsonSerializerContext;
