// Link the actual slices compiled into both task profiles. Invalid ranges
// point into inaccessible pages. A rounded-up tail load would fault.
typedef unsigned char Byte;
typedef unsigned long Word;
typedef struct { Word bits; long status; } Reply;
enum { PAGE = 65536 };
static Byte a[2*PAGE] __attribute__((aligned(PAGE)));
static Byte b[2*PAGE] __attribute__((aligned(PAGE)));
extern long protect(Byte *, long, long);
extern Reply compare_impl(Byte *, Word, Word, Byte *, Word, Word, Word, Byte *);
extern Reply sad_impl(Byte *, Word, Word, Byte *, Word, Word, Word);
extern Reply checked(Byte *, Word, Word, Word);
extern Reply modular(Byte *, Word, Word, Word);
extern Word scan_impl(Byte *, Word, Word, Word, Word, Byte *);
#ifdef TX_SHORT_TASK
enum { COUNT_CALLS=0 };
#else
enum { COUNT_CALLS=1 };
#endif
static Byte dispatch[PAGE] __attribute__((aligned(PAGE)));
static Reply compare(Byte *a, Word ca, Word i, Byte *b, Word cb, Word j, Word n) {
    return compare_impl(a,ca,i,b,cb,j,n,dispatch+PAGE-1);
}
static Word scan(Byte *p, Word cap, Word start, Word n, Word key) {
    return scan_impl(p,cap,start,n,key,dispatch+PAGE-1);
}
extern long sort_words(Byte *, Word, Word, Byte *, Word, Word, Word, Word);
extern Reply fields(Byte *, Word, Word, Byte *, Word, Word, Word, Word);
extern Reply decimal(Byte *, Word, Word, Word);

static int equal(Reply r, Word bits) {
    return !r.status && r.bits == bits;
}

static int lex(int n, int slack) {
    Byte *x = a+PAGE-n, *y = b+PAGE-n-slack;
    for (int i = 0; i < n; ++i) x[i] = y[i] = (Byte)(i*71);
    if (!equal(compare(a,PAGE,PAGE-n,b,PAGE,PAGE-n-slack,n),0)) return 3;
    for (int i = n-1; i >= 0; --i) {
        // Put many mismatches after this one, including the opposite order.
        x[i] = (i & 1) ? 0xff : 0;
        y[i] = 0x80;
        Word expected = (i & 1) ? 1 : ~0UL;
        if (!equal(compare(x,n,0,y,n,0,n),expected)) return 4;
        if (!equal(compare(y,n,0,x,n,0,n),0UL-expected)) return 5;
    }
    return 0;
}

static void write_word(Byte *p, Word v) {
    for (int j=0; j<8; ++j) p[j] = (Byte)(v >> (8*j));
}

// Exact endpoints catch overreads on the odd tail and before the first
// record. The independent insertion order includes keys above 2^63.
static int sort_edges(Byte *src, Byte *dst, int right) {
    Word expected[35];
    for (int width=1; width<=8; ++width) {
        Word mask=~0UL >> (8*(8-width));
        for (int n=0; n<=35; ++n) {
            Byte *input=right ? src-8*n : src;
            Byte *output=right ? dst-8*n : dst;
            for (int shape=0; shape<4; ++shape) {
                for (int i=0; i<n; ++i) {
                    Word key=(Word)(shape==0 ? i : shape==1 ? n-i : (n-i)/3);
                    if (shape==3) key=0x9e3779b97f4a7c15UL*(Word)(i+1);
                    Word row=(key & mask) | (((Word)i<<56) & ~mask);
                    write_word(input+8*i,row);
                    int j=i;
                    while (j>0 && (expected[j-1] & mask)>(row & mask)) {
                        expected[j]=expected[j-1];
                        --j;
                    }
                    expected[j]=row;
                }
                if (sort_words(output,8*n,0,input,8*n,0,n,width)) return 40;
                for (int i=0; i<n; ++i) {
                    for (int j=0; j<8; ++j) {
                        if (output[8*i+j]!=(Byte)(expected[i]>>(8*j))) return 41;
                    }
                }
            }
        }
    }
    return 0;
}

// A rejected block must restart at the last proven prefix. Overflow at
// its first or last word remains observable even if a later word cancels it.
static int wide_sums(void) {
    const Word pos[]={1,7,8,9,31,32,519,520,521,1031,1032,1033};
    const Word words=1035, size=8*words;
    for (Word pad=0; pad<16; ++pad) {
        Byte *p=a+PAGE-size-pad;
        for (Word sign=0; sign<2; ++sign) {
            Word edge=1UL<<32, limit=(1UL<<63)-sign, step=sign ? 1 : ~0UL;
            Word v=sign ? edge-1 : 0UL-edge;
            for (Word i=0; i<words; ++i) write_word(p+8*i,v);
            if (!equal(checked(p,size,0,size),v*words)) return 74;
            for (Word i=0; i<words; ++i) write_word(p+8*i,0);
            write_word(p,step);
            for (Word j=0; j<sizeof pos/sizeof *pos; ++j) {
                Word i=pos[j];
                write_word(p+8*i,limit);
                write_word(p+8*(i+1),0UL-step);
                Reply r=checked(p,size,0,size);
                if (r.status!=1 || r.bits!=0UL-75) return 75;
                write_word(p+8*i,limit-step);
                if (!equal(checked(p,size,0,size),limit-step)) return 76;
                write_word(p+8*i,0);
                write_word(p+8*(i+1),0);
            }
        }
    }
    return 0;
}

static int sums(int n, int slack) {
    Byte *p = a+PAGE-slack-n*8;
    Word total = 0;
    for (int i=0; i<n; ++i) {
        Word v = (i&1) ? 0UL-(Word)(13*i) : (Word)(i*53);
        total += v;
        write_word(p+i*8,v);
    }
    if (!equal(checked(a,PAGE,PAGE-slack-n*8,n*8),total)) return 6;
    if (!equal(modular(p,n*8,0,n*8),total)) return 7;
    for (int i=0; i<n; ++i) write_word(p+i*8,0);
    for (int i=1; i<n; ++i) {
        for (Word sign=0; sign<2; ++sign) {
            Word limit = (1UL<<63)-sign, step = sign ? 1 : ~0UL;
            write_word(p+8*(i-1),limit);
            write_word(p+8*i,step);
            if (i+1<n) write_word(p+8*(i+1),0UL-step);
            Reply r = checked(p,n*8,0,n*8);
            if (r.status!=1 || r.bits!=0UL-75) return 8;
            if (!equal(modular(p,n*8,0,n*8),i+1<n ? limit : limit+step)) return 9;
            write_word(p+8*(i-1),0);
            write_word(p+8*i,0);
            if (i+1<n) write_word(p+8*(i+1),0);
        }
    }
    return 0;
}

