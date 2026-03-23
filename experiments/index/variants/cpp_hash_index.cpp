#include <chrono>
#include <cstddef>
#include <iomanip>
#include <iostream>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

struct PriceBar {
    std::string ticker;
    std::string timeframe;
    std::string ts;
    double open;
    double high;
    double low;
    double close;
    long long volume;
};

struct PriceBarKey {
    std::string ticker;
    std::string timeframe;
    std::string ts;

    bool operator==(const PriceBarKey& other) const {
        return ticker == other.ticker && timeframe == other.timeframe && ts == other.ts;
    }
};

struct PriceBarKeyHash {
    std::size_t operator()(const PriceBarKey& key) const {
        std::size_t h1 = std::hash<std::string>{}(key.ticker);
        std::size_t h2 = std::hash<std::string>{}(key.timeframe);
        std::size_t h3 = std::hash<std::string>{}(key.ts);
        return h1 ^ (h2 << 1U) ^ (h3 << 2U);
    }
};

class HashIndex {
  public:
    void build(std::vector<PriceBar> rows) {
        rows_ = std::move(rows);
        index_.clear();
        index_.reserve(rows_.size());

        for (std::size_t i = 0; i < rows_.size(); ++i) {
            const auto& row = rows_[i];
            index_[PriceBarKey{row.ticker, row.timeframe, row.ts}] = i;
        }
    }

    const PriceBar* get(const PriceBarKey& key) const {
        auto it = index_.find(key);
        if (it == index_.end()) {
            return nullptr;
        }
        return &rows_[it->second];
    }

    bool contains(const PriceBarKey& key) const {
        return index_.find(key) != index_.end();
    }

  private:
    std::vector<PriceBar> rows_;
    std::unordered_map<PriceBarKey, std::size_t, PriceBarKeyHash> index_;
};

std::vector<PriceBar> build_synthetic_rows(std::size_t count) {
    std::vector<PriceBar> rows;
    rows.reserve(count);

    for (std::size_t index = 0; index < count; ++index) {
        std::size_t day = (index % 28) + 1;
        std::size_t month = ((index / 28) % 12) + 1;
        std::size_t year = 2024 + (index / (28 * 12));

        PriceBar row;
        row.ticker = "T" + std::to_string(index % 50);
        row.timeframe = "1d";
        row.ts = std::to_string(year) + "-" +
                 (month < 10 ? "0" : "") + std::to_string(month) + "-" +
                 (day < 10 ? "0" : "") + std::to_string(day) + "T00:00:00Z";
        row.open = 100.0 + static_cast<double>(index);
        row.high = 101.0 + static_cast<double>(index);
        row.low = 99.0 + static_cast<double>(index);
        row.close = 100.5 + static_cast<double>(index);
        row.volume = 1000000LL + static_cast<long long>(index);
        rows.push_back(std::move(row));
    }

    return rows;
}

std::vector<PriceBarKey> build_lookup_keys(const std::vector<PriceBar>& rows) {
    std::vector<PriceBarKey> keys;
    keys.reserve(rows.size() / 5);

    for (std::size_t i = 0; i < rows.size(); i += 10) {
        keys.push_back(PriceBarKey{rows[i].ticker, rows[i].timeframe, rows[i].ts});
    }
    for (std::size_t i = 0; i < rows.size(); i += 10) {
        std::size_t day = (i % 28) + 1;
        keys.push_back(PriceBarKey{
            "MISS",
            "1d",
            "2099-01-" + std::string(day < 10 ? "0" : "") + std::to_string(day) + "T00:00:00Z",
        });
    }

    return keys;
}

int main() {
    const std::size_t row_count = 20000;
    std::vector<PriceBar> rows = build_synthetic_rows(row_count);
    std::vector<PriceBarKey> lookup_keys = build_lookup_keys(rows);

    auto build_start = std::chrono::steady_clock::now();
    HashIndex index;
    index.build(std::move(rows));
    auto build_end = std::chrono::steady_clock::now();

    auto lookup_start = std::chrono::steady_clock::now();
    std::size_t found = 0;
    for (const auto& key : lookup_keys) {
        if (index.get(key) != nullptr) {
            ++found;
        }
    }
    auto lookup_end = std::chrono::steady_clock::now();

    const std::chrono::duration<double> build_seconds = build_end - build_start;
    const std::chrono::duration<double> lookup_seconds = lookup_end - lookup_start;

    std::cout << std::fixed << std::setprecision(6);
    std::cout << "{'name': 'cpp_hash_index', 'rows': " << row_count
              << ", 'lookups': " << lookup_keys.size()
              << ", 'found': " << found
              << ", 'build_seconds': " << build_seconds.count()
              << ", 'lookup_seconds': " << lookup_seconds.count()
              << "}\n";

    return 0;
}
