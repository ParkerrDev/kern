/* Re-encode a checked JSON value or a batch of JSON Lines. Keep decimal
   spelling, emit UTF-8, and retain first key order with last values.
   Scratch is explicit. Each nested object borrows only the unused tail. */
#define JSON_REQUOTE
#include "json_scan.h"

typedef struct {
    const u8 *end;
    u8 *out;
    u64 pos, cap;
    Word *work;
    i64 limit, err;
    int lines, sort;
} Compact;

static inline int full(Compact *w) {
    w->err = E_NOSPC;
    return 0;
}

static inline int byte(Compact *w, u8 c) {
    if (w->pos == w->cap) return full(w);
    w->out[w->pos++] = c;
    return 1;
}

static inline int copy(Compact *w, const u8 *src, u64 len) {
    if (len > w->cap - w->pos) return full(w);
    u8 *dst = w->out + w->pos;
    w->pos += len;
    while (len >= 8) {
        __builtin_memcpy(dst, src, 8);
        src += 8;
        dst += 8;
        len -= 8;
    }
    if (len & 4) {
        __builtin_memcpy(dst, src, 4);
        dst += 4;
        src += 4;
    }
    if (len & 2) {
        __builtin_memcpy(dst, src, 2);
        dst += 2;
        src += 2;
    }
    if (len & 1) *dst = *src;
    return 1;
}

static inline u8 short_escape(u8 c) {
    if (c == '"' || c == '\\') return c;
    if (c == 8) return 'b';
    if (c == 9) return 't';
    if (c == 10) return 'n';
    if (c == 12) return 'f';
    if (c == 13) return 'r';
    return 0;
}

static inline u8 hex_digit(u8 n) { return n < 10 ? 48 + n : 87 + n; }

/* Decode once into the destination, then expand escapes backwards.
   The write head cannot cross an unread byte. */
static __attribute__((noinline)) const u8 *escaped(Compact *w, const u8 *p) {
    St t;
    begin(&t, p, w->end - p, 0, 0, 0);
    if (!byte(w, '"')) return 0;
    u8 *base = w->out + w->pos;
    u64 n, room = w->cap - w->pos;
    if (string(&t, base, room, &n, 0)) {
        w->err = t.err;
        return 0;
    }
    u64 bytes = n;
    for (u64 i = 0; i < n; i++) {
        u8 c = base[i];
        if (c < 32 || c == 127 || c == '"' || c == '\\') {
            unsigned extra = short_escape(c) ? 1 : 5;
            if (extra > room - bytes) {
                full(w);
                return 0;
            }
            bytes += extra;
        }
    }
    if (bytes == room) {
        full(w);
        return 0;
    }
    w->pos += bytes + 1;
    base[bytes] = '"';
    while (bytes > n) {
        u8 c = base[--n], e = short_escape(c);
        if (e) {
            base[--bytes] = e;
            base[--bytes] = '\\';
        } else if (c < 32 || c == 127) {
            base[--bytes] = hex_digit(c & 15);
            base[--bytes] = hex_digit(c >> 4);
            base[--bytes] = '0';
            base[--bytes] = '0';
            base[--bytes] = 'u';
            base[--bytes] = '\\';
        } else base[--bytes] = c;
    }
    return p + t.i;
}

static inline __attribute__((always_inline)) const u8 *quoted(Compact *w, const u8 *p) {
    const u8 *q = plain(p + 1, w->end);
    if (q == w->end || *q != '"') return escaped(w, p);
    return copy(w, p, q + 1 - p) ? q + 1 : 0;
}

static __attribute__((noinline)) const u8 *other_scalar(Compact *w, const u8 *p) {
    St t;
    begin(&t, p, w->end - p, 0, 0, 0);
    if (skip(&t, 0)) {
        w->err = t.err;
        return 0;
    }
    return copy(w, p, t.i) ? p + t.i : 0;
}

static inline u64 tag(const u8 *p, u64 n) {
    return ((u64)p[1] * 257 + p[n - 2] + n * 65537) * 11400714819323198485ul;
}

static inline int matches(Compact *w, i64 j, u64 key, u64 n) {
    u64 prev = w->work[j];
    if ((u64)w->work[j + 1] - prev != n + 1) return 0;
    for (u64 i = 0; i < n; i++)
        if (w->out[key + i] != w->out[prev + i]) return 0;
    return 1;
}

static __attribute__((noinline)) i64 lookup_small(Compact *w, i64 first, i64 next, u64 key, u64 n) {
    for (i64 j = first; j < next; j += 2)
        if (matches(w, j, key, n)) return j;
    return next;
}

static inline u64 key_hash(const u8 *p, u64 n) {
    u64 h = n;
    for (u64 i = 1; i + 1 < n; i++)
        h = (h ^ p[i]) * 11400714819323198485ul;
    return h ^ (h >> 32);
}

