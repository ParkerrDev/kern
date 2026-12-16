#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; pos++) {
    const unsigned char *s = (const unsigned char *)argv[pos];
    long n = strlen(argv[pos]);
    for (long i = 1; i < n; i++)
      total += abs(s[i] - s[i - 1]);
  }
  printf("%ld\n", total);
  return 0;
}
