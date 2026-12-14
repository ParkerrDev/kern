// Link the exact map32 helpers from the compiler. Keep the end of each
// allocation against an inaccessible page, including the smallest map.
typedef unsigned long Word;
typedef unsigned char Byte;
enum { PAGE = 65536 };
static Byte mem[2*PAGE] __attribute__((aligned(PAGE)));
static Byte source[3*PAGE] __attribute__((aligned(PAGE)));
extern long protect(Byte *, long, long);
extern long get32(Byte *, Word, Word);
extern long put32(Byte *, Word, Word, Word);
extern long put32s(Byte *, Word, const Byte *, Word, Word, Word, Word);
extern long reset32(Byte *, Word, Word);
extern long count32(Byte *, Word);

static int full(Word n) {
    Byte *t = mem+PAGE-16-8*n;
    for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
    t[-1]=73;
    if (count32(t,n)!=0 || get32(t,n,0)!=-2) return 2;
    // All keys start at zero. Key zero lands last and stores a zero value.
    for (Word i=1; i<=n; ++i) {
        Word k=i==n ? 0 : i*n;
        if (put32(t,n,k,k) || count32(t,n)!=(long)i) return 3;
    }
    if (get32(t,n,0)!=0 || get32(t,n,n*n)!=-2 || put32(t,n,n*n,0)!=-28) return 4;
    for (Word i=0; i<n; ++i) {
        if (get32(t,n,i*n)!=(long)(i*n) || put32(t,n,i*n,0xffffffff-i) ||
            get32(t,n,i*n)!=(long)(0xffffffff-i)) return 5;
    }
    if (put32(t,n,0,0) || count32(t,n)!=(long)n || get32(t,n,0)!=0) return 6;
    if (put32(t,n,0,1UL<<32)!=-34 || put32(t,n,~0UL,1)!=-34 ||
        get32(t,n,1UL<<32)!=-34 || get32(t,n,~0UL)!=-34) return 7;
    if (reset32(t,n,0)!=-22 || reset32(t,n,n+1)!=-22 || reset32(t,n,~0UL)!=-22 ||
        reset32(t,n,3)!=-22 || count32(t,n)!=(long)n || get32(t,n,0)!=0) return 8;
    if (reset32(t,n,1) || count32(t,n) || get32(t,n,0)!=-2) return 9;
    if (put32(t,n,0xffffffff,1) || get32(t,n,0xffffffff)!=1 || put32(t,n,1,1)!=-28) return 10;
    if (reset32(t,n,n) || count32(t,n)) return 11;
    for (Word i=0; i<n; ++i) {
        if (get32(t,n,i*n)!=-2 || get32(t,n,i)!=-2) return 12;
    }
    // Check the layout after wrapping at the very last slot.
    if (put32(t,n,0xffffffff,9)) return 13;
    if (n>1 && (put32(t,n,n-1,4) || get32(t,n,n-1)!=4)) return 14;
    if (get32(t,n,0xffffffff)!=9 || t[-1]!=73) return 15;
    return 0;
}

static void little(Byte *dst, Word word) {
    for (unsigned i=0; i<8; ++i) dst[i]=(Byte)(word>>(8*i));
}

static int rows(void) {
    Byte *t=mem+PAGE-16-8*4;
    Byte *stop=source+2*PAGE;
    if (protect(source,PAGE,0) || protect(stop,PAGE,0)) return 16;
    for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
    if (put32s(t,4,stop,0,0,0,8) || count32(t,4)) return 17;
    // All invalid requests must fail before the first load, including
    // lengths that would wrap their last offset back into the slice.
    if (put32s(t,4,stop,8,0,2,8)!=-22 || put32s(t,4,stop,8,0,1,7)!=-22 ||
        put32s(t,4,stop,8,0,1,~0UL)!=-22 || put32s(t,4,stop,8,0,~0UL,8)!=-22 ||
        put32s(t,4,stop,8,0,(1UL<<61)+1,8)!=-22 || put32s(t,4,stop,8,9,0,8)!=-22 ||
        put32s(t,4,stop,8,~0UL,1,8)!=-22 || put32s(t,4,stop,7,0,1,8)!=-22) return 18;
    for (Word stride=8; stride<72; ++stride) {
        Word n=8+6*stride;
        for (Word edge=0; edge<2; ++edge) {
            Byte *p=edge ? stop-n : source+PAGE;
            little(p,4);
            little(p+stride,0);
            little(p+2*stride,~0UL);
            little(p+3*stride,8);
            little(p+4*stride,(23UL<<32)|4);
            little(p+5*stride,12);
            little(p+6*stride,17UL<<32);
            if (reset32(t,4,4) || put32s(t,4,p,n,0,7,stride)!=-28) return 19;
            if (count32(t,4)!=4 || get32(t,4,0)!=0 || get32(t,4,4)!=23 ||
                get32(t,4,0xffffffff)!=0xffffffff || get32(t,4,12)!=-2) return 20;
            if (put32s(t,4,p,n,6*stride,1,(1UL<<63)-1) || get32(t,4,0)!=17) return 21;
            if (put32s(t,4,p,n-1,0,7,stride)!=-22 || get32(t,4,0)!=17) return 22;
        }
    }
    return 0;
}

