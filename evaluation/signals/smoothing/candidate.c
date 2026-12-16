#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long n = strlen(s);
  long v = 0;
  long last = s[0];
  long pair = 96;
  for (long i = 1; i < n; i++) {
    long x = s[i];
    long next = last + x;
    v += ((pair + next - 192) >> 2) * (i - 1);
    pair = next;
    last = x;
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
