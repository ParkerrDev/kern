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
    // Both ends stay inside the token, even when the two copies overlap.
    if (len >= 8) {
        for (u64 i = 0; i + 8 < len; i += 8)
            __builtin_memcpy(dst + i, src + i, 8);
        __builtin_memcpy(dst + len - 8, src + len - 8, 8);
    } else if (len >= 4) {
        __builtin_memcpy(dst, src, 4);
        __builtin_memcpy(dst + len - 4, src + len - 4, 4);
    } else if (len) {
        dst[0] = src[0];
        dst[len / 2] = src[len / 2];
        dst[len - 1] = src[len - 1];
    }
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

/* Task buffers are at most 512 MiB. Keep full source positions and
   pack the quoted key width with the exclusive end of its field. */
static inline u64 width_at(Compact *w, i64 j) { return (u32)w->work[j + 1]; }
static inline u64 end_at(Compact *w, i64 j) { return (u64)w->work[j + 1] >> 32; }

static inline int matches(Compact *w, i64 j, u64 key, u64 n) {
    u64 prev = w->work[j];
    if (width_at(w, j) != n) return 0;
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
            u64 off = w->work[j], width = width_at(w, j);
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

/* A small user workspace can still hold the index without holding a
   second copy of the object. Rotate one live range at a time in that case.
   To the left of each selected range, all remaining offsets increase by
   its length. To the right they stay unchanged. */
static __attribute__((noinline)) void gather_in_place(Compact *w, i64 first, i64 next, u64 dest) {
    u8 *out = w->out;
    for (i64 i = first; i < next; i += 2) {
        // Every field after the first owns its preceding comma.
        u64 lo = w->work[i] - (i != first), hi = end_at(w, i), len = hi - lo;
        if (dest != lo) {
            reverse(out + dest, out + lo);
            reverse(out + lo, out + hi);
            reverse(out + dest, out + hi);
            for (i64 j = i + 2; j < next; j += 2)
                if ((u64)w->work[j] < lo) {
                    w->work[j] += len;
                    w->work[j + 1] += (i64)(len << 32);
                }
        }
        dest += len;
    }
    w->pos = dest;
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

/* Sort indices so large values move only during the final gather. */
static Word *sort_keys(Compact *w, i64 first, i64 next, i64 n) {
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
    return order;
}

/* Duplicates only update the range at the original key index. Once the
   object closes, reclaim the hash table and gather the surviving fields. */
static __attribute__((noinline)) int gather(Compact *w, i64 first, i64 next, u64 start) {
    i64 n = (next - first) / 2;
    int sort = w->sort && n > 1;
    if (sort && w->limit - next < 2 * n) return full(w);
    Word *order = sort ? sort_keys(w, first, next, n) : 0;
    i64 base = next + (sort ? 2 * n : 0);
    u64 len = w->pos - start;
    if ((len + 7) / 8 > (u64)(w->limit - base)) {
        if (sort) return full(w);
        gather_in_place(w, first, next, start);
        return 1;
    }
    u8 *dst = (u8 *)(w->work + base);
    Compact tmp = {0, dst, 0, len, 0, 0, E_INVAL, 0, 0};
    for (i64 i = 0; i < n; i++) {
        i64 j = order ? order[i] : first + 2 * i;
        u64 lo = w->work[j];
        if (i && !byte(&tmp, ',')) return full(w);
        if (!copy(&tmp, w->out + lo, end_at(w, j) - lo)) return full(w);
    }
    w->pos = start;
    return copy(w, dst, tmp.pos);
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
    u64 seen = 0, body = w->pos;
    int repeated = 0;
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
            if (found == next) next += 2;
            else repeated = 1;
            w->work[found] = key;
            w->work[found + 1] = (i64)((w->pos << 32) | (start - key - 1));
        }
        p = spaces(p, end, w->lines);
        if (p == end) return 0;
        if (*p == close) {
            w->limit = top;
            if (object && (repeated || (w->sort && next - first > 2)) && !gather(w, first, next, body))
                return 0;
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
    if (!slice_ok(src, cap, start, n) || !slice_ok(out, room, at, 0) || room > 536870912 || !work ||
        words < 0)
        return -E_INVAL;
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
