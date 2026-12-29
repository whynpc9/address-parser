#pragma once

#include <unordered_map>
#include "decoder.h"

using Text = std::u32string;
using Weights = std::unordered_map<Text, crf::Scores>;

// Factor the ten unconditional templates into six vectors. The five middle
// terms b, k, l, r and t depend only on three adjacent character classes.
// A small precomputed table avoids constructing keys in the inner loop.
class Context {
    using Glyph = std::array<crf::Scores, 3>;
    std::unordered_map<char32_t, Glyph> glyphs;
    Glyph unknown{};
    Text alphabet;
    size_t count = 0;
    std::vector<crf::Scores> triples, left, right;

    const Glyph &glyph(char32_t c) const {
        auto it = glyphs.find(c);
        return it == glyphs.end() ? unknown : it->second;
    }

    size_t symbol(char32_t kind) const {
        const size_t id = alphabet.find(kind);
        if (id == Text::npos) throw std::invalid_argument("Unknown character class");
        return id;
    }

public:
    void compile(const Weights &weights, const Text &markers) {
        alphabet = U"^$sdafuhx" + markers;
        count = alphabet.size();
        if (count > 16) throw std::invalid_argument("Unexpected character class count");
        for (const auto &[key, scores] : weights) {
            if (key.size() != 2) continue;
            if (key[0] == U'c') glyphs[key[1]][0] = scores;
            if (key[0] == U'<') glyphs[key[1]][1] = scores;
            if (key[0] == U'>') glyphs[key[1]][2] = scores;
        }
        auto lookup = [&](const Text &key) {
            auto it = weights.find(key);
            return it == weights.end() ? crf::Scores{} : it->second;
        };
        const auto bias = lookup(U"b");
        triples.reserve(count * count * count);
        for (char32_t a : alphabet) {
            const auto prev = lookup({U'l', a});
            for (char32_t b : alphabet) {
                const auto cur = lookup({U'k', b});
                left.push_back(lookup({U'L', a, b}));
                right.push_back(lookup({U'R', a, b}));
                for (char32_t c : alphabet) {
                    const auto next = lookup({U'r', c});
                    auto triple = lookup({U't', a, b, c});
                    for (size_t j = 0; j < triple.size(); ++j)
                        triple[j] += bias[j] + prev[j] + cur[j] + next[j];
                    triples.push_back(triple);
                }
            }
        }
    }

    void attach(const Text &shape, const Text &chars, std::vector<crf::Observation> &rows) const {
        if (rows.empty()) return;
        // Shape is padded by two start and end symbols on either side.
        size_t a = 0, b = 0, c = symbol(shape[2]), d = symbol(shape[3]);
        const Glyph *prev = &glyph(U'^'), *cur = &glyph(chars[2]);
        for (size_t i = 0; i < rows.size(); ++i) {
            const auto e = symbol(shape[i + 4]);
            const auto *next = &glyph(chars[i + 3]);
            rows[i].context = {
                &(*cur)[0], &(*prev)[1], &(*next)[2],
                &left[a * count + b], &triples[(b * count + c) * count + d], &right[d * count + e]
            };
            a = b;
            b = c;
            c = d;
            d = e;
            prev = cur;
            cur = next;
        }
    }
};