// Enumerate every match pattern through a full 16-byte mask, including
// the overlapping loads used for shorter spans on x86-64.
// The first page ends at edge on right-edge runs. Use a nonzero start
// there to distinguish absolute offsets from offsets within the slice.
extern Word skip_impl(Byte *, Word, Word, Word, Word, Word);
static int short_skips(Byte *edge, int right) {
    for (Word n=0; n<=16; ++n) {
        Word off=right ? PAGE-n : 0;
        Byte *base=right ? edge-PAGE : edge;
        for (Word mask=0; mask<(1UL<<n); ++mask) {
            Byte key=(Byte)(mask ^ (mask>>8));
            Word hits[17], count=0;
            for (Word i=0; i<n; ++i) {
                int match=(mask>>i)&1;
                base[off+i]=match ? key : (Byte)(key^255);
                if (match) hits[count++]=off+i;
            }
            hits[count]=off+n;
            for (Word k=0; k<=count; ++k)
                if (skip_impl(base,off+n,off,n,key,k)!=hits[k]) return 171;
        }
    }
    return 0;
}

// Compare every rank with recorded positions at both guard pages.
// Include all 128 hits, empty groups, partial tails and uneven lanes.
static int group_skips(Byte *edge, int right) {
    static const Word lengths[]={17,31,32,33,63,64,65,79,80,81,95,96,97,
                                 127,128,129,135,143,144,159,255,256,257,
                                 383,384,385,511,512,513};
    static const Word steps[]={0,1,2,3,7,8,9,16,17};
    for (Word j=0; j<sizeof lengths/sizeof *lengths; ++j) {
        Word n=lengths[j], off=right ? PAGE-n : 0;
        Byte *base=right ? edge-PAGE : edge;
        for (Word t=0; t<sizeof steps/sizeof *steps; ++t) {
            Word hits[514], count=0, step=steps[t];
            Byte key=(Byte)(n*17+t);
            for (Word i=0; i<n; ++i) {
                int match=step && (i+j)%step==0;
                base[off+i]=match ? key : (Byte)(key^255);
                if (match) hits[count++]=off+i;
            }
            hits[count]=off+n;
            for (Word k=0; k<=count; ++k)
                if (skip_impl(base,off+n,off,n,key,k)!=hits[k]) return 173;
            if (skip_impl(base,off+n,off,n,key,count+16)!=off+n) return 174;
        }
    }
    return 0;
}

static int decimals(Byte *edge, int right) {
    for (int sign=0; sign<2; ++sign) {
        Word value = 0;
        for (int n=1; n<=19; ++n) {
            int width = n+sign;
            Byte *p = right ? edge-width : edge;
            if (sign) p[0]='-';
            for (int i=0; i<n; ++i) p[sign+i]='1';
            value = value*10+1;
            if (!equal(decimal(p,width,0,width),sign ? 0UL-value : value)) return 11;
            for (int i=0; i<n; ++i) {
                p[sign+i]=255;
                Reply r = decimal(p,width,0,width);
                if (r.status!=1 || r.bits!=0UL-22) return 12;
                p[sign+i]='1';
            }
            // Vary every position so a shifted or repeated lane changes
            // the answer. On the right, pass a nonzero slice offset too.
            Word expected = 0;
            for (int i=0; i<n; ++i) {
                Word digit = (i*7+3)%10;
                p[sign+i] = '0'+digit;
                expected = expected*10+digit;
            }
            int offset = right ? 31 : 0;
            if (!equal(decimal(p-offset,width+offset,offset,width),
                       sign ? 0UL-expected : expected)) return 172;
            if (n==19) {
                for (int i=0; i<n; ++i) p[sign+i]='9';
                Reply overflow = decimal(p,width,0,width);
                if (overflow.status!=1 || overflow.bits!=0UL-75) return 173;
                for (int i=0; i<n; ++i) {
                    p[sign+i]=':';
                    Reply syntax = decimal(p,width,0,width);
                    if (syntax.status!=1 || syntax.bits!=0UL-22) return 174;
                    p[sign+i]='9';
                }
            }
        }
    }
    return 0;
}

// Sweep the block and mask boundaries with input and output against
// both guard pages. No byte may change on a late failure.
static int streams(Byte *src, Byte *dst, int right) {
    for (int n=1; n<=127; ++n) {
        int size=2*n+(n%19);
        Byte *input=right ? src-size : src;
        Byte *output=right ? dst-8*n : dst;
        for (int i=0; i<size-2*n; ++i) input[i]='0';
        for (int i=0; i<n; ++i) {
            input[size-2*n+2*i]='5';
            input[size-2*n+2*i+1]=255;
        }
        if (!equal(fields(output,n*8,0,input,size,0,size,255),n*8)) return 15;
        for (int i=0; i<n*8; ++i) if (output[i]!=(i%8 ? 0 : 5)) return 16;
        for (int i=0; i<n*8; ++i) output[i]=77;
        Reply r=fields(output,n*8-1,0,input,size,0,size,255);
        if (r.status!=1 || r.bits!=0UL-28) return 17;
        input[size-2]='-';
        r=fields(output,n*8,0,input,size,0,size,255);
        if (r.status!=1 || r.bits!=0UL-22) return 18;
        for (int i=0; i<n*8; ++i) if (output[i]!=77) return 19;
    }
    return 0;
}

// Sweep all lane positions and the scalar tails. Later hits remain in
// place to distinguish the first matching lane from any matching lane.
static int searches(Byte *edge, int right) {
    const Byte needles[] = {0, 1, 127, 128, 255};
    for (int n=1; n<=257; ++n) {
        Byte *start = right ? edge-n : edge;
        Word offset = right ? (Word)(PAGE-n) : 0;
        Byte *base = start-offset;
        for (int j=0; j<5; ++j) {
            Word target = needles[j];
            for (int i=0; i<n; ++i) start[i]=(Byte)(target+1);
            if (scan(base,offset+n,offset,n,target)!=offset+n) return 21;
            for (int i=n-1; i>=0; --i) {
                start[i]=target;
                if (scan(base,offset+n,offset,n,target)!=offset+i) return 22;
            }
        }
    }
    return 0;
}

