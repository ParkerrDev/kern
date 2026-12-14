# WebAssembly measurements

[Build a module](../../docs/web.md) · [Run the shader](https://parkerrdev.github.io/kern/web/) · [Inspect all samples](samples.json)

The checked demo module is **507 bytes**, down from 517. It computed a 960 × 400 frame in a median of 1.67 to 1.92 ms across four runtimes, excluding display. Kern had the lowest median in Node, Chromium and Firefox. It tied Rust in WebKit. Zig recorded the lowest Firefox median for a single pixel.

[See the generated instructions](codegen.md) and the [paired measurements](#same-run-comparison-with-the-previous-compiler). Signed remainder by 32 took 77% less time in Firefox and 74% less in WebKit. The same change increased Wasm size by 14 bytes and showed no median improvement in Node or Chromium. The [first](paired.json), [second](paired2.json) and [third](paired3.json) trials retain every measured round.

**Treat the times as exploratory.** The host reported CPU pressure and throttling. GPU throttling was also observed during the frame test. These runs have no standing in the independent evaluation. The samples show how much the times vary, including when two languages produce identical code.

All 11 stream modules in the [offline SDK](../../docs/downloads/kern-web.zip) shrank. The shader stayed at 507 bytes. Together the [12 Wasm files](#sdk-module-sizes) went from 140,563 to 137,503 bytes. The [optimized machine code](#machine-code-in-the-sdk) also shrank in total, though three modules grew when V8 inlined extra calls.

## How to read the results

- [Complete frames](frames.json) measure one call to the exported renderer per frame. [The harness](frames.py) takes the demo module, substitutes each language’s normalized pixel function and verifies that Kern’s version matches the published module byte for byte. All six use the same Kern frame loop and 1,572,864 bytes of allocated linear memory. That number excludes engine and host memory. This isolates the pixel function inside a common renderer. It says nothing about a peer’s own hand-tuned frame loop.
- [The frame runner](frames.js) changes the wave center and phase each block, rotates and reverses the language order, clears the output and times 12 renders of that scene. It compares all 384,000 pixels of the final frame with a separate JavaScript calculation after each block. The table divides the median of 15 blocks by 12. It excludes three warmups, module startup, canvas drawing and presentation. Clock resolution can be coarser than the displayed precision.
- [Scalar samples](samples.json) cover seven functions. Kern emits the same normalized bytes as C, C++ and Rust for the range check, division by seven and the bit mask. All six languages agree byte for byte on division by seven. Treat timing differences between identical binaries as noise.
- [Kern batches](batch.json) compare the scalar and SIMD exports on 524,289 rows, including one leftover row. [The runner](batch.mjs) alternates order, restores the input before each call and compares all outputs afterward. It keeps 31 blocks after six warmups. SIMD lowered each observed median and increased the size of each module. This short run had three host observations and a rising throttle counter.

## A full application in a worker

[Rune Paint](../../rune/paint) runs as a checked Kern byte stream. [The runner](paint.py) compiles the renderer and a linear blur probe from source. Each runtime checks 411 scenes, 24 floating-point blur cases and 125 malformed inputs. Correct outputs must match both the byte count and SHA-256 of the existing fixtures. Malformed inputs must return status 64 without output or a trap. The largest texture test reads the last texel in a 2048 × 2048 atlas.

[All samples](paint.json) include a fresh instance, memory growth, input copy and output copy. Browser runs also include posting to a worker and transferring the result back. Node calls the wrapper directly. [The timer](paint.js) excludes compilation, worker setup, hashing, decoding fixtures and displaying the image. After checking the corpus it rotates five scenes for three warmups and 15 recorded rounds, verifying each frame outside the timer. The one build time per module is diagnostic only.

The renderer reserves 195,536,016 bytes of address space for its buffers and tables before input and output. Resident memory was not measured. The table reports a monitored run on CPU 2. The monitor flagged CPU pressure and both CPU and GPU throttling. The [previous run on CPU 8](history/a1c4c40/paint.json) and [unmonitored pilot on CPU 27](paint-pilot.json) checked the same outputs. No peer implementation ran this application. The six-language frame comparison below measures a separate shader.

## Moving data to a worker

For bytes already in memory, **transferring ownership beat cloning** in all three browsers on this host. The caller loses access to a transferred ArrayBuffer. Both paths still copy the input into Wasm memory. Running on the calling thread avoids messaging but can block the page.

For a Blob, all three browsers were quickest when the caller buffered the Blob and transferred the resulting ArrayBuffer. Sending the Blob to the worker was quicker than relaying individual chunks in Chromium and Firefox. In WebKit the worker could not read the cloned Blob, so all 72 sends used the SDK fallback. WebKit took 66 ms per block with explicit chunks and 65 ms with the fallback.

The [runner](transport.py) loads one compiled counter in each browser. [Each block](transport.js) times four successive 8 MiB inputs. It includes file reads for the Blob paths, worker messaging where applicable, copying into a fresh instance, execution and returning the eight-byte count. It excludes compilation, worker startup, creating the input and verifying the output. The Blob data starts in memory. This does not measure disk speed or peak memory.

[All 15 rounds](transport.json) keep their order and outliers. Each browser checked 432 results including three warmups. An [earlier run](transport-first.json) covered five paths before direct Blob support. The [first](history/0f89b78/transport.json) and [second](history/a1c4c40/transport.json) runs with direct Blob support and the latest run include WebKit's fallback. The latest run used CPU 2 under CPU pressure and throttling. This comparison measures Kern SDK choices on one laptop.

## Counting lines in a file

The [direct Kern program](../../examples/linecount.kn) copies a JavaScript view into a declared input buffer once. The [reader variant](copied.kn) copies those bytes again through `read`. With [64 KiB chunks](files.json) the direct path used 128 KiB of Wasm memory and the reader used 192 KiB. With [4 KiB chunks](files-4k.json) both used 128 KiB. Browser buffers, code, stacks and process memory are additional.

`Kern SIMD` uses `push` and `Kern consume` calls the same binary with `consume`. The latter skips creating a result object and empty array when a successful step produces no output. Both paths check the returned status and the final result. See [paired round counts](#calls-with-no-output) for the spread behind each median.

With inputs already in memory, `consume` had a lower median in six of eight comparisons and tied twice. At 4 KiB it beat `push` in 12 of 15 rounds in both Node and Chromium. Aligned C++ was faster in both. On repeated file reads, `consume` had a lower median in four cases, tied once and took longer in three. WebKit took 15 ms with `consume` and 14 ms with `push` at both sizes. In Firefox the 64 KiB cap gave 289 to 624 calls per file, while the 4 KiB cap gave 4,096. Both records include the actual counts.

- [Build and input](files.py) uses a 16 MiB deterministic binary file containing 65,971 newline bytes. The harness verifies its digest before timing. Each engine starts with a warm file and compiled modules. The file test reads the entire file once per sample. The resident test processes the same bytes from memory four times per sample.
- [The runner](files.js) uses the original Wasm exports. Each pass includes fresh instantiation, input copies, calls on slices up to the selected cap and finalizing the count. All Kern variants keep the running total and checked arithmetic inside Wasm. The other five Wasm languages use their compiled counters from the byte test with JavaScript adding the totals. A plain JavaScript loop runs without a Wasm copy. C and C++ produced identical binaries. The size of a browser read can vary independently of the cap.
- A Python byte count checks every answer outside the timer. Three warmups precede 15 measured blocks with shuffled implementations. The [initial run](files-first.json) measured the reader under the label Kern SIMD before the direct path existed. The [next run](history/0f89b78/files.json) added direct input. The [last SDK](history/a1c4c40/files.json) used the same counting loop before the linker and JavaScript changes. Each trial used CPU 2 under CPU pressure and throttling. This test cannot establish cold disk performance or a language-wide ranking.

## Counting bytes

Across six sizes and four runtimes, Kern SIMD had a lower median than the fastest peer in **11 cases, tied in 11 and trailed in two**. Both losses were at 64 bytes, in Chromium and Firefox. In WebKit the best peer and Kern tied at every size at that browser's timer resolution. The Node margin at 64 bytes was only 0.022 ms in a block of 524,288 calls.

**Construction order affected the old comparison.** The [earlier fixed](history/fa835b3/count.json) and [rotating](history/fa835b3/count-offsets.json) runs kept a private memory for every driver. Kern was last to get one. With the same instructions and one input memory for everyone, five WebKit losses became ties. The old and new timings include different host conditions. The [controlled test](#does-allocation-order-matter) isolates the effect more closely.

The [control](allocation.py) alternates eight copies each of the same Kern and C binaries, then reverses their construction order with an identical timed schedule. In WebKit at 1 MiB the first eight instances of the separate-memory run took 3 ms per block in both languages. The last eight took 5 ms. Reversing the order moved the penalty to the other copies. Giving all 16 copies one input memory closed the gap. The occupied run first retains eight other memories to simulate an already busy browser. [Instruction traces](codegen.md#memory-allocation-in-webkit) show a different load sequence. The threshold can vary across platforms and versions.

The [fixed run](count.json) starts three bytes past a 16-byte boundary. The [rotating run](count-offsets.json) cycles through all 16 offsets with a different input seed. The tables show median milliseconds for one block of repeated calls on resident memory. Call counts vary by size. The timer includes JavaScript calls, computing the pointer and key and storing answers. It excludes loading, allocating, copying data into the module and checking results.

- [Kern](count.kn), [C and C++](count.c), [Rust](../rust/src/lib.rs), [Zig](count.zig) and [AssemblyScript](count.ts) count a selected byte. [The build](count.py) puts each compiled function behind the same i32 interface. Kern still converts to i64 and checks the slice and key. Driver size includes the wrapper and the memory import. The [input adapter](counter_memory.py) replaces only the memory declaration. It verifies that the function bodies, type, function and export sections remain byte identical. Each counter receives the same ordinary, unshared 18-page WebAssembly.Memory object. The harness checks object identity, capacity and input contents. The full Kern program reads in 64 KiB chunks and counts newlines.
- Plain names use ordinary source. C, C++, Rust and Zig allow autovectorization. The vector column records actual vector instructions. SIMD rows request them explicitly. C and C++ also have a wide loop that batches up to 248 vectors before widening, plus an aligned variant that handles the prefix and suffix like Kern. Rust uses a safe slice iterator. There is no hand-tuned Rust SIMD entry.
- [The runner](count.js) checks original modules and isolated functions against independent histograms. It varies the key, shuffles each block, keeps 15 rounds after three warmups and checks every timed result. Each runtime makes 17,775,390 checks in the fixed run and 178,208,286 in the rotating run.
- Each C and C++ pair produced the same driver bytes. Their timing differences illustrate noise. The summary compares Kern against the lowest other median, even when that gives identical drivers two chances. Browser timers can round a whole block to a few milliseconds.
- Both runs used CPU 2 on one laptop. Both recorded CPU pressure and rising throttle counters. The allocation control recorded the same warnings. In Chromium, 3.699999999 and 3.700000003 ms both represent 3.700 ms at the precision used for ranking. The raw records retain the original readings. These ranks describe these runs only. A repeat on a quiet second machine is still needed.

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

## SDK module sizes

Bytes per Wasm module, including every export. Gzip uses level 9 on each module separately.

| Module | a1c4c40 | Current | Change | Previous gzip | Current gzip |
| --- | ---: | ---: | ---: | ---: | ---: |
| count-vector.wasm | 1227 | 1152 | -75 | 701 | 668 |
| count.wasm | 950 | 875 | -75 | 551 | 517 |
| linecount-chunks-vector.wasm | 1345 | 1266 | -79 | 781 | 741 |
| linecount-chunks.wasm | 1068 | 989 | -79 | 628 | 591 |
| normalize-chunks.wasm | 919 | 831 | -88 | 541 | 496 |
| paint-compact.wasm | 64395 | 63247 | -1148 | 19880 | 19738 |
| paint.wasm | 64412 | 63264 | -1148 | 19893 | 19753 |
| ripples.wasm | 507 | 507 | 0 | 378 | 378 |
| utf8-chunks-vector.wasm | 1469 | 1377 | -92 | 774 | 745 |
| utf8-chunks.wasm | 1437 | 1345 | -92 | 756 | 728 |
| utf8-vector.wasm | 1433 | 1341 | -92 | 748 | 719 |
| utf8.wasm | 1401 | 1309 | -92 | 731 | 702 |
| Total | 140563 | 137503 | -3060 | 46362 | 45776 |

## Machine code in the SDK

Node v26.14.0 on x86_64 with V8 14.6.202.34-node.58. Each pair shows a1c4c40 then the current SDK. Bytes cover the optimized instruction regions of all defined functions. The last two columns repeat the measurement with Wasm inlining disabled.

| Module | Functions before | After | Bytes before | After | No inlining before | After |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| count-vector.wasm | 6 | 5 | 4628 | 4340 | 3956 | 3672 |
| count.wasm | 6 | 5 | 3380 | 3092 | 2708 | 2424 |
| linecount-chunks-vector.wasm | 7 | 6 | 5032 | 4748 | 4044 | 3764 |
| linecount-chunks.wasm | 7 | 6 | 3784 | 3500 | 2796 | 2516 |
| normalize-chunks.wasm | 7 | 6 | 2808 | 3120 | 2148 | 1860 |
| paint-compact.wasm | 150 | 150 | 208852 | 208252 | 123044 | 121316 |
| paint.wasm | 150 | 150 | 208924 | 208256 | 123044 | 121316 |
| ripples.wasm | 3 | 3 | 1092 | 1092 | 1092 | 1092 |
| utf8-chunks-vector.wasm | 9 | 8 | 5868 | 5552 | 3468 | 3148 |
| utf8-chunks.wasm | 9 | 8 | 5832 | 5516 | 3432 | 3112 |
| utf8-vector.wasm | 9 | 8 | 5184 | 5408 | 3396 | 3076 |
| utf8.wasm | 9 | 8 | 5148 | 5372 | 3360 | 3040 |
| Total | 372 | 363 | 460532 | 458248 | 276488 | 270336 |

## Rune Paint worker round trips in milliseconds

The renderer uses 63,264 bytes (19,753 bytes gzipped). Both programs together passed 560 cases per engine. Node ran on the calling thread. Browsers used a worker.

| Runtime | Geometry | Transforms | Blur | Images | Backdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| Node v26.14.0 | 33.28 | 92.12 | 143.08 | 62.16 | 158.92 |
| Chromium 159.0.8154.58 | 33.50 | 92.80 | 148.90 | 60.30 | 157.40 |
| Firefox 162.0 | 27.00 | 80.00 | 128.00 | 54.00 | 189.00 |
| WebKit 27.2 | 35.00 | 102.00 | 149.00 | 65.00 | 177.00 |

## Browser input time in milliseconds

Median for four consecutive 8 MiB inputs, including computation and output. Lower is faster.

| Browser | Local | Clone | Transfer | Buffer Blob | Stream chunks | Send Blob |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chromium 159.0.8154.58 | 10.80 | 30.30 | 11.20 | 42.00 | 60.00 | 43.60 |
| Firefox 162.0 | 12.00 | 27.00 | 15.00 | 20.00 | 35.00 | 27.00 |
| WebKit 27.2 | 15.00 | 21.00 | 14.00 | 63.00 | 66.00 | 65.00 |

## Calls with no output

Both paths use the same checked counter. Each row compares 15 shuffled rounds. Faster, equal and slower refer to `consume` versus `push` in the same round. Times are medians in milliseconds.

| Engine | Input | KiB | push | consume | Faster | Equal | Slower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | resident | 64 | 2.715 | 2.509 | 10 | 0 | 5 |
| Chromium | resident | 64 | 2.600 | 2.300 | 10 | 0 | 5 |
| Firefox | resident | 64 | 3.000 | 3.000 | 4 | 5 | 6 |
| WebKit | resident | 64 | 5.000 | 4.000 | 6 | 5 | 4 |
| Node | file | 64 | 7.284 | 4.498 | 10 | 0 | 5 |
| Chromium | file | 64 | 10.200 | 10.100 | 7 | 1 | 7 |
| Firefox | file | 64 | 19.000 | 19.000 | 8 | 3 | 4 |
| WebKit | file | 64 | 14.000 | 15.000 | 4 | 4 | 7 |
| Node | resident | 4 | 4.106 | 3.345 | 12 | 0 | 3 |
| Chromium | resident | 4 | 3.600 | 3.200 | 12 | 0 | 3 |
| Firefox | resident | 4 | 5.000 | 4.000 | 9 | 4 | 2 |
| WebKit | resident | 4 | 6.000 | 6.000 | 7 | 7 | 1 |
| Node | file | 4 | 4.837 | 4.789 | 10 | 0 | 5 |
| Chromium | file | 4 | 11.100 | 10.800 | 9 | 1 | 5 |
| Firefox | file | 4 | 20.000 | 21.000 | 7 | 2 | 6 |
| WebKit | file | 4 | 14.000 | 15.000 | 6 | 1 | 8 |

## One 16 MiB file with 64 KiB chunks

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 7.284 | 10.200 | 19.000 | 14.000 |
| Kern consume | 128 | 4.498 | 10.100 | 19.000 | 15.000 |
| Kern read | 192 | 7.014 | 10.400 | 20.000 | 15.000 |
| C aligned | 128 | 4.291 | 10.300 | 18.000 | 14.000 |
| C++ aligned | 128 | 4.408 | 10.100 | 18.000 | 15.000 |
| Rust | 128 | 6.571 | 11.900 | 21.000 | 17.000 |
| Zig SIMD | 128 | 4.388 | 10.000 | 18.000 | 15.000 |
| AssemblyScript SIMD | 128 | 4.799 | 10.200 | 19.000 | 15.000 |
| JavaScript | n/a | 81.721 | 86.000 | 52.000 | 24.000 |

## Four resident 16 MiB inputs with 64 KiB chunks

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 2.715 | 2.600 | 3.000 | 5.000 |
| Kern consume | 128 | 2.509 | 2.300 | 3.000 | 4.000 |
| Kern read | 192 | 3.843 | 3.800 | 4.000 | 6.000 |
| C aligned | 128 | 2.551 | 2.600 | 3.000 | 5.000 |
| C++ aligned | 128 | 2.419 | 2.400 | 3.000 | 5.000 |
| Rust | 128 | 11.060 | 8.900 | 9.000 | 11.000 |
| Zig SIMD | 128 | 3.117 | 3.200 | 3.000 | 5.000 |
| AssemblyScript SIMD | 128 | 3.470 | 3.500 | 3.000 | 5.000 |
| JavaScript | n/a | 292.781 | 288.700 | 75.000 | 32.000 |

## One 16 MiB file with 4 KiB chunks

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 4.837 | 11.100 | 20.000 | 14.000 |
| Kern consume | 128 | 4.789 | 10.800 | 21.000 | 15.000 |
| Kern read | 128 | 5.045 | 10.900 | 21.000 | 15.000 |
| C aligned | 128 | 4.838 | 10.300 | 19.000 | 15.000 |
| C++ aligned | 128 | 4.781 | 10.100 | 19.000 | 15.000 |
| Rust | 128 | 6.617 | 11.800 | 22.000 | 16.000 |
| Zig SIMD | 128 | 4.624 | 10.900 | 19.000 | 15.000 |
| AssemblyScript SIMD | 128 | 4.845 | 10.800 | 20.000 | 15.000 |
| JavaScript | n/a | 82.330 | 87.100 | 52.000 | 24.000 |

## Four resident 16 MiB inputs with 4 KiB chunks

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 4.106 | 3.600 | 5.000 | 6.000 |
| Kern consume | 128 | 3.345 | 3.200 | 4.000 | 6.000 |
| Kern read | 128 | 4.647 | 4.300 | 5.000 | 7.000 |
| C aligned | 128 | 3.503 | 3.300 | 4.000 | 5.000 |
| C++ aligned | 128 | 3.083 | 2.800 | 4.000 | 5.000 |
| Rust | 128 | 12.281 | 9.700 | 11.000 | 13.000 |
| Zig SIMD | 128 | 3.984 | 3.700 | 4.000 | 6.000 |
| AssemblyScript SIMD | 128 | 4.367 | 3.900 | 4.000 | 7.000 |
| JavaScript | n/a | 307.152 | 293.300 | 77.000 | 33.000 |

## Repeating the same byte counters

Each row compares six size medians to the best peer median. The two earlier runs allocated a private memory for each driver. Only the last run gives all drivers the same memory. The Wasm function bodies are identical across all three. Times are rounded to the nearest microsecond before comparison so floating point residue cannot decide a tie.

| Run | Engine | Faster | Equal | Slower |
| --- | ---: | ---: | ---: | ---: |
| a1c4c40 | Node | 5 | 0 | 1 |
| a1c4c40 | Chromium | 5 | 0 | 1 |
| a1c4c40 | Firefox | 4 | 1 | 1 |
| a1c4c40 | WebKit | 0 | 1 | 5 |
| a1c4c40 | Total | 14 | 2 | 8 |
| fa835b3 | Node | 5 | 0 | 1 |
| fa835b3 | Chromium | 5 | 0 | 1 |
| fa835b3 | Firefox | 0 | 5 | 1 |
| fa835b3 | WebKit | 0 | 1 | 5 |
| fa835b3 | Total | 10 | 6 | 8 |
| Common input | Node | 6 | 0 | 0 |
| Common input | Chromium | 4 | 1 | 1 |
| Common input | Firefox | 1 | 4 | 1 |
| Common input | WebKit | 0 | 6 | 0 |
| Common input | Total | 11 | 11 | 2 |

## Does allocation order matter?

Median milliseconds per 256 calls on 1 MiB. Each half contains four copies of each implementation, with 15 rounds per copy. First and last refer to construction order. All five runs use the same timed order. [Both sizes and every round](allocation.json).

| Engine | Layout | Kern first | Kern last | C first | C last |
| --- | ---: | ---: | ---: | ---: | ---: |
| Node | separate | 3.202 | 3.200 | 3.481 | 3.544 |
| Node | reversed | 3.174 | 3.106 | 3.420 | 3.444 |
| Node | common | 3.067 | 3.103 | 3.371 | 3.386 |
| Node | common-reversed | 3.064 | 3.064 | 3.368 | 3.355 |
| Node | occupied | 3.041 | 3.072 | 3.356 | 3.391 |
| Chromium | separate | 3.100 | 3.050 | 3.300 | 3.300 |
| Chromium | reversed | 3.100 | 3.100 | 3.400 | 3.400 |
| Chromium | common | 3.000 | 3.000 | 3.300 | 3.300 |
| Chromium | common-reversed | 3.100 | 3.050 | 3.300 | 3.400 |
| Chromium | occupied | 3.100 | 3.100 | 3.300 | 3.400 |
| Firefox | separate | 3.000 | 3.000 | 4.000 | 3.000 |
| Firefox | reversed | 3.000 | 3.000 | 4.000 | 4.000 |
| Firefox | common | 3.000 | 3.000 | 4.000 | 4.000 |
| Firefox | common-reversed | 3.000 | 3.000 | 4.000 | 3.000 |
| Firefox | occupied | 3.000 | 3.000 | 4.000 | 4.000 |
| WebKit | separate | 3.000 | 5.000 | 3.000 | 5.000 |
| WebKit | reversed | 3.000 | 5.000 | 3.000 | 6.000 |
| WebKit | common | 3.000 | 3.000 | 3.000 | 3.000 |
| WebKit | common-reversed | 3.000 | 3.000 | 4.000 | 3.000 |
| WebKit | occupied | 5.000 | 5.000 | 6.000 | 5.000 |

## Byte count at 4,093 bytes, fixed start

Median milliseconds for 65,536 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 20.576 | 20.600 | 25.000 | 22.000 |
| Kern SIMD | yes | 712 | 3.505 | 3.700 | 3.000 | 7.000 |
| C | yes | 332 | 38.065 | 30.500 | 33.000 | 36.000 |
| C SIMD | yes | 493 | 7.038 | 7.000 | 7.000 | 10.000 |
| C wide | yes | 782 | 4.022 | 4.100 | 4.000 | 8.000 |
| C aligned | yes | 906 | 3.807 | 3.700 | 4.000 | 7.000 |
| C++ | yes | 332 | 38.210 | 30.300 | 33.000 | 37.000 |
| C++ SIMD | yes | 493 | 6.977 | 7.000 | 7.000 | 10.000 |
| C++ wide | yes | 782 | 3.938 | 4.200 | 5.000 | 7.000 |
| C++ aligned | yes | 906 | 3.717 | 3.800 | 4.000 | 7.000 |
| Rust | yes | 344 | 38.277 | 30.500 | 33.000 | 38.000 |
| Zig | yes | 346 | 58.971 | 50.900 | 32.000 | 37.000 |
| Zig SIMD | yes | 539 | 6.976 | 7.100 | 7.000 | 11.000 |
| AssemblyScript | no | 122 | 132.709 | 132.800 | 131.000 | 135.000 |
| AssemblyScript SIMD | yes | 175 | 8.338 | 8.500 | 9.000 | 13.000 |

## Byte count at 1,048,576 bytes, fixed start

Median milliseconds for 256 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 20.299 | 20.300 | 24.000 | 18.000 |
| Kern SIMD | yes | 712 | 2.879 | 2.900 | 3.000 | 3.000 |
| C | yes | 332 | 37.074 | 29.100 | 32.000 | 30.000 |
| C SIMD | yes | 493 | 5.943 | 5.900 | 6.000 | 6.000 |
| C wide | yes | 782 | 3.274 | 3.300 | 4.000 | 3.000 |
| C aligned | yes | 906 | 3.122 | 3.100 | 3.000 | 3.000 |
| C++ | yes | 332 | 37.227 | 29.400 | 32.000 | 30.000 |
| C++ SIMD | yes | 493 | 6.042 | 5.900 | 6.000 | 6.000 |
| C++ wide | yes | 782 | 3.284 | 3.300 | 4.000 | 3.000 |
| C++ aligned | yes | 906 | 3.165 | 3.100 | 3.000 | 3.000 |
| Rust | yes | 344 | 37.075 | 29.200 | 32.000 | 30.000 |
| Zig | yes | 346 | 57.580 | 49.100 | 31.000 | 30.000 |
| Zig SIMD | yes | 539 | 5.959 | 5.900 | 6.000 | 6.000 |
| AssemblyScript | no | 122 | 130.440 | 129.900 | 130.000 | 132.000 |
| AssemblyScript SIMD | yes | 175 | 7.309 | 7.300 | 7.000 | 8.000 |

## Byte count at 64 bytes, rotating starts

Median milliseconds for 524,288 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 6.230 | 7.600 | 7.000 | 34.000 |
| Kern SIMD | yes | 712 | 4.137 | 5.200 | 5.000 | 32.000 |
| C | yes | 332 | 8.371 | 9.000 | 8.000 | 35.000 |
| C SIMD | yes | 493 | 4.292 | 5.200 | 4.000 | 32.000 |
| C wide | yes | 782 | 4.158 | 5.000 | 5.000 | 32.000 |
| C aligned | yes | 906 | 4.197 | 5.100 | 5.000 | 32.000 |
| C++ | yes | 332 | 8.358 | 9.100 | 8.000 | 35.000 |
| C++ SIMD | yes | 493 | 4.308 | 5.000 | 4.000 | 32.000 |
| C++ wide | yes | 782 | 4.180 | 5.100 | 4.000 | 32.000 |
| C++ aligned | yes | 906 | 4.219 | 5.400 | 5.000 | 32.000 |
| Rust | yes | 344 | 8.352 | 9.100 | 8.000 | 35.000 |
| Zig | yes | 346 | 10.535 | 10.300 | 8.000 | 34.000 |
| Zig SIMD | yes | 539 | 4.427 | 5.100 | 4.000 | 32.000 |
| AssemblyScript | no | 122 | 19.632 | 20.300 | 20.000 | 51.000 |
| AssemblyScript SIMD | yes | 175 | 4.194 | 5.100 | 4.000 | 32.000 |

## Byte count at 1,021 bytes, rotating starts

Median milliseconds for 131,072 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 11.664 | 11.900 | 14.000 | 18.000 |
| Kern SIMD | yes | 712 | 3.028 | 3.300 | 3.000 | 10.000 |
| C | yes | 332 | 20.958 | 17.500 | 18.000 | 24.000 |
| C SIMD | yes | 493 | 4.366 | 4.800 | 4.000 | 11.000 |
| C wide | yes | 782 | 3.423 | 3.800 | 3.000 | 10.000 |
| C aligned | yes | 906 | 3.184 | 3.400 | 3.000 | 10.000 |
| C++ | yes | 332 | 20.933 | 17.600 | 18.000 | 24.000 |
| C++ SIMD | yes | 493 | 4.396 | 4.700 | 4.000 | 11.000 |
| C++ wide | yes | 782 | 3.390 | 3.800 | 3.000 | 10.000 |
| C++ aligned | yes | 906 | 3.250 | 3.600 | 3.000 | 10.000 |
| Rust | yes | 344 | 21.020 | 17.400 | 18.000 | 24.000 |
| Zig | yes | 346 | 30.990 | 27.300 | 18.000 | 24.000 |
| Zig SIMD | yes | 539 | 4.603 | 4.900 | 5.000 | 11.000 |
| AssemblyScript | no | 122 | 70.043 | 70.600 | 67.000 | 71.000 |
| AssemblyScript SIMD | yes | 175 | 5.306 | 5.600 | 5.000 | 13.000 |

## Byte count at 65,536 bytes, rotating starts

Median milliseconds for 4,096 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 20.860 | 21.000 | 24.000 | 17.000 |
| Kern SIMD | yes | 712 | 3.121 | 3.100 | 3.000 | 3.000 |
| C | yes | 332 | 38.809 | 30.800 | 32.000 | 31.000 |
| C SIMD | yes | 493 | 6.353 | 6.300 | 6.000 | 6.000 |
| C wide | yes | 782 | 3.538 | 3.500 | 4.000 | 4.000 |
| C aligned | yes | 906 | 3.384 | 3.300 | 3.000 | 4.000 |
| C++ | yes | 332 | 38.744 | 30.700 | 32.000 | 31.000 |
| C++ SIMD | yes | 493 | 6.254 | 6.300 | 6.000 | 6.000 |
| C++ wide | yes | 782 | 3.497 | 3.500 | 4.000 | 4.000 |
| C++ aligned | yes | 906 | 3.412 | 3.400 | 3.000 | 3.000 |
| Rust | yes | 344 | 38.863 | 30.500 | 32.000 | 31.000 |
| Zig | yes | 346 | 60.442 | 51.900 | 30.000 | 31.000 |
| Zig SIMD | yes | 539 | 6.266 | 6.300 | 7.000 | 6.000 |
| AssemblyScript | no | 122 | 136.063 | 136.800 | 129.000 | 124.000 |
| AssemblyScript SIMD | yes | 175 | 7.694 | 7.700 | 8.000 | 8.000 |

## Byte count at 524,309 bytes, rotating starts

Median milliseconds for 512 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 20.768 | 20.300 | 23.000 | 17.000 |
| Kern SIMD | yes | 712 | 2.910 | 2.800 | 3.000 | 3.000 |
| C | yes | 332 | 38.706 | 29.500 | 31.000 | 29.000 |
| C SIMD | yes | 493 | 6.197 | 6.000 | 6.000 | 6.000 |
| C wide | yes | 782 | 3.422 | 3.300 | 4.000 | 3.000 |
| C aligned | yes | 906 | 3.299 | 3.200 | 3.000 | 3.000 |
| C++ | yes | 332 | 38.631 | 29.400 | 32.000 | 29.000 |
| C++ SIMD | yes | 493 | 6.062 | 5.900 | 6.000 | 6.000 |
| C++ wide | yes | 782 | 3.373 | 3.300 | 4.000 | 3.000 |
| C++ aligned | yes | 906 | 3.274 | 3.100 | 3.000 | 3.000 |
| Rust | yes | 344 | 38.929 | 29.400 | 31.000 | 29.000 |
| Zig | yes | 346 | 59.979 | 49.400 | 30.000 | 29.000 |
| Zig SIMD | yes | 539 | 6.230 | 6.200 | 6.000 | 6.000 |
| AssemblyScript | no | 122 | 135.755 | 130.000 | 128.000 | 124.000 |
| AssemblyScript SIMD | yes | 175 | 7.662 | 7.300 | 7.000 | 7.000 |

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
python3 bench/web/allocation.py
python3 bench/web/allocation_probe.py
python3 bench/web/test_counter.py
python3 bench/web/paired.py --engines node chromium firefox webkit
python3 bench/web/codegen.py
python3 bench/web/transport.py
python3 bench/web/files.py --engines node chromium firefox webkit
python3 bench/web/files.py --block 4096 --engines node chromium firefox webkit
git show a1c4c40:docs/downloads/kern-web.zip > build/previous.zip
python3 bench/web/footprint.py --previous build/previous.zip --native
python3 bench/web/frames.py --modules build/web-bench/modules.json
python3 bench/web/paint.py --engines node chromium firefox webkit
node bench/web/batch.mjs > build/web-bench/batch.json
python3 bench/web/cost.py
python3 bench/web/cost.py --startup --rounds 31
python3 bench/web/report.py
```

Use `count.py --reverse` to reverse construction and `--occupied 8` to retain eight other memories. Choose a different `--output` for each diagnostic. The optional `allocation_probe.py` uses the x86-64 WebKit disassembler. Its diagnostic timings never enter the tables.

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
