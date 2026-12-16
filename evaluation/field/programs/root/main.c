#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long lo = 0;
  long hi = n + 1;
  while (lo + 1 < hi) {
    long mid = (lo + hi) / 2;
    if (mid * mid <= n) {
      lo = mid;
    } else {
      hi = mid;
    }
  }
  return lo;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(atol(argv[i]));
  printf("%ld\n", total);
  return 0;
}
