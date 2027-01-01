using System.Text.RegularExpressions;

namespace CnAddressParser;

internal readonly record struct Region(Area Area, int Start, int End);

internal static partial class RegionResolver
{
    private const string RoadPattern =
        @"\G(?:[东西南北中一二三四五六七八九十0-9]?(?:大道|大街|支路|路|街|巷|胡同|弄)|" +
        @"镇|乡|村|社区|小区|花园|大学|学院|小学|中学|医院|大厦|广场|机场|公园|大桥|" +
        @"(?:理工|交通|科技|财经|工业|电子科技|师范|农业|邮电|外国语)大学)";
    private const string GapPattern = @"\G[\s,/\\;:|、-]*(?:(?:市辖区|省直辖县级行政区划|自治区直辖县级行政区划)[\s,/-]*)?";
    private const string AddressBodyPattern = @"\G[一-鿿]{2,10}(?:路|街|村|镇|乡|大道|花园|小区|大厦|园区|[0-9]+号)";
    private const string DeliveryZonePattern = @"\G(?:高新区|经开区|高新技术(?:产业)?开发区|经济(?:技术)?开发区|工业园区)";

#if !NET8_0_OR_GREATER
    private static readonly Regex s_road = new(RoadPattern);
    private static Regex Road() => s_road;

    private static readonly Regex s_gap = new(GapPattern);
    private static Regex Gap() => s_gap;

    private static readonly Regex s_addressBody = new(AddressBodyPattern);
    private static Regex AddressBody() => s_addressBody;

    private static readonly Regex s_deliveryZone = new(DeliveryZonePattern);
    private static Regex DeliveryZone() => s_deliveryZone;
#else
    [GeneratedRegex(RoadPattern)]
    private static partial Regex Road();

    [GeneratedRegex(GapPattern)]
    private static partial Regex Gap();

    [GeneratedRegex(AddressBodyPattern)]
    private static partial Regex AddressBody();

    [GeneratedRegex(DeliveryZonePattern)]
    private static partial Regex DeliveryZone();
#endif

    private static int GapLength(string text, int start)
    {
#if NET8_0_OR_GREATER
        // Called for every candidate, so avoid allocating a Match.
        foreach (var match in Gap().EnumerateMatches(text, start))
            return match.Length;
        return 0;
#else
        return Gap().Match(text, start).Length;
#endif
    }

    internal static bool Related(Area parent, Area child) =>
        parent.Province == child.Province && (parent.Level == 'P'
            ? child.Level != 'P'
            : parent.Level == 'C' && child.Level == 'D' && parent.City == child.City);

    internal static Region Resolve(string text, string tags, List<Hit>?[] hits)
    {
        (int Score, int NegativeStart, int End) best = (0, 0, 0);
        var winners = new List<Hit>();

        void Visit(Hit hit, int start, int baseScore, int depth)
        {
            var (i, end, area, full) = hit;
            char level = area.Level;
            ReadOnlySpan<char> votes = tags.AsSpan(i, end - i);
            bool supported = votes.Count(level) * 2 >= votes.Length;
            int next = end + GapLength(text, end);
            bool town = level == 'D' && Gazetteer.IsTown(area.Code, text.AsSpan(next));
            int score = baseScore + (full ? 7 : 3) + (supported ? 3 : 0) + (town ? 9 : 0);
            if (!full && (level == 'P' || area.Code.EndsWith("0100", StringComparison.Ordinal)))
                score += 2;
            if (depth == 0)
            {
                // Do not start a path at a labeled contact, e.g. 张朝阳.
                if (i > 0 && text[i - 1] == Tokens.Name)
                    return;
                if (i == 0 || Tokens.Boundaries.Contains(text[i - 1]))
                    score += 3;
                else if (tags[i - 1] != 'E')
                    score -= 4;
                if (i > 0 && text[i - 1] == Tokens.Address)
                    score += 3;
            }

            bool boundary = i == 0 || Tokens.Separators.Contains(text[i - 1]) ||
                text[i - 1] == Tokens.Address || tags[i - 1] == 'E';
            var tail = text.AsSpan(end);
            bool local = tail.StartsWith("工业区", StringComparison.Ordinal) ||
                tail.StartsWith("开发区", StringComparison.Ordinal) ||
                (tail.Length >= 3 && tail[1] == '族' && tail[2] == '乡');
            bool strong = supported || (boundary && !local && AddressBody().IsMatch(text, end));
            if (!full && i == 0 && end == text.Length && votes[0] is not ('B' or 'I'))
                strong = true;
            // 北京海淀花园路 contains the district alias 海淀 before 花园路.
            bool nested = depth > 0 && supported && tail.Length >= 3 && tail[0] == '花' &&
                tail[1] == '园' && "路街镇村".Contains(tail[2]);
            if (full || town || nested || (!Road().IsMatch(text, end) && (depth > 0 || strong)))
            {
                // The CRF can identify an alias but cannot choose between e.g. 朝阳市 and 朝阳区.
                if (!full && level != 'P' && !town && strong && depth == 0 && supported &&
                    hits[i]!.Exists(other => other.End == end && other.Area.Name != area.Name))
                    score -= 3;

                var rank = (score, -start, end);
                if (rank.CompareTo(best) > 0)
                {
                    best = rank;
                    winners.Clear();
                }
                if (rank == best)
                    winners.Add(hit);
            }

            if (level == 'D' || depth >= 3 || hits[next] is not { } children)
                return;
            foreach (Hit child in children)
            {
                // 青岛市南京路 should keep 南京路, but 青岛市南区 may contain 市南区.
                if (!full && !child.Full && text.AsSpan(i).StartsWith(area.Name, StringComparison.Ordinal))
                    continue;
                bool duplicate = child.Area == area && level == 'P' &&
                    (child.Full || next > end || hits[child.End]?.Exists(later => Related(area, later.Area)) == true);
                if (Related(area, child.Area) || duplicate)
                    Visit(child, start, score + 3, depth + 1);
            }
        }

        foreach (var group in hits)
            if (group is not null)
                foreach (Hit hit in group)
                    Visit(hit, hit.Start, 0, 0);

        if (winners.Count == 0)
            return new Region(new Area(""), 0, 0);

        int end = best.End;
        Area common = winners[0].Area;
        if (winners.Count > 1)
        {
            // Keep only fields that all equally ranked paths agree on.
            string Agreed(Func<Area, string> field) =>
                winners.All(hit => field(hit.Area) == field(common)) ? field(common) : "";

            common = new Area(Agreed(a => a.Province), Agreed(a => a.City), Agreed(a => a.District), Agreed(a => a.Code));
            if (winners.Exists(h => h.Area.Name != winners[0].Area.Name) &&
                !winners.Exists(h => h.Area.Name == common.Name))
                end = winners[0].Start;
        }
        if (common.City != "" && common.District == "")
        {
            Match zone = DeliveryZone().Match(text, end + GapLength(text, end));
            if (zone.Success)
            {
                string district = common.City == "苏州市" && zone.Value == "工业园区" ? "苏州工业园区" : zone.Value;
                common = new Area(common.Province, common.City, district);
                end = zone.Index + zone.Length;
            }
        }
        return new Region(common, -best.NegativeStart, end);
    }
}
