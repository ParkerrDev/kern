# GPU programs for Linux x86-64 and NVIDIA SM89

The [assembly host](host.md) uses the CUDA Driver API from x86-64 assembly. There are two device programs. [add-sm89.s](add-sm89.s) describes a complete ELF64 cubin in machine words. [kernels.ptx](kernels.ptx) uses the virtual assembly language for the other workloads. Its [launch contract](kernels.md) covers reduction, prefix scan, tiled matrix multiplication and the cumulative-change application. They use a single ordered stream.

These are low-level programs. All their instructions, pointer arithmetic, launch parameters and synchronization remain trusted. The pure Metal Lang checker does not analyze this code. A kernel may access memory throughout its device context. Never supply arbitrary images to the host or test untrusted kernels on a shared device.

## Reproduce

Run from the repository root. To build the literal kernel, install GNU binutils. It needs no CUDA compiler. To build the complete set, use the CUDA Toolkit including ptxas, cuobjdump and nvdisasm, glibc development files and libcuda. The public harness also needs Python 3.11 or newer and GNU C++ for the independent CPU matrix oracle.

```sh
make -f native/gpu/Makefile build/gpu/direct.cubin
make -f native/gpu/Makefile check
make -f native/gpu/Makefile physical
```

The first two steps make no driver launches. The final command uses device zero, requires compute capability 8.9 and checks availability before both submissions. It never changes clocks, compute mode or another process. The [harness](../../evaluation/gpu/native.py) writes a new ignored directory inside `evaluation/gpu/build` for each run. It saves code objects, disassemblies, vendor tool versions, host code, device information, fixtures, logs, output hashes and a receipt. A failed preflight exits nonzero. A command that stops after building the binaries provides no kernel execution evidence.

## Literal vector addition

The native entry `vector_add(a,b,out,n)` has a 28-byte parameter block starting at c[0][0x160]. The device pointers are little-endian 64-bit values at offsets 0, 8 and 16, followed by an unsigned 32-bit count. No symbols require relocation. Launch exactly 256 lanes per block along x and ceil(n / 256) blocks, with y and z equal to one. Require 1 through 1,048,576 elements. Each array consists of n aligned, live, disjoint 32-bit words in device global memory. The two inputs stay read-only and output stays exclusively writable until synchronization. Inputs lie in [-16, 15]. Each sum fits an i32.

The kernel uses R0 through R11, P0 and UR4:UR5. It has no calls, stack frame, shared-memory block, atomics or barriers between threads. The first six instructions compute i and exit when i is outside [0,n). The three wide multiplies address word i in each array. The two loads feed an integer add after the scoreboard waits. Each remaining lane writes one word and exits. The final self-branch and NOP padding are unreachable under those control-flow assumptions. The driver supplies the constant bank and memory descriptor. The host must detect launch and synchronization errors before consuming output.

The instruction encoding, scheduling bits and cubin ABI were derived from local inspection of SM89 tool output. The image fixes its own register assignment, instruction order, scheduling, argument metadata, symbol table and ELF headers. GNU as emits the selected words in a data section and objcopy extracts the resulting image. The producer note identifies Metal Lang. The literal image embeds no PTX or compiler-generated device instructions.

## What the evidence covers

The [literal image](../../evaluation/evidence/sm89/direct.cubin) and its [listing](../../evaluation/evidence/sm89/direct.sass) are bound by SHA-256 in the public checks. The checks also compare disassembly against the image and reject changes to either. [NVIDIA binary utilities](https://docs.nvidia.com/cuda/cuda-binary-utilities/index.html) decode the data. On execution, the host echoes the module bytes it supplied to [cuModuleLoadData](https://docs.nvidia.com/cuda/cuda-driver-api/group__CUDA__MODULE.html). The driver, runtime loading, internal instruction bytes, firmware and hardware remain trusted.

The [initial preflight](../../evaluation/evidence/sm89/attempt.json) stopped while the device was occupied. When it became available, the driver [rejected the original image](../../evaluation/evidence/sm89/initial/invalid-image.json). The corrected image adds a producer note with the Metal Lang identifier and links the CUDA information note to it. The executable section is byte-identical to the [earlier version](../../evaluation/evidence/sm89/initial/add-sm89.s).

In the [next run](../../evaluation/evidence/sm89/receipt.json), the physical RTX 4060 Laptop GPU matched the independent CPU oracle on 16 public outputs. This includes 4,099 sums from the literal kernel with a partial last block. The [comparator](../../evaluation/evidence/gpu-comparator.json) ran separately on the 15 ordinary numerical cases. These controls supply no timing comparison, signed hardware freeze, complete driver trace or independent reproduction. Check the retained files with `python3 evaluation/gpu/receipts.py`.

The [first-use JIT control](jit.md) separately exercises the driver compiler. The archive retains its cubin, decoded listings, driver logs and the complete host output.

## Check a declared access plan

```sh
make metallang
./metallang build native/gpu/guard.kn --io -o build/guard
python3 evaluation/gpu/guard.py build/guard
```

[guard.kn](guard.kn) consumes at most 1,048,576 events for one allocation and one workgroup at a time. Each event has three little-endian u32 fields. Zero any unused operand. The first field selects allocation (1, word count), launch (2, lane count), read (3, index, lane), write (4, index, lane), barrier (5, participant count), synchronize (6) or release (7). Ranges are zero-based. A launch has 1 through 1,024 lanes. One allocation holds 1 through 1,048,576 words.

The checker requires exclusive device use until synchronization. A full-workgroup barrier or a completed launch separates access epochs. Reads may share a word in an epoch. A writer requires that all prior readers and writers in that epoch are the same lane. Missing barrier participants, out-of-bounds accesses, early frees and conflicting accesses fail before a device submission. [Trace controls](../../evaluation/evidence/sm89/access-plan.json) never launch faulty instructions. No atomics or multiple streams are modeled. A participant count assumes distinct callers. The checker validates a plan supplied separately and cannot recover or enforce it on arbitrary machine instructions.
