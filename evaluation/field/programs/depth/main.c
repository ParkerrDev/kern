#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long depth = 0;
  long best = 0;
  long i = 0;
  while (i < size) {
    if (s[i] == 40) {
      depth++;
    } else {
      depth--;
    }
    if (depth < 0) {
      return -1;
    }
    if (depth > best) {
      best = depth;
    }
    i++;
  }
  if (depth != 0) {
    return -1;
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