// Exercise both sides of the long scan transition, all 64 possible
// round-down distances, and every bit position of a 128-byte group.
static Byte large[5*PAGE] __attribute__((aligned(PAGE)));
static int long_searches(void) {
    if (protect(large,PAGE,0) || protect(large+4*PAGE,PAGE,0)) return 24;
    Byte *base=large+PAGE;
    const Word size=3*PAGE;
    for (Word i=0; i<size; ++i) base[i]=3;
#ifdef __x86_64__
    Byte *state=dispatch+PAGE-1;
    state[-1]=83;
    if (scan(base,size,0,255,4)!=255 || *state) return 30;
    if (scan(base,size,0,256,3)!=0 || *state) return 31;
    if (scan_impl(base,size,0,size,4,(Byte *)0)!=size || *state) return 32;
    for (Byte step=3;step<=12;step+=3)
        if (scan(base,size,0,256,4)!=256 || *state!=COUNT_CALLS*step) return 107;
    if (!COUNT_CALLS && (scan(base,size,0,size,4)!=size || !*state)) return 128;
    if (scan(base,size,0,256,4)!=256 || (*state!=1 && *state!=2)) return 33;
    if (state[-1]!=83 || protect(dispatch,PAGE,1)) return 34;
    // A repeated call must load the established choice without writing it.
    if (scan(base,size,0,size,4)!=size) return 35;
#endif
    for (Word start=0; start<64; ++start) {
        Word n=size-start;
        Word key=(start & 1) ? 255 : 0;
        if (scan(base,size,start,n,key)!=size) return 25;
        Word end=start+64;
        Word aligned=end & ~63UL;
        Word positions[]={start,start+15,start+16,end-1,end,end+1,
                          aligned+63,aligned+64,aligned+127,size-1};
        for (Word i=0; i<sizeof positions/sizeof positions[0]; ++i) {
            Word p=positions[i];
            base[p]=key;
            if (scan(base,size,start,n,key)!=p) return 26;
            base[p]=3;
        }
        // Add an earlier hit with later hits still present.
        for (Word j=128; j>0; --j) {
            Word p=aligned+127+j;
            base[p]=key;
            if (scan(base,size,start,n,key)!=p) return 27;
        }
        for (Word j=128; j<256; ++j) base[aligned+j]=3;
    }
    // Group ends, both dispatch thresholds and all overlapping tail lengths.
    const Word boundaries[]={256,512,32768,131072};
    for (Word t=0; t<sizeof boundaries/sizeof boundaries[0]; ++t)
    for (Word n=boundaries[t]-65; n<=boundaries[t]+320; ++n) {
        Word offset=size-n;
        base[offset-1]=42;
        base[size-1]=42;
        if (scan(base,size,offset,n,42)!=size-1) return 28;
        base[offset-1]=3;
        base[size-1]=3;
        if (scan(base,size,offset,n,42)!=size) return 36;
        for (Word delta=1; delta<=128; ++delta) {
            base[size-delta]=42;
            if (scan(base,size,offset,n,42)!=size-delta) return 37;
            base[size-delta]=3;
        }
        base[n]=42;
        if (scan(base,size,0,n,42)!=n) return 29;
        base[n]=3;
    }
    return 0;
}

#ifdef __x86_64__
// A miss in the first 128 bytes can leave a probe for a later call.
// Reach both guards and check each remainder in a 64-byte group.
#ifndef SCAN_LIMIT
#define SCAN_LIMIT 8192
#endif
static int scan_cutoff(void) {
    const Word size=3*PAGE;
    Byte *base=large+PAGE;
    const Word starts[]={256,SCAN_LIMIT-64,SCAN_LIMIT};
    for (Word j=0;j<sizeof starts/sizeof *starts;++j)
    for (Word n=starts[j];n<starts[j]+64;++n)
    for (int edge=0;edge<2;++edge) {
        Word off=edge ? size-n : 0;
        Byte *x=base+off, state=0;
        Byte decision=dispatch[PAGE-1], fresh=n<SCAN_LIMIT ? COUNT_CALLS*3 : decision;
        if (scan_impl(base,off+n,off,n+1,42,&state)!=~0UL || state) return 101;
        if (scan_impl(base,off+n,off,n,42,&state)!=off+n || state!=fresh) return 102;
        for (Byte step=6;step<=12;step+=3)
            if (scan_impl(base,off+n,off,n,42,&state)!=off+n ||
                state!=(n<SCAN_LIMIT ? COUNT_CALLS*step : decision)) return 103;
        if (scan_impl(base,off+n,off,n,42,&state)!=off+n ||
            state!=(!COUNT_CALLS && n<SCAN_LIMIT ? 0 : decision)) return 114;
        Word stop=n<SCAN_LIMIT ? n : 2048-((Word)x & 15);
        const Word positions[]={63,64,65,127,128,129,191,192,
            stop-65,stop-64,stop-1,n-65,n-64,n-63,n-17,n-16,n-15,n-1};
        for (Word i=0;i<sizeof positions/sizeof *positions;++i) {
            Word at=positions[i];
            x[at]=x[n-1]=42;
            state=0;
            if (scan_impl(base,off+n,off,n,42,&state)!=off+at ||
                state!=(at<128 ? 0 : at<stop ? COUNT_CALLS*3 : decision)) return 104;
            if (scan_impl(base,off+n,off,n,42,(Byte *)0)!=off+at) return 105;
            state=1;
            if (scan_impl(base,off+n,off,n,42,&state)!=off+at || state!=1) return 106;
            x[at]=x[n-1]=3;
        }
    }
    return 0;
}

// A long search with a pending count can finish in the aligned
// prefix. Only the next full group or the fifth call requires a probe.
static int scan_prefix(void) {
    const Word size=3*PAGE;
    Byte *base=large+PAGE, decision=dispatch[PAGE-1];
    for (Word i=0;i<64;++i) {
        Word n=SCAN_LIMIT+i, off=size-n;
        Byte *x=base+off;
        Word stop=2048-((Word)x & 15);
        const Word positions[]={128,stop-129,stop-64,stop-1,stop,stop+1,stop+127,n-1};
        for (Word k=0;k<sizeof positions/sizeof *positions;++k)
        for (Word key=0;key<=255;key+=255) {
            Word at=positions[k];
            x[at]=x[n-1]=key;
            Byte state=0;
            for (Byte step=3;step<=15;step+=3) {
                Byte expected=decision;
                if (at<stop && !COUNT_CALLS) expected=0;
                else if (at<stop && step<15) expected=step;
                else if (at<192) expected=12;
                if (scan_impl(base,size,off,n,key,&state)!=off+at || state!=expected) return 126;
            }
            if (scan_impl(base,size,off,n,key,(Byte *)0)!=off+at) return 127;
            x[at]=x[n-1]=3;
        }
    }
    return 0;
}

// Exercise every key at both guard pages, with a second match at the
// end. A hit in the third group must preserve the previous update.
static int scan_keys(void) {
    const Word size=3*PAGE;
    Byte *base=large+PAGE;
    for (Word key=0;key<256;key++)
    for (Word edge=0;edge<2;edge++) {
        Word n=256+(key&63), off=edge ? size-n : 0;
        Byte *x=base+off;
        for (Word i=0;i<n;i++) x[i]=(Byte)(key^255);
        const Word positions[]={key%16,127,128+(key&63),192,193+(key%47),n-1};
        for (Word k=0;k<sizeof positions/sizeof *positions;k++) {
            Word at=positions[k];
            x[at]=x[n-1]=(Byte)key;
            for (Byte step=0;step<=9;step+=3) {
                Byte state=step, want=step+(at>=128 ? COUNT_CALLS*3 : 0);
                if (scan_impl(base,size,off,n,key,&state)!=off+at || state!=want) return 150;
            }
            x[at]=x[n-1]=(Byte)(key^255);
        }
        Byte pending=0;
        if (scan_impl(base,size,off,n,key,&pending)!=off+n || pending!=COUNT_CALLS*3)
            return 151;
        for (Word i=0;i<n;i++) x[i]=3;
    }
    return 0;
}

