# Bounded integer kernels for SM89

[kernels.ptx](kernels.ptx) contains five handwritten PTX 8.0 entry points for the [public device interface](../../evaluation/gpu/runner.cpp). PTX is NVIDIA's virtual instruction set. The assembler produces a native SM89 ELF cubin. A separate hand-encoded kernel is required for the direct machine-code case. This page records a development interface and its assumptions. It gives no proof of the final bytes, device safety, H3 acceptance or performance result.

## Launch contract

All global addresses are unsigned 64-bit device pointers to live four-byte aligned arrays of little-endian signed 32-bit words. Lengths and widths are unsigned 32-bit scalars passed by value after the pointer arguments. The host must validate the grid, length, allocation extents, device identity, alias policy and input range before launch. The code trusts those checks. It requests no dynamic shared memory.

For the one-dimensional entries use 256 threads per block and exactly `g = ceil(n / 256)` blocks along x. All other dimensions equal one. Initial `n` is between 1 and 1,048,576 inclusive. Roles below refer to ranges measured in words.

| Entry and argument order | Reads | Writes |
| --- | --- | --- |
| `vector_add(a, b, out, n)` | `a[0:n]`, `b[0:n]` | `out[0:n]` with pairwise sums |
| `bounded_reduction(input, out, n)` | `input[0:n]` | `out[0:g]` with one sum per 256-word segment |
| `prefix_scan(input, out, totals, n)` | `input[0:n]` | Inclusive sums within each segment in `out[0:n]` and segment sums in `totals[0:g]` |
| `add_offsets(out, prefix, n)` | Output words outside segment zero and `prefix[0:g-1]` | Adds the previous segment's inclusive total to each affected output |
| `tiled_matmul(a, b, out, width)` | Two dense row-major squares | One dense row-major product square |

For the matrix entry, width is 32, 256 or 1024. Use blocks of 16 by 16 threads and a grid of width/16 by width/16 blocks with z equal to one. No padded fringes are admitted.

Use disjoint buffers except for the exact in-place first operand of `vector_add` and the read-modify-write output of `add_offsets`. In the in-place case each thread loads both inputs before replacing its own unique word. Partial overlaps are forbidden. Every initial input is between -16 and 15. The largest absolute value of any partial sum of paired deltas is at most 32 times 1,048,576. Each matrix dot product contains at most 1024 terms of magnitude at most 256. These bounds cover intermediate signed 32-bit arithmetic.

## Synchronization and composition

