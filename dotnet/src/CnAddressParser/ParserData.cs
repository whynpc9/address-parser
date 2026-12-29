using System.IO.Compression;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace CnAddressParser;

internal sealed record Lexicon(
    string Surnames, string[] Compounds, string[] Titles, string Units, string[] PlaceEndings,
    string Traditional, string Simplified, Dictionary<string, string[]> Aliases);

internal sealed record CrfWeights(string Tags, Dictionary<string, int[]> Emissions, int[][] Transitions);

[JsonSourceGenerationOptions(PropertyNamingPolicy = JsonKnownNamingPolicy.CamelCase)]
[JsonSerializable(typeof(Lexicon))]
[JsonSerializable(typeof(CrfWeights))]
internal partial class DataJsonContext : JsonSerializerContext;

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
        return JsonSerializer.Deserialize(stream, DataJsonContext.Default.Lexicon)
            ?? throw new InvalidDataException("词表为空");
    }

    internal static CrfWeights LoadWeights()
    {
        using var stream = Open("crf.json.gz");
        using var gzip = new GZipStream(stream, CompressionMode.Decompress);
        return JsonSerializer.Deserialize(gzip, DataJsonContext.Default.CrfWeights)
            ?? throw new InvalidDataException("CRF 模型为空");
    }

    internal static IEnumerable<string[]> ReadRows(string filename)
    {
        using var input = new StreamReader(Open(filename));
        while (input.ReadLine() is { } line)
            yield return line.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
    }
}
