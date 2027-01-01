using System.Globalization;
using System.Numerics;
using System.Runtime.Intrinsics;
using Scores = System.Runtime.Intrinsics.Vector256<int>;

namespace CnAddressParser;

internal sealed class CrfModel
{
    internal static readonly CrfModel Default = new(ParserData.LoadWeights());

    private const string Alphabet = "^$sdafuhx" + Tokens.Markers;
    private const int Before = 18, After = 19, Child = 20, Parent = 26;
    private readonly record struct Glyph(Scores Current, Scores Left, Scores Right);

    private readonly Dictionary<char, Glyph> _glyphs = [];
    private readonly Scores[,,] _center = new Scores[Alphabet.Length, Alphabet.Length, Alphabet.Length];
    private readonly Scores[,] _left = new Scores[Alphabet.Length, Alphabet.Length];
    private readonly Scores[,] _right = new Scores[Alphabet.Length, Alphabet.Length];
    private readonly Scores[] _geo = new Scores[32];
    private readonly Scores[] _phone = new Scores[5], _edge = new Scores[5],
        _place = new Scores[5], _surname = new Scores[5];
    private readonly Scores _family, _compound, _title;
    private readonly Scores[] _transitions;

    private CrfModel(CrfWeights weights)
    {
        if (weights.Tags != Viterbi.Tags || weights.Transitions.Length != Viterbi.Tags.Length)
            throw new InvalidDataException("CRF 标签与解析器版本不匹配");

        static Scores Vector(int[] values)
        {
            if (values.Length != Scores.Count)
                throw new InvalidDataException("CRF 权重维度错误");
            return Vector256.Create(values[0], values[1], values[2], values[3],
                values[4], values[5], values[6], values[7]);
        }

        Scores Get(string key) => weights.Emissions.TryGetValue(key, out var row) ? Vector(row) : Scores.Zero;

        _transitions = weights.Transitions.Select(Vector).ToArray();
        foreach (string key in weights.Emissions.Keys)
        {
            if (key.Length != 2 || key[0] is not ('c' or '<' or '>') || _glyphs.ContainsKey(key[1]))
                continue;
            char c = key[1];
            _glyphs[c] = new Glyph(Get("c" + c), Get("<" + c), Get(">" + c));
        }

        // Compile the context templates once. b, l, k, r and t depend only on
        // three adjacent character classes, so no feature strings are built per record.
        for (int i = 0; i < Alphabet.Length; i++)
        {
            char a = Alphabet[i];
            for (int j = 0; j < Alphabet.Length; j++)
            {
                char b = Alphabet[j];
                _left[i, j] = Get("L" + a + b);
                _right[i, j] = Get("R" + a + b);
                var bias = Get("b") + Get("l" + a) + Get("k" + b);
                for (int k = 0; k < Alphabet.Length; k++)
                {
                    char c = Alphabet[k];
                    _center[i, j, k] = bias + Get("r" + c) + Get("t" + a + b + c);
                }
            }
        }

        _family = Get("family");
        _compound = Get("compound");
        _title = Get("title");
        for (int length = 2; length <= 4; length++)
        {
            _phone[length] = Get("phone" + length);
            _edge[length] = Get("edge" + length);
            _place[length] = Get("place" + length);
            _surname[length] = Get("surname" + length);
        }
        int index = 0;
        foreach (char form in "ga")
            foreach (char level in "PCD")
                foreach (char part in "BIE")
                    _geo[index++] = Get(string.Concat(form, level, part));
        _geo[Before] = Get("before");
        _geo[After] = Get("after");
        index = Child;
        foreach (string key in new[] { "childP", "childC", "parentC", "parentD" })
            foreach (char part in "BIE")
                _geo[index++] = Get(key + part);
    }

    private static char Kind(char c)
    {
        if (Tokens.Markers.Contains(c)) return c;
        if (Tokens.Separators.Contains(c)) return 's';
        if (CharUnicodeInfo.GetDigitValue(c) >= 0) return 'd';
        if (c is >= 'a' and <= 'z' or >= 'A' and <= 'Z') return 'a';
        if (ParserData.Words.Units.Contains(c)) return 'u';
        if (ParserData.Words.Surnames.Contains(c)) return 'f';
        return c is >= '㐀' and <= '鿿' ? 'h' : 'x';
    }

