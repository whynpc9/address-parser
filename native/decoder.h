#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

#if (defined(__x86_64__) || defined(__i386__)) && (defined(__GNUC__) || defined(__clang__))
#include <immintrin.h>
#define CN_AVX2 __attribute__((target("avx2")))
#elif defined(__ARM_NEON)
#include <arm_neon.h>
#define CN_NEON
#endif

namespace crf {

constexpr char tags[] = "PCDABIEO";
using Scores = std::array<int32_t, 8>;
using Matrix = std::array<Scores, 8>;
struct Observation {
    std::array<const Scores *, 6> context;
    Scores extra{};
};
using Step = void (*)(Scores &, const Matrix &, const Observation &, Scores *);

// One lane per destination tag. In every implementation, a tie keeps the first
// predecessor, exactly like choices.index(max(choices)) in the Python decoder.
inline void generic(Scores &prev, const Matrix &t, const Observation &row, Scores *back) {
    auto scores = row.extra;
    for (auto weights : row.context)
        for (int j = 0; j < 8; ++j) scores[j] += (*weights)[j];
    if (!back) {
        prev = scores;
        return;
    }
    for (int j = 0; j < 8; ++j) {
        int32_t best = prev[0] + t[0][j], index = 0;
        for (int k = 1; k < 8; ++k) {
            const auto next = prev[k] + t[k][j];
            if (next > best) {
                best = next;
                index = k;
            }
        }
        scores[j] += best;
        (*back)[j] = index;
    }
    prev = scores;
}

#if defined(CN_AVX2)
CN_AVX2 inline void avx2(Scores &prev, const Matrix &t, const Observation &row, Scores *back) {
    auto scores = _mm256_loadu_si256(reinterpret_cast<const __m256i *>(row.extra.data()));
    for (auto weights : row.context)
        scores = _mm256_add_epi32(scores,
            _mm256_loadu_si256(reinterpret_cast<const __m256i *>(weights->data())));
    if (!back) {
        _mm256_storeu_si256(reinterpret_cast<__m256i *>(prev.data()), scores);
        return;
    }
    auto best = _mm256_add_epi32(_mm256_set1_epi32(prev[0]),
        _mm256_loadu_si256(reinterpret_cast<const __m256i *>(t[0].data())));
    auto index = _mm256_setzero_si256();
    for (int k = 1; k < 8; ++k) {
        const auto next = _mm256_add_epi32(_mm256_set1_epi32(prev[k]),
            _mm256_loadu_si256(reinterpret_cast<const __m256i *>(t[k].data())));
        const auto better = _mm256_cmpgt_epi32(next, best);
        index = _mm256_blendv_epi8(index, _mm256_set1_epi32(k), better);
        best = _mm256_max_epi32(best, next);
    }
    _mm256_storeu_si256(reinterpret_cast<__m256i *>(prev.data()), _mm256_add_epi32(scores, best));
    _mm256_storeu_si256(reinterpret_cast<__m256i *>(back->data()), index);
}
#elif defined(CN_NEON)
inline void neon(Scores &prev, const Matrix &t, const Observation &row, Scores *back) {
    Scores output;
    for (int j = 0; j < 8; j += 4) {
        auto scores = vld1q_s32(row.extra.data() + j);
        for (auto weights : row.context)
            scores = vaddq_s32(scores, vld1q_s32(weights->data() + j));
        if (!back) {
            vst1q_s32(output.data() + j, scores);
            continue;
        }
        auto best = vaddq_s32(vdupq_n_s32(prev[0]), vld1q_s32(t[0].data() + j));
        auto index = vdupq_n_s32(0);
        for (int k = 1; k < 8; ++k) {
            const auto next = vaddq_s32(vdupq_n_s32(prev[k]), vld1q_s32(t[k].data() + j));
            index = vbslq_s32(vcgtq_s32(next, best), vdupq_n_s32(k), index);
            best = vmaxq_s32(best, next);
        }
        vst1q_s32(output.data() + j, vaddq_s32(scores, best));
        vst1q_s32(back->data() + j, index);
    }
    prev = output;
}
#endif

inline Step select(const std::string &name) {
    if (name == "generic") return generic;
#if defined(CN_AVX2)
    // This check covers OS support for the extended register state as well.
    if (name == "avx2" && __builtin_cpu_supports("avx2")) return avx2;
#elif defined(CN_NEON)
    // Only build NEON on targets whose baseline already includes it.
    if (name == "neon") return neon;
#endif
    return nullptr;
}

inline std::string decode(const std::vector<Observation> &rows, const Matrix &transitions, Step step) {
    if (rows.empty()) return {};
    std::vector<Scores> paths(rows.size());
    Scores scores{};
    for (size_t i = 0; i < rows.size(); ++i)
        step(scores, transitions, rows[i], i ? &paths[i] : nullptr);
    auto state = std::max_element(scores.begin(), scores.end()) - scores.begin();
    std::string result(rows.size(), ' ');
    for (size_t i = rows.size(); i > 0; --i) {
        result[i - 1] = tags[state];
        if (i > 1) state = paths[i - 1][state];
    }
    return result;
}

}  // namespace crf