/* Allocate an open-addressed index at the high end after sixteen keys.
   Rebuild on doubling. Slots refer to low-end offset pairs, so replacing
   a value does not invalidate the index. */
static __attribute__((noinline)) i64 lookup_wide(Compact *w, i64 first, i64 next, i64 top, u64 key, u64 n) {
    i64 size = top - w->limit;
    if (next - first >= size) {
        size = (next - first) * 2;
        if (size > top - next - 2) {
            full(w);
            return -1;
        }
        w->limit = top - size;
        Word *table = w->work + w->limit;
        for (i64 i = 0; i < size; i++)
            table[i] = -1;
        for (i64 j = first; j < next; j += 2) {
            u64 off = w->work[j], width = w->work[j + 1] - off - 1;
            u64 k = key_hash(w->out + off, width) & (size - 1);
            while (table[k] != -1)
                k = (k + 1) & (size - 1);
            table[k] = j;
        }
    }
    Word *table = w->work + w->limit;
    u64 k = key_hash(w->out + key, n) & (size - 1);
    while (table[k] != -1) {
        if (matches(w, table[k], key, n)) return table[k];
        k = (k + 1) & (size - 1);
    }
    table[k] = next;
    return next;
}

static void reverse(u8 *lo, u8 *hi) {
    while (lo < hi) {
        u8 c = *lo;
        *lo++ = *--hi;
        *hi = c;
    }
}

/* Replace [old][other fields][,key:][value] with [value][other fields].
   First close the two gaps, then rotate the two adjacent byte ranges. */
static __attribute__((noinline)) void replace(Compact *w, i64 found, i64 next, u64 key, u64 value) {
    u64 at = w->work[found + 1], after = found + 2 == next ? key - 1 : (u64)w->work[found + 2] - 1;
    u64 move = key - 1 - after, len = w->pos - value;
    u8 *out = w->out;
    for (u64 i = 0; i < move; i++)
        out[at + i] = out[after + i];
    for (u64 i = 0; i < len; i++)
        out[at + move + i] = out[value + i];
    w->pos = at + move + len;
    if (move) {
        reverse(out + at, out + at + move);
        reverse(out + at + move, out + w->pos);
        reverse(out + at, out + w->pos);
        i64 diff = (i64)(at + len) - (i64)after;
        for (i64 j = found + 2; j < next; j++)
            w->work[j] += diff;
    }
}

/* Keys have already been re-encoded. Only JSON punctuation, short escapes
   and controls of the form "\u00xx" remain escaped. UTF-8 byte order is
   scalar order when the strings have been validated. */
static inline int key_byte(const u8 *s, u64 *i) {
    u8 c = s[(*i)++];
    if (c == '"') return -1;
    if (c != '\\') return c;
    c = s[(*i)++];
    if (c == 'b') return 8;
    if (c == 't') return 9;
    if (c == 'n') return 10;
    if (c == 'f') return 12;
    if (c == 'r') return 13;
    if (c != 'u') return c;
    *i += 4;
    u8 a = s[*i - 2], b = s[*i - 1];
    return (a - '0') * 16 + (b <= '9' ? b - '0' : b - 'a' + 10);
}

static int before(const Compact *w, i64 left, i64 right) {
    u64 a = w->work[left] + 1, b = w->work[right] + 1;
    while (a < w->pos && b < w->pos) {
        if (w->out[a] != '\\' && w->out[b] != '\\' && w->out[a] != '"' && w->out[b] != '"' &&
            w->out[a] != w->out[b])
            return w->out[a] < w->out[b];
        int x = key_byte(w->out, &a), y = key_byte(w->out, &b);
        if (x != y || x < 0) return x < y;
    }
    return 0;
}

/* Sort indices so even large values move once. Nested objects have
   released their workspace. This object's hash table is no longer live. */
