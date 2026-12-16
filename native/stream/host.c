/* The loader supplies zeroed task storage. Session invocations share that
   storage within the process and reset the stream cursors on each call. */
typedef unsigned char Byte;
typedef __UINTPTR_TYPE__ Word;

struct Streams {
    Word runtime[4];
    Byte *input;
    Word length;
    Word consumed;
    Byte *output;
    Word capacity;
    Word produced;
};

_Static_assert(sizeof(struct Streams) == 80, "invalid stream layout");
_Static_assert(KERN_STORAGE >= sizeof(struct Streams), "missing stream header");
static _Alignas(16) union {
    struct Streams streams;
    Byte bytes[KERN_STORAGE];
} task;
static Byte input[KERN_INPUT + 1];
static Byte output[KERN_OUTPUT ? KERN_OUTPUT : 1];

extern int kern_stream(void *storage);

#if defined(_WIN32)

__declspec(dllimport) void *GetStdHandle(unsigned id);
__declspec(dllimport) int ReadFile(void *, void *, unsigned, unsigned *, void *);
__declspec(dllimport) int WriteFile(void *, const void *, unsigned, unsigned *, void *);
__declspec(dllimport) unsigned GetLastError(void);
__declspec(dllimport) __declspec(noreturn) void ExitProcess(unsigned status);

static long transfer(int fd, Byte *data, unsigned count) {
    unsigned done;
    if (fd == 0) {
        if (!ReadFile(GetStdHandle((unsigned)-10), data, count, &done, 0)) {
            /* A pipe closes with ERROR_BROKEN_PIPE. */
            return GetLastError() == 109 ? 0 : -1;
        }
    } else if (!WriteFile(GetStdHandle((unsigned)-11), data, count, &done, 0)) {
        return -1;
    }
    return (long)done;
}

#elif defined(__APPLE__)

typedef void (*Handler)(int);
extern Handler signal(int, Handler);
extern long read(int, void *, unsigned long);
extern long write(int, const void *, unsigned long);
extern int *__error(void);

static long transfer(int fd, Byte *data, unsigned count) {
    long done;
    do {
        done = fd == 0 ? read(fd, data, count) : write(fd, data, count);
    } while (done < 0 && *__error() == 4); /* EINTR */
    return done;
}

#elif defined(__linux__)

/* Linux entry points have no C startup or dynamic loader. */
#ifdef __x86_64__
enum { READ = 0, WRITE = 1, SIGACTION = 13, EXIT = 60 };

static long kernel(long op, long a, long b, long c, long d) {
    register long fourth __asm__("r10") = d;
    __asm__ volatile ("syscall" : "+a"(op)
                      : "D"(a), "S"(b), "d"(c), "r"(fourth)
                      : "rcx", "r11", "cc", "memory");
    return op;
}
#elif defined(__aarch64__)
enum { READ = 63, WRITE = 64, SIGACTION = 134, EXIT = 93 };

static long kernel(long op, long a, long b, long c, long d) {
    register long x0 __asm__("x0") = a;
    register long x1 __asm__("x1") = b;
    register long x2 __asm__("x2") = c;
    register long x3 __asm__("x3") = d;
    register long x8 __asm__("x8") = op;
    __asm__ volatile ("svc #0" : "+r"(x0)
                      : "r"(x1), "r"(x2), "r"(x3), "r"(x8)
                      : "cc", "memory");
    return x0;
}
#endif

static long transfer(int fd, Byte *data, unsigned count) {
    long done;
    do {
        done = kernel(fd == 0 ? READ : WRITE, fd, (long)data, count, 0);
    } while (done == -4); /* EINTR */
    return done;
}
#endif

#ifdef KERN_SESSION
/* All supported targets use little-endian 32-bit unsigned lengths.
   Accept EOF only between complete transactions. */
_Static_assert(sizeof(unsigned) == 4, "invalid session word");

static int exact(int fd, Byte *data, unsigned length, int allow_eof) {
    unsigned offset = 0;
    while (offset < length) {
        long n = transfer(fd, data + offset, length - offset);
        if (n <= 0)
            return n == 0 && offset == 0 && allow_eof ? 1 : 2;
        offset += (unsigned)n;
    }
    return 0;
}

static int run(void) {
    for (;;) {
        unsigned length;
        int read_status = exact(0, (Byte *)&length, sizeof(length), 1);
        if (read_status)
            return read_status == 1 ? 0 : read_status;
        if (length > KERN_INPUT || exact(0, input, length, 0))
            return 2;
        task.streams.input = input;
        task.streams.length = length;
        task.streams.consumed = 0;
        task.streams.output = output;
        task.streams.capacity = KERN_OUTPUT;
        task.streams.produced = 0;
        int status = kern_stream(&task);
        if (status)
            return status;
        if (task.streams.produced > KERN_OUTPUT)
            return 2;
        unsigned size = (unsigned)task.streams.produced;
        if (exact(1, (Byte *)&size, sizeof(size), 0) || exact(1, output, size, 0))
            return 2;
    }
}
#else
#ifdef KERN_CHUNKS
_Static_assert(KERN_INPUT > 0, "missing chunk buffer");

/* Complete short reads before dispatch, so pipe fragmentation cannot
   change chunk boundaries. Carry output forward until EOF commits it. */
static int process(void) {
    task.streams.input = input;
    task.streams.output = output;
    task.streams.capacity = KERN_OUTPUT;
    int eof = 0;
    for (;;) {
        unsigned length = 0;
        while (!eof && length < KERN_INPUT) {
            long n = transfer(0, input + length, KERN_INPUT - length);
            if (n < 0)
                return 2;
            if (n == 0)
                eof = 1;
            length += (unsigned)n;
        }
        task.streams.length = length;
        task.streams.consumed = 0;
        int status = kern_stream(&task);
        if (status)
            return status;
        if (task.streams.consumed != length || task.streams.produced > KERN_OUTPUT)
            return 2;
        if (length == 0)
            return 0;
    }
}
#else
static int process(void) {
    /* Reading one extra byte distinguishes an exact fit from truncation. */
    unsigned length = 0;
    while (length < sizeof(input)) {
        long done = transfer(0, input + length, sizeof(input) - length);
        if (done < 0)
            return 2;
        if (done == 0)
            break;
        length += (unsigned)done;
    }
    if (length > KERN_INPUT)
        return 2;

    task.streams.input = input;
    task.streams.length = length;
    task.streams.output = output;
    task.streams.capacity = KERN_OUTPUT;
    return kern_stream(&task);
}
#endif

static int run(void) {
    int status = process();
    if (status)
        return status;
    Word size = task.streams.produced;
    if (size > KERN_OUTPUT)
        return 2;
    unsigned sent = 0;
    while (sent < size) {
        long done = transfer(1, output + sent, size - sent);
        if (done <= 0)
            return 2;
        sent += (unsigned)done;
    }
    return 0;
}
#endif

#if defined(_WIN32)
void start(void) {
    ExitProcess(run());
}
#elif defined(__APPLE__)
int main(void) {
    return signal(13, (Handler)1) == (Handler)-1 ? 2 : run();
}
#elif defined(__linux__)
#ifdef __x86_64__
__attribute__((force_align_arg_pointer))
#endif
__attribute__((noreturn)) void _start(void) {
    /* SIGPIPE becomes a write failure on both Unix hosts. */
    static const long ignore[4] = {1, 0, 0, 0};
    int status = kernel(SIGACTION, 13, (long)ignore, 0, 8) ? 2 : run();
    kernel(EXIT, status, 0, 0, 0);
    __builtin_unreachable();
}
#endif
