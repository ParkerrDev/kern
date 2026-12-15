// Link only the bytes extracted from the native task helper.
typedef unsigned char Byte;
typedef unsigned long Word;
enum { PAGE=4096, SIZE=PAGE*3 };
static Byte region[SIZE+2*PAGE] __attribute__((aligned(PAGE)));
static Byte feature;
extern long protect(Byte *, Word, Word);
extern Word pair(Byte *, Word, Word, Word, Word, Word, Word, Word, Byte *);

static Word reference(const Byte *p, Word n, Word gap, int left, int right, int mask) {
    for (Word i=0; i+gap<n; i++)
        if (((p[i]^left)&mask)==0 && ((p[i+gap]^right)&mask)==0) return i;
    return n;
}

static int edges(Byte *p) {
    const int gaps[]={0,1,2,15,16,17,31,32,33,127,255,256,4096};
    for (unsigned g=0; g<sizeof(gaps)/sizeof(int); g++) {
        int gap=gaps[g];
        for (int starts=0; starts<=67; starts++) {
            int n=starts+gap;
            for (int side=0; side<2; side++) {
                int from=side ? SIZE-n : 0;
                if (pair(p,SIZE,from,n,gap,'A','a',223,&feature)!=(Word)(from+n)) return 10;
                for (int i=0; i<starts; i++) {
                    int at=from+i;
                    p[at]='a';
                    p[at+gap]='A';
                    if (pair(p,SIZE,from,n,gap,'A','a',223,&feature)!=(Word)at) return 11;
                    p[at]=p[at+gap]=0;
                }
            }
        }
    }
    return 0;
}

int check(void) {
    Byte *p=region+PAGE;
    if (protect(region,PAGE,0) || protect(p+SIZE,PAGE,0)) return 1;
    if (pair(p,SIZE,0,SIZE,31,1,2,255,&feature)!=SIZE) return 2;
    if (pair(region,0,0,1,0,0,0,0,&feature)!=~0UL ||
        pair(p,SIZE,~0UL,4096,0,0,0,0,&feature)!=~0UL ||
        pair(p,SIZE,0,~0UL,0,0,0,0,&feature)!=~0UL ||
        pair(p,SIZE,0,0,~0UL,0,0,0,&feature)!=~0UL ||
        pair(p,SIZE,0,0,0,256,0,0,&feature)!=~0UL ||
        pair(p,SIZE,0,0,0,0,256,0,&feature)!=~0UL ||
        pair(p,SIZE,0,0,0,0,0,256,&feature)!=~0UL) return 3;
    if (pair(p,SIZE,SIZE,0,0,0,0,255,&feature)!=SIZE ||
        pair(p,SIZE,1,8192,0x7fffffffffffffffUL,0,0,0,&feature)!=8193) return 4;
    int failed=edges(p);
    if (failed) return failed;
    unsigned seed=9277;
    for (int i=0; i<SIZE; i++) {
        seed=seed*1664525U+1013904223U;
        p[i]=(Byte)(seed>>24);
    }
    for (int mask=0; mask<256; mask++) {
        for (int j=0; j<17; j++) {
            Word from=j*19, n=SIZE-from, gap=j*79;
            int a=p[SIZE-gap-1], b=p[SIZE-1];
            Word expected=from+reference(p+from,n,gap,a,b,mask);
            if (pair(p,SIZE,from,n,gap,a,b,mask,&feature)!=expected) return 20;
        }
    }
    return 0;
}
