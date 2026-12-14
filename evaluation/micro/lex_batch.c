// Compare exactly the same two read-only slices through three indirect calls.
#include <stdint.h>
#include <string.h>

typedef uint64_t Word;
typedef const unsigned char *Slice;
typedef struct { int64_t order; int64_t status; } Reply;
typedef Reply (*Compare)(Slice,Word,Word,Slice,Word,Word,Word,unsigned char *);
extern Reply current_compare(Slice,Word,Word,Slice,Word,Word,Word,unsigned char *);
extern Reply previous_compare(Slice,Word,Word,Slice,Word,Word,Word,unsigned char *);

static Reply system_compare(Slice a, Word ca, Word i, Slice b, Word cb, Word j, Word n,
                            unsigned char *state) {
    (void)state;
    if (i>ca || n>ca-i || j>cb || n>cb-j) return (Reply){0,-1};
    int result = memcmp(a+i,b+j,n);
    return (Reply){(result>0)-(result<0),0};
}

Word batch(Word id, Slice a, Word i, Slice b, Word j, Word n, Word repeat, int64_t expected) {
    static Compare const targets[] = {current_compare,previous_compare,system_compare};
    if (id>=3 || i>63 || j>63 || n>(1U<<20) || repeat>(1U<<18)) return 0;
    unsigned char state = 0;
    Compare volatile invoke = targets[id];
    for (Word k=0; k<repeat; ++k) {
        Reply result = invoke(a,i+n,i,b,j+n,j,n,&state);
        if (result.status || result.order!=expected) return k;
    }
    return repeat;
}
