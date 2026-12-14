// Same public input domain of modes 0 to 4 and one seed digit.
#include <emmintrin.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#ifdef STRIDED
#include <immintrin.h>

// Each lane advances by 32 positions. Keep the complete last block
// observable and check its 31 transitions before returning the final state.
static uint64_t strided(unsigned seed) {
    const uint64_t mod = 2147483647;
    uint64_t state[32], power = 1;
    for (unsigned j = 0; j < 32; ++j) {
        power = power * 48271 % mod;
        state[j] = seed * power % mod;
    }
    const __m256i stride = _mm256_set1_epi64x(power);
    const __m256i mask = _mm256_set1_epi64x(mod);
    __m256i v[8];
    for (unsigned j = 0; j < 8; ++j)
        v[j] = _mm256_loadu_si256((const __m256i *)(state + j * 4));
    for (unsigned i = 32; i < 3000000; i += 32) {
        for (unsigned j = 0; j < 8; ++j) {
            __m256i product = _mm256_mul_epu32(v[j], stride);
            v[j] = _mm256_add_epi32(_mm256_and_si256(product, mask),
                                    _mm256_srli_epi64(product, 31));
        }
    }
    for (unsigned j = 0; j < 8; ++j)
        _mm256_storeu_si256((__m256i *)(state + j * 4), v[j]);
    for (unsigned j = 0; j < 32; ++j) {
        state[j] %= mod;
        if (j && state[j - 1] * 48271 % mod != state[j])
            exit(1);
    }
    return state[31];
}
#endif

static unsigned char data[333337];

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
#ifdef STRIDED
        sum = strided(seed);
#else
        sum = seed;
        for (unsigned i = 0; i < 3000000; i++) {
            uint64_t x = sum * 48271;
            sum = (x & 2147483647) + (x >> 31);
            if (__builtin_expect(sum >= 2147483647, 0))
                sum -= 2147483647;
        }
#endif
    }
    if (mode == 2) {
        for (unsigned i = 1; i <= 150000; i++) {
#ifdef BINARY_GCD
#if BINARY_GCD == 32
            typedef uint32_t word;
#define CTZ __builtin_ctz
#elif BINARY_GCD == 64
            typedef uint64_t word;
#define CTZ __builtin_ctzll
#else
#error "expected BINARY_GCD=32 or 64"
#endif
            word a = 360360, b = i + seed;
            unsigned shared = CTZ(a | b), shift = CTZ(b);
            a >>= CTZ(a);
            for (;;) {
                b >>= shift;
                word delta = b - a;
                if (!delta)
                    break;
                // Unsigned negation preserves the number of trailing zeros.
                shift = CTZ(delta);
                word smaller = a < b ? a : b;
                b = a < b ? delta : -delta;
                a = smaller;
            }
            a <<= shared;
#undef CTZ
#else
            unsigned a = 360360, b = i + seed;
            while (b) {
                unsigned r = a % b;
                a = b;
                b = r;
            }
#endif
            sum += a;
        }
    }
    if (mode == 3) {
        unsigned n = 1000000 + seed, size = (n + 1) / 6 + (n + 5) / 6;
        for (unsigned p = 5, gap = 2; p * p <= n; p += gap, gap = 6 - gap)
            if (!data[p / 3]) {
                for (unsigned j = p * p / 3; j < size; j += 2 * p)
                    data[j] = 1;
                for (unsigned j = p * (p + gap) / 3; j < size; j += 2 * p)
                    data[j] = 1;
            }
        sum = 2;
        for (unsigned i = 1; i < size; i++)
            sum += data[i] == 0;
    }
    if (mode == 4) {
        data[0] = seed;
        for (unsigned left = 1048576; left; left -= 32768) {
            if (fread(data + 1, 1, 32768, stdin) != 32768)
                return 1;
            __m128i lanes = _mm_setzero_si128();
            for (unsigned i = 0; i < 32768; i += 16) {
                __m128i a = _mm_loadu_si128((const __m128i *)(data + i));
                __m128i b = _mm_loadu_si128((const __m128i *)(data + i + 1));
                lanes = _mm_add_epi64(lanes, _mm_sad_epu8(a, b));
            }
            sum += (uint64_t)_mm_cvtsi128_si64(lanes) +
                   (uint64_t)_mm_cvtsi128_si64(_mm_srli_si128(lanes, 8));
            data[0] = data[32768];
        }
    }
    return printf("%llu\n", (unsigned long long)sum) < 0;
}
