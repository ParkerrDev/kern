#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long limit = 6 * n + 5;
  long d = 12;
  while (d <= limit)
    d += d / 6;
  return 7 * n + 5 - d;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; i++)
    total += solve(atol(argv[i]));
  printf("%ld\n", total);
  return 0;
}
