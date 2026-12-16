#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long low = 58;
  long best = 0;
  long i = 0;
  while (i < size) {
    long x = s[i];
    if (x < low) {
      low = x;
    }
    if (x - low > best) {
      best = x - low;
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
