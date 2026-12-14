# Numeric stream tasks

Run a trusted Kern task as a function on Linux x86-64. The optional front end adds finite binary64 literals like `0.125` and `2.0e-6`. It encodes the rounded value with `from_bits64`. The ordinary task checker still checks types, array bounds and casts. Keep the task and its buffers private to a call.

From the repository root, run

```sh
make kern
python3 -B native/numeric/build.py ./kern native/numeric/wave.kn -o build/wave.ksm
python3 -B native/numeric/test.py
```

The example reads one little-endian double and writes its sine plus one eighth. Tests build single-line and multiline tasks, exercise both storage paths and reject bad lengths, null pointers, nonfinite literals and a binary32 argument to a binary64 call. The last check intentionally emits E12.

## Imports

The front end inserts typed procedures before the first task procedure. Reserve `mathbox` and the names below for imports. The input and output streams use descriptors 0 and 1. Descriptors 2 through 21 call the host math library in the order in `build.py`. Arguments occupy eight bytes each, with binary32 in the low word. A successful callback puts the answer in the first slot.

* Binary64 unary functions include `sin`, `cos`, `tan`, `atan`, `asin`, `acos`, `exp`, `log`, `log2`, `floor`, `ceil`, `round`, `trunc` and `erf`.
* `pow` and `hypot` take two binary64 arguments. `fma` takes three.
* `sin32`, `cos32` and `fma32` use binary32.

These functions inherit the host libm and its rounding behavior. Numerical equivalence across hosts requires independent tests. Imports only work inside tasks. There is no floating-point proof or change to the standard compiler grammar.

## Embedding

Use the same build and compile steps as [test.py](test.py). The builder checks source, builds the stream, audits it and checks the header before writing the output. Compile `bridge.S` and `host.c` with the exact module path, storage bytes and entry offset from that file. Link with libm. Only embed your own trusted compiler output. The host assumes the module was verified at build time and runs its code directly.

Call `int numeric_run(const void *src, size_t len, void *dst, size_t size)` with disjoint buffers. It returns one only for a successful task that consumed all input and wrote exactly the requested bytes. Discard the destination on zero. The caller supplies stack space for up to 64 KiB of zeroed data and 128 KiB of task stack plus host calls. Larger data sections use a fresh anonymous mapping up to 512 MiB. No state survives a call.

## Inline scalar backend

For small calls, the cost of moving arguments into a new stream can dominate the arithmetic. Compile a single loop-free Kern procedure to a typed inline C++23 function. The generated function accepts arguments by value and writes into a fixed-size array of doubles. No per-call stream, callbacks, result cache or heap allocation is needed.

```sh
make kern
python3 -B native/numeric/scalar.py ./kern native/numeric/decay.kn -o build/decay.hpp
python3 -B native/numeric/test_scalar.py
```

Include the header and call `kern_scalar::decay(x, t, result)` with `double result[2]`. Use the result only on status zero. A return of one requests the caller's fallback. Compile without fast math and with `-ffp-contract=off`. Use nearest rounding and gradual underflow. The direct ABI does not promise preservation of NaN payloads, floating-point status flags or errno.

Each input file contains one procedure with 1 to 32 named binary32 or binary64 inputs. Use decimal floating literals, typed casts, arithmetic, comparisons, local variables and conditional blocks. Use `emitValue(index, value)` for a binary64 output. Indices are constants from 0 to 31, contiguous across the procedure. Slots start at zero. End with an explicit `return 0;` or `return 1;`. The front end wraps the original procedure in a stream task, checks it with Kern, builds it, and audits the native module before publishing the header. The C++ lowering has independent differential tests. Stream verification does not prove the lowering correct.

By default math calls go to the host library. Optional `--exp-radius 96` inlines an exponential for absolute arguments up to 0.5. Other supported radii are 24, 48, 192, 384 and 768. Each covers magnitudes up to radius / 192 and costs 16 bytes per entry for twice the radius plus one. Larger or nonfinite arguments still use the host. The implementation uses explicit fused multiply-add operations, a generated table and the Arm degree-five polynomial from [optimized-routines](https://github.com/ARM-software/optimized-routines/tree/9784b5797163a178338527ffc1bfff469ff9067b/math/scalar) under the [MIT license](ARM-LICENSE). Test the rounding against your target library before enabling it. The example test allows one unit in the last place for this optional approximation. For bit-level compatibility use the default or gate the specialization on host checks.
