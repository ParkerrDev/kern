// One input row per batch. Only the repeated checked calls are timed.
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

typedef unsigned char Byte;
typedef unsigned long Word;
typedef long Copy(Byte *, Word, Word, Byte *, Word, Word, Word);
extern Copy previous_copy, current_copy;
#ifdef COPY_BURST
extern volatile Word current_copy_hint, previous_copy_hint;
_Static_assert(COPY_BURST>0 && 4096%COPY_BURST==0, "invalid calls per burst");
#endif
enum { LIMIT = 1048576 };
#ifndef SOURCES
#define SOURCES LIMIT+64,LIMIT+7,16,20
#define DESTINATIONS 16,3,20,16
#define MARGIN 64
#endif
static Byte data[3*LIMIT] __attribute__((aligned(4096)));

static long checked_move(Byte *d, Word cap, Word dst, Byte *s, Word size, Word src, Word n) {
    if (dst>cap || n>cap-dst || src>size || n>size-src) return -1;
    memmove(d+dst,s+src,n);
    return 0;
}

static Byte pattern(Word i) {
    return (Byte)(37*i+(i>>5)+(i>>12));
}

// For overlapping shifts, follow the shift distance back to the initial
// buffer. A byte outside the destination never moves on subsequent calls.
static int check(Word n, Word dst, Word src, Word count) {
    for (Word i=0;i<n+MARGIN;i++) {
        Word from=i;
        if (i>=dst && i-dst<n) {
            if (src>=LIMIT) from=src+(i-dst);
            else {
                Word stride=dst>src ? dst-src : src-dst;
                Word steps=1+(src<dst ? i-dst : dst+n-1-i)/stride;
                Word delta=stride*(steps<count ? steps : count);
                from=src<dst ? i-delta : i+delta;
            }
        }
        if (data[i]!=pattern(from)) return 0;
    }
    if (src>=LIMIT)
        for (Word i=src;i<src+n;i++)
            if (data[i]!=pattern(i)) return 0;
    return 1;
}

static Word now(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC,&t)) return 0;
    return (Word)t.tv_sec*1000000000UL+(Word)t.tv_nsec;
}

int main(void) {
    Copy *f[]={current_copy, previous_copy, checked_move};
#ifdef COPY_BURST
    // The libc control pays for the same volatile store to an unused word.
    volatile Word unused=0;
    volatile Word *hints[]={&current_copy_hint,&previous_copy_hint,&unused};
#endif
    const Word starts[]={SOURCES}, ends[]={DESTINATIONS};
    _Static_assert(sizeof starts==sizeof ends, "layout count");
    Word block,n,kind,id;
    int fields;
    while ((fields=scanf("%lu%lu%lu%lu",&block,&n,&kind,&id))==4) {
        if (!n || n>LIMIT || kind>=sizeof starts/sizeof *starts || id>=3) return 1;
        Word src=starts[kind],dst=ends[kind],loops=(n<4096 ? LIMIT/2 : 4*LIMIT)/n;
        if (dst>MARGIN || src==dst || src>sizeof data-n ||
            (src<LIMIT && src>MARGIN)) return 1;
        for (Word i=0;i<n+MARGIN;i++) data[i]=pattern(i);
        if (src>=LIMIT)
            for (Word i=src;i<src+n;i++) data[i]=pattern(i);
        if (f[id](data,sizeof data,dst,data,sizeof data,src,n) || !check(n,dst,src,1)) return 2;
#ifdef COPY_BURST
        loops=4096;
        Word start=now();
        for (Word i=0;i<loops;i+=COPY_BURST) {
            *hints[id]=0;
            for (Word j=0;j<COPY_BURST;j++)
                if (f[id](data,sizeof data,dst,data,sizeof data,src,n)) return 3;
        }
#else
        Word start=now();
        for (Word i=0;i<loops;i++)
            if (f[id](data,sizeof data,dst,data,sizeof data,src,n)) return 3;
#endif
        Word stop=now();
        if (!start || stop<=start || !check(n,dst,src,1+loops)) return 4;
        if (printf("%lu %lu %lu %lu %lu %lu\n",block,n,kind,id,loops,stop-start)<0) return 5;
    }
    return fields!=EOF || ferror(stdin) || fflush(stdout)!=0;
}
