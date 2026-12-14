# WebAssembly measurements

[Build a module](../../docs/web.md) · [Run the shader](https://parkerrdev.github.io/kern/web/) · [Inspect all samples](samples.json)

The checked demo module is **507 bytes**, down from 517. It computed a 960 × 400 frame in a median of 1.67 to 1.92 ms across four runtimes, excluding display. Kern had the lowest median in Node, Chromium and Firefox. It tied Rust in WebKit. Zig recorded the lowest Firefox median for a single pixel.

[See the generated instructions](codegen.md) and the [paired measurements](#same-run-comparison-with-the-previous-compiler). Signed remainder by 32 took 77% less time in Firefox and 74% less in WebKit. The same change increased Wasm size by 14 bytes and showed no median improvement in Node or Chromium. The [first](paired.json), [second](paired2.json) and [third](paired3.json) trials retain every measured round.

**Treat the times as exploratory.** The host reported CPU pressure and throttling. GPU throttling was also observed during the frame test. These runs have no standing in the independent evaluation. The samples show how much the times vary, including when two languages produce identical code.

## How to read the results

- [Complete frames](frames.json) measure one call to the exported renderer per frame. [The harness](frames.py) takes the demo module, substitutes each language’s normalized pixel function and verifies that Kern’s version matches the published module byte for byte. All six use the same Kern frame loop and 1,572,864 bytes of allocated linear memory. That number excludes engine and host memory. This isolates the pixel function inside a common renderer. It says nothing about a peer’s own hand-tuned frame loop.
- [The frame runner](frames.js) changes the wave center and phase each block, rotates and reverses the language order, clears the output and times 12 renders of that scene. It compares all 384,000 pixels of the final frame with a separate JavaScript calculation after each block. The table divides the median of 15 blocks by 12. It excludes three warmups, module startup, canvas drawing and presentation. Clock resolution can be coarser than the displayed precision.
- [Scalar samples](samples.json) cover seven functions. Kern emits the same normalized bytes as C, C++ and Rust for the range check, division by seven and the bit mask. All six languages agree byte for byte on division by seven. Treat timing differences between identical binaries as noise.
- [Kern batches](batch.json) compare the scalar and SIMD exports on 524,289 rows, including one leftover row. [The runner](batch.mjs) alternates order, restores the input before each call and compares all outputs afterward. It keeps 31 blocks after six warmups. SIMD lowered each observed median and increased the size of each module. This short run had three host observations and a rising throttle counter.

## A full application in a worker

[Rune Paint](../../rune/paint) runs as a checked Kern byte stream. [The runner](paint.py) compiles the renderer and a linear blur probe from source. Each runtime checks 411 scenes, 24 floating-point blur cases and 125 malformed inputs. Correct outputs must match both the byte count and SHA-256 of the existing fixtures. Malformed inputs must return status 64 without output or a trap. The largest texture test reads the last texel in a 2048 × 2048 atlas.

[All samples](paint.json) include a fresh instance, memory growth, input copy and output copy. Browser runs also include posting to a worker and transferring the result back. Node calls the wrapper directly. [The timer](paint.js) excludes compilation, worker setup, hashing, decoding fixtures and displaying the image. After checking the corpus it rotates five scenes for three warmups and 15 recorded rounds, verifying each frame outside the timer. The one build time per module is diagnostic only.

The renderer reserves 195,536,016 bytes of address space for its buffers and tables before input and output. Resident memory was not measured. The monitor flagged CPU pressure and both CPU and GPU throttling during the run. A separate [pilot on CPU 27](paint-pilot.json) checked the same outputs without host monitoring. Both runs used low scheduling priority. The table reports the monitored run on CPU 8. No peer implementation ran this application. The six-language frame comparison below measures a separate shader.

## Moving data to a worker

For bytes already in memory, **transferring ownership beat cloning** in all three browsers on this host. The caller loses access to a transferred ArrayBuffer. Both paths still copy the input into Wasm memory. Running on the calling thread avoids messaging but can block the page.

For a Blob, Chromium and Firefox were quickest when the caller buffered the Blob and transferred the resulting ArrayBuffer. Sending the Blob to the worker was quicker than relaying individual chunks in those two browsers. In WebKit the worker could not read the cloned Blob, so all 72 sends used the SDK fallback. WebKit took 68 ms per block with both explicit chunks and the fallback.

The [runner](transport.py) loads one compiled counter in each browser. [Each block](transport.js) times four successive 8 MiB inputs. It includes file reads for the Blob paths, worker messaging where applicable, copying into a fresh instance, execution and returning the eight-byte count. It excludes compilation, worker startup, creating the input and verifying the output. The Blob data starts in memory. This does not measure disk speed or peak memory.

[All 15 rounds](transport.json) keep their order and outliers. Each browser checked 432 results including three warmups. An [earlier run](transport-first.json) covered five paths before direct Blob support. The [previous compiler](history/0f89b78/transport.json) and the latest run include WebKit's fallback. The latest run used CPU 2 under CPU pressure and throttling. This comparison measures Kern SDK choices on one laptop.

## Counting lines in a file

The [direct Kern program](../../examples/linecount.kn) takes one copy from a JavaScript view into a declared input buffer. The [reader variant](copied.kn) copies the same bytes again through `read`. In the [side-by-side run](files.json) the direct path needed two Wasm pages (128 KiB) instead of three (192 KiB). These are linear memory capacities. Browser buffers, code, stacks and process memory are additional.

The direct version had lower resident medians than the reader in all four runtimes. Aligned C led the resident test in Node and aligned C++ led in Chromium. Kern tied the lowest resident median in Firefox and WebKit. On repeated file reads, Zig SIMD led in Node, AssemblyScript SIMD led in Chromium and multiple entries tied for first in Firefox and WebKit. Some gaps were one timer tick. Firefox's read sizes varied, yielding 287 to 683 calls per file. The [raw record](files.json) includes each call count.

- [Build and input](files.py) uses a 16 MiB deterministic binary file containing 65,971 newline bytes. The harness verifies its digest before timing. Each engine starts with a warm file and compiled modules. The file test reads the entire file once per sample. The resident test processes the same bytes from memory four times per sample.
- [The runner](files.js) uses the original Wasm exports. Each pass includes fresh instantiation, input copies, calls on slices up to 64 KiB and finalizing the count. Both Kern versions keep the running total and checked arithmetic inside Wasm. The other five Wasm languages use their compiled counters from the byte test with JavaScript adding the totals. A plain JavaScript loop runs without a Wasm copy. C and C++ produced identical binaries. The size of a browser read can vary independently of the 64 KiB cap.
- A Python byte count checks every answer outside the timer. Three warmups precede 15 measured blocks with shuffled implementations. The [initial run](files-first.json) measured the reader under the label Kern SIMD before the direct path existed. The [next run](history/0f89b78/files.json) added direct input. The latest run changed both Kern counters. Each trial used CPU 2 under CPU pressure and throttling. This test cannot establish cold disk performance or a language-wide ranking.

## Counting bytes

Across six sizes and four runtimes, Kern SIMD had a lower median than the fastest other implementation in **14 cases, tied in two and trailed in eight**. At 64 bytes it trailed in Node, Chromium and Firefox and tied in WebKit. The other WebKit cases all had a faster peer. The paired test below compares the new compiler against its predecessor separately.

The [fixed run](count.json) starts three bytes past a 16-byte boundary. The [rotating run](count-offsets.json) cycles through all 16 offsets with a different input seed. The tables show median milliseconds for one block of repeated calls on resident memory. Call counts vary by size. The timer includes JavaScript calls, computing the pointer and key and storing answers. It excludes loading, allocating, copying data into the module and checking results.

- [Kern](count.kn), [C and C++](count.c), [Rust](../rust/src/lib.rs), [Zig](count.zig) and [AssemblyScript](count.ts) count a selected byte. [The build](count.py) puts each compiled function behind the same i32 interface. Kern still converts to i64 and checks the slice and key. Driver size includes the wrapper. The full Kern program reads in 64 KiB chunks and counts newlines.
- Plain names use ordinary source. C, C++, Rust and Zig allow autovectorization. The vector column records actual vector instructions. SIMD rows request them explicitly. C and C++ also have a wide loop that batches up to 248 vectors before widening, plus an aligned variant that handles the prefix and suffix like Kern. Rust uses a safe slice iterator. There is no hand-tuned Rust SIMD entry.
- [The runner](count.js) checks original modules and isolated functions against independent histograms. It varies the key, shuffles each block, keeps 15 rounds after three warmups and checks every timed result. Each runtime makes 17,775,390 checks in the fixed run and 178,208,286 in the rotating run.
- Each C and C++ pair produced the same driver bytes. Their timing differences illustrate noise. The summary compares Kern against the lowest other median, even when that gives identical drivers two chances. Browser timers can round a whole block to a few milliseconds. In Firefox at 1 MiB, Kern took less time than aligned C in nine paired rounds, the same time in three and more time in three.
- Both runs used CPU 2 on one laptop. Both recorded CPU pressure and rising throttle counters. The fixed run also recorded GPU throttling. These rankings describe these runs only. In exploratory tests with a smaller field and longer timing blocks the WebKit ordering sometimes reversed. A repeat on a quiet second machine is still needed.

The [previous compiler results](history/0f89b78) include fixed and rotating inputs, scalar functions, costs, frames, batches, files and browser transport. The [first run](count-first.json), [contended repeat](count-contention.json) and [paired-load run](count-paired.json) preserve earlier implementations and all their outliers, including a Node sample over 11 seconds. The current harness adds aligned C and C++ controls and computes an offset on every call. The CPU and order changed too. Comparing absolute times across these revisions cannot isolate a compiler speedup.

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
| Node | 1.864 | 1.957 | 1.953 | 1.942 | 1.963 | 2.229 |
| Chromium | 1.725 | 1.825 | 1.800 | 1.833 | 1.825 | 2.133 |
| Firefox | 1.917 | 2.083 | 2.167 | 2.083 | 2.083 | 2.167 |
| WebKit | 1.667 | 1.833 | 1.833 | 1.667 | 1.750 | 3.833 |

## Build and download for one pixel function

| Language | Build ms | Range ms | CPU ms | Peak MiB | Bytes | Gzip bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | 9.34 | 8.55 to 13.79 | 8.83 | 35.9 | 282 | 220 |
| C | 26.72 | 25.06 to 38.53 | 25.34 | 98.6 | 310 | 225 |
| C++ | 26.47 | 24.23 to 33.95 | 25.08 | 99.1 | 310 | 225 |
| Rust | 30.99 | 29.42 to 38.99 | 29.64 | 107.1 | 345 | 266 |
| Zig | 39.48 | 34.84 to 52.60 | 34.30 | 87.5 | 310 | 225 |
| AssemblyScript | 812.42 | 776.10 to 927.68 | 791.62 | 239.2 | 319 | 227 |

## First pixel on Node v26.14.0

| Language | Median µs | Range µs | Exported memory bytes |
| --- | ---: | ---: | ---: |
| Kern | 124.16 | 111.75 to 810.53 | 0 |
| C | 132.97 | 120.79 to 1223.35 | 65536 |
| C++ | 135.43 | 127.94 to 160.51 | 65536 |
| Rust | 136.48 | 125.50 to 779.72 | 65536 |
| Zig | 134.26 | 120.89 to 229.80 | 65536 |
| AssemblyScript | 136.16 | 125.29 to 669.08 | 0 |

## Normalized module size in bytes

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 56 | 58 | 58 | 58 | 58 | 58 |
| Median | 80 | 80 | 80 | 80 | 80 | 80 |
| Between | 50 | 50 | 50 | 50 | 50 | 59 |
| Quotient | 41 | 41 | 41 | 41 | 41 | 41 |
| Remainder | 55 | 41 | 41 | 41 | 41 | 41 |
| Mask | 49 | 49 | 49 | 49 | 52 | 52 |
| Ripples | 282 | 293 | 293 | 295 | 293 | 302 |

## Scalar time in milliseconds per block

### Node v26.14.0

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 12.670 | 13.173 | 14.325 | 13.283 | 13.491 | 14.575 |
| Median | 26.611 | 26.284 | 22.897 | 25.140 | 25.388 | 25.996 |
| Between | 24.582 | 24.716 | 26.555 | 24.825 | 25.348 | 32.545 |
| Quotient | 19.532 | 20.328 | 14.624 | 14.336 | 14.388 | 15.809 |
| Remainder | 13.240 | 13.269 | 13.313 | 13.102 | 13.280 | 13.241 |
| Mask | 13.332 | 13.121 | 13.244 | 13.448 | 14.314 | 14.372 |
| Ripples | 128.825 | 147.670 | 154.429 | 134.113 | 173.580 | 180.110 |

### Chromium 159.0.8154.58

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 12.600 | 13.100 | 13.200 | 13.200 | 13.300 | 13.100 |
| Median | 21.700 | 21.700 | 21.600 | 21.500 | 21.600 | 21.600 |
| Between | 20.100 | 20.200 | 20.200 | 20.000 | 20.100 | 27.300 |
| Quotient | 14.800 | 14.700 | 14.700 | 14.700 | 15.000 | 14.900 |
| Remainder | 13.300 | 13.200 | 13.300 | 14.500 | 13.700 | 13.400 |
| Mask | 13.300 | 13.500 | 13.300 | 13.200 | 14.400 | 14.500 |
| Ripples | 111.800 | 116.600 | 117.100 | 118.700 | 117.800 | 141.900 |

### Firefox 162.0

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 16.000 | 17.000 | 17.000 | 17.000 | 17.000 | 16.000 |
| Median | 22.000 | 22.000 | 21.000 | 22.000 | 22.000 | 22.000 |
| Between | 19.000 | 19.000 | 19.000 | 19.000 | 19.000 | 23.000 |
| Quotient | 15.000 | 15.000 | 16.000 | 16.000 | 16.000 | 15.000 |
| Remainder | 15.000 | 63.000 | 66.000 | 67.000 | 66.000 | 60.000 |
| Mask | 13.000 | 13.000 | 13.000 | 13.000 | 14.000 | 14.000 |
| Ripples | 133.000 | 135.000 | 142.000 | 142.000 | 132.000 | 155.000 |

### WebKit 27.2

| Task | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 13.000 | 12.000 | 12.000 | 12.000 | 17.000 | 17.000 |
| Median | 18.000 | 19.000 | 18.000 | 19.000 | 31.000 | 31.000 |
| Between | 28.000 | 20.000 | 17.000 | 18.000 | 28.000 | 33.000 |
| Quotient | 67.000 | 63.000 | 64.000 | 67.000 | 76.000 | 74.000 |
| Remainder | 21.000 | 108.000 | 110.000 | 116.000 | 93.000 | 111.000 |
| Mask | 26.000 | 25.000 | 25.000 | 26.000 | 47.000 | 48.000 |
| Ripples | 120.000 | 133.000 | 124.000 | 128.000 | 153.000 | 284.000 |

## Kern batch time in milliseconds on Node v26.14.0

| Task | Scalar | SIMD | Scalar bytes | SIMD bytes |
| --- | ---: | ---: | ---: | ---: |
| Clamp | 0.257 | 0.205 | 146 | 245 |
| Median | 0.743 | 0.615 | 290 | 439 |
| Between | 0.700 | 0.596 | 260 | 379 |
| Mask | 0.691 | 0.588 | 259 | 370 |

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
| Chromium 159.0.8154.58 | 11.60 | 37.20 | 16.50 | 41.80 | 64.70 | 46.70 |
| Firefox 162.0 | 12.00 | 26.00 | 13.00 | 26.00 | 39.00 | 30.00 |
| WebKit 27.2 | 16.00 | 21.00 | 14.00 | 69.00 | 68.00 | 68.00 |

## One 16 MiB file

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 4.859 | 11.500 | 21.000 | 15.000 |
| Kern read | 192 | 5.329 | 12.300 | 21.000 | 16.000 |
| C aligned | 128 | 4.903 | 11.700 | 20.000 | 15.000 |
| C++ aligned | 128 | 4.828 | 12.100 | 20.000 | 16.000 |
| Rust | 128 | 6.888 | 13.300 | 22.000 | 17.000 |
| Zig SIMD | 128 | 4.673 | 11.500 | 21.000 | 16.000 |
| AssemblyScript SIMD | 128 | 4.730 | 11.400 | 20.000 | 15.000 |
| JavaScript | n/a | 85.580 | 91.800 | 54.000 | 24.000 |

## Four resident 16 MiB inputs

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 2.954 | 2.900 | 3.000 | 5.000 |
| Kern read | 192 | 4.091 | 4.400 | 5.000 | 6.000 |
| C aligned | 128 | 2.665 | 2.900 | 3.000 | 5.000 |
| C++ aligned | 128 | 2.693 | 2.800 | 3.000 | 5.000 |
| Rust | 128 | 11.061 | 9.300 | 9.000 | 11.000 |
| Zig SIMD | 128 | 3.384 | 3.600 | 4.000 | 6.000 |
| AssemblyScript SIMD | 128 | 3.954 | 3.900 | 4.000 | 7.000 |
| JavaScript | n/a | 291.749 | 320.800 | 77.000 | 32.000 |

## Byte count at 4,093 bytes, fixed start

Median milliseconds for 65,536 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 22.43 | 22.70 | 51.00 | 27.00 |
| Kern SIMD | yes | 699 | 3.78 | 3.90 | 7.00 | 9.00 |
| C | yes | 319 | 41.12 | 32.90 | 66.00 | 39.00 |
| C SIMD | yes | 480 | 7.28 | 7.50 | 14.00 | 11.00 |
| C wide | yes | 769 | 4.28 | 4.50 | 10.00 | 8.00 |
| C aligned | yes | 893 | 4.01 | 4.10 | 8.00 | 7.00 |
| C++ | yes | 319 | 40.85 | 32.40 | 68.00 | 38.00 |
| C++ SIMD | yes | 480 | 7.38 | 7.70 | 15.00 | 11.00 |
| C++ wide | yes | 769 | 4.21 | 4.30 | 9.00 | 8.00 |
| C++ aligned | yes | 893 | 4.03 | 4.00 | 9.00 | 8.00 |
| Rust | yes | 331 | 41.02 | 32.70 | 66.00 | 46.00 |
| Zig | yes | 333 | 62.49 | 54.20 | 65.00 | 45.00 |
| Zig SIMD | yes | 526 | 7.46 | 7.60 | 15.00 | 13.00 |
| AssemblyScript | no | 109 | 142.20 | 141.80 | 293.00 | 145.00 |
| AssemblyScript SIMD | yes | 162 | 9.04 | 9.10 | 18.00 | 15.00 |

## Byte count at 1,048,576 bytes, fixed start

Median milliseconds for 256 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 21.17 | 21.30 | 25.00 | 22.00 |
| Kern SIMD | yes | 699 | 3.03 | 3.10 | 3.00 | 5.00 |
| C | yes | 319 | 38.72 | 31.30 | 34.00 | 31.00 |
| C SIMD | yes | 480 | 6.35 | 6.50 | 7.00 | 7.00 |
| C wide | yes | 769 | 3.67 | 3.60 | 4.00 | 4.00 |
| C aligned | yes | 893 | 3.38 | 3.30 | 4.00 | 4.00 |
| C++ | yes | 319 | 39.05 | 31.20 | 34.00 | 31.00 |
| C++ SIMD | yes | 480 | 6.29 | 6.50 | 7.00 | 6.00 |
| C++ wide | yes | 769 | 3.54 | 3.50 | 4.00 | 4.00 |
| C++ aligned | yes | 893 | 3.34 | 3.60 | 4.00 | 3.00 |
| Rust | yes | 331 | 39.06 | 31.10 | 34.00 | 41.00 |
| Zig | yes | 333 | 60.30 | 52.30 | 33.00 | 42.00 |
| Zig SIMD | yes | 526 | 6.20 | 6.30 | 7.00 | 9.00 |
| AssemblyScript | no | 109 | 136.69 | 137.20 | 137.00 | 140.00 |
| AssemblyScript SIMD | yes | 162 | 7.84 | 7.90 | 8.00 | 10.00 |

## Byte count at 64 bytes, rotating starts

Median milliseconds for 524,288 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 6.36 | 8.00 | 8.00 | 36.00 |
| Kern SIMD | yes | 699 | 4.27 | 5.50 | 6.00 | 34.00 |
| C | yes | 319 | 8.49 | 9.40 | 9.00 | 37.00 |
| C SIMD | yes | 480 | 4.42 | 5.40 | 5.00 | 35.00 |
| C wide | yes | 769 | 4.25 | 5.30 | 5.00 | 34.00 |
| C aligned | yes | 893 | 4.31 | 5.40 | 6.00 | 34.00 |
| C++ | yes | 319 | 8.51 | 9.50 | 9.00 | 37.00 |
| C++ SIMD | yes | 480 | 4.34 | 5.30 | 5.00 | 34.00 |
| C++ wide | yes | 769 | 4.27 | 5.30 | 5.00 | 34.00 |
| C++ aligned | yes | 893 | 4.35 | 5.40 | 6.00 | 34.00 |
| Rust | yes | 331 | 8.53 | 9.60 | 9.00 | 37.00 |
| Zig | yes | 333 | 10.76 | 10.90 | 8.00 | 37.00 |
| Zig SIMD | yes | 526 | 4.46 | 5.50 | 5.00 | 34.00 |
| AssemblyScript | no | 109 | 20.04 | 21.50 | 22.00 | 54.00 |
| AssemblyScript SIMD | yes | 162 | 4.24 | 5.40 | 5.00 | 34.00 |

## Byte count at 1,021 bytes, rotating starts

Median milliseconds for 131,072 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 11.84 | 12.60 | 16.00 | 21.00 |
| Kern SIMD | yes | 699 | 3.04 | 3.50 | 3.00 | 11.00 |
| C | yes | 319 | 21.40 | 18.40 | 19.00 | 26.00 |
| C SIMD | yes | 480 | 4.48 | 5.00 | 5.00 | 12.00 |
| C wide | yes | 769 | 3.48 | 4.00 | 4.00 | 11.00 |
| C aligned | yes | 893 | 3.24 | 3.60 | 4.00 | 10.00 |
| C++ | yes | 319 | 21.33 | 18.40 | 20.00 | 26.00 |
| C++ SIMD | yes | 480 | 4.50 | 5.00 | 5.00 | 12.00 |
| C++ wide | yes | 769 | 3.40 | 4.00 | 4.00 | 10.00 |
| C++ aligned | yes | 893 | 3.24 | 3.60 | 4.00 | 10.00 |
| Rust | yes | 331 | 21.20 | 18.60 | 20.00 | 29.00 |
| Zig | yes | 333 | 31.35 | 28.60 | 19.00 | 30.00 |
| Zig SIMD | yes | 526 | 4.60 | 5.10 | 5.00 | 13.00 |
| AssemblyScript | no | 109 | 71.25 | 73.80 | 74.00 | 80.00 |
| AssemblyScript SIMD | yes | 162 | 5.36 | 5.80 | 6.00 | 15.00 |

## Byte count at 65,536 bytes, rotating starts

Median milliseconds for 4,096 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 21.25 | 21.50 | 25.00 | 22.00 |
| Kern SIMD | yes | 699 | 3.22 | 3.20 | 3.00 | 5.00 |
| C | yes | 319 | 39.58 | 31.80 | 34.00 | 33.00 |
| C SIMD | yes | 480 | 6.44 | 6.50 | 7.00 | 7.00 |
| C wide | yes | 769 | 3.67 | 3.70 | 4.00 | 4.00 |
| C aligned | yes | 893 | 3.47 | 3.50 | 4.00 | 4.00 |
| C++ | yes | 319 | 39.91 | 31.70 | 34.00 | 33.00 |
| C++ SIMD | yes | 480 | 6.41 | 6.60 | 7.00 | 6.00 |
| C++ wide | yes | 769 | 3.58 | 3.70 | 4.00 | 4.00 |
| C++ aligned | yes | 893 | 3.50 | 3.50 | 4.00 | 4.00 |
| Rust | yes | 331 | 40.31 | 31.60 | 34.00 | 40.00 |
| Zig | yes | 333 | 62.61 | 53.40 | 33.00 | 41.00 |
| Zig SIMD | yes | 526 | 6.48 | 6.60 | 7.00 | 9.00 |
| AssemblyScript | no | 109 | 140.32 | 140.40 | 138.00 | 140.00 |
| AssemblyScript SIMD | yes | 162 | 7.86 | 8.00 | 8.00 | 10.00 |

## Byte count at 524,309 bytes, rotating starts

Median milliseconds for 512 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 422 | 21.83 | 22.00 | 25.00 | 22.00 |
| Kern SIMD | yes | 699 | 3.16 | 3.10 | 3.00 | 5.00 |
| C | yes | 319 | 40.51 | 32.10 | 34.00 | 31.00 |
| C SIMD | yes | 480 | 6.51 | 6.50 | 7.00 | 6.00 |
| C wide | yes | 769 | 3.58 | 3.70 | 4.00 | 4.00 |
| C aligned | yes | 893 | 3.55 | 3.60 | 3.00 | 3.00 |
| C++ | yes | 319 | 40.16 | 31.70 | 34.00 | 31.00 |
| C++ SIMD | yes | 480 | 6.31 | 6.50 | 6.00 | 6.00 |
| C++ wide | yes | 769 | 3.69 | 3.60 | 4.00 | 4.00 |
| C++ aligned | yes | 893 | 3.45 | 3.50 | 4.00 | 3.00 |
| Rust | yes | 331 | 40.45 | 31.80 | 35.00 | 41.00 |
| Zig | yes | 333 | 63.08 | 53.40 | 32.00 | 41.00 |
| Zig SIMD | yes | 526 | 6.51 | 6.50 | 7.00 | 9.00 |
| AssemblyScript | no | 109 | 142.32 | 142.30 | 138.00 | 143.00 |
| AssemblyScript SIMD | yes | 162 | 8.17 | 8.10 | 8.00 | 10.00 |

## Same-run comparison with the previous compiler

Each row pools three runs of 15 paired rounds. Times are block medians in milliseconds. The percentage compares medians. The last three columns count individual rounds for the new compiler.

| Engine | Task | 0f89b78 | Current | Change | Faster | Equal | Slower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | Clamp | 12.960 | 12.390 | -4.4% | 43 | 0 | 2 |
| Node | Remainder | 13.561 | 13.570 | +0.1% | 24 | 0 | 21 |
| Node | Ripples | 119.081 | 114.498 | -3.8% | 35 | 0 | 10 |
| Node | Count 64 B | 5.140 | 4.413 | -14.1% | 34 | 0 | 11 |
| Node | Count 1,021 B | 3.150 | 3.129 | -0.7% | 23 | 0 | 22 |
| Node | Count 65,536 B | 3.245 | 3.229 | -0.5% | 26 | 0 | 19 |
| Node | Count 524,309 B | 3.137 | 3.140 | +0.1% | 24 | 0 | 21 |
| Chromium | Clamp | 12.900 | 12.400 | -3.9% | 40 | 0 | 5 |
| Chromium | Remainder | 13.500 | 13.700 | +1.5% | 15 | 5 | 25 |
| Chromium | Ripples | 117.900 | 112.500 | -4.6% | 44 | 0 | 1 |
| Chromium | Count 64 B | 5.800 | 5.500 | -5.2% | 36 | 0 | 9 |
| Chromium | Count 1,021 B | 3.600 | 3.500 | -2.8% | 33 | 4 | 8 |
| Chromium | Count 65,536 B | 3.300 | 3.200 | -3.0% | 18 | 13 | 14 |
| Chromium | Count 524,309 B | 3.100 | 3.100 | +0.0% | 24 | 1 | 20 |
| Firefox | Clamp | 22.000 | 21.000 | -4.5% | 25 | 7 | 13 |
| Firefox | Remainder | 61.000 | 14.000 | -77.0% | 45 | 0 | 0 |
| Firefox | Ripples | 135.000 | 130.000 | -3.7% | 44 | 0 | 1 |
| Firefox | Count 64 B | 13.000 | 12.000 | -7.7% | 27 | 3 | 15 |
| Firefox | Count 1,021 B | 4.000 | 3.000 | -25.0% | 17 | 23 | 5 |
| Firefox | Count 65,536 B | 3.000 | 3.000 | +0.0% | 10 | 24 | 11 |
| Firefox | Count 524,309 B | 3.000 | 3.000 | +0.0% | 11 | 27 | 7 |
| WebKit | Clamp | 12.000 | 12.000 | +0.0% | 11 | 23 | 11 |
| WebKit | Remainder | 54.000 | 14.000 | -74.1% | 45 | 0 | 0 |
| WebKit | Ripples | 103.000 | 103.000 | +0.0% | 20 | 10 | 15 |
| WebKit | Count 64 B | 7.000 | 6.000 | -14.3% | 31 | 8 | 6 |
| WebKit | Count 1,021 B | 3.000 | 3.000 | +0.0% | 10 | 30 | 5 |
| WebKit | Count 65,536 B | 3.000 | 3.000 | +0.0% | 19 | 14 | 12 |
| WebKit | Count 524,309 B | 3.000 | 3.000 | +0.0% | 11 | 25 | 9 |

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

The recorded host was an Intel Core i9-14900HX running Linux x86-64, with the current scalar, frame, cost, batch and paired trials pinned to logical CPU 2. Node and Chromium both use V8. Firefox uses SpiderMonkey. The Linux WebKit build uses JavaScriptCore. We did not test Safari on Apple hardware. C and C++ share Clang and a freestanding implementation. They use separate compilation modes in one compiler family. Tool versions, measured times, normalized module hashes, observed risks and gaps are in [samples.json](samples.json). Each rerun can have different host conditions. No result here establishes a performance guarantee.

## Reproduce

Use the root of the repository with Node, Clang, LLD, LLVM tools, WABT and Rust with the `wasm32-unknown-unknown` standard library. Put Zig and AssemblyScript’s `asc` on PATH. The byte count comparison requires all six languages. The scalar suite records any missing optional languages in `missing`. A failing installed compiler aborts the comparison.

```sh
make solver kern
KERN_WABT=1 make wasm-bench
python3 bench/web/count.py --engines node chromium firefox webkit
python3 bench/web/count.py --vary-alignment --engines node chromium firefox webkit
python3 bench/web/paired.py --engines node chromium firefox webkit
python3 bench/web/codegen.py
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
python3 -m evaluation.observe run --cpu 2 -o build/wasm.host.json -- \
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
