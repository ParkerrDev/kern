# SM89 driver JIT control

[The linker](jit.s) and [the public harness](../../evaluation/gpu/jit.py)
exercise BS-GPU-0018, the first-use JIT development case. This is a single
fresh-process observation with scoring disabled. A successful run covers
one vector addition using a module compiled from the complete
[Metal Lang PTX source](kernels.ptx). Only the physical run can establish that
the driver produced a usable module and the submitted image gave the
expected output.

## Reproduce

Run from the repository root on Linux x86-64. Use GNU binutils, glibc,
libcuda, NVIDIA's driver PTX compiler, nvidia-smi, cuobjdump, nvdisasm
and Python 3.11 or newer. Device zero must be a physical compute-capability
8.9 GPU. Leave CUDA_VISIBLE_DEVICES unset.

```sh
make -f native/gpu/Makefile build/gpu/host
python3 -B evaluation/gpu/jit.py
```

The harness prints a new ignored directory under `evaluation/gpu/build/jit-*`.
Read its `receipt.json` even on failure. Each physical step first calls
the [public preflight](../../evaluation/gpu/trial.py) to check architecture,
compute mode, occupancy, available memory and utilization. If the GPU
is held in exclusive mode, the harness stops without changing settings
or interrupting the owner. A second failed preflight can leave a valid
JIT image without any execution observation. A successful run records
`OUTPUTS_MATCH` for the development control only. Acceptance stays
`NOT_RUN`.

The standalone linker can be assembled without invoking the driver.

```sh
mkdir -p build/gpu
as --64 native/gpu/jit.s -o build/gpu/jit.o
ld -pie -z noexecstack -z relro -z now --dynamic-linker /lib64/ld-linux-x86-64.so.2 -o build/gpu/jit build/gpu/jit.o -lcuda -lc
```

Use the harness to run it so both physical preflight checks and output
comparisons are captured. The assembly takes no arguments. Its only
standard output is the completed image. Diagnostics and timing data
go to standard error. Exit 64 means invalid invocation or embedded NUL
in PTX. Exit 1 means an output, clock, CUDA or cleanup failure. Discard
the image after any nonzero exit.

## What is checked

1. The harness copies the current assembly sources and PTX into the private
   run directory, assembles both Linux programs and checks byte equality
   of its rebuilt host with `build/gpu/host`. It requires exactly one copy
   of the PTX plus a NUL terminator in the linker executable. The PTX is
   nonempty, contains no embedded NUL and occupies at most 1 MiB.
2. The assembly checks device zero, retains its primary context, makes it
   current and requires at least 192 MiB of free device memory. It calls
   [cuLinkCreate, cuLinkAddData and cuLinkComplete](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__MODULE.html)
   with explicit target 89 and CU_JIT_INPUT_PTX. The driver receives all
   five PTX entry points as a single NUL-terminated input. The linker keeps
   the option storage and two bounded 8 KiB diagnostic buffers live for
   the whole call sequence. It writes the driver-owned cubin before
   destroying the link state and releasing its context.
3. The driver output must be a bounded little-endian ELF64 CUDA image
   with the SM89 flag. The harness retains `device.cubin`, `device.sass`,
   `device.dis` and `device.resources`. It replays both disassemblers,
   requires the same listings and checks the exact five entry names with
   [the JIT inspection routine](../../evaluation/gpu/jit.py). It also requires
   the two expected weak helper symbols and checks the full function list.
   There is no offline ptxas fallback.
4. The harness selects BS-GPU-0018 by ID and checks the first_use_jit
   scenario. The public fixture uses seed 6702. SHAKE256 expands
   `kern/gpu/v1/BS-GPU-0018/6702` into 131072 bytes. Mask each byte with
   31 and subtract 16 to obtain two planes of 65536 signed i32 inputs.
   The wire request starts with three little-endian u32 fields containing
   1 case, operation 1 and 65536 elements. Both planes follow. The CPU
   oracle independently sums corresponding entries and serializes 262144
   result bytes.
5. A separate fresh process runs [the assembly host](host.md) on the saved
   cubin. It must echo exactly the image submitted to cuModuleLoadData.
   The harness compares every result byte by SHA-256 against the independent
   CPU oracle and rejects changed image bytes, short output or trailing
   data. It rechecks the host and image files after execution. The input,
   expected and actual result, raw process streams, build commands, module
   listings, fixture digests and local hardware observations remain in
   the run directory.

## Wall times and gaps

The assembly samples Linux CLOCK_MONOTONIC around driver calls.
`setup_ns` covers cuInit through the context and headroom checks.
`create_ns`, `add_ns` and `complete_ns` include their respective calls,
argument setup and clock overhead. Their sum is `link_calls_ns`. The
driver's [CU_JIT_WALL_TIME](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__TYPES.html)
is a separate accumulated binary32 value in milliseconds. The harness
retains its bit pattern and rejects invalid, negative or nonfinite timing
data. The driver and host intervals overlap. Do not add them together.

`process_wall_ns.jit` and `process_wall_ns.host` use Python perf_counter_ns
from immediately before launching each child to its return with captured
output. The first includes process and loader startup, context setup,
compilation, linking, image output and cleanup. The second includes a new
process and context, module loading, image echo, input validation, transfer,
launch, synchronization, result copying and cleanup. Assembly, fixture
generation, inspection, preflight and CPU comparison are outside both.
The host process interval does not isolate kernel time.

No filesystem or driver caches are cleared, bypassed or warmed deliberately.
Their state and the driver's internal compilation strategy remain unknown.
These controls cannot establish a cold-cache result or isolate lazy driver
work. There are no paired trials, energy measurements, complete deployment
costs, proof of the final loaded instructions or authorized H3 freeze here.
Trust remains in the OS, clocks, GNU assembler and linker, driver compiler,
binary utilities, loader, firmware, hardware, CPU oracle and SHA-256 capture
path. A blocked attempt supplies no JIT or performance conclusion.

## Recorded run

The [initial preflight](../../evaluation/evidence/sm89/jit/occupied.json)
found the GPU in use. Later the driver produced an image, but the
[first inspection](../../evaluation/evidence/sm89/jit/inspection-error.json)
classified every function as a kernel. It stopped before execution. The
[native listing](../../evaluation/evidence/sm89/jit/device.dis) identifies
five kernels with STO_CUDA_ENTRY and two weak support routines for shuffle
and reduction. The ordinary offline image has no such helpers.

The [repeat run](../../evaluation/evidence/sm89/jit/receipt.json) returned
the identical 14,048-byte image, now checked against both symbol classes.
The host returned all 65,536 expected sums on the physical device. Replay
the retained stream with `python3 -B evaluation/gpu/receipts.py`. The replay
regenerates the input and reference output without allocating a GPU.
The original driver interval field was zero. Cache state was uncontrolled.
No time from this run is an acceptance or speedup result.
