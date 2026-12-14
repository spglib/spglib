#include <gtest/gtest.h>

#include <cstddef>

extern "C" {
#include "spglib.h"
}

namespace {

template <typename Fn>
bool is_symbol_present(Fn *fn) {
    Fn *volatile ptr = fn;
    return ptr != nullptr;
}

}  // namespace

TEST(PublicApi, all_declared_symbols_link) {
    std::size_t symbol_count = 0;

#if defined(_MSC_VER)
    #pragma warning(push)
    #pragma warning(disable : 4996)
#elif defined(__GNUC__) || defined(__clang__)
    #pragma GCC diagnostic push
    #pragma GCC diagnostic ignored "-Wdeprecated-declarations"
#endif

#define SPG_API_SYMBOL(fn)                                \
    do {                                                  \
        EXPECT_TRUE(is_symbol_present(&(fn)))             \
            << "Unresolved public C API symbol: " << #fn; \
        ++symbol_count;                                   \
    } while (0);
#include "spglib_api_symbols.inc"
#undef SPG_API_SYMBOL

#if defined(_MSC_VER)
    #pragma warning(pop)
#elif defined(__GNUC__) || defined(__clang__)
    #pragma GCC diagnostic pop
#endif

    ASSERT_GT(symbol_count, 0u);
}
