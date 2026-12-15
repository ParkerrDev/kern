// Compile together with count_matched.c so Clang can inline the counter.
#ifdef __cplusplus
extern "C"
#endif
void rows(const unsigned char *input, unsigned *output, unsigned count,
          unsigned mask, unsigned width, unsigned salt) {
    for (unsigned i = 0; i < count; ++i) {
        const unsigned size = width + ((i >> 4) & mask);
        const unsigned char key = (unsigned char)((i >> 11) + salt);
        output[i] = paired(input + (i & 15), size, key);
    }
}
