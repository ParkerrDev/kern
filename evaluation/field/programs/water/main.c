#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long left = 0;
  long right = size - 1;
  long lo = 0;
  long hi = 0;
  long v = 0;
  while (left <= right) {
    long x = s[left];
    long y = s[right];
    if (x < y) {
      if (x > lo) {
        lo = x;
      }
      v += lo - x;
      left++;
    } else {
      if (y > hi) {
        hi = y;
      }
      v += hi - y;
      right--;
    }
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
