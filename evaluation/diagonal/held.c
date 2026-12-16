#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long table[257];
  long half = size / 2;
  long width = size - half;
  long j = 0;
  while (j <= width) {
    table[j] = j;
    j++;
  }
  long base = half - 1;
  long i = 1;
  while (i <= half) {
    long diag = i - 1;
    long prev = i;
    char left = s[i - 1];
    j = 1;
    while (j <= width) {
      long old = table[j];
      if (s[base + j] != left) {
        diag++;
      }
      if (old + 1 < diag) {
        diag = old + 1;
      }
      if (prev + 1 < diag) {
        diag = prev + 1;
      }
      table[j] = diag;
      prev = diag;
      diag = old;
      j++;
    }
    i++;
  }
  return table[width];
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
