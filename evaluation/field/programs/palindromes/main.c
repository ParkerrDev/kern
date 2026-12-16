#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long v = 0;
  long i = 0;
  while (i < 2 * size) {
    long left = i / 2;
    long right = (i + 1) / 2;
    while ((left >= 0) && (right < size) && (s[left] == s[right])) {
      v++;
      left--;
      right++;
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
