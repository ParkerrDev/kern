#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long v = 0;
  long i = 1;
  while (i < size) {
    long j = 1;
    while ((j < i) && ((s[i] != s[j]) || (s[i - 1] != s[j - 1]))) {
      j++;
    }
    if (j == i) {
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
