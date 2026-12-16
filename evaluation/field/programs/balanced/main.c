#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long v = 0;
  long i = 0;
  while (i < size) {
    long j = i;
    long total = 0;
    while (j < size) {
      total += s[j] - 53;
      if (total == 0) {
        v++;
      }
      j++;
    }
    i++;
  }
  return v;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
