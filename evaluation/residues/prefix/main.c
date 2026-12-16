#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long n = strlen(s);
  long a = 0, b = 1, last = 0;
  for (long i = 0; i < n; i++) {
    long x = s[i];
    long v = b;
    if (x == 48) {
      if (last < 49 || last > 50)
        return 0;
      v = 0;
    }
    if (last == 49 || (last == 50 && x <= 54))
      v += a;
    if (v >= 1000003)
      v -= 1000003;
    a = b;
    b = v;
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
