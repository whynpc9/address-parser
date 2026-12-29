#if !NET8_0_OR_GREATER
using System.Runtime.InteropServices;
using System.Runtime.Intrinsics.X86;
using System.Text.RegularExpressions;
using Scores = System.Runtime.Intrinsics.Vector256<int>;

namespace CnAddressParser;

internal static class LegacyExtensions
{
    internal static int Count(this ReadOnlySpan<char> text, char value)
    {
        int count = 0;
        foreach (char c in text)
            if (c == value) count++;
        return count;
    }

    internal static IEnumerable<Match> EnumerateMatches(this Regex pattern, string text)
    {
        for (var match = pattern.Match(text); match.Success; match = match.NextMatch())
            yield return match;
    }

    // .NET Core 3.1 and .NET 6 have Vector256<T> but no portable arithmetic operators.
    extension(Scores)
    {
        public static Scores operator +(Scores left, Scores right)
        {
            if (Avx2.IsSupported)
                return Avx2.Add(left, right);

            var a = MemoryMarshal.Cast<Scores, int>(MemoryMarshal.CreateSpan(ref left, 1));
            var b = MemoryMarshal.Cast<Scores, int>(MemoryMarshal.CreateSpan(ref right, 1));
            for (int i = 0; i < a.Length; i++)
                a[i] += b[i];
            return left;
        }
    }
}
#endif
