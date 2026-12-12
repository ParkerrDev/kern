#include <algorithm>
#include <charconv>
#include <cstdio>
#include <cstring>

int main(int argc, char **argv) {
    if (argc != 2) return 64;
    long x;
    auto end = argv[1] + std::strlen(argv[1]);
    auto [ptr, err] = std::from_chars(argv[1], end, x);
    if (err != std::errc{} || ptr != end) return 64;
    return std::printf("%ld\n", std::clamp(x, 0L, 100L)) < 0;
}
