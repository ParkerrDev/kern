typedef long long word;
static word values[64], total;
static unsigned cursor;

#ifdef __cplusplus
extern "C" {
#endif

word push(word x) {
    if (x < 0 || x > 65535) return -1;
    total = total - values[cursor] + x;
    values[cursor] = x;
    cursor = (cursor + 1) % 64;
    return total;
}

word recent(word age) {
    if (age < 0 || age >= 64) return -1;
    return values[(cursor + 63 - (unsigned)age) % 64];
}

word reset(void) {
    __builtin_memset(values, 0, sizeof values);
    cursor = 0;
    total = 0;
    return 0;
}

#ifdef __cplusplus
}
#endif
