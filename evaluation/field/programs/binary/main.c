#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long v = 0;
  long i = 0;
  while (i < size) {
    v = (v * 2 + s[i] - 48) % 7;
    i++;
  }
  if (v == 0) {
    return 1;
  }
  return 0;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
