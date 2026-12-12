#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc != 4) return 64;
    int a = atoi(argv[1]), b = atoi(argv[2]), c = atoi(argv[3]);
    int lo = a < b ? a : b, hi = a < b ? b : a;
    int result = c < lo ? lo : c > hi ? hi : c;
    return printf("%d\n", result) < 0;
}
