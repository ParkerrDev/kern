#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <sys/mman.h>
#include <unistd.h>

/* The compiler takes the end in RDI and the start in RSI. */
extern uint32_t host_checksum(const unsigned char *end, const unsigned char *start);

static uint32_t reference(const unsigned char *p, size_t n) {
    uint32_t crc = UINT32_MAX;
    for (size_t i = 0; i < n; i++) {
        crc ^= p[i];
        for (int j = 0; j < 8; j++)
            crc = (crc >> 1) ^ ((crc & 1) ? UINT32_C(0x82f63b78) : 0);
    }
    return ~crc;
}

int main(void) {
    const long page = sysconf(_SC_PAGESIZE);
    if (page < 4096 || page > 65536) return 1;
    const size_t size = (size_t)page;
    unsigned char *base = mmap(NULL, 3 * size, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (base == MAP_FAILED) return 2;
    unsigned char *data = base + size;
    if (mprotect(data, size, PROT_READ | PROT_WRITE)) return 3;
    for (size_t i = 0; i < size; i++) data[i] = (unsigned char)(i * 73 + i / 13);
    if (mprotect(data, size, PROT_READ)) return 4;
    for (size_t i = 0; i <= 256; i++) {
        const size_t lengths[] = {i, size - i};
        for (size_t j = 0; j < 2; j++) {
            const size_t n = lengths[j];
            const unsigned char *end = data + size;
            if (host_checksum(end, end - n) != reference(end - n, n)) return 5;
            if (host_checksum(data + n, data) != reference(data, n)) return 6;
        }
    }
    if (munmap(base, 3 * size)) return 7;
    puts("1028 guarded checksums passed");
    return 0;
}
