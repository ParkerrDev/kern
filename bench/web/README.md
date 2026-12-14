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

## Moving data to a worker

For bytes already in memory, **transferring ownership beat cloning** in all three browsers on this host. The caller loses access to a transferred ArrayBuffer. Both paths still copy the input into Wasm memory. Running on the calling thread avoids messaging but can block the page.

For a Blob, the fastest path varied. Chromium and Firefox were quickest when the caller buffered the Blob and transferred the resulting ArrayBuffer. Sending the Blob to the worker was quicker than relaying individual chunks in those two browsers. In WebKit the worker could not read the cloned Blob, so all 72 sends used the SDK fallback. WebKit took 70 ms per block for explicit chunks and 72 ms with the fallback.

The [runner](transport.py) loads one compiled counter in each browser. [Each block](transport.js) times four successive 8 MiB inputs. It includes file reads for the Blob paths, worker messaging where applicable, copying into a fresh instance, execution and returning the eight-byte count. It excludes compilation, worker startup, creating the input and verifying the output. The Blob data starts in memory. This does not measure disk speed or peak memory.

[All 15 rounds](transport.json) keep their order and outliers. Each browser checked 432 results including three warmups. An [earlier run](transport-first.json) covered the five paths available before direct Blob support. The first attempt to add that path stopped on a WebKit read error. The table uses the complete rerun with the fallback. Both complete runs used CPU 2 with CPU pressure and throttling. This comparison measures Kern SDK choices on one laptop.

## Counting lines in a file

The [direct Kern program](../../examples/linecount.kn) takes one copy from a JavaScript view into a declared input buffer. The [reader variant](copied.kn) copies the same bytes again through `read`. In the [side-by-side run](files.json) the direct path needed two Wasm pages (128 KiB) instead of three (192 KiB). These are linear memory capacities. Browser buffers, code, stacks and process memory are additional.

The direct version had lower resident medians than the reader in Node, Chromium and WebKit. Firefox tied. C and C++ led the resident test in Node, Chromium and Firefox. Repeated file reads had different leaders. The lowest medians came from C++ on Node, AssemblyScript on Chromium and Kern on Firefox and WebKit. Some gaps were one timer tick. In Firefox the browser changed its read sizes, yielding 289 to 644 calls per file across the measured cases. The [raw record](files.json) includes each call count.

- [Build and input](files.py) uses a 16 MiB deterministic binary file containing 65,971 newline bytes. The harness verifies its digest before timing. Each engine starts with a warm file and compiled modules. The file test reads the entire file once per sample. The resident test processes the same bytes from memory four times per sample.
- [The runner](files.js) uses the original Wasm exports. Each pass includes fresh instantiation, input copies, calls on slices up to 64 KiB and finalizing the count. Both Kern versions keep the running total and checked arithmetic inside Wasm. The other five Wasm languages use their compiled counters from the byte test with JavaScript adding the totals. A plain JavaScript loop runs without a Wasm copy. C and C++ produced identical binaries. The size of a browser read can vary independently of the 64 KiB cap.
- A Python byte count checks every answer outside the timer. Three warmups precede 15 measured blocks with shuffled implementations. The [initial run](files-first.json) measured the reader under the label Kern SIMD before the direct path existed. The report checks that its binary stayed identical. The two runs used CPU 2 under CPU pressure and throttling. The test cannot establish cold disk performance or a language-wide ranking.

## Counting bytes

Across six sizes and four runtimes, Kern SIMD had a lower median than the fastest other implementation in 12 cases, tied in two and trailed in ten. **The 64-byte input and WebKit are the clearest gaps.** Every runtime had a faster peer for 64 bytes. WebKit had a faster peer at every size. Both ties were in Firefox.

The [fixed run](count.json) starts three bytes past a 16-byte boundary. The [rotating run](count-offsets.json) cycles through all 16 offsets with a different input seed. The tables show median milliseconds for one block of repeated calls on resident memory. Call counts vary by size. The timer includes JavaScript calls, computing the pointer and key and storing answers. It excludes loading, allocating, copying data into the module and checking results.

