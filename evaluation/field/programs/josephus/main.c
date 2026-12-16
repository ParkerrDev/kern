#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long i = 2;
  long v = 0;
  while (i <= n) {
    v = (v + 7) % i;
    i++;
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
