#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long v = 0;
  long i = 1;
  while (i + 1 < size) {
    long x = (s[i - 1] + (2 * s[i]) + s[i + 1] - 192) / 4;
    v += i * x;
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
