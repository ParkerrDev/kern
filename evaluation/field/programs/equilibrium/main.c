#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long right = 0;
  long i = 0;
  while (i < size) {
    right += s[i] - 48;
    i++;
  }
  long left = 0;
  i = 0;
  while (i < size) {
    long x = s[i] - 48;
    right -= x;
    if (left == right) {
      return i;
    }
    left += x;
    i++;
  }
  return -1;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