- [Kern](count.kn), [C and C++](count.c), [Rust](../rust/src/lib.rs), [Zig](count.zig) and [AssemblyScript](count.ts) count a selected byte. [The build](count.py) puts each compiled function behind the same i32 interface. Kern still converts to i64 and checks the slice and key. Driver size includes the wrapper. The full Kern program reads in 64 KiB chunks and counts newlines.
- Plain names use ordinary source. C, C++, Rust and Zig allow autovectorization. The vector column records actual vector instructions. SIMD rows request them explicitly. C and C++ also have a wide loop that batches up to 248 vectors before widening, plus an aligned variant that handles the prefix and suffix like Kern. Rust uses a safe slice iterator. There is no hand-tuned Rust SIMD entry.
- [The runner](count.js) checks original modules and isolated functions against independent histograms. It varies the key, shuffles each block, keeps 15 rounds after three warmups and checks every timed result. Each runtime makes 17,775,390 checks in the fixed run and 178,208,286 in the rotating run.
- Each C and C++ pair produced the same driver bytes. Their timing differences illustrate noise. The summary compares Kern against the lowest other median, even when that gives identical drivers two chances. Browser timers can round a whole block to a few milliseconds. In Firefox at 1 MiB, Kern took less time than aligned C in six paired rounds, the same time in seven and more time in two.
- Both runs used CPU 2 on one laptop. Host observations flagged CPU and I/O pressure and throttling. These rankings describe these runs only. In exploratory tests with a smaller field and longer timing blocks the WebKit ordering sometimes reversed. A repeat on a quiet second machine is still needed.

The [first run](count-first.json), [contended repeat](count-contention.json) and [paired-load run](count-paired.json) preserve earlier implementations and all their outliers, including a Node sample over 11 seconds. The current harness adds aligned C and C++ controls and computes an offset on every call. The CPU and order changed too. Comparing absolute times across these revisions cannot isolate a compiler speedup.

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

## Browser input time in milliseconds

Median for four consecutive 8 MiB inputs, including computation and output. Lower is faster.

| Browser | Local | Clone | Transfer | Buffer Blob | Stream chunks | Send Blob |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chromium 159.0.8154.58 | 11.70 | 32.50 | 13.50 | 45.90 | 67.10 | 49.40 |
| Firefox 162.0 | 12.00 | 29.00 | 13.00 | 22.00 | 41.00 | 28.00 |
| WebKit 27.2 | 17.00 | 23.00 | 15.00 | 72.00 | 70.00 | 72.00 |

## One 16 MiB file

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 4.625 | 11.600 | 19.000 | 15.000 |
| Kern read | 192 | 5.124 | 11.600 | 20.000 | 17.000 |
| C aligned | 128 | 4.624 | 11.200 | 20.000 | 16.000 |
| C++ aligned | 128 | 4.455 | 11.000 | 20.000 | 16.000 |
| Rust | 128 | 6.603 | 12.800 | 23.000 | 18.000 |
| Zig SIMD | 128 | 4.755 | 11.100 | 20.000 | 16.000 |
| AssemblyScript SIMD | 128 | 4.775 | 10.700 | 20.000 | 16.000 |
| JavaScript | n/a | 84.019 | 89.600 | 53.000 | 24.000 |

## Four resident 16 MiB inputs

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 2.904 | 3.000 | 4.000 | 5.000 |
| Kern read | 192 | 4.393 | 4.400 | 4.000 | 6.000 |
| C aligned | 128 | 2.624 | 2.900 | 3.000 | 5.000 |
| C++ aligned | 128 | 2.475 | 2.700 | 3.000 | 5.000 |
| Rust | 128 | 11.016 | 9.900 | 10.000 | 13.000 |
| Zig SIMD | 128 | 3.371 | 3.400 | 4.000 | 6.000 |
| AssemblyScript SIMD | 128 | 3.690 | 3.900 | 4.000 | 7.000 |
| JavaScript | n/a | 290.248 | 299.300 | 79.000 | 33.000 |

## Byte count at 4,093 bytes, fixed start

