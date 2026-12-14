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
    return wasm_u16x8_sub_sat(splat(4), lesser(p, sub(splat(32), p)));
}

static inline void rows(unsigned *dst, unsigned w, unsigned start, unsigned stop,
                        int cx, int cy, int phase, const unsigned *cache) {
    for (unsigned y = start; y < stop; ++y) {
        int a = square(clamp(y)-cy) + (phase << 9), b = square(clamp(y)-175);
        unsigned x = 0;
        v128_t lanes = wasm_i32x4_make(0,1,2,3);
        for (; x+4 <= w; x+=4) {
            v128_t left, right;
            if (cache) {
                left = wasm_v128_load(cache+x);
                right = wasm_v128_load(cache+w+x);
            } else {
                v128_t u = lesser(lanes, splat(1023));
                lanes = add(lanes, splat(4));
                v128_t dx = sub(u, splat(cx)), sx = sub(u, splat(260));
                left = mul(dx,dx);
                right = mul(sx,sx);
            }
            v128_t i = shr(add(left, splat(a)), 9);
            v128_t j = shr(mul(shr(add(right, splat(b)), 8), splat(2731)), 13);
            v128_t l = rings(i), r = rings(sub(j, splat(phase)));
            v128_t glow = lesser(splat(8), add(add(l,l), r));
            wasm_v128_store(dst, add(splat(-15987445), mul(glow, splat(859671))));
            dst += 4;
        }
        for (; x < w; ++x) {
            int l = ring((square(clamp(x)-cx)+a)/512);
            int r = ring((square(clamp(x)-260)+b)/768 + 1024-phase);
            int glow = l+l+r;
            *dst++ = 4278979851u + (glow < 8 ? glow : 8)*859671u;
        }
    }
}

#ifdef __cplusplus
extern "C"
#endif
int frame(unsigned *dst, unsigned w, unsigned h, long long x0, long long y0, long long t) {
    if ((unsigned long long)w * h > 384000) return -1;
    if (!w || !h) return 0;
    int cx = clamp(x0), cy = clamp(y0), phase = clamp(t);
    unsigned stop = 0;
    if (w >= 4 && w <= 2048 && h >= 8) {
        stop = h-2;
        unsigned *cache = dst+w*stop;
        v128_t lanes = wasm_i32x4_make(0,1,2,3);
        for (unsigned x = 0; x+4 <= w; x+=4) {
            v128_t u = lesser(lanes, splat(1023));
            lanes = add(lanes, splat(4));
            v128_t dx = sub(u, splat(cx)), sx = sub(u, splat(260));
            wasm_v128_store(cache+x, mul(dx,dx));
            wasm_v128_store(cache+w+x, mul(sx,sx));
        }
        rows(dst, w, 0, stop, cx, cy, phase, cache);
    }
    rows(dst+w*stop, w, stop, h, cx, cy, phase, 0);
    return 0;
}
