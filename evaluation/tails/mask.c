#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long ends = 0;
  long best = 0;
  long i = 0;
  while (i < size) {
    long place = 1L << (s[i] - '0');
    if (ends < place) {
      best++;
    }
    ends = (ends & (ends - place)) + place;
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
