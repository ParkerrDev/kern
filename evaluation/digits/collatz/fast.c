#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i) {
    long x = atol(argv[i]);
    while (x > 1) {
      if ((x & 1) != 0) {
        x = 3 * x + 1;
        total++;
      }
      x >>= 1;
      total++;
    }
  }
  printf("%ld\n", total);
  return 0;
}
