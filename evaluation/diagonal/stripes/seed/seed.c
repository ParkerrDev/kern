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
    long stop = i + 64;
    if (m < stop) stop = m;
    while (i < stop) {
      mask[data[i]] |= UINT64_C(1) << (i & 63);
      i++;
    }
    long k = (i - 1) & 63;
    uint64_t a = UINT64_MAX, b = 0;
    for (long j = m; j < n; j++) {
      uint64_t y = down[j];
      uint64_t x = mask[data[j]] | y | b;
      uint64_t h = (((x & a) + a) ^ a) | x;
      uint64_t p = b | ~(h | a), q = a & h;
      uint64_t r = (p << 1) | up[j];
      a = (q << 1) | y | ~(x | r);
      b = r & x;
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
