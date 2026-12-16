#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long i = 1;
  while (i < size) {
    long j = i;
    while ((j < size) && (s[j] == s[j - i])) {
      j++;
    }
    if (j == size) {
      return i;
    }
    i++;
  }
  return size;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
