using System.Globalization;
using System.Text.RegularExpressions;

namespace CnAddressParser;

internal static partial class ContactResolver
{
    private const string Boundaries = Tokens.Boundaries + "()";

    [GeneratedRegex(@"^[㐀-鿿A-Za-z·•*]{1,24}")]
    private static partial Regex Person();

    [GeneratedRegex(@"^[A-Za-z]{1,32}(?:[ .'-][A-Za-z]{1,32}){0,3}")]
    private static partial Regex LatinName();

    [GeneratedRegex(@"^[㐀-鿿] [㐀-鿿]{1,2}(?![㐀-鿿])")]
    private static partial Regex SpacedName();

    [GeneratedRegex(@"(?<![㐀-鿿])[㐀-鿿]{1,8}[·•][㐀-鿿]{1,8}(?![㐀-鿿])")]
    private static partial Regex MiddleDot();

    [GeneratedRegex(@"^\s*(?:\((?:收|先生|女士|小姐)\)|收(?=$|[\s,;]|\uE004))")]
    private static partial Regex Receipt();

    [GeneratedRegex(@"(?:(?<![㐀-鿿])|(?<=[号栋室层座楼幢]))(?=([㐀-鿿*]{2,4})(?![㐀-鿿]))")]
    private static partial Regex Isolated();

    [GeneratedRegex("BI*E")]
    private static partial Regex NameTags();

    private static int PrefixLength(Regex pattern, ReadOnlySpan<char> text)
    {
        foreach (var m in pattern.EnumerateMatches(text))
            return m.Length;
        return 0;
    }

    internal static int ReceiptLength(ReadOnlySpan<char> text) => PrefixLength(Receipt(), text);

    internal static bool IsSpacedName(ReadOnlySpan<char> text) =>
        !text.IsEmpty && PrefixLength(SpacedName(), text) == text.Length;

    private static bool IsPlace(ReadOnlySpan<char> value)
    {
        if (value.StartsWith("管委", StringComparison.Ordinal) || value.StartsWith("管理", StringComparison.Ordinal)
            || value is "中国" or "中国大陆")
            return true;
        foreach (string suffix in ParserData.Words.PlaceEndings)
            if (value.EndsWith(suffix, StringComparison.Ordinal))
                return true;
        return false;
    }

    private static bool NearPhone(string text, int start, int end)
    {
        var right = text.AsSpan(end, Math.Min(6, text.Length - end)).TrimStart(Tokens.Separators);
        var left = text.AsSpan(Math.Max(0, start - 6), Math.Min(6, start)).TrimEnd(Tokens.Separators);
        return (!right.IsEmpty && right[0] is Tokens.Number or Tokens.Tel) ||
            (!left.IsEmpty && left[^1] == Tokens.Number);
    }

    internal static (int Start, int End) Find(string text, string tags, Region region)
    {
        // An explicit field label takes precedence. Stop before a known region
        // even if there is no separator after the contact.
        for (int key = text.IndexOf(Tokens.Name); key >= 0; key = text.IndexOf(Tokens.Name, key + 1))
        {
            int start = key + 1;
            int stop = start < region.Start ? region.Start : text.Length;
            var field = text.AsSpan(start, stop - start);
            int length = PrefixLength(LatinName(), field);
            if (length > 0 && (length == field.Length || Boundaries.Contains(field[length])))
                return (start, start + length);

            length = PrefixLength(SpacedName(), field);
            if (length == 0)
                length = PrefixLength(Person(), field);
            if (length == 0)
                continue;
            int endTag = tags.AsSpan(start, length).IndexOf('E');
            if (length > 4 && endTag >= 0 && !field[..length].Contains('·'))
                length = endTag + 1;
            return (start, start + length);
        }

        // Lookahead permits overlapping candidates such as 万里 after 18号.
        var candidates = new Dictionary<(int Start, int End), int>();
        foreach (Match match in Isolated().Matches(text))
        {
            Group group = match.Groups[1];
            candidates[(group.Index, group.Index + group.Length)] = 0;
        }
        foreach (var match in NameTags().EnumerateMatches(tags))
            candidates[(match.Index, match.Index + match.Length)] = 3;
        foreach (var match in MiddleDot().EnumerateMatches(text))
            candidates[(match.Index, match.Index + match.Length)] = 3;

        int best = 0;
        (int, int) choice = (0, 0);
        foreach (var ((start, end), evidence) in candidates)
        {
            if (start < region.End && end > region.Start)
                continue;
            var value = text.AsSpan(start, end - start);
            if ((PrefixLength(Person(), value) != value.Length && !IsSpacedName(value)) || IsPlace(value))
                continue;

            bool title = value.Length >= 2 && ParserData.IsTitle(value[^2..]);
            bool dotted = value.Contains('·');
            if (value.Length > 4 && !dotted && !title)
                continue;
            bool signed = ReceiptLength(text.AsSpan(end)) > 0;
            if (end < text.Length && !Boundaries.Contains(text[end]) && end != region.Start && !signed)
                continue;

            bool isolated = start == region.End || start == 0 || Boundaries.Contains(text[start - 1]);
            bool family = ParserData.Words.Surnames.Contains(value[0]) || ParserData.IsCompound(value)
                || value[0] is '老' or '小' or '阿';
            bool phone = NearPhone(text, start, end);
            if (evidence == 0 && !(family && (phone || signed)))
                continue;
            if (!(family || title || phone || signed || dotted) || !(family || isolated || title || dotted))
                continue;
            if (!isolated && !(phone || signed || title || CharUnicodeInfo.GetDigitValue(text[start - 1]) >= 0 ||
                "号栋室层座楼幢".Contains(text[start - 1])))
                continue;

            int score = evidence + (phone ? 6 : 0) + (signed ? 5 : 0) + (isolated ? 3 : 0)
                + (title ? 2 : 0) + (family ? 1 : 0) + (end == region.Start ? 8 : 0);
            if (score > best)
            {
                best = score;
                choice = (start, end);
            }
        }
        return choice;
    }
}
