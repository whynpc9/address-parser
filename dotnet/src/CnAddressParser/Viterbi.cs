using System.Runtime.Intrinsics;
using Scores = System.Runtime.Intrinsics.Vector256<int>;

namespace CnAddressParser;

internal static class Viterbi
{
    // Each SIMD lane is a destination tag. Vector256 also works on narrower
    // hardware and when hardware intrinsics are disabled.
    internal const string Tags = "PCDABIEO";

    internal static string Decode(Span<Scores> rows, ReadOnlySpan<Scores> transitions)
    {
        if (rows.IsEmpty)
            return "";

        var previous = rows[0];
        for (int i = 1; i < rows.Length; i++)
        {
            // Subtract the same offset from every path to prevent scores growing
            // with input length. Differences, ordering and ties stay unchanged.
            previous -= Vector256.Create(previous[0]);
            var best = transitions[0];
            var predecessor = Scores.Zero;
            for (int k = 1; k < Tags.Length; k++)
            {
                var candidate = transitions[k] + Vector256.Create(previous[k]);
                var better = Vector256.GreaterThan(candidate, best);
                predecessor = Vector256.ConditionalSelect(better, Vector256.Create(k), predecessor);
                best = Vector256.Max(best, candidate);
            }
            previous = best + rows[i];
            // Reuse the consumed emission row for backtracking.
            rows[i] = predecessor;
        }

        int state = 0;
        for (int k = 1; k < Tags.Length; k++)
            if (previous[k] > previous[state])
                state = k;

        var result = new char[rows.Length];
        for (int i = rows.Length - 1; i >= 0; i--)
        {
            result[i] = Tags[state];
            if (i > 0)
                state = rows[i][state];
        }
        return new string(result);
    }
}