// Start with the last pending count. Force the shortest legal suffix
// against a guard page and vary the alignment and both matching lanes.
static int scan_third(void) {
    const Word size=3*PAGE;
    Byte *base=large+PAGE, decision=dispatch[PAGE-1];
    for (Word n=256;n<320;++n) {
        Word off=size-n;
        Byte *x=base+off;
        for (Word at=127;at<=192;++at)
        for (Word key=0;key<=255;key+=255) {
            Byte state=12;
            x[at]=x[at+1]=x[n-1]=key;
            if (scan_impl(base,size,off,n,key,&state)!=off+at ||
                state!=(at<192 ? 12 : decision)) return 148;
            x[at]=x[at+1]=x[n-1]=3;
            if (scan_impl(base,size,off,n,key,&state)!=size || state!=decision) return 149;
        }
    }
    return 0;
}

// Reuse the protected scan region and put the other operand between
// its own guards. Test both the first and the already classified call.
static Byte peer[5*PAGE] __attribute__((aligned(PAGE)));
static Byte vector_class;

static int vector_comparisons(Byte *left, Byte *right, Word size) {
    Byte state=3, decision=dispatch[PAGE-1];
    if (!equal(compare_impl(left,size,0,right,size,0,8192,&state),0) ||
        (state!=4 && (decision==2 || state!=1))) return 108;
    vector_class=state;
    // One low bit can disprove equality. A later byte of opposite
    // order must never decide the result, even across vector groups.
    for (Word i=0;i<256;++i)
    for (int edge=0;edge<2;++edge) {
        Word n=8192+i;
        Byte *x=left+(edge ? size-n : 0);
        Byte *y=right+(edge ? 0 : size-n);
        Word first=64-((Word)y & 63);
        Word positions[]={first+256+i,first+30*256+i,n-1};
        if (!equal(compare_impl(x,n,0,y,n,0,n,&state),0) || state!=vector_class) return 109;
        for (Word j=0;j<sizeof positions/sizeof *positions;++j) {
            Word k=positions[j];
            y[k]=129;
            if (!equal(compare_impl(x,n,0,y,n,0,n,&state),~0UL)) return 110;
            if (k+1<n) y[k+1]=127;
            if (!equal(compare_impl(y,n,0,x,n,0,n,&state),1) || state!=vector_class) return 111;
            y[k]=128;
            if (k+1<n) y[k+1]=128;
        }
    }
    if (scan_impl(left,size,0,256,42,&state)!=256 || state!=decision) return 112;
    state=vector_class;
    if (!equal(compare_impl(left,size,0,right,size,0,8191,&state),0) ||
        state!=decision) return 113;
    return 0;
}

// Every lane in the second group must return before probing or
// consuming an allowance. Opposite later bytes test address order.
static int second_group(Byte *left, Byte *right, Word size) {
    const Byte states[]={0,3,6,9,12,vector_class};
    const Word lengths[]={256,8191,8192,131072};
    for (Word i=0;i<sizeof lengths/sizeof *lengths;++i)
    for (Word at=64;at<128;++at) {
        Word n=lengths[i], off=size-n;
        Byte *x=left+off, *y=right;
        x[at]=x[at+2]=255;
        y[at+1]=255;
        x[at+1]=0;
        y[at+2]=0;
        for (Word k=0;k<sizeof states/sizeof *states;++k) {
            Byte b=states[k];
            if (scan_impl(left,size,off,n,255,&b)!=off+at || b!=states[k]) return 123;
            if (!equal(compare_impl(x,n,0,y,n,0,n,&b),1) || b!=states[k]) return 124;
            if (!equal(compare_impl(y,n,0,x,n,0,n,&b),~0UL) || b!=states[k]) return 125;
        }
        x[at]=x[at+1]=x[at+2]=y[at+1]=y[at+2]=128;
    }
    return 0;
}

// Check every right alignment and both sides of the first unchecked
// byte. Later opposite differences must never change the sign.
static int triple_prefix(Byte *left, Byte *right) {
    const Word lengths[]={255,256,319,320,321,383,384,385,4095,4096,4287,4288,8191,8192};
    for (Word i=0;i<sizeof lengths/sizeof *lengths;++i)
    for (Word j=0;j<16;++j) {
        Byte *x=left+15-j, *y=right+j;
        Word n=lengths[i], stop=320-j;
        Byte initial[]={0,3,6,9,12,vector_class};
        for (Word lane=0;lane<20;++lane) {
            Word at=lane<2 ? 127+lane : stop-18+lane;
            if (at>=n) continue;
            x[at]=255;
            if (at+1<n) y[at+1]=255;
            for (Word k=0;k<sizeof initial;++k) {
                Byte b=initial[k], expected=b;
                if (!b && n>=384 && at>=stop) expected=COUNT_CALLS*3;
                if (b>1 && n>=256 && at>=128) {
                    if (b==3 && n<8192) expected=COUNT_CALLS ? 6 : 3;
                    else expected=n<8192 ? dispatch[PAGE-1] : vector_class;
                }
                if (!equal(compare_impl(x,n,0,y,n,0,n,&b),1) || b!=expected) return 135;
            }
            x[at]=128;
            if (at+1<n) y[at+1]=128;
        }
    }
    return 0;
}

// The x86 sampler uses the vector address plus its first unequal lane.
// Check that private return convention at every possible first difference,
// including overlapping tails and both cold and classified feature bytes.
extern Word sample_lane(Byte *, Word, Byte *, Byte *);
static int sampled_offsets(void) {
    for (Word n=128; n<=1024; ++n) {
        Byte *x=a+PAGE-n, *y=b+PAGE-n-((n>>4)&15);
        for (Word i=0; i<n; ++i) x[i]=y[i]=(Byte)(i*71);
        for (Word i=n; i>0; --i) {
            y[i-1]^=255;
            Byte cold=0, narrow=1, cached=dispatch[PAGE-1];
            if (sample_lane(x,n,y,&cold)!=i-1) return 136;
            if (sample_lane(x,n,y,&narrow)!=i-1) return 137;
            if (sample_lane(y,n,x,&cached)!=i-1) return 138;
        }
    }
    return 0;
}

