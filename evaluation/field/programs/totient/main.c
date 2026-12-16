#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long x = n;
  long v = n;
  long p = 2;
  while (p * p <= x) {
    if (x % p == 0) {
      v -= v / p;
      while (x % p == 0) {
        x /= p;
      }
    }
    p++;
  }
  if (x > 1) {
    v -= v / x;
  }
  return v;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(atol(argv[i]));
  printf("%ld\n", total);
  return 0;
}
