/* Runtime field selection. Reuse the record decoder for escaped strings,
   UTF-8, decimals and large numbers. The common case retains input offsets
   and never builds a value tree. No allocation or caller-supplied pointers. */
#define JSON_API static __attribute__((unused))
#include "json.c"

enum { PATHS = 16, PARTS = 16 };
typedef i64 Word __attribute__((aligned(1), may_alias));
typedef struct {
    const u8 *key;
    u32 len;
    u32 last;
} Part;

typedef struct {
    const u8 *source, *end;
    Word *slots;
    i64 error;
    int lines;
    u8 escaped[KEY];
    Part part[PARTS][PATHS];
} Scan;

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
        if (mask) return p + __builtin_ctzl(mask) / 8;
        p += 8;
    }
#endif
    while (p < end && (u32)(*p - 32) < 96 && *p != '"' && *p != '\\') p++;
    return p;
}

static __attribute__((noinline)) const u8 *slow_string(Scan *s, const u8 *p, u64 *len) {
    St t;
    begin(&t, p, s->end - p, 0, 0, 0);
    u64 size;
    if (string(&t, len ? s->escaped : 0, KEY, &size, 1)) {
        s->error = t.err;
        return 0;
    }
    if (len) *len = size;
    return p + t.i;
}

static __attribute__((noinline)) const u8 *other(Scan *s, const u8 *p) {
    St t;
    begin(&t, p, s->end - p, 0, 0, 0);
    if (skip(&t, 0)) {
        s->error = t.err;
        return 0;
    }
    return p + t.i;
}

/* p points to one scalar. Reject invalid punctuation before calling the
   slow scalar path, which must never restart with a container. */
static inline __attribute__((always_inline)) const u8 *scalar(Scan *s, const u8 *p, const u8 *end) {
    if (*p == '"') {
        const u8 *q = plain(p + 1, end);
        if (q < end && *q == '"') return q + 1;
        return slow_string(s, p, 0);
    }
    if ((u32)(*p - '1') < 9) {
        const u8 *q = p + 1;
        while (q < end && digit(*q)) q++;
        if (q - p <= 19 && (q == end || (*q != '.' && (*q | 32) != 'e'))) return q;
    }
    if (*p == '\n') return 0;
    return other(s, p);
}

static inline int equal(const u8 *a, const u8 *b, u32 len) {
    for (u32 i = 0; i < len; i++)
        if (a[i] != b[i]) return 0;
    return 1;
}

/* active contains exactly those paths whose parents matched. Clear all
   descendants of a repeated key, including when its new value is null. */
static const u8 *container(Scan *s, const u8 *p, u32 depth, u32 active) {
    if (depth == DEPTH) return 0;
    const u8 *end = s->end;
    int object = *p == '{';
    u8 close = object ? '}' : ']';
    p = spaces(p + 1, end, s->lines);
    if (p < end && *p == close) return p + 1;
    for (;;) {
        u32 children = 0, capture = 0;
        if (object) {
            if (p == end || *p != '"') return 0;
            const u8 *key = p + 1, *q = plain(key, end);
            u64 len = q - key;
            if (q < end && *q == '"')
                p = q + 1;
            else {
                p = slow_string(s, p, active ? &len : 0);
                if (!p) return 0;
                key = s->escaped;
            }
            for (u32 mask = active; mask; mask &= mask - 1) {
                unsigned i = __builtin_ctz(mask);
                const Part *part = &s->part[depth][i];
                if (part->len == len && equal(part->key, key, part->len)) {
                    s->slots[2 * i] = s->slots[2 * i + 1] = 0;
                    if (part->last)
                        capture |= 1u << i;
                    else
                        children |= 1u << i;
                }
            }
            p = spaces(p, end, s->lines);
            if (p == end || *p != ':') return 0;
            p = spaces(p + 1, end, s->lines);
        }
        if (p == end) return 0;
        const u8 *start = p;
        if (*p == '{' || *p == '[')
            p = container(s, p, depth + 1, children);
        else
            p = scalar(s, p, end);
        if (!p) return 0;
        for (; capture; capture &= capture - 1) {
            unsigned i = __builtin_ctz(capture);
            s->slots[2 * i] = start - s->source;
            s->slots[2 * i + 1] = p - start;
        }
        p = spaces(p, end, s->lines);
        if (p == end) return 0;
        if (*p == close) return p + 1;
        if (*p != ',') return 0;
        p = spaces(p + 1, end, s->lines);
    }
}

/* A dot alone selects the whole value. LF separates paths. Zero bytes
   of path text means validate only. Every key component is nonempty. */
static int paths(Scan *s, const u8 *p, const u8 *end, u32 *roots) {
    u32 n = 0;
    *roots = 0;
    while (p < end) {
        if (n == PATHS) return -E_INVAL;
        u32 depth = 0;
        if (*p == '.') {
            p++;
            if (p == end || *p == '\n') *roots |= 1u << n;
        }
        if (!(*roots & (1u << n)))
            for (;;) {
                const u8 *start = p;
                while (p < end && *p != '.' && *p != '\n') {
                    if (*p < 128) {
                        p++;
                        continue;
                    }
                    u32 bytes = utf8len(p, end - p);
                    if (!bytes) return -E_SEQ;
                    p += bytes;
                }
                if (p == start || p - start >= KEY || depth == PARTS) return -E_INVAL;
                int last = p == end || *p == '\n';
                s->part[depth++][n] = (Part){start, (u32)(p - start), last};
                if (last) break;
                p++;
            }
        n++;
        if (p < end && ++p == end) return -E_INVAL;
    }
    return n;
}

/* The last word is a compiler literal. A single json call returns the
   path count. jsonmap validates JSON Lines and returns the row count.
   Within each row, each path takes two slots, offset and byte length. */
i64 kn_json_spans(const i64 *args) {
    int lines = args[0] != 0;
    const i64 *top = args + 1;
    i64 dst = top[8], words = top[7], keys = top[6], kcap = top[5], size = top[4];
    i64 input = top[3], cap = top[2], start = top[1], n = top[0];
    if (!slice_ok(input, cap, start, n) || !slice_ok(keys, kcap, 0, size) || !dst || words < 0)
        return -E_INVAL;
    Scan s;
    s.slots = (Word *)dst;
    s.source = (const u8 *)input;
    const u8 *end = s.source + start + n;
    s.end = end;
    s.error = E_INVAL;
    s.lines = lines;
    u32 roots;
    int count = paths(&s, (const u8 *)keys, (const u8 *)keys + size, &roots);
    if (count < 0) return count;
    const u8 *p = s.source + start;
    u32 active = ((1u << count) - 1) & ~roots;
    i64 rows = 0;
    if (lines && !n) return 0;
    for (;;) {
        if (2 * count > words) return -E_NOSPC;
        for (int i = 0; i < 2 * count; i++) s.slots[i] = 0;
        p = spaces(p, end, lines);
        if (p == end) return -E_INVAL;
        const u8 *first = p;
        if (*p == '{' || *p == '[')
            p = container(&s, p, 0, active);
        else
            p = scalar(&s, p, end);
        if (!p) return -s.error;
        for (u32 mask = roots; mask; mask &= mask - 1) {
            unsigned i = __builtin_ctz(mask);
            s.slots[2 * i] = first - s.source;
            s.slots[2 * i + 1] = p - first;
        }
        p = spaces(p, end, lines);
        if (!lines) return p == end ? count : -E_INVAL;
        rows++;
        if (p == end) return rows;
        if (*p != '\n') return -E_INVAL;
        if (++p == end) return rows;
        s.slots += 2 * count;
        words -= 2 * count;
    }
}
