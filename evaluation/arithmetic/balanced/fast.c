#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
  long total = 0;
  long count[2305];
  for (int pos = 1; pos < argc; ++pos) {
    const char *s = argv[pos];
    long size = strlen(s);
    memset(count, 0, (9 * size + 1) * sizeof(long));
    long sum = 5 * size;
    for (long i = 0; i < size; ++i) {
      count[sum]++;
      sum += s[i] - 53;
      total += count[sum];
    }
  }
  printf("%ld\n", total);
  return 0;
}