static __attribute__((noinline)) int sorted(Compact *w, i64 first, i64 next) {
    i64 n = (next - first) / 2;
    if (n < 2) return 1;
    if (w->limit - next < 2 * n) return full(w);
    Word *order = w->work + next, *tmp = order + n;
    for (i64 i = 0; i < n; i++)
        order[i] = first + i * 2;
    if (n <= 16) {
        for (i64 i = 1; i < n; i++) {
            i64 j = i, x = order[i];
            while (j && before(w, x, order[j - 1])) {
                order[j] = order[j - 1];
                j--;
            }
            order[j] = x;
        }
    } else {
        for (i64 step = 1; step < n; step *= 2) {
            for (i64 base = 0; base < n; base += 2 * step) {
                i64 mid = base + step < n ? base + step : n, hi = base + 2 * step < n ? base + 2 * step : n;
                i64 l = base, r = mid;
                for (i64 k = base; k < hi; k++)
                    tmp[k] =
                        (r == hi || (l < mid && before(w, order[l], order[r]))) ? order[l++] : order[r++];
            }
            Word *swap = order;
            order = tmp;
            tmp = swap;
        }
    }
    u64 start = w->work[first], end = w->pos, len = end - start;
    if ((len + 7) / 8 > (u64)(w->limit - next - 2 * n)) return full(w);
    u8 *src = (u8 *)(w->work + next + 2 * n);
    Compact temp = {0, src, 0, len, 0, 0, E_INVAL, 0, 0};
    if (!copy(&temp, w->out + start, len)) return full(w);
    w->pos = start;
    for (i64 i = 0; i < n; i++) {
        i64 j = order[i];
        u64 lo = w->work[j], hi = j + 2 == next ? end : (u64)w->work[j + 2] - 1;
        if (i && !byte(w, ',')) return 0;
        if (!copy(w, src + (lo - start), hi - lo)) return 0;
    }
    return 1;
}

static const u8 *compound(Compact *w, const u8 *p, u32 depth, i64 first);

static inline __attribute__((always_inline)) const u8 *value(Compact *w, const u8 *p, u32 depth, i64 first) {
    if (p == w->end) return 0;
    if (*p == '"') return quoted(w, p);
    if (*p == '{' || *p == '[') return compound(w, p, depth, first);
    if ((u32)(*p - '0') < 10) {
        const u8 *q = p + 1;
        if (*p != '0')
            while (q < w->end && digit(*q))
                q++;
        if (q - p <= 19 && (q == w->end || (*q != '.' && (*q | 32) != 'e'))) return copy(w, p, q - p) ? q : 0;
    }
    if (*p == '\n') return 0;
    return other_scalar(w, p);
}

static const u8 *compound(Compact *w, const u8 *p, u32 depth, i64 first) {
    if (depth == DEPTH || !byte(w, *p)) return 0;
    int object = *p == '{';
    u8 close = object ? '}' : ']';
    const u8 *end = w->end;
    i64 next = first, top = w->limit;
    u64 seen = 0;
    p = spaces(p + 1, end, w->lines);
    if (p < end && *p == close) return byte(w, close) ? p + 1 : 0;
    for (;;) {
        u64 key = w->pos;
        i64 found = next;
        if (object) {
            if (p == end || *p != '"') return 0;
            p = quoted(w, p);
            if (!p) return 0;
            u64 n = w->pos - key;
            if (next - first >= 32) {
                found = lookup_wide(w, first, next, top, key, n);
                if (found < 0) return 0;
            } else {
                u64 bit = 1ul << (tag(w->out + key, n) >> 58);
                if (seen & bit) found = lookup_small(w, first, next, key, n);
                seen |= bit;
            }
            if (found == next && w->limit - next < 2) {
                full(w);
                return 0;
            }
            p = spaces(p, end, w->lines);
            if (p == end || *p != ':' || !byte(w, ':')) return 0;
            p = spaces(p + 1, end, w->lines);
        }
        u64 start = w->pos;
        p = value(w, p, depth + 1, next);
        if (!p) return 0;
        if (object) {
            if (found != next) replace(w, found, next, key, start);
            else {
                w->work[next++] = key;
                w->work[next++] = start;
            }
        }
        p = spaces(p, end, w->lines);
        if (p == end) return 0;
        if (*p == close) {
            w->limit = top;
            if (object && w->sort && !sorted(w, first, next)) return 0;
            return byte(w, close) ? p + 1 : 0;
        }
        if (*p != ',' || !byte(w, ',')) return 0;
        p = spaces(p + 1, end, w->lines);
    }
}

i64 kn_json_compact(const i64 *a) {
    int lines = a[0] & 1;
    i64 n = a[1], start = a[2], cap = a[3], src = a[4], words = a[5], work = a[6];
    i64 at = a[7], room = a[8], out = a[9];
    if (!slice_ok(src, cap, start, n) || !slice_ok(out, room, at, 0) || !work || words < 0) return -E_INVAL;
    const u8 *p = (const u8 *)src + start;
    Compact w = {p + n, (u8 *)out, at, room, (Word *)work, words, E_INVAL, lines, a[0] & 2};
    if (lines && !n) return at;
    for (;;) {
        p = value(&w, spaces(p, w.end, lines), 0, 0);
        if (!p) return -w.err;
        p = spaces(p, w.end, lines);
        if (!lines) return p == w.end ? (i64)w.pos : -E_INVAL;
        if (!byte(&w, '\n')) return -w.err;
        if (p == w.end) return w.pos;
        if (*p != '\n') return -E_INVAL;
        if (++p == w.end) return w.pos;
    }
}
