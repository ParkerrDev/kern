#ifndef KERN_DECIMAL_H
#define KERN_DECIMAL_H

_Static_assert(sizeof(long long) == 8, "Kern requires 64-bit words");

static int parse_word(const unsigned char *p, unsigned length, long long *out) {
    if (!length) return 0;
    unsigned negative = p[0] == '-';
    if (length == negative) return 0;
    unsigned long long limit = 9223372036854775807ULL + negative;
    unsigned long long magnitude = 0;
    for (unsigned i = negative; i < length; ++i) {
        unsigned digit = (unsigned)p[i] - '0';
        if (digit > 9 || magnitude > (limit - digit) / 10) return 0;
        magnitude = magnitude * 10 + digit;
    }
    // Form the negative endpoint without converting 2^63 to a signed word.
    *out = negative && magnitude ? -(long long)(magnitude - 1) - 1 : (long long)magnitude;
    return 1;
}

static unsigned format_word(long long value, unsigned char *out) {
    unsigned start = value < 0;
    if (start) out[0] = '-';
    unsigned long long n = start ? 0ULL - (unsigned long long)value : (unsigned long long)value;
    unsigned end = start;
    do {
        out[end++] = (unsigned char)('0' + n % 10);
        n /= 10;
    } while (n);
    for (unsigned left = start, right = end - 1; left < right; ++left, --right) {
        unsigned char saved = out[left];
        out[left] = out[right];
        out[right] = saved;
    }
    out[end++] = '\n';
    return end;
}
#endif