Median milliseconds for 65,536 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 22.99 | 25.70 | 28.00 | 28.00 |
| Kern SIMD | yes | 590 | 3.86 | 4.20 | 4.00 | 10.00 |
| C | yes | 319 | 42.00 | 35.60 | 36.00 | 38.00 |
| C SIMD | yes | 480 | 7.62 | 8.20 | 8.00 | 11.00 |
| C wide | yes | 769 | 4.37 | 4.80 | 5.00 | 8.00 |
| C aligned | yes | 893 | 4.08 | 4.40 | 5.00 | 8.00 |
| C++ | yes | 319 | 41.98 | 35.30 | 36.00 | 40.00 |
| C++ SIMD | yes | 480 | 7.67 | 8.30 | 8.00 | 11.00 |
| C++ wide | yes | 769 | 4.32 | 4.70 | 5.00 | 8.00 |
| C++ aligned | yes | 893 | 4.09 | 4.40 | 5.00 | 8.00 |
| Rust | yes | 331 | 42.19 | 34.80 | 36.00 | 47.00 |
| Zig | yes | 333 | 64.77 | 59.60 | 36.00 | 49.00 |
| Zig SIMD | yes | 526 | 7.75 | 8.40 | 9.00 | 14.00 |
| AssemblyScript | no | 109 | 146.23 | 158.80 | 147.00 | 155.00 |
| AssemblyScript SIMD | yes | 162 | 9.30 | 10.00 | 10.00 | 16.00 |

## Byte count at 1,048,576 bytes, fixed start

Median milliseconds for 256 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 22.43 | 36.30 | 27.00 | 23.00 |
| Kern SIMD | yes | 590 | 3.34 | 5.40 | 3.00 | 5.00 |
| C | yes | 319 | 40.78 | 54.00 | 35.00 | 32.00 |
| C SIMD | yes | 480 | 6.93 | 11.20 | 7.00 | 7.00 |
| C wide | yes | 769 | 3.88 | 7.00 | 4.00 | 4.00 |
| C aligned | yes | 893 | 3.62 | 6.70 | 4.00 | 4.00 |
| C++ | yes | 319 | 40.45 | 53.50 | 36.00 | 32.00 |
| C++ SIMD | yes | 480 | 6.80 | 11.30 | 7.00 | 7.00 |
| C++ wide | yes | 769 | 3.93 | 6.70 | 4.00 | 4.00 |
| C++ aligned | yes | 893 | 3.70 | 6.60 | 4.00 | 4.00 |
| Rust | yes | 331 | 40.50 | 55.20 | 35.00 | 43.00 |
| Zig | yes | 333 | 63.43 | 81.50 | 34.00 | 44.00 |
| Zig SIMD | yes | 526 | 6.81 | 11.30 | 8.00 | 10.00 |
| AssemblyScript | no | 109 | 143.60 | 212.00 | 145.00 | 146.00 |
| AssemblyScript SIMD | yes | 162 | 8.40 | 13.30 | 8.00 | 11.00 |

## Byte count at 64 bytes, rotating starts

Median milliseconds for 524,288 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 6.81 | 8.30 | 8.00 | 37.00 |
| Kern SIMD | yes | 590 | 5.29 | 5.90 | 7.00 | 36.00 |
| C | yes | 319 | 9.05 | 9.50 | 9.00 | 38.00 |
| C SIMD | yes | 480 | 4.66 | 5.40 | 5.00 | 34.00 |
| C wide | yes | 769 | 4.49 | 5.40 | 5.00 | 34.00 |
| C aligned | yes | 893 | 4.53 | 5.40 | 6.00 | 35.00 |
| C++ | yes | 319 | 9.03 | 9.80 | 10.00 | 38.00 |
| C++ SIMD | yes | 480 | 4.59 | 5.40 | 5.00 | 35.00 |
| C++ wide | yes | 769 | 4.44 | 5.40 | 5.00 | 35.00 |
| C++ aligned | yes | 893 | 4.52 | 5.40 | 6.00 | 35.00 |
| Rust | yes | 331 | 9.08 | 9.90 | 9.00 | 39.00 |
| Zig | yes | 333 | 11.45 | 11.10 | 9.00 | 38.00 |
| Zig SIMD | yes | 526 | 4.75 | 5.60 | 5.00 | 35.00 |
| AssemblyScript | no | 109 | 21.13 | 21.80 | 23.00 | 56.00 |
| AssemblyScript SIMD | yes | 162 | 4.57 | 5.40 | 5.00 | 35.00 |

## Byte count at 1,021 bytes, rotating starts

