using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;

namespace CnAddressParser;

internal static class Tokens
{
    // Private-use tokens are stripped from user input before inserting our own.
    internal const char Name = '\uE000', Address = '\uE001', Tel = '\uE002', Zip = '\uE003',
        Number = '\uE004', Postcode = '\uE005';
    internal const string Markers = "\uE000\uE001\uE002\uE003\uE004\uE005";
    internal const string Separators = " \t\r\n,，;；:：、|/\\。=【】[]-";
    internal const string Boundaries = Separators + Markers;
}

internal readonly record struct PreparedText(
    string Raw, string Text, int[]? Offsets, string Mobile, string Landline, string Postcode)
{
    internal int RawOffset(int position) => Offsets is null ? position : Offsets[position];
}

internal static partial class TextNormalizer
{
    private const string LabelsPattern =
        @"[【\[]?(?:" +
        @"(?<address>(?:收货人?|收件人?|寄件人?|收件人所在|寄送|邮寄|配送|送货|送达|取件|" +
        @"通讯|详细|联系|收貨人?|詳細|聯絡)?地\s*址(?:是|为)?|所在地区|所在區域|所在区域|(?<![一-鿿])地区(?=[\s:=])|" +
        @"所在省市区|省市区(?:县)?(?=\s*[:=])|(?:请|麻烦)?(?:快递|包裹|外卖|帮我|给我)?" +
        @"(?:邮寄|寄送|寄|送|发|配送)(?:到|至|往)|居住在|住在)" +
        @"|(?<tel>(?:收货人?|收件人?|联系|移动|固定|聯絡)?(?:手机(?:号码?)?|電話|电话(?:号码?)?|" +
        @"手機(?:號碼?)?|座机|固话|联系方式|号码|(?i:tel|mobile))(?=[\s:=\]】(\d+]))" +
        @"|(?<name>(?:收货人|收件人|收貨人|联系人|聯絡人|收件者|签收人|寄件人)(?:姓名)?(?:是|为)?|" +
        @"收货姓名|姓\s*名|(?:名字|联系)(?=\s*[:=])|联系(?=[㐀-鿿·]{2,6}\s*[+0-9]))" +
        @"|(?<zip>邮政编码|邮编|郵遞區號))[】\]]?\s*[:=]?\s*";
    private const string AreaLabelPattern = @"(?:(?<![㐀-鿿])|(?<=[省市区县]))(?:省份?|地市|城市|市|区县|县区|区|县|街道|乡镇)\s*[:=]\s*";
    private const string SpokenMobilePattern =
        @"(?<![0-9])[1一幺][3-9三四五六七八九][0-9零〇一幺二两三四五六七八九](?:[ -]?[0-9零〇一幺二两三四五六七八九]{4}){2}(?![0-9])";
    private const string RoomAndMobilePattern = @"(?<=[楼栋座室房层幢元号梯弄-])([0-9]{1,5})(?=1[3-9][0-9]{9}(?![0-9]))";
    private const string MobilePattern =
        @"(?<![0-9])(?:\(?\+?(?:0086|86)\)?[ -]*)?(1[3-9][0-9])[ -]?([0-9]{4}|\*{4})[ -]?([0-9]{4})(?![0-9])";
    private const string TaiwanMobilePattern =
        @"(?<![0-9])(?:(?:\+|00)886[ -]?0?|0)(9[0-9]{2})[ -]?([0-9]{3})[ -]?([0-9]{3})(?![0-9])";
    private const string HongKongMacauMobilePattern = @"(?<![0-9])(?:\+|00)(85[23])[ -]?([4-9][0-9]{3})[ -]?([0-9]{4})(?![0-9])";
    private const string LandlinePattern =
        @"(?<![0-9])\(?(0(?:10|2[0-9]|[3-9][0-9]{2}))\)?[ -]?([0-9]{7,8})(?![0-9])(?: *(?:转|#|-) *([0-9]{1,6})(?![0-9]))?";
    private const string PostalCodePattern = @"(?<![0-9A-Za-z])[0-9]{6}(?![0-9A-Za-z号室栋楼层弄单幢座房])";
    private const string GreetingPattern = @"^(?:您好|你好|嗯+|唔|诶|好[的吧]?|OK|哦|啊|嘿|额|呃|哈+|那个|就是|然后|em+|麻烦了?)[,!\s]+";
    private const string NotePattern = @"(?:^|[,;\n\s])(?:备注\s*[:=]|请放|请勿|送前请)[^\n,;]*";
    private const string ThanksPattern = @"[,;\s]+(?:谢谢|多谢|辛苦了|麻烦了)[!。~\s]*$";
    private const string HeaderPattern = @"^(?:快递|外卖|配送|收货|寄件)(?:信息|订单|单)\s*:\s*";
    private const string OrderNumberPattern = @"(?:订单号|运单号|快递单号|订单编号)[:= ]*[a-zA-Z0-9-]+";
    private const string SpacesPattern = @"[ \t]+";
    private const string PhoneTailPattern = @"(\uE004)[\s.!?~。]*(?:[哈呵]+|ha(?:ha)+|h{2,})?$";
    private const string IntroductionPattern = @"^[㐀-鿿]{2,4}在(?=[㐀-鿿]{2})";

#if !NET8_0_OR_GREATER
    private static readonly Regex s_labels = new(LabelsPattern, RegexOptions.CultureInvariant);
    private static Regex Labels() => s_labels;

