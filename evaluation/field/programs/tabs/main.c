#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long col = 0;
  long i = 0;
  while (i < size) {
    if (s[i] == 9) {
      col += 8 - (col % 8);
    } else {
      col++;
    }
    i++;
  }
  return col;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
