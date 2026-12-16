#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long run = 0;
  long best = 0;
  long i = 0;
  while (i < size) {
    if ((i > 0) && (s[i] % 2 != s[i - 1] % 2)) {
      run++;
    } else {
      run = 1;
    }
    if (run > best) {
      best = run;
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
