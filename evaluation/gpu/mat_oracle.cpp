// Independent dense CPU reference, with 64-bit accumulation and no CUDA code.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

int main(int argc, char **argv) {
    if (argc != 2) return 64;
    const unsigned width = !std::strcmp(argv[1], "32") ? 32 :
                           !std::strcmp(argv[1], "256") ? 256 :
                           !std::strcmp(argv[1], "1024") ? 1024 : 0;
    if (!width) return 64;
    const unsigned n = width * width;
    std::vector<int32_t> a(n), b(n), out(n);
    if (std::fread(a.data(), sizeof(int32_t), n, stdin) != n ||
        std::fread(b.data(), sizeof(int32_t), n, stdin) != n ||
        std::getc(stdin) != EOF || std::ferror(stdin)) return 65;
    for (unsigned i = 0; i < n; ++i) {
        if (a[i] < -16 || a[i] > 15 || b[i] < -16 || b[i] > 15) return 65;
    }
    for (unsigned r = 0; r < width; ++r) {
        std::vector<int64_t> sums(width, 0);
        for (unsigned k = 0; k < width; ++k) {
            const int64_t factor = a[r * width + k];
            for (unsigned c = 0; c < width; ++c) sums[c] += factor * b[k * width + c];
        }
        for (unsigned c = 0; c < width; ++c) out[r * width + c] = int32_t(sums[c]);
    }
    return std::fwrite(out.data(), sizeof(int32_t), n, stdout) != n || std::fflush(stdout);
}
