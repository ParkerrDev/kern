#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long best = 0;
  long i = 1;
  while (i < size) {
    long j = 0;
    while ((j < size) && (s[(i + j) % size] == s[(best + j) % size])) {
      j++;
    }
    if ((j < size) && (s[(i + j) % size] < s[(best + j) % size])) {
      best = i;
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
