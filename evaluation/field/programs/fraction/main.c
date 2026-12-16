#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long a = n;
  long b = 997;
  long v = 0;
  while (b > 0) {
    v += a / b;
    long r = a % b;
    a = b;
    b = r;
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
