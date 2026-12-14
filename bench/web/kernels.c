#ifdef __cplusplus
extern "C" {
#endif
typedef long long word;
static word lesser(word a, word b) { return a < b ? a : b; }
static word greater(word a, word b) { return a > b ? a : b; }
word clamp(word x) { return lesser(greater(x, 0), 100); }
word median(word a, word b, word c) {
    return greater(lesser(a,b), lesser(greater(a,b), c));
}
word between(word a, word b, word c) { return a <= b && b <= c; }
word quotient(word x) { return x / 7; }
word remainder(word x) { return x % 32; }
#ifdef __cplusplus
}
#endif

#ifdef __cplusplus
extern "C" {
#endif
word mask(word a, word b, word m) { return (a & m) | (b & ~m); }
static word limit(word x) { return lesser(greater(x, 0), 1023); }
static word wave(word x, word y, word d, word t) {
    word p = ((x*x + y*y)/d + t) % 32;
    return greater(0, 4-lesser(p,32-p));
}
word ripples(word x, word y, word cx, word cy, word t) {
    word u = limit(x), v = limit(y), phase = limit(t);
    word i = wave(u-limit(cx), v-limit(cy), 512, phase);
    word j = wave(u-260, v-175, 768, 1024-phase);
    return 4278979851LL + lesser(8,2*i+j)*859671;
}
#ifdef __cplusplus
}
#endif