Median milliseconds for 131,072 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 12.84 | 14.10 | 16.00 | 21.00 |
| Kern SIMD | yes | 590 | 3.32 | 4.00 | 4.00 | 12.00 |
| C | yes | 319 | 22.86 | 20.30 | 20.00 | 27.00 |
| C SIMD | yes | 480 | 4.80 | 5.40 | 5.00 | 12.00 |
| C wide | yes | 769 | 3.70 | 4.30 | 4.00 | 11.00 |
| C aligned | yes | 893 | 3.48 | 4.00 | 4.00 | 11.00 |
| C++ | yes | 319 | 22.94 | 20.20 | 20.00 | 27.00 |
| C++ SIMD | yes | 480 | 4.78 | 5.50 | 5.00 | 12.00 |
| C++ wide | yes | 769 | 3.69 | 4.30 | 4.00 | 11.00 |
| C++ aligned | yes | 893 | 3.51 | 3.90 | 4.00 | 11.00 |
| Rust | yes | 331 | 23.19 | 20.40 | 20.00 | 30.00 |
| Zig | yes | 333 | 33.79 | 31.60 | 20.00 | 31.00 |
| Zig SIMD | yes | 526 | 4.95 | 5.70 | 5.00 | 14.00 |
| AssemblyScript | no | 109 | 79.13 | 86.70 | 77.00 | 83.00 |
| AssemblyScript SIMD | yes | 162 | 5.73 | 6.40 | 6.00 | 15.00 |

## Byte count at 65,536 bytes, rotating starts

Median milliseconds for 4,096 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 24.10 | 24.70 | 27.00 | 23.00 |
| Kern SIMD | yes | 590 | 3.53 | 3.50 | 4.00 | 5.00 |
| C | yes | 319 | 44.77 | 33.00 | 36.00 | 34.00 |
| C SIMD | yes | 480 | 7.23 | 7.10 | 7.00 | 7.00 |
| C wide | yes | 769 | 4.02 | 3.90 | 4.00 | 4.00 |
| C aligned | yes | 893 | 4.01 | 3.70 | 4.00 | 4.00 |
| C++ | yes | 319 | 42.86 | 33.80 | 36.00 | 33.00 |
| C++ SIMD | yes | 480 | 7.46 | 7.00 | 7.00 | 7.00 |
| C++ wide | yes | 769 | 3.91 | 3.90 | 4.00 | 4.00 |
| C++ aligned | yes | 893 | 3.74 | 3.80 | 4.00 | 4.00 |
| Rust | yes | 331 | 42.77 | 33.80 | 36.00 | 42.00 |
| Zig | yes | 333 | 66.57 | 56.90 | 35.00 | 43.00 |
| Zig SIMD | yes | 526 | 7.08 | 6.90 | 8.00 | 9.00 |
| AssemblyScript | no | 109 | 154.96 | 160.00 | 148.00 | 145.00 |
| AssemblyScript SIMD | yes | 162 | 8.88 | 8.70 | 8.00 | 10.00 |

## Byte count at 524,309 bytes, rotating starts

Median milliseconds for 512 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 24.53 | 24.30 | 26.00 | 22.00 |
| Kern SIMD | yes | 590 | 3.62 | 3.50 | 3.00 | 5.00 |
| C | yes | 319 | 44.11 | 35.00 | 35.00 | 32.00 |
| C SIMD | yes | 480 | 6.96 | 7.10 | 7.00 | 7.00 |
| C wide | yes | 769 | 3.99 | 4.20 | 5.00 | 4.00 |
| C aligned | yes | 893 | 3.99 | 4.00 | 4.00 | 4.00 |
| C++ | yes | 319 | 43.85 | 34.20 | 35.00 | 32.00 |
| C++ SIMD | yes | 480 | 7.07 | 7.30 | 7.00 | 7.00 |
| C++ wide | yes | 769 | 3.88 | 4.10 | 4.00 | 4.00 |
| C++ aligned | yes | 893 | 3.84 | 3.90 | 4.00 | 3.00 |
| Rust | yes | 331 | 42.82 | 34.80 | 35.00 | 41.00 |
| Zig | yes | 333 | 66.34 | 60.80 | 34.00 | 42.00 |
| Zig SIMD | yes | 526 | 7.22 | 7.30 | 7.00 | 9.00 |
| AssemblyScript | no | 109 | 162.65 | 159.90 | 145.00 | 142.00 |
| AssemblyScript SIMD | yes | 162 | 8.94 | 8.80 | 9.00 | 10.00 |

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
python3 bench/web/count.py --vary-alignment --engines node chromium firefox webkit
python3 bench/web/transport.py
python3 bench/web/files.py --engines node chromium firefox webkit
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
