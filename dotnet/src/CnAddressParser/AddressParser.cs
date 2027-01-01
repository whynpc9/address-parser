using System.Text.RegularExpressions;

namespace CnAddressParser;

/// <summary>离线中文收件地址解析器。内嵌模型和区划索引在首次使用时加载，支持并发调用。</summary>
public static partial class AddressParser
{
    private const string TrimChars = Tokens.Separators + "—_~!?…";

    private const string CountryPattern = @"(?:中华人民共和国|中国大陆|中国)[\s,/-]*$";
    private const string MarkersPattern = "[" + Tokens.Markers + "]+";
    private const string EmptyParenthesesPattern = @"\([\s,;]*\)";
    private const string RepeatedSeparatorsPattern = @"[,;][\s,;]*[,;]";
    private const string WhitespacePattern = @"\s+";
    private const string HanSpacePattern = @"(?<=[㐀-鿿]) (?=[㐀-鿿])";

#if !NET8_0_OR_GREATER
    private static readonly Regex s_country = new(CountryPattern);
    private static Regex Country() => s_country;

    private static readonly Regex s_markers = new(MarkersPattern);
    private static Regex Markers() => s_markers;

    private static readonly Regex s_emptyParentheses = new(EmptyParenthesesPattern);
    private static Regex EmptyParentheses() => s_emptyParentheses;

    private static readonly Regex s_repeatedSeparators = new(RepeatedSeparatorsPattern);
    private static Regex RepeatedSeparators() => s_repeatedSeparators;

    private static readonly Regex s_whitespace = new(WhitespacePattern);
    private static Regex Whitespace() => s_whitespace;

    private static readonly Regex s_hanSpace = new(HanSpacePattern);
    private static Regex HanSpace() => s_hanSpace;
#else
    [GeneratedRegex(CountryPattern)]
    private static partial Regex Country();

    [GeneratedRegex(MarkersPattern)]
    private static partial Regex Markers();

    [GeneratedRegex(EmptyParenthesesPattern)]
    private static partial Regex EmptyParentheses();

    [GeneratedRegex(RepeatedSeparatorsPattern)]
    private static partial Regex RepeatedSeparators();

    [GeneratedRegex(WhitespacePattern)]
    private static partial Regex Whitespace();

    [GeneratedRegex(HanSpacePattern)]
    private static partial Regex HanSpace();
#endif

    /// <summary>从一条文本或多行表单提取收件信息。</summary>
    /// <param name="text">一位收件人的姓名、地址和联系方式，顺序不限。</param>
    /// <exception cref="ArgumentNullException"><paramref name="text"/> 为 null。</exception>
    public static AddressResult Parse(string text)
    {
        if (text is null)
            throw new ArgumentNullException(nameof(text));
        var input = TextNormalizer.Prepare(text);
        if (input.Text.Length == 0)
            return new AddressResult();

        var hits = Gazetteer.Find(input.Text);
        var tags = CrfModel.Default.Predict(input.Text, hits);
        var region = RegionResolver.Resolve(input.Text, tags, hits);
        Match country = Country().Match(input.Text, 0, region.Start);
        if (country.Success)
            region = region with { Start = country.Index };

        var (start, end) = ContactResolver.Find(input.Text, tags, region);
        string name = input.Raw[input.RawOffset(start)..input.RawOffset(end)];
        if (ContactResolver.IsSpacedName(name, 0, name.Length))
            name = name.Replace(" ", "");
        if (name.Length > 0)
            end += ContactResolver.ReceiptLength(input.Text, end, region.Start);

        // Mask the selected spans in the original script. Spaces prevent tokens
        // on opposite sides of a removed field from being accidentally joined.
        var kept = input.Raw.ToCharArray();
        kept.AsSpan(input.RawOffset(start)..input.RawOffset(end)).Fill(' ');
        kept.AsSpan(input.RawOffset(region.Start)..input.RawOffset(region.End)).Fill(' ');
        string detail = Markers().Replace(new string(kept), " ");
        detail = EmptyParentheses().Replace(detail, " ");
        detail = RepeatedSeparators().Replace(detail, ",");
        detail = Whitespace().Replace(detail, " ").AsSpan().Trim(TrimChars).ToString();
        detail = HanSpace().Replace(detail, "");

        var area = region.Area;
        return new AddressResult(area.Province, area.City, area.District, detail, name,
            input.Mobile, input.Landline, input.Postcode, area.Code);
    }

    /// <summary>按输入顺序惰性解析，空行也返回一条结果。</summary>
    /// <param name="records">每个元素为一条收件信息。</param>
    /// <exception cref="ArgumentNullException"><paramref name="records"/> 或其中一条记录为 null。</exception>
    public static IEnumerable<AddressResult> ParseMany(IEnumerable<string> records)
    {
        if (records is null)
            throw new ArgumentNullException(nameof(records));
        return records.Select(Parse);
    }
}
