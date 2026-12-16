#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long v = 0;
  long best = 0;
  long i = 0;
  while (i < size) {
    v += s[i] - 48;
    if (i >= 5) {
      v -= s[i - 5] - 48;
    }
    if ((i >= 4) && (v > best)) {
      best = v;
    }
    i++;
  }
  return best;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
