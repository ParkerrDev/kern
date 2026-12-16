#include <stdio.h>
#include <string.h>
int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; pos++) {
    const char *s = argv[pos];
    long size = strlen(s);
    total += size;

    long i = 0;
    while (i < 2 * size) {
      long left = i / 2 - 1;
      long right = (i + 1) / 2;
      while (left >= 0 && right < size && s[left] == s[right]) {
        total++;
        left--;
        right++;
      }
      i++;
    }
  }
  printf("%ld\n", total);
  return 0;
}
