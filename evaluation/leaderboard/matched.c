// Same public input domain of modes 0 to 4 and one seed digit.
#include <emmintrin.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static unsigned char data[1048577];

int main(int argc, char **argv) {
    if (argc != 3)
        return 1;
    int mode = atoi(argv[1]), seed = atoi(argv[2]);
    if (seed < 0 || seed > 9)
        return 1;
    uint64_t sum = 0;
    if (mode == 0)
        sum = seed;
    if (mode == 1) {
        sum = seed;
        for (unsigned i = 0; i < 3000000; i++) {
            uint64_t x = sum * 48271;
            sum = (x & 2147483647) + (x >> 31);
            if (__builtin_expect(sum >= 2147483647, 0))
                sum -= 2147483647;
        }
    }
    if (mode == 2) {
        for (unsigned i = 1; i <= 150000; i++) {
            unsigned a = 360360, b = i + seed;
            while (b) {
                unsigned r = a % b;
                a = b;
                b = r;
            }
            sum += a;
        }
    }
    if (mode == 3) {
        unsigned n = 1000000 + seed, size = (n + 1) / 2;
        for (unsigned p = 3; p * p <= n; p += 2)
            if (!data[p / 2])
                for (unsigned j = p * p / 2; j < size; j += p)
                    data[j] = 1;
        sum = 1;
        for (unsigned i = 1; i < size; i++)
            sum += data[i] == 0;
    }
    if (mode == 4) {
        data[0] = seed;
        if (fread(data + 1, 1, sizeof data - 1, stdin) != sizeof data - 1)
            return 1;
        __m128i lanes = _mm_setzero_si128();
        for (unsigned i = 0; i + 16 < sizeof data; i += 16) {
            __m128i a = _mm_loadu_si128((const __m128i *)(data + i));
            __m128i b = _mm_loadu_si128((const __m128i *)(data + i + 1));
            lanes = _mm_add_epi64(lanes, _mm_sad_epu8(a, b));
        }
        sum = (uint64_t)_mm_cvtsi128_si64(lanes) +
              (uint64_t)_mm_cvtsi128_si64(_mm_srli_si128(lanes, 8));
    }
    return printf("%llu\n", (unsigned long long)sum) < 0;
}
