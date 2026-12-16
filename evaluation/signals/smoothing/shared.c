#include <stdio.h>
#include <string.h>

static long total;

static void add(const char *s) {
  long n = strlen(s);
  long last = s[0];
  long pair = 96;
  for (long i = 1; i < n; i++) {
    long x = s[i];
    long next = last + x;
    total += ((pair + next - 192) >> 2) * (i - 1);
    pair = next;
    last = x;
  }
}

int main(int argc, char **argv) {
  for (int pos = 1; pos < argc; pos++)
    add(argv[pos]);
  printf("%ld\n", total);
  return 0;
}
