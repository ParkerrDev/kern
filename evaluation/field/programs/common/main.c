#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long half = size / 2;
  long best = 0;
  long i = 0;
  while (i < half) {
    long j = half;
    while (j < size) {
      long k = 0;
      while ((i + k < half) && (j + k < size) && (s[i + k] == s[j + k])) {
        k++;
      }
      if (k > best) {
        best = k;
      }
      j++;
    }
    i++;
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
