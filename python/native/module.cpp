// Optional CPython accelerator. Model weights, place names and lexical sets
// come from the installed parser. No input text is retained between calls.
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <limits>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <utility>

#include "context.h"

namespace py = pybind11;
using Words = std::unordered_set<Text>;
using Affiliations = std::vector<std::array<unsigned, 3>>;  // level, province id, city id
using Spellings = std::vector<std::tuple<Text, unsigned, Affiliations>>;
using Spans = std::vector<std::pair<size_t, size_t>>;

namespace {

uint64_t prefix(const Text &s, size_t i) {
    return (uint64_t(s[i]) << 32) | uint64_t(s[i + 1]);
}

struct Word {
    Text spelling;
    size_t id;
    unsigned mask;  // three full-name and three short-name levels
};

struct Marks {
    unsigned place[3]{};  // beginning, inside, end
    bool before = false, after = false;
    size_t first = 0;  // first span starting here, valid when place[0] is set
};

class Engine {
    crf::Step step;
    Context context;
    Weights sparse;
    crf::Matrix transitions;
    std::unordered_map<uint64_t, std::vector<Word>> index;
    std::vector<Affiliations> affiliations;
    std::vector<size_t> lengths;
    Words compounds, titles;
    std::unordered_map<char32_t, char32_t> kinds;
    std::unordered_set<char32_t> surnames;
    Text boundaries, phone, separators;

    char32_t kind(char32_t c) const {
        auto it = kinds.find(c);
        if (it != kinds.end()) return it->second;
        if (Py_UNICODE_ISDIGIT(c)) return U'd';
        if ((c >= U'A' && c <= U'Z') || (c >= U'a' && c <= U'z')) return U'a';
        return c >= 0x3400 && c <= 0x9fff ? U'h' : U'x';
    }

    // Emit all matches, longest first per position, including overlaps. OR the
    // features so several districts with the same name only cast a single vote.
    Spans scan(const Text &text, std::vector<Marks> &marks) const {
        Spans spans;
        for (size_t i = 0; i + 1 < text.size(); ++i) {
            auto it = index.find(prefix(text, i));
            if (it == index.end()) continue;
            for (const auto &word : it->second) {
                size_t end = i + word.spelling.size();
                if (end > text.size() || text.compare(i, end - i, word.spelling)) continue;
                if (!marks[i].place[0]) marks[i].first = spans.size();
                spans.emplace_back(i, word.id);
                marks[i].place[0] |= word.mask;
                for (size_t j = i + 1; j + 1 < end; ++j) marks[j].place[1] |= word.mask;
                marks[end - 1].place[2] |= word.mask;
                if (i) marks[i - 1].before = true;
                if (end < text.size()) marks[end].after = true;
            }
        }
        // Bits 6..9 encode a compatible child (P/C) or parent (C/D).
        auto mark = [&](size_t start, size_t end, unsigned bit) {
            marks[start].place[0] |= 1u << bit;
            for (size_t k = start + 1; k + 1 < end; ++k) marks[k].place[1] |= 1u << bit;
            marks[end - 1].place[2] |= 1u << bit;
        };
        for (const auto &[start, id] : spans) {
            size_t end = start + lengths[id], j = end;
            while (j < text.size() && separators.find(text[j]) != Text::npos) ++j;
            if (j == text.size() || !marks[j].place[0]) continue;
            for (size_t k = marks[j].first; k < spans.size() && spans[k].first == j; ++k) {
                auto child = spans[k].second;
                for (auto [level, province, city] : affiliations[id]) {
                    for (auto [next, p, c] : affiliations[child]) {
                        if (province == p && level < next && (level == 0 || city == c)) {
                            mark(start, end, 6 + level);
                            mark(j, j + lengths[child], 7 + next);
                        }
                    }
                }
            }
        }
        return spans;
    }

    void add(crf::Scores &row, const Text &key) const {
        auto it = sparse.find(key);
        if (it == sparse.end()) return;
        for (size_t j = 0; j < row.size(); ++j) row[j] += it->second[j];
    }

