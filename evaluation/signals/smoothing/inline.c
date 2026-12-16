#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; pos++) {
    const char *s = argv[pos];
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
  printf("%ld\n", total);
  return 0;
}
