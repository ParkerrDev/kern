#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; pos++) {
    long n = atol(argv[pos]);
    long v = 0;
    for (long i = 2; i <= n; i++) {
      v += 7;
      while (v >= i)
        v -= i;
    }
    total += v;
  }
  printf("%ld\n", total);
  return 0;
}
