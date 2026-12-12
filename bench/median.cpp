#include <algorithm>
#include <cstdio>
#include <cstdlib>

int main(int argc, char **argv) {
    if (argc != 4) return 64;
    int a = std::atoi(argv[1]), b = std::atoi(argv[2]), c = std::atoi(argv[3]);
    int result = std::clamp(c, std::min(a, b), std::max(a, b));
    return std::printf("%d\n", result) < 0;
}
