#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long x = n;
  long v = 0;
  while (x > 1) {
    if (x % 2 != 0) {
      x = x * 3 + 1;
      v++;
    }
    x /= 2;
    v++;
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
