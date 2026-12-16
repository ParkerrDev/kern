#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long a = 0;
  long b = 1;
  long i = 0;
  while (i < n) {
    long t = (a + b) % 1000003;
    a = b;
    b = t;
    i++;
  }
  return a;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(atol(argv[i]));
  printf("%ld\n", total);
  return 0;
}
