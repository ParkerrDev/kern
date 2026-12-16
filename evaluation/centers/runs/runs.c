#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long n = strlen(s);
  long v = 0;
  long i = 0;
  while (i < n) {
    char c = s[i];
    long r = i + 1;
    while (r < n && s[r] == c)
      r++;
    long width = r - i;
    v += width * (width + 1) / 2;
    long l = i - 1;
    i = r;
    while (l >= 0 && r < n && s[l] == s[r]) {
      v++;
      l--;
      r++;
    }
  }
  return v;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; pos++)
    total += solve(argv[pos]);
  printf("%ld\n", total);
  return 0;
}
