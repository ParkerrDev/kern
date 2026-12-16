#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long v = 0;
  long i = 0;
  while (i < size) {
    if ((s[i] != 32) && ((i == 0) || (s[i - 1] == 32))) {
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
