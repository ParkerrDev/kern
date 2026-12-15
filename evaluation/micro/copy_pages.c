// Time one checked disjoint copy. Preparation and validation are outside the clock.
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>

typedef unsigned char Byte;
typedef unsigned long Word;
typedef long Copy(Byte *, Word, Word, Byte *, Word, Word, Word);
extern Copy current_copy, previous_copy;
extern volatile Word current_hint, previous_hint;

static long checked_move(Byte *d, Word cap, Word dst, Byte *s, Word size, Word src, Word n) {
    if (dst>cap || n>cap-dst || src>size || n>size-src) return -1;
    memmove(d+dst,s+src,n);
    return 0;
}

static Word now(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC_RAW,&t)) return 0;
    return (Word)t.tv_sec*1000000000UL+(Word)t.tv_nsec;
}

enum { CAP = 3*1048576 };

static Word trial(Byte *dst, Byte *src, Word n, Word a, Word b, Word state, Word id) {
    Copy *copies[]={current_copy,previous_copy,checked_move};
    volatile Word unused, *hints[]={&current_hint,&previous_hint,&unused};
    if (!n || n>CAP-256 || a>=256 || b>=256 || id>=3 || state>=4) return 0;
    if (state==0) {
        if (madvise(dst,CAP,MADV_DONTNEED)) return 0;
    } else memset(dst,111,n+256);
    // Set a distinct hint even if the low address bits happen to match zero.
    Word key=(uint32_t)((uintptr_t)(dst+a)-(uintptr_t)hints[id]);
    *hints[id]=key^1UL;
    Word warm=state<2 ? 0 : state==2 ? 1 : 3;
    for (Word j=0;j<warm;j++)
        if (copies[id](dst,CAP,a,src,CAP,b,n)) return 0;
    // A repeated call must still transfer new bytes on every page.
    for (Word i=0;i<n;i+=4096) src[b+i]^=0xff;
    src[b+n-1]^=0x55;
    Word start=now();
    if (copies[id](dst,CAP,a,src,CAP,b,n)) return 0;
    Word end=now();
    if (!start || end<=start || memcmp(dst+a,src+b,n)) return 0;
    if (id<2 && n>=65536 && (uint32_t)*hints[id]!=key) return 0;
    src[b+n-1]^=0x55;
    for (Word i=0;i<n;i+=4096) src[b+i]^=0xff;
    return end-start;
}

int main(void) {
    int flags=MAP_PRIVATE|MAP_ANONYMOUS;
    Byte *dst=mmap(NULL,CAP,PROT_READ|PROT_WRITE,flags,-1,0);
    Byte *src=mmap(NULL,CAP,PROT_READ|PROT_WRITE,flags,-1,0);
    if (src==MAP_FAILED || dst==MAP_FAILED) return 2;
    for (Word i=0;i<CAP;i++) src[i]=(Byte)(19*i+13*(i>>6)+7*(i>>14));
    Word block,n,a,b,state,id;
    int fields;
    while ((fields=scanf("%lu%lu%lu%lu%lu%lu",&block,&n,&a,&b,&state,&id))==6) {
        Word ns=trial(dst,src,n,a,b,state,id);
        if (!ns) return 3;
        printf("%lu %lu %lu %lu %lu %lu %lu\n",block,n,a,b,state,id,ns);
    }
    return fields!=EOF || ferror(stdin) || fflush(stdout)!=0;
}
