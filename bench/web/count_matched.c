#include <wasm_simd128.h>

static inline v128_t matches(const unsigned char *p, v128_t value) {
    return wasm_i8x16_eq(wasm_v128_load(p), value);
}

static inline v128_t add_two(v128_t acc, const unsigned char *p, v128_t value) {
    acc = wasm_i8x16_sub(acc, matches(p, value));
    return wasm_i8x16_sub(acc, matches(p + 16, value));
}

static inline unsigned lane_hits(const unsigned char *p, v128_t value) {
    return __builtin_popcount(wasm_i8x16_bitmask(matches(p, value)));
}

#ifdef __cplusplus
extern "C"
#endif
unsigned paired(const unsigned char *p, unsigned n, unsigned char key) {
    const v128_t value = wasm_i8x16_splat(key);
    const unsigned original = n;
    unsigned hits = 0;
    if (n >= 512) {
        unsigned prefix = (0u - (unsigned long)p) & 15;
        if (prefix) {
            unsigned mask = wasm_i8x16_bitmask(matches(p, value));
            hits = __builtin_popcount(mask & ((1u << prefix) - 1));
            p += prefix;
            n -= prefix;
        }
    }
    if (n >= 256) {
        const v128_t zero = wasm_i8x16_splat(0);
        v128_t total = zero;
        do {
            // At most 63 iterations. Each pair counts up to 252 hits per byte.
            unsigned size = n >= 8064 ? 8064 : n & ~127u;
            v128_t a = zero, b = zero, c = zero, d = zero;
            const unsigned char *stop = p + size;
            do {
                a = add_two(a, p, value);
                b = add_two(b, p + 32, value);
                c = add_two(c, p + 64, value);
                d = add_two(d, p + 96, value);
                p += 128;
            } while (p < stop);
            v128_t lo = wasm_u16x8_extadd_pairwise_u8x16(wasm_i8x16_add(a, b));
            v128_t hi = wasm_u16x8_extadd_pairwise_u8x16(wasm_i8x16_add(c, d));
            // The sum in each signed 16-bit lane is at most 1008.
            total = wasm_i32x4_add(total, wasm_i32x4_extadd_pairwise_i16x8(wasm_i16x8_add(lo, hi)));
            n -= size;
        } while (n >= 256);
        hits += wasm_i32x4_extract_lane(total, 0) + wasm_i32x4_extract_lane(total, 1)
              + wasm_i32x4_extract_lane(total, 2) + wasm_i32x4_extract_lane(total, 3);
    }
    while (n >= 64) {
        hits += lane_hits(p, value) + lane_hits(p + 16, value)
              + lane_hits(p + 32, value) + lane_hits(p + 48, value);
        if ((n -= 64) == 0) return hits;
        p += 64;
    }
    for (; n >= 16; n -= 16, p += 16) hits += lane_hits(p, value);
    if (n && original >= 16) {
        unsigned mask = wasm_i8x16_bitmask(matches(p + n - 16, value));
        return hits + __builtin_popcount(mask >> (16 - n));
    }
    for (; n; --n, ++p) hits += *p == key;
    return hits;
}
