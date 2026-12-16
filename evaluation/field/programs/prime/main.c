#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  if (n < 2) {
    return 0;
  }
  long p = 2;
  while (p * p <= n) {
    if (n % p == 0) {
      return 0;
    }
    p++;
  }
  return 1;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(atol(argv[i]));
  printf("%ld\n", total);
  return 0;
}