static int compare_cutoff(void) {
    const Word size=3*PAGE, threshold=131072;
    if (protect(peer,PAGE,0) || protect(peer+4*PAGE,PAGE,0)) return 100;
    Byte *left=large+PAGE, *right=peer+PAGE;
    for (Word i=0;i<size;++i) left[i]=right[i]=128;
    int result=vector_comparisons(left,right,size);
    if (!result) result=second_group(left,right,size);
    if (!result) result=triple_prefix(left,right);
    if (result) return result;
    for (Word n=threshold-16;n<=threshold+16;++n) {
        for (int edge=0;edge<2;++edge) {
            Byte *x=left+(edge ? size-n : 0), *y=right+(edge ? size-n : 0);
            Byte state=0;
            if (compare_impl(x,n,0,y,n,0,n+1,&state).status!=-1 || state) return 94;
            if (!equal(compare_impl(x,n,0,y,n,0,n,&state),0) ||
                state!=(n<threshold ? COUNT_CALLS*3 : vector_class)) return 95;
            if (!equal(compare_impl(x,n,0,y,n,0,n,&state),0) ||
                state!=(!COUNT_CALLS && n<threshold ? 0 : vector_class)) return 96;
            Word stop=4096-((Word)y & 15);
            const Word positions[]={63,64,127,128,191,192,255,256,447,448,
                stop-193,stop-128,stop-65,stop-64,stop-1,stop,stop+1,n-193,n-65,n-1};
            for (Word i=0;i<sizeof positions/sizeof *positions;++i) {
                Word at=positions[i];
                y[at]=255;
                if (at+1<n) y[at+1]=0;
                state=0;
                Word first=320-((Word)y & 15);
                Byte expected=at<first ? 0 : n<threshold ? COUNT_CALLS*3 : at<stop ? 0 : vector_class;
                if (!equal(compare_impl(x,n,0,y,n,0,n,&state),~0UL) ||
                    state!=expected) return 97;
                if (!equal(compare_impl(y,n,0,x,n,0,n,(Byte *)0),1)) return 98;
                state=1;
                if (!equal(compare_impl(x,n,0,y,n,0,n,&state),~0UL) || state!=1) return 99;
                y[at]=128;
                if (at+1<n) y[at+1]=128;
            }
        }
    }
    return 0;
}
#endif

// Force SSE2. Only the earliest vector may decide the answer, even
// when a later vector has its first differing bit in a lower lane.
static int retained_masks(Byte *x, Byte *y) {
#ifdef __x86_64__
    Byte state=1;
    for (Word i=0;i<1024;++i) x[i]=y[i]=0;
    for (Word shift=0;shift<16;++shift) {
        Word first=256;
        for (Word lane=0;lane<64;++lane) {
            Word at=first+lane, later=first+16*(lane/16+1);
            x[at]=255;
            y[later]=1;
            x[later+16]=255;
            if (!equal(compare_impl(x,1024,shift,y,1024,shift,768,&state),1) ||
                !equal(compare_impl(y,1024,shift,x,1024,shift,768,&state),~0UL)) return 133;
            if (scan_impl(x,1024,shift,768,255,&state)!=at || state!=1) return 134;
            x[at]=y[later]=x[later+16]=0;
        }
    }
#else
    (void)x;
    (void)y;
#endif
    return 0;
}

// Long comparisons start with the feature byte published by scan on
// a read-only page. Exercise the reverse direction with a fresh byte.
static int compare_state(Byte *x, Byte *y) {
#ifdef __x86_64__
    Byte state=0;
    if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,255,&state),0) || state) return 43;
    y[63]=1;
    if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,PAGE,&state),~0UL) || state) return 44;
    y[63]=0;
    if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,PAGE,(Byte *)0),0) || state) return 45;
    if (!COUNT_CALLS) {
        // A fresh bounded task never advances a pending count. A long
        // search can still publish its answer and the comparison reuses it.
        for (Word i=0;i<4;++i) {
            if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,PAGE,&state),0) || state) return 129;
            if (scan_impl(x,PAGE,0,8191,255,&state)!=8191 || state) return 130;
        }
        for (Word i=PAGE;i<4*PAGE;++i) large[i]=3;
        if (scan_impl(large+PAGE,3*PAGE,0,3*PAGE,42,&state)!=3*PAGE ||
            state!=dispatch[PAGE-1]) return 131;
        if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,PAGE,&state),0) ||
            state!=dispatch[PAGE-1]) return 132;
        return 0;
    }
    // Short scans and comparisons share the pending count. Neither
    // early answers nor rejected slices may advance it.
    for (Byte step=3;step<=6;step+=3) {
        if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,384,&state),0) || state!=step) return 46;
        if (scan_impl(x,PAGE,0,PAGE,0,&state) || state!=step) return 115;
        if (compare_impl(x,PAGE,0,y,PAGE,0,PAGE+1,&state).status!=-1 || state!=step) return 116;
        Byte pending=state;
        Byte expected=8192<SCAN_LIMIT ? step+3 : dispatch[PAGE-1];
        if (scan_impl(x,PAGE,0,8192,255,&pending)!=8192 || pending!=expected) return 117;
        pending=state;
        if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,8192,&pending),0) ||
            pending!=vector_class) return 118;
        pending=state;
        if (scan_impl(x,PAGE,0,8191,255,&pending)!=8191 ||
            pending!=step+3) return 119;
    }
    // Comparisons still probe after two deferrals, even if a search
    // has advanced the same byte further. An early hit preserves it.
    for (Byte step=6;step<=12;step+=3) {
        if (scan_impl(x,PAGE,0,PAGE,0,&state) || state!=step) return 143;
        Byte pending=state;
        if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,384,&pending),0) ||
            pending!=dispatch[PAGE-1]) return 144;
        pending=state;
        if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,8192,&pending),0) ||
            pending!=vector_class) return 145;
        if (scan_impl(x,PAGE,0,384,255,&pending)!=384 ||
            pending!=dispatch[PAGE-1]) return 146;
        if (step<12 && (scan_impl(x,PAGE,0,4096,255,&state)!=4096 ||
            state!=step+3)) return 147;
    }
    if (scan_impl(x,PAGE,0,PAGE,255,&state)!=PAGE || state!=dispatch[PAGE-1]) return 120;
    if (scan_impl(x,PAGE,0,8191,255,&state)!=8191 || state!=dispatch[PAGE-1]) return 121;
    for (Word n=8191; n<=8193; ++n) {
        state=0;
        if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,n,&state),0) ||
            state!=3) return 80;
        for (Byte step=6;step<=6;step+=3)
            if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,n,&state),0) ||
                state!=(n<8192 ? step : vector_class)) return 81;
        if (!equal(compare_impl(x,PAGE,0,y,PAGE,0,n,&state),0) ||
            state!=(n<8192 ? dispatch[PAGE-1] : vector_class)) return 122;
    }
#else
    (void)x;
    (void)y;
#endif
    return 0;
}

// Independent alignments, identical pointers and both overlap directions.
// The two marker bytes are the only nonzero data in these pages.
static int readonly_lex(void) {
    a[4010]=255;
    b[4010]=1;
    if (protect(a,PAGE,1) || protect(b,PAGE,1)) return 52;
    for (Word i=0; i<64; ++i) {
        for (Word j=0; j<64; ++j) {
            Word order=i<j ? ~0UL : 1;
            if (!equal(compare(a,PAGE,i,b,PAGE,j,4031),order)) return 53;
            if (!equal(compare(b,PAGE,j,a,PAGE,i,4031),0UL-order)) return 54;
            if (!equal(compare(a,PAGE,i,a,PAGE,j,4031),i==j ? 0 : order)) return 55;
            if (!equal(compare(b,PAGE,j,b,PAGE,i,4031),i==j ? 0 : 0UL-order)) return 56;
            if (!equal(compare(a,PAGE,i,b,PAGE,j,256+i+j),0)) return 57;
        }
    }
    if (protect(a,PAGE,3) || protect(b,PAGE,3)) return 58;
    a[4010]=b[4010]=0;
    return 0;
}

