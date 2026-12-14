#include <stdio.h>
#include <stdlib.h>

static unsigned char data[1048576];

int main(int argc, char **argv) {
    if (argc != 3) return 1;
    long mode = atoi(argv[1]), seed = atoi(argv[2]), sum = 0;
    if (mode == 0) sum = seed;
    if (mode == 1) {
        sum = seed;
        for (int i = 0; i < 3000000; ++i) sum = sum * 48271 % 2147483647;
    }
    if (mode == 2) {
        for (long i = 1; i <= 150000; ++i) {
            long a = i + seed, b = 360360;
            while (b) {
                long r = a % b;
                a = b;
                b = r;
            }
            sum += a;
        }
    }
    if (mode == 3) {
        long n = 1000000 + seed;
        for (long i = 2; i <= n; ++i) {
            if (data[i]) continue;
            ++sum;
            for (long j = i*i; j <= n; j += i) data[j] = 1;
        }
    }
    if (mode == 4) {
        if (fread(data, 1, sizeof data, stdin) != sizeof data) return 1;
        long prev = seed;
        for (size_t i = 0; i < sizeof data; ++i) {
            sum += labs(data[i] - prev);
            prev = data[i];
        }
    }
    return printf("%ld\n", sum) < 0;
}
