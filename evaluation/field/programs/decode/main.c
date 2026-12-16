#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long a = 0;
  long b = 1;
  long i = 0;
  while (i < size) {
    long v = 0;
    if (s[i] != 48) {
      v = b;
    }
    if ((i > 0) && ((s[i - 1] == 49) || ((s[i - 1] == 50) && (s[i] <= 54)))) {
      v += a;
    }
    a = b;
    b = v % 1000003;
    i++;
  }
  return b;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
