#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; ++i) {
    long n = atol(argv[i]);
    total += n - 3 * (2 * n / 7);
  }
  printf("%ld\n", total);
  return 0;
}
