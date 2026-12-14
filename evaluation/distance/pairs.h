#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
    for (int i = 1; i < argc; ++i) {
        for (int j = i + 1; j < argc; ++j) {
            const char *a = argv[i], *b = argv[j];
            if (strlen(a) > 1024 || strlen(b) > 1024) return 2;
            int m = strlen(a), n = strlen(b);
            int d = m <= n ? PAIR(a, m, b, n) : PAIR(b, n, a, m);
            if (printf("%d\n", d) < 0) return 1;
        }
    }
    return 0;
}
