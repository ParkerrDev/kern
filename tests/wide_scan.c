// Exercise the same machine code as the optimized task next to inaccessible pages.
typedef unsigned char Byte;
typedef unsigned long Word;
enum { PAGE=4096, SIZE=PAGE*5 };
typedef struct {
    Byte before[PAGE], data[SIZE], after[PAGE];
} Guard;
static Guard input __attribute__((aligned(PAGE)));
static Guard pattern __attribute__((aligned(PAGE)));
static Guard state __attribute__((aligned(PAGE)));
static Byte *const cache = state.data+SIZE-1;
extern long protect(Byte *, Word, Word);
extern Word occurrences(Byte *, Word, Word, Word, Word, Byte *);
extern Word search(Byte *, Word, Word, Word, Byte *, Word, Word, Word, Byte *);

static int guard(Guard *g) {
    return protect(g->before,PAGE,0) || protect(g->after,PAGE,0);
}

static int counts(void) {
    for (int i=0; i<SIZE; i++) input.data[i]=255;
    for (int group=0; group<=2; group++) {
        for (int skew=-129; skew<=129; skew++) {
            int n=8064*group+skew;
            if (n<0) continue;
            for (int end=0; end<2; end++) {
                Word offset=end ? SIZE-n : 0;
                if (occurrences(input.data,SIZE,offset,n,255,cache)!=(Word)n) return 10;
                if (occurrences(input.data,SIZE,offset,n,0,cache)!=0) return 11;
            }
        }
    }
    for (int i=0; i<SIZE; i++) input.data[i]=(Byte)(i*23);
    for (int skip=0; skip<=255; skip++) {
        Word expected=0;
        for (int i=skip; i<SIZE; i++) expected+=input.data[i]==0;
        if (occurrences(input.data,SIZE,skip,SIZE-skip,0,cache)!=expected) return 12;
    }
    return 0;
}

static int searches(void) {
    const int lengths[]={0,1,2,3,4,7,16,31,32,33,65,127,128,129,255,256,4095,4096,4097};
    for (unsigned k=0; k<sizeof(lengths)/sizeof(int); k++) {
        int n=lengths[k];
        int first=SIZE-n;
        for (int i=0; i<n; i++) input.data[first+i]=0;
        for (int w=0; w<=68; w++) {
            int begin=SIZE-w;
            for (int j=0; j<w; j++) pattern.data[begin+j]=0;
            // Clear the first, middle and last anchors on false candidates.
            if (w) pattern.data[begin+(w>=4 ? 1 : w-1)]=1;
            Word absent=w ? SIZE : first;
            if (search(input.data,SIZE,first,n,pattern.data,SIZE,begin,w,cache)!=absent) return 20;
            if (!w || w>n) continue;
            for (int lane=0; lane<33 && lane+w<=n; lane++) {
                int pos=SIZE-w-lane;
                int bit=pos+(w>=4 ? 1 : w-1);
                input.data[bit]=1;
                if (search(input.data,SIZE,first,n,pattern.data,SIZE,begin,w,cache)!=(Word)pos) return 21;
                input.data[bit]=0;
            }
        }
    }
    // End both slices at protected pages. Exercise every partial window,
    // including false candidates with a matching prefix and all anchors.
    for (int starts=1; starts<=47; starts++) {
        for (int w=1; w<=16; w++) {
            int n=starts+w-1, first=SIZE-n, begin=SIZE-w;
            for (int i=first; i<SIZE; i++) input.data[i]=0;
            for (int i=begin; i<SIZE; i++) pattern.data[i]=0;
            for (int marker=0; marker<w; marker+=w>5 ? w-2 : w) {
                pattern.data[begin+marker]=1;
                if (search(input.data,SIZE,first,n,pattern.data,SIZE,begin,w,cache)!=SIZE) return 23;
                for (int pos=first; pos<=begin; pos++) {
                    input.data[pos+marker]=1;
                    if (search(input.data,SIZE,first,n,pattern.data,SIZE,begin,w,cache)!=(Word)pos) return 24;
                    input.data[pos+marker]=0;
                }
                pattern.data[begin+marker]=0;
            }
        }
    }
    // Include overlapping occurrences and a needle that aliases the haystack.
    for (int i=0; i<SIZE; i++) input.data[i]=(Byte)(i%131);
    for (int i=0; i<256; i++) {
        Word expected=i%131;
        if (search(input.data,SIZE,0,SIZE,input.data,SIZE,i,245,cache)!=expected) return 22;
    }
    return 0;
}

static int triples(void) {
    Byte *a=input.data, *b=pattern.data;
    int off=SIZE-3;
    b[off]=1; b[off+1]=2; b[off+2]=3;
    // Put the last valid load against the guard page. Check every
    // first-hit position and both sides of the 128-start threshold.
    for (int n=127; n<=265; n++) {
        int start=SIZE-n;
        for (int i=start;i<SIZE;i++) a[i]=0;
        if (search(a,SIZE,start,n,b,SIZE,off,3,cache)!=SIZE) return 30;
        for (int i=start;i<=SIZE-3;i++) {
            a[i]=1; a[i+1]=2; a[i+2]=3;
            if (search(a,SIZE,start,n,b,SIZE,off,3,cache)!=(Word)i) return 31;
            a[i]=0; a[i+1]=0; a[i+2]=0;
        }
    }
    // False endpoint pairs before two true hits in different lanes.
    for (int i=0;i<511;i++) a[i]=0;
    a[17]=a[139]=a[253]=a[409]=1;
    a[19]=a[141]=a[255]=a[411]=3;
    a[254]=a[410]=2;
    if (search(a,SIZE,0,511,b,SIZE,off,3,cache)!=253) return 32;
    if (search(a,SIZE,0,511,a,SIZE,409,3,cache)!=253) return 33;
    return 0;
}

int check(void) {
    if (guard(&input) || guard(&pattern) || guard(&state)) return 1;
    Byte *a=input.data, *b=pattern.data;
    if (occurrences(a,SIZE,0,4095,0,cache)!=4095 || *cache) return 2;
    if (search(a,SIZE,0,4096,b,SIZE,0,1,cache)!=0) return 3;
    Byte choice=*cache;
    if (choice!=1 && choice!=2) return 4;
    for (int initial=0; initial<=12; initial++) {
        if (initial==2 && choice==1) continue;
        *cache=initial;
        if (occurrences(a,SIZE,1,SIZE-1,0,cache)!=SIZE-1) return 5;
        if (*cache!=(initial==1 ? 1 : choice)) return 6;
    }
    if (occurrences(input.after,0,0,4096,1,cache)!=~0UL ||
        occurrences(a,SIZE,~0UL,4096,0,cache)!=~0UL ||
        occurrences(a,SIZE,0,4096,256,cache)!=~0UL) return 7;
    if (search(input.after,0,0,4096,b,SIZE,0,1,cache)!=~0UL ||
        search(a,SIZE,0,4096,pattern.after,0,0,1,cache)!=~0UL ||
        search(a,SIZE,0,4096,b,SIZE,~0UL,1,cache)!=~0UL) return 8;
    int fail=counts();
    if (fail) return fail;
    fail=searches();
    if (fail) return fail;
    fail=triples();
    return fail ? fail : 100+choice;
}
