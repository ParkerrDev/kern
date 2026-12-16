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
  long i = 1;
  while (i <= half) {
    long diag = table[0];
    table[0] = i;
    j = 1;
    while (j <= width) {
      long old = table[j];
      long v = diag;
      if (s[i - 1] != s[half + j - 1]) {
        v++;
      }
      if (old + 1 < v) {
        v = old + 1;
      }
      if (table[j - 1] + 1 < v) {
        v = table[j - 1] + 1;
      }
      table[j] = v;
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
