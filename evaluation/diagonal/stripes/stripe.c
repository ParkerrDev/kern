#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint64_t mask[256], up[256], down[256];

static long solve(const unsigned char *data, long n) {
  long m = n / 2;
  for (long j = m; j < n; j++) {
    up[j] = 1;
    down[j] = 0;
  }
  long i = 0;
  while (i < m) {
    memset(mask, 0, sizeof mask);
    long k = 0;
    while (i < m && k < 64) {
      mask[data[i]] |= UINT64_C(1) << k;
      k++;
      i++;
    }
    k--;
    uint64_t a = UINT64_MAX, b = 0;
    for (long j = m; j < n; j++) {
      uint64_t x = mask[data[j]], y = down[j];
      uint64_t v = x | b, t = x | y;
      uint64_t h = (((t & a) + a) ^ a) | t;
      uint64_t p = b | ~(h | a), q = a & h;
      uint64_t r = (p << 1) | up[j];
      a = (q << 1) | y | ~(v | r);
      b = r & v;
      up[j] = (p >> k) & 1;
      down[j] = (q >> k) & 1;
    }
  }
  long score = m;
  for (long j = m; j < n; j++)
    score += (long)up[j] - (long)down[j];
  return score;
}

int main(int argc, char **argv) {
  long total = 0;
  for (int i = 1; i < argc; i++) {
    size_t n = strlen(argv[i]);
    if (n > 256) return 2;
    total += solve((const unsigned char *)argv[i], n);
  }
  printf("%ld\n", total);
  return 0;
}
