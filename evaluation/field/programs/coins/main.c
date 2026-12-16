#include <stdio.h>
#include <stdlib.h>

static long solve(long n) {
  long table[257];
  table[0] = 0;
  long i = 1;
  while (i <= n) {
    long v = table[i - 1] + 1;
    if ((i >= 4) && (table[i - 4] + 1 < v)) {
      v = table[i - 4] + 1;
    }
    if ((i >= 7) && (table[i - 7] + 1 < v)) {
      v = table[i - 7] + 1;
    }
    table[i] = v;
    i++;
  }
  return table[n];
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(atol(argv[i]));
  printf("%ld\n", total);
  return 0;
}
