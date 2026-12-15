// Compile the same in-place data layout as Slop. A row is one, two or three words.
#include <wasm_simd128.h>

typedef int i32;
typedef long long i64;
typedef unsigned size;
#define min(a,b) ((a)<(b)?(a):(b))
#define max(a,b) ((a)>(b)?(a):(b))

static inline i32 channel(i32 x) { return min(255,max(0,x)); }
static inline i32 luma(i32 a, i32 b, i32 c) {
    return (77*channel(a)+150*channel(b)+29*channel(c)+128)>>8;
}
#define MEDIAN(a,b,c) max(min(a,b),min(max(a,b),c))
#define CHOOSE(a,b,c) (((a)&(c))|((b)&~(c)))

#ifdef __cplusplus
extern "C" {
#endif

#ifdef EXPLICIT
#define SPLAT(x) wasm_i32x4_splat(x)
static inline v128_t limit(v128_t x, int hi) {
    return wasm_i32x4_min(wasm_i32x4_max(x,SPLAT(0)),SPLAT(hi));
}
static inline v128_t pixel(v128_t a, v128_t b, v128_t c) {
    v128_t r = wasm_i32x4_mul(limit(a,255),SPLAT(77));
    v128_t g = wasm_i32x4_mul(limit(b,255),SPLAT(150));
    v128_t h = wasm_i32x4_mul(limit(c,255),SPLAT(29));
    return wasm_i32x4_shr(wasm_i32x4_add(wasm_i32x4_add(r,g),wasm_i32x4_add(h,SPLAT(128))),8);
}
#define LO(a,b) wasm_v128_bitselect(a,b,wasm_i64x2_lt(a,b))
#define HI(a,b) wasm_v128_bitselect(a,b,wasm_i64x2_gt(a,b))
#define LOAD4(x) wasm_i32x4_make((x)[0],(x)[3],(x)[6],(x)[9])
#define LOAD2(x) wasm_i64x2_make((x)[0],(x)[3])
#define PREFIX(lanes,load,expr) \
    for (; i+lanes<=n; i+=lanes) { \
        const T *x = p+3*i; \
        v128_t a=load(x), b=load(x+1), c=load(x+2); \
        wasm_v128_store(p+i,(expr)); \
    }
#else
#define PREFIX(lanes,load,expr)
#endif

void clip(i32 *p, size n) {
    size i=0;
#ifdef EXPLICIT
    for (; i+4<=n; i+=4) wasm_v128_store(p+i,limit(wasm_v128_load(p+i),100));
#endif
    for (; i<n; ++i) p[i]=min(100,max(p[i],0));
}
void lower(i32 *p, size n) {
    size i=0;
#ifdef EXPLICIT
    for (; i+4<=n; i+=4) {
        v128_t x=wasm_v128_load(p+2*i), y=wasm_v128_load(p+2*i+4);
        wasm_v128_store(p+i,wasm_i32x4_min(wasm_i32x4_shuffle(x,y,0,2,4,6),wasm_i32x4_shuffle(x,y,1,3,5,7)));
    }
#endif
    for (; i<n; ++i) p[i]=min(p[i*2],p[i*2+1]);
}
#define THREE(word,name,expr,lanes,load,vec) \
void name(word *p, size n) { \
    typedef word T; \
    size i=0; \
    PREFIX(lanes,load,vec) \
    for (; i<n; ++i) { \
        T a=p[i*3], b=p[i*3+1], c=p[i*3+2]; \
        p[i]=(expr); \
    } \
}
THREE(i32,middle,MEDIAN(a,b,c),4,LOAD4,
      wasm_i32x4_max(wasm_i32x4_min(a,b),wasm_i32x4_min(wasm_i32x4_max(a,b),c)))
THREE(i32,ascending,a<=b && b<=c,4,LOAD4,
      wasm_v128_and(SPLAT(1),wasm_v128_and(wasm_i32x4_le(a,b),wasm_i32x4_le(b,c))))
THREE(i32,choose,CHOOSE(a,b,c),4,LOAD4,wasm_v128_bitselect(a,b,c))
THREE(i32,intensity,luma(a,b,c),4,LOAD4,pixel(a,b,c))
THREE(i64,median64,MEDIAN(a,b,c),2,LOAD2,HI(LO(a,b),LO(HI(a,b),c)))
THREE(i64,choose64,CHOOSE(a,b,c),2,LOAD2,wasm_v128_bitselect(a,b,c))

#ifdef __cplusplus
}
#endif
