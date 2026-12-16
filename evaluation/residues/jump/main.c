#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long limit = 6 * n;
  long d = 1;
  while (d <= limit)
    d += (d + 5) / 6;
  return 7 * n - d;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; i++)
    total += solve(atol(argv[i]));
  printf("%ld\n", total);
  return 0;
}
