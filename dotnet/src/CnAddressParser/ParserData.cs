using System.IO.Compression;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace CnAddressParser;

internal sealed record Lexicon(
    string Surnames, string[] Compounds, string[] Titles, string Units, string[] PlaceEndings,
    string Traditional, string Simplified, Dictionary<string, string[]> Aliases);

internal sealed record CrfWeights(string Tags, Dictionary<string, int[]> Emissions, int[][] Transitions);

#if NET8_0_OR_GREATER
[JsonSourceGenerationOptions(PropertyNamingPolicy = JsonKnownNamingPolicy.CamelCase)]
[JsonSerializable(typeof(Lexicon))]
[JsonSerializable(typeof(CrfWeights))]
internal partial class DataJsonContext : JsonSerializerContext;
#endif

internal static class ParserData
{
    internal static readonly Lexicon Words = LoadLexicon();
    private static readonly HashSet<(char, char)> Compounds = Words.Compounds.Select(s => (s[0], s[1])).ToHashSet();
    private static readonly HashSet<(char, char)> Titles = Words.Titles.Select(s => (s[0], s[1])).ToHashSet();

    internal static bool IsCompound(ReadOnlySpan<char> value) =>
        value.Length >= 2 && Compounds.Contains((value[0], value[1]));

    internal static bool IsTitle(ReadOnlySpan<char> value) =>
        value.Length >= 2 && Titles.Contains((value[0], value[1]));

    private static Stream Open(string filename) =>
        typeof(ParserData).Assembly.GetManifestResourceStream("CnAddressParser.Data." + filename)
        ?? throw new InvalidDataException($"缺少内嵌数据 {filename}");

    private static Lexicon LoadLexicon()
    {
        using var stream = Open("lexicon.json");
#if !NET8_0_OR_GREATER
        // Neither the 3.1 serializer nor the .NET 6 source generator can
        // deserialize these init-only records. Read the same embedded JSON directly.
        using var document = JsonDocument.Parse(stream);
        var root = document.RootElement;
        static string[] Strings(JsonElement array) => array.EnumerateArray().Select(e => e.GetString()!).ToArray();
        return new Lexicon(
            root.GetProperty("surnames").GetString()!, Strings(root.GetProperty("compounds")),
            Strings(root.GetProperty("titles")), root.GetProperty("units").GetString()!,
            Strings(root.GetProperty("placeEndings")), root.GetProperty("traditional").GetString()!,
            root.GetProperty("simplified").GetString()!,
            root.GetProperty("aliases").EnumerateObject().ToDictionary(p => p.Name, p => Strings(p.Value)));
#else
        return JsonSerializer.Deserialize(stream, DataJsonContext.Default.Lexicon)
            ?? throw new InvalidDataException("词表为空");
#endif
    }

    internal static CrfWeights LoadWeights()
    {
        using var stream = Open("crf.json.gz");
        using var gzip = new GZipStream(stream, CompressionMode.Decompress);
#if !NET8_0_OR_GREATER
        using var document = JsonDocument.Parse(gzip);
        var root = document.RootElement;
        static int[] Row(JsonElement array) => array.EnumerateArray().Select(e => e.GetInt32()).ToArray();
        return new CrfWeights(root.GetProperty("tags").GetString()!,
            root.GetProperty("emissions").EnumerateObject().ToDictionary(p => p.Name, p => Row(p.Value)),
            root.GetProperty("transitions").EnumerateArray().Select(Row).ToArray());
#else
        return JsonSerializer.Deserialize(gzip, DataJsonContext.Default.CrfWeights)
            ?? throw new InvalidDataException("CRF 模型为空");
#endif
    }

    internal static IEnumerable<string[]> ReadRows(string filename)
    {
        var stream = Open(filename);
        using var input = new StreamReader(filename.EndsWith(".gz", StringComparison.Ordinal)
            ? new GZipStream(stream, CompressionMode.Decompress) : stream);
        while (input.ReadLine() is { } line)
            yield return line.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
    }
}
