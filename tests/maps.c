// Link the exact map32 helpers from the compiler. Keep the end of each
// allocation against an inaccessible page, including the smallest map.
typedef unsigned long Word;
typedef unsigned char Byte;
enum { PAGE = 65536 };
static Byte mem[2*PAGE] __attribute__((aligned(PAGE)));
static Byte source[3*PAGE] __attribute__((aligned(PAGE)));
extern long protect(Byte *, long, long);
extern long get32(Byte *, Word, Word);
#ifdef __x86_64__
extern long default32(Byte *, Word, Word, long);
#endif
extern long put32(Byte *, Word, Word, Word);
extern long put32s(Byte *, Word, const Byte *, Word, Word, Word, Word);
extern long reset32(Byte *, Word, Word);
extern long count32(Byte *, Word);

static int full(Word n) {
    Byte *t = mem+PAGE-16-8*n;
    for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
    t[-1]=73;
    if (count32(t,n)!=0 || get32(t,n,0)!=-2) return 2;
    // A wide key must bypass every span, including with zero capacity.
    if (get32(t,n,1UL<<32)!=-34 || get32(t,n,~0UL)!=-34) return 69;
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

// Pin the beginning and end of both spans against inaccessible pages.
// Compare every returned value, including zero, to the scalar helper.
static Byte target[3*PAGE] __attribute__((aligned(PAGE)));
extern long get32s(Byte *, const Word *);

static int limits(Byte *t, Byte *stop, Byte *end) {
    Word a[]={1,4,0,4,4,(Word)stop,5,5,(Word)end};
    if (get32s(t,a)!=5) return 42;
    // Both pointers are inaccessible. An invalid envelope must fail
    // before starting even the first row, including a zero-row call.
    const Word bad[][6]={
        {1,4,0,5,0,5},{1,4,0,0,6,5},{0,4,0,0,0,5},{2,7,0,0,0,5},
        {1,~0UL,1,0,0,5},{1,4,~0UL,0,0,5},{1,4,1,~0UL,0,5},{1,4,1,0,~0UL,5},
        {1,4,1,1,0,5},{1,4,1,0,1,5},{1,4,1,0,0,4},
        {1,4,(1UL<<62)+1,0,0,5},{1,1UL<<62,5,0,0,25},
        {1UL<<62,4,1,0,0,5},{~0UL,4,0,0,0,5}
    };
    for (Word i=0; i<sizeof bad/sizeof *bad; ++i) {
        for (Word j=0; j<4; ++j) a[j]=bad[i][j];
        a[6]=bad[i][4]; a[7]=bad[i][5];
        if (get32s(t,a)!=-22) return 43;
    }
    return 0;
}

static int spans(Byte *t, Word mask) {
    for (Word keys=1; keys<=9; ++keys) {
        for (Word pad=0; pad<=3; ++pad) {
            Word stride=4*keys+pad, rows=17, size=rows*stride-pad, n=5*rows*keys;
            Byte *s=pad&1 ? source+PAGE : source+2*PAGE-size;
            Byte *d=pad&2 ? target+PAGE : target+2*PAGE-n;
            for (Word i=0; i<n; ++i) d[i]=0xad;
            for (Word i=0; i<rows; ++i) {
                for (Word j=0; j<keys; ++j) {
                    Word k=i<4 ? 0 : i<7 ? mask : (i*keys+j)*(mask+1)+mask;
                    if (i==16) k=~0UL;
                    for (Word z=0; z<4; ++z) s[i*stride+j*4+z]=(Byte)(k>>(8*z));
                }
            }
            Word a[]={keys,stride,rows,0,size,(Word)s,0,n,(Word)d};
            if (get32s(t,a)!=(long)n) return 44;
            for (Word i=0; i<rows*keys; ++i) {
                Word k=0;
                for (Word z=0; z<4; ++z) k|=(Word)s[i/keys*stride+i%keys*4+z]<<(8*z);
                long v=get32(t,mask+1,k);
                if (d[5*i]!=(v>=0)) return 45;
                Word value=v<0 ? 0 : (Word)v;
                for (Word z=0; z<4; ++z)
                    if (d[5*i+1+z]!=(Byte)(value>>(8*z))) return 46;
            }
        }
    }
    return 0;
}

// One to three pairs per row, with and without inter-row padding.
// Pin the last pair to the edge of each mapping.
static int prefix(Byte *t, Word pairs, Word pad) {
    const Word rows=37, count=rows*pairs, bytes=count*10;
    Word stride=pairs*8+pad, size=rows*stride-pad;
    Byte *s=source+2*PAGE-size, *d=target+2*PAGE-bytes;
    Word a[]={2*pairs,stride,rows,0,size,(Word)s,0,bytes,(Word)d};
    for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
    if (reset32(t,8,8) || put32(t,8,1,0) || put32(t,8,7,0xffffffff)) return 54;
    for (Word i=0; i<count; ++i)
        little(s+i/pairs*stride+i%pairs*8,(i/7%2 ? 17 : 0)|(9UL<<32));
    for (Word j=0; j<bytes; ++j) d[j]=0;
#ifdef __x86_64__
    // Skipping the whole prefix must cause no store, even on zero keys.
    if (protect(target+PAGE,PAGE,1)) return 55;
    if (get32s(t,a)!=(long)bytes || protect(target+PAGE,PAGE,3)) return 56;
#endif
    for (Word i=0; i<count; ++i) {
        for (Word j=0; j<10; ++j) {
            Word spot=10*i+j;
            d[spot]=0x80;
            if (get32s(t,a)!=(long)bytes || d[spot]!=0) return 57;
        }
        Byte *at=s+i/pairs*stride+i%pairs*8;
        for (Word lane=0; lane<2; ++lane) {
            // Either hit ends the skipped prefix. A zero value is still a hit.
            little(at,lane ? (7UL<<32) : 1|(9UL<<32));
            if (get32s(t,a)!=(long)bytes) return 58;
            Word tag=i*10+lane*5;
            for (Word j=0; j<bytes; ++j) {
                Byte want=j==tag ? 1 : lane && j>tag && j<tag+5 ? 255 : 0;
                if (d[j]!=want) return 59;
                d[j]=0;
            }
        }
        little(at,(i/7%2 ? 17 : 0)|(9UL<<32));
    }
    // The same zero key now has a tag and a zero payload.
    if (put32(t,8,0,0) || get32s(t,a)!=(long)bytes) return 60;
    for (Word j=0; j<bytes; ++j)
        if (d[j]!=(j%10==0 && j/70%2==0)) return 61;
    return 0;
}

// Grow a single chain through both halves of every eight-slot group.
// Starting near the end also forces scalar wrap and full-cycle termination.
static int lanes(Byte *t, Word cap, Word home, Word zero, Word value) {
    const Word width=cap+2;
    Byte *s=source+2*PAGE-4*width, *d=target+2*PAGE-5*width;
    Word a[]={width,4*width,1,0,4*width,(Word)s,0,5*width,(Word)d};
    for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
    if (reset32(t,cap,cap)) return 64;
    for (Word i=0; i<width; ++i) {
        Word key=i==cap ? 0 : home+(i+1)*cap;
        for (Word j=0; j<4; ++j) s[4*i+j]=(Byte)(key>>(8*j));
    }
    for (Word i=0; i<cap; ++i) {
        Word key=i==zero ? 0 : home+(i+1)*cap;
        if (put32(t,cap,key,i==zero ? value : (i&1 ? 0 : 0xffffffff))) return 65;
        for (Word j=0; j<width*5; ++j) d[j]=0xad;
        if (get32s(t,a)!=(long)(5*width)) return 66;
        for (Word j=0; j<width; ++j) {
            Word live=j==cap ? zero<=i : j<=i && j!=zero;
            Word want=!live ? 0 : j==cap ? value : j&1 ? 0 : 0xffffffff;
            if (d[j*5]!=live) return 67;
            // Check the scalar reader separately against the same oracle.
            // Both halves of the pair can encounter a hit, tag or vacancy.
            Word query=j==cap ? 0 : home+(j+1)*cap;
            if (get32(t,cap,query)!=(live ? (long)want : -2L)) return 70;
#ifdef __x86_64__
            const long fallback=j%3==0 ? -34 : j%3==1 ? -2 : 0x123456789abcdefL;
            if (default32(t,cap,query,fallback)!=(live ? (long)want : fallback)) return 86;
#endif
            for (Word k=0; k<4; ++k)
                if (d[5*j+1+k]!=(Byte)(want>>(8*k))) return 68;
        }
    }
    return 0;
}

// An unaligned source ends at the guard. Poison every gap and change
// just one half of the preceding pair. A single row can have any
// positive signed stride of at least eight, even one larger than a page.
static int strided(Byte *t) {
    const Word steps[]={8,9,15,16,17,63,257,4093,(1UL<<63)-1};
    for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
    if (reset32(t,8,8) || put32(t,8,0,0) || put32(t,8,7,0xffffffff)) return 71;
    if (put32(t,8,5,0x12345678)) return 72;
    const Word keys[]={0,0,0,0,0,7,7,7,5,5,0,15,8,8,7,7,5,0,5,0};
    for (Word j=0; j<sizeof steps/sizeof *steps; ++j) {
        Word stride=steps[j], rows=stride>PAGE ? 1 : sizeof keys/sizeof *keys/2;
        Word size=8+(rows-1)*stride, bytes=rows*10;
        Byte *s=source+2*PAGE-size, *d=target+2*PAGE-bytes;
        for (Word i=0; i<size; ++i) s[i]=0xcc;
        for (Word i=0; i<rows; ++i) little(s+i*stride,keys[2*i]|(keys[2*i+1]<<32));
        for (Word i=0; i<bytes; ++i) d[i]=0x99;
        d[-1]=0x77;
        Word a[]={2,stride,rows,3,size+3,(Word)(s-3),7,bytes+7,(Word)(d-7)};
        if (protect(source+PAGE,PAGE,1)) return 73;
        long end=get32s(t,a);
        if (protect(source+PAGE,PAGE,3) || end!=(long)(bytes+7) || d[-1]!=0x77) return 74;
        for (Word i=0; i<2*rows; ++i) {
            Word k=keys[i], v=k==5 ? 0x12345678 : k==7 ? 0xffffffff : 0;
            if (d[i*5]!=(k==0 || k==5 || k==7)) return 75;
            for (Word z=0; z<4; ++z) if (d[i*5+1+z]!=(Byte)(v>>(8*z))) return 76;
        }
        // A one-byte short source or destination must fail before a write.
        d[0]=0xaa;
        --a[4];
        if (get32s(t,a)!=-22 || d[0]!=0xaa) return 77;
        ++a[4];
        --a[7];
        if (get32s(t,a)!=-22 || d[0]!=0xaa) return 78;
    }
    return 0;
}

// Zero occupies the last slot. At every lane try a second-slot hit,
// third and fourth hits and a full-cycle miss. Both buffers end at guard pages.
static int tagged_prefix(Byte *t) {
    for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
    if (reset32(t,8,8)) return 80;
    for (Word i=0; i<7; ++i)
        if (put32(t,8,8*(i+1),99+i)) return 81;
    if (put32(t,8,0,0)) return 82;
    for (Word width=1; width<=9; ++width) {
        Word stride=4*width+3, size=3*stride+4*width, bytes=20*width;
        Byte *s=source+2*PAGE-size, *d=target+2*PAGE-bytes;
        Word a[]={width,stride,4,0,size,(Word)s,0,bytes,(Word)d};
        for (Word choice=0; choice<4; ++choice)
        for (Word stop=0; stop<=4*width; ++stop) {
            for (Word i=0; i<size; ++i) s[i]=0xda;
            for (Word i=0; i<bytes; ++i) d[i]=0xdb;
            for (Word i=0; i<4*width; ++i) {
                Word k=i==stop ? (choice ? 8+8*choice : 7) : (i%2 ? 8 : 0);
                Byte *p=s+(i/width)*stride+4*(i%width);
                for (Word j=0; j<4; ++j) p[j]=(Byte)(k>>(8*j));
            }
            if (get32s(t,a)!=(long)bytes) return 83;
            for (Word i=0; i<4*width; ++i) {
                Word v=i==stop ? (choice ? 99+choice : 0) : (i%2 ? 99 : 0);
                if (d[5*i]!=(i!=stop || choice)) return 84;
                for (Word j=0; j<4; ++j)
                    if (d[5*i+1+j]!=(Byte)(v>>(8*j))) return 85;
            }
        }
    }
    // A full map can replace the last slot repeatedly. The new key
    // fails and the final update must never reach that slot.
    Byte *rows=source+2*PAGE-48;
    little(rows,(35UL<<32)|8);
    little(rows+8,0xffffffffUL<<32);
    little(rows+16,0);
    little(rows+24,77UL<<32);
    little(rows+32,64);
    little(rows+40,11UL<<32);
    if (put32s(t,8,rows,48,0,6,8)!=-28 || count32(t,8)!=8) return 86;
    if (get32(t,8,8)!=35 || get32(t,8,0)!=77 || get32(t,8,64)!=-2) return 87;
    // A replacement wraps past the zero tag. The next key shares
    // that home but needs a longer search. Stop before the last row.
    if (reset32(t,8,8)) return 88;
    Word keys[]={0,7,15,23,3,4,5,6};
    for (Word i=0; i<8; ++i)
        if (put32(t,8,keys[i],i)) return 89;
    rows=source+2*PAGE-40;
    little(rows,(41UL<<32)|7);
    little(rows+8,(42UL<<32)|15);
    little(rows+16,(43UL<<32)|23);
    little(rows+24,31);
    little(rows+32,77UL<<32);
    if (put32s(t,8,rows,40,0,5,8)!=-28 || count32(t,8)!=8) return 90;
    if (get32(t,8,7)!=41 || get32(t,8,15)!=42 || get32(t,8,23)!=43 ||
        get32(t,8,31)!=-2 || get32(t,8,0)!=0) return 91;
    return 0;
}

// Put the live zero tag at each distance from home. Check both ends
// of the short search, a vacant slot and the retry on a fifth key.
static int tag_distance(Byte *t) {
    Byte *s=source+2*PAGE-8, *d=target+2*PAGE-10;
    Word a[]={2,8,1,0,8,(Word)s,0,10,(Word)d};
    for (Word distance=0; distance<8; ++distance) {
        Word home=(8-distance)%8;
        if (reset32(t,8,8) || put32(t,8,0,0)) return 92;
        for (Word n=1; n<=5; ++n) {
            Word key=home+8*n;
            if (put32(t,8,key,n)) return 93;
            for (Word j=1; j<=n+1; ++j) {
                Word q=home+8*j;
                little(s,q | (key<<32));
                if (get32s(t,a)!=10) return 94;
                if (d[0]!=(j<=n) || d[1]!=(j<=n ? j : 0) ||
                    d[5]!=1 || d[6]!=n) return 95;
                for (Word i=2; i<5; ++i)
                    if (d[i] || d[i+5]) return 96;
            }
        }
    }
    // Move the tag through every slot. Exercise both orders of the
    // tag and third probe, with vacancies, full cycles and extreme values.
    for (Word tag=0; tag<8; ++tag) {
        for (Word distance=2; distance<=3; ++distance) {
            Word home=(tag+8-distance)%8;
            if (reset32(t,8,8)) return 97;
            for (Word j=1; j<=tag; ++j)
                if (put32(t,8,8*j,j)) return 98;
            if (put32(t,8,0,0xffffffff)) return 99;
            for (Word n=0; n<=7-tag; ++n) {
                if (n && put32(t,8,home+8*(8+n),n%2 ? 0 : 0xffffffff)) return 100;
                for (Word j=1; j<=n+1; ++j) {
                    little(s,home+8*(8+j));
                    if (get32s(t,a)!=10 || d[0]!=(j<=n) || d[5]!=1) return 101;
                    for (Word i=1; i<=4; ++i)
                        if (d[i]!=(j<=n && j%2==0 ? 255 : 0) || d[i+5]!=255) return 102;
                }
            }
        }
    }
    return 0;
}

// Both buffers end at guard pages. Change the repeated key or force
// the general search in either column, including on the first row.
static int repeated_column(Byte *t) {
    Word keys[]={0,8,6,32,48};
    Word values[]={0,0xffffffff,0,0x12345678,0};
    if (reset32(t,8,8) || put32(t,8,0,0) || put32(t,8,8,0xffffffff) ||
        put32(t,8,16,4) || put32(t,8,24,6) || put32(t,8,32,0x12345678)) return 103;
    for (Word rows=1; rows<=9; ++rows) for (Word stride=8; stride<=19; ++stride) {
        Word len=(rows-1)*stride+8;
        Byte *s=source+2*PAGE-len, *d=target+2*PAGE-10*rows;
        Word a[]={2,stride,rows,0,len,(Word)s,0,10*rows,(Word)d};
        for (Word mode=0; mode<5; ++mode) for (Word stop=0; stop<=rows; ++stop)
        for (Word deep=0; deep<=rows; ++deep) for (Word run=0; run<=rows; ++run) {
            for (Word i=0; i<rows; ++i) {
                Word j=i==deep ? 3 : i<run ? 0 : (i-run+1)%2, k=i<stop ? mode : (mode+1)%5;
                little(s+i*stride,keys[j] | (keys[k]<<32));
                for (Word b=0; b<10; ++b) d[10*i+b]=0xad;
            }
            if (get32s(t,a)!=(long)(10*rows)) return 104;
            for (Word i=0; i<rows; ++i) for (Word col=0; col<2; ++col) {
                Word q=col ? (i<stop ? mode : (mode+1)%5) : (i==deep ? 3 : i<run ? 0 : (i-run+1)%2);
                Byte *p=d+10*i+5*col;
                if (p[0]!=(q!=2 && q!=4)) return 105;
                for (Word b=0; b<4; ++b)
                    if (p[1+b]!=(Byte)(values[q]>>(8*b))) return 106;
            }
        }
    }
    return 0;
}

// A key comparison selects between a zero-extended payload and the full
// 64-bit fallback. Exercise the final slot immediately before the guard.
#ifdef __x86_64__
static int selected_lane(Byte *t) {
    const long fallback=(-0x7fffffffffffffffL-1);
    // With home at 10 the four-slot scan ends exactly at the guard.
    // With home at 14 the first two comparisons force a wrapped scan.
    for (Word home=10; home<=14; home+=4) {
        for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
        if (reset32(t,16,16)) return 114;
        for (Word n=0; n<=9; ++n) {
            Word key=home+16*n;
            if (default32(t,16,key,fallback)!=fallback) return 115;
            Word value=n&1 ? 0 : 0xffffffff;
            if (put32(t,16,key,value)) return 116;
            if (default32(t,16,key,fallback)!=(long)value) return 117;
        }
    }
    return 0;
}

static int defaults(void) {
    const long misses[]={-1L,0,0x7fffffffffffffffL,(-0x7fffffffffffffffL-1)};
    for (Word cap=1; cap<=64; cap*=2) {
        Byte *t=mem+PAGE-16-8*cap;
        for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
        if (reset32(t,cap,cap)) return 110;
        Word key=2*cap-1;
        for (Word i=0; i<4; ++i) {
            Word value=i&1 ? 0xffffffff : 0;
            if (put32(t,cap,key,value)) return 111;
            if (default32(t,cap,key,misses[i])!=(long)value) return 112;
            if (default32(t,cap,key+cap,misses[i])!=misses[i]) return 113;
        }
    }
    return 0;
}
#endif

// Enumerate threshold cases against a simple array of unique keys.
// Keep the last table slot, input word and output byte against guards.
static int compact_rows(void) {
    for (Word cap=2; cap<=64; cap*=2) for (Word n=2; n<=9 && n<=cap; ++n)
    for (Word mode=0; mode<6; ++mode) {
        Byte *t=mem+PAGE-16-8*cap;
        for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
        if (reset32(t,cap,cap)) return 118;
        Word k[9],v[9];
        for (Word i=0; i<n; ++i) {
            k[i]=(mode==0 ? 1 : cap-1)+i*cap;
            if ((mode==1 && i==0) || (mode>=2 && mode<=4 && i==1)) k[i]=0;
            if (mode>=4 && i==n-1 && n>3) k[i]=cap*16+cap/2;
            v[i]=i%3==0 ? 0 : i%3==1 ? 0xffffffff : 0x12345678;
            if (put32(t,cap,k[i],v[i])) return 119;
        }
        for (Word rows=15; rows<=17; ++rows) for (Word width=1; width<=4; ++width)
        for (Word prefix=0; prefix<=rows; ++prefix) {
            Word stride=4*width+prefix%4, len=(rows-1)*stride+4*width, bytes=5*width*rows;
            Byte *s=source+2*PAGE-len, *d=target+2*PAGE-bytes;
            Word a[]={width,stride,rows,0,len,(Word)s,0,bytes,(Word)d};
            for (Word j=0; j<len; ++j) s[j]=0xbf;
            for (Word j=0; j<bytes; ++j) d[j]=0xad;
            Byte answer[5*4*17];
            for (Word r=0; r<rows; ++r) for (Word c=0; c<width; ++c) {
                Word index=(r<prefix ? c : r*width+c)%(n+2);
                Word q=index<n ? k[index] : index==n ? 0 : 0xffffffff;
                if (r<prefix && mode==3) q=0;
                Word present=0,value=0;
                for (Word j=0; j<n; ++j)
                    if (k[j]==q) {present=1;value=v[j];}
                Byte *expected=answer+5*(r*width+c);
                expected[0]=present;
                for (Word j=0; j<4; ++j) {
                    s[r*stride+4*c+j]=(Byte)(q>>(8*j));
                    expected[1+j]=(Byte)(value>>(8*j));
                }
            }
            if (get32s(t,a)!=(long)bytes) return 120;
            for (Word j=0; j<bytes; ++j) if (d[j]!=answer[j]) return 121;
        }
    }
    return 0;
}

// Force the first four-lane miss in each column, then test a hit,
// vacancy, short tail or full eight-lane miss at a guard page.
static int front_rows(void) {
    Word cap=32,rows=19;
    Byte *t=mem+PAGE-16-8*cap;
    for (Word n=3; n<=8; ++n) {
        for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
        if (reset32(t,cap,cap)) return 122;
        Word k[12],v[12];
        for (Word j=0; j<12; ++j) {
            k[j]=j<n ? cap-8+j*cap : j;
            v[j]=j%2 ? 0 : 0xffffffff;
            if (put32(t,cap,k[j],v[j])) return 123;
        }
        for (Word width=1; width<=4; ++width)
        for (Word pivot=0; pivot<width; ++pivot) {
            Word stride=width*4+3,len=(rows-1)*stride+width*4,bytes=rows*width*5;
            Byte *s=source+2*PAGE-len,*d=target+2*PAGE-bytes;
            Word a[]={width,stride,rows,0,len,(Word)s,0,bytes,(Word)d};
            for (Word j=0; j<len; ++j) s[j]=0xbf;
            for (Word j=0; j<bytes; ++j) d[j]=0xad;
            Byte answer[5*4*19];
            for (Word j=0; j<width*rows; ++j) {
                Word q=k[j%3];
                if (j==width*3+pivot) q=cap-8+4*cap;
                if (j==width*6+pivot) q=cap-8+9*cap;
                if (j==width*8+pivot) q=cap-1;
                if (j>=width*10) q=j%3 ? k[j%12] : 0;
                Word value=0,present=0;
                for (Word h=0; h<12; ++h)
                    if (q==k[h]) {present=1;value=v[h];}
                answer[5*j]=present;
                for (Word b=0; b<4; ++b) {
                    s[j/width*stride+j%width*4+b]=(Byte)(q>>(8*b));
                    answer[5*j+1+b]=(Byte)(value>>(8*b));
                }
            }
            if (get32s(t,a)!=(long)bytes) return 124;
            for (Word j=0; j<bytes; ++j) if (d[j]!=answer[j]) return 125;
        }
    }
    return 0;
}

static int queries(void) {
#ifdef __x86_64__
    int fallback=defaults();
    if (fallback) return fallback;
    fallback=selected_lane(mem+PAGE-16-8*16);
    if (fallback) return fallback;
#endif
    if (protect(target,PAGE,0) || protect(target+2*PAGE,PAGE,0)) return 47;
    int front=front_rows();
    if (front) return front;
    int compact=compact_rows();
    if (compact) return compact;
    // Exercise both sides of every wrap. Tiny spans have no vector start.
    // The tagged zero can be the last slot before a full-cycle miss.
    for (Word cap=1; cap<=64; cap*=2) {
        Byte *t=mem+PAGE-16-8*cap;
        for (Word i=0; i<=cap; ++i) {
            int r=lanes(t,cap,0,i,0);
            if (r || (r=lanes(t,cap,0,i,0xffffffff))) return r;
            if (i<cap && (r=lanes(t,cap,i,cap,0))) return r;
        }
    }
    // Force the first wrapped group to include a tagged zero.
    // Cover every remaining lane, the next group and full-cycle misses.
    for (Word home=8; home<32; ++home) {
        Byte *t=mem+PAGE-16-8*32;
        int r=lanes(t,32,home,0,0);
        if (r || (r=lanes(t,32,home,0,0xffffffff))) return r;
    }
    int check_prefix=tagged_prefix(mem+PAGE-16-8*8);
    if (check_prefix) return check_prefix;
    int check_distance=tag_distance(mem+PAGE-16-8*8);
    if (check_distance) return check_distance;
    int repeated=repeated_column(mem+PAGE-16-8*8);
    if (repeated) return repeated;
    int check_stride=strided(mem+PAGE-16-8*8);
    if (check_stride) return check_stride;
    for (Word pairs=1; pairs<=3; ++pairs) {
        for (Word pad=0; pad<=3; ++pad) {
            int status=prefix(mem+PAGE-16-8*8,pairs,pad);
            if (status) return status;
        }
    }
    for (Word n=1; n<=128; n*=2) {
        Byte *t=mem+PAGE-16-8*n;
        for (Byte *p=t; p<mem+PAGE; ++p) *p=0;
        int status=limits(t,source+2*PAGE,target+2*PAGE);
        if (status || (status=spans(t,n-1))) return status;
        if (put32(t,n,n-1,~0U)) return 48;
        if ((status=spans(t,n-1))) return status;
        if (n>1 && put32(t,n,0,0)) return 49;
        if ((status=spans(t,n-1))) return status;
        // Fill with one long wrapped cluster through the batch writer.
        Byte *s=source+PAGE;
        for (Word i=1; i<=n; ++i) little(s+(i-1)*8,(i<<32)|(i*n-1));
        if (reset32(t,n,n) || put32s(t,n,s,n*8,0,n,8) || count32(t,n)!=(long)n) return 50;
        if ((status=spans(t,n-1))) return status;
        for (Word i=1; i<=n; ++i) {
            if (get32(t,n,i*n-1)!=(long)i) return 51;
            little(s+(i-1)*8,((i+1)<<32)|(i*n-1));
        }
        if (put32s(t,n,s,n*8,0,n,8) || put32s(t,n,s,8,0,1,8)) return 52;
        // Confirm all replacements including the wrap. A zero key
        // cannot be inferred from the low half of an empty slot.
        if (count32(t,n)!=(long)n) return 62;
        for (Word i=1; i<=n; ++i)
            if (get32(t,n,i*n-1)!=(long)(i+1)) return 63;
        little(s,0);
        if (put32s(t,n,s,8,0,1,8)!=(n==1 ? 0 : -28)) return 53;
        if ((status=spans(t,n-1))) return status;
    }
    return 0;
}

// Compare the complete header and table with individual puts, including
// the prefix before a full-table error. Vary the first collision and
// the tagged position across both lanes, vector spans and wraps.
static int writer(Word n, Word home, Word prefix, Word stride) {
    Word size=16+8*n, rows=prefix+2*n+3, bytes=(rows-1)*stride+8;
    Byte *t=mem+PAGE-size, *ref=target+2*PAGE-size, *p=source+2*PAGE-bytes;
    for (Word i=0; i<size; ++i) t[i]=ref[i]=0;
    t[-1]=97;
    for (Word i=0; i<bytes; ++i) p[i]=0xdd;
    long status=0;
    for (Word i=0; i<rows; ++i) {
        Word j=i<prefix ? 0 : i-prefix;
        Word k=i<prefix ? home : home+((j+1)/2)*n;
        if (i>=prefix && (j==3 || j==4)) k=0;
        Word v=i%3 ? (0xffffffff-i) : 0;
        little(p+stride*i,k|(v<<32));
        if (!status) status=put32(ref,n,k,v);
    }
    if (protect(source+PAGE,PAGE,1)) return 79;
    long got=put32s(t,n,p,bytes,0,rows,stride);
    if (protect(source+PAGE,PAGE,3) || got!=status || t[-1]!=97) return 80;
    for (Word i=0; i<size; ++i) if (t[i]!=ref[i]) return 81;
    return 0;
}

static int writers(void) {
    for (Word n=1; n<=128; n*=2) {
        for (Word home=0; home<n; ++home) {
            for (Word prefix=0; prefix<4; ++prefix) {
                int err=writer(n,home,prefix,8+prefix*3);
                if (err) return err;
            }
        }
    }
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
    status=queries();
    if (status) return status;
    status=writers();
    if (status) return status;
    status=bulk();
    return status ? status : direct();
}
