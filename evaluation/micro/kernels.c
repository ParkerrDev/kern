// KERNMIC1, one request per process on little-endian Linux.
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

enum { CAP = 1048576, HEADER = 48, RANGE = 1, SYNTAX = 2, OVERFLOW = 3, SHAPE = 4 };
typedef unsigned char byte;
_Static_assert(__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__, "requires little endian");
static byte packet[HEADER + 2 * CAP + 1], reply[4 * CAP];
static _Alignas(16) byte left[CAP], right[CAP];
static size_t used;

static uint64_t load(const byte *p) {
    uint64_t x;
    memcpy(&x, p, sizeof x);
    return x;
}

static void emit(uint64_t value, size_t width) {
    memcpy(reply + used, &value, width);
    used += width;
}

static int decimal(const byte *s, size_t n) {
    if (n && s[n-1] != '\n') return SYNTAX;
    size_t p = 0;
    while (p < n) {
        bool negative = s[p] == '-';
        p += negative;
        size_t first = p;
        uint64_t value = 0;
        while (s[p] != '\n') {
            if (p - first == 19 || s[p] < '0' || s[p] > '9') return SYNTAX;
            value = value * 10 + (s[p++] - '0');
        }
        if (first == p) return SYNTAX;
        if (value > (uint64_t)INT64_MAX + negative) return OVERFLOW;
        emit(negative ? 0 - value : value, 8);
        ++p;
    }
    return 0;
}

static void radix(const byte *s, size_t n) {
    static uint64_t scratch[CAP / 8];
    const byte *src = s;
    size_t count = n / 8;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        size_t next[256] = {0};
        for (size_t i = 0; i < count; ++i) ++next[src[8*i + shift/8]];
        if (!count || next[src[shift/8]] == count) continue;
        size_t base = 0;
        for (size_t k = 0; k < 256; ++k) {
            size_t length = next[k];
            next[k] = base;
            base += length;
        }
        byte *out = src == reply ? (byte *)scratch : reply;
        for (size_t i = 0; i < count; ++i) {
            uint64_t row = load(src + 8*i);
            size_t index = next[(row >> shift) & 255]++;
            memcpy(out + index*8, &row, 8);
        }
        src = out;
    }
    if (src != reply) memcpy(reply, src, n);
    used = n;
}

// One table per process. Store presence separately from the packed record.
struct slot { uint32_t key, value; bool present; };
static struct slot table[CAP / 8];

static struct slot *bucket(uint32_t key, size_t mask) {
    size_t i = key & mask;
    while (table[i].present && table[i].key != key) i = (i+1) & mask;
    return table+i;
}

static void lookup(const byte *s, size_t n) {
    size_t capacity = 512;
    while (capacity < n/8) capacity *= 2;
    for (size_t i = 0; i < n; i += 16) {
        uint64_t row = load(s+i);
        *bucket((uint32_t)row, capacity-1) =
            (struct slot){ (uint32_t)row, (uint32_t)(row >> 32), true };
    }
    for (size_t i = 0; i < n; i += 16) {
        uint64_t queries = load(s+i+8);
        for (unsigned j = 0; j < 2; ++j) {
            struct slot *slot = bucket((uint32_t)queries, capacity-1);
            emit(slot->present, 1);
            emit(slot->value, 4);
            queries >>= 32;
        }
    }
}

static int work(const char *name, size_t offset, size_t n, size_t a, size_t b, byte needle) {
    const byte *s = left + offset;
    if (!strcmp(name, "byte_copy")) {
        memcpy(right + offset, s, n);
        memcpy(reply, left, a);
        memcpy(reply + a, right, b);
        used = a+b;
    } else if (!strcmp(name, "byte_compare")) {
        int order = memcmp(s, right + offset, n);
        emit((uint64_t)((order > 0) - (order < 0)), 8);
    } else if (!strcmp(name, "byte_scan")) {
        const byte *found = memchr(s, needle, n);
        emit(found ? (size_t)(found-s) : n, 8);
    } else if (!strcmp(name, "integer_parse")) {
        return decimal(s, n);
    } else if (n % 8) {
        return SHAPE;
    } else if (!strcmp(name, "checked_add_loop")) {
        int64_t sum = 0;
        for (size_t i = 0; i < n; i += 8) {
            int64_t word;
            memcpy(&word, s+i, 8);
            if (__builtin_add_overflow(sum, word, &sum)) return OVERFLOW;
        }
        emit((uint64_t)sum, 8);
    } else if (!strcmp(name, "modular_add_loop")) {
        uint64_t sum = 0;
        for (size_t i = 0; i < n; i += 8) sum += load(s+i);
        emit(sum, 8);
    } else if (!strcmp(name, "stable_sort")) {
        radix(s, n);
    } else if (!strcmp(name, "hash_map_lookup") && n % 16 == 0) {
        lookup(s, n);
    } else return SHAPE;
    return 0;
}

static int request(size_t size, const char *name) {
    if (size < HEADER || memcmp(packet, "KERNMIC1", 8)) return SHAPE;
    uint64_t offset = load(packet+8), n = load(packet+16);
    uint64_t a = load(packet+24), b = load(packet+32), needle = load(packet+40);
    if (a > CAP || b > CAP || size != HEADER+a+b || needle > 255) return SHAPE;
    if (offset > a || n > a-offset) return RANGE;
    if ((!strcmp(name,"byte_copy") || !strcmp(name,"byte_compare")) &&
        (offset > b || n > b-offset)) return RANGE;
    memcpy(left, packet+HEADER, a);
    memcpy(right, packet+HEADER+a, b);
    // Begin prepared operation
    int status = work(name, offset, n, a, b, (byte)needle);
    // Finish prepared operation
    return status;
}

static bool send_all(const byte *p, size_t n) {
    while (n) {
        ssize_t out = write(1, p, n);
        if (out < 0 && errno == EINTR) continue;
        if (out <= 0) return false;
        p += out;
        n -= (size_t)out;
    }
    return true;
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    size_t size = 0;
    while (size < sizeof packet) {
        ssize_t count = read(0, packet+size, sizeof packet-size);
        if (count < 0 && errno == EINTR) continue;
        if (count < 0) return 2;
        if (!count) break;
        size += (size_t)count;
    }
    byte status = (byte)request(size, argv[1]);
    return send_all(&status,1) && (status || send_all(reply,used)) ? 0 : 2;
}
