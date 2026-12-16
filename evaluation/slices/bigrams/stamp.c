#include <stdio.h>
#include <string.h>

static long seen[65536];

int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; ++pos) {
    const unsigned char *s = (const unsigned char *)argv[pos];
    long size = strlen(argv[pos]);
    for (long i = 1; i < size; ++i) {
      long key = s[i - 1] * 256 + s[i];
      if (seen[key] != pos) {
        seen[key] = pos;
        total++;
      }
    }
  }
  printf("%ld\n", total);
  return 0;
}