// Force the baseline on both sides of a guard. Each alignment must
// preserve the earliest mismatch across a restarted group and its tail.
static int narrow_lex(Byte *x, Byte *y, int right) {
    const Word lengths[]={
        8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,
        32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,
        56,57,58,59,60,61,62,63,64,65,79,80,81,95,96,97,127,128,129,
        143,144,145,159,160,161,175,176,177,191,192,193,207,208,209,223,224,
        225,239,240,241,255,256,257,319,320,321,383,384,385,447,448,449,
        511,512,513,639,640,641,4095,4096,4097
    };
    for (Word t=0; t<sizeof lengths/sizeof *lengths; ++t) {
        Word n=lengths[t];
        for (Word gap=0; gap<16; ++gap) {
            Byte *left=right ? x-n : x, *other=right ? y-n-gap : y+gap;
            for (Word i=0; i<n; ++i) left[i]=other[i]=(Byte)(i*173);
            Byte state=1;
            if (!equal(compare_impl(left,n,0,other,n,0,n,&state),0)) return 84;
            for (Word i=n; i>0; --i) {
                left[i-1]=(i&1) ? 0 : 255;
                other[i-1]=128;
                Word order=(i&1) ? ~0UL : 1;
                if (!equal(compare_impl(left,n,0,other,n,0,n,&state),order) ||
                    !equal(compare_impl(other,n,0,left,n,0,n,&state),0UL-order)) return 85;
            }
            if (state!=1) return 86;
        }
    }
    return 0;
}

// Interleave virgin and already classified calls on identical inputs.
// Move the first mismatch across the overlapping head, bridge and tail.
static int mixed_lex(Byte *x, Byte *y) {
    for (Word n=16; n<=385; ++n) {
        Word slack=(n*37)%64;
        Byte *left=x-n, *right=y-n-slack;
        for (Word i=0; i<n; ++i) left[i]=right[i]=(Byte)(n+29*i);
        for (Word i=0; i<=n; ++i) {
            Byte state=0;
            if (i<n) {
                left[i]=255;
                right[i]=0;
            }
            if (i+1<n) {
                left[i+1]=0;
                right[i+1]=255;
            }
            Word expected=i<n ? 1 : 0;
            if (!equal(compare_impl(a,PAGE,PAGE-n,b,PAGE,PAGE-n-slack,n,&state),expected))
                return 59;
#ifdef __x86_64__
            Word stop=320-((Word)right & 15);
            if (state!=(n>=384 && i>=stop ? COUNT_CALLS*3 : 0)) return 60;
#endif
            if (!equal(compare(right,n,0,left,n,0,n),0UL-expected)) return 61;
            if (!equal(compare_impl(left,n,0,right,n,0,n,(Byte *)0),expected)) return 62;
            if (i<n) left[i]=right[i]=(Byte)(n+29*i);
            if (i+1<n) left[i+1]=right[i+1]=(Byte)(n+29*(i+1));
        }
    }
    return 0;
}

static int wide_lex(Byte *x, Byte *y, int right) {
    // One slice abuts an inaccessible page. The other cycles through
    // all relative offsets mod 64. Swap operands for both signs.
    for (int n=194; n<=833; ++n) {
        Byte *a0=right ? x-n : x;
        unsigned stride=(n*59U)%64;
        Byte *b0=right ? y-n-stride : y+stride;
        for (int i=0; i<n; ++i) a0[i]=b0[i]=(Byte)(i*71);
        if (!equal(compare(a0,n,0,b0,n,0,n),0)) return 47;
        if (!equal(compare(b0,n,0,a0,n,0,n),0)) return 48;
        // Earlier differences must override all later ones, including
        // multiple unequal bytes in one vector or one 64-bit word.
        for (int i=n-1; i>=0; --i) {
            a0[i]=(i&1) ? 127 : 255;
            b0[i]=128;
            Word expected=(i&1) ? ~0UL : 1;
            if (!equal(compare(a0,n,0,b0,n,0,n),expected)) return 49;
            if (!equal(compare(b0,n,0,a0,n,0,n),0UL-expected)) return 50;
        }
    }
    return 0;
}

// End each slice directly before an inaccessible page. Sweep both
// directions and every vector tail, including overlapping slices.
static int differences(Byte *x, Byte *y) {
    if (sad_impl(x,0,0,y,0,0,1).status!=-1 ||
        sad_impl(x,1,0,y,0,0,1).status!=-1 ||
        sad_impl(x,1,~0UL,y,1,0,0).status!=-1 ||
        sad_impl(x,1,0,y,1,~0UL,0).status!=-1 ||
        sad_impl(x,1,0,y,1,0,~0UL).status!=-1) return 63;
    for (int n=0; n<=513; ++n) {
        Word expected=0, adjacent=0;
        for (int i=1; i<=n; ++i) {
            x[-i]=(Byte)(i*71);
            y[-i]=(Byte)(i*29);
            int d=x[-i]-y[-i];
            expected+=d<0 ? -d : d;
            if (i>1) {
                d=x[-i]-x[1-i];
                adjacent+=d<0 ? -d : d;
            }
        }
        if (!equal(sad_impl(a,PAGE,PAGE-n,b,PAGE,PAGE-n,n),expected) ||
            !equal(sad_impl(y-n,n,0,x-n,n,0,n),expected) ||
            !equal(sad_impl(x-n,n,0,x-n,n,0,n),0)) return 64;
        if (n && !equal(sad_impl(x-n,n,0,x-n,n,1,n-1),adjacent)) return 65;
    }
    return 0;
}

// Cover both directions of overlap and both orders of disjoint spans.
// The entire writable interval is checked against the original pattern.
#ifdef __x86_64__
Word copy_hint;
extern long copy_plain(Byte *, Word, Word, Byte *, Word, Word, Word);
#endif
extern long copy_impl(Byte *, Word, Word, Byte *, Word, Word, Word);
static Byte pattern(Word i) { return (Byte)(37*i+(i>>5)+(i>>12)); }

typedef long Move(Byte *, Word, Word, Byte *, Word, Word, Word);

static int check_move(Move *move, Byte *p, Word dst, Word src, Word n) {
    Word cap=n+(src>dst ? src : dst);
    for (Word i=0; i<cap; ++i) p[i]=pattern(i);
    if (move(p,cap,dst,p,cap,src,n)) return 66;
    for (Word i=0; i<cap; ++i) {
        Word pos=i>=dst && i-dst<n ? src+(i-dst) : i;
        if (p[i]!=pattern(pos)) return 67;
    }
    return 0;
}

static int shift(Byte *p, Word dst, Word src, Word n) {
    return check_move(copy_impl,p,dst,src,n);
}

