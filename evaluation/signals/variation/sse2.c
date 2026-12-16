#include <emmintrin.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
  long total = 0;
  for (int pos = 1; pos < argc; pos++) {
    const unsigned char *s = (const unsigned char *)argv[pos];
    long n = strlen(argv[pos]);
    long i = 1;
    __m128i sums = _mm_setzero_si128();
    for (; i + 15 < n; i += 16) {
      __m128i a = _mm_loadu_si128((const __m128i *)(s + i - 1));
      __m128i b = _mm_loadu_si128((const __m128i *)(s + i));
      sums = _mm_add_epi64(sums, _mm_sad_epu8(a, b));
    }
    total += _mm_cvtsi128_si64(sums);
    total += _mm_cvtsi128_si64(_mm_srli_si128(sums, 8));
    for (; i < n; i++)
      total += abs(s[i] - s[i - 1]);
  }
  printf("%ld\n", total);
  return 0;
}
