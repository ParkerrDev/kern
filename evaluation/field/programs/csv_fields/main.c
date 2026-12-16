#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long quoted = 0;
  long v = 1;
  long i = 0;
  while (i < size) {
    if (s[i] == 34) {
      quoted = 1 - quoted;
    }
    if ((s[i] == 44) && (quoted == 0)) {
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
