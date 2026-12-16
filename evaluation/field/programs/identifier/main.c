#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  if (size == 0) {
    return 0;
  }
  long i = 0;
  while (i < size) {
    long x = s[i];
    if ((x != 95) && ((x < 97) || (x > 122)) &&
        ((i == 0) || (x < 48) || (x > 57))) {
      return 0;
    }
    i++;
  }
  return 1;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i)
    total += solve(argv[i]);
  printf("%ld\n", total);
  return 0;
}
