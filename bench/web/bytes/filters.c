// All methods use the same interleaved input and in-place output as Slop.
#include <wasm_simd128.h>
typedef unsigned char byte;
typedef unsigned size;
#define MIN(a,b) ((a)<(b)?(a):(b))
#define MAX(a,b) ((a)>(b)?(a):(b))

#ifdef __cplusplus
extern "C" {
#endif

void clip(byte *p, size n) {
    size i=0;
#ifdef EXPLICIT
    for (; i+16<=n; i+=16)
        wasm_v128_store(p+i,wasm_u8x16_min(wasm_v128_load(p+i),wasm_i8x16_splat(100)));
#endif
    for (; i<n; ++i) p[i]=MIN(p[i],100);
}

void lower(byte *p, size n) {
    size i=0;
#ifdef EXPLICIT
    for (; i+16<=n; i+=16) {
        v128_t x=wasm_v128_load(p+2*i), y=wasm_v128_load(p+2*i+16);
        v128_t a=wasm_i8x16_shuffle(x,y,0,2,4,6,8,10,12,14,16,18,20,22,24,26,28,30);
        v128_t b=wasm_i8x16_shuffle(x,y,1,3,5,7,9,11,13,15,17,19,21,23,25,27,29,31);
        wasm_v128_store(p+i,wasm_u8x16_min(a,b));
    }
#endif
    for (; i<n; ++i) p[i]=MIN(p[2*i],p[2*i+1]);
}

#ifdef EXPLICIT
static inline v128_t weighted(v128_t r, v128_t g, v128_t b) {
    v128_t rg=wasm_i16x8_add(wasm_i16x8_mul(r,wasm_i16x8_splat(77)),
                             wasm_i16x8_mul(g,wasm_i16x8_splat(150)));
    v128_t bias=wasm_i16x8_add(wasm_i16x8_mul(b,wasm_i16x8_splat(29)),wasm_i16x8_splat(128));
    return wasm_i16x8_add(rg,bias);
}
static inline v128_t gray(v128_t r, v128_t g, v128_t b) {
    v128_t low=weighted(wasm_u16x8_extend_low_u8x16(r),wasm_u16x8_extend_low_u8x16(g),
                        wasm_u16x8_extend_low_u8x16(b));
    v128_t high=weighted(wasm_u16x8_extend_high_u8x16(r),wasm_u16x8_extend_high_u8x16(g),
                         wasm_u16x8_extend_high_u8x16(b));
    return wasm_i8x16_shuffle(low,high,1,3,5,7,9,11,13,15,17,19,21,23,25,27,29,31);
}
#define PREFIX(expr) \
    for (; i+16<=n; i+=16) { \
        v128_t x=wasm_v128_load(p+3*i), y=wasm_v128_load(p+3*i+16), z=wasm_v128_load(p+3*i+32); \
        v128_t a=wasm_i8x16_shuffle(x,y,0,3,6,9,12,15,18,21,24,27,30,0,0,0,0,0); \
        v128_t b=wasm_i8x16_shuffle(x,y,1,4,7,10,13,16,19,22,25,28,31,0,0,0,0,0); \
        v128_t c=wasm_i8x16_shuffle(x,y,2,5,8,11,14,17,20,23,26,29,0,0,0,0,0,0); \
        a=wasm_i8x16_shuffle(a,z,0,1,2,3,4,5,6,7,8,9,10,17,20,23,26,29); \
        b=wasm_i8x16_shuffle(b,z,0,1,2,3,4,5,6,7,8,9,10,18,21,24,27,30); \
        c=wasm_i8x16_shuffle(c,z,0,1,2,3,4,5,6,7,8,9,16,19,22,25,28,31); \
        wasm_v128_store(p+i,(expr)); \
    }
#else
#define PREFIX(expr)
#endif
#define THREE(name,scalar,vector) \
void name(byte *p, size n) { \
    size i=0; \
    PREFIX(vector) \
    for (; i<n; ++i) { \
        byte a=p[3*i], b=p[3*i+1], c=p[3*i+2]; \
        p[i]=(scalar); \
    } \
}

THREE(middle, MAX(MIN(a,b),MIN(MAX(a,b),c)),
      wasm_u8x16_max(wasm_u8x16_min(a,b),wasm_u8x16_min(wasm_u8x16_max(a,b),c)))
THREE(ascending, a<=b && b<=c,
      wasm_v128_and(wasm_v128_and(wasm_u8x16_le(a,b),wasm_u8x16_le(b,c)),wasm_i8x16_splat(1)))
THREE(choose, (a&c)|(b&~c), wasm_v128_bitselect(a,b,c))
THREE(intensity, (77*a+150*b+29*c+128)>>8, gray(a,b,c))
#ifdef __cplusplus
}
#endif
