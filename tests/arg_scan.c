// Standalone test harness. The driver links the actual task adapter bytes.
// Both test regions end immediately before inaccessible pages.
typedef unsigned char Byte;
enum { PAGE = 65536, LIMIT = 8192 };
static Byte input[2*PAGE] __attribute__((aligned(PAGE)));
static Byte output[2*PAGE] __attribute__((aligned(PAGE)));
static long argv_block[3] = {1, 0, 0};
extern long scan(long, Byte *, long, long *);
extern long protect(Byte *, long, long);

static int exercise(int length, int slack) {
    Byte *src = input + PAGE - length - 1 - slack;
    argv_block[1] = (long)src;
    for (int i = 0; i < length; ++i) src[i] = 1 + (i*73 % 255);
    src[length] = 0;
    for (int i = 1; i <= slack; ++i) src[length+i] = i % 3 ? 255 : 0;
    int caps[] = {0, length ? length-1 : 0, length, length+1, length+17};
    for (unsigned j = 0; j < sizeof caps / sizeof *caps; ++j) {
        int cap = caps[j];
        Byte *dst = output + PAGE - cap;
        for (int i = -1; i < cap; ++i) dst[i] = 204;
        int accepted = length <= cap;
        long got = scan(0, dst, cap, argv_block);
        if (got != (accepted ? length : -7)) return 3;
        if (dst[-1] != 204) return 4;
        for (int i = 0; i < cap; ++i) {
            if (dst[i] != (accepted && i < length ? src[i] : 204)) return 5;
        }
    }
    return 0;
}

int check(void) {
    if (protect(input+PAGE, PAGE, 0) || protect(output+PAGE, PAGE, 0)) return 1;
    if (scan(-1, output, 1, argv_block) != -22 || scan(1, output, 1, argv_block) != -22 ||
        scan(0, output, -1, argv_block) != -22 || scan(0, (Byte *)-2L, 4, argv_block) != -22)
        return 2;
    for (int slack = 0; slack < 16; ++slack) {
        for (int n = 0; n <= 96; ++n) {
            int err = exercise(n, slack);
            if (err) return err;
        }
        for (int n = 256; n <= LIMIT; n *= 2) {
            for (int extra = -1; extra <= 1; ++extra) {
                int err = exercise(n+extra, slack);
                if (err) return err;
            }
        }
    }
    return 0;
}
