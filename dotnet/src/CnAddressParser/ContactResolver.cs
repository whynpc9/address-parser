using System.Globalization;
using System.Text.RegularExpressions;

namespace CnAddressParser;

internal static partial class ContactResolver
{
    private const string Boundaries = Tokens.Boundaries + "()";

    private const string PersonPattern = @"^[㐀-鿿A-Za-z·•*]{1,24}";
    private const string LatinNamePattern = @"^[A-Za-z]{1,32}(?:[ .'-][A-Za-z]{1,32}){0,3}";
    private const string SpacedNamePattern = @"^[㐀-鿿] [㐀-鿿]{1,2}(?![㐀-鿿])";
    private const string MiddleDotPattern = @"(?<![㐀-鿿])[㐀-鿿]{1,8}[·•][㐀-鿿]{1,8}(?![㐀-鿿])";
    private const string ReceiptPattern = @"^\s*(?:\((?:收|先生|女士|小姐)\)|收(?=$|[\s,，;；:：、|/\\。=【】\[\]\-\uE000-\uE005]))";
    private const string IsolatedPattern = @"(?:(?<![㐀-鿿])|(?<=[号栋室层座楼幢]))(?=([㐀-鿿*]{2,4})(?![㐀-鿿]))";
    private const string NameTagsPattern = "BI*E";

#if !NET8_0_OR_GREATER
    private static readonly Regex s_person = new(PersonPattern);
    private static Regex Person() => s_person;

    private static readonly Regex s_latinName = new(LatinNamePattern);
    private static Regex LatinName() => s_latinName;

    private static readonly Regex s_spacedName = new(SpacedNamePattern);
    private static Regex SpacedName() => s_spacedName;

    private static readonly Regex s_middleDot = new(MiddleDotPattern);
    private static Regex MiddleDot() => s_middleDot;

    private static readonly Regex s_receipt = new(ReceiptPattern);
    private static Regex Receipt() => s_receipt;

    private static readonly Regex s_isolated = new(IsolatedPattern);
    private static Regex Isolated() => s_isolated;

    private static readonly Regex s_nameTags = new(NameTagsPattern);
    private static Regex NameTags() => s_nameTags;
#else
    [GeneratedRegex(PersonPattern)]
    private static partial Regex Person();

    [GeneratedRegex(LatinNamePattern)]
    private static partial Regex LatinName();

    [GeneratedRegex(SpacedNamePattern)]
    private static partial Regex SpacedName();

    [GeneratedRegex(MiddleDotPattern)]
    private static partial Regex MiddleDot();

    [GeneratedRegex(ReceiptPattern)]
    private static partial Regex Receipt();

    [GeneratedRegex(IsolatedPattern)]
    private static partial Regex Isolated();

    [GeneratedRegex(NameTagsPattern)]
    private static partial Regex NameTags();
#endif

    private static int PrefixLength(Regex pattern, string text, int start, int length)
    {
#if !NET8_0_OR_GREATER
        // Bound the match so ^ and lookarounds see just the candidate field.
        return pattern.Match(text, start, length).Length;
#else
        foreach (var m in pattern.EnumerateMatches(text.AsSpan(start, length)))
            return m.Length;
        return 0;
#endif
    }

    internal static int ReceiptLength(string text, int start, int regionStart) =>
        PrefixLength(Receipt(), text, start, (start < regionStart ? regionStart : text.Length) - start);

    internal static bool IsSpacedName(string text, int start, int length) =>
        length > 0 && PrefixLength(SpacedName(), text, start, length) == length;

    private static bool IsPlace(ReadOnlySpan<char> value)
    {
        if (value.StartsWith("管委", StringComparison.Ordinal) || value.StartsWith("管理", StringComparison.Ordinal)
            || value is "中国" or "中国大陆")
            return true;
        return EndsWithPlace(value);
    }

