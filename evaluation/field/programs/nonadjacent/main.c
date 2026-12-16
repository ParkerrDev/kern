#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long a = 0;
  long b = 0;
  long i = 0;
  while (i < size) {
    long t = a + s[i] - 48;
    a = b;
    if (t > b) {
      b = t;
    }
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
