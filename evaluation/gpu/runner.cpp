// Bounded, single-stream CUDA driver for the external comparator.
#include <cuda.h>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
constexpr unsigned limit = 1u << 20;
constexpr unsigned scratch = 9000;
constexpr size_t bytes = sizeof(int32_t);
constexpr size_t capacity = (3 * limit + scratch) * bytes;

void check(CUresult result) {
    if (result != CUDA_SUCCESS) {
        const char *name = nullptr;
        cuGetErrorName(result, &name);
        throw std::runtime_error(name ? name : "CUDA driver error");
    }
}

CUfunction kernel(CUmodule module, const char *name) {
    CUfunction f;
    check(cuModuleGetFunction(&f, module, name));
    int arch, registers, shared, local;
    check(cuFuncGetAttribute(&arch, CU_FUNC_ATTRIBUTE_BINARY_VERSION, f));
    if (arch != 89) throw std::runtime_error("kernel is not sm_89");
    check(cuFuncGetAttribute(&registers, CU_FUNC_ATTRIBUTE_NUM_REGS, f));
    check(cuFuncGetAttribute(&shared, CU_FUNC_ATTRIBUTE_SHARED_SIZE_BYTES, f));
    check(cuFuncGetAttribute(&local, CU_FUNC_ATTRIBUTE_LOCAL_SIZE_BYTES, f));
    std::fprintf(stderr, "kernel %s sm_%d registers=%d shared=%d local=%d\n",
                 name, arch, registers, shared, local);
    return f;
}

struct Device {
    CUfunction add, reduce, scan, carry, matmul;
    CUdeviceptr a, b, out, temp;

    void inclusive(CUdeviceptr src, CUdeviceptr dst, CUdeviceptr aux, unsigned n) {
        // At most three levels. 2 * (4096 + 16) + 1 scratch words suffice.
        const unsigned groups = (n + 255) / 256;
        void *args[] = {&src, &dst, &aux, &n};
        check(cuLaunchKernel(scan, groups, 1, 1, 256, 1, 1, 0, nullptr, args, nullptr));
        if (groups > 1) {
            CUdeviceptr prefix = aux + groups * bytes;
            inclusive(aux, prefix, prefix + groups * bytes, groups);
            void *addends[] = {&dst, &prefix, &n};
            check(cuLaunchKernel(carry, groups, 1, 1, 256, 1, 1, 0, nullptr, addends, nullptr));
        }
    }

    void dispatch(unsigned op, unsigned n) {
        if (op == 1 || op == 5) {
            CUdeviceptr dest = op == 1 ? out : a;
            void *args[] = {&a, &b, &dest, &n};
            check(cuLaunchKernel(add, (n + 255) / 256, 1, 1, 256, 1, 1, 0, nullptr, args, nullptr));
            if (op == 5) inclusive(a, out, temp, n);
        } else if (op == 2) {
            CUdeviceptr src = a;
            for (unsigned level = 0; level < 3; ++level) {
                const unsigned groups = (n + 255) / 256;
                CUdeviceptr dest = groups == 1 ? out : (level == 0 ? b : temp);
                void *args[] = {&src, &dest, &n};
                check(cuLaunchKernel(reduce, groups, 1, 1, 256, 1, 1, 0, nullptr, args, nullptr));
                if (groups == 1) return;
                src = dest;
                n = groups;
            }
            throw std::runtime_error("reduction size bound exceeded");
        } else if (op == 3) {
            inclusive(a, out, temp, n);
        } else {
            unsigned width = n == 1024 ? 32 : n == 65536 ? 256 : n == limit ? 1024 : 0;
            if (!width) throw std::runtime_error("unknown square size");
            const unsigned side = width / 16;
            void *args[] = {&a, &b, &out, &width};
            for (unsigned run = 0; run < (op == 6 ? 4u : 1u); ++run)
                check(cuLaunchKernel(matmul, side, side, 1, 16, 16, 1, 0, nullptr, args, nullptr));
        }
    }

