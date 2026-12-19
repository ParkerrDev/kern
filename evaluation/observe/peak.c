/* Peak resident memory of one program, in KiB, to the page.

   getrusage cannot give this for a small program. The kernel keeps a
   process's resident count in per-CPU counters and ru_maxrss reads them
   without summing, so it is short by up to one batch (256 KiB on a
   32-CPU machine) and reads zero for a program that never fills a batch.
   It also folds in the image that ran before exec, so a libc launcher
   puts its own half megabyte under every small program.

   This launcher has no libc, so that image is a few pages. It stops the
   program at its exit, while the address space still exists, and reads
   VmHWM, which the kernel sums exactly. The result is the larger of that
   and ru_maxrss, which still covers any child processes the program
   waited for. Tracing stops the program only at each exec and at exit. */
typedef long long i64;
struct timeval { i64 tv_sec, tv_usec; };
struct rusage {
    struct timeval ru_utime, ru_stime;
    long ru_maxrss, ru_ixrss, ru_idrss, ru_isrss, ru_minflt, ru_majflt, ru_nswap,
        ru_inblock, ru_oublock, ru_msgsnd, ru_msgrcv, ru_nsignals, ru_nvcsw, ru_nivcsw;
};
enum { READ = 0, WRITE = 1, OPEN = 2, CLOSE = 3, FORK = 57, EXECVE = 59, EXIT = 60,
       WAIT4 = 61, PTRACE = 101, TRACEME = 0, CONT = 7, SETOPTIONS = 0x4200,
       TRACEEXEC = 0x10, TRACEEXIT = 0x40, EVENT_EXIT = 6, SIGTRAP = 5, EINTR = 4 };

static long sys(long n, long a, long b, long c, long d) {
    long r;
    register long r10 __asm__("r10") = d;
    __asm__ volatile("syscall" : "=a"(r) : "a"(n), "D"(a), "S"(b), "d"(c), "r"(r10)
                     : "rcx", "r11", "memory");
    return r;
}

static char *number(char *p, unsigned long v) {
    char t[24];
    int n = 0;
    do t[n++] = '0' + v % 10; while (v /= 10);
    while (n) *p++ = t[--n];
    return p;
}

/* The VmHWM line of /proc/PID/status, or -1. */
static long high_water(long pid) {
    static char text[4096];
    char path[40] = "/proc/", *p = number(path + 6, pid);
    const char *tail = "/status", *key = "VmHWM:";
    while ((*p++ = *tail++)) {}
    long fd = sys(OPEN, (long)path, 0, 0, 0);
    if (fd < 0) return -1;
    long size = 0, got;
    while (size < (long)sizeof text - 1 &&
           (got = sys(READ, fd, (long)text + size, sizeof text - 1 - size, 0)) > 0) size += got;
    sys(CLOSE, fd, 0, 0, 0);
    text[size] = 0;
    for (long i = 0; i + 6 < size; i++) {
        int k = 0;
        while (k < 6 && text[i + k] == key[k]) k++;
        if (k < 6 || (i && text[i - 1] != '\n')) continue;
        long value = -1;
        for (i += 6; text[i] == ' ' || text[i] == '\t'; i++) {}
        for (; text[i] >= '0' && text[i] <= '9'; i++)
            value = (value < 0 ? 0 : value * 10) + text[i] - '0';
        return value;
    }
    return -1;
}

static int run(long argc, char **argv) {
    struct rusage usage;
    int status = 0;
    long seen = -1;
    if (argc < 2) return 1;
    long child = sys(FORK, 0, 0, 0, 0);
    if (child < 0) return 1;
    if (!child) {
        if (!sys(PTRACE, TRACEME, 0, 0, 0))
            sys(EXECVE, (long)argv[1], (long)(argv + 1), (long)(argv + argc + 1), 0);
        sys(EXIT, 127, 0, 0, 0);
    }
    int ready = 0;
    for (;;) {
        long result = sys(WAIT4, child, (long)&status, 0, (long)&usage);
        if (result == -EINTR) continue;
        if (result != child) return 1;
        if ((status & 0xff) != 0x7f) break;              /* not a stop: it ended */
        int signal = (status >> 8) & 0xff, event = status >> 16;
        if (event == EVENT_EXIT) {
            long now = high_water(child);
            if (now > seen) seen = now;
            signal = 0;
        } else if (event) {                              /* a later exec */
            signal = 0;
        } else if (signal == SIGTRAP && !ready) {        /* the stop after the first exec */
            if (sys(PTRACE, SETOPTIONS, child, 0, TRACEEXIT | TRACEEXEC)) return 1;
            ready = 1;
            signal = 0;
        }
        if (sys(PTRACE, CONT, child, 0, signal)) return 1;
    }
    if ((status & 0x7f) || ((status >> 8) & 0xff) == 127 || !ready) return 1;
    long peak = usage.ru_maxrss > seen ? usage.ru_maxrss : seen;
    char line[96], *p = line;
    const char *tag = "\nKERN_PEAK ";
    while (*tag) *p++ = *tag++;
    p = number(p, peak);
    *p++ = ' ';
    p = number(p, seen < 0 ? 0 : seen);
    *p++ = ' ';
    p = number(p, usage.ru_maxrss);
    *p++ = ' ';
    p = number(p, (status >> 8) & 0xff);
    *p++ = '\n';
    return sys(WRITE, 2, (long)line, p - line, 0) != p - line;
}

__attribute__((used)) static void enter(long argc, char **argv) {
    sys(EXIT, run(argc, argv), 0, 0, 0);
    for (;;) {}
}

__attribute__((naked)) void _start(void) {
    __asm__("mov (%rsp),%rdi\n lea 8(%rsp),%rsi\n and $-16,%rsp\n call enter\n");
}
