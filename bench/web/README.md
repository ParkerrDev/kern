# WebAssembly measurements

[Build a module](../../docs/web.md) · [Run the shader](https://parkerrdev.github.io/kern/web/) · [Inspect all samples](samples.json)

The checked demo module fell from **582 to 517 bytes**. It computes a 960 × 400 frame in a median of 1.17 to 1.50 ms across these four runtimes, excluding display. Kern recorded the lowest frame median in three runtimes and tied C to the displayed precision in Chromium. Zig recorded the lowest Node median for the scalar pixel task.

**Treat the times as exploratory.** The host reported CPU pressure and throttling. GPU throttling was also observed during the frame test. These runs have no standing in the independent evaluation. The samples show how much the times vary, including when two languages produce identical code.

## How to read the results

- [Complete frames](frames.json) measure one call to the exported renderer per frame. [The harness](frames.py) takes the demo module, substitutes each language’s normalized pixel function and verifies that Kern’s version matches the published module byte for byte. All six use the same Kern frame loop and 1,572,864 bytes of allocated linear memory. That number excludes engine and host memory. This isolates the pixel function inside a common renderer. It says nothing about a peer’s own hand-tuned frame loop.
- [The frame runner](frames.js) changes the wave center and phase each block, rotates and reverses the language order, clears the output and times 12 renders of that scene. It compares all 384,000 pixels of the final frame with a separate JavaScript calculation after each block. The table divides the median of 15 blocks by 12. It excludes three warmups, module startup, canvas drawing and presentation. Clock resolution can be coarser than the displayed precision.
- [Scalar samples](samples.json) cover seven functions. On five, Kern produces exactly the same bytes as C, C++ and Rust. For division and remainder all six languages produce the same normalized module. Differences between timings of identical code count as noise.
- [Kern batches](batch.json) compare the scalar and SIMD exports on 524,289 rows, including one leftover row. [The runner](batch.mjs) alternates order, restores the input before each call and compares all outputs afterward. It keeps 31 blocks after six warmups. SIMD lowered each observed median and increased the size of each module. This short run had three host observations and a rising throttle counter.

## A full application in a worker

[Rune Paint](../../rune/paint) runs as a checked Kern byte stream. [The runner](paint.py) compiles the renderer and a linear blur probe from source. Each runtime checks 411 scenes, 24 floating-point blur cases and 125 malformed inputs. Correct outputs must match both the byte count and SHA-256 of the existing fixtures. Malformed inputs must return status 64 without output or a trap. The largest texture test reads the last texel in a 2048 × 2048 atlas.

[All samples](paint.json) include a fresh instance, memory growth, input copy and output copy. Browser runs also include posting to a worker and transferring the result back. Node calls the wrapper directly. [The timer](paint.js) excludes compilation, worker setup, hashing, decoding fixtures and displaying the image. After checking the corpus it rotates five scenes for three warmups and 15 recorded rounds, verifying each frame outside the timer. The one build time per module is diagnostic only.

The renderer reserves 195,536,016 bytes of address space for its buffers and tables before input and output. Resident memory was not measured. The monitor flagged CPU pressure and both CPU and GPU throttling during the run. A separate [pilot on CPU 27](paint-pilot.json) checked the same outputs without host monitoring. Both runs used low scheduling priority. The table reports the monitored run on CPU 8. No peer implementation ran this application. The six-language frame comparison below measures a separate shader.

## Counting bytes

Kern SIMD had the lowest observed median in five of eight cases. It tied in Firefox on 4,093 bytes and trailed the wide C and C++ implementations on both WebKit inputs. A 0.01 ms gap in Node on the shorter buffer is too small to call a win. The rerun still recorded CPU and I/O pressure, rising throttle counters and one 1,818 ms WebKit sample for the plain AssemblyScript implementation.

[Kern](count.kn), [C and C++](count.c), [Rust](../rust/src/lib.rs), [Zig](count.zig) and [AssemblyScript](count.ts) count a selected byte in the same unaligned input. The tables report median **milliseconds per block**. Lower is faster. Each block scans either 4,093 bytes 65,536 times or 1 MiB 256 times. These are repeated reads of resident memory. The clock includes the JavaScript calls and storing their results. It excludes loading, copying the input, building, allocating memory and verifying the answers.

- [The build](count.py) isolates each compiled function in a common memory layout with an i32 entry point. Kern retains its slice and key checks and converts the arguments to i64. The Kern stream entry is tested separately with newline as the key. Driver sizes include the entry point. They do not describe complete application downloads.
- Plain language names use ordinary source, with autovectorization enabled for C, C++, Rust and Zig. The vector column shows whether vector instructions occur in the measured body. SIMD rows use explicit vector operations. C and C++ also run a wide variant with Kern's strategy of batching at most 248 vectors before widening the lane totals. Rust uses a safe slice iterator. There is no hand-tuned Rust SIMD result in this comparison.
- [The runner](count.js) checks originals and isolated functions against independent histograms, including empty, partial, full and all-matching buffers. It varies the key, shuffles each block, keeps 15 rounds after three warmups and verifies every timed result. Each runtime makes 15,405,274 checks, including 9,946 before timing.
- After the [first run](count-first.json) on CPU 8, Kern began combining adjacent vector loads in pairs. A [repeat with the new code](count-contention.json) saw heavy contention on CPU 8. One Node sample took over 11 seconds. The tables use [a complete rerun on CPU 10](count.json) with identical binaries, engines and order. All three records retain every measured sample. This is a tuning study on one laptop. Background activity, throttling and coarse browser timers limit the conclusions. Identical driver bytes count as a tie.

## Build and startup protocol

[The Linux build study](cost.py) extracts the shader and its dependencies from the same sources used for the scalar comparison. Each toolchain builds a standalone pixel function. The setup checks every original export and its common driver against 32,768 independent reference values. Each of [90 timed artifacts](cost.json) must then match its verified module by SHA-256. The normalized pixel functions match the execution study. A first attempt using Clang’s default link path changed the generated function, so the recorded run uses the same explicit wasm-ld link as the scalar study.

- Build time is the median elapsed time over 15 shuffled rounds from launching a compiler to a linked module, including tool startup and Kern’s solver. The harness prepares sources and resolves Rust's mangled symbol before timing. It creates fresh output directories and uses warm tools and filesystem caches. Zig gets a fresh local cache and a shared global cache. The languages supply different guarantees. Kern checks the declared output range, while the other toolchains compile implementations of the same function.
- CPU and peak resident memory come from Linux wait4. The harness adds CPU across the commands and takes the largest reported peak for each build. This peak can include inherited memory and misses simultaneous memory across processes. Size columns count each original standalone module and its level 9 gzip form. Export names, extra memory and runtime sections differ. Compare the normalized table for just the function.
- [Startup](startup.json) uses [31 fresh Node processes per language](startup.cjs). Starting with the same verified bytes in memory, it synchronously constructs the module and instance and computes one checked pixel. The total excludes starting Node and reading the file. It includes clock reads and any lazy work for that invocation. Exported memory counts only visible Wasm memory at that point. Zero leaves engine and host allocations unmeasured.

Both tables include the full observed time range. The unusually long samples remain in the data. CPU pressure and throttle counters rose during both runs. These are single-function measurements on one machine. Project build times, network delivery and browser startup remain unmeasured.

<!-- web results -->

## Frame compute time in milliseconds

| Runtime | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 1.384 | 1.456 | 1.456 | 1.462 | 1.462 | 1.670 |
| Chromium | 1.400 | 1.400 | 1.408 | 1.408 | 1.408 | 1.650 |
| Firefox | 1.500 | 1.583 | 1.583 | 1.583 | 1.667 | 1.667 |
| WebKit | 1.167 | 1.333 | 1.333 | 1.250 | 1.333 | 2.917 |

## Build and download for one pixel function

| Language | Build ms | Range ms | CPU ms | Peak MiB | Bytes | Gzip bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | 9.97 | 8.89 to 10.53 | 9.73 | 35.9 | 292 | 220 |
| C | 25.74 | 23.66 to 28.04 | 25.20 | 98.6 | 310 | 225 |
| C++ | 26.05 | 24.10 to 27.36 | 25.34 | 99.1 | 310 | 225 |
| Rust | 31.87 | 29.75 to 33.44 | 31.18 | 107.2 | 345 | 266 |
| Zig | 38.50 | 36.33 to 64.86 | 36.41 | 87.6 | 310 | 225 |
| AssemblyScript | 789.41 | 775.77 to 844.90 | 785.01 | 239.3 | 319 | 227 |

## First pixel on Node v26.14.0

| Language | Median µs | Range µs | Exported memory bytes |
| --- | ---: | ---: | ---: |
| Kern | 120.24 | 107.09 to 694.32 | 0 |
| C | 130.10 | 115.09 to 3128.78 | 65536 |
| C++ | 132.25 | 115.74 to 162.56 | 65536 |
| Rust | 134.28 | 116.75 to 152.33 | 65536 |
| Zig | 129.71 | 112.53 to 149.68 | 65536 |
| AssemblyScript | 131.52 | 119.17 to 148.22 | 0 |

## Normalized module size in bytes

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 58 | 58 | 58 | 58 | 58 | 58 |
| Median | 80 | 80 | 80 | 80 | 80 | 80 |
| Between | 50 | 50 | 50 | 50 | 50 | 59 |
| Quotient | 41 | 41 | 41 | 41 | 41 | 41 |
| Remainder | 41 | 41 | 41 | 41 | 41 | 41 |
| Mask | 49 | 49 | 49 | 49 | 52 | 52 |
| Ripples | 292 | 293 | 293 | 295 | 293 | 302 |

## Scalar time in milliseconds per block

### Node v26.14.0

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 9.902 | 10.014 | 9.910 | 9.797 | 9.886 | 9.849 |
| Median | 16.576 | 16.525 | 16.373 | 16.661 | 16.596 | 16.615 |
| Between | 15.340 | 15.310 | 15.509 | 15.326 | 15.401 | 21.545 |
| Quotient | 11.498 | 11.491 | 11.562 | 11.468 | 11.482 | 11.473 |
| Remainder | 10.668 | 10.592 | 10.800 | 10.627 | 10.633 | 10.622 |
| Mask | 10.943 | 11.059 | 10.951 | 10.997 | 11.732 | 11.622 |
| Ripples | 114.326 | 114.719 | 114.925 | 115.315 | 112.657 | 137.577 |

### Chromium 159.0.8154.58

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 12.000 | 12.100 | 12.100 | 12.100 | 12.200 | 12.100 |
| Median | 20.500 | 20.300 | 20.500 | 20.300 | 20.100 | 20.200 |
| Between | 19.800 | 19.900 | 19.500 | 19.300 | 19.500 | 26.200 |
| Quotient | 12.800 | 12.100 | 12.800 | 12.400 | 12.800 | 12.500 |
| Remainder | 10.900 | 11.300 | 11.500 | 10.900 | 11.100 | 11.100 |
| Mask | 12.000 | 12.000 | 11.900 | 11.900 | 12.900 | 12.600 |
| Ripples | 106.700 | 108.400 | 112.100 | 115.100 | 107.400 | 133.000 |

### Firefox 162.0

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 13.000 | 13.000 | 13.000 | 13.000 | 13.000 | 12.000 |
| Median | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 |
| Between | 15.000 | 15.000 | 15.000 | 15.000 | 15.000 | 18.000 |
| Quotient | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 |
| Remainder | 47.000 | 48.000 | 48.000 | 48.000 | 49.000 | 49.000 |
| Mask | 10.000 | 11.000 | 10.000 | 11.000 | 11.000 | 12.000 |
| Ripples | 105.000 | 106.000 | 105.000 | 110.000 | 105.000 | 115.000 |

### WebKit 27.2

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 9.000 | 9.000 | 9.000 | 9.000 | 13.000 | 13.000 |
| Median | 14.000 | 14.000 | 15.000 | 15.000 | 25.000 | 25.000 |
| Between | 14.000 | 13.000 | 13.000 | 14.000 | 22.000 | 25.000 |
| Quotient | 46.000 | 46.000 | 47.000 | 46.000 | 46.000 | 47.000 |
| Remainder | 47.000 | 46.000 | 46.000 | 46.000 | 46.000 | 47.000 |
| Mask | 12.000 | 11.000 | 11.000 | 11.000 | 20.000 | 20.000 |
| Ripples | 80.000 | 89.000 | 88.000 | 87.000 | 102.000 | 189.000 |

## Kern batch time in milliseconds on Node v26.14.0

| Task | Scalar | SIMD | Scalar bytes | SIMD bytes |
| --- | ---: | ---: | ---: | ---: |
| Clamp | 0.204 | 0.166 | 148 | 245 |
| Median | 0.599 | 0.567 | 290 | 439 |
| Between | 0.541 | 0.434 | 260 | 379 |
| Mask | 0.525 | 0.424 | 259 | 370 |

## Rune Paint worker round trips in milliseconds

The renderer uses 64,412 bytes (19,893 bytes gzipped). Both programs together passed 560 cases per engine. Node ran on the calling thread. Browsers used a worker.

| Runtime | Geometry | Transforms | Blur | Images | Backdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| Node v26.14.0 | 30.25 | 86.60 | 133.96 | 56.91 | 146.12 |
| Chromium 159.0.8154.58 | 28.70 | 80.80 | 127.40 | 52.60 | 132.80 |
| Firefox 162.0 | 31.00 | 91.00 | 144.00 | 63.00 | 209.00 |
| WebKit 27.2 | 33.00 | 91.00 | 136.00 | 62.00 | 153.00 |

## Byte count in milliseconds per block at 4,093 bytes per call

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 17.82 | 17.80 | 21.00 | 22.00 |
| Kern SIMD | yes | 483 | 3.24 | 3.30 | 4.00 | 8.00 |
| C | yes | 319 | 32.02 | 25.40 | 28.00 | 31.00 |
| C SIMD | yes | 480 | 5.83 | 5.90 | 6.00 | 9.00 |
| C wide | yes | 769 | 3.28 | 3.40 | 4.00 | 7.00 |
| C++ | yes | 319 | 32.45 | 25.40 | 28.00 | 32.00 |
| C++ SIMD | yes | 480 | 5.87 | 6.00 | 6.00 | 9.00 |
| C++ wide | yes | 769 | 3.25 | 3.40 | 4.00 | 7.00 |
| Rust | yes | 331 | 31.92 | 25.50 | 28.00 | 37.00 |
| Zig | yes | 333 | 49.06 | 41.90 | 27.00 | 31.00 |
| Zig SIMD | yes | 526 | 5.83 | 5.90 | 6.00 | 9.00 |
| AssemblyScript | no | 109 | 112.60 | 112.10 | 116.00 | 125.00 |
| AssemblyScript SIMD | yes | 162 | 6.93 | 7.20 | 7.00 | 12.00 |

## Byte count in milliseconds per block at 1,048,576 bytes per call

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 17.64 | 17.40 | 23.00 | 19.00 |
| Kern SIMD | yes | 483 | 2.52 | 2.50 | 3.00 | 4.00 |
| C | yes | 319 | 31.58 | 25.00 | 29.00 | 26.00 |
| C SIMD | yes | 480 | 5.22 | 5.00 | 5.00 | 6.00 |
| C wide | yes | 769 | 2.89 | 2.80 | 4.00 | 3.00 |
| C++ | yes | 319 | 31.72 | 24.70 | 28.00 | 26.00 |
| C++ SIMD | yes | 480 | 5.41 | 5.00 | 6.00 | 5.00 |
| C++ wide | yes | 769 | 2.96 | 2.80 | 4.00 | 3.00 |
| Rust | yes | 331 | 31.86 | 24.70 | 29.00 | 35.00 |
| Zig | yes | 333 | 49.15 | 41.90 | 28.00 | 26.00 |
| Zig SIMD | yes | 526 | 5.27 | 5.10 | 6.00 | 6.00 |
| AssemblyScript | no | 109 | 115.20 | 112.40 | 122.00 | 118.00 |
| AssemblyScript SIMD | yes | 162 | 6.69 | 6.20 | 7.00 | 9.00 |

<!-- end web results -->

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

## Scalar protocol

Each scalar time is a median of 15 samples in milliseconds. Lower is faster. Each sample processes 32,768 input rows 768 times, or 25,165,824 evaluations. The input buffer is reused. The shader row evaluates a single pixel per invocation, without a canvas or presentation cost.

Every toolchain compiles a scalar function that takes and returns signed 64-bit integers. [The build script](build.py) extracts the function with WABT, checks its signature and rejects helpers, globals and memory operations. It reassembles the same function body under the export name `main` in two ways.

- For sizes and code identity it emits a module with just that function. This excludes toolchain metadata, start functions, unrelated exports, runtimes and memory. These are normalized sizes. A full app download also includes its host code and optional batch support.
- For timing it adds the same Wasm loop, input loads and output stores to every function. The driver runs inside Wasm, with one host call per pass. Startup, fetching, compilation, verification, host buffer copies, peak memory, power and DOM work fall outside this interval.

[The runner](measure.js) compares the original export and the loop output against independent reference answers for every input before timing. It rechecks every output after each block. A mismatch stops the run. Inputs include signed limits, ties and a deterministic mix of small and full-width integers. Ripple inputs include a band of pixels from the example. The runner shuffles language order for each block, discards three explicit warmups and retains every timed block. Task order is fixed. The clock is `performance.now()`. Its resolution varies by engine.

The recorded host was an Intel Core i9-14900HX running Linux x86-64, with the workload pinned to logical CPU 8. Node and Chromium both use V8. Firefox uses SpiderMonkey. The Linux WebKit build uses JavaScriptCore. We did not test Safari on Apple hardware. C and C++ share Clang and a freestanding implementation. They use separate compilation modes in one compiler family. Tool versions, measured times, normalized module hashes, observed risks and gaps are in [samples.json](samples.json). Each rerun can have different host conditions. No result here establishes a performance guarantee.

## Reproduce

Use the root of the repository with Node, Clang, LLD, LLVM tools, WABT and Rust with the `wasm32-unknown-unknown` standard library. Put Zig and AssemblyScript’s `asc` on PATH. The byte count comparison requires all six languages. The scalar suite records any missing optional languages in `missing`. A failing installed compiler aborts the comparison.

```sh
make solver kern
KERN_WABT=1 make wasm-bench
python3 bench/web/count.py --engines node chromium firefox webkit
python3 bench/web/frames.py --modules build/web-bench/modules.json
python3 bench/web/paint.py --engines node chromium firefox webkit
node bench/web/batch.mjs > build/web-bench/batch.json
python3 bench/web/cost.py
python3 bench/web/cost.py --startup --rounds 31
python3 bench/web/report.py
```

For the browser runs install Playwright for Python and the requested browsers. The script uses system Chromium when present. To record host variability, choose an available CPU and a new output file. Keep host and process files local.

```sh
python3 bench/web/build.py
python3 -m evaluation.observe run --cpu 8 -o build/wasm.host.json -- \
  python3 bench/web/bench.py --modules build/web-bench/modules.json \
  --engines node chromium firefox webkit
python3 -m evaluation.observe report build/wasm.host.json
```

Repeat with `bench/web/frames.py` and `bench/web/paint.py`, using a separate host file for each. To compare the rebuilt module hashes with the saved observations after running the suites, use `python3 bench/web/report.py --rebuilt`. The default report check reads the committed observations and demo. It does not replace them with newer times.

Inspect `build/web-bench/results.json` and the generated `.wat` and `.wasm` files. Rebuild without `--modules` whenever a compiler or source changes. The [host observer](../../evaluation/observe) records the run separately. The sampler cannot see every short-lived process, and this run lacked complete GPU and power telemetry.

## Implementations

| Language | Programs |
| --- | --- |
| Kern | [Clamp](../clamp.kn), [median](../median.kn), [between](../between.kn), [quotient](quotient.kn), [remainder](remainder.kn), [mask](../../examples/mask.kn), [ripples](../../docs/web/ripples.kn) |
| C and C++ | [Freestanding functions](kernels.c) |
| Rust | [No standard library](../rust/src/lib.rs) |
| Zig | [ReleaseFast](kernels.zig) |
| AssemblyScript | [Optimized stub runtime](kernels.ts) |