    void run_case(unsigned op, unsigned n) {
        if (op < 1 || op > 6 || !n || n > limit) throw std::runtime_error("invalid case");
        const unsigned count = (op == 2 || op == 3) ? n : 2 * n;
        std::vector<int32_t> host(count);
        if (std::fread(host.data(), bytes, count, stdin) != count) throw std::runtime_error("short read");
        for (auto v : host) {
            if (v < -16 || v > 15) throw std::runtime_error("input exceeds bound");
        }
        check(cuMemcpyHtoD(a, host.data(), n * bytes));
        if (count > n) check(cuMemcpyHtoD(b, host.data() + n, n * bytes));
        check(cuMemsetD32(out, 0xa5a5a5a5u, n));
        dispatch(op, n);
        check(cuCtxSynchronize());
        const unsigned length = op == 2 ? 1 : n;
        check(cuMemcpyDtoH(host.data(), out, length * bytes));
        if (std::fwrite(host.data(), bytes, length, stdout) != length)
            throw std::runtime_error("short output");
    }
};

void run(const char *file) {
    std::ifstream input(file, std::ios::binary | std::ios::ate);
    const std::streamoff length = input.tellg();
    if (length < 64 || length > limit) throw std::runtime_error("invalid cubin size");
    std::vector<char> image(length);
    input.seekg(0);
    if (!input.read(image.data(), length) || std::string(image.data(), 4) != "\x7f" "ELF")
        throw std::runtime_error("expected an ELF cubin");
    check(cuInit(0));
    CUdevice gpu;
    check(cuDeviceGet(&gpu, 0));
    int major, minor;
    check(cuDeviceGetAttribute(&major, CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR, gpu));
    check(cuDeviceGetAttribute(&minor, CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MINOR, gpu));
    if (major != 8 || minor != 9) throw std::runtime_error("requires physical sm_89");
    char model[256];
    check(cuDeviceGetName(model, sizeof(model), gpu));
    std::fprintf(stderr, "device %s sm_%d%d buffers=%zu\n", model, major, minor, capacity);
    CUcontext ctx;
    check(cuDevicePrimaryCtxRetain(&ctx, gpu));
    check(cuCtxSetCurrent(ctx));
    size_t free, total;
    check(cuMemGetInfo(&free, &total));
    if (free < 192 * 1024 * 1024) throw std::runtime_error("insufficient GPU headroom");
    CUmodule module;
    check(cuModuleLoadData(&module, image.data()));
    // Prefix stdout with the actual module input for an independent byte comparison.
    if (std::fwrite(image.data(), 1, image.size(), stdout) != image.size())
        throw std::runtime_error("short module receipt");
    CUdeviceptr arena;
    check(cuMemAlloc(&arena, capacity));
    Device device{kernel(module, "vector_add"), kernel(module, "bounded_reduction"),
                  kernel(module, "prefix_scan"), kernel(module, "add_offsets"),
                  kernel(module, "tiled_matmul"), arena, arena + limit * bytes,
                  arena + 2 * limit * bytes, arena + 3 * limit * bytes};
    uint32_t count;
    if (std::fread(&count, 4, 1, stdin) != 1 || count < 1 || count > 20)
        throw std::runtime_error("bad case count");
    for (unsigned i = 0; i < count; ++i) {
        uint32_t pair[2];
        if (std::fread(pair, 4, 2, stdin) != 2) throw std::runtime_error("short header");
        device.run_case(pair[0], pair[1]);
    }
    if (std::getc(stdin) != EOF || std::ferror(stdin) || std::fflush(stdout))
        throw std::runtime_error("unexpected input or output failure");
    check(cuMemFree(arena));
    check(cuModuleUnload(module));
    check(cuDevicePrimaryCtxRelease(gpu));
}
}  // namespace

int main(int argc, char **argv) {
    if (argc != 2) return 64;
    try {
        run(argv[1]);
        return 0;
    } catch (const std::exception &error) {
        std::fprintf(stderr, "%s\n", error.what());
        return 1;
    }
}
