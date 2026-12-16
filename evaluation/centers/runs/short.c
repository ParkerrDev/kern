#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; pos++) {
    const char *s = argv[pos];
    long size = strlen(s);
    long i = 0;
    while (i < size) {
      long left = i - 1;
      long right = i;
      while (right < size && s[i] == s[right]) {
        right++;
        total += right - i;
      }
      i = right;
      while (left >= 0 && right < size && s[left] == s[right]) {
        total++;
        left--;
        right++;
      }
    }
  }
  printf("%ld\n", total);
  return 0;
}
