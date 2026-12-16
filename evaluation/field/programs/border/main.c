#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long k = size - 1;
  while (k > 0) {
    long i = 0;
    while ((i < k) && (s[i] == s[size - k + i])) {
      i++;
    }
    if (i == k) {
      return k;
    }
    k--;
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
