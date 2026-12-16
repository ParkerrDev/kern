#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long parts = 0;
  long v = 0;
  long width = 0;
  long i = 0;
  while (i < size) {
    if (s[i] == 46) {
      if (width == 0) {
        return 0;
      }
      parts++;
      width = 0;
      v = 0;
    } else {
      if ((width > 0) && (v == 0)) {
        return 0;
      }
      width++;
      v = v * 10 + s[i] - 48;
      if (v > 255) {
        return 0;
      }
    }
    i++;
  }
  if ((width > 0) && (parts == 3)) {
    return 1;
  }
  return 0;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
