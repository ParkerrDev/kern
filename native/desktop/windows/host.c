#include "../decimal.h"

typedef unsigned short Wide;

__declspec(dllimport) const Wide *GetCommandLineW(void);
__declspec(dllimport) void *GetStdHandle(unsigned id);
__declspec(dllimport) int WriteFile(void *handle, const void *data, unsigned size,
                                  unsigned *written, void *overlapped);
__declspec(dllimport) __declspec(noreturn) void ExitProcess(unsigned status);

extern int kern_run(const long long *args, long long *result);

_Static_assert(KERN_ARITY >= 0 && KERN_ARITY <= 32, "invalid Kern arity");

static const Wide *skip_space(const Wide *p) {
    while (*p == ' ' || *p == '\t')
        ++p;
    return p;
}

/* Skip the executable path when out is null. Only decimal arguments need
   narrowing. Backslashes and literal quotes cannot occur in a decimal. */
static const Wide *token(const Wide *p, long long *out) {
    static unsigned char word[32768]; /* One Windows command line, off stack. */
    unsigned length = 0;
    int quoted = 0;
    while (*p && (quoted || (*p != ' ' && *p != '\t'))) {
        Wide ch = *p++;
        if (ch == '"') {
            if (out && quoted && *p == '"')
                return 0;
            quoted = !quoted;
        } else if (out) {
            if (ch > 127 || length == sizeof(word))
                return 0;
            word[length++] = (unsigned char)ch;
        }
    }
    if (quoted || (out && !parse_word(word, length, out)))
        return 0;
    return skip_space(p);
}

static unsigned run(void) {
    long long args[KERN_ARITY ? KERN_ARITY : 1], result;
    const Wide *p = token(skip_space(GetCommandLineW()), 0);
    for (unsigned i = 0; i < KERN_ARITY; ++i) {
        if (!p || !*p)
            return 64;
        p = token(p, &args[i]);
    }
    if (!p || *p)
        return 64;

    int status = kern_run(args, &result);
    if (status)
        return status;

    unsigned char line[32];
    unsigned length = format_word(result, line), written;
    void *output = GetStdHandle((unsigned)-11); /* STD_OUTPUT_HANDLE */
    return !WriteFile(output, line, length, &written, 0) || written != length;
}

void start(void) {
    ExitProcess(run());
}
