#include <stdio.h>
#include <string.h>

static long solve(const char *s) {
  long size = strlen(s);
  long i = 1;
  while (i < size) {
    const char *hit = memchr(s + i, s[0], size - i);
    i = hit ? hit - s : size;
    if (memcmp(s, s + i, size - i) == 0) {
      return size - i;
    }
    i++;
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
