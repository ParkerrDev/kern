// Give Clang both the six overlapping loads and the three-load transpose.
// Use the arithmetic and scalar remainders from the original comparison.
#define EXPLICIT
#include "filters.c"

#define PERMUTE(a,b,i,j,k,l) wasm_i32x4_shuffle(a,b,i,j,k,l)
#ifdef TRANSPOSE
#define READ(x) \
    v128_t u = wasm_v128_load(x), v = wasm_v128_load((x)+4), w = wasm_v128_load((x)+8); \
    v128_t low = PERMUTE(u,v,1,2,4,5), high = PERMUTE(v,w,2,3,5,6); \
    v128_t a = PERMUTE(u,high,0,3,4,6); \
    v128_t b = PERMUTE(low,high,0,2,5,7); \
    v128_t c = PERMUTE(low,w,1,3,4,7)
#else
static inline v128_t column(const i32 *p) {
    return PERMUTE(wasm_v128_load(p),wasm_v128_load(p+6),0,3,4,7);
}
#define READ(x) v128_t a = column(x), b = column((x)+1), c = column((x)+2)
#endif

#define MAP(name,expr,vec) \
void triple_##name(i32 *p, size n) { \
    size i=0; \
    for (; i+4<=n; i+=4) { \
        const i32 *x = p+3*i; \
        READ(x); \
        wasm_v128_store(p+i,vec); \
    } \
    for (; i<n; ++i) { \
        i32 a=p[i*3], b=p[i*3+1], c=p[i*3+2]; \
        p[i]=(expr); \
    } \
}
MAP(middle,MEDIAN(a,b,c),
    wasm_i32x4_max(wasm_i32x4_min(a,b),wasm_i32x4_min(wasm_i32x4_max(a,b),c)))
MAP(ascending,a<=b && b<=c,
    wasm_v128_and(SPLAT(1),wasm_v128_and(wasm_i32x4_le(a,b),wasm_i32x4_le(b,c))))
MAP(choose,CHOOSE(a,b,c),wasm_v128_bitselect(a,b,c))
MAP(intensity,luma(a,b,c),pixel(a,b,c))
