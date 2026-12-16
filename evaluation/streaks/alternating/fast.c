#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long best = 0;
  long run = 0;
  unsigned char prev = 0;
  long i = 0;
  while (i < size) {
    unsigned char x = s[i] & 1;
    if (prev == x) {
      run = 0;
    }
    run++;
    if (run > best) {
      best = run;
    }
    prev = x;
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
