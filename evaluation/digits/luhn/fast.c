#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long v = 0;
  long i = size;
  while (i >= 2) {
    i -= 2;
    long d = s[i];
    v += s[i + 1] + 2 * d - 144 - 9 * ((d - 45) >> 3);
  }
  if (i == 1) {
    v += s[0] - 48;
  }
  return v % 10;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
