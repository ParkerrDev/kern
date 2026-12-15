/* Shared bounded byte scans for the two freestanding JSON helpers. */
#define JSON_API static __attribute__((unused))
#include "json.c"
typedef i64 Word __attribute__((aligned(1), may_alias));

static inline const u8 *spaces(const u8 *p, const u8 *end, int lines) {
    while (p < end && (*p == ' ' || *p == '\t' || *p == '\r' || (*p == '\n' && !lines))) p++;
    return p;
}

/* Return the first special byte. A high bit takes the validated UTF-8
   path. A borrow in a zero-byte test can only affect a later byte. */
static inline const u8 *plain(const u8 *p, const u8 *end) {
#if defined(__x86_64__)
    typedef signed char Vec __attribute__((vector_size(16), aligned(1), may_alias));
    while (end - p >= 16) {
        Vec v = *(const Vec *)p;
        Vec stop = (v < 32) | (v == 34) | (v == 92);
#ifdef JSON_REQUOTE
        stop |= v == 127;
#endif
        unsigned mask = __builtin_ia32_pmovmskb128(stop);
        if (mask) return p + __builtin_ctz(mask);
        p += 16;
    }
#else
    const u64 one = 0x0101010101010101ul;
    while (end - p >= 8) {
        u64 v;
        __builtin_memcpy(&v, p, 8);
        u64 mask = ((v - 32 * one) | v | ((v ^ (34 * one)) - one) | ((v ^ (92 * one)) - one)) & (128 * one);
#ifdef JSON_REQUOTE
        mask |= ((v ^ (127 * one)) - one) & (128 * one);
#endif
        if (mask) return p + __builtin_ctzl(mask) / 8;
        p += 8;
    }
#endif
    while (p < end && (u32)(*p - 32) < 95 && *p != '"' && *p != '\\') p++;
    return p;
}
