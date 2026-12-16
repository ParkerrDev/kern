#include <stdio.h>
#include <string.h>
int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; pos++) {
    const char *s = argv[pos];
    long size = strlen(s);
    total += size;

    long i = 1, j = 1;
    while (j < size) {
      long left = i - 1;
      long right = j;
      while (left >= 0 && right < size && s[left] == s[right]) {
        total++;
        left--;
        right++;
      }
      long next = i + 1;
      i = j;
      j = next;
    }
  }
  printf("%ld\n", total);
  return 0;
}
