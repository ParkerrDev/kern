#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long edge = 0;
  long reach = 0;
  long v = 0;
  long i = 0;
  while (i + 1 < size) {
    long nextpos = i + s[i] - 48;
    if (nextpos > reach) {
      reach = nextpos;
    }
    if (i == edge) {
      if (reach == edge) {
        return -1;
      }
      v++;
      edge = reach;
    }
    i++;
  }
  return v;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
