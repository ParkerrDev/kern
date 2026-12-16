#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long x = n;
  long b = 37;
  long v = 1;
  while (x > 0) {
    if (x % 2 == 1) {
      v = v * b % 1000003;
    }
    b = b * b % 1000003;
    x /= 2;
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
