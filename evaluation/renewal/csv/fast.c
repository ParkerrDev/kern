#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long sep = 44;
  long v = 1;
  long i = 0;
  while (i < size) {
    long c = (unsigned char)s[i];
    if (c == 34) {
      sep = -sep;
    }
    if (c == sep) {
      v++;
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