    // Same sparse templates as address_parser.model.features, fused with
    // accumulation so there is no Python list of feature strings per character.
    void features(const Text &text, const std::vector<Marks> &marks,
                  std::vector<crf::Observation> &rows) const {
        Text shape(text.size() + 4, U'^'), chars(shape);
        for (size_t i = 0; i < text.size(); ++i) {
            char32_t k = kind(text[i]);
            shape[i + 2] = k;
            chars[i + 2] = (k == U's' || k == U'd' || k == U'a') ? k : text[i];
        }
        for (size_t j = text.size() + 2; j < shape.size(); ++j) shape[j] = chars[j] = U'$';

        context.attach(shape, chars, rows);
        for (size_t pos = 0; pos < text.size(); ++pos) {
            auto &row = rows[pos].extra;
            const auto pair = text.substr(pos, 2);
            const bool compound = compounds.count(pair);
            const bool family = surnames.count(text[pos]);
            if (compound) add(row, U"compound");
            if (family) add(row, U"family");
            if (titles.count(pair)) add(row, U"title");
            if (family || compound) {
                for (size_t end = pos + 2; end <= std::min(text.size(), pos + 4); ++end) {
                    const auto last = shape[end + 1];
                    if (last != U'h' && last != U'f' && last != U'u') break;
                    const auto length = char32_t(U'0' + end - pos);
                    if (end == text.size() || boundaries.find(text[end]) != Text::npos) {
                        bool number = end < text.size() && phone.find(text[end]) != Text::npos;
                        add(row, Text(number ? U"phone" : U"edge") + length);
                    } else if (marks[end].place[0]) {
                        add(row, Text(U"place") + length);
                    } else {
                        continue;
                    }
                    add(rows[end - 1].extra, Text(U"surname") + length);
                }
            }
            const auto &mark = marks[pos];
            if (mark.before) add(row, U"before");
            if (mark.after) add(row, U"after");
            for (int part = 0; part < 3; ++part) {
                unsigned mask = mark.place[part];
                for (int bit = 0; mask; mask >>= 1, ++bit) {
                    if (!(mask & 1)) continue;
                    if (bit >= 6)
                        add(row, Text(bit < 8 ? U"child" : U"parent") + U"PCCD"[bit - 6] + U"BIE"[part]);
                    else
                        add(row, {bit < 3 ? U'g' : U'a', U"PCD"[bit % 3], U"BIE"[part]});
                }
            }
        }
    }

public:
    size_t max_length;

    Engine(const std::string &backend, Weights w, const crf::Matrix &t, const Spellings &places,
           Words compound_names, Words title_names, const std::unordered_map<std::string, Text> &sets)
        : step(crf::select(backend)), transitions(t),
          compounds(std::move(compound_names)), titles(std::move(title_names)),
          boundaries(sets.at("markers") + sets.at("separators")), phone(sets.at("phone")),
          separators(sets.at("separators")) {
        if (!step) throw std::invalid_argument("CPU backend unavailable: " + backend);
        for (const auto c : sets.at("surnames")) {
            kinds[c] = U'f';
            surnames.insert(c);
        }
        for (const auto c : sets.at("units")) kinds[c] = U'u';
        for (const auto c : sets.at("separators")) kinds[c] = U's';
        for (const auto c : sets.at("markers")) kinds[c] = c;

        for (size_t i = 0; i < places.size(); ++i) {
            const auto &[spelling, mask, areas] = places[i];
            for (auto area : areas)
                if (area[0] > 2) throw std::invalid_argument("Invalid place level");
            affiliations.push_back(areas);
            lengths.push_back(spelling.size());
            if (spelling.size() < 2 || !mask || mask >= 64)
                throw std::invalid_argument("Invalid place entry");
            index[prefix(spelling, 0)].push_back({spelling, i, mask});
        }
        for (auto &[key, values] : index)
            std::sort(values.begin(), values.end(), [](const Word &a, const Word &b) {
                return a.spelling.size() > b.spelling.size();
            });

        // Per position: 10 context + 3 name + 6 boundaries + 32 gazetteer
        // features at most and one transition. Bound the entire path, not
        // just one step, using the actual loaded model.
        int64_t peak = 1;
        auto measure = [&peak](const crf::Scores &row) {
            for (int64_t v : row) peak = std::max(peak, v < 0 ? -v : v);
        };
        for (const auto &[key, scores] : w) {
            measure(scores);
            // Context owns the character/shape tables. Keep only named and
            // gazetteer features for the remaining sparse lookups.
            if (key.size() > 4 || (key.size() == 3 && (key[0] == U'g' || key[0] == U'a')))
                sparse.emplace(key, scores);
        }
        for (const auto &row : transitions) measure(row);
        max_length = std::numeric_limits<int32_t>::max() / (52 * peak);
        if (max_length) context.compile(w, sets.at("markers"));
    }

    std::pair<Spans, std::string> analyze(const py::str &source) const {
        const auto length = size_t(PyUnicode_GET_LENGTH(source.ptr()));
        if (length > max_length) throw std::length_error("Input too long for int32 scores");
        Text text(length, 0);
        for (size_t i = 0; i < length; ++i) text[i] = PyUnicode_READ_CHAR(source.ptr(), i);
        std::vector<Marks> marks(length);
        auto spans = scan(text, marks);
        std::vector<crf::Observation> rows(length);
        features(text, marks, rows);
        return {std::move(spans), crf::decode(rows, transitions, step)};
    }
};
}  // namespace

PYBIND11_MODULE(_cn_address_native, m) {
    m.attr("API_VERSION") = 2;
    m.attr("TAGS") = crf::tags;
    m.def("backends", [] {
        std::vector<std::string> names;
        for (auto name : {"avx2", "neon", "generic"})
            if (crf::select(name)) names.emplace_back(name);
        return names;
    });
    py::class_<Engine>(m, "Engine")
        .def(py::init<std::string, Weights, crf::Matrix, Spellings, Words, Words,
                      std::unordered_map<std::string, Text>>())
        .def_readonly("max_length", &Engine::max_length)
        .def("__call__", &Engine::analyze);
}
