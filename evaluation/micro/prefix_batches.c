// The Python runner supplies the two emitted helpers, the libc adapters and
// a balanced schedule. Each invocation must agree with the injected first hit.
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <time.h>
#include <stdlib.h>
#include "common.h"
#define SIZE (1u << 22)
static _Alignas(4096) unsigned char x[SIZE + 4096], y[SIZE + 4096], a[SIZE + 4096],
    b[SIZE + 4096];
static const char *const patterns[] = {"ccsc", "scsc", "cctc", "s", "s", "qcsc", "ccdc",
                                       "s",    "s",    "cscs", "c", "s", "cs",   "sc"};
static Word now(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0)
        exit(10);
    return t.tv_sec * 1000000000ull + t.tv_nsec;
}
static void copy(unsigned char *d, unsigned char *s, Word count) {
    __asm__ volatile("rep movsb" : "+D"(d), "+S"(s), "+c"(count)::"memory");
}
int main(void) {
    Word n, p, i, j, mode, loops, swap, id, row;
    for (Word k = 0; k < sizeof x; k++)
        a[k] = b[k] = (unsigned char)((k * 47 + (k >> 7) * 51) % 127);
    int got;
    while ((got = scanf("%lu %lu %lu %lu %lu %lu %lu %lu", &row, &i, &j, &n, &p, &mode, &loops,
                        &swap)) == 8) {
        if (n > SIZE || p > n || i > 4095 || j > 4095 || !loops || loops > 8192 ||
            mode >= sizeof patterns / sizeof *patterns || swap > 1)
            return 2;
        unsigned char aa = 0, bb = 0;
        if (p < n) {
            aa = a[p];
            bb = b[p];
            a[p] = 255;
            b[p] = 0;
        }
        int expected = p == n ? 0 : swap ? -1 : 1;
        const char *ops = patterns[mode];
        for (Word k = 0; k < sizeof targets / sizeof targets[0]; k++) {
            if (scanf("%lu", &id) != 1 || id >= sizeof targets / sizeof targets[0])
                return 4;
            volatile unsigned char state = mode == 4 ? 2 : mode == 7 ? 1 : 0;
            Scan find = scans[id];
            Compare f = targets[id];
            copy(x + i, a, n);
            copy(y + j, b, n);
            unsigned char *hint = mode == 8 ? NULL : (unsigned char *)&state;
            Word t = now();
            for (Word occurrence = 0; occurrence < loops; occurrence++) {
#ifdef FRESH_CACHE
                // Independent dispatch states on the same warm input.
                // Include the reset in every target's measured time.
                state = 0;
#endif
                for (const char *op = ops; *op; ++op) {
                    Word count =
                        (*op == 'q' || *op == 't' || *op == 'd') && n > 2921 ? 2921 : n;
                    if (*op == 'c' || *op == 'd') {
                        Reply r = swap ? f(y, j + n, j, x, i + n, i, count, hint)
                                       : f(x, i + n, i, y, j + n, j, count, hint);
                        if (r.status || r.order != (p < count ? expected : 0))
                            return 3;
                    } else {
                        if (find(x, i + n, i, count, 255, hint) != i + (p < count ? p : count))
                            return 5;
                    }
                }
            }
            Word elapsed = now() - t;
            if (!elapsed)
                return 3;
            if (printf("%lu %lu %lu\n", row, id, elapsed) < 0)
                return 6;
        }
        if (p < n) {
            a[p] = aa;
            b[p] = bb;
        }
    }
    return got != EOF || ferror(stdin) || fflush(stdout);
}
