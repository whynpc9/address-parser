using System.Runtime.Intrinsics;
using System.Runtime.InteropServices;
using Scores = System.Runtime.Intrinsics.Vector256<int>;

namespace CnAddressParser;

internal static class Viterbi
{
    // Each lane is a destination tag, including on CPUs without SIMD.
    internal const string Tags = "PCDABIEO";

    internal static string Decode(Span<Scores> rows, ReadOnlySpan<Scores> transitions)
    {
        if (rows.IsEmpty)
            return "";

#if !NET8_0_OR_GREATER
        // Reuse the first emission row for the previous scores. Each subsequent
        // row holds the winning predecessors once its emissions are consumed.
        var previous = MemoryMarshal.Cast<Scores, int>(rows[..1]);
        var weights = MemoryMarshal.Cast<Scores, int>(transitions);
        Span<int> next = stackalloc int[Tags.Length];
        for (int i = 1; i < rows.Length; i++)
        {
            var row = MemoryMarshal.Cast<Scores, int>(rows.Slice(i, 1));
            for (int j = 0; j < Tags.Length; j++)
            {
                int best = weights[j], predecessor = 0;
                for (int k = 1; k < Tags.Length; k++)
                {
                    int candidate = previous[k] - previous[0] + weights[k * Tags.Length + j];
                    if (candidate > best)
                    {
                        best = candidate;
                        predecessor = k;
                    }
                }
                next[j] = best + row[j];
                row[j] = predecessor;
            }
            next.CopyTo(previous);
        }
#else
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
#endif

        int state = 0;
        for (int k = 1; k < Tags.Length; k++)
            if (previous[k] > previous[state])
                state = k;

        var result = new char[rows.Length];
        for (int i = rows.Length - 1; i >= 0; i--)
        {
            result[i] = Tags[state];
            if (i > 0)
                state = rows[i].GetElement(state);
        }
        return new string(result);
    }
}
