#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc != 2) return 64;
    char *end;
    errno = 0;
    long x = strtol(argv[1], &end, 10);
    if (errno || *end || end == argv[1]) return 64;
    return printf("%ld\n", x < 0 ? 0 : x > 100 ? 100 : x) < 0;
}
