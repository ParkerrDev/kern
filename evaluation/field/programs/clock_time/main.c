#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  if ((size != 5) || (s[2] != 58)) {
    return -1;
  }
  long h = (s[0] - 48) * 10 + s[1] - 48;
  long m = (s[3] - 48) * 10 + s[4] - 48;
  if ((h >= 24) || (m >= 60)) {
    return -1;
  }
  return h * 60 + m;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
