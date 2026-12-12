// External CUDA C++ comparator. All device inputs are validated on the host.
#include <stdint.h>

extern "C" __global__ void vector_add(const int32_t *a, const int32_t *b,
                                      int32_t *out, unsigned n) {
    const unsigned i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < n) out[i] = a[i] + b[i];
}

extern "C" __global__ void bounded_reduction(const int32_t *in, int32_t *out, unsigned n) {
    __shared__ int32_t tile[256];
    const unsigned t = threadIdx.x;
    const unsigned i = blockIdx.x * 256 + t;
    tile[t] = i < n ? in[i] : 0;
    __syncthreads();
    for (unsigned gap = 128; gap; gap /= 2) {
        if (t < gap) tile[t] += tile[t + gap];
        __syncthreads();
    }
    if (t == 0) out[blockIdx.x] = tile[0];
}

extern "C" __global__ void prefix_scan(const int32_t *in, int32_t *out,
                                       int32_t *totals, unsigned n) {
    __shared__ int32_t tile[256];
    const unsigned t = threadIdx.x;
    const unsigned i = blockIdx.x * 256 + t;
    tile[t] = i < n ? in[i] : 0;
    __syncthreads();
    for (unsigned gap = 1; gap < 256; gap *= 2) {
        const int32_t addend = t >= gap ? tile[t - gap] : 0;
        __syncthreads();
        tile[t] += addend;
        __syncthreads();
    }
    if (i < n) out[i] = tile[t];
    if (t == 255) totals[blockIdx.x] = tile[t];
}

extern "C" __global__ void add_offsets(int32_t *out, const int32_t *prefix, unsigned n) {
    const unsigned i = blockIdx.x * 256 + threadIdx.x;
    if (i < n && blockIdx.x != 0) out[i] += prefix[blockIdx.x - 1];
}

extern "C" __global__ void tiled_matmul(const int32_t *a, const int32_t *b,
                                       int32_t *out, unsigned width) {
    __shared__ int32_t left[16][16], right[16][16];
    const unsigned x = threadIdx.x, y = threadIdx.y;
    const unsigned row = blockIdx.y * 16 + y, col = blockIdx.x * 16 + x;
    int32_t sum = 0;
    for (unsigned offset = 0; offset < width; offset += 16) {
        left[y][x] = a[row * width + offset + x];
        right[y][x] = b[(offset + y) * width + col];
        __syncthreads();
        for (unsigned i = 0; i < 16; ++i) sum += left[y][i] * right[i][x];
        __syncthreads();
    }
    out[row * width + col] = sum;
}
