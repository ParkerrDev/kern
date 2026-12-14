// The two emitted helpers use the five ordinary System V argument registers.
#include <stdint.h>
#include <string.h>

typedef uint64_t Word;
typedef Word (*Scan)(const unsigned char *, Word, Word, Word, Word);
extern Word current_scan(const unsigned char *, Word, Word, Word, Word);
extern Word previous_scan(const unsigned char *, Word, Word, Word, Word);

static Word system_scan(const unsigned char *data, Word cap, Word start, Word n, Word key) {
    if (key > 255 || start > cap || n > cap-start) return UINT64_MAX;
    const unsigned char *p = memchr(data+start, (int)key, n);
    return p ? (Word)(p-data) : start+n;
}

// Keep all three invocations indirect. Every return must match the oracle.
Word batch(Word id, const unsigned char *data, Word start, Word n,
           Word key, Word repeat, Word expected) {
    static Scan const scans[] = {current_scan,previous_scan,system_scan};
    if (id >= 3 || start > 63 || n > (1U<<20) || repeat > (1U<<18)) return 0;
    Scan volatile invoke = scans[id];
    for (Word i=0; i<repeat; ++i) {
        if (invoke(data,start+n,start,n,key)!=expected) return i;
    }
    return repeat;
}