    private static bool EndsWithPlace(ReadOnlySpan<char> value, int minLength = 1)
    {
        foreach (string suffix in ParserData.Words.PlaceEndings)
            if (suffix.Length >= minLength && value.EndsWith(suffix, StringComparison.Ordinal))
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
            int length = PrefixLength(LatinName(), text, start, field.Length);
            if (length > 0 && (length == field.Length || Boundaries.Contains(field[length])))
                return (start, start + length);

            length = PrefixLength(SpacedName(), text, start, field.Length);
            if (length == 0)
                length = PrefixLength(Person(), text, start, field.Length);
            if (length == 0)
                continue;
            if (length >= 2 && field[length - 1] == '收' && field[length - 2] != '丰'
                && tags[start + length - 2] == 'E' && tags[start + length - 1] == 'O')
                length--;
            int endTag = tags.AsSpan(start, length).IndexOf('E');
            if (length > 4 && endTag >= 0 && !field[..length].Contains('·'))
                length = endTag + 1;
            return (start, start + length);
        }

        // Lookahead permits overlapping candidates such as 万里 after 18号.
        var candidates = new Dictionary<(int Start, int End), int>();
        for (var match = Isolated().Match(text); match.Success; match = match.NextMatch())
        {
            Group group = match.Groups[1];
            candidates[(group.Index, group.Index + group.Length)] = 0;
        }
        foreach (var match in NameTags().EnumerateMatches(tags))
        {
            int start = match.Index;
            // A business suffix can overlap the first tag, e.g. 茶庄 + 马小明.
            if (match.Length >= 3 && ParserData.Words.Surnames.Contains(text[start + 1])
                && EndsWithPlace(text.AsSpan(0, start + 1), 2))
                start++;
            candidates[(start, match.Index + match.Length)] = 3;
        }
        foreach (var match in MiddleDot().EnumerateMatches(text))
            candidates[(match.Index, match.Index + match.Length)] = 3;

        int best = 0;
        (int, int) choice = (0, 0);
        foreach (var ((start, end), evidence) in candidates)
        {
            if (start < region.End && end > region.Start)
                continue;
            var value = text.AsSpan(start, end - start);
            if ((PrefixLength(Person(), text, start, value.Length) != value.Length &&
                !IsSpacedName(text, start, value.Length)) || IsPlace(value))
                continue;

            bool title = value.Length >= 2 && ParserData.IsTitle(value[^2..]);
            bool dotted = value.Contains('·');
            if (value.Length > 4 && !dotted && !title)
                continue;
            bool signed = ReceiptLength(text, end, region.Start) > 0;
            if (end < text.Length && !Boundaries.Contains(text[end]) && end != region.Start && !signed)
                continue;

            bool isolated = start == region.End || start == 0 || Boundaries.Contains(text[start - 1]);
            bool family = ParserData.Words.Surnames.Contains(value[0]) || ParserData.IsCompound(value)
                || value[0] is '老' or '小' or '阿';
            bool phone = NearPhone(text, start, end);
            if (evidence == 0 && !(family && (phone || signed)))
                continue;
            // Keep the short name fallback after a room number, but avoid
            // promoting an address to a contact solely because a phone follows.
            if (evidence == 0 && !signed && !title && tags.AsSpan(start, value.Length).Count('A') == value.Length
                && (value.Length >= 4 || (value.Length == 3 && "苑湾城里府".Contains(value[^1]))))
                continue;
            if (!(family || title || phone || signed || dotted) || !(family || isolated || title || dotted))
                continue;
            if (!isolated && !(phone || signed || title || CharUnicodeInfo.GetDigitValue(text[start - 1]) >= 0 ||
                "号栋室层座楼幢".Contains(text[start - 1]) ||
                (evidence > 0 && family && tags[start - 1] == 'A' &&
                    ("苑城湾府巷".Contains(text[start - 1]) || EndsWithPlace(text.AsSpan(0, start))))))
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