#ifdef __x86_64__
// Force the first-destination path in both address orders and place
// the first or last byte against an inaccessible page. Check page and
// block boundaries including a final partial block of one byte.
static int tiled_moves(Byte *base, Byte *end) {
    const Word lengths[]={
        PAGE,PAGE+1,PAGE+4095,PAGE+4096,PAGE+4097,
        PAGE+8191,PAGE+8192,PAGE+8193,PAGE+12287,PAGE+12288,PAGE+12289,
        PAGE+16383,PAGE+16384,PAGE+16385,PAGE+32767,PAGE+32768
    };
    const Word upper=0x2719UL<<32;
    for (Word i=0; i<sizeof lengths/sizeof *lengths; ++i) {
        Word n=lengths[i];
        for (int j=0; j<4; ++j) {
            Byte *p=(j&1) ? end-2*n : base;
            Word dst=(j&2) ? n : 0, src=n-dst;
            unsigned off=(unsigned)((Word)(p+dst)-(Word)&copy_hint);
            copy_hint=upper|(off^1U);
            if (shift(p,dst,src,n) || copy_hint!=(upper|off)) return 139;
            p[src]^=1;
            p[src+n-1]^=2;
            if (copy_impl(p,2*n,dst,p,2*n,src,n) || copy_hint!=(upper|off)) return 140;
            if (p[dst]!=p[src] || p[dst+n-1]!=p[src+n-1]) return 141;
        }
        // A single byte of overlap must still select the ordered copy.
        copy_hint=upper;
        if (shift(base,0,n-1,n) || shift(end-2*n+1,n-1,0,n) ||
            copy_hint!=upper) return 142;
    }
    copy_hint=0;
    return 0;
}

// A null hint forces the baseline even on hosts with AVX. Place each
// end against a guard page and compare every byte in the writable span.
static int baseline_moves(Byte *base, Byte *end) {
    const Word gaps[]={1,7,15,31,63,96,127,128,129,173,257};
    for (Word n=0; n<=257; ++n) {
        for (Word i=0; i<sizeof gaps/sizeof *gaps; ++i) {
            Word d=gaps[i];
            if (check_move(copy_plain,base,0,d,n) || check_move(copy_plain,base,d,0,n) ||
                check_move(copy_plain,end-n-d,0,d,n) || check_move(copy_plain,end-n-d,d,0,n))
                return 83;
        }
    }
    return 0;
}
#endif

static int moves(void) {
    Byte *base=large+PAGE, *end=large+4*PAGE;
    // The preceding long scan protected the pages on either side.
    if (copy_impl(end,0,0,end,0,0,0) ||
        copy_impl(end,PAGE,1,end,PAGE,0,PAGE)!=-1 ||
        copy_impl(end,PAGE,0,end,PAGE,1,PAGE)!=-1 ||
        copy_impl(end,PAGE,~0UL,end,PAGE,0,1)!=-1 ||
        copy_impl(end,PAGE,0,end,PAGE,~0UL,1)!=-1 ||
        copy_impl(end,PAGE,0,end,PAGE,0,~0UL)!=-1) return 68;
#ifdef __x86_64__
    int tiled=tiled_moves(base,end);
    if (tiled) return tiled;
    if (baseline_moves(base,end)) return 83;
    if (copy_hint || shift(base,PAGE,0,PAGE)) return 71;
    Word offset=copy_hint;
    if (offset>>32 || shift(base,0,1,31) || shift(base,1,0,8192) ||
        shift(base,1,0,34) || shift(base,1,0,128) || shift(base,1,0,512) ||
        shift(base,0,1,128) || shift(base,0,1,767) ||
        copy_plain(base,512,1,base,512,0,257) || copy_hint!=offset) return 77;
    // Check dispatch on both sides of each tail boundary.
    Word charged=0;
    for (Word n=512; n<768; ++n) {
        if (n%64>=32) charged+=n;
        if (shift(base,1,0,n) || shift(base,0,1,n) ||
            copy_hint!=(offset|(charged<<32))) return 80;
    }
    copy_hint=offset;
    // Count both directions below the probe threshold. Reset every
    // 256 lengths so even two eligible copies stay below 512 KiB.
    const Word gaps[]={1,30,31,32,33,63,64,65,96,127,128,129,145,160,224};
    for (Word j=0; j<sizeof gaps/sizeof *gaps; ++j) {
        Word d=gaps[j];
        charged=0;
        for (Word n=32; n<768; ++n) {
            if (n%256==0) {
                charged=0;
                copy_hint=offset;
            }
            int eligible=d>=128 || n<=d+32 || (d%32==0 && n>=192) ||
                         (d>=32 && n>=576);
            if (eligible || (n>=512 && n%64>=32)) charged+=n;
            if (shift(base,d,0,n) || copy_hint!=(offset|(charged<<32))) return 81;
            if (eligible || n<128) charged+=n;
            if (shift(base,0,d,n) || copy_hint!=(offset|(charged<<32))) return 82;
        }
        copy_hint=offset;
    }
    // Stay 64 bytes below the threshold, then cross it in two steps.
    for (Word i=1; i<=64; ++i) {
        if (shift(base,3,0,8191) || copy_hint!=(offset|((i*8191)<<32))) return 78;
    }
    if (shift(base,0,1,32) || (copy_hint>>32)!=524288-32 ||
        shift(base,0,1,32) || (unsigned)copy_hint!=offset ||
        (copy_hint>>32!=0xfffffffe && copy_hint>>32!=0xffffffff)) return 79;
    Word hint=copy_hint;
    if (!hint || shift(base,PAGE,0,PAGE) || copy_hint!=hint) return 72;
    base[PAGE]=33;
    if (copy_plain(base,2*PAGE,0,base,2*PAGE,PAGE,PAGE) ||
        base[0]!=33 || copy_hint!=hint) return 73;
#endif
    for (Word n=0; n<=321; ++n) {
        for (Word gap=0; gap<33; ++gap) {
            Word pad=(gap+n)%32;
            if (shift(base,pad,pad+gap,n) || shift(base,pad+gap,pad,n) ||
                shift(end-n-gap,gap,0,n) || shift(end-n-gap,0,gap,n)) return 69;
        }
    }
    const Word sizes[]={
        161,162,187,193,255,256,257,383,384,385,391,392,393,399,400,401,431,432,433,447,448,449,511,512,513,
        767,768,769,895,896,897,1023,1024,1025,1151,1152,1153,4095,4096,4097,
        8191,8192,8193,PAGE-1,PAGE,PAGE+1,PAGE+4096,PAGE+4097
    };
    for (Word i=0; i<sizeof sizes/sizeof *sizes; ++i) {
        Word n=sizes[i];
        // Vary the distance through adjacency and a one-byte overlap.
        Word dist[]={1,17,31,32,33,63,64,65,96,127,128,129,145,4095,n-1,n,n+3};
        for (Word j=0; j<sizeof dist/sizeof *dist; ++j) {
            Word d=dist[j];
            if (shift(base,0,d,n) || shift(base,d,0,n) ||
                shift(end-n-d,0,d,n) || shift(end-n-d,d,0,n)) return 70;
        }
    }
    return 0;
}