    private void AddContext(string text, Span<char> kinds, Span<Scores> rows)
    {
        // Pad by two symbols on each side for the two-character windows.
        kinds[..2].Fill('^');
        kinds[^2..].Fill('$');
        for (int i = 0; i < text.Length; i++)
            kinds[i + 2] = Kind(text[i]);

        Glyph Lookup(char c, char kind) => _glyphs.GetValueOrDefault(kind is 's' or 'd' or 'a' ? kind : c);

        var previous = _glyphs.GetValueOrDefault('^');
        var current = Lookup(text[0], kinds[2]);
        int a = 0, b = 0, c = Alphabet.IndexOf(kinds[2]), d = Alphabet.IndexOf(kinds[3]);
        for (int i = 0; i < rows.Length; i++)
        {
            int e = Alphabet.IndexOf(kinds[i + 4]);
            var next = Lookup(i + 1 < text.Length ? text[i + 1] : '$', kinds[i + 3]);
            rows[i] = previous.Left + current.Current + next.Right + _left[a, b] + _center[b, c, d] + _right[d, e];
            (a, b, c, d) = (b, c, d, e);
            previous = current;
            current = next;
        }
    }

    private void AddNames(string text, ReadOnlySpan<char> kinds, List<Hit>?[] hits, Span<Scores> rows)
    {
        for (int start = 0; start < text.Length; start++)
        {
            var suffix = text.AsSpan(start);
            bool family = ParserData.Words.Surnames.Contains(text[start]);
            bool compound = ParserData.IsCompound(suffix);
            if (family) rows[start] += _family;
            if (compound) rows[start] += _compound;
            if (ParserData.IsTitle(suffix)) rows[start] += _title;
            if (!family && !compound)
                continue;

            // Look up to four characters ahead to separate 张朝阳 + phone from a place name.
            for (int end = start + 2; end <= Math.Min(start + 4, text.Length); end++)
            {
                if (kinds[end - 1] is not ('h' or 'f' or 'u'))
                    break;
                int length = end - start;
                if (end == text.Length || Tokens.Boundaries.Contains(text[end]))
                    rows[start] += end < text.Length && text[end] is Tokens.Number or Tokens.Tel
                        ? _phone[length] : _edge[length];
                else if (hits[end] is not null)
                    rows[start] += _place[length];
                else
                    continue;
                rows[end - 1] += _surname[length];
            }
        }
    }

    private static void Mark(Span<uint> masks, int start, int end, int feature)
    {
        masks[start] |= 1u << feature;
        for (int i = start + 1; i < end - 1; i++)
            masks[i] |= 1u << (feature + 1);
        masks[end - 1] |= 1u << (feature + 2);
    }

    private void AddRegions(string text, List<Hit>?[] hits, Span<Scores> rows)
    {
        // Bits 0..19 describe local hits, 20..31 describe compatible neighbours.
        // Overlaps and homonyms must not add the same feature twice.
        Span<uint> masks = rows.Length <= 256 ? stackalloc uint[rows.Length] : new uint[rows.Length];
        masks.Clear();
        foreach (var group in hits)
        {
            if (group is null) continue;
            foreach (var (start, end, area, full) in group)
            {
                int feature = (full ? 0 : 9) + 3 * "PCD".IndexOf(area.Level);
                Mark(masks, start, end, feature);
                if (start > 0) masks[start - 1] |= 1u << Before;
                if (end < rows.Length) masks[end] |= 1u << After;
                if (area.Level == 'D') continue;
                int next = end;
                while (next < text.Length && Tokens.Separators.Contains(text[next])) next++;
                if (hits[next] is not { } children) continue;
                foreach (Hit child in children)
                {
                    if (!RegionResolver.Related(area, child.Area)) continue;
                    Mark(masks, start, end, area.Level == 'P' ? Child : Child + 3);
                    Mark(masks, next, child.End, child.Area.Level == 'C' ? Parent : Parent + 3);
                }
            }
        }
        for (int i = 0; i < rows.Length; i++)
            for (uint bits = masks[i]; bits != 0; bits &= bits - 1)
                rows[i] += _geo[BitOperations.TrailingZeroCount(bits)];
    }

    internal string Predict(string text, List<Hit>?[] hits)
    {
        if (text.Length == 0)
            return "";
        Span<Scores> rows = text.Length <= 128 ? stackalloc Scores[text.Length] : new Scores[text.Length];
        Span<char> kinds = text.Length <= 256 ? stackalloc char[text.Length + 4] : new char[text.Length + 4];
        AddContext(text, kinds, rows);
        AddNames(text, kinds[2..^2], hits, rows);
        AddRegions(text, hits, rows);
        return Viterbi.Decode(rows, _transitions);
    }
}
