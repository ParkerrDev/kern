# Public GPU fixtures and CUDA comparator

These files exercise the proposed public cases in [BS-GPU](../catalog/benchmark_suites.json). They are external evaluation tools. The CUDA C++ comparator has no role in compiling Kern. No candidate GPU implementation, direct assembly kernel, scored timings or M0 freeze is supplied here.

## Run

Use a little-endian Linux host with Python 3.11 or later and GNU C++17. From the repository root, run the CPU-only fixture checks or generate the inputs and expected bytes.

```sh
python3 evaluation/gpu/test_gpu.py
python3 evaluation/gpu/trial.py
```

For a single correctness check, use the physical NVIDIA device at ordinal zero with compute capability 8.9. The runner requires CUDA Toolkit headers, `nvcc`, `cuobjdump`, `nvidia-smi` and the CUDA driver. It expects the same unremapped device zero for CUDA and management queries.

```sh
python3 evaluation/gpu/trial.py --gpu
```

Each run creates a fresh ignored directory under `evaluation/gpu/build/`. The command prints its path. The directory contains `fixtures.json`, raw inputs, expected output bytes, compiler and driver logs, build commands and a receipt of SHA-256 digests. A device check adds the CUDA executable, `comparator.cubin` and `comparator.sass`. Successful executions also retain the actual output bytes. Compare the files independently with `sha256sum`. To repeat just the native code generation and inspection from that directory, run the recorded commands or use the following.

```sh
nvcc -std=c++17 -arch=sm_89 --cubin ../../kernels.cu -o check.cubin --ptxas-options=-v
cuobjdump --dump-sass check.cubin > check.sass
cmp check.cubin comparator.cubin
cmp check.sass comparator.sass
```

A busy or exclusively held device produces a nonzero exit and a local `BLOCKED` receipt. This pilot requires at least 384 MiB free and utilization below 40% before attempting context creation. It rechecks memory after opening the context. These are local courtesy limits. No clocks, modes or other processes are changed.

## Exact fixture semantics

The generator pins each case to the catalog entry and product of its source data. For a numerical fixture, SHAKE256 expands ASCII `kern/gpu/v1/{case_id}/{seed}` to one byte per scalar. Take the low five bits and subtract 16. Encode each signed integer as four little-endian bytes. Each two-input stream contains all of A followed by all of B. Output comparisons are byte-exact.

| Cases | Operation | Reference |
| --- | --- | --- |
| 0001 to 0003 | Elementwise addition | Python integers |
| 0004 to 0006 | Bounded sum, one output word | Python sum |
| 0007 to 0009 | Inclusive prefix sum | Sequential integer accumulation |
| 0010 to 0012 | Row-major square multiplication, 32, 256 and 1024 per side | Untiled CPU product with 64-bit accumulators |
| 0013 | Cumulative change for two streams of 65,539 signed deltas | Add the pair at each position, then accumulate the running total |
| 0014 | Proposed direct-assembly case, 4,099 element additions | Expected bytes only |
| 0015 to 0017 | Bounds, lifetime, barrier participation and competing writes | Small public JSON event traces with positive controls |
| 0018 | Proposed first-use JIT case, 65,536 additions | Expected bytes only |
| 0019 | Transfer-oriented case, 1,048,576 additions with copies | Python integers |
| 0020 | Four matrix launches on the same resident pair, width 256 | One final dense CPU matrix product |

The first three vector sizes are 1,024, 65,536 and 1,048,576. Matrix sizes count elements in each matrix. Input values lie in [-16, 15]. Even a sum of 1,048,576 pairs has magnitude at most 33,554,432. Matrix products sum at most 1,024 terms of magnitude at most 256. Every intermediate result fits signed 32-bit arithmetic. No floating-point tolerance or overflow wrap is assumed.

## Device boundary

[runner.cpp](runner.cpp) loads the ELF cubin with `cuModuleLoadData`, checks the device and function binary versions and returns the supplied module bytes for comparison. The [device code](kernels.cu) uses one ordered stream. A single 12,618,912-byte allocation contains three buffers, each holding 1,048,576 signed words, and 9,000 scratch words. Two-input addition can replace its own first operand for the cumulative-change application. No other thread reads that operand's slot. The host synchronizes before inspecting the output or reusing a buffer.

Reduction and scan use 256 lanes and zero-fill tail slots. Each participating lane reaches each block barrier. Separate kernel launches communicate block totals and offsets, with at most three levels. Matrix tiles use 16 by 16 lanes and only the declared square widths. The code trusts the driver, hardware and compiler to honor their execution and memory contracts.

The three negative trace fixtures deliberately stop at the CPU oracle. No invalid kernel runs on the device. A future candidate must reject equivalent misuses in its actual language or runtime. The native assembly and first-use JIT cases also await separate implementations. Retaining a compiled CUDA module does not establish directly authored GPU assembly, machine verification, equivalence to driver-internal loaded instructions, or H3 acceptance. Transfer costs, first-use latency, spills, occupancy, energy, device safety proofs, campaign coverage and paired timings all require independent evaluation.
