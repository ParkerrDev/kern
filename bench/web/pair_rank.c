// Offer the same rank formula to Clang with both input layouts.
// Export just the alternative median loop. The scalar tail uses min/max.
#include "filters.c"

void ranked(i64 *p, size n) {
    size i = 0;
    for (; i + 2 <= n; i += 2) {
        const i64 *x = p + i*3;
#ifdef SHUFFLE
        v128_t u = wasm_v128_load(x);
        v128_t v = wasm_v128_load(x+2);
        v128_t w = wasm_v128_load(x+4);
        v128_t a = wasm_i64x2_shuffle(u,v,0,3);
        v128_t b = wasm_i64x2_shuffle(u,w,1,2);
        v128_t c = wasm_i64x2_shuffle(v,w,0,3);
#else
        v128_t a = LOAD2(x), b = LOAD2(x+1), c = LOAD2(x+2);
#endif
        v128_t ab = wasm_i64x2_lt(a,b);
        v128_t ac = wasm_i64x2_lt(a,c);
        v128_t bc = wasm_i64x2_lt(b,c);
        v128_t other = wasm_v128_bitselect(c,b,wasm_v128_xor(ab,bc));
        wasm_v128_store(p+i,wasm_v128_bitselect(a,other,wasm_v128_xor(ab,ac)));
    }
    if (i < n) {
        i64 a = p[i*3], b = p[i*3+1], c = p[i*3+2];
        p[i] = MEDIAN(a,b,c);
    }
}
