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

static inline v128_t cached(const unsigned *p, v128_t offset) {
    v128_t pair = add(wasm_v128_load(p), offset);
    v128_t index = wasm_v128_and(shr(pair,9), splat(0x1f001f));
    v128_t table = wasm_i8x16_make(0,1,2,3,4,3,2,1,0,0,0,0,0,0,0,0);
    v128_t sum = wasm_i32x4_dot_i16x8(wasm_i8x16_swizzle(table,index), splat(65538));
    return add(splat(-15987445), mul(lesser(splat(8), sum), splat(859671)));
}

static inline void rows(unsigned *dst, unsigned w, unsigned start, unsigned stop,
                        int cx, int cy, int phase, const unsigned *cache) {
    const unsigned prefix = w < 1024 ? w : 1024;
    for (unsigned y = start; y < stop; ++y) {
        int a = square(clamp(y)-cy) + (phase << 9), b = square(clamp(y)-175);
        int row = b + (b/768)*256 + 256 - (phase << 10);
        unsigned offset = ((unsigned)a & 16383) | ((unsigned)row << 15);
        unsigned x = 0;
        v128_t lanes = wasm_i32x4_make(0,1,2,3);
        v128_t color = splat(0);
        if (cache) {
            v128_t shift = splat((int)offset);
            for (; x+16 <= prefix; x+=16) {
                wasm_v128_store(dst, cached(cache+x, shift));
                wasm_v128_store(dst+4, cached(cache+x+4, shift));
                wasm_v128_store(dst+8, cached(cache+x+8, shift));
                color = cached(cache+x+12, shift);
                wasm_v128_store(dst+12, color);
                dst += 16;
            }
            for (; x+4 <= prefix; x+=4) {
                color = cached(cache+x, shift);
                wasm_v128_store(dst, color);
                dst += 4;
            }
        } else {
            for (; x+4 <= prefix; x+=4) {
                v128_t u = lanes;
                lanes = add(lanes, splat(4));
                v128_t dx = sub(u, splat(cx)), sx = sub(u, splat(260));
                v128_t i = shr(add(mul(dx,dx), splat(a)), 9);
                v128_t k = shr(add(mul(sx,sx), splat(b)), 8);
                v128_t j = sub(shr(mul(k,splat(2731)),13), splat(phase));
                v128_t l = rings(i), r = rings(j);
                v128_t glow = lesser(splat(8), add(add(l,l),r));
                color = add(splat(-15987445), mul(glow, splat(859671)));
                wasm_v128_store(dst, color);
                dst += 4;
            }
        }
        if (w > 1024) {
            v128_t repeat = splat(wasm_i32x4_extract_lane(color, 3));
            for (; x+16 <= w; x+=16) {
                wasm_v128_store(dst, repeat);
                wasm_v128_store(dst+4, repeat);
                wasm_v128_store(dst+8, repeat);
                wasm_v128_store(dst+12, repeat);
                dst += 16;
            }
            for (; x+4 <= w; x+=4) {
                wasm_v128_store(dst, repeat);
                dst += 4;
            }
            for (; x < w; ++x) *dst++ = (unsigned)wasm_i32x4_extract_lane(color, 3);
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
    if (w >= 4 && h >= 8) {
        unsigned *cache = dst+w*(h-1);
        v128_t lanes = wasm_i32x4_make(0,1,2,3);
        for (unsigned x = 0; x+4 <= w && x < 1024; x+=4) {
            v128_t u = lanes;
            lanes = add(lanes, splat(4));
            v128_t dx = sub(u, splat(cx)), sx = sub(u, splat(260));
            v128_t low = wasm_v128_and(add(mul(dx,dx),splat(2048)),splat(16383));
            v128_t value = mul(sx,sx);
            v128_t q = shr(mul(shr(value,8),splat(2731)),13);
            v128_t high = add(add(value,wasm_i32x4_shl(q,8)),splat(4096));
            wasm_v128_store(cache+x, wasm_v128_or(low,wasm_i32x4_shl(high,15)));
        }
        rows(dst, w, 0, h, cx, cy, phase, cache);
    } else {
        rows(dst, w, 0, h, cx, cy, phase, 0);
    }
    return 0;
}
