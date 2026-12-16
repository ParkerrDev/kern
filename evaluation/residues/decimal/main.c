#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long n = strlen(s);
  long a = 0, b = 1, last = 0;
  for (long i = 0; i < n; i++) {
    long x = s[i];
    long v = b;
    if (x == 48)
      b = 0;
    if (last >= 49 && last * 10 + x <= 554) {
      b += a;
      b %= 1000003;
    } else if (x == 48)
      return 0;
    a = v;
    last = x;
  }
  return b;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; i++)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