* The reduction uses [warp reduction](https://docs.nvidia.com/cuda/parallel-thread-execution/#parallel-synchronization-and-communication-instructions-redux-sync) over 32 values, with zero in tail lanes. Eight leaders deposit one word each in block-local shared memory. A block barrier precedes the first warp's reduction of those eight words and 24 zeros. Only its leader writes the block result. Reduce the result array again until one word remains.
* The inclusive scan uses [upward warp shuffles](https://docs.nvidia.com/cuda/parallel-thread-execution/#data-movement-and-conversion-instructions-shfl-sync) at distances 1, 2, 4, 8 and 16. The predicate prevents adding a nonexistent predecessor. Every warp's last lane stores its sum. After a block barrier, the first warp scans the eight sums into a second shared array at distances 1, 2 and 4. Lane seven writes the block total. A second block barrier makes offsets visible to the other warps. Every full warp participates even on a partial tail block. Out-of-range lanes perform no global array access for their missing input or output.
* To scan more than one block, scan the block totals into a separate prefix buffer and then apply `add_offsets`. Block zero receives no carry. The original problem needs at most three scan levels, with 4096, 16 and 1 block totals. Retaining both sums and scanned results at the first two levels and one final sum needs 8225 scratch words. The cumulative-change application adds the two inputs into the first input array and scans that array.
* Matrix threads load one element from each tile into disjoint shared arrays. The first barrier publishes both tiles. A thread then reads four aligned words from its row of A and one corresponding column word from each of four rows of B. Four such groups consume the tile. A second barrier protects the tile from reuse until every reader finishes. Loop counts depend only on the common width.

Every participating warp uses the full 32-lane mask. All lanes reach each [block barrier](https://docs.nvidia.com/cuda/parallel-thread-execution/#parallel-synchronization-and-communication-instructions-bar) in the same order. No atomics or inter-block communication within a launch are required. Dependent launches use a single ordered stream. The host retains exclusive ownership of output storage on behalf of the device until synchronization. It must not repurpose or free inputs, scratch or output while work is outstanding. Check every launch and synchronization result before using the data.

## Assemble and inspect

Run these commands from the repository root using a CUDA Toolkit with SM89 support.

```sh
mkdir -p build/gpu-ptx
ptxas -arch=sm_89 native/gpu/kernels.ptx -o build/gpu-ptx/device.cubin
cuobjdump --dump-sass build/gpu-ptx/device.cubin > build/gpu-ptx/device.sass
cuobjdump --dump-resource-usage build/gpu-ptx/device.cubin
sha256sum native/gpu/kernels.ptx build/gpu-ptx/device.cubin build/gpu-ptx/device.sass
```

With ptxas 13.5.79, the cubin was 11,936 bytes. Three assemblies using the same options had the same bytes. Adding `-v` changed the toolkit metadata and cubin hash, even though the disassembly remained identical. Use the exact flags above to compare artifacts.

| Artifact | Development SHA-256 |
| --- | --- |
| PTX | `bff31e2cb6c0f0354cfb640e8308ce4492454229f7a0145775a640fc40680e4b` |
| Cubin | `96c578af15a2cc135a195f119e111c27be0a4c41501d18dd0f7af2443c5fef8e` |
| SASS text | `b99b4e8d930ceafe920dc18b84e0a309e821558903d09b7dadf2dd88ec0c444f` |

| Function | Registers per thread | Static shared bytes per block |
| --- | ---: | ---: |
| vector_add | 12 | 0 |
| bounded_reduction | 10 | 32 |
| prefix_scan | 15 | 64 |
| add_offsets | 10 | 0 |
| tiled_matmul | 25 | 2048 |

The resource dump showed zero local and stack bytes for each function. Verbose assembly reported zero spill loads and stores. Inspection found two REDUX.SUM.S32 instructions in reduction, eight SHFL.UP instructions in scan, and an LDS.128 shared load in the matrix loop.

## Public functional check

The following optional check requires an available physical SM89 device zero, CUDA headers and the driver library. It uses the existing external C++ runner with this cubin and the public CPU oracles. It exercises 15 numeric controls. The negative traces, direct machine encoding and JIT case have separate requirements and are excluded here. A busy device raises DeviceBlocked before the runner starts.

```sh
python3 -B - <<'PY'
from pathlib import Path
import shutil, struct, tempfile
from evaluation.gpu import trial as t

base = Path("build/gpu-ptx").resolve()
run = Path(tempfile.mkdtemp(dir=base, prefix="check-"))
print(run)
image = base / "device.cubin"
expected_module = image.read_bytes()
include = Path(shutil.which("nvcc")).resolve().parents[1] / "include"
t.run([*t.CXX, "-O2", "-I" + str(include), str(t.ROOT / "runner.cpp"),
       "-lcuda", "-o", "runner"], run)
matrix = t.build_oracle(run)
rows = [t.fixture(case, run, matrix) for case in t.cases()]
cases = [row for row in rows if row["comparison"] == "cuda_cpp"]
t.require(len(cases) == 15, "unexpected fixture set")
packet = bytearray(struct.pack("<I", len(cases)))
for row in cases:
    data = (run / (row["case_id"] + ".in")).read_bytes()
    t.require(t.digest(data) == row["input_digest"], "input changed")
    packet.extend(struct.pack("<II", t.OPS[row["operation"]], row["elements"]))
    packet.extend(data)
info = t.hardware(run)
print(info)
t.available(info)
response = t.run(["./runner", str(image)], run, input=packet)
t.require(response.startswith(expected_module), "wrong submitted module")
pos = len(expected_module)
for row in cases:
    ident = row["case_id"]
    data = response[pos:pos + row["output_bytes"]]
    (run / (ident + ".actual")).write_bytes(data)
    t.require(t.digest(data) == row["expected_digest"], ident)
    pos += len(data)
t.require(pos == len(response), "trailing result bytes")
print("Public controls matched", len(cases))
PY
```

The returned module prefix identifies the bytes supplied to the CUDA loader. The driver, assembler, loader, firmware and hardware remain trusted. Internal device instruction bytes, first-use costs, performance, power, independent reproduction and misuse rejection require separate evidence.
