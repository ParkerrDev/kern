# WebAssembly measurements

[Build a module](../../docs/web.md) · [Run the shader](https://parkerrdev.github.io/kern/web/) · [Inspect all samples](samples.json)

**There is no overall winner.** On five of seven tasks, the normalized Kern function is byte-identical to the C, C++ and Rust functions. All six languages produce the same normalized module for division and remainder. A faster timing for identical code measures run variation. We count those as ties.

The largest remaining size gap here is the ripple shader. The Kern function takes 357 bytes and the C function takes 293. Its median time was longer for Kern on Node and Chromium and shorter on Firefox. The host showed CPU pressure above 5% and an increase in the CPU throttle counter. The timings are exploratory. These samples have no standing in the independent evaluation.

## A size limit you can reproduce

[Return zero in Kern](zero.kn) and [return zero in hand-written WebAssembly](zero.wat) compile to the same 37 bytes. Run `KERN_WABT=1 make wasm-test` to compare the files and check the result. This control is separate from the seven timed programs.

For a standalone, uncompressed [core module](https://webassembly.github.io/spec/core/binary/modules.html) exporting a function called `main` with zero parameters, no imports and one i64 result, the required encodings already occupy 37 bytes.

| Part | Minimum bytes | Contents |
| --- | ---: | --- |
| Header | 8 | Magic and version |
| Type section | 7 | One function type with an empty parameter list and one i64 result |
| Function section | 4 | One type index |
| Export section | 10 | One four-byte name, kind and function index |
| Code section | 8 | One body, zero locals, `i64.const 0` and `end` |

A trap would fail the result check. A shorter name or an imported function would change the interface. Under these conditions, a strict size win over every other language is impossible. The useful target here is to keep matching the minimum.

## What was measured

Each cell below is a median of 15 samples in milliseconds. Lower is faster. Each sample processes 32,768 input rows 768 times, or 25,165,824 evaluations. The input buffer is reused. The shader row evaluates a single pixel per invocation, without a canvas or presentation cost.

Every toolchain compiles a scalar function that takes and returns signed 64-bit integers. [The build script](build.py) extracts the function with WABT, checks its signature and rejects helpers, globals and memory operations. It reassembles the same function body under the export name `main` in two ways.

- For sizes and code identity it emits a module with just that function. This excludes toolchain metadata, start functions, unrelated exports, runtimes and memory. These are normalized sizes. A full app download also includes its host code and optional batch support.
- For timing it adds the same Wasm loop, input loads and output stores to every function. The driver runs inside Wasm, with one host call per pass. Startup, fetching, compilation, verification, host buffer copies, peak memory, power and DOM work fall outside this interval.

[The runner](measure.js) compares the original export and the loop output against independent reference answers for every input before timing. It rechecks every output after each block. A mismatch stops the run. Inputs include signed limits, ties and a deterministic mix of small and full-width integers. Ripple inputs include a band of pixels from the example. The runner shuffles language order for each block, discards three explicit warmups and retains every timed block. Task order is fixed. The clock is `performance.now()`. Its resolution varies by engine.

The recorded host was an Intel Core i9-14900HX running Linux x86-64, with the workload pinned to logical CPU 8. Node and Chromium both use V8. Firefox uses SpiderMonkey. C and C++ share Clang and a freestanding implementation. They use separate compilation modes in one compiler family. Tool versions, measured times, normalized module hashes, observed risks and gaps are in [samples.json](samples.json). Each rerun can have different host conditions. No result here establishes a performance guarantee.

## Normalized module size in bytes

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 58 | 58 | 58 | 58 | 58 | 58 |
| Median | 80 | 80 | 80 | 80 | 80 | 80 |
| Between | 50 | 50 | 50 | 50 | 50 | 59 |
| Quotient | 41 | 41 | 41 | 41 | 41 | 41 |
| Remainder | 41 | 41 | 41 | 41 | 41 | 41 |
| Mask | 49 | 49 | 49 | 49 | 52 | 52 |
| Ripples | 357 | 293 | 293 | 295 | 293 | 302 |

## Node v26.14.0

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 10.761 | 11.042 | 11.005 | 11.158 | 10.765 | 11.173 |
| Median | 17.474 | 17.824 | 17.512 | 17.484 | 17.608 | 17.584 |
| Between | 16.166 | 16.654 | 16.209 | 16.173 | 16.594 | 22.932 |
| Quotient | 11.84 | 11.872 | 11.971 | 11.892 | 11.803 | 11.848 |
| Remainder | 11.921 | 11.9 | 12.225 | 12.165 | 12.163 | 12.042 |
| Mask | 12.441 | 12.738 | 12.366 | 12.488 | 13.134 | 13.367 |
| Ripples | 117.455 | 115.552 | 114.968 | 116.42 | 115.572 | 140.346 |

## Chromium 159.0.8154.58

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 11.9 | 11.1 | 10.9 | 10.9 | 11.6 | 10.9 |
| Median | 18 | 18.7 | 17.7 | 18.1 | 17.9 | 17.9 |
| Between | 19.6 | 19.4 | 19.9 | 19.3 | 19.5 | 27.7 |
| Quotient | 13.8 | 13.9 | 13.9 | 14.2 | 14.2 | 13.9 |
| Remainder | 12.7 | 12.7 | 12.6 | 12.8 | 12.7 | 12.6 |
| Mask | 12.9 | 13 | 13 | 13.1 | 13.8 | 13.8 |
| Ripples | 94.6 | 93.5 | 93.2 | 94.6 | 93.4 | 111.5 |

## Firefox 162.0

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 13 | 14 | 14 | 14 | 13 | 12 |
| Median | 17 | 17 | 17 | 17 | 17 | 17 |
| Between | 16 | 16 | 16 | 15 | 15 | 18 |
| Quotient | 12 | 12 | 12 | 12 | 12 | 12 |
| Remainder | 49 | 48 | 49 | 49 | 48 | 48 |
| Mask | 10 | 10 | 11 | 10 | 11 | 11 |
| Ripples | 106 | 107 | 107 | 111 | 107 | 117 |

## Scalar and SIMD batches

[This separate Node run](batch.json) compares Kern with itself. Run `node bench/web/batch.mjs` after building the compiler. Both variants check the same 524,289 rows, including the final unpaired row. Each block restores the input before timing, calls the exported map once and checks every result against the other variant. The run alternates execution order, warms up six times and keeps 31 blocks. Copying the inputs and comparing the outputs fall outside the timed interval. These are medians in milliseconds. The host throttle counter increased during this short run.

| Task | Scalar | SIMD | Scalar bytes | SIMD bytes |
| --- | ---: | ---: | ---: | ---: |
| Clamp | 0.249 | 0.204 | 148 | 245 |
| Median | 0.681 | 0.617 | 290 | 441 |
| Between | 0.661 | 0.530 | 260 | 379 |
| Mask | 0.656 | 0.559 | 259 | 370 |

These sizes include the batch exports. SIMD reduced the observed median on each workload and added code to each module. This test does not compare auto-vectorization between languages.

## Reproduce

Use the root of the repository with Node, Clang, LLD, LLVM tools, WABT and Rust with the `wasm32-unknown-unknown` standard library. Put Zig and AssemblyScript’s `asc` on PATH to include them. Missing optional languages are recorded in `missing`. A failing installed compiler aborts the comparison. The published run included both optional languages.

```sh
make solver kern
KERN_WABT=1 make wasm-bench
```

For the browser runs install Playwright for Python and the requested browsers. The script uses system Chromium when present. To record host variability, choose an available CPU and a new output file. Keep host and process files local.

```sh
python3 bench/web/build.py
python3 -m evaluation.observe run --cpu 8 -o build/wasm.host.json -- \
  python3 bench/web/bench.py --modules build/web-bench/modules.json \
  --engines node chromium firefox
python3 -m evaluation.observe report build/wasm.host.json
```

Inspect `build/web-bench/results.json` and the generated `.wat` and `.wasm` files. Rebuild without `--modules` whenever a compiler or source changes. The [host observer](../../evaluation/observe) records the run separately. The sampler cannot see every short-lived process, and this run lacked complete GPU and power telemetry.

## Implementations

| Language | Programs |
| --- | --- |
| Kern | [Clamp](../clamp.kn), [median](../median.kn), [between](../between.kn), [quotient](quotient.kn), [remainder](remainder.kn), [mask](../../examples/mask.kn), [ripples](../../docs/web/ripples.kn) |
| C and C++ | [Freestanding functions](kernels.c) |
| Rust | [No standard library](../rust/src/lib.rs) |
| Zig | [ReleaseFast](kernels.zig) |
| AssemblyScript | [Optimized stub runtime](kernels.ts) |