static Byte reduction[11*PAGE] __attribute__((aligned(PAGE)));

static int modular_slice(Byte *base, Word capacity, Word start, Word n) {
    Word total=0;
    for (Word i=0;i<n;i+=8) {
        Word w=0;
        for (Word j=0;j<8;j++) w|=(Word)base[start+i+j]<<(8*j);
        total+=w;
    }
    return equal(modular(base,capacity,start,n),total);
}

static int long_sums(void) {
    Byte *base=reduction+PAGE;
    const Word size=9*PAGE, cutoff=8*PAGE;
    Byte *end=base+size;
    if (protect(reduction,PAGE,0) || protect(end,PAGE,0)) return 87;
    Word state=527;
    for (Word i=0;i<size;i++) {
        state=state*6364136223846793005UL+1;
        base[i]=state>>56;
    }
    if (protect(base,size,1)) return 88;
    // Both guarded edges, both group parities and every remainder at the cutoff.
    for (Word n=cutoff-136;n<=cutoff+136;n+=8) {
        if (!modular_slice(base,size,0,n)) return 89;
        if (!modular_slice(base,size,size-n,n)) return 90;
    }
    for (Word n=384;n<=640;n+=8) {
        if (!modular_slice(base,size,size-n,n)) return 93;
    }
    for (Word offset=0;offset<32;offset++) {
        Word n=cutoff+8*offset;
        if (!modular_slice(base,offset+n,offset,n)) return 91;
    }
    if (modular(end,cutoff+1,0,cutoff+1).status!=-1 ||
        modular(end,cutoff,1,cutoff).status!=-1 ||
        modular(end,cutoff,~0UL,cutoff).status!=-1) return 92;
    return 0;
}

int check(void) {
    int long_result=long_sums();
    if (long_result) return long_result;
    int large_result=long_searches();
    if (large_result) return large_result;
#ifdef __x86_64__
    int search=scan_cutoff();
    if (!search) search=scan_prefix();
    if (!search) search=scan_third();
    if (!search) search=scan_keys();
    if (search) return search;
    int cutoff=compare_cutoff();
    if (cutoff) return cutoff;
#endif
    int copied=moves();
    if (copied) return copied;
    int masks=retained_masks(a,b);
    if (masks) return masks;
    int state=compare_state(a,b);
    if (state) return state;
    int readonly=readonly_lex();
    if (readonly) return readonly;
    if (protect(a+PAGE,PAGE,0) || protect(b+PAGE,PAGE,0)) return 1;
    Byte *x = a+PAGE, *y = b+PAGE;
    int sad=differences(x,y);
    if (sad) return sad;
    if (sort_words(y,8,0,x,7,0,1,8)!=-22 || sort_words(y,7,0,x,8,0,1,8)!=-22 ||
        sort_words(y,8,0,x,8,0,1,0)!=-22 || sort_words(y,8,0,x,8,0,1,9)!=-22 ||
        sort_words(y,8,0,x,8,0,1UL<<61,1)!=-22 || sort_words(y,8,0,x,8,~0UL,0,1)!=-22 ||
        sort_words(y,8,~0UL,x,8,0,0,1)!=-22 || sort_words(y,0,0,x,0,0,0,1)) return 42;
    if (compare(x,256,0,y,255,0,256).status!=-1 ||
        compare(x,255,0,y,256,0,256).status!=-1 ||
        compare(x,256,0,y,256,0,~0UL).status!=-1 ||
        !equal(compare(x,0,0,y,0,0,0),0)) return 51;
    int cmp=narrow_lex(x,y,1);
    if (cmp) return cmp;
    cmp=mixed_lex(x,y);
    if (cmp) return cmp;
    cmp=wide_lex(x,y,1);
    if (cmp) return cmp;
    int sort_result=sort_edges(x,y,1);
    if (sort_result) return sort_result;
    if (scan(x,0,0,0,0)!=0 || scan(x,0,0,1,0)!=~0UL ||
        scan(x,0,1,0,0)!=~0UL || scan(x,1,0,1,256)!=~0UL ||
        scan(x,1,1,~0UL,0)!=~0UL) return 23;
    if (!equal(fields(y,0,0,x,0,0,0,10),0) ||
        fields(y,0,1,x,0,0,0,10).status!=-1 ||
        fields(y,0,0,x,1,1,1,10).status!=-1 ||
        fields(y,0,0,x,1,0,~0UL,10).status!=-1) return 20;
    Reply empty = decimal(x,0,0,0);
    if (empty.status!=1 || empty.bits!=0UL-22 ||
        decimal(x,0,0,1).status!=-1 || decimal(x,1,2,0).status!=-1 ||
        decimal(x,1,~0UL,1).status!=-1 || decimal(x,1,1,~0UL).status!=-1) return 13;
    for (int j=1; j<=16; ++j) {
        if (compare(x,0,0,y,j,0,j).status!=-1 || compare(x,j,0,y,0,0,j).status!=-1 ||
            compare(x,0,0,y,0,-j,0).status!=-1 || compare(x,0,-j,y,0,0,0).status!=-1 ||
            compare(x,0,0,y,0,0,-j).status!=-1 || checked(x,0,-j,0).status!=-1 ||
            modular(x,0,0,-j).status!=-1 || checked(x,0,0,j).status!=-1 ||
            modular(x,j,1,j).status!=-1) return 2;
        if (j%8 && (checked(x,j,0,j).status!=-1 || modular(x,j,0,j).status!=-1)) return 10;
    }
    for (int slack=0; slack<16; ++slack) {
        for (int n=0; n<=193; ++n) {
            int result = lex(n,slack);
            if (result) return result;
        }
        for (int n=0; n<=33; ++n) {
            int result = sums(n,slack);
            if (result) return result;
        }
    }
#ifdef __x86_64__
    int offsets=sampled_offsets();
    if (offsets) return offsets;
#endif
    int result = wide_sums();
    if (result) return result;
    result = short_skips(x,1);
    if (result) return result;
    result = group_skips(x,1);
    if (result) return result;
    result = decimals(x,1);
    if (result) return result;
    result = searches(x,1);
    if (result) return result;
    result = streams(x,y,1);
    if (result) return result;
    if (protect(a,PAGE,0) || protect(x,PAGE,3) ||
        protect(b,PAGE,0) || protect(y,PAGE,3)) return 14;
    result = narrow_lex(x,y,0);
    if (result) return result;
    result = wide_lex(x,y,0);
    if (result) return result;
    result = sort_edges(x,y,0);
    if (result) return result;
    result = searches(x,0);
    if (result) return result;
    result = streams(x,y,0);
    if (result) return result;
    result = short_skips(x,0);
    if (result) return result;
    result = group_skips(x,0);
    if (result) return result;
    return decimals(x,0);
}
