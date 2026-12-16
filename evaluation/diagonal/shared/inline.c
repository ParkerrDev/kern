#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; pos++) {
    const char *s = argv[pos];
    long n = strlen(s);
    if (n > 256)
      return 2;
    long table[256] = {0};
    long m = n / 2, prev = 0;
    for (long i = 0; i < m; i++) {
      long diag = i;
      prev = i + 1;
      for (long j = m; j < n; j++) {
        long old = table[j];
        diag -= s[j] == s[i];
        if (old < diag)
          diag = old + 1;
        if (diag < prev)
          prev = diag;
        table[j] = prev;
        diag = old;
      }
    }
    total += prev + n - m;
  }
  printf("%ld\n", total);
  return 0;
}