// Only a successful off-home insertion may set the displacement flag.
// Inspect both metadata words after replacements, a short batch, and reset.
static int direct(void) {
    Byte *t=mem+PAGE-16-8*4;
    for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
    Byte *p=source+PAGE;
    for (Word i=0; i<4; ++i) little(p+i*8,i);
    if (put32s(t,4,p,32,0,4,8) || count32(t,4)!=4 || t[12]) return 23;
    if (put32(t,4,0,0) || put32(t,4,5,1)!=-28 || t[12] || get32(t,4,5)!=-2) return 24;
    if (reset32(t,4,4) || put32(t,4,3,17) || t[12]) return 25;
    if (put32(t,4,7,18) || t[12]!=1 || count32(t,4)!=2) return 26;
    if (put32s(t,4,p,32,0,4,8)!=-28 || t[12]!=1 || count32(t,4)!=4) return 27;
    if (get32(t,4,7)!=18 || get32(t,4,0)!=0 || get32(t,4,2)!=-2) return 28;
    if (reset32(t,4,2) || t[12] || count32(t,4)) return 29;
    little(p,1);
    little(p+8,3);
    if (put32s(t,4,p,32,0,3,8)!=-28 || t[12]!=1 || count32(t,4)!=2) return 30;
    if (get32(t,4,3)!=0 || reset32(t,4,3)!=-22 || t[12]!=1) return 31;
    return 0;
}

// End the last strided record and final map slot at protected pages.
// Exercise fresh and occupied maps, including an all-zero first row.
static int bulk(void) {
    const Word n=4096, bytes=16*(n-1)+8;
    Byte *t=mem+PAGE-16-8*n;
    Byte *p=source+2*PAGE-bytes;
    for (Byte *at=t; at<mem+PAGE; ++at) *at=0;
    t[-1]=93;
    for (Word i=0; i<n; ++i) little(p+i*16,i | ((3*i)<<32));
    if (put32s(t,n,p,bytes-1,0,n,16)!=-22 || count32(t,n)) return 32;
    if (put32s(t,n,p,bytes,0,n,16) || count32(t,n)!=(long)n) return 33;
    for (Word i=0; i<n; ++i) if (get32(t,n,i)!=(long)(3*i)) return 34;
    // Key n occupies key zero's home. A speculative clear would erase it.
    if (reset32(t,n,n) || put32(t,n,n,79)) return 35;
    if (put32s(t,n,p,bytes,0,n,16)!=-28 || get32(t,n,n)!=79) return 36;
    if (get32(t,n,0)!=0 || count32(t,n)!=(long)n || get32(t,n,n-1)!=-2) return 37;
    if (reset32(t,n,n/2) || put32s(t,n,p,bytes,0,n,16)!=-28) return 38;
    if (count32(t,n)!=(long)n/2 || get32(t,n,n/2)!=-2 || t[-1]!=93) return 39;
    for (Word i=0; i<n; ++i) little(p+i*16,(i<<32) | (n-1));
    if (reset32(t,n,n) || put32s(t,n,p,bytes,0,n,16)) return 40;
    if (count32(t,n)!=1 || get32(t,n,n-1)!=(long)n-1) return 41;
    return 0;
}

int check(void) {
    if (protect(mem+PAGE,PAGE,0)) return 1;
    for (Word slots=1; slots<=4096; slots*=2) {
        int status=full(slots);
        if (status) return status;
    }
    int status=rows();
    if (status) return status;
    status=bulk();
    return status ? status : direct();
}
