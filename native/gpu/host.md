# Linux SM89 host

[host.s](host.s) is a complete Linux x86-64 process written in GNU assembly.
It calls the CUDA driver API directly and uses libc for signal handling,
argument comparison and diagnostics. The executable links without a C
entry point, a C++ runtime or the CUDA runtime library.

## Build and run

Run these commands at the repository root. The standalone host build needs
GNU binutils, glibc and the NVIDIA driver link library.

```sh
make -f native/gpu/Makefile build/gpu/host
python3 -B evaluation/gpu/host_controls/test_host.py
```

The second command runs [isolated CPU controls](../../evaluation/gpu/host_controls/README.md)
with their own tool requirements. It never links or launches the production
host executable. To build, inspect and check the real modules on an available
device zero, use the [physical harness](../../evaluation/gpu/native.py).

```sh
make -f native/gpu/Makefile check
make -f native/gpu/Makefile physical
```

The physical harness checks available headroom, utilization, architecture
and exclusive-device occupancy before each run. A blocked preflight leaves
the physical check open. The host itself checks compute capability and
memory after retaining the primary context. It does not alter GPU settings.

## Interface

The executable takes a trusted cubin path as its first argument. An optional
second argument, `direct`, restricts kernel lookup to vector_add and accepts
only operation 1. Standard input and output are binary. Diagnostics go to
standard error. All scalar words in the wire format are little-endian.

1. Input begins with a u32 case count from 1 through 20.
2. Each case begins with a u32 operation and a u32 element count n from
   1 through 1,048,576. Provide the required planes of n signed i32 values
   in order. Every value must lie between -16 and 15 inclusive.
3. Terminate input immediately after the last plane. Short headers,
   truncated inputs, extra bytes, unsupported sizes, invalid operations
   and I/O errors fail the run.
4. Output starts with the entire image submitted to cuModuleLoadData.
   The caller already knows the image length. Subsequent output consists
   of the raw signed i32 results in request order, with no delimiters.
   Check the process exit status, echoed image, output length and each
   expected value before accepting any output.

| Operation | Input planes | Device work | Result words |
| --- | --- | --- | --- |
| 1 | A, B | Pairwise vector addition | n |
| 2 | A | Repeated block reductions | 1 |
| 3 | A | Inclusive prefix scan with carry propagation | n |
| 4 | A, B | Row-major tiled square matrix multiplication | n |
| 5 | A, B | In-place pairwise addition into A, then an inclusive scan | n |
| 6 | A, B | Four consecutive matrix launches with resident operands | n |

Only matrix widths of 32, 256 and 1024 are accepted. The field n is
the number of elements in one entire matrix. Exit 64 means incorrect
arguments. Exit 1 indicates an input, I/O, device or cleanup failure.
Zero means the calls finished successfully. Output can contain a partial
prefix after a failure.

## Resource and launch contract

The process reads at most 1,048,577 image bytes to reject a module over
1 MiB. It requires a little-endian ELF64 CUDA image for SM89, valid table
ranges and bounded file-backed sections and segments. These envelope
checks cannot establish that arbitrary machine code is safe to load or run.
Use reviewed modules with the [declared kernel ABI](kernels.md). The
driver and the code inside the image remain trusted. The echo establishes
the submitted input bytes only. No statement about the driver's internal
loaded representation follows from that echo.

The process requires a compute-capability 8.9 device with at least 192 MiB
of free device memory after context creation. Each requested function must
report binary version 89. The host reports its register, shared and local
memory attributes. It reserves 12,618,912 device bytes in one allocation
for three 4 MiB planes and 9,000 scratch words. The host object reserves
9,437,824 zero-initialized bytes including a reusable two-plane buffer,
the bounded image and launch state. These sizes exclude process, loader,
driver and device context overhead.

The [driver launch interface](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__EXEC.html)
receives pointers to argument storage, with 64-bit device addresses and
32-bit scalar lengths. The host uses a single default stream, no dynamic
shared memory and no atomics. Linear blocks contain 256 threads. Matrix
blocks are 16 by 16. The grid has exactly enough blocks to cover the input.
The host fills the output with the word 0xa5a5a5a5 before dispatch.

A reduction launches at most three passes, using B, scratch or output as
appropriate. For a scan, one launch computes local prefixes and block sums.
For multiple blocks the host retains the destination, next prefix address
and length, then scans the block sums. It reapplies offsets in reverse
level order. The largest successive block counts are 4096, 16 and 1.
Two retained arrays per nonfinal level and one final word consume at most
8225 scratch words. Only operation 5 permits an in-place vector destination.
Its next launch reads the completed change vector in stream order.

The host checks submission and synchronization before returning device
data. On a failed run it attempts synchronization for outstanding work,
releases acquired memory, unloads the module and releases the
[retained primary context](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__PRIMARY__CTX.html).
Cleanup errors also produce failure. A failed driver or context cannot
guarantee recovery. No performance, physical-device or formal-correctness
claim follows from compilation or CPU ABI tests.
