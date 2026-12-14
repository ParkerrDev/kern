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

int main(int argc, char **argv) {
    if (argc > 129) return 2;
    for (int i = 1; i < argc; ++i) {
        size_t m = strlen(argv[i]);
        if (m > LIMIT) return 2;
        prepare((const unsigned char *)argv[i], m);
        for (int j = i + 1; j < argc; ++j) {
            size_t n = strlen(argv[j]);
            if (n > LIMIT) return 2;
            int score = distance(m, (const unsigned char *)argv[j], n);
            if (printf("%d\n", score) < 0) return 1;
        }
    }
    return fflush(stdout) != 0;
}
