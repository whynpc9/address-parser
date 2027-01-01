using System.Text.RegularExpressions;

namespace CnAddressParser;

internal sealed record Area(string Province, string City = "", string District = "", string Code = "")
{
    internal static bool IsMunicipality(string province) => province is "北京市" or "天津市" or "上海市" or "重庆市";
    internal char Level => District != "" ? 'D' : City != "" && City != Province ? 'C' : 'P';
    internal string Name => District != "" ? District : City != "" ? City : Province;
}

internal readonly record struct Hit(int Start, int End, Area Area, bool Full);

internal static partial class Gazetteer
{
    private readonly record struct Entry(string Spelling, Area Area);

    private const string AutonomyPattern =
        @"(?<=..)(?:土家|土|苗|彝|白|回|侗|布依|壮|傣|藏|羌|朝鲜|蒙古|哈尼|哈萨克|黎|满|" +
        @"维吾尔|仡佬|瑶|畲|傈僳|景颇|柯尔克孜|毛南|仫佬|拉祜|佤|布朗|普米|" +
        @"东乡|保安|撒拉|裕固|达斡尔|纳西|水|锡伯|独龙|塔吉克|各)族?.*自治[区县州旗]$";

#if !NET8_0_OR_GREATER
    private static readonly Regex s_autonomy = new(AutonomyPattern);
    private static Regex Autonomy() => s_autonomy;
#else
    [GeneratedRegex(AutonomyPattern)]
    private static partial Regex Autonomy();
#endif

    private static readonly Dictionary<(char, char), Entry[]> Index = ReadAreas()
        .SelectMany(area => Aliases(area.Name).Prepend(area.Name).Select(word => new Entry(word, area)))
        .GroupBy(entry => (entry.Spelling[0], entry.Spelling[1]))
        .ToDictionary(g => g.Key, g => g.OrderByDescending(e => e.Spelling.Length).ToArray());

    private static readonly Dictionary<string, string[]> Towns = ParserData.ReadRows("towns.txt")
        .ToDictionary(row => row[0], row => row[1..]);

    internal static IEnumerable<Area> ReadAreas()
    {
        var names = ParserData.ReadRows("areas.txt").ToDictionary(row => row[0], row => row[1]);
        foreach (var (code, name) in names)
        {
            string province = names[code[..2] + "0000"];
            string city = code.EndsWith("0000", StringComparison.Ordinal)
                ? "" : names.GetValueOrDefault(code[..4] + "00") ?? "";
            if (Area.IsMunicipality(province))
                city = province;
            yield return new Area(province, city, code.EndsWith("00", StringComparison.Ordinal) ? "" : name, code);
        }

        foreach (string file in new[] { "extra.txt", "delivery.txt" })
        {
            foreach (string[] row in ParserData.ReadRows(file))
            {
                if (file == "extra.txt")
                    yield return new Area(row[0], row[1]);
                for (int i = 2; i < row.Length; i++)
                    yield return new Area(row[0], row[1], row[i]);
            }
        }
    }

    internal static string[] Aliases(string name)
    {
        if (ParserData.Words.Aliases.TryGetValue(name, out var aliases))
            return aliases;
        if (name.EndsWith("回族区", StringComparison.Ordinal) || name.EndsWith("达斡尔族区", StringComparison.Ordinal))
        {
            string stem = name.EndsWith("回族区", StringComparison.Ordinal) ? name[..^3] : name[..^5];
            return [stem, stem + "区", name[..^1]];
        }
        if (name.Contains("自治", StringComparison.Ordinal))
        {
            string stem = Autonomy().Replace(name, "");
            return stem.Length >= 2 && stem != name ? [stem, stem + name[^1], name[..^1]] : [];
        }
        if (name.EndsWith("地区", StringComparison.Ordinal))
            return [name[..^2]];
        return name.Length > 2 && "省市区县旗盟".Contains(name[^1]) ? [name[..^1]] : [];
    }

    internal static bool IsTown(string code, ReadOnlySpan<char> suffix)
    {
        if (Towns.TryGetValue(code, out string[]? towns))
            foreach (string town in towns)
                if (suffix.StartsWith(town, StringComparison.Ordinal))
                    return true;
        return false;
    }

    internal static List<Hit>?[] Find(string text)
    {
        // The extra empty position lets a path end exactly at the end of the input.
        var hits = new List<Hit>?[text.Length + 1];
        for (int i = 0; i + 1 < text.Length; i++)
        {
            if (!Index.TryGetValue((text[i], text[i + 1]), out var candidates))
                continue;
            foreach (var (word, area) in candidates)
                if (text.AsSpan(i).StartsWith(word, StringComparison.Ordinal))
                    (hits[i] ??= []).Add(new Hit(i, i + word.Length, area, word == area.Name));
        }
        return hits;
    }
}
