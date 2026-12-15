// Clang equivalents of both ways to add the rounding bias.
#include "filters.c"

void dot_channels(i32 *p, size n) {
    size i=0;
    for (; i+4<=n; i+=4) {
        const i32 *x = p+3*i;
        v128_t ab = wasm_i16x8_narrow_i32x4(wasm_v128_load(x), wasm_v128_load(x+4));
#ifdef SEPARATE
        v128_t seed = wasm_i32x4_splat(0);
        v128_t weights = wasm_i32x4_splat(29);
#else
        v128_t seed = wasm_i64x2_splat(1);
        v128_t weights = wasm_i32x4_splat(29+(128<<16));
#endif
        v128_t cd = wasm_i16x8_narrow_i32x4(wasm_v128_load(x+8), seed);
        v128_t b = wasm_u8x16_narrow_i16x8(ab,cd);
        v128_t rg = wasm_i8x16_shuffle(b,b,0,13,1,13,3,13,4,13,6,13,7,13,9,13,10,13);
        v128_t blue = wasm_i8x16_shuffle(b,b,2,13,12,13,5,13,12,13,8,13,12,13,11,13,12,13);
        v128_t l = wasm_i32x4_dot_i16x8(rg,wasm_i32x4_splat(77+(150<<16)));
        v128_t total = wasm_i32x4_add(l,wasm_i32x4_dot_i16x8(blue,weights));
#ifdef SEPARATE
        total = wasm_i32x4_add(total,wasm_i32x4_splat(128));
#endif
        wasm_v128_store(p+i,wasm_u32x4_shr(total,8));
    }
    for (; i<n; ++i) p[i]=luma(p[i*3],p[i*3+1],p[i*3+2]);
}
