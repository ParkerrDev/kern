#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long table[257];
  long best = 0;
  long i = 0;
  while (i < size) {
    long v = 1;
    long j = 0;
    while (j < i) {
      if ((s[j] < s[i]) && (table[j] >= v)) {
        v = table[j] + 1;
      }
      j++;
    }
    table[i] = v;
    if (v > best) {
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
