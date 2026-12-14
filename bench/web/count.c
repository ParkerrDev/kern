#include <wasm_simd128.h>

#ifdef __cplusplus
extern "C" {
#endif

unsigned count(const unsigned char *data, unsigned n, unsigned char key) {
    unsigned hits = 0;
    for (unsigned i = 0; i < n; ++i) hits += data[i] == key;
    return hits;
}

unsigned lanes(const unsigned char *data, unsigned n, unsigned char key) {
    unsigned hits = 0;
    v128_t value = wasm_i8x16_splat(key);
    for (; n >= 16; n -= 16, data += 16) {
        v128_t equal = wasm_i8x16_eq(wasm_v128_load(data), value);
        hits += __builtin_popcount(wasm_i8x16_bitmask(equal));
    }
    for (; n; --n, ++data) hits += *data == key;
    return hits;
}

// Same accumulation strategy as Kern. Reduce at most 248 vector matches
// before any byte lane can wrap back to zero.
static inline __attribute__((always_inline))
unsigned accumulate(const unsigned char *data, unsigned n, unsigned char key, int align) {
    const v128_t value = wasm_i8x16_splat(key);
    const unsigned original = n;
    unsigned hits = 0;
    if (align && n >= 512) {
        unsigned prefix = (0u - (unsigned long)data) & 15;
        if (prefix) {
            unsigned mask = wasm_i8x16_bitmask(wasm_i8x16_eq(wasm_v128_load(data), value));
            hits = __builtin_popcount(mask & ((1u << prefix) - 1));
            data += prefix;
            n -= prefix;
        }
    }
    while (n >= 256) {
        unsigned size = n >= 3968 ? 3968 : n & ~127u;
        v128_t a = wasm_i8x16_splat(0), b = a, c = a, d = a;
        for (unsigned offset = 0; offset < size; offset += 128) {
            const unsigned char *p = data + offset;
            a = wasm_i8x16_add(a, wasm_i8x16_eq(wasm_v128_load(p), value));
            b = wasm_i8x16_add(b, wasm_i8x16_eq(wasm_v128_load(p + 16), value));
            c = wasm_i8x16_add(c, wasm_i8x16_eq(wasm_v128_load(p + 32), value));
            d = wasm_i8x16_add(d, wasm_i8x16_eq(wasm_v128_load(p + 48), value));
            a = wasm_i8x16_add(a, wasm_i8x16_eq(wasm_v128_load(p + 64), value));
            b = wasm_i8x16_add(b, wasm_i8x16_eq(wasm_v128_load(p + 80), value));
            c = wasm_i8x16_add(c, wasm_i8x16_eq(wasm_v128_load(p + 96), value));
            d = wasm_i8x16_add(d, wasm_i8x16_eq(wasm_v128_load(p + 112), value));
        }
        v128_t tally = wasm_i8x16_neg(wasm_i8x16_add(wasm_i8x16_add(a, b), wasm_i8x16_add(c, d)));
        v128_t sums = wasm_u32x4_extadd_pairwise_u16x8(wasm_u16x8_extadd_pairwise_u8x16(tally));
        hits += wasm_i32x4_extract_lane(sums, 0) + wasm_i32x4_extract_lane(sums, 1)
              + wasm_i32x4_extract_lane(sums, 2) + wasm_i32x4_extract_lane(sums, 3);
        data += size;
        n -= size;
    }
    for (; n >= 16; n -= 16, data += 16) {
        hits += __builtin_popcount(wasm_i8x16_bitmask(wasm_i8x16_eq(wasm_v128_load(data), value)));
    }
    if (align && original >= 16) {
        if (n) {
            unsigned mask = wasm_i8x16_bitmask(wasm_i8x16_eq(wasm_v128_load(data + n - 16), value));
            hits += __builtin_popcount(mask >> (16 - n));
        }
        return hits;
    }
    for (; n; --n, ++data) hits += *data == key;
    return hits;
}

unsigned wide(const unsigned char *data, unsigned n, unsigned char key) {
    return accumulate(data, n, key, 0);
}

unsigned aligned(const unsigned char *data, unsigned n, unsigned char key) {
    return accumulate(data, n, key, 1);
}
#ifdef __cplusplus
}
#endif
