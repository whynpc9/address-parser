using System.Text.RegularExpressions;

namespace CnAddressParser;

/// <summary>离线中文收件地址解析器。内嵌模型和区划索引在首次使用时加载，支持并发调用。</summary>
public static partial class AddressParser
{
    private const string TrimChars = Tokens.Separators + "—_~!?…";

    [GeneratedRegex(@"(?:中华人民共和国|中国大陆|中国)[\s,/-]*$")]
    private static partial Regex Country();

    [GeneratedRegex("[" + Tokens.Markers + "]+")]
    private static partial Regex Markers();

    [GeneratedRegex(@"\([\s,;]*\)")]
    private static partial Regex EmptyParentheses();

    [GeneratedRegex(@"[,;][\s,;]*[,;]")]
    private static partial Regex RepeatedSeparators();

    [GeneratedRegex(@"\s+")]
    private static partial Regex Whitespace();

    [GeneratedRegex(@"(?<=[㐀-鿿]) (?=[㐀-鿿])")]
    private static partial Regex HanSpace();

    /// <summary>从一条文本或多行表单提取收件信息。</summary>
    /// <param name="text">一位收件人的姓名、地址和联系方式，顺序不限。</param>
    /// <exception cref="ArgumentNullException"><paramref name="text"/> 为 null。</exception>
    public static AddressResult Parse(string text)
    {
        ArgumentNullException.ThrowIfNull(text);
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
        if (ContactResolver.IsSpacedName(name))
            name = name.Replace(" ", "");
        if (name.Length > 0)
            end += ContactResolver.ReceiptLength(input.Text.AsSpan(end));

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
        ArgumentNullException.ThrowIfNull(records);
        return records.Select(Parse);
    }
}
