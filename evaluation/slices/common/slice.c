#define _GNU_SOURCE
#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long half = size / 2;
  long best = 0;
  long i = 0;
  while (i + best < half) {
    if (memmem(s + half, size - half, s + i, best + 1)) {
      best++;
    } else {
      i++;
    }
  }
  return best;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
