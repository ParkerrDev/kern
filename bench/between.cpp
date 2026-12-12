#include <cstdio>
#include <cstdlib>

int main(int argc, char **argv) {
    if (argc != 4) return 64;
    int a = std::atoi(argv[1]), b = std::atoi(argv[2]), c = std::atoi(argv[3]);
    int result = a <= b && b <= c;
    return std::printf("%d\n", result) < 0;
}
