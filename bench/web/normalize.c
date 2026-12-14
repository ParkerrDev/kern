#include <wasm_simd128.h>

// Keep one unresolved CR between steps. A zero length flushes it.
// The host reserves a separate state byte and 65537 bytes of output.
#ifdef __cplusplus
extern "C"
#endif
unsigned normalize(const unsigned char *src, unsigned char *dst,
                   unsigned n, unsigned char *pending) {
    if (n > 65536) __builtin_trap();
    unsigned out = 0;
    if (*pending && (!n || *src != 10)) dst[out++] = 13;
    *pending = n && src[n - 1] == 13;
    n -= *pending;

    unsigned i = 0, start = 0;
    const v128_t cr = wasm_i8x16_splat(13);
    const v128_t lf = wasm_i8x16_splat(10);
    for (; i + 16 < n; i += 16) {
        v128_t a = wasm_i8x16_eq(wasm_v128_load(src + i), cr);
        v128_t b = wasm_i8x16_eq(wasm_v128_load(src + i + 1), lf);
        unsigned mask = wasm_i8x16_bitmask(wasm_v128_and(a, b));
        while (mask) {
            unsigned at = i + __builtin_ctz(mask);
            __builtin_memcpy(dst + out, src + start, at - start);
            out += at - start;
            start = at + 1;
            mask &= mask - 1;
        }
    }
    for (; i + 1 < n; ++i) {
        if (src[i] != 13 || src[i + 1] != 10) continue;
        __builtin_memcpy(dst + out, src + start, i - start);
        out += i - start;
        start = i + 1;
    }
    __builtin_memcpy(dst + out, src + start, n - start);
    return out + n - start;
}
