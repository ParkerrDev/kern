#include "../decimal.h"

extern int kern_run(const long long *args, long long *result);
extern long write(int fd, const void *data, unsigned long length);

_Static_assert(KERN_ARITY >= 0 && KERN_ARITY <= 32, "invalid Kern arity");

int main(int argc, char **argv) {
    if (argc != KERN_ARITY + 1)
        return 64;

    long long args[KERN_ARITY ? KERN_ARITY : 1];
    for (int i = 1; i < argc; ++i) {
        const unsigned char *arg = (const unsigned char *)argv[i];
        unsigned length = 0;
        while (arg[length])
            ++length;
        if (!parse_word(arg, length, &args[i - 1]))
            return 64;
    }

    long long result;
    int status = kern_run(args, &result);
    if (status)
        return status;

    unsigned char line[32];
    unsigned length = format_word(result, line);
    return write(1, line, length) == length ? 0 : 1;
}
