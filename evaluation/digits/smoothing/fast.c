#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long v = 0;
  long pair = 96;
  long i = 0;
  while (i < size - 1) {
    long next = s[i] + s[i + 1];
    v += i * ((pair + next - 192) >> 2);
    pair = next;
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