    private static readonly Regex s_areaLabel = new(AreaLabelPattern);
    private static Regex AreaLabel() => s_areaLabel;

    private static readonly Regex s_spokenMobile = new(SpokenMobilePattern);
    private static Regex SpokenMobile() => s_spokenMobile;

    private static readonly Regex s_roomAndMobile = new(RoomAndMobilePattern);
    private static Regex RoomAndMobile() => s_roomAndMobile;

    private static readonly Regex s_mobile = new(MobilePattern);
    private static Regex Mobile() => s_mobile;

    private static readonly Regex s_taiwanMobile = new(TaiwanMobilePattern);
    private static Regex TaiwanMobile() => s_taiwanMobile;

    private static readonly Regex s_hongKongMacauMobile = new(HongKongMacauMobilePattern);
    private static Regex HongKongMacauMobile() => s_hongKongMacauMobile;

    private static readonly Regex s_landline = new(LandlinePattern);
    private static Regex Landline() => s_landline;

    private static readonly Regex s_postalCode = new(PostalCodePattern);
    private static Regex PostalCode() => s_postalCode;

    private static readonly Regex s_greeting = new(GreetingPattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static Regex Greeting() => s_greeting;

    private static readonly Regex s_note = new(NotePattern);
    private static Regex Note() => s_note;

    private static readonly Regex s_thanks = new(ThanksPattern);
    private static Regex Thanks() => s_thanks;

    private static readonly Regex s_header = new(HeaderPattern);
    private static Regex Header() => s_header;

    private static readonly Regex s_orderNumber = new(OrderNumberPattern);
    private static Regex OrderNumber() => s_orderNumber;

    private static readonly Regex s_spaces = new(SpacesPattern);
    private static Regex Spaces() => s_spaces;

    private static readonly Regex s_phoneTail = new(PhoneTailPattern);
    private static Regex PhoneTail() => s_phoneTail;

    private static readonly Regex s_introduction = new(IntroductionPattern);
    private static Regex Introduction() => s_introduction;
#else
    [GeneratedRegex(LabelsPattern, RegexOptions.CultureInvariant)]
    private static partial Regex Labels();

    [GeneratedRegex(AreaLabelPattern)]
    private static partial Regex AreaLabel();

    [GeneratedRegex(SpokenMobilePattern)]
    private static partial Regex SpokenMobile();

    [GeneratedRegex(RoomAndMobilePattern)]
    private static partial Regex RoomAndMobile();

    [GeneratedRegex(MobilePattern)]
    private static partial Regex Mobile();

    [GeneratedRegex(TaiwanMobilePattern)]
    private static partial Regex TaiwanMobile();

    [GeneratedRegex(HongKongMacauMobilePattern)]
    private static partial Regex HongKongMacauMobile();

    [GeneratedRegex(LandlinePattern)]
    private static partial Regex Landline();

    [GeneratedRegex(PostalCodePattern)]
    private static partial Regex PostalCode();

    [GeneratedRegex(GreetingPattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex Greeting();

    [GeneratedRegex(NotePattern)]
    private static partial Regex Note();

    [GeneratedRegex(ThanksPattern)]
    private static partial Regex Thanks();

    [GeneratedRegex(HeaderPattern)]
    private static partial Regex Header();

    [GeneratedRegex(OrderNumberPattern)]
    private static partial Regex OrderNumber();

    [GeneratedRegex(SpacesPattern)]
    private static partial Regex Spaces();

    [GeneratedRegex(PhoneTailPattern)]
    private static partial Regex PhoneTail();

    [GeneratedRegex(IntroductionPattern)]
    private static partial Regex Introduction();
#endif

    private static string NormalizeWidth(string source)
    {
        var result = new StringBuilder(source.Length);
        for (int i = 0; i < source.Length; i++)
        {
            char c = source[i];
            if (c is '\u200B' or '\u200C' or '\u200D' or '\uFEFF' or '\uFE0F' || Tokens.Markers.Contains(c))
                continue;
            if (char.IsSurrogatePair(source, i) && char.ConvertToUtf32(source, i) is >= 0x1F000 and <= 0x1FAFF)
            {
                result.Append(' ');
                i++;
                continue;
            }
            result.Append(c switch
            {
                >= '\uFF01' and <= '\uFF5E' => (char)(c - 0xFEE0),
                '\u3000' or '\u00A0' or (>= '\u2600' and <= '\u27BF') => ' ',
                // Python treats these ASCII separators as whitespace in \s and
                // strip(), but not as a space or tab in the CRF's separator set.
                >= '\u001C' and <= '\u001F' => '\v',
                '–' or '—' => '-',
                _ => c
            });
        }
        return Spaces().Replace(result.ToString(), " ").Trim();
    }

    private static string ConvertDigits(Match match)
    {
        // Only convert a complete mobile pattern, preserving 二栋三单元 in a room number.
        const string spoken = "零〇一幺二两三四五六七八九";
        const string digits = "0011223456789";
        var chars = match.Value.ToCharArray();
        for (int i = 0; i < chars.Length; i++)
        {
            int index = spoken.IndexOf(chars[i]);
            if (index >= 0)
                chars[i] = digits[index];
        }
        return new string(chars);
    }

    private static (string Text, int[]? Offsets) ModelText(string raw)
    {
        var words = ParserData.Words;
        var chars = raw.ToCharArray();
        int[]? offsets = null;
        int count = 0;
        for (int i = 0; i < raw.Length; i++)
        {
            if (char.IsSurrogatePair(raw, i))
            {
                // The CRF has one observation per Unicode scalar. No supplementary
                // glyph has a learned weight, but its digit class can still matter.
                if (offsets is null)
                {
                    offsets = new int[raw.Length + 1];
                    for (int j = 0; j < count; j++)
                        offsets[j] = j;
                }
                offsets[count] = i;
                chars[count++] = CharUnicodeInfo.GetDigitValue(raw, i) >= 0 ? '0' : '\uFFFD';
                i++;
                continue;
            }
            if (offsets is not null)
                offsets[count] = i;
            int index = words.Traditional.IndexOf(raw[i]);
            chars[count++] = index < 0 ? raw[i] : words.Simplified[index];
        }
        if (offsets is not null)
            offsets[count] = raw.Length;
        return (new string(chars, 0, count), offsets);
    }

    internal static PreparedText Prepare(string source)
    {
        string raw = Greeting().Replace(NormalizeWidth(source), "");
        raw = Note().Replace(raw, " ");
        raw = Thanks().Replace(raw, "");
        raw = Header().Replace(raw, "");
        raw = OrderNumber().Replace(raw, " ");
        raw = SpokenMobile().Replace(raw, ConvertDigits);
        raw = Labels().Replace(raw, static m =>
            m.Groups["name"].Success ? Tokens.Name.ToString() :
            m.Groups["address"].Success ? Tokens.Address.ToString() :
            m.Groups["tel"].Success ? Tokens.Tel.ToString() : Tokens.Zip.ToString());
        raw = AreaLabel().Replace(raw, " ");

        (string Value, bool Labeled) mobile = ("", false), landline = ("", false), postcode = ("", false);

        string Capture(Match m, ref (string Value, bool Labeled) field, string value, char token)
        {
            bool labeled = m.Index > 0 && raw[m.Index - 1] is Tokens.Tel or Tokens.Zip;
            if (field.Value.Length == 0 || (labeled && !field.Labeled))
                field = (value, labeled);
            return token.ToString();
        }

        string Phone(Match m, string prefix) => Capture(m, ref mobile,
            prefix + m.Groups[1].Value + m.Groups[2].Value + m.Groups[3].Value, Tokens.Number);

        raw = RoomAndMobile().Replace(raw, "$1 ");
        raw = Mobile().Replace(raw, m => Phone(m, ""));
        raw = TaiwanMobile().Replace(raw, m => Phone(m, "0"));
        raw = HongKongMacauMobile().Replace(raw, m => Phone(m, "+"));
        raw = Landline().Replace(raw, m => Capture(m, ref landline,
            m.Groups[1].Value + "-" + m.Groups[2].Value + (m.Groups[3].Success ? "-" + m.Groups[3].Value : ""),
            Tokens.Number));
        raw = PostalCode().Replace(raw, m =>
        {
            char left = m.Index == 0 ? ' ' : raw[m.Index - 1];
            int end = m.Index + m.Length;
            if (left == Tokens.Zip || ((Tokens.Separators.Contains(left) || left == Tokens.Number) &&
                (end == raw.Length || Tokens.Boundaries.Contains(raw[end]))))
                return Capture(m, ref postcode, m.Value, Tokens.Postcode);
            return m.Value;
        });
        raw = raw.Replace("(\uE004)", "\uE004");
        raw = PhoneTail().Replace(raw, "$1");
        var (text, offsets) = ModelText(raw);
        // In 王小明在上海… the 在 acts as an address field label.
        Match intro = Introduction().Match(text);
        if (intro.Success && ParserData.Words.Surnames.Contains(text[0]))
        {
            int pos = intro.Length - 1;
            raw = raw[..pos] + Tokens.Address + raw[(pos + 1)..];
            text = text[..pos] + Tokens.Address + text[(pos + 1)..];
        }
        return new PreparedText(raw, text, offsets, mobile.Value, landline.Value, postcode.Value);
    }
}
