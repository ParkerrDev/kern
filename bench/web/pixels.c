#include <wasm_simd128.h>

static int clamp(long long x) { return x < 0 ? 0 : x > 1023 ? 1023 : (int)x; }
static int square(int x) { return x*x; }
static int ring(int p) {
    p &= 31;
    int v = 4 - (p < 32-p ? p : 32-p);
    return v > 0 ? v : 0;
}

#define splat wasm_i32x4_splat
#define add wasm_i32x4_add
#define sub wasm_i32x4_sub
#define mul wasm_i32x4_mul
#define lesser wasm_i32x4_min
#define shr wasm_u32x4_shr

static v128_t rings(v128_t p) {
    p = wasm_v128_and(p, splat(31));
    return wasm_i32x4_max(splat(0), sub(splat(4), lesser(p, sub(splat(32), p))));
}

#ifdef __cplusplus
extern "C"
#endif
int frame(unsigned *dst, unsigned w, unsigned h, long long x0, long long y0, long long t) {
    if ((unsigned long long)w * h > 384000) return -1;
    if (!w || !h) return 0;
    int cx = clamp(x0), cy = clamp(y0), phase = clamp(t);
    for (unsigned y = 0; y < h; ++y) {
        int a = square(clamp(y)-cy), b = square(clamp(y)-175);
        unsigned x = 0;
        v128_t lanes = wasm_i32x4_make(0,1,2,3);
        for (; x+4 <= w; x+=4) {
            v128_t u = lesser(lanes, splat(1023));
            lanes = add(lanes, splat(4));
            v128_t dx = sub(u, splat(cx)), sx = sub(u, splat(260));
            v128_t i = shr(add(mul(dx,dx), splat(a)), 9);
            v128_t j = shr(mul(shr(add(mul(sx,sx), splat(b)), 8), splat(2731)), 13);
            v128_t l = rings(add(i, splat(phase))), r = rings(sub(j, splat(phase)));
            v128_t glow = lesser(splat(8), add(add(l,l), r));
            wasm_v128_store(dst, add(splat(-15987445), mul(glow, splat(859671))));
            dst += 4;
        }
        for (; x < w; ++x) {
            int l = ring((square(clamp(x)-cx)+a)/512 + phase);
            int r = ring((square(clamp(x)-260)+b)/768 + 1024-phase);
            int glow = l+l+r;
            *dst++ = 4278979851u + (glow < 8 ? glow : 8)*859671u;
        }
    }
    return 0;
}
