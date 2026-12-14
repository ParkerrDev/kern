#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { LIMIT = 1024, BLOCKS = 16 };
static uint64_t masks[BLOCKS][256], rise[LIMIT], fall[LIMIT];

static void prepare(const unsigned char *pattern, size_t m) {
    memset(masks, 0, sizeof masks);
    for (size_t i = 0; i < m; ++i)
        masks[i / 64][pattern[i]] |= UINT64_C(1) << (i % 64);
}

static int distance(size_t m, const unsigned char *text, size_t n) {
    for (size_t j = 0; j < n; ++j) {
        rise[j] = 1;
        fall[j] = 0;
    }
    for (size_t i = 0; i < m; i += 64) {
        unsigned top = m - i < 64 ? (unsigned)(m - i - 1) : 63;
        const uint64_t *mask = masks[i / 64];
        uint64_t pv = UINT64_MAX, mv = 0;
        for (size_t j = 0; j < n; ++j) {
            uint64_t eq = mask[text[j]], v = eq | mv, seed = eq | fall[j];
            uint64_t h = (((seed & pv) + pv) ^ pv) | seed;
            uint64_t plus = mv | ~(h | pv), minus = pv & h;
            uint64_t p = (plus << 1) | rise[j], q = (minus << 1) | fall[j];
            pv = q | ~(v | p);
            mv = p & v;
            rise[j] = (plus >> top) & 1;
            fall[j] = (minus >> top) & 1;
        }
    }
    int score = (int)m;
    for (size_t j = 0; j < n; ++j)
        score += (int)rise[j] - (int)fall[j];
    return score;
}

enum { WORDS = 128, PAIRS = WORDS * (WORDS - 1) / 2 };
static uint16_t scores[PAIRS];
static char output[8192];

static size_t pair_slot(size_t i, size_t j) {
    size_t hi = i < j ? j : i, lo = i < j ? i : j;
    return hi * (hi - 1) / 2 + lo;
}

int main(int argc, char **argv) {
    if (argc < 1 || argc > WORDS + 1) return 2;
    const size_t count = (size_t)argc - 1;
    size_t lengths[WORDS], blocks[WORDS];
    for (size_t i = 0; i < count; ++i) {
        lengths[i] = strlen(argv[i + 1]);
        if (lengths[i] > LIMIT) return 2;
        blocks[i] = (lengths[i] + 63) / 64;
    }
    for (size_t i = 0; i < count; ++i) {
        prepare((const unsigned char *)argv[i + 1], lengths[i]);
        for (size_t j = 0; j < count; ++j) {
            size_t a = blocks[i] * lengths[j], b = blocks[j] * lengths[i];
            if (a < b || (a == b && i < j)) {
                int score = distance(lengths[i], (const unsigned char *)argv[j + 1], lengths[j]);
                if (score < 0 || score > LIMIT) return 2;
                scores[pair_slot(i, j)] = (uint16_t)score;
            }
        }
    }
    if (setvbuf(stdout, output, _IOFBF, sizeof output) != 0) return 1;
    for (size_t i = 0; i < count; ++i)
        for (size_t j = i + 1; j < count; ++j)
            if (printf("%u\n", (unsigned)scores[pair_slot(i, j)]) < 0) return 1;
    return fflush(stdout) != 0;
}
