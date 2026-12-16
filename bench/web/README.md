# WebAssembly measurements

These are Metal Lang benchmarks. Generated tables keep the names `Kern`, `Slop` and `SlopLang` used by the recorded builds so you can match them to the raw trials.

[Build a module](../../docs/web.md) · [Run the shader](https://parkerrdev.github.io/metal-lang/web/) · [Inspect all samples](samples.json)

[Updating three adjacent readings](window-triples.md) compares Metal Lang with Zig, Rust and seven C implementations. Metal Lang led on Triplets at both widths in Node and Chromium. Across 256 cases it recorded 59 leads, 5 ties, 190 uncertain results and 2 losses. Zig won on i64 Broken in Node and i64 Quartets in Chromium. The [CSV](history/window-triples/comparisons.csv) records every comparison. All runs had host contention.

[Updating two valid readings in a SIMD block](window-pairs.md) compares Metal Lang with Zig and six C implementations. The new loop led on Spray in both Node widths and i32 Chromium. Across 29 patterns, two widths and four engines it recorded 63 leads, 8 ties, 158 uncertain results and 3 losses. All losses were i64, on Dense in Chromium and Triplets in Node and Chromium. Against Metal Lang at 173575b it recorded 13 leads and 7 losses, including a 22% to 40% slowdown on i64 Dense in Node. The [CSV](history/window-pairs/comparisons.csv) includes all 232 cases. These runs had host contention and coarse timers.

[Updating one valid reading in a SIMD block](window-sparse.md) cut Node time on Salt by 70.7% to 73.0% for i32 and 42.7% to 50.1% for i64 compared with 4cceb52. Across 208 cases against six competitors Metal Lang led 65 times, tied five times and lost three times. The other 135 cases were uncertain. Zig won three cases on the new Spray input.

[Resuming a SIMD scan](window-resume.md) cut Node time on Gaps by 84.4% to 85.9% for i32 and 57.6% to 67.4% for i64 compared with d6efb84. Against five competitors Metal Lang led 53 times, tied three times and lost five times in 184 cases. The other 123 were uncertain. Zig won four cases with irregularly spaced valid readings. C won one on i64 Short in WebKit.

[SIMD checks for invalid readings](window-order.md) cut Node time by 79.6% to 81.8% on i32 when every reading failed on a varying high bit. Against the fastest of four peers Metal Lang led 41 times, tied three times, lost seven times and had 93 uncertain results. All seven losses occurred when a valid reading interrupted the run every 509 rows.

[Rolling sums after a burst of errors](window-spans.md) took 7.7% to 13.7% less time than 1500da4 in Node when each block of 4,096 readings began with 48 mixed readings. Against twelve peers Metal Lang led 31 times, tied seven times and had no confirmed losses in 120 cases. The other 82 comparisons were uncertain. On the held-out Drift input Metal Lang took longer than 1500da4 in every Node schedule.

[Rolling sums across short runs](transitions.md) took 30.0% to 38.5% less time than f9a723f on alternating runs of 19 rejected and 18 valid readings in Node and Chromium. Against eleven peers Metal Lang led 16 times, tied seven times and had no confirmed losses in 88 cases. The 65 uncertain cases include a possible slowdown on irregular i64 input in Node.

[Checking runs of rejected readings](rejections.md) cut the time for all-negative i32 input by 48.3% to 54.5% on Node and Chromium compared with f713299. Across nine patterns Metal Lang led the fastest peer 11 times, tied four times and lost five times. The other 52 results were uncertain. All five losses came from alternating runs of 19 rejected readings and 18 valid ones.

[Byte offsets for rolling sums](cursor.md) cut time on scattered errors by 25.4% to 29.5% on Node and Chromium. Metal Lang beat the fastest peer on that input at both widths. Across seven input patterns and four engines it led 11 times, tied seven times and lost twice. The other 36 cases were uncertain.

[Conditional window updates](window.md) reduced WebKit time on scattered errors by 25.0% to 42.9% across both widths. Valid i32 input took 3.3% to 7.9% longer in Node. Adding two hand-written C strategies left Metal Lang with five leads, three ties, 26 uncertain results and six losses in 40 cases.

[Checking four readings together](rolling.md) compares prepared rolling sums on valid, clustered and scattered inputs. With `--opt`, Metal Lang led the fastest peer in 11 of 24 cases. Thirteen were uncertain, including two WebKit cases where C or C++ was faster in every schedule. The default SDK loop is unchanged.

[Reusing packed input](refill.md) traces the large Chromium gap on five f32 fields to the timed input copy. With separate output, Metal Lang beat its full refill on Node, Chromium and Firefox. WebKit was uncertain. Against peers that also preserved the input, all four results were uncertain.

[Wider floating-point batches](wide.md) covers five to 32 fields per row. In 32 comparisons on four engines Metal Lang led 748a3dd 14 times. The other 18 were uncertain. Against the fastest peer Metal Lang led once, tied four times and left 27 comparisons uncertain. The eight-function Wasm module grew by 2,272 bytes.

[Packed 3D and 4D points](points.md) covers Metal Lang’s new floating-point batch layouts. The f32 examples used 33.3% to 50.0% less time than be82bfe on four engines. The eight f64 comparisons were uncertain. Against the fastest peer the study recorded one tie and 15 uncertain results.

[Sixteen weighted RGB pixels per Wasm group](byte-weights.md) covers `intensity:u8`. Metal Lang used 62.7% to 64.5% less time on Node and Chromium than 098ef52. It led the six original peers on both engines. Adding four hand-edited C Wasm variants left a Firefox tie and three uncertain comparisons.

[Three byte columns with one shared shuffle order](byte-shuffles.md) covers `middle`, `ascending` and `choose`. Metal Lang led the original peers on Node and Chromium. Against the expanded set with four hand-edited C Wasm layouts it led once and left 11 pairs unresolved. Firefox and WebKit did not show a consistent improvement over 0ff9a8c.

[Sixteen byte comparisons at a time](byte-predicates.md) revisits the four `ascending` losses. Metal Lang used about half the previous time on Node and Chromium. Against the fastest peer, the new `ascending` loop tied on WebKit and was uncertain on three engines. Across all six filters Metal Lang led once, tied twice and left 21 pairs uncertain.

The [packed byte comparison](byte-maps.md) checks six filters on Node, Chromium, Firefox and WebKit. Metal Lang SIMD led scalar Metal Lang on 23 of 24 pairs. Against the fastest peer it recorded one lead, five ties, 14 uncertain results and four losses. All four losses were on `ascending`.

The [weighted channel comparison](channel-dots.md) revisits the Chromium loss on `intensity`. Metal Lang now leads that peer group on Chromium, Node and Firefox. After adding two C dot-product implementations and moving their constants out of the loop by hand, Metal Lang led on Node. The other three engines were uncertain. Against c4d505b, time fell 31.4% to 40.0% on Node, Chromium and Firefox.

The [four-row load comparison](word-triples.md) covers four signed 32-bit filters. Against b6633f2, geometric mean time fell 24.3% on Node and 20.6% on Chromium. Firefox and WebKit showed no clear gain. Metal Lang led the original peers in eight of 16 cases. Adding two C layouts left two leads, a Chromium loss on `intensity`, one tie and twelve uncertain results.

The [64-bit median comparison](median-pairs.md) revisits the three losses in the named integer study. Metal Lang cut median time by 23.1% to 42.9% against c8d9b23 across Node, Chromium and Firefox. WebKit remained uncertain. Two additional C implementations use the same algorithm. No engine showed a clear lead over the expanded peer set.

The [named integer study](named-simd.md) compares the SDK’s eight new batch filters in four engines. Metal Lang led b17ee46 in 23 of 32 cases and lost two. Against the fastest peer in each schedule, Metal Lang led five, lost three and left 24 uncertain. The three losses were 64-bit medians on Node, Chromium and Firefox. Both runs recorded CPU pressure and increased throttle counters.

In the [vector exit and alignment study](vector-exits.md), Metal Lang led the fastest of five peers in 95 of 120 cases. The other 25 were tied or uncertain. Against c9733e0, time fell 2.1% and 2.2% by geometric mean, with six repeatable regressions. Power settings changed during two WebKit blocks. The report also shows both runs without WebKit and a separate WebKit check.

The [single-site counter](reduction.md) puts the checked bulk loop into its only caller. Across 24 cases at 256 bytes and above, the geometric mean time fell 9.0% and 8.3% against 1bcd636. Seven shorter cases regressed consistently. Against the fastest peer, [both runs](history/reduction) support 65 leads and four losses across 88 cases. The other 19 were tied or uncertain.

The [inline count study](inline-blocks.md) extends the checked loop to 255 bytes. On Node at 128 bytes Metal Lang took 27.5% and 26.3% less time than bac82b8. At 256 bytes it took 27.8% and 30.2% longer. The previous 72 cases were slightly slower in aggregate. With four additional workloads, [both runs](history/inline-blocks) support 55 leads and three losses against the fastest peer across 88 cases. The other 30 were tied or uncertain.

The [long field study](long-count.md) measures a checked SIMD counter that removes 338 bytes from the row scan. At 384 bytes WebKit took 31% and 35% less time than 1744eaf. At 128 bytes Chromium took 7% and 9% longer. Against the fastest peer, [both runs](history/long-count) support 14 leads and four losses across 32 long cases. The other 14 were tied or uncertain.

The [length check study](placement.md) compares Metal Lang with d851506 and five peers. At 64 bytes, Node took 13.2% and 13.8% less time than d851506. At 112 bytes, Chromium took 16.8% and 16.3% longer. Against the fastest peer, [both runs](history/placement) support 30 leads and three losses across 48 cases. The other 15 results were tied or uncertain.

The [consecutive vector study](vector-scans.md) times Metal Lang’s checked field scan with one running count. At 64 bytes, Node improved by about 12% over ea8590f in both runs, while Chromium slowed by 12% and 15%. Metal Lang led all four engines for variable lengths from 64 to 127 bytes. Against the fastest peer, the [two comparisons](history/vectors) support 25 leads and five losses across 48 cases. The other 18 were tied or uncertain.

The [scaled offset study](bounds.md) measures how one index check can cover multiplication and a word access. Metal Lang beat e8b6d51 twice in 25 of 32 cases. For 64-byte fields Chromium improved by about 30%, while Node slowed by 12% in both runs. Against the fastest peer, [both runs](history/bounds) support 14 leads and nine losses. The remaining nine cases include ties and uncertain differences.

The [signed addition study](sums.md) measures the same row loop with smaller overflow checks. For fields below 16 bytes, Node took 26.1% and 24.2% less time than d6b8c9c across two runs. AssemblyScript still led at 64 bytes on Node. Firefox took 8 ms instead of 7 ms at 96 bytes in both runs. Against the fastest peer, [the two comparisons](history/sums) support seven leads and 11 losses across 32 cases. The other 14 were tied or uncertain.

The [packed byte comparison](spans.md) cuts median time for fields below 16 bytes by 21.6% to 37.5% against 86120b7 across four engines and two runs. Chromium's 64-byte batch took 0.1 ms longer both times. Against the fastest of five peer builds, Metal Lang led in 12 cases, tied in seven and trailed in 13. The repeat gave 16 leads, five ties and 11 losses. In [the raw data](history/spans), 11 leads and eight losses held in all four schedules and exceeded the variation between identical builds in both runs.

The [source loop comparison](scan-rows.md) measures 1,048,576 byte counts per block in six languages. For lengths below 16, Metal Lang's Node median fell from 10.182 to 6.667 ms against b700700. Rust led at 5.144 ms. Metal Lang regressed in Node on both ranges above 127 bytes. Against the fastest peer across 20 cases Metal Lang led five times, tied once and trailed 14 times. The [repeat](history/row-scans/repeat/runs.json) gave four leads, two ties and 14 losses.

The [variable length counter](fields.md) compares calls from JavaScript and Wasm on 64-byte records and on every length below 256. Metal Lang led the lowest peer median in 10 of 24 cases, tied in two and trailed in 12. Against 5c3fc81 the time fell in 14 cases, tied in four and rose in six. The 128 to 255 byte Wasm batch got faster in Node, Chromium and WebKit. The 64-byte Wasm batch got slower in WebKit. The [raw runs](history/fields) include identical builds and both orders.

The [scalar row comparison](broadcast.md) measures six frame sizes in portable and relaxed SIMD. At 160 × 2,400, computing one word per row cut median frame time by 3.4% to 14.3% against bd3e111. Across all 48 cases Metal Lang led the fastest of five other compiler outputs 27 times, tied nine times and trailed 12 times. Including a hand-edited AssemblyScript module gave 11 leads, 13 ties and 24 losses. The [copy size probe](tiles.md) records the alternatives, including the slower variants.

The [repeated row comparison](repeated.md) measures two SIMD modes on five frame sizes. Reusing completed rows cut median time by 22.8% to 34.5% at 160 × 2,400 and by 80.2% to 85.2% at 8 × 48,000 against the previous SDK. Copying a single row gave mixed results. Metal Lang led the fastest of five other compiler outputs in 22 cases, tied in eight and trailed in ten. With the hand-edited AssemblyScript control included, Metal Lang led in eight, tied in eight and trailed in 24.

The [cache loop probe](groups.md) tests six changes to the inner loop against two instances of each original module. The three-vector portable version led in five of eight comparisons, but only one case favored it over both controls in every order. Metal Lang retains four vectors per group.

The [signed distance comparison](radii.md) tests a portable SIMD loop that supports different peak radii and periods up to 32,768. Metal Lang led the previous SDK in four cases, tied in three and lost in one. Against five other compilers using the same calculation, it led in six, tied in one and lost in one. Including hand-edited AssemblyScript gave three leads, one tie and four losses.

The [compiled row fill](suffix.md) cut 60 Wasm bytes from each Metal Lang SIMD renderer. Against the previous SDK, Metal Lang led in 16 cases, tied in six and lost in 18. Against the fastest of five other compiler outputs it led in 27 cases, tied in seven and lost in six. Including the hand-edited AssemblyScript loop gave 13 leads, eight ties and 19 losses.

The [constant suffix probe](fills.md) tests repeated colors over one to three trailing pixels and longer spans. A two-vector loop reduced the median by 6.3% to 15.1% at width 1,027 and took longer on two engines at width 1,535.

The [six-language ripple comparison](six.md) uses the same two-dot calculation across four frame sizes and four engines. Metal Lang led the fastest compiler-produced peer in 23 of 32 cases, tied in five and trailed in four. Including hand-edited AssemblyScript gave 15 leads, four ties and 13 losses. Only 13 source comparisons gave the same result in every order.

The [two-dot renderer study](palette.md) compares the new SIMD color calculation with the preceding SDK and matched AssemblyScript loops. Metal Lang’s 960 × 400 median fell 13.0% to 30.0% with relaxed SIMD and 13.1% to 25.7% with portable SIMD. On this frame the AssemblyScript relaxed shift still led Metal Lang on three engines and tied on Firefox.

The [stack renderer study](stack-frames.md) shows how Metal Lang removed 76 Wasm bytes and 160 bytes of V8 baseline code from each SIMD renderer. Gzip sizes grew by 13 and 14 bytes. Optimized V8 sizes stayed the same. Frame times varied by engine, with no consistent speedup.

The [constant placement study](hoist.md) moves repeated vector constants outside the loop for both languages. A hand-edited AssemblyScript shift loop led Metal Lang's relaxed build at 960 × 400 on all four engines. At 2,400 × 160 Metal Lang led on three engines and tied on Firefox.

The [halfword study](halfwords.md) compares the portable Metal Lang SIMD renderer with 8ada99d and two AssemblyScript builds. The median at 960 × 400 fell by 10.0% to 12.9% against 8ada99d. The matched AssemblyScript version still led on Firefox and WebKit at that size. The other languages have yet to run with this change.

The [relaxed SIMD study](swizzle.md) varies both module creation order and execution order. The optional Metal Lang build improved the 960 × 400 median in Node, Chromium and Firefox but took 7.1% longer on WebKit. The SDK keeps the portable path by default.

A [fixed-point multiply probe](q15.md) reduced the WebKit scene median by 20.4% against Metal Lang's relaxed shift. It raised the corresponding median on Node, Chromium and Firefox by 18.3% to 22.7%. The experimental modules stay outside the SDK.

The [8ada99d renderer](#four-vector-results) took **0.108 to 0.133 ms** per 960 × 400 frame across four runtimes, excluding display. Against the lowest peer median for each of 16 runtime and size combinations, Kern recorded **eight leads, seven ties and one loss**. AssemblyScript led at 2,400 × 160 on WebKit. On the widest frame, Kern's median fell 8.5% to 18.2% against 15bc956 on the same inputs.

The [15bc956 renderer](#paired-lane-results) took **0.107 to 0.167 ms** per 960 × 400 frame across four runtimes, excluding display. The median fell 20% to 43.5% against the previous Kern build in the same runs. Across four sizes Kern had the lowest median on Node and Chromium, tied on Firefox and trailed on WebKit. That gives eight leads, four ties and four losses against the fastest peer in each case.

The [previous SIMD renderer](#packed-pixel-results) computed a 960 × 400 frame in 0.400 to 0.542 ms across four runtimes in the longer test. That was **5.5 to 8.6 times as fast** as the previous SIMD build, which rendered one pixel at a time. Kern had the lowest median in Node and Chromium. AssemblyScript led in Firefox and WebKit. This test excludes display.

The earlier shared-loop study used the **507-byte scalar module**, down from 517. It computed a 960 × 400 frame in a median of 1.67 to 1.92 ms across four runtimes, excluding display. Kern had the lowest median in Node, Chromium and Firefox. It tied Rust in WebKit. Zig recorded the lowest Firefox median for a single pixel.

[See the generated instructions](codegen.md) and the [paired measurements](#same-run-comparison-with-the-previous-compiler). Signed remainder by 32 took 77% less time in Firefox and 74% less in WebKit. The same change increased Wasm size by 14 bytes and showed no median improvement in Node or Chromium. The [first](paired.json), [second](paired2.json) and [third](paired3.json) trials retain every measured round.

**Treat the times as exploratory.** The host reported CPU pressure and throttling. GPU throttling was also observed during the frame test. These runs have no standing in the independent evaluation. The samples show how much the times vary, including when two languages produce identical code.

The [line ending converter](#conversion-study) uses 192 KiB of Wasm memory. Kern SIMD had a lower pooled median than the fastest peer in 12 of 16 cases and tied in four. C and Zig led the reverse Firefox binary run. [Longer controls](#longer-converter-controls) exposed regressions against the previous compiler on Chromium LF and Node dense input.

The [measured SDK](history/b394616/slop-web.zip) includes a 211-byte [color library](../../docs/web/colors.kn) with three named exports. The [rolling sum](#private-totals) keeps private state between calls. Its BigInt module is 363 bytes and its Number module is 430 bytes. The [tab-separated row counter](../../docs/web/columns.kn) keeps unfinished rows across chunks. The [25 Wasm files](#sdk-module-sizes) total 154,249 bytes. The 12 files at `a1c4c40` totaled 140,563 bytes. Combined [optimized machine code](#machine-code-in-the-sdk) grew from 460,532 to 506,896 bytes.

The [offline shader](../../tools/web_demo.py) embeds each renderer once. The loader reads the selected download link. At `8c3efa4` compared with `1ad167d`, the HTML shrank from 166,114 to 153,893 bytes and the SDK ZIP from 313,236 to 311,259 bytes. All 23 Wasm modules match byte for byte. The [browser checks](../../tests/wasm_browser.py) run both paths from a local file, verify the downloads and compare all 384,000 pixels with the scalar renderer.

The original counter, file and record tables below use the SIMD modules shipped through `5c3fc81`. Use that revision to rebuild those historical binaries. The [current rebuild instructions](fields.md#reproduce) verify the new SDK pair independently. The older pixel and renderer comparisons keep their original binaries and labels.

## How to read the results

- [Complete frames](frames.json) measure one call to the exported renderer per frame. [The harness](frames.py) takes the demo module, substitutes each language’s normalized pixel function and verifies that Kern’s version matches the published module byte for byte. All six use the same Kern frame loop and 1,572,864 bytes of allocated linear memory. That number excludes engine and host memory. This isolates the pixel function inside a common renderer. It says nothing about a peer’s own hand-tuned frame loop.
- [The frame runner](frames.js) changes the wave center and phase each block, rotates and reverses the language order, clears the output and times 12 renders of that scene. It compares all 384,000 pixels of the final frame with a separate JavaScript calculation after each block. The table divides the median of 15 blocks by 12. It excludes three warmups, module startup, canvas drawing and presentation. Clock resolution can be coarser than the displayed precision.
- [Scalar samples](samples.json) cover seven functions. Kern emits the same normalized bytes as C, C++ and Rust for the range check, division by seven and the bit mask. All six languages agree byte for byte on division by seven. Treat timing differences between identical binaries as noise.
- [Kern batches](batch.json) compare the scalar and SIMD exports on 524,289 rows, including one leftover row. [The runner](batch.mjs) alternates order, restores the input before each call and compares all outputs afterward. It keeps 31 blocks after six warmups. SIMD lowered the medians for clamp, between and mask. The median-of-three function rose from 0.938 to 0.959 ms. Each module grew. The host reported throttling in a run with only four observations. The [earlier run](history/69a8f35/batch.json) used modules without a packed renderer.

## Drawing the result

[Returning the same RGBA buffer](frame-buffers.md) cut worker frame time by 20.8% to 51.6% across two Metal Lang SDK runs on three browsers. Reuse led fresh worker bytes in 130 of 132 paired blocks. Prepared main-thread drawing remained faster in 131 blocks. These measurements include a final readback per block.

The [canvas study](#canvas-frame-delivery) uses the six four-vector builds from 8ada99d. Unlike the compute-only renderer tables, the [driver](canvas.mjs) draws to a detached 2D canvas with `willReadFrequently` enabled and reads back the last frame inside the timer. Inputs change every frame. Clearing, input generation, compilation, worker startup and the comparison of all 384,000 final pixels with an independent formula happen outside timing. This measures canvas operations and a readback. It excludes display refresh and compositing.

On the main thread, each peer keeps one ImageData over its resident output. The [prepared SDK frame](../../docs/web.md#reuse-a-frame) does the same and checks uniform arguments on each call. Kern tied the fastest peer in Firefox and trailed AssemblyScript in WebKit. In Chromium its pooled median was 0.4% higher than Rust's despite winning 17 of 22 paired blocks and having a lower median in each order. The two orders ran at different speeds and the identical Kern copy beat Rust on the pooled median. This result does not establish a stable ranking. Reusing a pixel view avoids creating that object on each draw. The [controls](#preparing-a-local-frame) show no consistent timing advantage.

The worker comparison uses one request at a time. Bytes transfers a copy of the RGBA array for `putImageData`. Bitmap draws in the worker, transfers an ImageBitmap and uses `drawImage` on the caller before closing the bitmap. Firefox favored bytes in every block. The first WebKit worker bitmap median was 50.7344 ms. In the [five-route follow-up](bitmap.json), changing only the worker context's frequent-read hint reduced the median from 48.5 to 1.0 ms. The other two variants use `createImageBitmap` on worker pixels or on the returned bytes in the caller. The SDK uses the read hint. Bytes still had the lower WebKit median in the full rerun.

Read the [forward](canvas-forward.json) and [reverse](canvas-reverse.json) records alongside the first [forward](history/canvas/forward.json) and [reverse](history/canvas/reverse.json) records. The [first worker](history/canvas/worker.mjs) and [loader](history/canvas/kern.mjs) preserve the exact inputs. The report checks the module identities, sources, two schedules, pixel counts and all samples. Host pressure and timer resolution limit precision. These measurements cover one opaque shader on one machine.

Run both canvas experiments at 484f6d0 with the web benchmark tools and an available CPU. Use a fresh output directory per experiment so the observer can retain its logs.

```sh
python3 bench/web/canvas.py --cpu 27
python3 bench/web/canvas.py --cpu 27 --reverse
python3 bench/web/bitmap_probe.py --cpu 27
python3 bench/web/report.py
```

To repeat the first study, set up its archived bindings under the build directory. Run once per order.

```sh
mkdir -p build/first-canvas
cp bench/web/history/canvas/*.mjs docs/web/ripples-simd.wasm build/first-canvas/
for order in '' --reverse; do
  PYTHONPATH=bench/web python3 -c 'import canvas as c
c.SDK = c.Path("build/first-canvas")
c.HERE = c.OUT / "first-canvas"
c.main()' --cpu 27 $order
done
```

The replay records the temporary binding paths in its source map. Compare the hashes with the corresponding original filenames.

## Four vectors per step

The [paired lookup loop](../../src/wasm_lanes.s) now handles up to 16 pixels before advancing the cache and output pointers. It reads each group on the final row before replacing it with finished pixels. The scratch limit counts only the columns that need computing. At 48,000 × 8, the demo saves 4 KiB in the last row and fills the repeated color across the rest. The [probe](spans-analysis.md#how-many-groups-to-process-at-once) includes simpler variants and the slower results.

The [C and C++](loops.c), [Rust](../rust/examples/loops.rs), [Zig](loops.zig) and [AssemblyScript](loops.ts) builds also group vectors and reuse the final row. The [full table](#four-vector-results) includes the five new peers, 15 older builds, 15bc956 and an identical copy of the new Kern module. Each entry includes setup and output writes. The [runner](pixels.js) checks the last frame of each block and all unused output space outside the timer. Timings exclude compilation and presentation.

| Frame | Node | Chromium | Firefox | WebKit | Samples |
| --- | --- | --- | --- | --- | --- |
| 960 × 400 | Lower | Lower | Tied | Tied | [Forward](loops-scene-forward.json) and [reverse](loops-scene-reverse.json) |
| 1,535 × 250 | Lower | Lower | Tied | Tied | [Forward](loops-odd-forward.json) and [reverse](loops-odd-reverse.json) |
| 2,400 × 160 | Lower | Lower | Tied | Higher | [Forward](loops-wide-forward.json) and [reverse](loops-wide-reverse.json) |
| 48,000 × 8 | Lower | Lower | Tied | Tied | [Forward](loops-panorama-forward.json) and [reverse](loops-panorama-reverse.json) |

Lower and higher refer to median frame time against the fastest peer. On WebKit the new Kern module beat 15bc956 in all 88 paired blocks. For the demo it tied the updated AssemblyScript median at 0.1333 ms, with three faster, ten equal and nine slower blocks. AssemblyScript retained the lead at 2,400 × 160 with 0.0750 ms against Kern's 0.0833 ms. Firefox produced ties at all four sizes.

The demo regressed by 0.8% against 15bc956 in Chromium. At 48,000 × 8, Rust led the forward Chromium order and Kern the reverse. The pooled gap was under 1%. The [paired counts](#paired-loop-blocks) and [middle ranges](#variation-across-loop-blocks) give context for small gaps. CPU and I/O pressure, increased throttle counters and GPU throttling were observed. The [code comparison](spans-analysis.md#four-vectors-and-the-last-row) covers the 577 extra Wasm bytes, 2,632 extra optimized V8 bytes and a [solver failure](spans-analysis.md#a-scalar-build-that-the-solver-declined) outside the timing study.

## Two lookups per pixel

At 15bc956 Kern could save both repeating distances in a single word per column. The [compiler](../../src/wasm_lanes.s) packs two indices, reads eight intensities at once from a 16-byte table and combines them with a dot product. The cache occupies one output row. Its width limit doubles to 32,768 pixels. The [Lean model](../../proofs/WasmDivision.lean) covers the bit fields, rotation, table values and weight bounds. The [experiment](spans-analysis.md#pairing-the-two-ring-calculations) includes the unsuccessful two-load variant.

The matching [C and C++](lanes.c), [Rust](../rust/examples/lanes.rs), [Zig](lanes.zig) and [AssemblyScript](lanes.ts) versions use the same table, weights, single-row limit and direct fallback. Zig names the LLVM Wasm intrinsics explicitly. All five previous quotient loops and all five earlier span loops remain eligible to win. The [driver](pixels.js) checks the final frame and unused capacity for every timed block. Each call includes constructing the cache and writing the output. Compilation and display are excluded.

| Frame | Node | Chromium | Firefox | WebKit | Samples |
| --- | --- | --- | --- | --- | --- |
| 960 × 400 | Lower | Lower | Tied | Higher | [Forward](lanes-scene-forward.json) and [reverse](lanes-scene-reverse.json) |
| 1,535 × 250 | Lower | Lower | Tied | Higher | [Forward](lanes-odd-forward.json) and [reverse](lanes-odd-reverse.json) |
| 2,400 × 160 | Lower | Lower | Tied | Higher | [Forward](lanes-wide-forward.json) and [reverse](lanes-wide-reverse.json) |
| 48,000 × 8 | Lower | Lower | Tied | Higher | [Forward](lanes-panorama-forward.json) and [reverse](lanes-panorama-reverse.json) |

Each cell compares Kern's median time with the lowest peer time. The [full table](#paired-lane-results) includes both generations of Kern, all 15 peer builds and an identical Kern copy. On the demo, AssemblyScript beat Kern in all 22 WebKit blocks. In Firefox, Kern and four peers shared the lowest median at the timer's resolution. The new Kern binary is 28 bytes smaller than 7f138ba. Optimized V8 code for the full module grew by 164 bytes. The [instruction comparison](spans-analysis.md#compiled-paired-lanes) records differences in the V8 and WebKit loops.

The 48,000 × 8 case exceeds both cache limits. Against 7f138ba the new median rose 3.9% in Node and 13.3% in WebKit. Chromium tied and Firefox improved by 1.6%. The short Node blocks varied considerably between orders. The [paired results](#paired-lane-blocks) and [middle ranges](#variation-across-lane-blocks) show where the relative order is uncertain. CPU pressure, I/O pressure and throttling were observed. These local measurements cover one renderer and one machine.

## Caching a quotient at 7f138ba

The [ripple shader](../../docs/web/ripples.kn) divides the sum of two squares by 768. Kern now scales a column value when it stores it and a row value when the row starts. That leaves an addition and a shift in the inner loop. The [arithmetic checks](../../proofs/WasmDivision.lean) cover the change of scale. The [code comparison](spans-analysis.md#compiled-quotients) shows what reached the optimized loops.

We applied the same change by hand in [C and C++](packed.c), [Rust](../rust/examples/packed.rs), [Zig](packed.zig) and [AssemblyScript](packed.ts). All six earlier builds also ran in each round, along with a second instance of the same Kern bytes. The fastest peer could come from either version. The [driver](pixels.js) checks each final frame against a separate formula and checks the unused output area. Each time includes the call, the setup work and all pixel writes into resident memory. It excludes compilation and display.

| Frame | Lowest peer median in Firefox | Lowest peer median in WebKit | Samples |
| --- | --- | --- | --- |
| 960 × 400 | Rust | AssemblyScript | [Forward](quotients-scene-forward.json) and [reverse](quotients-scene-reverse.json) |
| 1,535 × 250 | Rust | AssemblyScript | [Forward](quotients-odd-forward.json) and [reverse](quotients-odd-reverse.json) |
| 2,400 × 160 | Rust | AssemblyScript | [Forward](quotients-wide-forward.json) and [reverse](quotients-wide-reverse.json) |
| 48,000 × 8 | AssemblyScript | Earlier AssemblyScript | [Forward](quotients-panorama-forward.json) and [reverse](quotients-panorama-reverse.json) |

Kern led in Node and Chromium at all four sizes. At 960 × 400 it lost 15 of 22 paired blocks to Rust in Firefox and 15 to AssemblyScript in WebKit. The new module grew from 2,148 to 2,189 bytes. The [tables](#cached-quotient-results) include the original timings for both versions, [paired counts](#paired-quotient-blocks) and [variation](#variation-across-quotient-blocks).

Treat the closest rankings as uncertain. At 2,400 × 160 in Firefox, Kern's pooled median was lower than Rust's even though only five paired blocks were faster, ten tied and seven were slower. The 48,000 × 8 frame bypasses the cache. In WebKit at that size the identical Kern copy matched the fastest peer. The host recorded CPU pressure, throttling and intermittent I/O pressure. These runs cover one shader on one x86-64 machine.

## Filling constant spans at 70e2a38

The [ripple shader](../../docs/web/ripples.kn) clamps the column at 1,023. From that column onward every pixel on the same row has the same color. The [compiler](../../src/wasm_simd.s) tracks the column where each expression stops changing. It checks every dependency, including the test of a conditional. For a limit that varies with the column, the limit must also stop changing. When Kern cannot establish a bound, it keeps the ordinary loop.

Kern computes through the first constant pixel, finishes its group of four and broadcasts the final lane. It fills the rest of the row in groups of sixteen pixels, then four at a time. The last store can overlap an earlier copy of the same color. It ends at the row boundary. The [Lean proofs](../../proofs/WasmChunks.lean) cover these arithmetic conditions. The SIMD demo grew from 2,006 to 2,148 Wasm bytes.

[C and C++](spans.c), [Zig](spans.zig), [AssemblyScript](spans.ts) and [Rust](../rust/examples/spans.rs) all use this shortcut explicitly. All five can still reuse the two horizontal distances inside the prefix. The [instruction comparison](spans-analysis.md) traces the previous WebKit winner and Kern from validated Wasm to optimized code. The [runner](pixels.js) checks the last frame of every block against an independent calculation including unused capacity. The cost of computing and writing every frame is timed. Display and compilation are excluded.

| Frame | Repeated pixels per row after the prefix | Raw samples |
| --- | ---: | --- |
| 960 × 400 | 0 | [Forward](spans-scene-forward.json) and [reverse](spans-scene-reverse.json) |
| 1,535 × 250 | 511 | [Forward](spans-odd-forward.json) and [reverse](spans-odd-reverse.json) |
| 2,400 × 160 | 1,376 | [Forward](spans-wide-forward.json) and [reverse](spans-wide-reverse.json) |
| 48,000 × 8 | 46,976 | [Forward](spans-panorama-forward.json) and [reverse](spans-panorama-reverse.json) |

The widest frame spent 86% to 89% less time than the previous Kern build. In WebKit, Kern led the new AssemblyScript implementation in 17 of 22 blocks, tied in four and trailed in one. At 1,535 pixels, the reduction versus the previous Kern build was 29% to 31%. At 2,400 pixels it was 48% to 50%. In Firefox at 2,400 pixels the gap between the identical Kern copies equaled the gap to the fastest peer.

The 960 × 400 frame never uses the fill loop. It regressed against the earlier Kern build by 0.5% in Chromium and 4.7% in WebKit. WebKit also produced the only higher median against the fastest peer, 0.2792 versus 0.2750 ms. The copy of Kern took 0.2750 ms. [Both orders](#paired-span-blocks) remain in the primary results. The [longer check](#longer-blocks-without-a-repeated-suffix) uses the same builds with 600 frames per block ([forward](spans-control-forward.json), [reverse](spans-control-reverse.json)).

The first attempt at the longer reverse run ended before the harness recorded any timings to disk. The full reverse order ran again from the start. Only the complete forward and reverse files enter the control table.

With longer blocks the new build took 1.6% more time than the previous Kern build in Node, 2.1% more in Chromium and 0.6% more in WebKit. Firefox tied. In Chromium the previous build led in 17 of 22 paired blocks. In WebKit the previous build led in nine and tied in one despite its lower median. The fastest WebKit peer was the earlier AssemblyScript loop at 0.2775 ms versus Kern at 0.2800 ms. CPU pressure and throttling affected these runs. The measurements leave the cost on rows without a repeated suffix uncertain.

## Reusing column values at 2ecd748

The [shader](../../docs/web/ripples.kn) computes two horizontal squared distances. Both depend on the column and the supplied center. In the previous Kern loop and the [original AssemblyScript loop](pixels.ts), WebKit's optimizing tier repeated both squares in every row. The [new pass](../../src/wasm_simd.s) separates expressions that depend on the row, the column or both. When one or two saved values replace more than two operations each on average, it temporarily stores them in the last rows of the frame. It finishes those rows with the direct loop. No memory growth or setup call is needed.

The [C and C++](columns.c), [Rust](../rust/examples/columns.rs), [Zig](columns.zig) and [AssemblyScript](columns.ts) loops use the same strategy. All five peers also move the phase into the first row term and use unsigned saturating subtraction for each ring. Each distance fits the low half of a 32-bit lane. The high halves stay zero. Optimized WebKit and V8 output includes `vpsubusw` and the cached path loads two vectors instead of repeating the squares. The Rust pilot started with the longer independent calculation. After the saturation change, the final Rust and C disassembly starts with the shift by 9. Kern starts with the longer path containing shifts by 8 and 13.

The [harness](pixels.js) checks every pixel against a separate calculation. Timing includes the full call, temporary stores and final rows. A block repeats the same scene 120 times, changing the center and phase between blocks. The runner fills the destination before each block and verifies the last result, including unused capacity, after the clock stops. The [report](pixels_report.py) preserves each sample and checks identities against the previous study. The SIMD file grew from 1,615 bytes to 2,005 with column reuse and to 2,006 with the wider limit. The 507-byte scalar fallback is unchanged.

| Frame | Purpose | Samples |
| --- | --- | --- |
| 960 × 400 | Published canvas, two saved rows | [Forward](columns-scene-forward.json) and [reverse](columns-scene-reverse.json) |
| 1,535 × 250 | Three scalar pixels at the end of each row | [Forward](columns-odd-forward.json) and [reverse](columns-odd-reverse.json) |
| 2,400 × 160 | Beyond the old 16 KiB limit, under the new one | [Forward](columns-wide-forward.json) and [reverse](columns-wide-reverse.json) |
| 48,000 × 8 | Direct loop beyond both limits | [Forward](columns-panorama-forward.json) and [reverse](columns-panorama-reverse.json) |

In the [16 KiB study](#earlier-column-limit), Kern improved on the direct build in all 12 comparisons. It led the fastest peer six times, tied four times and trailed twice. At 2,400 × 160, AssemblyScript led by 0.0042 ms in Firefox and 0.0167 ms in WebKit. The identical Kern copy differed by 0.0083 ms in the same Firefox case. The [original samples and module](history/f2b1a97/) remain available.

A [width probe](#choosing-a-column-limit) compared the two paths in that same module. Reusing columns had the lower median in 31 of 32 cases. In Firefox at 48,000 × 8 it took 0.7222 ms versus 0.5556 ms for the direct path. This single-order test varied width and height together. It suggests room to raise the limit without establishing an optimal cutoff. The [raw results](columns-probe.json) include all eight shapes and the host observation summary.

For the [128 KiB comparison](#column-reuse-results), Kern could use up to 128 KiB of the output buffer for temporary values. The [builder](pixels.py) substitutes the same 16,384-pixel threshold in each two-row peer and records the hashes of the expanded sources. The earlier Kern binaries and the direct AssemblyScript loop run alongside them. Only the 2,400 × 160 case changes paths between the two Kern limits. The shader clamps both coordinates at 1,023, so the wider frames repeat the rightmost color. All loops in this earlier study still computed every pixel.

Kern had the lowest median in ten of 16 cases, tied in five and trailed AssemblyScript in WebKit at 48,000 × 8. In that case AssemblyScript led in 19 of 22 paired blocks, with a median of 0.4250 ms versus 0.4333 ms. In Firefox at 1,535 and 2,400 pixels wide the gap between identical Kern copies matched the lead over the fastest peer. Treat those leads as uncertain.

The [paired counts and spread](#paired-column-blocks) show run-to-run variation. These measurements cover a single shader and machine. They omit compilation, canvas presentation, other architectures and other languages.

Use `python3 bench/web/pixels.py --build` to rebuild the direct, 16 KiB, 128 KiB, constant span, cached quotient and paired lane variants. Inspect `build/web-bench/columns/` for the new Wasm, WAT, disassembly, compiler assembly where available and V8 machine code. On a local WebKit build with disassembly enabled, `python3 bench/web/columns_webkit.py` captures the optimizing tier separately. Its diagnostic runs never enter the timing tables.

## Four pixels per store at 56289ca

The [frame test](pixels.js) calls each language's own loop on resident memory. It times 24 or 120 renders of one scene per block, changes the center and phase between blocks, and checks all 384,000 pixels after each block against a separate JavaScript calculation. Allocation, module loading, clearing, checking and drawing are outside the timer. Untimed cases include narrow rows, large coordinates, all four row remainders and uniforms outside the signed 32-bit range. C, C++, Rust, Zig and AssemblyScript have an explicit 384,000-pixel capacity. Kern checks against the current memory size. Peer output follows their initial memory. Kern starts at byte zero. All destinations are page-aligned.

The [Kern source](../../docs/web/ripples.kn) still defines one pixel. The [compiler](../../src/wasm_simd.s) hoists uniform and row computations, advances a vector of four column indices and writes a single 16-byte group. A signed range check allows the compiler to omit the lower clamp on nonnegative coordinates. Dividing the second squared distance by 768 now shifts by 8, multiplies by 2731 and shifts by 13. The [proof](../../proofs/WasmDivision.lean) covers the reciprocal and the power-of-two factor. The earlier [SIMD module](history/69a8f35/ripples-simd.wat) used a 64-bit reciprocal. It vectorized only the row map. The new module grew from 1,044 to 1,615 bytes and also provides scalar calls and an interleaved map.

The [Rust implementation](../rust/examples/pixels.rs) advances a four-lane counter. Its compiler assembly and Wasm disassembly contain packed minima, squares and shifts. The [C and C++](pixels.c), [Zig](pixels.zig) and [AssemblyScript](pixels.ts) implementations also use that counter and the smaller reciprocal. V8 turns both Kern's and AssemblyScript's inner loops into packed integer instructions including `vpminsd`, `vpmulld` and `vpsrld`. AssemblyScript's V8 output rebuilds several splats inside the group loop. These x86-64 V8 observations cannot explain the rankings in other engines.

In [24-frame blocks](pixels-forward.json) and [reverse order](pixels-reverse.json), the gap to the fastest peer in Firefox and WebKit was one millisecond per block. In the longer [forward](pixels-long-forward.json) and [reverse](pixels-long-reverse.json) tests, Kern trailed AssemblyScript by 0.0083 ms per frame in Firefox and 0.0042 ms in WebKit. In those runs Kern tied C++ and Zig in Firefox. A duplicate Kern instance differed by 0.0167 ms in WebKit. Small differences remain uncertain under host pressure. These measurements cover one fixed geometry on one machine. They leave other languages, processors, devices and scenes untested.

Run `python3 bench/web/pixels.py --build` to retain each binary, WAT, disassembly, compiler assembly where available and V8 machine code with and without inlining in `build/web-bench/pixels/`. The [builder](pixels.py) uses explicit SIMD for every peer. The [report](pixels_report.py) checks the schedules, source hashes, output counts, duplicate binaries, module sizes and SDK identities.

## Floating-point coordinates

The [vector library](../../docs/web/vectors.kn) computes `sqrt(x*x + y*y)` on interleaved pairs. The [builder](vectors.py) compiles the [C and C++](vectors.c.in), [Rust](vectors.rs.in), [Zig](vectors.zig.in) and [AssemblyScript](vectors.ts.in) loops with and without SIMD. Rust uses automatic vectorization. The other peers include explicit vector loops and scalar tails. All SIMD binaries contain both packed square-root instructions. The [runner](vectors.js) checks complete outputs against a JavaScript reference with rounding after each single-precision operation. It includes signed zeros, nonfinite inputs, subnormals, overflowing squares and a signaling NaN. Each implementation must return canonical NaN bits.

Kern's [SIMD median](#packed-vector-lengths) was lower than its direct scalar median at f32 in every engine. At f64 they tied in Firefox and WebKit. Against the fastest SIMD peer at each width, Kern had lower medians in Node, tied in Chromium and WebKit and trailed C++ in Firefox. C and C++ produced identical binaries yet differed by as much as a millisecond in Firefox. Small differences here cannot establish a ranking. These are two precisions of one computation. They exclude copying, worker dispatch and compilation.

The [direct entry](../../src/wasm_float.s) replaces repeated bit conversions with typed parameter reads. A single comparison canonicalizes the final result. The packed loop deinterleaves two loads, computes four f32 or two f64 lengths and selects canonical NaNs with a vector mask. The V8 dump shows packed multiplies, adds and square roots. Clang tested the input to the square root for nonnegativity while computing the result. A paired Node pilot of that approach in Kern showed differences within the variation between duplicate instances. Kern keeps the simpler test on the output.

The [forward](vectors-forward.json) and [reverse](vectors-reverse.json) runs retain all samples, schedules, versions, source hashes, binary identities and host flags. Run `python3 bench/web/vectors.py --build` to inspect generated sources, disassembly, compiler assembly where available, and optimized V8 code under `build/web-bench/vectors/`.

## Processing readings in a worker

The [library worker](../../docs/web.md#run-a-library-in-a-worker) keeps a task alive between requests. The [worker timings](#worker-round-trips) cover one round trip with 4,194,304 signed 64-bit readings. Copy snapshots the caller's input and returns an independent result. Move transfers the entire buffer to the worker and transfers it back with the results. Only move lets the worker consume the caller's array. Both paths process the received array through 128 KiB of Wasm scratch in blocks, then return the worker's array. There is still a copy in each direction between JavaScript and Wasm.

The [runner](delivery.mjs) times input handling, dispatch, the checked batch, output copying and message delivery on one CPU. Compilation, worker startup, reset, verification and filling the move buffer are outside timing. Each worker receives the same [input](readings.mjs). Every trial checks that the reference input is intact, all outputs match the integer model and the last 64 readings are correct. Move also checks that sending detached the original buffer. The [forward](delivery-forward.json) and [reverse](delivery-reverse.json) schedules reverse engine order, worker creation and each shuffled round.

The worker measurements used the SDK from `3005ef5`. The [builder](delivery.py) checks each module against the [unrolling study](#unrolling-short-task-loops). The worker client and message handling are identical across all seven builds. For the five source loops it redirects the worker's library import to a [small adapter](delivery-peer.mjs) for the peer pointer and count signatures. The adapter reserves 32 MiB above static data for the fixed array references used by Zig and Rust. It passes only one block at a time. This comparison uses valid inputs. Kern also keeps task state private and enforces closure on faults.

For both ownership choices the grouped build had a lower median than the fastest peer in Chromium and Firefox, tied in WebKit and lost to Zig in Node. Zig's [source](events.zig) and [loop](carry.zig.in) compile to an unsigned range test and a masked cursor increment. Its compiler assembly hoists the loads of the total and cursor, while V8 keeps both stores inside the 504-byte optimized loop. The grouped Kern loop keeps both in locals. This evidence alone does not explain the worker timing gap. The [two schedules](#worker-schedules) also disagree on whether grouping helps Node copy time.

A separate [Node diagnostic](#node-allocation-diagnostic) repeated the earlier [full-array copies](#four-rows-per-loop) with two instances each of the default, grouped, AssemblyScript and Zig modules. The original AssemblyScript lead did not repeat. The [driver](pages.mjs) sampled process-wide minor page faults around the input and Wasm phases together and around the fresh result allocation and copy. Across [176 retained trials](pages.json), output time had a median of 15.644 ms and Wasm time 5.074 ms. Every output phase recorded at least 8,192 minor faults. Other runtime activity can contribute to those counters. They establish neither a cost per fault nor a cause for the earlier reversal.

These measurements cover warm workers and one 32 MiB unary workload. They do not test concurrent throughput, startup latency, smaller messages, 32-bit performance or the cost of producing fresh input.

## Unrolling short task loops

The [optional build](../../docs/web.md#unroll-a-task-loop) repeats a checked unary row four times per loop iteration. The compiler rounds the preflighted byte end down to a multiple of four strides and runs the remaining rows individually. Branches out of a row stop at that row's result block. A trap still closes the task before it can publish more results. The [Lean model](../../proofs/WasmSigned.lean) checks the grouping arithmetic and preservation of the completed prefix, assuming the same per-row semantics.

The [differential test](check_carry.mjs) compared the default and grouped loops against an integer model on 106 programs. Ten eligible programs changed. It checked 40,198 attempted rows, 40 faults and 240 rejected calls on closed tasks. The [module tests](../../tests/wasm.mjs) also place a failure at each position for lengths one through twelve at both widths, and check both sides of a page boundary.

The [builder](unroll.py) checks that every default and peer build matches the [scalar caching study](#keeping-state-in-locals-during-a-batch). Only the body of `map.push` changes in the grouped rolling sums. The three-export libraries grow by 366 Wasm bytes for i32 and 350 for i64. In [optimized V8 code](#four-row-code-size) the i64 loop grows from 664 to 1,056 instruction bytes. The default build still ships in the SDK.

The [forward](unroll-forward.json) and [reverse](unroll-reverse.json) runs use the same [driver](rows.js) as the scalar caching study. Three warmups precede eleven retained rounds in each schedule. Prepared trials time just the loop on resident input. Copy trials use a common full-array wrapper with a fresh result. See [returning arrays](#returning-arrays) for the separate test of the SDK's blocked copies. Every loop processes 4,194,304 readings. The driver verifies every result and all 64 history slots after each trial. These full-size inputs exercise whole groups. The tail tests are separate.

Both grouped instances had lower [prepared medians](#four-rows-per-loop) than the fastest tested peer in all eight engine and width combinations. The [default build](#matched-loop-timings) was faster on Node i64 for both instances. A tied the default on Chromium i64. With full copies, A beat the fastest peer in seven of eight cases and B in five. Both lost on Node i64. B also lost on Node and Chromium i32.

The fastest Node i64 copy used the [AssemblyScript source loop](carry.ts.in). Its [scalar body](events.ts) writes the total and cursor on each accepted value. The decoded Wasm and optimized x86-64 instructions retain those stores. It took 6.372 ms with prepared data and 16.268 ms with copies. Grouped Kern A took 4.982 and 23.622 ms respectively. The full-copy trial includes allocation and two copies. It cannot isolate the cause of the reversal. Host pressure and throttling affected both schedules.

## Returning results to JavaScript

The [SDK](../../docs/web.md#batch-a-named-export) can return a fresh array with `map` or fill an existing one with `mapInto`. On 4,194,304 rolling sums the new `map` used 128 KiB of Wasm scratch on a fresh instance. The previous SDK needed 16 MiB for i32 and 32 MiB for i64. Both need a full input and result in JavaScript. `mapInto` keeps a full batch in Wasm so a trap cannot publish part of a result to the caller.

The [runner](arrays.js) gives all five peers their compiler-optimized source loops from the [scalar caching study](#keeping-state-in-locals-during-a-batch). Fresh trials include result allocation and copy through 128 KiB blocks. Reuse trials include staging a full input and copying the result back into a supplied array. The previous SDK uses `map` for fresh output and a manual `prepareMap` sequence for reuse. The Wasm code is identical across SDK revisions. All peers use a disjoint scratch region above static storage. The runner reserves the full range for the fixed array signatures used by Zig and Rust.

Each [forward](arrays-forward.json) and [reverse](arrays-reverse.json) schedule has three warmups and eleven retained rounds on each engine. Memory growth, destination initialization, reset and verification are outside the timer. After every trial the runner checks all input and output words, all 64 retained values and whether the result uses the requested buffer. Reversing the schedule changes engine order, instance creation order and the order of each shuffled round.

Both Kern instances had lower [pooled fresh medians](#same-wasm-with-the-previous-sdk) than the previous SDK in all eight cases. Node i64 varied sharply. In the forward schedule A took 20.768 ms against 23.283 ms previously. In reverse it took 21.431 ms against 15.628 ms. The pooled medians for A and B differed by 3.789 ms. Single runs and small changes are unreliable here.

Against the [fastest peer](#returning-arrays), A had two lower fresh medians, one tie and five higher medians. B had three lower and five higher medians. For reusable output A had six lower, one tied and one higher. B had four lower, one tied and three higher. Both instances lost on WebKit i32 in both modes. On this engine the earlier manual reuse sequence was also faster. Worker transfer, short arrays and other applications were outside this timing study.

## Keeping state in locals during a batch

The [compiler](../../src/wasm_batch.s) can carry private scalar values between rows. In the old optimized V8 code for `map.push`, the loop read the total and cursor from the instance on each accepted reading and wrote both back. The new loop loads those values into locals once. It still reads and replaces each array cell in order. The generated rolling sum grows from 688 to 778 bytes for i32 and from 621 to 707 bytes for i64. The plain scalar builds stay at 430 and 363 bytes respectively.

The [new comparison](#private-scalars-across-rows) uses the same 4,194,304 readings and checks every intermediate sum and all 64 history slots. The [forward](carry-forward.json) and [reverse](carry-reverse.json) schedules each retain eleven rounds after three warmups. Every program gets a prepared trial with resident input and a copy trial that includes staging and a new independent output. The [runner](rows.js) uses a common typed array wrapper around the raw exports. Compilation, memory growth, filling prepared inputs, reset and verification stay outside timing.

We also compiled the loop with the original scalar source for [C and C++](carry.c.in), [Zig](carry.zig.in), [AssemblyScript](carry.ts.in) and [Rust](carry.rs.in). These builds accept an address and a bounded count in one host-accessible memory. The runner reserves a disjoint region above the original data and stack. They rely on a valid host pointer. The previous peer builds with a shared Wasm loop use a separate memory, as do both Kern builds. Only Kern enforces the fault closure contract. These are timings for identical valid requests with different isolation guarantees.

The [builder](carry.py) saves compiler assembly where available, decoded Wasm, and V8 listings with and without inlining. Zig's source loop hoisted the cursor and total reads on this build. Its optimized machine code retained both stores inside the loop. The tables compare Kern with the fastest result from either loop style for each case, including ties.

Both new instances had lower pooled medians than their previous builds in 15 of 16 cases. On Node the middle half of prepared i32 times for A was 4.34 to 4.67 ms, down from 5.56 to 5.91 ms. For prepared i64 it was 4.81 to 5.17 ms, down from 5.57 to 5.98 ms. In Chromium the old i32 instances disagreed widely, with prepared medians of 14.9 and 5.75 ms. The smaller difference is a better indication of the scale of the change. Host pressure, throttling, timer precision and placement variation limit these results.

Against the best peer, both instances led in six cases, tied in three and trailed in four. Three more split between a tie and a loss. The four consistent losses were WebKit i32 in both modes and Node with copies at both widths. In particular, a faster prepared loop did not guarantee a faster copied result.

The [Node i64 diagnostic](#node-i64-copy-diagnostic) followed up on the only regression against the previous compiler. The original copied medians increased from 24.08 to 25.49 ms for A and from 24.62 to 26.18 ms for B. With only Kern loaded, both [new Wasm loops](carry-copy.json) took less time but the total changed direction between instances. Allocating and copying the output alone took 14.57 to 16.08 ms across the four instances. These observations leave the cause of the original regression unresolved.

The [differential test](check_carry.mjs) compared the old and new compilers with an independent integer model on 106 programs, including every arity and both widths. The optimization changed 83 binaries. Across 40,198 attempted rows the test checked 40 faults, the output prefix left in memory and 240 rejected calls after closure.

## Sending a block of readings

At `206e386` the [named batch interface](../../docs/web.md#batch-a-named-export) accepted an array of readings and returned every intermediate rolling sum. Including both copies, its pooled median on the first Kern instance was 3.9 to 9.0 times faster than calling the same checked SDK binding per event. Both instances were faster than the scalar binding in all 22 matched rounds at both widths on each of four engines. The batch caller needs the whole input before it can start. Single events still use the scalar API.

[Forward](rows-forward.json) and [reverse](rows-reverse.json) each retain eleven rounds after three warmups. The [runner](rows.js) times 4,194,304 readings per sample. It checks every output word against a separately recomputed sum and checks all 64 history slots after each trial. Prepared calls begin after the input copy and borrow the output. Copy calls include staging and return an independent typed array. The scalar comparison also returns an independent array. Setup, reset and verification stay outside all timers.

In the [16 comparisons](#named-batch-results), both instances led in six and lost in eight. Neither tied the best peer. Chromium i64 accounted for both disagreements. For prepared input, instance B took a median of 23.3 ms in the forward run and 5.7 ms in reverse. A took 5.8 and 5.6 ms. The batches used identical bytes. On Node, the middle half of i32 copy times for A ranged from 12.83 to 15.67 ms, compared with 49.93 to 57.76 ms for scalar calls. CPU pressure, throttling and coarse clocks limit the conclusions.

The [builder](rows.py) starts from the same scalar binaries as the [private total comparison](#private-totals). Kern emits the batch entry directly. Each peer gets a [Wasm loop](rows.wat.in) in its own module, the same growable second memory, and matching names and width metadata for the shared JS loader. The builder checks the decoded bodies of all three peer methods after assembling them. This compares the compiled methods with a common calling convention. The [next study](#keeping-state-in-locals-during-a-batch) also lets each peer compiler optimize the loop together with the methods.

The i32 Kern module grew from 430 to 688 bytes. It includes three loops and preserves task fault checks. The peer adapters add one loop for `push`. The [compiler](../../src/wasm.s) uses a single byte cursor for unary calls after checking the row count. In the optimized V8 listings for Kern, C and AssemblyScript, `push` was inlined into the loop. Kern still reads and writes 64-bit ring cells in the i32 build. C and AssemblyScript use 32-bit cells. Zig led the four Firefox cases, and AssemblyScript led or tied for the lead in three WebKit cases.

The [forward pilot](rows-pilot-forward.json) and [reverse pilot](rows-pilot-reverse.json) used 1,048,576 rows. Firefox's timer did not advance for one C++ sample and one Zig sample. We retained both pilot files and increased the length for every language and engine. The tables use only the longer runs.

## Bounding the total after a replacement

In the [rolling sum](../../docs/web/rolling.kn), replacing a reading changes the total by the same amount as the sum of the cells. The [compiler](../../src/wasm_balance.s) now checks every writer and proves that both arithmetic steps fit. It can store the replacement immediately after loading the old reading. V8 on this host loads the cell once and subtracts the saved value. The previous build loaded it again in the subtraction. The [module totals](#private-total-code-size) include the other methods. For `push` alone, V8 emitted 124 instruction bytes for i32 and 120 for i64, down from 160 and 148 at `33f447f`. Zig used 84 and 92. C used 92 and 100. The C and Zig sources have no instance seal.

The [paired results](#private-totals) use the previous SDK at `33f447f`. Both [forward](balance-forward.json) and [reverse](balance-reverse.json) schedules keep eleven rounds after three warmups. The five peer binaries, both Wasm callers and event checks match the earlier studies. Against the previous build, A had 12 lower medians, seven ties and five higher medians. The [duplicate instances](#private-total-controls) had 12 lower, ten tied and two higher.

Against the fastest peer, A led twice, tied four times and trailed 18 times. Both leads came in WebKit i64 and became ties in B. B had one lead, five ties and 18 losses. Its lead in Node shared i32 disappeared in A. CPU and I/O pressure and rising throttle counters affected both runs. The forward run also recorded GPU throttling. These local observations cover one machine. Timer resolution and differences between identical binaries limit what they establish.

The Node i64 Wasm loop improved in 20 of 22 matched rounds for A and 19 for B. For A, the middle 50% of times fell between 3.392 and 3.478 ms, down from 3.623 to 3.766 ms. Chromium's i32 Wasm loop regressed from 4.3 to 4.6 ms for both copies, with 19 slower rounds for A and 20 for B. Chromium i64 Wasm moved in opposite directions for the two copies. Its shared JavaScript caller improved in 22 rounds for A and 21 for B.

The [replacement test](check_balance.mjs) compared 288 generated tasks at both widths with the previous compiler and an independent BigInt model. The 179,803 calls included 498 faults and 2,490 retries after closure. Cases include partial resets, aliases, mismatched indexes, additional writers and capacities near each width limit. Run it from a checkout with history.

```sh
make kern
prior=$(mktemp -d build/total-ref.XXXXXXXX)
git archive 33f447f | tar -x -C "$prior"
make -C "$prior" kern
node bench/web/check_balance.mjs "$prior/kern"
```

## Direct calls to private task methods

The [compiler](../../src/wasm_leaf.s) checks whether a short exported method can call another function or trap outside an explicit guard. If every possible fault has a guard, the method can test the instance seal once and write it only on failure. A Number entry can also sign-extend its parameters directly and check its result before returning. A call from another Kern procedure still needs the full-width method. The [regression tests](../../tests/wasm.mjs) cover implicit traps, mutations before a fault, mixed signatures and both limits on temporary compiler storage.

The [comparison at `33f447f`](#direct-task-entries) uses the SDK at `3d3ecec` as its baseline. The [forward](leaf-forward.json) and [reverse](leaf-reverse.json) runs use the same drivers, peer binaries and verification as the signed arithmetic study below. Over 24 combinations of width, caller and engine, Kern A had 13 lower medians, five ties and six higher medians against its baseline. The [second pair of instances](#direct-entry-controls) had 19 lower, two tied and three higher. Chromium's i64 Wasm loop regressed for both copies. It took longer in 19 of 22 matched rounds for A and 15 of 22 for B.

Against the fastest peer, A led once, tied once and trailed 22 times. B led once, tied four times and trailed 19 times. The one lead moved from WebKit's shared i64 JavaScript caller to its fixed i64 caller. Neither lead held across copies. The host reported CPU and I/O pressure and an increasing throttle counter. Small timing differences and ties are sensitive to timer resolution.

V8 compiled `push` to 160 instruction bytes for i32 and 148 for i64, down from 220 and 192. In both entries the overflow branches now share one failure path. The i32 entry also checks narrowing. Zig used 84 and 92 bytes, and C used 92 and 100. Their sources rely on the window's bounded sum and have no instance seal. The [module totals](#direct-entry-code-size) include initialization and reset. Rebuilding leaves the Wasm disassembly and optimized Node instructions beside each executable in `build/web-bench/numbers` and `build/web-bench/events`.

## Checking signed arithmetic in the rolling sum

The [Kern input](../../docs/web/rolling.kn) rejects values above 65535 with an unsigned comparison. That also rejects negative values. The window starts at zero and every store writes either zero or an accepted reading. The [compiler](../../src/wasm_stream.s) can therefore use a single signed comparison after each subtraction and addition. The [Lean proofs](../../proofs/WasmSigned.lean) establish the arithmetic under the nonnegative operand assumption. The [tests](../../tests/wasm.mjs) exercise invalid guards, aliases, later writes, exhausted proof storage and arithmetic traps.

The [paired run](#signed-overflow-comparisons) compares the SDK at `3d3ecec` against the same source compiled at `3f69ee1`, with five Wasm peers at each width. [Forward](signs-forward.json) and [reverse](signs-reverse.json) each have three warmups and eleven retained rounds. The second schedule reverses the engine, instance creation and per-round call orders. [The runner](signs.js) checks every output word against the sum of the last 64 accepted readings and checks all 64 retained values after each timed loop.

The [Wasm driver](signs.wat.in) imports one precompiled function and calls it once per event. All implementations at a given width use the same driver bytes. It reads from the first half of its memory and writes to the second. Each callee retains its own state. These timings include Wasm calls and array access. They exclude JavaScript calls per reading. The shared and fixed JavaScript loops use the same data and output layout.

The build at `3d3ecec` had a lower pooled median than the previous build in 12 of 24 cases, tied in seven and took longer in five. Against the fastest other language it tied once, in the WebKit i64 Wasm loop, and trailed in 23. Node improved in every case for both copies. Chromium's shared i64 calls took longer in 21 of 22 rounds for A and 20 of 22 for B. The apparently large Chromium i32 Wasm gain for A reversed for B. Firefox's shared i64 median rose from 29 to 32 ms for A and stayed at 28 ms for B. The [duplicate controls](#same-binary-controls), host pressure and timer resolution limit conclusions about speed.

On this host V8 compiled the i32 `push` entry to 220 instruction bytes, down from 244. The full-width entry went from 216 to 192 bytes. Two compare and branch pairs replaced the sign tests with XOR and AND. The optimized code still checks the state seal and the i32 entry still checks result narrowing. Zig's entries used 84 and 92 bytes and C's used 92 and 100. The peer sources use the known range of the data to stay within their arithmetic widths. Browser machine code and other processor architectures were not measured.

## How the Number comparison works

The following Number measurements used the compiler at `3f69ee1`. The signed arithmetic study includes these exact Kern modules as its previous build.

[The harness](numbers.js) sends 1,048,576 signed 32-bit events and stores the result of each call in an Int32Array. It includes the signed endpoints, invalid samples and the limits of the accepted range. Outside the timer it checks every output against a fresh sum of up to 64 readings, then checks every retained sample. [Forward](numbers-forward.json) and [reverse](numbers-reverse.json) use the same inputs, reversing the engine and randomized method orders.

The [builder](events.py) compiles the same [Kern source](../../docs/web/rolling.kn) twice. Only the export widths change. The other languages use 32-bit words throughout, including the ring and total. The builder adjusts the element stride and allocation for [AssemblyScript](events.ts). Even a full window of 65535s sums to just 4,194,240. The C and C++ modules are byte-identical. Differences between their timings illustrate variation within one build.

The [SDK Number binding](../../docs/web/library.mjs) took less time than passing Numbers through the full-width binding and converting its results back to Number in all 88 matched rounds. This comparison concerns JavaScript callers with Number data. It does not explain the Firefox regression in the separate full-width study. Kern trailed the fastest Wasm peer on each engine in both call patterns. In some individual Firefox rounds Kern tied C or C++. Use the [matched counts](#conversions-and-argument-checks) to see where small differences reversed.

WebKit took 54.5 ms for Kern through a shared call site and 11 ms with a dedicated wrapper. Its i32 identity control changed from 58.5 to 9 ms. The call pattern affected every Wasm peer. The identity control can even exceed the rolling sum, so subtracting it from the total would misrepresent the cost of the calculation.

Inspect the generated sources, compiler assembly, Wasm disassembly and optimized Node code in `build/web-bench/numbers`. V8 inlined the checked body into the Number entry. Its 244 bytes of optimized instructions include the seal, checked i64 subtraction and addition, and a signed result check. Zig used 84 bytes and C used 92. Both used a single unsigned input check and 32-bit arithmetic. Rust retained bounds and arithmetic checks in 176 bytes. AssemblyScript used 92 bytes with globals for the cursor and total. These are V8 observations on one host. Other engines' machine code was not inspected.

## How the event test works

[The rolling sum](../../docs/web/rolling.kn) accepts a 16-bit reading or returns −1 for an invalid input without advancing its history. The caller needs the sum immediately for each event. [The harness](events.js) generates the same sequence for every implementation, including both signed i64 extremes, rejected readings, zeros and 65535. An independent JavaScript oracle recomputes each sum from a queue of at most 64 numbers. The harness checks every returned word after every timed loop, all 64 final ages on the direct interfaces, the initial state and reset. All implementations consume and produce BigInt64Array elements. Compilation, instance creation, reset and correctness checks stay outside the timer.

[Forward](events-forward.json) and [reverse](events-reverse.json) each cover three warmups and eleven retained rounds. The second run reverses both the engine order and the deterministic permutation in every round. The producer and observer ran on separate logical CPUs. In both schedules the fastest Wasm peer had a lower median than Kern on Node, Chromium and Firefox. WebKit changed leaders between schedules. Its one millisecond pooled difference is inconclusive. C and C++ produced identical bytes yet their pooled Firefox medians differed by four milliseconds.

The full-width study used the [loader at a801805](history/a801805/library.mjs) and the builder at that revision. The new compiler reduced the Node median from 20.083 to 19.021 ms. The Firefox median rose from 33.5 to 38 ms. Chromium was 0.1 ms slower and WebKit was 1 ms faster. [Longer controls](#rolling-sum-order-controls) used two copies of each build, double the input and a swap of the instantiation order. Both Node copies favored the new compiler in both schedules. Firefox regressed for both copies in the [first control](events-control-forward.json) and split in the [second](events-control-reverse.json). Across all engines the checked SDK took less time in 85 of 88 pairs than [the previous loader](history/a5f7827/library.mjs) on the same module. When results can wait for a full block, batching was faster in all four pooled comparisons.

[The builder](events.py) emits C and C++ from [one source](events.c) and builds [Zig](events.zig), [AssemblyScript](events.ts) and [Rust](../rust/examples/rolling.rs) independently. All expose the same three signed i64 methods. The peer modules need only match the public results. They have different safety costs and may export memory. Kern checks arithmetic and indices and prevents access after a trap. The byte API uses the same Kern push body with an input buffer. It includes little-endian packing, a checked SDK call, owned output and unpacking. The two delivery widths have different latency. This is a single-threaded throughput test with no DOM events, rendering, transport or startup in the timed region.

The C and Zig compilers used one unsigned range check and a mask for the ring index. The Kern example uses the same operations. AssemblyScript used mutable globals for both scalars. The [memory control](events-memory.wat) keeps the cursor and total in linear memory. The [wrapper control](events-wrapper.wat) moves these into two otherwise unused i64 globals. Both are compiler outputs from intermediate builds of the same source, retained in text form. The [6934ee7 control](history/6934ee7/rolling.wat) additionally places the guard inside each procedure that has no internal callers. Its bytes match the module in the [original forward](history/6934ee7/events-forward.json) and [reverse](history/6934ee7/events-reverse.json) runs.

The linker at `a801805` used the upper bound from every write to a private scalar. The cursor starts at zero, resets to zero and otherwise receives a word masked by 63. The linker removed five redundant checks, including both array checks in `push`. The Wasm module shrank from 505 to 447 bytes. V8 compiled `push` to 216 bytes instead of 268. Its running total still has checked subtraction and addition. V8 emitted 92 bytes for Zig's `push` and 100 for C's, both using an AND with 63 for wraparound. Inspect assembly, Wasm text, byte disassembly and optimized V8 code under `build/web-bench/events` after running `python3 bench/web/events.py --build --native`. The V8 dumps describe Node on this machine.

The [differential check](check_ranges.mjs) runs 160 generated tasks against the full-width compiler at `6934ee7`. For a Number method, both builds receive the same signed 32-bit input. The reference driver checks the 64-bit result against the signed 32-bit range and models a closed instance after a fault. It retries the actual exports after every fault. The default checks four combinations of export widths. Add `--all-widths` to test all 64 assignments across the six methods, for 1,228,800 four-call sequences. To repeat the full check, build the reference in an empty directory.

```sh
make kern
prior=$(mktemp -d build/range-ref.XXXXXXXX)
git archive 6934ee7 | tar -x -C "$prior"
make -C "$prior" kern
node bench/web/check_ranges.mjs "$prior/kern" --all-widths
```

## A full application in a worker

[Rune Paint](../../rune/paint) runs as a checked Kern byte stream. [The runner](paint.py) compiles the renderer and a linear blur probe from source. Each runtime checks 411 scenes, 24 floating-point blur cases and 125 malformed inputs. Correct outputs must match both the byte count and SHA-256 of the existing fixtures. Malformed inputs must return status 64 without output or a trap. The largest texture test reads the last texel in a 2048 × 2048 atlas.

[All samples](paint.json) include a fresh instance, memory growth, input copy and output copy. Browser runs also include posting to a worker and transferring the result back. Node calls the wrapper directly. [The timer](paint.js) excludes compilation, worker setup, hashing, decoding fixtures and displaying the image. After checking the corpus it rotates five scenes for three warmups and 15 recorded rounds, verifying each frame outside the timer. The one build time per module is diagnostic only.

The renderer reserves 195,536,016 bytes of address space for its buffers and tables before input and output. Resident memory was not measured. The table reports a monitored run on CPU 2. The monitor flagged CPU pressure and both CPU and GPU throttling. The [previous run on CPU 8](history/a1c4c40/paint.json) and [unmonitored pilot on CPU 27](paint-pilot.json) checked the same outputs. No peer implementation ran this application. The six-language frame comparison below measures a separate shader.

## Moving data to a worker

For bytes already in memory, **transferring ownership beat cloning** in all three browsers on this host. The caller loses access to a transferred ArrayBuffer. Both paths still copy the input into Wasm memory. Running on the calling thread avoids messaging but can block the page.

For a Blob, Chromium and Firefox were quickest when the caller buffered the Blob and transferred the resulting ArrayBuffer. Sending the Blob to the worker was quicker than relaying individual chunks in both browsers. In WebKit the worker could not read the cloned Blob, so all 72 sends used the SDK fallback. Buffering, explicit chunks and the fallback all took 67 ms per block in WebKit.

The [runner](transport.py) loads one compiled counter in each browser. [Each block](transport.js) times four successive 8 MiB inputs. It includes file reads for the Blob paths, worker messaging where applicable, copying into a fresh instance, execution and returning the eight-byte count. It excludes compilation, worker startup, creating the input and verifying the output. The Blob data starts in memory. This does not measure disk speed or peak memory.

[All 15 rounds](transport.json) keep their order and outliers. Each browser checked 432 results including three warmups. An [earlier run](transport-first.json) covered five paths before direct Blob support. The [first](history/0f89b78/transport.json), [second](history/a1c4c40/transport.json) and [third](history/9a71f46/transport.json) runs with direct Blob support and the latest run include WebKit's fallback. The latest run used CPU 2 under CPU pressure and throttling. This comparison measures Kern SDK choices on one laptop.

## Counting lines in a file

The [direct Kern program](../../examples/linecount.kn) copies a JavaScript view into a declared input buffer once. The [reader variant](copied.kn) copies those bytes again through `read`. With [64 KiB chunks](files.json) the direct path used 128 KiB of Wasm memory and the reader used 192 KiB. With [4 KiB chunks](files-4k.json) both used 128 KiB. Browser buffers, code, stacks and process memory are additional.

`Kern SIMD` uses `push` and `Kern consume` calls the same binary with `consume`. The latter skips creating a result object and empty array when a successful step produces no output. Both paths check the returned status and the final result. See [paired round counts](#calls-with-no-output) for the spread behind each median.

With inputs already in memory, `consume` had a lower median in seven of eight comparisons and tied once. With a 4 KiB limit, it beat `push` in 15 of 15 rounds in Node and 13 in Chromium. On repeated file reads, `consume` had a lower median in six cases, tied once and took longer once. The [64 KiB](files.json) and [4 KiB](files-4k.json) files include the number of chunks per pass.

- [Build and input](files.py) uses a 16 MiB deterministic binary file containing 65,971 newline bytes. The harness verifies its digest before timing. Each engine starts with a warm file and compiled modules. The file test reads the entire file once per sample. The resident test processes the same bytes from memory four times per sample.
- [The runner](files.js) uses the original Wasm exports. Each pass includes fresh instantiation, input copies, calls on slices up to the selected cap and finalizing the count. All Kern variants keep the running total and checked arithmetic inside Wasm. The other five Wasm languages use their compiled counters from the byte test with JavaScript adding the totals. A plain JavaScript loop runs without a Wasm copy. C and C++ produced identical binaries. The size of a browser read can vary independently of the cap.
- A Python byte count checks every answer outside the timer. Three warmups precede 15 measured blocks with shuffled implementations. The [initial run](files-first.json) measured the reader under the label Kern SIMD before the direct path existed. The [next run](history/0f89b78/files.json) added direct input. The [earlier SDK](history/a1c4c40/files.json) predates the linker and JavaScript changes. The [64 KiB](history/9a71f46/files.json) and [4 KiB](history/9a71f46/files-4k.json) runs at `9a71f46` used the former SIMD loop. The [last SDK](history/d008075/files.json) and current SDK use the same counter modules. Earlier trials used CPU 2. The current trials used CPU 27 with observation on CPU 26 under CPU pressure, throttling and I/O pressure. This test cannot establish cold disk performance or a language-wide ranking.

## Conversion study

[Convert CRLF pairs to LF](../../examples/normalize.kn) without changing isolated carriage returns or any other bytes. Every implementation carries state across 64 KiB chunks and flushes at end of input. The Kern program is unchanged from `d008075`. The [new entry](codegen.md#returning-an-input-slice) can return an input slice when the last write supplies all the output. The [previous SIMD module](history/d008075/normalize.wat) always copied to the output area. Reassembling it reproduces its [SDK bytes](history/d008075/footprint.json).

The [first study](history/c43dc7b/normalize-forward.json) introduced direct input and SIMD. The [second](history/f4e7df9/normalize-forward.json) changed pattern search. Both used 2 MiB dense inputs. The [third](history/d008075/normalize-forward.json) introduced [in-place compaction](codegen.md#compacting-adjacent-matches) and raised dense input to 8 MiB for every implementation to reduce timer effects. The report verifies the archived schedules and [earlier SDK source](history/d008075/chunks.mjs) separately.

- [The runner](normalize.js) starts with compiled modules and resident inputs. Each sample includes instantiation, memory growth when needed, input copies, processing, independent output copies and the final flush. Both Kern versions use the same current SDK, which selects the optional entry when present. Other Wasm programs use custom wrappers with disjoint input and output. JavaScript reads the original views. File I/O, workers and external sinks are outside the timer.
- [Fixtures](normalize.py) repeat 128 KiB tiles. LF and CRLF have lines of 8 to 152 payload bytes. Binary uses seeded random bytes. Dense repeats two pairs, an isolated CR and binary data every eight bytes. Except for LF, each tile forces a pair across the chunk boundary and ends in CR. The harness checks concatenated output against Python byte replacement outside the timer. Across the main trials and controls, including warmups, first use and boundary cases, it checked 64,463,308,208 output bytes across 6,136 results.
- [Forward](normalize-forward.json) and [reverse](normalize-reverse.json) each use three warmups and 11 measured rounds per case. The second reverses runtime, workload and starting implementation order before deterministic shuffles. Against the previous compiler, the SIMD medians pooled across both orders were lower in 11 cases and tied in five at the displayed precision. Node LF fell from 3.192 to 2.729 ms. AssemblyScript took 3.147 ms. In the reverse Firefox binary run, C and Zig took 2 ms and Kern took 3 ms. No paired scalar baseline was measured.
- [Longer controls](#longer-converter-controls) repeat the same tile four times as often and include two identical copies of each version. Pooling both copies and both orders gives 44 observations per version and case. The new median was lower in ten cases, tied in four and higher in two. Chromium LF rose from 20.850 to 21.750 ms and Node dense from 14.699 to 14.814 ms. Identical copies sometimes differed by more than the change between versions.
- All four runs used CPU 27 with observation on CPU 26. All saw CPU pressure and rising throttle counters. All except the forward control also saw I/O pressure. Energy coverage was incomplete. These are local exploratory timings. Browser clocks, host load and the spread between identical C and C++ modules limit confidence in small differences. First-use times can include cache effects. Linear memory excludes host buffers, code and other runtime allocations.

## Record study

[This program](record.kn) counts occurrences of the first byte in each 64-byte record. The checked module shrank from **1,209 to 680 bytes**. [The new compiler](codegen.md#short-fields-with-a-known-width) emits four vector loads directly in the procedure. A variable length still uses the general counter.

- [Full program](#counting-fixed-records-in-a-full-kern-program). Each block creates 12 fresh instances from a compiled module. It includes memory growth, copying 256 KiB in, running the task and copying 4,096 results out per instance. The timer stops before checking every byte. The two versions alternate which runs first. Node had lower medians with the change in both trials. The direction reversed in Chromium and Firefox. WebKit improved once and tied once.
- [Calls](#calling-a-counter-from-javascript-or-wasm). The six compilers receive the same fixed width in their source, then the variable versions receive 64 at runtime or every length from 0 to 127. The [build script](records.py) extracts the probe and any required helper. It compares the disassembly after adding a common interface. The [old Kern module](history/99c53c5/record.wat) needs one helper index remapped. Kern checks the key and slice. The peers have different contracts. C and C++ produced identical binaries.
- [One call per row](records.js) and [one call per block](records.wat) use the same instances, input memory, row order and 32-bit output array. Both include calculating the address, width and key. The rows repeat all 16 start offsets and 256 keys. The mixed case crosses those with all 128 widths twice. Independent histograms check every answer, including warmups. This compares two calling patterns. Subtracting the times would also capture differences in loop optimization and inlining.
- [First schedule](records-normal.json) and [reversed schedule](records-reversed.json). Each workload starts a fresh process or browser. Each runtime keeps 15 shuffled blocks after three warmups per schedule. The second run reverses workload and driver order before applying the same shuffle. The full-program test always alternates calls the same way. In the [pilot](records-first.json), two Firefox samples rounded to zero. WebKit times also changed sharply after switching call targets. The pilot used half as many rows and kept the runtime across workloads. It is excluded from the tables.
- Both runs used logical CPU 27 at low priority with the observer on CPU 26. Both saw CPU pressure and rising throttle counters. The first also recorded GPU throttling and I/O pressure. Energy coverage was incomplete. Browser clocks can round an entire sample to milliseconds. The full runs checked 5,751,963,648 answers including warmups. Host process traces stay local.

## Counting bytes

The [matched comparison](#matched-reduction-in-kern-and-clang) gives C and C++ the same 504-vector grouping as Kern. Kern had the lowest median at 1 MiB in all four runtimes, in both schedules. At 64 bytes the paired Clang implementation led in Node and Chromium. AssemblyScript led in Firefox in one schedule and tied in the other. The 64-byte path skips the bulk loop in all three paired implementations.

[This additional run](count-matched.json) covers five drivers from four languages. It preserves the [six-language study](#repeating-the-same-byte-counters) below. It ran at low priority on CPU 27 with different call targets and a different schedule. CPU pressure, I/O pressure and increasing throttle counters limit the conclusions. Compare implementations within each study. The [machine code](codegen.md#matching-the-clang-algorithm) shows the differences that remained.

In the six-language study across six sizes and four runtimes, Kern SIMD had a lower median than the fastest peer in **13 cases, tied in 10 and trailed in one**. Firefox took 5 ms at 64 bytes against 4 ms for the fastest peer. Node's 64-byte margin was 0.019 ms across 524,288 calls. A single timer tick separated WebKit's medians at 65,536 bytes. These are comparisons of observed medians on one machine.

The new loop [widens pairs of byte counters](codegen.md#reducing-the-cost-of-long-scans) every 8,064 bytes and extracts the total once per slice. The [first](count-pair.json), [second](count-pair2.json) and [third](count-pair3.json) trials compare the two compilers directly, both [with a fresh allocation](#paired-counters-with-0-prior-memories) and [after eight earlier allocations](#paired-counters-with-8-prior-memories). Each result includes the caller, the checks and the loop. The two-implementation test uses fewer call targets than the full language test, so compare times only within a given test.

On Node at 1 MiB the new counter took 2.927 ms per block against 2.995 ms for the previous compiler. It took less time in 44 of 45 paired rounds with a fresh allocation. On Chromium the medians were 3.000 and 3.100 ms. In WebKit at 64 bytes the median increased from 5 to 6 ms. Firefox at 1 MiB went from 7 to 8 ms.

The [swap control](#counter-swap-controls) tested the last two cases with the implementations in either position and with two identical copies. It used one longer run of 45 rounds per arrangement. Both WebKit versions took 6 ms at 64 bytes and both Firefox versions took 3 ms at 1 MiB in either position. The earlier paired results remain in the record. The direction of those performance changes is uncertain. CPU pressure and rising throttle counters affected every run. Some runs also reported I/O pressure or GPU throttling.

**Construction order affected the old comparison.** The [earlier fixed](history/fa835b3/count.json) and [rotating](history/fa835b3/count-offsets.json) runs kept a private memory for every driver. Kern was last to get one. With the same instructions and one input memory for everyone, five WebKit losses became ties in the [fixed](history/9a71f46/count.json) and [rotating](history/9a71f46/count-offsets.json) repeats. The [controlled test](#does-allocation-order-matter) isolates the effect more closely.

The [control](allocation.py) alternates eight copies each of the same Kern and C binaries, then reverses their construction order with an identical timed schedule. In WebKit at 1 MiB, the first eight instances in the separate-memory run took 3 ms per block for Kern and 4 ms for C. The last eight took 5 and 6 ms respectively. The occupied run first retains eight other memories to simulate an already busy browser. [Instruction traces](codegen.md#memory-allocation-in-webkit) show a different load sequence. The threshold can vary across platforms and versions. The [previous control](history/9a71f46/allocation.json) checked the same layouts with the previous loop.

The [fixed run](count.json) starts three bytes past a 16-byte boundary. The [rotating run](count-offsets.json) cycles through all 16 offsets with a different input seed. The tables show median milliseconds for one block of repeated calls on resident memory. Call counts vary by size. The timer includes JavaScript calls, computing the pointer and key and storing answers. It excludes loading, allocating, copying data into the module and checking results.

- [Kern](count.kn), [C and C++](count.c), [Rust](../rust/src/lib.rs), [Zig](count.zig) and [AssemblyScript](count.ts) count a selected byte. [The build](count.py) puts each compiled function behind the same i32 interface. Kern still converts to i64 and checks the slice and key. Driver size includes the wrapper and the memory import. The [input adapter](counter_memory.py) replaces only the memory declaration. It verifies that the function bodies, type, function and export sections remain byte identical. Each counter receives the same ordinary, unshared 18-page WebAssembly.Memory object. The harness checks object identity, capacity and input contents. The full Kern program reads in 64 KiB chunks and counts newlines.
- Plain names use ordinary source. C, C++, Rust and Zig allow autovectorization. The vector column records actual vector instructions. SIMD rows request them explicitly. C and C++ also have a wide loop that batches up to 248 vectors before widening, plus an aligned variant that handles the prefix and suffix like Kern. Rust uses a safe slice iterator. There is no hand-tuned Rust SIMD entry.
- [The runner](count.js) checks original modules and isolated functions against independent histograms. It varies the key, shuffles each block, keeps 15 rounds after three warmups and checks every timed result. Each runtime makes 17,775,390 checks in the fixed run and 178,208,286 in the rotating run.
- Each C and C++ pair produced the same driver bytes. Their timing differences illustrate noise. The summary compares Kern against the lowest other median, even when that gives identical drivers two chances. Browser timers can round a whole block to a few milliseconds.
- Both runs used CPU 2 on one laptop. Both recorded CPU pressure and rising throttle counters. The fixed run also recorded GPU throttling. In the earlier Chromium control, 3.699999999 and 3.700000003 ms both represent 3.700 ms at the precision used for ranking. The raw records retain the original readings. These ranks describe these runs only. A repeat on a quiet second machine is still needed.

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
| Clamp | 0.427 | 0.301 | 146 | 245 |
| Median | 0.938 | 0.959 | 290 | 582 |
| Between | 0.763 | 0.669 | 260 | 520 |
| Mask | 0.744 | 0.716 | 259 | 501 |

## SDK module sizes

Bytes per Wasm module, including every export. Gzip uses level 9 on each module separately. Zero means the earlier SDK omitted the module.

| Module | a1c4c40 | Current | Change | Previous gzip | Current gzip |
| --- | ---: | ---: | ---: | ---: | ---: |
| colors-batch.wasm | 0 | 586 | 586 | 0 | 356 |
| colors.wasm | 0 | 211 | 211 | 0 | 178 |
| columns-chunks-vector.wasm | 0 | 2350 | 2350 | 0 | 1158 |
| columns-chunks.wasm | 0 | 1342 | 1342 | 0 | 698 |
| count-vector.wasm | 1227 | 1319 | 92 | 701 | 695 |
| count.wasm | 950 | 864 | -86 | 551 | 511 |
| filters-batch-simd.wasm | 0 | 2589 | 2589 | 0 | 962 |
| filters-batch-u8-simd.wasm | 0 | 2653 | 2653 | 0 | 946 |
| filters-batch-u8.wasm | 0 | 1286 | 1286 | 0 | 498 |
| filters-batch.wasm | 0 | 1347 | 1347 | 0 | 547 |
| linecount-chunks-vector.wasm | 1345 | 1433 | 88 | 781 | 771 |
| linecount-chunks.wasm | 1068 | 978 | -90 | 628 | 587 |
| normalize-chunks-vector.wasm | 0 | 3455 | 3455 | 0 | 1312 |
| normalize-chunks.wasm | 919 | 1126 | 207 | 541 | 702 |
| paint-compact.wasm | 64395 | 63247 | -1148 | 19880 | 19738 |
| paint.wasm | 64412 | 63264 | -1148 | 19893 | 19753 |
| points-batch-preserve-simd.wasm | 0 | 1814 | 1814 | 0 | 743 |
| points-batch-preserve.wasm | 0 | 878 | 878 | 0 | 416 |
| points-batch-simd.wasm | 0 | 1770 | 1770 | 0 | 725 |
| points-batch.wasm | 0 | 834 | 834 | 0 | 401 |
| points.wasm | 0 | 394 | 394 | 0 | 250 |
| ripples-relaxed.wasm | 0 | 2630 | 2630 | 0 | 1408 |
| ripples-simd.wasm | 0 | 2617 | 2617 | 0 | 1394 |
| ripples.wasm | 507 | 507 | 0 | 378 | 378 |
| rolling-batch-i64-opt-simd.wasm | 0 | 2498 | 2498 | 0 | 972 |
| rolling-batch-i64-opt.wasm | 0 | 1546 | 1546 | 0 | 742 |
| rolling-batch-opt-simd.wasm | 0 | 2191 | 2191 | 0 | 975 |
| rolling-batch-opt.wasm | 0 | 1627 | 1627 | 0 | 798 |
| rolling-batch.wasm | 0 | 778 | 778 | 0 | 477 |
| rolling-i32.wasm | 0 | 430 | 430 | 0 | 314 |
| rolling.wasm | 0 | 363 | 363 | 0 | 275 |
| utf8-chunks-vector.wasm | 1469 | 1377 | -92 | 774 | 745 |
| utf8-chunks.wasm | 1437 | 1345 | -92 | 756 | 728 |
| utf8-vector.wasm | 1433 | 1341 | -92 | 748 | 719 |
| utf8.wasm | 1401 | 1309 | -92 | 731 | 702 |
| vectors-batch-simd.wasm | 0 | 788 | 788 | 0 | 473 |
| vectors-batch.wasm | 0 | 458 | 458 | 0 | 309 |
| vectors.wasm | 0 | 241 | 241 | 0 | 195 |
| Total | 140563 | 175786 | 35223 | 46362 | 63551 |

## Machine code in the SDK

Node v26.14.0 on x86_64 with V8 14.6.202.34-node.58. Each pair shows a1c4c40 then the current SDK. Bytes cover the optimized instruction regions of all defined functions. The last two columns repeat the measurement with Wasm inlining disabled.

| Module | Functions before | After | Bytes before | After | No inlining before | After |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| colors-batch.wasm | 0 | 9 | 0 | 2096 | 0 | 1584 |
| colors.wasm | 0 | 4 | 0 | 420 | 0 | 496 |
| columns-chunks-vector.wasm | 0 | 6 | 0 | 6920 | 0 | 5372 |
| columns-chunks.wasm | 0 | 7 | 0 | 5792 | 0 | 3364 |
| count-vector.wasm | 6 | 5 | 4628 | 3884 | 3956 | 3228 |
| count.wasm | 6 | 5 | 3380 | 3068 | 2708 | 2412 |
| filters-batch-simd.wasm | 0 | 22 | 0 | 8876 | 0 | 7764 |
| filters-batch-u8-simd.wasm | 0 | 20 | 0 | 8320 | 0 | 7300 |
| filters-batch-u8.wasm | 0 | 20 | 0 | 4492 | 0 | 3104 |
| filters-batch.wasm | 0 | 22 | 0 | 4784 | 0 | 3264 |
| linecount-chunks-vector.wasm | 7 | 6 | 5032 | 4296 | 4044 | 3320 |
| linecount-chunks.wasm | 7 | 6 | 3784 | 3480 | 2796 | 2504 |
| normalize-chunks-vector.wasm | 0 | 9 | 0 | 5340 | 0 | 3912 |
| normalize-chunks.wasm | 7 | 9 | 2808 | 5136 | 2148 | 2904 |
| paint-compact.wasm | 150 | 150 | 208852 | 208252 | 123044 | 121316 |
| paint.wasm | 150 | 150 | 208924 | 208256 | 123044 | 121316 |
| points-batch-preserve-simd.wasm | 0 | 10 | 0 | 4408 | 0 | 3672 |
| points-batch-preserve.wasm | 0 | 10 | 0 | 2692 | 0 | 1744 |
| points-batch-simd.wasm | 0 | 10 | 0 | 4408 | 0 | 3672 |
| points-batch.wasm | 0 | 10 | 0 | 2692 | 0 | 1736 |
| points.wasm | 0 | 6 | 0 | 432 | 0 | 480 |
| ripples-relaxed.wasm | 0 | 3 | 0 | 8948 | 0 | 7940 |
| ripples-simd.wasm | 0 | 3 | 0 | 8980 | 0 | 7876 |
| ripples.wasm | 3 | 3 | 1092 | 1092 | 1092 | 1092 |
| rolling-batch-i64-opt-simd.wasm | 0 | 9 | 0 | 5108 | 0 | 4408 |
| rolling-batch-i64-opt.wasm | 0 | 9 | 0 | 4156 | 0 | 3456 |
| rolling-batch-opt-simd.wasm | 0 | 9 | 0 | 5928 | 0 | 4820 |
| rolling-batch-opt.wasm | 0 | 9 | 0 | 4672 | 0 | 3564 |
| rolling-batch.wasm | 0 | 9 | 0 | 3216 | 0 | 2108 |
| rolling-i32.wasm | 0 | 6 | 0 | 1240 | 0 | 904 |
| rolling.wasm | 0 | 6 | 0 | 1216 | 0 | 856 |
| utf8-chunks-vector.wasm | 9 | 8 | 5868 | 5552 | 3468 | 3148 |
| utf8-chunks.wasm | 9 | 8 | 5832 | 5516 | 3432 | 3112 |
| utf8-vector.wasm | 9 | 8 | 5184 | 5408 | 3396 | 3076 |
| utf8.wasm | 9 | 8 | 5148 | 5372 | 3360 | 3040 |
| vectors-batch-simd.wasm | 0 | 6 | 0 | 2140 | 0 | 1744 |
| vectors-batch.wasm | 0 | 6 | 0 | 1260 | 0 | 848 |
| vectors.wasm | 0 | 4 | 0 | 208 | 0 | 256 |
| Total | 372 | 610 | 460532 | 568056 | 276488 | 356712 |

## Canvas frame delivery

Median milliseconds per frame on Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Each block draws 32 changing 960 × 400 frames and reads back the last canvas once. Each order retains 11 blocks after three warmups. The comparison uses unrounded pooled medians. Lower is faster.

| Runtime | Kern SIMD | C | C++ | Rust | Zig | AssemblyScript | Fastest peer | Kern vs peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Chromium | 0.4031 | 0.4453 | 0.4312 | 0.4016 | 0.4453 | 0.4406 | Rust | higher |
| Firefox | 0.3125 | 0.3281 | 0.3125 | 0.3125 | 0.3125 | 0.3281 | C++, Rust, Zig | tied |
| WebKit | 0.3750 | 0.3750 | 0.3750 | 0.3750 | 0.3750 | 0.3438 | AssemblyScript | higher |

### Preparing a local frame

Prepared and Copy reuse the pixel view and ImageData in separate instances. Fresh constructs both for every frame. Counts show faster, equal and slower blocks for Prepared.

| Runtime | Prepared | Fresh | Copy | vs Fresh | vs Copy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chromium | 0.4031 | 0.3734 | 0.3766 | 6/0/16 | 11/1/10 |
| Firefox | 0.3125 | 0.3125 | 0.3125 | 5/9/8 | 5/11/6 |
| WebKit | 0.3750 | 0.3906 | 0.3750 | 10/8/4 | 4/12/6 |

### Returning a frame from a worker

Both paths use the same Kern module and one request per frame. Counts show faster, equal and slower blocks for the bitmap path.

| Runtime | RGBA bytes | ImageBitmap | Bitmap vs bytes |
| --- | ---: | ---: | ---: |
| Chromium | 1.3250 | 1.3109 | 13/0/9 |
| Firefox | 1.1094 | 2.0156 | 0/0/22 |
| WebKit | 0.8125 | 0.8750 | 3/3/16 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct. These observations lack independent acceptance.

### First canvas run

The first worker used a default 2D context. Each block also contained 32 frames. Only the worker canvas option changed between the two complete studies. Compare implementations within each run to account for variation over time.

| Runtime | Kern SIMD | C | C++ | Rust | Zig | AssemblyScript | Kern fresh | Kern copy | Worker bytes | Worker bitmap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Chromium | 0.3203 | 0.3562 | 0.3531 | 0.3609 | 0.3531 | 0.3641 | 0.3172 | 0.3172 | 1.0609 | 1.0453 |
| Firefox | 0.3438 | 0.3125 | 0.3125 | 0.2812 | 0.3125 | 0.3125 | 0.3125 | 0.3125 | 1.0469 | 1.9062 |
| WebKit | 0.3750 | 0.3750 | 0.3750 | 0.3750 | 0.3750 | 0.3438 | 0.3750 | 0.3750 | 1.1562 | 50.7344 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct.

### Bitmap delivery alternatives

The follow-up uses 8 frames per block and a new worker per route. It uses the same renderer and final readback. The smaller blocks make timer resolution more visible. Compare routes within this run.

| Runtime | Bytes | Canvas | Read hint | Worker image | Main image |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chromium | 1.2437 | 1.2500 | 1.2500 | 1.9000 | 2.6250 |
| Firefox | 1.1250 | 2.0000 | 2.0000 | 2.0000 | 2.6250 |
| WebKit | 1.1875 | 48.5000 | 1.0000 | 31.7500 | 15.8750 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct. These observations lack independent acceptance.

## Four-vector results

Kern SIMD and five peers process up to 16 pixels per step and reuse the final row. 15bc956 and the Lane entries process four pixels per step. The Quotient and Span entries retain two earlier loops. All 20 peer builds compete for the lowest median.

Median milliseconds per frame on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Lower is faster. Each cell uses 11 blocks of 120 frames (600 at 48,000 × 8) in each of two orders, after three warmup blocks per order. The comparison uses unrounded medians. The copy loads identical Kern bytes. C and C++ also share identical bytes.

| Size | Engine | Kern SIMD | 15bc956 | C | C++ | Rust | Zig | AssemblyScript | Lane C | Lane C++ | Lane Rust | Lane Zig | Lane AssemblyScript | Quotient C | Quotient C++ | Quotient Rust | Quotient Zig | Quotient AssemblyScript | Span C | Span C++ | Span Rust | Span Zig | Span AssemblyScript | Kern copy | Kern SIMD vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 0.1118 | 0.1165 | 0.1592 | 0.1537 | 0.1530 | 0.1566 | 0.2791 | 0.2698 | 0.2750 | 0.2752 | 0.2740 | 0.2762 | 0.3045 | 0.3026 | 0.3047 | 0.3002 | 0.3774 | 0.3859 | 0.3753 | 0.3879 | 0.3800 | 0.4516 | 0.1148 | lower |
| 960 × 400 | Chromium | 0.1083 | 0.1075 | 0.1483 | 0.1483 | 0.1488 | 0.1467 | 0.1575 | 0.1483 | 0.1483 | 0.1492 | 0.1492 | 0.1729 | 0.2117 | 0.2117 | 0.2129 | 0.2108 | 0.2483 | 0.2817 | 0.2808 | 0.2908 | 0.2783 | 0.3154 | 0.1075 | lower |
| 960 × 400 | Firefox | 0.1083 | 0.1083 | 0.1083 | 0.1083 | 0.1083 | 0.1083 | 0.1083 | 0.1167 | 0.1167 | 0.1250 | 0.1167 | 0.1083 | 0.2167 | 0.2167 | 0.1833 | 0.2250 | 0.2292 | 0.2500 | 0.2542 | 0.2500 | 0.3167 | 0.2417 | 0.1083 | tied |
| 960 × 400 | WebKit | 0.1333 | 0.1667 | 0.1583 | 0.1625 | 0.1667 | 0.1625 | 0.1333 | 0.1667 | 0.2000 | 0.1750 | 0.2083 | 0.1583 | 0.2750 | 0.2750 | 0.4583 | 0.2750 | 0.2417 | 0.2917 | 0.2917 | 0.5167 | 0.3250 | 0.2750 | 0.1333 | tied |
| 1535 × 250 | Node | 0.0830 | 0.0841 | 0.1117 | 0.1118 | 0.1136 | 0.1121 | 0.1859 | 0.1870 | 0.1870 | 0.1887 | 0.1326 | 0.1901 | 0.2043 | 0.2042 | 0.2043 | 0.2035 | 0.2479 | 0.2539 | 0.2539 | 0.2556 | 0.2545 | 0.2943 | 0.0831 | lower |
| 1535 × 250 | Chromium | 0.0833 | 0.0833 | 0.1117 | 0.1117 | 0.1142 | 0.1113 | 0.1183 | 0.1121 | 0.1125 | 0.1142 | 0.1042 | 0.1275 | 0.1546 | 0.1550 | 0.1575 | 0.1550 | 0.1775 | 0.2000 | 0.2000 | 0.2075 | 0.1983 | 0.2225 | 0.0833 | lower |
| 1535 × 250 | Firefox | 0.0833 | 0.0833 | 0.0833 | 0.0833 | 0.0833 | 0.0833 | 0.0833 | 0.0917 | 0.0917 | 0.1000 | 0.1000 | 0.0833 | 0.1583 | 0.1583 | 0.1333 | 0.1667 | 0.1583 | 0.1750 | 0.1750 | 0.1750 | 0.2167 | 0.1750 | 0.0833 | tied |
| 1535 × 250 | WebKit | 0.1000 | 0.1250 | 0.1167 | 0.1167 | 0.1250 | 0.1167 | 0.1000 | 0.1250 | 0.1417 | 0.1333 | 0.1333 | 0.1250 | 0.2000 | 0.2000 | 0.3250 | 0.2000 | 0.1750 | 0.2083 | 0.2083 | 0.3583 | 0.2333 | 0.2000 | 0.1000 | tied |
| 2400 × 160 | Node | 0.0679 | 0.0679 | 0.0867 | 0.0866 | 0.0884 | 0.0869 | 0.1334 | 0.1342 | 0.1338 | 0.1348 | 0.0997 | 0.1360 | 0.1442 | 0.1442 | 0.1444 | 0.1436 | 0.1731 | 0.1751 | 0.1756 | 0.1783 | 0.1760 | 0.2017 | 0.0676 | lower |
| 2400 × 160 | Chromium | 0.0675 | 0.0683 | 0.0863 | 0.0867 | 0.0867 | 0.0858 | 0.0892 | 0.0867 | 0.0867 | 0.0867 | 0.0808 | 0.0962 | 0.1125 | 0.1117 | 0.1142 | 0.1117 | 0.1267 | 0.1400 | 0.1400 | 0.1458 | 0.1400 | 0.1550 | 0.0683 | lower |
| 2400 × 160 | Firefox | 0.0667 | 0.0667 | 0.0667 | 0.0708 | 0.0667 | 0.0667 | 0.0667 | 0.0750 | 0.0667 | 0.0750 | 0.0750 | 0.0667 | 0.1167 | 0.1167 | 0.1000 | 0.1167 | 0.1167 | 0.1250 | 0.1250 | 0.1250 | 0.1500 | 0.1250 | 0.0667 | tied |
| 2400 × 160 | WebKit | 0.0833 | 0.0917 | 0.0917 | 0.0917 | 0.1000 | 0.0917 | 0.0750 | 0.0917 | 0.1083 | 0.1083 | 0.1000 | 0.0917 | 0.1417 | 0.1417 | 0.2333 | 0.1417 | 0.1250 | 0.1417 | 0.1417 | 0.2500 | 0.1583 | 0.1417 | 0.0750 | higher |
| 48000 × 8 | Node | 0.0450 | 0.0492 | 0.0458 | 0.0455 | 0.0460 | 0.0457 | 0.0481 | 0.0523 | 0.0523 | 0.0527 | 0.0523 | 0.0542 | 0.0524 | 0.0525 | 0.0528 | 0.0526 | 0.0538 | 0.0529 | 0.0524 | 0.0528 | 0.0525 | 0.0542 | 0.0445 | lower |
| 48000 × 8 | Chromium | 0.0460 | 0.0515 | 0.0474 | 0.0468 | 0.0463 | 0.0467 | 0.0467 | 0.0519 | 0.0517 | 0.0517 | 0.0513 | 0.0526 | 0.0526 | 0.0524 | 0.0518 | 0.0513 | 0.0528 | 0.0517 | 0.0515 | 0.0524 | 0.0514 | 0.0539 | 0.0464 | lower |
| 48000 × 8 | Firefox | 0.0450 | 0.0500 | 0.0450 | 0.0450 | 0.0450 | 0.0458 | 0.0450 | 0.0492 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0492 | 0.0450 | tied |
| 48000 × 8 | WebKit | 0.0450 | 0.0550 | 0.0467 | 0.0467 | 0.0567 | 0.0467 | 0.0450 | 0.0517 | 0.0517 | 0.0667 | 0.0517 | 0.0467 | 0.0500 | 0.0500 | 0.0667 | 0.0483 | 0.0500 | 0.0483 | 0.0483 | 0.0667 | 0.0483 | 0.0467 | 0.0450 | tied |

### Paired loop blocks

Counts of blocks where Kern SIMD was faster, tied or slower in the same round.

| Size | Engine | 15bc956 | C | C++ | Rust | Zig | AssemblyScript | Lane C | Lane C++ | Lane Rust | Lane Zig | Lane AssemblyScript | Quotient C | Quotient C++ | Quotient Rust | Quotient Zig | Quotient AssemblyScript | Span C | Span C++ | Span Rust | Span Zig | Span AssemblyScript | Kern copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 10/0/12 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/0/12 |
| 960 × 400 | Chromium | 6/1/15 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 6/9/7 |
| 960 × 400 | Firefox | 8/7/7 | 7/6/9 | 5/8/9 | 5/5/12 | 4/8/10 | 4/12/6 | 12/2/8 | 14/4/4 | 22/0/0 | 10/6/6 | 10/5/7 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 6/9/7 |
| 960 × 400 | WebKit | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 3/10/9 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 5/7/10 |
| 1535 × 250 | Node | 12/0/10 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/0/12 |
| 1535 × 250 | Chromium | 6/7/9 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 8/9/5 |
| 1535 × 250 | Firefox | 2/10/10 | 4/11/7 | 3/12/7 | 7/7/8 | 4/13/5 | 6/8/8 | 7/11/4 | 11/8/3 | 20/2/0 | 18/3/1 | 8/9/5 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 7/9/6 |
| 1535 × 250 | WebKit | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 3/15/4 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 5/14/3 |
| 2400 × 160 | Node | 14/0/8 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 7/0/15 |
| 2400 × 160 | Chromium | 9/3/10 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 11/6/5 |
| 2400 × 160 | Firefox | 5/11/6 | 4/9/9 | 8/9/5 | 5/10/7 | 5/12/5 | 5/10/7 | 7/10/5 | 7/7/8 | 17/4/1 | 15/6/1 | 5/10/7 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 6/10/6 |
| 2400 × 160 | WebKit | 22/0/0 | 22/0/0 | 21/1/0 | 22/0/0 | 22/0/0 | 3/11/8 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 21/1/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 4/12/6 |
| 48000 × 8 | Node | 21/0/1 | 18/0/4 | 17/0/5 | 18/0/4 | 18/0/4 | 20/0/2 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 8/0/14 |
| 48000 × 8 | Chromium | 21/0/1 | 17/0/5 | 15/0/7 | 15/0/7 | 14/1/7 | 15/0/7 | 21/0/1 | 20/0/2 | 21/0/1 | 19/0/3 | 21/0/1 | 20/0/2 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 20/0/2 | 20/0/2 | 21/0/1 | 21/0/1 | 21/0/1 | 12/0/10 |
| 48000 × 8 | Firefox | 21/0/1 | 4/12/6 | 11/5/6 | 4/6/12 | 10/9/3 | 5/8/9 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 7/8/7 |
| 48000 × 8 | WebKit | 22/0/0 | 14/7/1 | 14/7/1 | 22/0/0 | 16/5/1 | 8/11/3 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 13/9/0 | 22/0/0 | 22/0/0 | 22/0/0 | 20/2/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 16/4/2 | 7/8/7 |

### Variation across loop blocks

The ranges cover the middle half of each sample, using the medians of the lower and upper 11 blocks. For tied medians the range uses the first listed peer. These ranges are descriptive.

| Size | Engine | Lowest peer median | Kern SIMD (ms) | Peer (ms) |
| --- | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | Rust | 0.1077 to 0.1194 | 0.1490 to 0.1661 |
| 960 × 400 | Chromium | Zig | 0.1075 to 0.1092 | 0.1467 to 0.1467 |
| 960 × 400 | Firefox | C, C++, Rust, Zig, AssemblyScript, Lane AssemblyScript | 0.1083 to 0.1167 | 0.1083 to 0.1167 |
| 960 × 400 | WebKit | AssemblyScript | 0.1333 to 0.1333 | 0.1250 to 0.1333 |
| 1535 × 250 | Node | C | 0.0823 to 0.0835 | 0.1110 to 0.1120 |
| 1535 × 250 | Chromium | Lane Zig | 0.0825 to 0.0833 | 0.1033 to 0.1042 |
| 1535 × 250 | Firefox | C, C++, Rust, Zig, AssemblyScript, Lane AssemblyScript | 0.0833 to 0.0917 | 0.0833 to 0.0833 |
| 1535 × 250 | WebKit | AssemblyScript | 0.1000 to 0.1000 | 0.1000 to 0.1000 |
| 2400 × 160 | Node | C++ | 0.0676 to 0.0686 | 0.0864 to 0.0872 |
| 2400 × 160 | Chromium | Lane Zig | 0.0675 to 0.0683 | 0.0808 to 0.0817 |
| 2400 × 160 | Firefox | C, Rust, Zig, AssemblyScript, Lane C++, Lane AssemblyScript | 0.0667 to 0.0750 | 0.0667 to 0.0667 |
| 2400 × 160 | WebKit | AssemblyScript | 0.0750 to 0.0833 | 0.0750 to 0.0833 |
| 48000 × 8 | Node | C++ | 0.0438 to 0.0464 | 0.0449 to 0.0471 |
| 48000 × 8 | Chromium | Rust | 0.0450 to 0.0490 | 0.0457 to 0.0503 |
| 48000 × 8 | Firefox | C, C++, Rust, AssemblyScript | 0.0433 to 0.0467 | 0.0433 to 0.0467 |
| 48000 × 8 | WebKit | AssemblyScript | 0.0450 to 0.0450 | 0.0450 to 0.0467 |

### Loop code sizes

V8 instruction bytes cover the entire module, including Kern's scalar and map exports.

| Build | Wasm bytes | Functions | V8 bytes | No inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern SIMD | 2738 | 3 | 9492 | 8556 |
| 15bc956 | 2161 | 3 | 6860 | 6112 |
| C | 4220 | 2 | 16620 | 11088 |
| C++ | 4220 | 2 | 16620 | 11088 |
| Rust | 4065 | 2 | 9768 | 9652 |
| Zig | 3918 | 1 | 10528 | 10528 |
| AssemblyScript | 2607 | 1 | 7036 | 7036 |
| Lane C | 3851 | 2 | 15308 | 10480 |
| Lane C++ | 3851 | 2 | 15308 | 10480 |
| Lane Rust | 2601 | 1 | 7108 | 7108 |
| Lane Zig | 3847 | 1 | 11472 | 11472 |
| Lane AssemblyScript | 2000 | 1 | 6240 | 6240 |
| Quotient C | 3304 | 1 | 9540 | 9540 |
| Quotient C++ | 3304 | 1 | 9540 | 9540 |
| Quotient Rust | 2619 | 1 | 6992 | 6992 |
| Quotient Zig | 3448 | 1 | 10248 | 10248 |
| Quotient AssemblyScript | 2051 | 1 | 6076 | 6076 |
| Span C | 3247 | 1 | 9380 | 9380 |
| Span C++ | 3247 | 1 | 9380 | 9380 |
| Span Rust | 2741 | 1 | 6876 | 6876 |
| Span Zig | 3397 | 1 | 10284 | 10284 |
| Span AssemblyScript | 2019 | 1 | 5980 | 5980 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. These observations lack independent acceptance.

## Paired lane results

Kern SIMD and five hand-written peers use paired halfwords and a byte table. 7f138ba and the Quotient entries use the preceding algorithm. The Span entries retain the still earlier loops. The fastest peer can come from any of the three sets.

Median milliseconds per frame on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Lower is faster. Each cell uses 11 blocks of 120 frames (600 at 48,000 × 8) in each of two orders, after three warmup blocks per order. The comparison uses unrounded medians. The copy loads identical Kern bytes. C and C++ also share identical bytes.

| Size | Engine | Kern SIMD | 7f138ba | C | C++ | Rust | Zig | AssemblyScript | Quotient C | Quotient C++ | Quotient Rust | Quotient Zig | Quotient AssemblyScript | Span C | Span C++ | Span Rust | Span Zig | Span AssemblyScript | Kern copy | Kern SIMD vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 0.1066 | 0.1865 | 0.2608 | 0.2608 | 0.2613 | 0.2605 | 0.2658 | 0.2867 | 0.2869 | 0.2827 | 0.2855 | 0.3537 | 0.3600 | 0.3601 | 0.3602 | 0.3612 | 0.4234 | 0.1066 | lower |
| 960 × 400 | Chromium | 0.1067 | 0.1867 | 0.1475 | 0.1475 | 0.1483 | 0.1492 | 0.1721 | 0.2108 | 0.2108 | 0.2125 | 0.2100 | 0.2475 | 0.2796 | 0.2800 | 0.2892 | 0.2775 | 0.3142 | 0.1075 | lower |
| 960 × 400 | Firefox | 0.1083 | 0.1917 | 0.1083 | 0.1083 | 0.1250 | 0.1083 | 0.1083 | 0.2167 | 0.2167 | 0.1833 | 0.2208 | 0.2250 | 0.2417 | 0.2417 | 0.2417 | 0.3083 | 0.2333 | 0.1083 | tied |
| 960 × 400 | WebKit | 0.1667 | 0.2083 | 0.1667 | 0.1667 | 0.1667 | 0.1917 | 0.1333 | 0.2333 | 0.2708 | 0.4500 | 0.2750 | 0.2417 | 0.2792 | 0.2833 | 0.5000 | 0.3167 | 0.2667 | 0.1667 | higher |
| 1535 × 250 | Node | 0.0843 | 0.1373 | 0.1862 | 0.1863 | 0.1875 | 0.1317 | 0.1889 | 0.2034 | 0.2032 | 0.2028 | 0.2022 | 0.2464 | 0.2528 | 0.2528 | 0.2539 | 0.2535 | 0.2933 | 0.0841 | lower |
| 1535 × 250 | Chromium | 0.0825 | 0.1358 | 0.1117 | 0.1117 | 0.1133 | 0.1033 | 0.1275 | 0.1542 | 0.1542 | 0.1575 | 0.1542 | 0.1762 | 0.1992 | 0.1988 | 0.2075 | 0.1988 | 0.2208 | 0.0833 | lower |
| 1535 × 250 | Firefox | 0.0833 | 0.1333 | 0.0833 | 0.0917 | 0.1000 | 0.0958 | 0.0917 | 0.1583 | 0.1583 | 0.1333 | 0.1583 | 0.1583 | 0.1833 | 0.1750 | 0.1833 | 0.2167 | 0.1667 | 0.0833 | tied |
| 1535 × 250 | WebKit | 0.1250 | 0.1500 | 0.1250 | 0.1250 | 0.1333 | 0.1250 | 0.1083 | 0.1667 | 0.2000 | 0.3250 | 0.2000 | 0.1750 | 0.2083 | 0.2083 | 0.3583 | 0.2333 | 0.1917 | 0.1250 | higher |
| 2400 × 160 | Node | 0.0675 | 0.1003 | 0.1330 | 0.1331 | 0.1342 | 0.0998 | 0.1354 | 0.1434 | 0.1434 | 0.1432 | 0.1428 | 0.1718 | 0.1747 | 0.1744 | 0.1767 | 0.1752 | 0.2008 | 0.0675 | lower |
| 2400 × 160 | Chromium | 0.0675 | 0.1000 | 0.0867 | 0.0867 | 0.0867 | 0.0808 | 0.0958 | 0.1121 | 0.1117 | 0.1162 | 0.1117 | 0.1258 | 0.1400 | 0.1400 | 0.1454 | 0.1396 | 0.1546 | 0.0683 | lower |
| 2400 × 160 | Firefox | 0.0667 | 0.1000 | 0.0667 | 0.0708 | 0.0792 | 0.0750 | 0.0667 | 0.1208 | 0.1167 | 0.1000 | 0.1167 | 0.1167 | 0.1250 | 0.1333 | 0.1292 | 0.1583 | 0.1250 | 0.0667 | tied |
| 2400 × 160 | WebKit | 0.1000 | 0.1167 | 0.1000 | 0.1000 | 0.1000 | 0.0958 | 0.0833 | 0.1250 | 0.1417 | 0.2417 | 0.1417 | 0.1250 | 0.1500 | 0.1500 | 0.2500 | 0.1667 | 0.1417 | 0.0917 | higher |
| 48000 × 8 | Node | 0.0517 | 0.0498 | 0.0529 | 0.0536 | 0.0540 | 0.0539 | 0.0542 | 0.0531 | 0.0532 | 0.0536 | 0.0535 | 0.0545 | 0.0536 | 0.0523 | 0.0541 | 0.0540 | 0.0544 | 0.0502 | lower |
| 48000 × 8 | Chromium | 0.0504 | 0.0504 | 0.0513 | 0.0515 | 0.0517 | 0.0512 | 0.0535 | 0.0517 | 0.0512 | 0.0518 | 0.0511 | 0.0525 | 0.0518 | 0.0525 | 0.0521 | 0.0515 | 0.0528 | 0.0506 | lower |
| 48000 × 8 | Firefox | 0.0500 | 0.0508 | 0.0517 | 0.0508 | 0.0500 | 0.0517 | 0.0508 | 0.0500 | 0.0500 | 0.0500 | 0.0517 | 0.0517 | 0.0508 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | 0.0500 | tied |
| 48000 × 8 | WebKit | 0.0567 | 0.0500 | 0.0533 | 0.0533 | 0.0567 | 0.0567 | 0.0508 | 0.0517 | 0.0500 | 0.0675 | 0.0517 | 0.0517 | 0.0508 | 0.0508 | 0.0675 | 0.0500 | 0.0500 | 0.0567 | higher |

### Paired lane blocks

Counts of blocks where Kern SIMD was faster, tied or slower in the same round.

| Size | Engine | 7f138ba | C | C++ | Rust | Zig | AssemblyScript | Quotient C | Quotient C++ | Quotient Rust | Quotient Zig | Quotient AssemblyScript | Span C | Span C++ | Span Rust | Span Zig | Span AssemblyScript | Kern copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/0/12 |
| 960 × 400 | Chromium | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/2/10 |
| 960 × 400 | Firefox | 22/0/0 | 10/12/0 | 6/12/4 | 22/0/0 | 2/11/9 | 5/12/5 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 11/8/3 |
| 960 × 400 | WebKit | 22/0/0 | 4/10/8 | 3/14/5 | 2/14/6 | 22/0/0 | 0/0/22 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 3/17/2 |
| 1535 × 250 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 8/0/14 |
| 1535 × 250 | Chromium | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/4/8 |
| 1535 × 250 | Firefox | 22/0/0 | 9/13/0 | 13/7/2 | 22/0/0 | 20/2/0 | 15/6/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 2/9/11 |
| 1535 × 250 | WebKit | 21/0/1 | 5/11/6 | 8/7/7 | 17/3/2 | 3/14/5 | 0/0/22 | 21/0/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 7/13/2 |
| 2400 × 160 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/0/12 |
| 2400 × 160 | Chromium | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/3/9 |
| 2400 × 160 | Firefox | 21/0/1 | 9/5/8 | 7/13/2 | 18/3/1 | 17/3/2 | 8/7/7 | 21/0/1 | 22/0/0 | 21/0/1 | 21/0/1 | 21/0/1 | 21/1/0 | 22/0/0 | 22/0/0 | 22/0/0 | 21/0/1 | 7/10/5 |
| 2400 × 160 | WebKit | 22/0/0 | 5/12/5 | 7/10/5 | 14/7/1 | 2/15/5 | 0/4/18 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 3/9/10 |
| 48000 × 8 | Node | 8/0/14 | 17/0/5 | 19/0/3 | 21/0/1 | 19/0/3 | 19/0/3 | 18/0/4 | 16/0/6 | 18/0/4 | 20/0/2 | 19/0/3 | 18/0/4 | 17/0/5 | 20/0/2 | 19/0/3 | 19/0/3 | 5/0/17 |
| 48000 × 8 | Chromium | 9/2/11 | 18/0/4 | 14/1/7 | 19/2/1 | 19/0/3 | 20/0/2 | 18/2/2 | 14/1/7 | 18/1/3 | 13/1/8 | 18/0/4 | 20/0/2 | 18/0/4 | 17/2/3 | 19/0/3 | 19/0/3 | 8/1/13 |
| 48000 × 8 | Firefox | 8/8/6 | 7/8/7 | 5/8/9 | 6/6/10 | 11/4/7 | 8/7/7 | 9/5/8 | 9/8/5 | 7/8/7 | 10/5/7 | 12/5/5 | 9/3/10 | 8/4/10 | 8/7/7 | 8/6/8 | 10/3/9 | 6/8/8 |
| 48000 × 8 | WebKit | 0/1/21 | 4/1/17 | 2/2/18 | 9/10/3 | 8/11/3 | 2/0/20 | 2/2/18 | 2/0/20 | 22/0/0 | 0/2/20 | 3/0/19 | 3/0/19 | 2/3/17 | 22/0/0 | 0/0/22 | 2/1/19 | 10/8/4 |

### Variation across lane blocks

The ranges cover the middle half of each sample, using the medians of the lower and upper 11 blocks. For tied medians the range uses the first listed peer. These ranges are descriptive.

| Size | Engine | Lowest peer median | Kern SIMD (ms) | Peer (ms) |
| --- | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | Zig | 0.1065 to 0.1069 | 0.2605 to 0.2607 |
| 960 × 400 | Chromium | C | 0.1067 to 0.1075 | 0.1475 to 0.1483 |
| 960 × 400 | Firefox | C, C++, Zig, AssemblyScript | 0.1083 to 0.1083 | 0.1083 to 0.1167 |
| 960 × 400 | WebKit | AssemblyScript | 0.1667 to 0.1667 | 0.1333 to 0.1417 |
| 1535 × 250 | Node | Zig | 0.0838 to 0.0845 | 0.1316 to 0.1319 |
| 1535 × 250 | Chromium | Zig | 0.0825 to 0.0833 | 0.1025 to 0.1042 |
| 1535 × 250 | Firefox | C | 0.0833 to 0.0833 | 0.0833 to 0.0917 |
| 1535 × 250 | WebKit | AssemblyScript | 0.1167 to 0.1250 | 0.1083 to 0.1083 |
| 2400 × 160 | Node | Zig | 0.0673 to 0.0677 | 0.0993 to 0.1003 |
| 2400 × 160 | Chromium | Zig | 0.0675 to 0.0683 | 0.0808 to 0.0817 |
| 2400 × 160 | Firefox | C, AssemblyScript | 0.0667 to 0.0750 | 0.0667 to 0.0750 |
| 2400 × 160 | WebKit | AssemblyScript | 0.0917 to 0.1000 | 0.0833 to 0.0917 |
| 48000 × 8 | Node | Span C++ | 0.0487 to 0.0578 | 0.0520 to 0.0575 |
| 48000 × 8 | Chromium | Quotient Zig | 0.0500 to 0.0518 | 0.0503 to 0.0535 |
| 48000 × 8 | Firefox | Rust, Quotient C, Quotient C++, Quotient Rust, Span C++, Span Rust, Span Zig, Span AssemblyScript | 0.0500 to 0.0533 | 0.0483 to 0.0517 |
| 48000 × 8 | WebKit | Quotient C++, Span Zig, Span AssemblyScript | 0.0550 to 0.0567 | 0.0500 to 0.0517 |

### Lane code sizes

V8 instruction bytes cover the entire module, including Kern's scalar and map exports.

| Build | Wasm bytes | Functions | V8 bytes | No inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern SIMD | 2161 | 3 | 6860 | 6112 |
| 7f138ba | 2189 | 3 | 6696 | 6000 |
| C | 3851 | 2 | 15308 | 10480 |
| C++ | 3851 | 2 | 15308 | 10480 |
| Rust | 2601 | 1 | 7108 | 7108 |
| Zig | 3847 | 1 | 11472 | 11472 |
| AssemblyScript | 2000 | 1 | 6240 | 6240 |
| Quotient C | 3304 | 1 | 9540 | 9540 |
| Quotient C++ | 3304 | 1 | 9540 | 9540 |
| Quotient Rust | 2619 | 1 | 6992 | 6992 |
| Quotient Zig | 3448 | 1 | 10248 | 10248 |
| Quotient AssemblyScript | 2051 | 1 | 6076 | 6076 |
| Span C | 3247 | 1 | 9380 | 9380 |
| Span C++ | 3247 | 1 | 9380 | 9380 |
| Span Rust | 2741 | 1 | 6876 | 6876 |
| Span Zig | 3397 | 1 | 10284 | 10284 |
| Span AssemblyScript | 2019 | 1 | 5980 | 5980 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. These observations lack independent acceptance.

## Cached quotient results

Kern SIMD and five hand-written peers move the second division out of the cached loop. 70e2a38 and the Span entries are the earlier six builds. Both versions of every peer compete for the lowest median.

Median milliseconds per frame on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Lower is faster. Each cell uses 11 blocks of 120 frames (600 at 48,000 × 8) in each of two orders, after three warmup blocks per order. The comparison uses unrounded medians. The copy loads identical Kern bytes. C and C++ also share identical bytes.

| Size | Engine | Kern SIMD | 70e2a38 | C | C++ | Rust | Zig | AssemblyScript | Span C | Span C++ | Span Rust | Span Zig | Span AssemblyScript | Kern copy | Kern SIMD vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 0.1865 | 0.2295 | 0.2866 | 0.2867 | 0.2828 | 0.2857 | 0.3546 | 0.3601 | 0.3602 | 0.3602 | 0.3612 | 0.4238 | 0.1865 | lower |
| 960 × 400 | Chromium | 0.1867 | 0.2300 | 0.2108 | 0.2108 | 0.2125 | 0.2100 | 0.2475 | 0.2804 | 0.2800 | 0.2900 | 0.2771 | 0.3142 | 0.1867 | lower |
| 960 × 400 | Firefox | 0.1917 | 0.2333 | 0.2167 | 0.2167 | 0.1833 | 0.2167 | 0.2167 | 0.2417 | 0.2458 | 0.2417 | 0.3083 | 0.2333 | 0.1917 | higher |
| 960 × 400 | WebKit | 0.2083 | 0.2667 | 0.2333 | 0.2333 | 0.4583 | 0.2167 | 0.2000 | 0.2750 | 0.2833 | 0.5083 | 0.3167 | 0.2667 | 0.2083 | higher |
| 1535 × 250 | Node | 0.1373 | 0.1643 | 0.2074 | 0.2040 | 0.2141 | 0.2152 | 0.2522 | 0.2575 | 0.2547 | 0.2566 | 0.2565 | 0.2968 | 0.1393 | lower |
| 1535 × 250 | Chromium | 0.1475 | 0.1767 | 0.1637 | 0.1650 | 0.1700 | 0.1688 | 0.1933 | 0.2154 | 0.2167 | 0.2225 | 0.2121 | 0.2396 | 0.1488 | lower |
| 1535 × 250 | Firefox | 0.1458 | 0.1750 | 0.1667 | 0.1667 | 0.1417 | 0.1750 | 0.1667 | 0.1958 | 0.2000 | 0.2000 | 0.2375 | 0.1875 | 0.1500 | higher |
| 1535 × 250 | WebKit | 0.1583 | 0.1917 | 0.1792 | 0.1750 | 0.3333 | 0.1667 | 0.1500 | 0.2000 | 0.2083 | 0.3667 | 0.2333 | 0.2000 | 0.1583 | higher |
| 2400 × 160 | Node | 0.1048 | 0.1194 | 0.1485 | 0.1487 | 0.1540 | 0.1485 | 0.1768 | 0.1802 | 0.1806 | 0.1843 | 0.1793 | 0.2055 | 0.1058 | lower |
| 2400 × 160 | Chromium | 0.1046 | 0.1233 | 0.1208 | 0.1183 | 0.1217 | 0.1171 | 0.1321 | 0.1450 | 0.1471 | 0.1562 | 0.1479 | 0.1671 | 0.1033 | lower |
| 2400 × 160 | Firefox | 0.1125 | 0.1375 | 0.1292 | 0.1333 | 0.1208 | 0.1375 | 0.1333 | 0.1500 | 0.1417 | 0.1458 | 0.1792 | 0.1417 | 0.1167 | lower |
| 2400 × 160 | WebKit | 0.1167 | 0.1417 | 0.1250 | 0.1292 | 0.2333 | 0.1208 | 0.1125 | 0.1417 | 0.1500 | 0.2667 | 0.1708 | 0.1417 | 0.1167 | higher |
| 48000 × 8 | Node | 0.0524 | 0.0529 | 0.0562 | 0.0559 | 0.0556 | 0.0564 | 0.0569 | 0.0551 | 0.0567 | 0.0565 | 0.0558 | 0.0574 | 0.0525 | lower |
| 48000 × 8 | Chromium | 0.0535 | 0.0538 | 0.0542 | 0.0552 | 0.0538 | 0.0550 | 0.0548 | 0.0551 | 0.0540 | 0.0551 | 0.0548 | 0.0556 | 0.0531 | lower |
| 48000 × 8 | Firefox | 0.0517 | 0.0525 | 0.0517 | 0.0525 | 0.0525 | 0.0525 | 0.0500 | 0.0533 | 0.0533 | 0.0517 | 0.0542 | 0.0533 | 0.0533 | higher |
| 48000 × 8 | WebKit | 0.0517 | 0.0533 | 0.0517 | 0.0533 | 0.0675 | 0.0533 | 0.0525 | 0.0533 | 0.0517 | 0.0700 | 0.0533 | 0.0500 | 0.0500 | higher |

### Paired quotient blocks

Counts of blocks where Kern SIMD was faster, tied or slower in the same round.

| Size | Engine | 70e2a38 | C | C++ | Rust | Zig | AssemblyScript | Span C | Span C++ | Span Rust | Span Zig | Span AssemblyScript | Kern copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 7/0/15 |
| 960 × 400 | Chromium | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 9/5/8 |
| 960 × 400 | Firefox | 21/0/1 | 21/0/1 | 21/0/1 | 1/6/15 | 21/0/1 | 21/0/1 | 21/1/0 | 22/0/0 | 21/1/0 | 22/0/0 | 21/0/1 | 7/8/7 |
| 960 × 400 | WebKit | 22/0/0 | 21/1/0 | 20/1/1 | 22/0/0 | 17/2/3 | 2/5/15 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 4/14/4 |
| 1535 × 250 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 13/0/9 |
| 1535 × 250 | Chromium | 21/0/1 | 21/0/1 | 21/0/1 | 22/0/0 | 21/0/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 9/0/13 |
| 1535 × 250 | Firefox | 22/0/0 | 21/1/0 | 21/0/1 | 3/6/13 | 22/0/0 | 20/1/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 8/7/7 |
| 1535 × 250 | WebKit | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 15/5/2 | 0/7/15 | 21/1/0 | 22/0/0 | 22/0/0 | 22/0/0 | 21/1/0 | 6/14/2 |
| 2400 × 160 | Node | 20/0/2 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 8/0/14 |
| 2400 × 160 | Chromium | 22/0/0 | 22/0/0 | 21/0/1 | 21/0/1 | 21/0/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 6/2/14 |
| 2400 × 160 | Firefox | 21/1/0 | 20/1/1 | 21/1/0 | 5/10/7 | 21/0/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 21/1/0 | 8/8/6 |
| 2400 × 160 | WebKit | 22/0/0 | 20/0/2 | 20/2/0 | 22/0/0 | 13/5/4 | 1/10/11 | 19/2/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 6/11/5 |
| 48000 × 8 | Node | 13/0/9 | 19/0/3 | 21/0/1 | 18/0/4 | 18/0/4 | 20/0/2 | 19/0/3 | 19/0/3 | 19/0/3 | 17/0/5 | 19/0/3 | 9/0/13 |
| 48000 × 8 | Chromium | 9/1/12 | 14/0/8 | 14/0/8 | 12/2/8 | 15/0/7 | 13/0/9 | 15/1/6 | 14/0/8 | 13/1/8 | 13/0/9 | 15/0/7 | 8/1/13 |
| 48000 × 8 | Firefox | 8/8/6 | 8/6/8 | 8/7/7 | 8/2/12 | 11/7/4 | 7/3/12 | 9/7/6 | 7/7/8 | 7/8/7 | 10/4/8 | 8/5/9 | 10/3/9 |
| 48000 × 8 | WebKit | 9/6/7 | 10/5/7 | 14/2/6 | 20/2/0 | 11/6/5 | 12/4/6 | 14/3/5 | 6/6/10 | 22/0/0 | 10/6/6 | 8/2/12 | 4/0/18 |

### Variation across quotient blocks

The ranges cover the middle half of each sample, using the medians of the lower and upper 11 blocks. For tied medians the range uses the first listed peer. These ranges are descriptive.

| Size | Engine | Lowest peer median | Kern SIMD (ms) | Peer (ms) |
| --- | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | Rust | 0.1863 to 0.1867 | 0.2826 to 0.2830 |
| 960 × 400 | Chromium | Zig | 0.1867 to 0.1875 | 0.2092 to 0.2108 |
| 960 × 400 | Firefox | Rust | 0.1833 to 0.1917 | 0.1750 to 0.1833 |
| 960 × 400 | WebKit | AssemblyScript | 0.2083 to 0.2083 | 0.2000 to 0.2083 |
| 1535 × 250 | Node | C++ | 0.1372 to 0.1470 | 0.2032 to 0.2201 |
| 1535 × 250 | Chromium | C | 0.1375 to 0.1525 | 0.1542 to 0.1692 |
| 1535 × 250 | Firefox | Rust | 0.1417 to 0.1583 | 0.1333 to 0.1583 |
| 1535 × 250 | WebKit | AssemblyScript | 0.1500 to 0.1833 | 0.1500 to 0.1750 |
| 2400 × 160 | Node | C | 0.1003 to 0.1089 | 0.1439 to 0.1518 |
| 2400 × 160 | Chromium | Zig | 0.1017 to 0.1200 | 0.1117 to 0.1308 |
| 2400 × 160 | Firefox | Rust | 0.1000 to 0.1250 | 0.1000 to 0.1250 |
| 2400 × 160 | WebKit | AssemblyScript | 0.1167 to 0.1250 | 0.1083 to 0.1250 |
| 48000 × 8 | Node | Span C | 0.0501 to 0.0573 | 0.0535 to 0.0587 |
| 48000 × 8 | Chromium | Rust | 0.0515 to 0.0562 | 0.0515 to 0.0557 |
| 48000 × 8 | Firefox | AssemblyScript | 0.0500 to 0.0550 | 0.0483 to 0.0550 |
| 48000 × 8 | WebKit | Span AssemblyScript | 0.0500 to 0.0550 | 0.0483 to 0.0583 |

### Quotient code sizes

V8 instruction bytes cover the entire module, including Kern's scalar and map exports.

| Build | Wasm bytes | Functions | V8 bytes | No inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern SIMD | 2189 | 3 | 6696 | 6000 |
| 70e2a38 | 2148 | 3 | 6440 | 5744 |
| C | 3304 | 1 | 9540 | 9540 |
| C++ | 3304 | 1 | 9540 | 9540 |
| Rust | 2619 | 1 | 6992 | 6992 |
| Zig | 3448 | 1 | 10248 | 10248 |
| AssemblyScript | 2051 | 1 | 6076 | 6076 |
| Span C | 3247 | 1 | 9380 | 9380 |
| Span C++ | 3247 | 1 | 9380 | 9380 |
| Span Rust | 2741 | 1 | 6876 | 6876 |
| Span Zig | 3397 | 1 | 10284 | 10284 |
| Span AssemblyScript | 2019 | 1 | 5980 | 5980 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. These observations lack independent acceptance.

## Constant span results

Kern SIMD and all five peers fill the repeated suffix. 2ecd748 and Column AS retain the earlier Kern and AssemblyScript loops.

Median milliseconds per frame on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Lower is faster. Each cell uses 11 blocks of 120 frames (600 at 48,000 × 8) in each of two orders, after three warmup blocks per order. The comparison uses unrounded medians. The copy loads identical Kern bytes. C and C++ also share identical bytes.

| Size | Engine | Kern SIMD | 2ecd748 | C | C++ | Rust | Zig | AssemblyScript | Column AS | Kern copy | Kern SIMD vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 0.2298 | 0.2298 | 0.3605 | 0.3603 | 0.3603 | 0.3616 | 0.4242 | 0.4254 | 0.2297 | lower |
| 960 × 400 | Chromium | 0.2308 | 0.2296 | 0.2808 | 0.2804 | 0.2900 | 0.2775 | 0.3142 | 0.3192 | 0.2308 | lower |
| 960 × 400 | Firefox | 0.2333 | 0.2333 | 0.2500 | 0.2417 | 0.2458 | 0.3083 | 0.2333 | 0.2333 | 0.2333 | tied |
| 960 × 400 | WebKit | 0.2792 | 0.2667 | 0.2750 | 0.2792 | 0.5250 | 0.3042 | 0.2750 | 0.2750 | 0.2750 | higher |
| 1535 × 250 | Node | 0.1647 | 0.2364 | 0.2561 | 0.2574 | 0.2597 | 0.2600 | 0.2946 | 0.4313 | 0.1652 | lower |
| 1535 × 250 | Chromium | 0.1642 | 0.2367 | 0.2000 | 0.1992 | 0.2088 | 0.1996 | 0.2208 | 0.3242 | 0.1642 | lower |
| 1535 × 250 | Firefox | 0.1667 | 0.2417 | 0.1792 | 0.1750 | 0.1833 | 0.2167 | 0.1750 | 0.2417 | 0.1667 | lower |
| 1535 × 250 | WebKit | 0.1917 | 0.2708 | 0.1958 | 0.1917 | 0.3583 | 0.2167 | 0.1917 | 0.2750 | 0.1917 | tied |
| 2400 × 160 | Node | 0.1177 | 0.2298 | 0.1744 | 0.1746 | 0.1769 | 0.1751 | 0.2006 | 0.4258 | 0.1177 | lower |
| 2400 × 160 | Chromium | 0.1200 | 0.2325 | 0.1437 | 0.1417 | 0.1479 | 0.1417 | 0.1571 | 0.3254 | 0.1204 | lower |
| 2400 × 160 | Firefox | 0.1167 | 0.2333 | 0.1250 | 0.1292 | 0.1250 | 0.1500 | 0.1250 | 0.2417 | 0.1250 | lower |
| 2400 × 160 | WebKit | 0.1333 | 0.2667 | 0.1375 | 0.1417 | 0.2333 | 0.1500 | 0.1333 | 0.2667 | 0.1375 | tied |
| 48000 × 8 | Node | 0.0484 | 0.3522 | 0.0519 | 0.0519 | 0.0525 | 0.0519 | 0.0531 | 0.5919 | 0.0484 | lower |
| 48000 × 8 | Chromium | 0.0486 | 0.3537 | 0.0497 | 0.0497 | 0.0504 | 0.0496 | 0.0510 | 0.4662 | 0.0485 | lower |
| 48000 × 8 | Firefox | 0.0483 | 0.3533 | 0.0483 | 0.0483 | 0.0483 | 0.0483 | 0.0483 | 0.3450 | 0.0483 | tied |
| 48000 × 8 | WebKit | 0.0483 | 0.4300 | 0.0500 | 0.0508 | 0.0608 | 0.0500 | 0.0500 | 0.4183 | 0.0483 | lower |

### Paired span blocks

Counts of blocks where Kern SIMD was faster, tied or slower in the same round.

| Size | Engine | 2ecd748 | C | C++ | Rust | Zig | AssemblyScript | Column AS | Kern copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 8/0/14 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/0/12 |
| 960 × 400 | Chromium | 6/5/11 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/5/7 |
| 960 × 400 | Firefox | 5/13/4 | 17/3/2 | 17/3/2 | 17/2/3 | 21/0/1 | 8/9/5 | 9/7/6 | 3/12/7 |
| 960 × 400 | WebKit | 4/10/8 | 8/8/6 | 11/5/6 | 22/0/0 | 20/0/2 | 10/3/9 | 9/6/7 | 9/5/8 |
| 1535 × 250 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 12/0/10 |
| 1535 × 250 | Chromium | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 14/3/5 |
| 1535 × 250 | Firefox | 21/0/1 | 20/1/1 | 20/0/2 | 20/1/1 | 21/0/1 | 14/6/2 | 22/0/0 | 5/8/9 |
| 1535 × 250 | WebKit | 22/0/0 | 18/4/0 | 12/10/0 | 22/0/0 | 22/0/0 | 11/11/0 | 22/0/0 | 10/11/1 |
| 2400 × 160 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/0/12 |
| 2400 × 160 | Chromium | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 11/0/11 |
| 2400 × 160 | Firefox | 22/0/0 | 17/5/0 | 16/5/1 | 15/7/0 | 22/0/0 | 11/9/2 | 22/0/0 | 8/9/5 |
| 2400 × 160 | WebKit | 22/0/0 | 7/13/2 | 10/11/1 | 22/0/0 | 22/0/0 | 1/17/4 | 22/0/0 | 7/12/3 |
| 48000 × 8 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 13/0/9 |
| 48000 × 8 | Chromium | 22/0/0 | 19/0/3 | 19/0/3 | 21/0/1 | 19/1/2 | 19/1/2 | 22/0/0 | 9/1/12 |
| 48000 × 8 | Firefox | 22/0/0 | 4/9/9 | 6/6/10 | 3/8/11 | 5/11/6 | 5/7/10 | 22/0/0 | 4/12/6 |
| 48000 × 8 | WebKit | 22/0/0 | 17/5/0 | 21/1/0 | 22/0/0 | 18/4/0 | 17/4/1 | 22/0/0 | 3/8/11 |

### Variation across span blocks

The ranges cover the middle half of each sample, using the medians of the lower and upper 11 blocks. For tied medians the range uses the first listed peer. These ranges are descriptive.

| Size | Engine | Lowest peer median | Kern SIMD (ms) | Peer (ms) |
| --- | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | C++ | 0.2294 to 0.2431 | 0.3599 to 0.3614 |
| 960 × 400 | Chromium | Zig | 0.2292 to 0.2317 | 0.2775 to 0.2817 |
| 960 × 400 | Firefox | AssemblyScript, Column AS | 0.2250 to 0.2417 | 0.2333 to 0.2333 |
| 960 × 400 | WebKit | C, AssemblyScript, Column AS | 0.2667 to 0.2917 | 0.2667 to 0.2917 |
| 1535 × 250 | Node | C | 0.1634 to 0.1819 | 0.2527 to 0.2885 |
| 1535 × 250 | Chromium | C++ | 0.1633 to 0.1650 | 0.1983 to 0.2117 |
| 1535 × 250 | Firefox | C++, AssemblyScript | 0.1583 to 0.1667 | 0.1750 to 0.1833 |
| 1535 × 250 | WebKit | C++, AssemblyScript | 0.1833 to 0.1917 | 0.1917 to 0.2000 |
| 2400 × 160 | Node | C | 0.1175 to 0.1180 | 0.1743 to 0.1753 |
| 2400 × 160 | Chromium | C++, Zig | 0.1192 to 0.1242 | 0.1408 to 0.1467 |
| 2400 × 160 | Firefox | C, Rust, AssemblyScript | 0.1167 to 0.1250 | 0.1250 to 0.1333 |
| 2400 × 160 | WebKit | AssemblyScript | 0.1333 to 0.1417 | 0.1333 to 0.1333 |
| 48000 × 8 | Node | Zig | 0.0483 to 0.0484 | 0.0518 to 0.0519 |
| 48000 × 8 | Chromium | Zig | 0.0483 to 0.0488 | 0.0493 to 0.0502 |
| 48000 × 8 | Firefox | C, C++, Rust, Zig, AssemblyScript | 0.0483 to 0.0500 | 0.0483 to 0.0500 |
| 48000 × 8 | WebKit | C, Zig, AssemblyScript | 0.0483 to 0.0483 | 0.0500 to 0.0533 |

### Span code sizes

V8 instruction bytes cover the entire module, including Kern's scalar and map exports.

| Build | Wasm bytes | Functions | V8 bytes | No inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern SIMD | 2148 | 3 | 6440 | 5744 |
| 2ecd748 | 2006 | 3 | 5720 | 5076 |
| C | 3247 | 1 | 9380 | 9380 |
| C++ | 3247 | 1 | 9380 | 9380 |
| Rust | 2741 | 1 | 6876 | 6876 |
| Zig | 3397 | 1 | 10284 | 10284 |
| AssemblyScript | 2019 | 1 | 5980 | 5980 |
| Column AS | 1681 | 1 | 4484 | 4484 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. These observations lack independent acceptance.

### Longer blocks without a repeated suffix

Milliseconds per 960 × 400 frame with 600 frames per block. Both orders used the same modules and input schedule as the primary comparison. This follow-up checks the two observed regressions against the earlier Kern build. The primary results above retain their original samples.

| Engine | Kern SIMD | 2ecd748 | C | C++ | Rust | Zig | AssemblyScript | Column AS | Kern copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 0.2401 | 0.2364 | 0.3728 | 0.3745 | 0.3758 | 0.3770 | 0.4429 | 0.4423 | 0.2378 |
| Chromium | 0.2461 | 0.2410 | 0.2965 | 0.2993 | 0.3070 | 0.2968 | 0.3355 | 0.3377 | 0.2462 |
| Firefox | 0.2450 | 0.2450 | 0.2625 | 0.2617 | 0.2592 | 0.3317 | 0.2500 | 0.2525 | 0.2433 |
| WebKit | 0.2800 | 0.2783 | 0.2867 | 0.2808 | 0.5267 | 0.3117 | 0.2783 | 0.2775 | 0.2800 |

Blocks faster, tied or slower than each comparison module in the same round.

| Engine | 2ecd748 | C | C++ | Rust | Zig | AssemblyScript | Column AS | Kern copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 8/0/14 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 9/0/13 |
| Chromium | 5/0/17 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 13/1/8 |
| Firefox | 15/0/7 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 18/1/3 | 19/0/3 | 13/1/8 |
| WebKit | 12/1/9 | 16/1/5 | 14/2/6 | 22/0/0 | 21/0/1 | 9/2/11 | 10/0/12 | 12/1/9 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct.

## Column reuse results

Kern SIMD and the hand-written loops used up to 128 KiB. f2b1a97 retains the 16 KiB limit. Direct AS and 56289ca keep the previous loops.

Median milliseconds per frame on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Lower is faster. Each cell uses 11 blocks of 120 frames in each of two orders, after three warmup blocks per order. The comparison uses unrounded medians. The copy loads identical Kern bytes. C and C++ also share identical bytes.

| Size | Engine | Kern SIMD | f2b1a97 | 56289ca | C | C++ | Rust | Zig | AssemblyScript | Direct AS | Kern copy | Kern SIMD vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 0.2291 | 0.2291 | 0.3893 | 0.3603 | 0.3603 | 0.3601 | 0.3601 | 0.4247 | 0.6742 | 0.2291 | lower |
| 960 × 400 | Chromium | 0.2283 | 0.2288 | 0.3888 | 0.2775 | 0.2775 | 0.2892 | 0.2767 | 0.3183 | 0.4862 | 0.2283 | lower |
| 960 × 400 | Firefox | 0.2333 | 0.2333 | 0.3917 | 0.2875 | 0.2917 | 0.2333 | 0.2917 | 0.2375 | 0.3833 | 0.2333 | tied |
| 960 × 400 | WebKit | 0.2667 | 0.2667 | 0.5167 | 0.2667 | 0.2667 | 0.5000 | 0.2917 | 0.2667 | 0.5042 | 0.2667 | tied |
| 1535 × 250 | Node | 0.2353 | 0.2357 | 0.3940 | 0.3651 | 0.3650 | 0.3636 | 0.3651 | 0.4284 | 0.6763 | 0.2354 | lower |
| 1535 × 250 | Chromium | 0.2358 | 0.2358 | 0.3950 | 0.2837 | 0.2833 | 0.2925 | 0.2812 | 0.3225 | 0.4879 | 0.2358 | lower |
| 1535 × 250 | Firefox | 0.2333 | 0.2417 | 0.4000 | 0.2917 | 0.2917 | 0.2417 | 0.2917 | 0.2417 | 0.3917 | 0.2417 | lower |
| 1535 × 250 | WebKit | 0.2667 | 0.2667 | 0.5167 | 0.2750 | 0.2750 | 0.5000 | 0.3000 | 0.2667 | 0.5083 | 0.2750 | tied |
| 2400 × 160 | Node | 0.2297 | 0.3525 | 0.3887 | 0.3632 | 0.3633 | 0.3629 | 0.3631 | 0.4261 | 0.6739 | 0.2297 | lower |
| 2400 × 160 | Chromium | 0.2308 | 0.3571 | 0.4138 | 0.2817 | 0.2825 | 0.2950 | 0.2808 | 0.3221 | 0.5033 | 0.2346 | lower |
| 2400 × 160 | Firefox | 0.2333 | 0.3583 | 0.3917 | 0.2917 | 0.2917 | 0.2500 | 0.2833 | 0.2375 | 0.3917 | 0.2375 | lower |
| 2400 × 160 | WebKit | 0.2667 | 0.4333 | 0.5167 | 0.2667 | 0.2750 | 0.5000 | 0.3000 | 0.2667 | 0.5083 | 0.2667 | tied |
| 48000 × 8 | Node | 0.3523 | 0.3523 | 0.3883 | 0.5361 | 0.5361 | 0.5350 | 0.5361 | 0.5916 | 0.6735 | 0.3522 | lower |
| 48000 × 8 | Chromium | 0.3529 | 0.3525 | 0.3883 | 0.4450 | 0.4383 | 0.4404 | 0.4375 | 0.4650 | 0.4846 | 0.3529 | lower |
| 48000 × 8 | Firefox | 0.3500 | 0.3542 | 0.3917 | 0.3583 | 0.3542 | 0.3500 | 0.3500 | 0.3500 | 0.3833 | 0.3500 | tied |
| 48000 × 8 | WebKit | 0.4333 | 0.4333 | 0.5167 | 0.4333 | 0.4292 | 0.6667 | 0.4750 | 0.4250 | 0.5083 | 0.4333 | higher |

### Paired column blocks

Counts of blocks where Kern SIMD was faster, tied or slower in the same round.

| Size | Engine | f2b1a97 | 56289ca | C | C++ | Rust | Zig | AssemblyScript | Direct AS | Kern copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 14/0/8 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 13/0/9 |
| 960 × 400 | Chromium | 9/4/9 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 8/7/7 |
| 960 × 400 | Firefox | 11/5/6 | 22/0/0 | 21/0/1 | 21/0/1 | 10/10/2 | 21/0/1 | 12/6/4 | 22/0/0 | 8/8/6 |
| 960 × 400 | WebKit | 4/13/5 | 22/0/0 | 6/15/1 | 4/17/1 | 22/0/0 | 22/0/0 | 5/14/3 | 22/0/0 | 4/15/3 |
| 1535 × 250 | Node | 10/0/12 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 12/0/10 |
| 1535 × 250 | Chromium | 8/3/11 | 22/0/0 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 22/0/0 | 8/4/10 |
| 1535 × 250 | Firefox | 11/7/4 | 22/0/0 | 21/0/1 | 21/0/1 | 8/9/5 | 21/0/1 | 12/7/3 | 22/0/0 | 9/7/6 |
| 1535 × 250 | WebKit | 3/11/8 | 22/0/0 | 9/12/1 | 8/11/3 | 22/0/0 | 22/0/0 | 6/9/7 | 22/0/0 | 5/15/2 |
| 2400 × 160 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 9/0/13 |
| 2400 × 160 | Chromium | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 13/1/8 |
| 2400 × 160 | Firefox | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 11/6/5 | 22/0/0 | 6/9/7 | 22/0/0 | 8/6/8 |
| 2400 × 160 | WebKit | 22/0/0 | 22/0/0 | 7/9/6 | 8/10/4 | 22/0/0 | 21/1/0 | 5/14/3 | 22/0/0 | 4/13/5 |
| 48000 × 8 | Node | 7/0/15 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 8/0/14 |
| 48000 × 8 | Chromium | 4/5/13 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 12/2/8 |
| 48000 × 8 | Firefox | 10/5/7 | 20/1/1 | 9/6/7 | 9/5/8 | 3/9/10 | 5/8/9 | 5/6/11 | 21/0/1 | 8/4/10 |
| 48000 × 8 | WebKit | 8/8/6 | 22/0/0 | 5/13/4 | 3/12/7 | 22/0/0 | 22/0/0 | 1/2/19 | 22/0/0 | 7/9/6 |

### Variation across column blocks

The ranges cover the middle half of each sample, using the medians of the lower and upper 11 blocks. For tied medians the range uses the first listed peer. These ranges are descriptive.

| Size | Engine | Lowest peer median | Kern SIMD (ms) | Peer (ms) |
| --- | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | Rust | 0.2290 to 0.2291 | 0.3600 to 0.3602 |
| 960 × 400 | Chromium | Zig | 0.2283 to 0.2308 | 0.2758 to 0.2775 |
| 960 × 400 | Firefox | Rust | 0.2250 to 0.2333 | 0.2333 to 0.2417 |
| 960 × 400 | WebKit | C, C++, AssemblyScript | 0.2667 to 0.2667 | 0.2667 to 0.2667 |
| 1535 × 250 | Node | Rust | 0.2350 to 0.2357 | 0.3634 to 0.3641 |
| 1535 × 250 | Chromium | Zig | 0.2350 to 0.2358 | 0.2808 to 0.2825 |
| 1535 × 250 | Firefox | Rust, AssemblyScript | 0.2333 to 0.2417 | 0.2333 to 0.2417 |
| 1535 × 250 | WebKit | AssemblyScript | 0.2667 to 0.2750 | 0.2667 to 0.2750 |
| 2400 × 160 | Node | Rust | 0.2296 to 0.2299 | 0.3625 to 0.3632 |
| 2400 × 160 | Chromium | Zig | 0.2300 to 0.2567 | 0.2792 to 0.3067 |
| 2400 × 160 | Firefox | AssemblyScript | 0.2333 to 0.2500 | 0.2333 to 0.2667 |
| 2400 × 160 | WebKit | C, AssemblyScript | 0.2667 to 0.2833 | 0.2667 to 0.2750 |
| 48000 × 8 | Node | Rust | 0.3521 to 0.3674 | 0.5347 to 0.5382 |
| 48000 × 8 | Chromium | Zig | 0.3525 to 0.3542 | 0.4375 to 0.4400 |
| 48000 × 8 | Firefox | Rust, Zig, AssemblyScript | 0.3500 to 0.3667 | 0.3500 to 0.3583 |
| 48000 × 8 | WebKit | AssemblyScript | 0.4250 to 0.4417 | 0.4167 to 0.4333 |

### Column code sizes

V8 instruction bytes cover the entire module, including Kern's scalar and map exports.

| Build | Wasm bytes | Functions | V8 bytes | No inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern SIMD | 2006 | 3 | 5720 | 5076 |
| f2b1a97 | 2005 | 3 | 5720 | 5076 |
| 56289ca | 1615 | 3 | 4180 | 3628 |
| C | 2501 | 1 | 6816 | 6816 |
| C++ | 2501 | 1 | 6816 | 6816 |
| Rust | 2455 | 1 | 5468 | 5468 |
| Zig | 2599 | 1 | 6708 | 6708 |
| AssemblyScript | 1681 | 1 | 4484 | 4484 |
| Direct AS | 903 | 1 | 1296 | 1296 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct. These observations lack independent acceptance.

## Choosing a column limit

Direct / reuse in milliseconds per frame. The probe changes only the width guard in f2b1a97. Each median covers 7 blocks of 36 frames in one order after three warmups. Width and height vary together at fixed area. These samples guided the choice of limit and are excluded from the comparison with other languages.

| Size | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: |
| 960 × 400 | 0.3862 / 0.2505 | 0.3556 / 0.2306 | 0.8056 / 0.5000 | 0.4444 / 0.2778 |
| 2400 × 160 | 0.3822 / 0.2529 | 0.3861 / 0.2556 | 0.7778 / 0.4444 | 0.4722 / 0.3056 |
| 3840 × 100 | 0.4013 / 0.2633 | 0.4028 / 0.2611 | 0.8333 / 0.5278 | 0.4167 / 0.2778 |
| 4800 × 80 | 0.3524 / 0.2320 | 0.3861 / 0.2556 | 0.7778 / 0.4722 | 0.4444 / 0.2778 |
| 7680 × 50 | 0.3857 / 0.2526 | 0.4028 / 0.2639 | 0.7778 / 0.6944 | 0.4722 / 0.3056 |
| 12000 × 32 | 0.3524 / 0.2377 | 0.3861 / 0.2611 | 0.8056 / 0.6111 | 0.4444 / 0.3056 |
| 24000 × 16 | 0.3522 / 0.2484 | 0.3889 / 0.2750 | 0.5000 / 0.4444 | 0.4444 / 0.3056 |
| 48000 × 8 | 0.3522 / 0.2704 | 0.3889 / 0.3000 | 0.5556 / 0.7222 | 0.4722 / 0.3611 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct.

## Earlier column limit

Kern SIMD and the hand-written loops used 16 KiB. Direct AS and 56289ca keep the previous loops.

Median milliseconds per frame on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Lower is faster. Each cell uses 11 blocks of 120 frames in each of two orders, after three warmup blocks per order. The comparison uses unrounded medians. The copy loads identical Kern bytes. C and C++ also share identical bytes.

| Size | Engine | Kern SIMD | 56289ca | C | C++ | Rust | Zig | AssemblyScript | Direct AS | Kern copy | Kern SIMD vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 0.2301 | 0.3900 | 0.3606 | 0.3605 | 0.3603 | 0.3606 | 0.4256 | 0.6769 | 0.2294 | lower |
| 960 × 400 | Chromium | 0.2292 | 0.3896 | 0.2800 | 0.2779 | 0.2892 | 0.2767 | 0.3183 | 0.5021 | 0.2292 | lower |
| 960 × 400 | Firefox | 0.2333 | 0.3958 | 0.2833 | 0.2917 | 0.2417 | 0.2917 | 0.2333 | 0.3833 | 0.2333 | tied |
| 960 × 400 | WebKit | 0.2667 | 0.5208 | 0.2667 | 0.2667 | 0.5083 | 0.3000 | 0.2667 | 0.5167 | 0.2667 | tied |
| 1535 × 250 | Node | 0.2415 | 0.3944 | 0.3748 | 0.3768 | 0.3639 | 0.3690 | 0.4317 | 0.6911 | 0.2391 | lower |
| 1535 × 250 | Chromium | 0.2467 | 0.4133 | 0.2979 | 0.2975 | 0.3071 | 0.2975 | 0.3417 | 0.5254 | 0.2458 | lower |
| 1535 × 250 | Firefox | 0.2500 | 0.4083 | 0.3000 | 0.3000 | 0.2500 | 0.3000 | 0.2500 | 0.4083 | 0.2500 | tied |
| 1535 × 250 | WebKit | 0.2833 | 0.5458 | 0.2833 | 0.2833 | 0.5250 | 0.3167 | 0.2833 | 0.5250 | 0.2833 | tied |
| 2400 × 160 | Node | 0.3530 | 0.3890 | 0.5371 | 0.5367 | 0.5358 | 0.5367 | 0.5944 | 0.6755 | 0.3530 | lower |
| 2400 × 160 | Chromium | 0.3533 | 0.3892 | 0.4392 | 0.4392 | 0.4400 | 0.4383 | 0.4650 | 0.4850 | 0.3533 | lower |
| 2400 × 160 | Firefox | 0.3500 | 0.3917 | 0.3500 | 0.3500 | 0.3583 | 0.3500 | 0.3458 | 0.3833 | 0.3583 | higher |
| 2400 × 160 | WebKit | 0.4333 | 0.5167 | 0.4292 | 0.4250 | 0.6667 | 0.4667 | 0.4167 | 0.5000 | 0.4292 | higher |

### Paired column blocks

Counts of blocks where Kern SIMD was faster, tied or slower in the same round.

| Size | Engine | 56289ca | C | C++ | Rust | Zig | AssemblyScript | Direct AS | Kern copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 8/0/14 |
| 960 × 400 | Chromium | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 14/3/5 |
| 960 × 400 | Firefox | 22/0/0 | 22/0/0 | 21/0/1 | 11/9/2 | 21/0/1 | 10/9/3 | 22/0/0 | 6/10/6 |
| 960 × 400 | WebKit | 22/0/0 | 10/8/4 | 9/8/5 | 22/0/0 | 20/0/2 | 10/8/4 | 22/0/0 | 9/7/6 |
| 1535 × 250 | Node | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 8/0/14 |
| 1535 × 250 | Chromium | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 11/0/11 |
| 1535 × 250 | Firefox | 22/0/0 | 22/0/0 | 22/0/0 | 7/6/9 | 22/0/0 | 12/6/4 | 22/0/0 | 8/8/6 |
| 1535 × 250 | WebKit | 22/0/0 | 10/9/3 | 11/6/5 | 22/0/0 | 21/0/1 | 9/9/4 | 22/0/0 | 10/9/3 |
| 2400 × 160 | Node | 20/0/2 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/0/12 |
| 2400 × 160 | Chromium | 21/0/1 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 11/2/9 |
| 2400 × 160 | Firefox | 22/0/0 | 6/12/4 | 7/9/6 | 10/9/3 | 3/11/8 | 2/7/13 | 22/0/0 | 9/9/4 |
| 2400 × 160 | WebKit | 22/0/0 | 2/13/7 | 4/8/10 | 22/0/0 | 22/0/0 | 0/2/20 | 22/0/0 | 0/18/4 |

### Variation across column blocks

The ranges cover the middle half of each sample, using the medians of the lower and upper 11 blocks. For tied medians the range uses the first listed peer. These ranges are descriptive.

| Size | Engine | Lowest peer median | Kern SIMD (ms) | Peer (ms) |
| --- | ---: | ---: | ---: | ---: |
| 960 × 400 | Node | Rust | 0.2294 to 0.2403 | 0.3602 to 0.3614 |
| 960 × 400 | Chromium | Zig | 0.2283 to 0.2300 | 0.2767 to 0.2850 |
| 960 × 400 | Firefox | AssemblyScript | 0.2333 to 0.2333 | 0.2333 to 0.2417 |
| 960 × 400 | WebKit | C, C++, AssemblyScript | 0.2667 to 0.2750 | 0.2667 to 0.2750 |
| 1535 × 250 | Node | Rust | 0.2365 to 0.2458 | 0.3636 to 0.3729 |
| 1535 × 250 | Chromium | C++, Zig | 0.2358 to 0.2517 | 0.2933 to 0.3100 |
| 1535 × 250 | Firefox | Rust, AssemblyScript | 0.2417 to 0.2583 | 0.2417 to 0.2583 |
| 1535 × 250 | WebKit | C, C++, AssemblyScript | 0.2750 to 0.2917 | 0.2833 to 0.3000 |
| 2400 × 160 | Node | Rust | 0.3525 to 0.3566 | 0.5350 to 0.5416 |
| 2400 × 160 | Chromium | Zig | 0.3533 to 0.3542 | 0.4383 to 0.4400 |
| 2400 × 160 | Firefox | AssemblyScript | 0.3500 to 0.3583 | 0.3417 to 0.3500 |
| 2400 × 160 | WebKit | AssemblyScript | 0.4250 to 0.4333 | 0.4167 to 0.4250 |

### Column code sizes

V8 instruction bytes cover the entire module, including Kern's scalar and map exports.

| Build | Wasm bytes | Functions | V8 bytes | No inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern SIMD | 2005 | 3 | 5720 | 5076 |
| 56289ca | 1615 | 3 | 4180 | 3628 |
| C | 2500 | 1 | 6816 | 6816 |
| C++ | 2500 | 1 | 6816 | 6816 |
| Rust | 2454 | 1 | 5468 | 5468 |
| Zig | 2597 | 1 | 6708 | 6708 |
| AssemblyScript | 1680 | 1 | 4484 | 4484 |
| Direct AS | 903 | 1 | 1296 | 1296 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. These observations lack independent acceptance.

## Packed pixel results

This earlier comparison used the direct renderer from `56289ca`.

Median milliseconds per 960 × 400 frame on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Lower is faster. Each window pools 11 blocks from each order after three warmups per order. The last column compares unrounded medians. The copy uses identical Kern bytes in a separate instance. C and C++ also match byte for byte.

| Engine | Frames per block | Kern SIMD | Kern scalar | 69a8f35 | C | C++ | Rust | Zig | AssemblyScript | Kern copy | Kern SIMD vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 24 | 0.390 | 2.801 | 2.985 | 0.536 | 0.536 | 0.537 | 0.538 | 0.675 | 0.390 | lower |
| Chromium | 24 | 0.392 | 2.808 | 2.952 | 0.488 | 0.488 | 0.483 | 0.537 | 0.496 | 0.392 | lower |
| Firefox | 24 | 0.417 | 3.208 | 3.250 | 0.417 | 0.375 | 0.396 | 0.375 | 0.375 | 0.417 | higher |
| WebKit | 24 | 0.542 | 2.667 | 2.750 | 0.542 | 0.542 | 0.542 | 0.542 | 0.500 | 0.542 | higher |
| Node | 120 | 0.412 | 2.909 | 3.098 | 0.544 | 0.548 | 0.554 | 0.552 | 0.686 | 0.394 | lower |
| Chromium | 120 | 0.441 | 3.126 | 3.184 | 0.542 | 0.550 | 0.532 | 0.556 | 0.538 | 0.427 | lower |
| Firefox | 120 | 0.400 | 3.413 | 3.438 | 0.396 | 0.400 | 0.417 | 0.400 | 0.392 | 0.400 | higher |
| WebKit | 120 | 0.542 | 2.867 | 3.004 | 0.562 | 0.583 | 0.571 | 0.571 | 0.537 | 0.558 | higher |

### Paired frame blocks

Counts of blocks where Kern SIMD took less, equal or more time than each comparison in the same round. A tied time can reflect timer resolution.

| Engine | Frames per block | Kern scalar | 69a8f35 | C | C++ | Rust | Zig | AssemblyScript | Kern copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 24 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 21/0/1 | 22/0/0 | 10/0/12 |
| Chromium | 24 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 10/5/7 |
| Firefox | 24 | 22/0/0 | 22/0/0 | 8/5/9 | 5/7/10 | 5/11/6 | 6/8/8 | 2/12/8 | 6/11/5 |
| WebKit | 24 | 22/0/0 | 22/0/0 | 11/9/2 | 7/13/2 | 9/10/3 | 8/12/2 | 2/12/8 | 6/13/3 |
| Node | 120 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 22/0/0 | 6/0/16 |
| Chromium | 120 | 22/0/0 | 22/0/0 | 21/0/1 | 21/0/1 | 21/0/1 | 21/0/1 | 22/0/0 | 10/0/12 |
| Firefox | 120 | 22/0/0 | 22/0/0 | 8/7/7 | 11/5/6 | 11/4/7 | 8/6/8 | 6/4/12 | 9/3/10 |
| WebKit | 120 | 22/0/0 | 22/0/0 | 17/0/5 | 18/3/1 | 18/2/2 | 19/1/2 | 5/2/15 | 9/6/7 |

### Frame code sizes

V8 bytes cover every optimized function in the module. Kern exports main, map and render. Peer modules only expose the frame entry and memory.

| Build | Wasm bytes | Functions | V8 bytes | No inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern SIMD | 1615 | 3 | 4180 | 3628 |
| Kern scalar | 507 | 3 | 1092 | 1092 |
| 69a8f35 | 1044 | 3 | 2388 | 2120 |
| C | 1345 | 1 | 2828 | 2828 |
| C++ | 1345 | 1 | 2828 | 2828 |
| Rust | 1123 | 1 | 2164 | 2164 |
| Zig | 1405 | 1 | 2904 | 2904 |
| AssemblyScript | 903 | 1 | 1296 | 1296 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. These observations lack independent acceptance.

## Packed vector lengths

Median milliseconds for 2,097,152 resident pairs per call, lower is faster. Engines were Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Each cell includes 11 samples in each order after three warmups. Input staging and checking every output bit are outside the timer.

| Width | Engine | Loop | Kern | C | C++ | Rust | Zig | AssemblyScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| f32 | Node | Scalar | 3.893 | 3.943 | 3.888 | 3.964 | 3.932 | 3.91 |
| f32 | Node | SIMD | 2.57 | 2.716 | 2.603 | 2.8 | 2.656 | 2.595 |
| f32 | Chromium | Scalar | 3.95 | 3.95 | 3.9 | 4.05 | 3.9 | 3.9 |
| f32 | Chromium | SIMD | 2.6 | 2.65 | 2.6 | 2.75 | 2.6 | 2.7 |
| f32 | Firefox | Scalar | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 |
| f32 | Firefox | SIMD | 2.5 | 3.0 | 2.0 | 3.0 | 3.0 | 2.5 |
| f32 | WebKit | Scalar | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 |
| f32 | WebKit | SIMD | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 |
| f64 | Node | Scalar | 6.68 | 6.698 | 6.772 | 6.698 | 6.738 | 6.823 |
| f64 | Node | SIMD | 6.594 | 6.673 | 6.764 | 6.72 | 6.685 | 6.696 |
| f64 | Chromium | Scalar | 6.7 | 6.85 | 6.75 | 6.75 | 6.65 | 6.7 |
| f64 | Chromium | SIMD | 6.6 | 6.7 | 6.6 | 6.7 | 6.7 | 6.6 |
| f64 | Firefox | Scalar | 7.0 | 7.0 | 7.0 | 7.0 | 7.0 | 7.0 |
| f64 | Firefox | SIMD | 7.0 | 7.0 | 6.0 | 7.0 | 7.0 | 7.0 |
| f64 | WebKit | Scalar | 7.0 | 7.0 | 7.0 | 7.0 | 7.0 | 7.0 |
| f64 | WebKit | SIMD | 7.0 | 7.0 | 7.0 | 7.0 | 7.0 | 7.0 |

### Direct and guarded calls

The guarded control calls both procedures during initialization to preserve their internal word signatures. All timed calls use the same floating-point batch interface. The final columns count faster, equal and slower rounds in matched order.

| Width | Engine | Guarded | Direct | SIMD | Direct vs guarded | SIMD vs direct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| f32 | Node | 4.32 | 3.893 | 2.57 | 21/0/1 | 22/0/0 |
| f32 | Chromium | 4.3 | 3.95 | 2.6 | 22/0/0 | 22/0/0 |
| f32 | Firefox | 7.0 | 4.0 | 2.5 | 22/0/0 | 22/0/0 |
| f32 | WebKit | 5.0 | 4.0 | 3.0 | 12/10/0 | 22/0/0 |
| f64 | Node | 6.849 | 6.68 | 6.594 | 16/0/6 | 15/0/7 |
| f64 | Chromium | 6.8 | 6.7 | 6.6 | 16/1/5 | 10/4/8 |
| f64 | Firefox | 7.0 | 7.0 | 7.0 | 3/12/7 | 10/8/4 |
| f64 | WebKit | 7.0 | 7.0 | 7.0 | 2/13/7 | 6/14/2 |

### Vector module sizes

Each module contains both widths. Kern also exports the scalar procedures and keeps a private task memory. V8 counts cover optimized instructions for the whole module.

| Build | Wasm bytes | Functions | V8 bytes | No inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern | 458 | 6 | 1260 | 848 |
| Guarded | 608 | 8 | 1876 | 1264 |
| C | 325 | 2 | 892 | 892 |
| C++ | 325 | 2 | 892 | 892 |
| Rust | 749 | 2 | 1024 | 1024 |
| Zig | 318 | 2 | 988 | 988 |
| AssemblyScript | 269 | 2 | 948 | 948 |
| Kern SIMD | 788 | 6 | 2140 | 1744 |
| C SIMD | 768 | 2 | 2196 | 2196 |
| C++ SIMD | 768 | 2 | 2196 | 2196 |
| Rust SIMD | 843 | 2 | 2576 | 2576 |
| Zig SIMD | 802 | 2 | 2600 | 2600 |
| AssemblyScript SIMD | 567 | 2 | 1932 | 1932 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. These observations lack independent acceptance.

## Worker round trips

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Median milliseconds for 4,194,304 i64 readings, including worker messaging. Lower is faster. Copy keeps the original input. Move transfers it. The last columns compare each Kern median with the fastest peer at the displayed precision.

| Input | Engine | Default | Grouped | C | C++ | Zig | AssemblyScript | Rust | Default vs best | Grouped vs best |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| copy | Node | 30.214 | 26.97 | 31.664 | 33.184 | 25.713 | 26.87 | 37.363 | higher | higher |
| copy | Chromium | 25.8 | 25.3 | 26.75 | 27.05 | 25.75 | 27.95 | 31.85 | higher | lower |
| copy | Firefox | 26.0 | 24.0 | 27.5 | 28.0 | 27.0 | 28.0 | 33.0 | lower | lower |
| copy | WebKit | 17.5 | 16.0 | 18.0 | 16.0 | 17.0 | 20.0 | 25.0 | higher | tied |
| move | Node | 10.172 | 10.284 | 9.813 | 9.76 | 9.653 | 11.266 | 15.062 | higher | higher |
| move | Chromium | 10.35 | 9.95 | 11.1 | 10.9 | 10.8 | 12.7 | 16.4 | lower | lower |
| move | Firefox | 11.0 | 9.0 | 12.0 | 13.0 | 12.0 | 13.0 | 18.0 | lower | lower |
| move | WebKit | 12.5 | 12.0 | 12.0 | 12.0 | 12.0 | 15.0 | 20.5 | higher | tied |

### Worker schedules

Each schedule retains eleven rounds after three warmups. Counts give lower, equal and higher times for grouped versus default in all 22 matched rounds.

| Input | Engine | Forward default | Forward grouped | Reverse default | Reverse grouped | Grouped rounds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| copy | Node | 28.064 | 26.14 | 32.364 | 32.484 | 11/0/11 |
| copy | Chromium | 26.1 | 25.9 | 24.8 | 25 | 11/0/11 |
| copy | Firefox | 26 | 24 | 26 | 24 | 18/3/1 |
| copy | WebKit | 18 | 16 | 17 | 16 | 16/1/5 |
| move | Node | 10.342 | 10.444 | 10.105 | 10.258 | 9/0/13 |
| move | Chromium | 10.4 | 10 | 10.1 | 9.8 | 17/2/3 |
| move | Firefox | 11 | 9 | 11 | 9 | 15/4/3 |
| move | WebKit | 12 | 12 | 13 | 11 | 12/7/3 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct.

### Node allocation diagnostic

Medians for the original synchronous full-copy wrapper, in milliseconds. The last two columns count process-wide minor page faults before and during output allocation and copying. The median of the totals can differ from the sum of the medians.

| Instance | Stage | Wasm | Output | Total | Before output | During output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | 4.048 | 4.838 | 18.023 | 26.999 | 0.0 | 8193.0 |
| Grouped | 3.954 | 4.857 | 17.684 | 27.031 | 0.0 | 8193.0 |
| AssemblyScript loop | 5.443 | 6.378 | 16.595 | 27.764 | 0.0 | 8193.0 |
| Zig loop | 5.914 | 5.118 | 15.962 | 26.759 | 0.0 | 8193.0 |
| Kern B | 3.938 | 4.881 | 18.321 | 27.207 | 0.0 | 8193.0 |
| Grouped B | 3.955 | 4.855 | 14.402 | 23.365 | 0.0 | 8193.0 |
| AssemblyScript loop B | 5.408 | 6.377 | 15.874 | 28.631 | 0.0 | 8193.0 |
| Zig loop B | 5.465 | 5.085 | 15.287 | 26.567 | 0.0 | 8193.0 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased.

## Four rows per loop

Median milliseconds for 4,194,304 readings on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Lower is faster. A and B are separate instances of the grouped build. Each peer column shows the lower median from its source loop and the common Wasm loop. Both appear in the raw samples. The last columns compare each grouped median with the best peer at the precision shown.

| Mode | Width | Engine | A | C | C++ | Zig | AssemblyScript | Rust | B | A vs best | B vs best |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| prepared | i32 | Node | 4.246 | 4.879 | 4.851 | 4.641 | 6.123 | 11.106 | 4.261 | lower | lower |
| prepared | i32 | Chromium | 4.4 | 5.2 | 5.15 | 4.85 | 7.1 | 11.55 | 4.5 | lower | lower |
| prepared | i32 | Firefox | 5.0 | 7.0 | 7.0 | 7.0 | 8.0 | 11.0 | 5.0 | lower | lower |
| prepared | i32 | WebKit | 7.5 | 10.0 | 11.0 | 10.0 | 11.0 | 18.0 | 7.5 | lower | lower |
| copy | i32 | Node | 12.118 | 14.562 | 13.505 | 12.735 | 15.207 | 20.334 | 13.321 | lower | higher |
| copy | i32 | Chromium | 14.6 | 16.7 | 15.6 | 15.85 | 18.3 | 22.65 | 15.65 | lower | higher |
| copy | i32 | Firefox | 16.0 | 18.0 | 18.0 | 17.0 | 19.0 | 22.0 | 16.0 | lower | lower |
| copy | i32 | WebKit | 17.0 | 21.0 | 21.0 | 21.0 | 21.0 | 28.0 | 17.5 | lower | lower |
| prepared | i64 | Node | 4.982 | 5.362 | 5.395 | 5.177 | 6.372 | 10.154 | 4.931 | lower | lower |
| prepared | i64 | Chromium | 4.9 | 5.6 | 5.65 | 5.25 | 6.9 | 10.4 | 4.9 | lower | lower |
| prepared | i64 | Firefox | 5.0 | 8.0 | 8.0 | 7.0 | 8.0 | 13.0 | 5.0 | lower | lower |
| prepared | i64 | WebKit | 8.0 | 11.0 | 11.0 | 11.0 | 11.0 | 18.0 | 8.0 | lower | lower |
| copy | i64 | Node | 23.622 | 24.193 | 21.903 | 20.21 | 16.268 | 28.589 | 23.441 | higher | higher |
| copy | i64 | Chromium | 25.1 | 26.0 | 26.15 | 25.75 | 27.6 | 31.1 | 25.25 | lower | lower |
| copy | i64 | Firefox | 25.5 | 28.0 | 28.0 | 27.0 | 28.0 | 32.5 | 25.0 | lower | lower |
| copy | i64 | WebKit | 27.0 | 29.5 | 30.0 | 30.0 | 29.5 | 36.0 | 27.0 | lower | lower |

### Matched loop timings

Default uses one row per loop. Old uses the compiler at `206e386`. Counts show how often the grouped build had lower, equal and higher times than the default in 22 matched rounds.

| Mode | Width | Engine | Default A | Grouped A | A rounds | Default B | Grouped B | B rounds | Old A | Old B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| prepared | i32 | Node | 4.408 | 4.246 | 19/0/3 | 4.503 | 4.261 | 19/0/3 | 5.644 | 5.613 |
| prepared | i32 | Chromium | 4.5 | 4.4 | 16/0/6 | 4.55 | 4.5 | 13/2/7 | 5.6 | 5.8 |
| prepared | i32 | Firefox | 6.0 | 5.0 | 20/1/1 | 7.0 | 5.0 | 19/1/2 | 8.0 | 7.0 |
| prepared | i32 | WebKit | 9.5 | 7.5 | 14/6/2 | 9.5 | 7.5 | 22/0/0 | 13.0 | 12.0 |
| copy | i32 | Node | 12.248 | 12.118 | 10/0/12 | 12.159 | 13.321 | 8/0/14 | 13.733 | 13.34 |
| copy | i32 | Chromium | 16.1 | 14.6 | 17/0/5 | 15.8 | 15.65 | 11/0/11 | 16.45 | 16.7 |
| copy | i32 | Firefox | 18.0 | 16.0 | 19/1/2 | 17.0 | 16.0 | 17/3/2 | 18.0 | 18.5 |
| copy | i32 | WebKit | 19.5 | 17.0 | 15/3/4 | 20.0 | 17.5 | 20/1/1 | 23.0 | 21.0 |
| prepared | i64 | Node | 4.793 | 4.982 | 3/0/19 | 4.827 | 4.931 | 6/0/16 | 5.674 | 5.699 |
| prepared | i64 | Chromium | 4.9 | 4.9 | 11/0/11 | 5.0 | 4.9 | 14/2/6 | 5.85 | 6.1 |
| prepared | i64 | Firefox | 7.0 | 5.0 | 22/0/0 | 7.0 | 5.0 | 18/4/0 | 8.0 | 7.0 |
| prepared | i64 | WebKit | 10.0 | 8.0 | 22/0/0 | 11.0 | 8.0 | 21/0/1 | 13.0 | 13.0 |
| copy | i64 | Node | 20.887 | 23.622 | 9/0/13 | 22.837 | 23.441 | 10/0/12 | 25.392 | 24.179 |
| copy | i64 | Chromium | 24.25 | 25.1 | 8/0/14 | 24.95 | 25.25 | 14/0/8 | 25.3 | 25.7 |
| copy | i64 | Firefox | 27.5 | 25.5 | 19/2/1 | 28.0 | 25.0 | 18/3/1 | 28.0 | 28.0 |
| copy | i64 | WebKit | 30.0 | 27.0 | 20/0/2 | 30.0 | 27.0 | 20/1/1 | 31.0 | 32.0 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct.

### Four-row code size

The optimized and no-inlining columns sum native instruction bytes across all nine functions.

| Width | Build | Wasm bytes | Optimized bytes | Without inlining |
| --- | ---: | ---: | ---: | ---: |
| i32 | Kern | 778 | 3216 | 2108 |
| i32 | Grouped | 1144 | 3608 | 2500 |
| i64 | Kern | 707 | 2756 | 2056 |
| i64 | Grouped | 1057 | 3148 | 2448 |

## Returning arrays

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Median milliseconds per 4,194,304 inputs. Lower is faster. A and B are separate instances of the same Kern module. The last two columns compare each median with the lowest peer median at the displayed precision.

| Output | Width | Engine | Kern A | C | C++ | Zig | AssemblyScript | Rust | Kern B | A vs best | B vs best |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fresh | i32 | Node | 12.127 | 12.573 | 12.082 | 10.532 | 12.092 | 18.362 | 11.787 | higher | higher |
| fresh | i32 | Chromium | 14.05 | 13.7 | 13.45 | 13.2 | 16.6 | 21.1 | 13.55 | higher | higher |
| fresh | i32 | Firefox | 14.0 | 15.0 | 15.0 | 15.0 | 17.0 | 20.0 | 14.0 | lower | lower |
| fresh | i32 | WebKit | 16.0 | 17.0 | 15.0 | 15.0 | 18.0 | 18.0 | 17.0 | higher | higher |
| fresh | i64 | Node | 21.407 | 21.105 | 21.142 | 20.863 | 22.184 | 27.608 | 17.618 | higher | lower |
| fresh | i64 | Chromium | 21.8 | 22.15 | 21.8 | 22.2 | 24.05 | 28.25 | 22.65 | tied | higher |
| fresh | i64 | Firefox | 22.0 | 24.0 | 24.0 | 23.0 | 24.0 | 29.0 | 22.5 | lower | lower |
| fresh | i64 | WebKit | 27.0 | 26.0 | 26.5 | 27.0 | 27.0 | 33.0 | 27.0 | higher | higher |
| reuse | i32 | Node | 10.168 | 10.606 | 10.597 | 10.253 | 11.881 | 16.577 | 10.451 | lower | higher |
| reuse | i32 | Chromium | 10.05 | 10.75 | 10.85 | 10.4 | 12.75 | 17.3 | 10.55 | lower | higher |
| reuse | i32 | Firefox | 11.5 | 12.0 | 12.0 | 12.5 | 14.0 | 18.0 | 11.0 | lower | lower |
| reuse | i32 | WebKit | 14.5 | 14.0 | 12.0 | 12.5 | 16.0 | 16.0 | 15.0 | higher | higher |
| reuse | i64 | Node | 12.36 | 13.066 | 12.714 | 13.053 | 14.108 | 17.818 | 12.182 | lower | lower |
| reuse | i64 | Chromium | 12.5 | 13.6 | 13.1 | 12.95 | 15.25 | 18.6 | 12.55 | lower | lower |
| reuse | i64 | Firefox | 14.0 | 15.0 | 15.5 | 15.0 | 16.0 | 21.5 | 14.0 | lower | lower |
| reuse | i64 | WebKit | 18.0 | 18.0 | 18.0 | 18.0 | 18.0 | 24.0 | 18.0 | tied | tied |

### Same Wasm with the previous SDK

Previous uses the bindings at `abcddf3`. For fresh output it calls `map`. For reuse it copies through `prepareMap`. Counts give lower, equal and higher times relative to Previous in the 22 matched rounds.

| Output | Width | Engine | Previous | Kern A | A rounds | Kern B | B rounds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fresh | i32 | Node | 12.862 | 12.127 | 13/0/9 | 11.787 | 15/0/7 |
| fresh | i32 | Chromium | 15.65 | 14.05 | 15/0/7 | 13.55 | 19/0/3 |
| fresh | i32 | Firefox | 16.0 | 14.0 | 21/1/0 | 14.0 | 20/0/2 |
| fresh | i32 | WebKit | 18.0 | 16.0 | 19/2/1 | 17.0 | 18/3/1 |
| fresh | i64 | Node | 21.711 | 21.407 | 13/0/9 | 17.618 | 10/0/12 |
| fresh | i64 | Chromium | 24.7 | 21.8 | 19/0/3 | 22.65 | 18/0/4 |
| fresh | i64 | Firefox | 25.0 | 22.0 | 21/0/1 | 22.5 | 19/1/2 |
| fresh | i64 | WebKit | 28.0 | 27.0 | 15/5/2 | 27.0 | 13/4/5 |
| reuse | i32 | Node | 10.124 | 10.168 | 8/0/14 | 10.451 | 7/0/15 |
| reuse | i32 | Chromium | 10.05 | 10.05 | 12/0/10 | 10.55 | 5/0/17 |
| reuse | i32 | Firefox | 11.0 | 11.5 | 8/7/7 | 11.0 | 7/9/6 |
| reuse | i32 | WebKit | 13.5 | 14.5 | 2/6/14 | 15.0 | 1/4/17 |
| reuse | i64 | Node | 12.535 | 12.36 | 11/0/11 | 12.182 | 10/0/12 |
| reuse | i64 | Chromium | 12.85 | 12.5 | 12/2/8 | 12.55 | 13/0/9 |
| reuse | i64 | Firefox | 14.0 | 14.0 | 8/8/6 | 14.0 | 7/7/8 |
| reuse | i64 | WebKit | 18.0 | 18.0 | 5/7/10 | 18.0 | 8/7/7 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased.

## Private scalars across rows

Median milliseconds for 4,194,304 readings on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. A and B use independent instances. The peers here compiled their loops from source. The last two columns compare each Kern median against the lowest peer time across both loop styles at the displayed precision.

| Width | Mode | Engine | Kern A | C | C++ | Zig | AssemblyScript | Rust | Kern B | A vs best | B vs best |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | prepared | Node | 4.408 | 4.856 | 4.905 | 4.694 | 6.077 | 11.149 | 4.352 | lower | lower |
| i32 | prepared | Chromium | 4.4 | 5.4 | 5.0 | 4.8 | 6.8 | 11.2 | 4.7 | lower | lower |
| i32 | prepared | Firefox | 6.0 | 7.0 | 7.0 | 7.0 | 8.0 | 12.0 | 6.0 | tied | tied |
| i32 | prepared | WebKit | 10.0 | 11.0 | 8.5 | 8.5 | 10.0 | 13.5 | 9.0 | higher | higher |
| i32 | copy | Node | 13.727 | 13.796 | 13.093 | 13.224 | 14.675 | 20.747 | 13.138 | higher | higher |
| i32 | copy | Chromium | 14.65 | 16.5 | 15.6 | 17.05 | 17.95 | 24.0 | 15.05 | lower | lower |
| i32 | copy | Firefox | 16.0 | 17.0 | 17.0 | 17.0 | 19.0 | 22.5 | 16.5 | tied | higher |
| i32 | copy | WebKit | 20.0 | 20.0 | 19.0 | 17.0 | 20.0 | 23.5 | 20.0 | higher | higher |
| i64 | prepared | Node | 4.934 | 5.36 | 5.342 | 5.185 | 6.41 | 10.191 | 4.922 | lower | lower |
| i64 | prepared | Chromium | 5.0 | 5.5 | 5.5 | 5.25 | 6.9 | 10.2 | 4.9 | lower | lower |
| i64 | prepared | Firefox | 6.5 | 8.0 | 8.0 | 7.0 | 9.0 | 13.0 | 6.0 | higher | tied |
| i64 | prepared | WebKit | 10.0 | 10.0 | 11.0 | 10.5 | 11.0 | 17.0 | 10.0 | tied | tied |
| i64 | copy | Node | 25.489 | 23.67 | 24.357 | 25.039 | 24.463 | 30.951 | 26.178 | higher | higher |
| i64 | copy | Chromium | 24.45 | 25.7 | 26.2 | 25.6 | 27.6 | 29.85 | 25.35 | lower | lower |
| i64 | copy | Firefox | 25.0 | 27.0 | 27.0 | 25.5 | 27.0 | 32.0 | 25.0 | tied | tied |
| i64 | copy | WebKit | 30.0 | 29.0 | 29.5 | 29.5 | 29.5 | 36.0 | 29.0 | higher | tied |

### Matched batch builds

Old uses the same source compiled at `206e386`. Counts give the number of matched rounds with lower, equal and higher times on the new build. Both schedules contribute eleven rounds.

| Width | Mode | Engine | A | Old A | A paired | B | Old B | B paired |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | prepared | Node | 4.408 | 5.634 | 22/0/0 | 4.352 | 5.728 | 22/0/0 |
| i32 | prepared | Chromium | 4.4 | 14.9 | 22/0/0 | 4.7 | 5.75 | 21/0/1 |
| i32 | prepared | Firefox | 6.0 | 7.0 | 10/10/2 | 6.0 | 6.5 | 11/11/0 |
| i32 | prepared | WebKit | 10.0 | 13.0 | 22/0/0 | 9.0 | 12.0 | 21/0/1 |
| i32 | copy | Node | 13.727 | 15.102 | 15/0/7 | 13.138 | 14.878 | 14/0/8 |
| i32 | copy | Chromium | 14.65 | 26.5 | 19/0/3 | 15.05 | 16.75 | 15/0/7 |
| i32 | copy | Firefox | 16.0 | 17.0 | 15/6/1 | 16.5 | 17.0 | 10/8/4 |
| i32 | copy | WebKit | 20.0 | 23.0 | 20/1/1 | 20.0 | 22.0 | 18/1/3 |
| i64 | prepared | Node | 4.934 | 5.746 | 22/0/0 | 4.922 | 5.733 | 21/0/1 |
| i64 | prepared | Chromium | 5.0 | 5.95 | 21/0/1 | 4.9 | 5.75 | 22/0/0 |
| i64 | prepared | Firefox | 6.5 | 7.0 | 10/6/6 | 6.0 | 7.0 | 13/5/4 |
| i64 | prepared | WebKit | 10.0 | 12.5 | 18/0/4 | 10.0 | 12.0 | 22/0/0 |
| i64 | copy | Node | 25.489 | 24.084 | 6/0/16 | 26.178 | 24.619 | 8/0/14 |
| i64 | copy | Chromium | 24.45 | 26.35 | 16/0/6 | 25.35 | 26.35 | 13/1/8 |
| i64 | copy | Firefox | 25.0 | 26.0 | 13/2/7 | 25.0 | 26.0 | 10/7/5 |
| i64 | copy | WebKit | 30.0 | 30.5 | 11/2/9 | 29.0 | 31.5 | 19/1/2 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct. The independent acceptance test was not run.

### Peers with the common Wasm loop

Same schedules and units. Each peer uses the same scalar module and appended loop as the [previous comparison](#named-batch-results).

| Width | Mode | Engine | Kern A | C | C++ | Zig | AssemblyScript | Rust | Kern B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | prepared | Node | 4.408 | 8.316 | 7.983 | 10.849 | 6.704 | 16.262 | 4.352 |
| i32 | prepared | Chromium | 4.4 | 8.15 | 8.3 | 11.1 | 6.75 | 16.75 | 4.7 |
| i32 | prepared | Firefox | 6.0 | 6.0 | 7.0 | 6.0 | 7.0 | 10.0 | 6.0 |
| i32 | prepared | WebKit | 10.0 | 10.5 | 11.0 | 14.0 | 10.0 | 20.0 | 9.0 |
| i32 | copy | Node | 13.727 | 17.495 | 16.894 | 20.582 | 15.848 | 25.299 | 13.138 |
| i32 | copy | Chromium | 14.65 | 20.3 | 20.55 | 23.55 | 17.8 | 28.7 | 15.05 |
| i32 | copy | Firefox | 16.0 | 17.0 | 17.0 | 16.0 | 17.0 | 20.0 | 16.5 |
| i32 | copy | WebKit | 20.0 | 21.0 | 22.0 | 23.0 | 21.0 | 30.5 | 20.0 |
| i64 | prepared | Node | 4.934 | 10.965 | 10.921 | 10.938 | 6.867 | 13.993 | 4.922 |
| i64 | prepared | Chromium | 5.0 | 11.1 | 11.3 | 11.25 | 7.1 | 14.4 | 4.9 |
| i64 | prepared | Firefox | 6.5 | 8.0 | 7.0 | 6.0 | 7.0 | 11.5 | 6.0 |
| i64 | prepared | WebKit | 10.0 | 14.5 | 15.0 | 16.0 | 10.0 | 20.0 | 10.0 |
| i64 | copy | Node | 25.489 | 31.237 | 32.441 | 31.584 | 25.842 | 35.259 | 26.178 |
| i64 | copy | Chromium | 24.45 | 30.65 | 31.95 | 32.2 | 27.75 | 35.35 | 25.35 |
| i64 | copy | Firefox | 25.0 | 26.0 | 26.0 | 25.0 | 26.0 | 30.0 | 25.0 |
| i64 | copy | WebKit | 30.0 | 33.0 | 33.0 | 34.0 | 29.0 | 38.0 | 29.0 |

### Node i64 copy diagnostic

A separate run timed each phase of a 32 MiB copy with only the two Kern builds loaded. Each median uses 22 retained trials across two processes. The median of the totals can differ from the sum of the phase medians. All times are in milliseconds.

| Instance | Input copy | Wasm | Allocate and copy output | Total |
| --- | ---: | ---: | ---: | ---: |
| Kern | 4.347 | 4.891 | 14.796 | 24.188 |
| 206e386 | 4.303 | 5.769 | 14.605 | 25.003 |
| Kern B | 4.322 | 4.813 | 16.083 | 25.57 |
| Old B | 4.312 | 5.797 | 14.565 | 25.159 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased.

### Batch code size

V8 instruction bytes include every defined function. Kern exports three maps. Each source peer exports one. The original common-loop measurements are in the raw schedules.

| Width | Program | Wasm bytes | Functions | Optimized bytes | Without inlining |
| --- | ---: | ---: | ---: | ---: | ---: |
| i32 | Kern | 778 | 9 | 3216 | 2108 |
| i32 | 206e386 | 688 | 9 | 3076 | 1704 |
| i32 | C loop | 458 | 4 | 844 | 844 |
| i32 | C++ loop | 458 | 4 | 844 | 844 |
| i32 | Zig loop | 470 | 4 | 820 | 820 |
| i32 | AssemblyScript loop | 348 | 4 | 940 | 940 |
| i32 | Rust loop | 637 | 4 | 712 | 712 |
| i64 | Kern | 707 | 9 | 2756 | 2056 |
| i64 | 206e386 | 621 | 9 | 2612 | 1664 |
| i64 | C loop | 462 | 4 | 856 | 856 |
| i64 | C++ loop | 462 | 4 | 856 | 856 |
| i64 | Zig loop | 474 | 4 | 836 | 836 |
| i64 | AssemblyScript loop | 351 | 4 | 964 | 964 |
| i64 | Rust loop | 656 | 4 | 756 | 756 |

## Named batch results

These runs used the SDK at `206e386`. The new [batch comparison](#private-scalars-across-rows) retains both binaries.

Median milliseconds for 4,194,304 rows on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Prepared times start with resident input. Copy includes both input transfer and a fresh output array. A and B use the same Kern bytes. The last columns compare each against the lowest peer median at the displayed precision.

| Width | Mode | Engine | Kern A | C | C++ | Zig | AssemblyScript | Rust | Kern B | A vs best | B vs best |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | prepared | Node | 5.577 | 7.771 | 7.114 | 10.778 | 6.616 | 15.799 | 5.587 | lower | lower |
| i32 | prepared | Chromium | 5.7 | 7.85 | 7.7 | 13.15 | 6.7 | 16.1 | 5.7 | lower | lower |
| i32 | prepared | Firefox | 7.0 | 7.0 | 7.0 | 6.0 | 7.0 | 10.0 | 7.0 | higher | higher |
| i32 | prepared | WebKit | 11.5 | 10.5 | 11.5 | 10.0 | 10.0 | 16.5 | 11.5 | higher | higher |
| i32 | copy | Node | 14.361 | 16.671 | 17.817 | 21.177 | 15.931 | 25.685 | 13.853 | lower | lower |
| i32 | copy | Chromium | 15.65 | 18.05 | 18.65 | 21.3 | 16.8 | 26.0 | 15.85 | lower | lower |
| i32 | copy | Firefox | 16.5 | 17.0 | 17.0 | 16.0 | 17.0 | 20.0 | 17.0 | higher | higher |
| i32 | copy | WebKit | 20.0 | 19.0 | 19.0 | 20.0 | 20.0 | 28.0 | 21.5 | higher | higher |
| i64 | prepared | Node | 5.646 | 10.78 | 10.795 | 10.872 | 6.865 | 13.915 | 5.652 | lower | lower |
| i64 | prepared | Chromium | 5.7 | 11.15 | 11.05 | 11.0 | 7.0 | 13.95 | 14.45 | lower | higher |
| i64 | prepared | Firefox | 7.0 | 7.5 | 7.5 | 6.0 | 7.0 | 11.0 | 7.0 | higher | higher |
| i64 | prepared | WebKit | 12.0 | 14.0 | 14.0 | 15.0 | 10.0 | 19.0 | 12.0 | higher | higher |
| i64 | copy | Node | 25.784 | 29.746 | 31.908 | 32.551 | 26.109 | 33.043 | 26.068 | lower | lower |
| i64 | copy | Chromium | 24.4 | 30.25 | 30.7 | 30.1 | 25.8 | 33.1 | 34.25 | lower | higher |
| i64 | copy | Firefox | 25.0 | 26.0 | 26.0 | 24.5 | 25.0 | 30.0 | 25.0 | higher | higher |
| i64 | copy | WebKit | 30.0 | 33.0 | 32.5 | 34.0 | 29.0 | 38.0 | 30.0 | higher | higher |

### One call per event or one call per array

Both paths take a typed array and return an independent result. The scalar path uses the same Kern module as A. Counts give faster, equal and slower batch calls across 22 matched rounds.

| Width | Engine | Scalar ms | Copy A ms | Copy B ms | A paired | B paired |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | Node | 56.003 | 14.361 | 13.853 | 22/0/0 | 22/0/0 |
| i32 | Chromium | 71.5 | 15.65 | 15.85 | 22/0/0 | 22/0/0 |
| i32 | Firefox | 72.0 | 16.5 | 17.0 | 22/0/0 | 22/0/0 |
| i32 | WebKit | 123.0 | 20.0 | 21.5 | 22/0/0 | 22/0/0 |
| i64 | Node | 120.809 | 25.784 | 26.068 | 22/0/0 | 22/0/0 |
| i64 | Chromium | 112.8 | 24.4 | 34.25 | 22/0/0 | 22/0/0 |
| i64 | Firefox | 110.0 | 25.0 | 25.0 | 22/0/0 | 22/0/0 |
| i64 | WebKit | 269.5 | 30.0 | 30.0 | 22/0/0 | 22/0/0 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. The independent acceptance test was not run.

## Private totals

Kern uses the SDK in this checkout.

Median milliseconds for 1,048,576 events on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The shared loop calls each export from one JavaScript call site per width. Fixed uses a dedicated wrapper per target. The Wasm loop imports the same export and runs one call per event inside WebAssembly. Lower times are better.

| Width | Caller | Engine | Kern | 33f447f | C | C++ | Zig | AssemblyScript | Rust | Kern vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | shared | Node | 8.608 | 8.959 | 8.54 | 8.638 | 8.762 | 8.874 | 9.279 | higher |
| i32 | shared | Chromium | 10.85 | 11.05 | 10.2 | 10.0 | 10.15 | 11.0 | 11.4 | higher |
| i32 | shared | Firefox | 10.0 | 10.0 | 10.0 | 9.0 | 9.0 | 10.0 | 10.0 | higher |
| i32 | shared | WebKit | 51.0 | 50.5 | 50.5 | 50.0 | 50.5 | 50.5 | 51.0 | higher |
| i32 | fixed | Node | 8.994 | 9.244 | 8.446 | 8.48 | 8.436 | 9.27 | 9.733 | higher |
| i32 | fixed | Chromium | 11.5 | 11.5 | 10.6 | 10.7 | 10.65 | 11.45 | 12.0 | higher |
| i32 | fixed | Firefox | 12.0 | 12.0 | 11.5 | 11.0 | 11.0 | 12.0 | 12.5 | higher |
| i32 | fixed | WebKit | 9.0 | 9.0 | 8.0 | 9.0 | 9.0 | 9.0 | 10.0 | higher |
| i32 | wasm | Node | 3.41 | 3.702 | 3.08 | 3.091 | 3.136 | 3.484 | 4.059 | higher |
| i32 | wasm | Chromium | 4.6 | 4.3 | 3.9 | 3.85 | 3.9 | 4.55 | 5.1 | higher |
| i32 | wasm | Firefox | 4.0 | 4.5 | 4.0 | 4.0 | 4.0 | 4.0 | 5.0 | tied |
| i32 | wasm | WebKit | 4.0 | 4.0 | 3.0 | 3.0 | 3.0 | 4.0 | 4.0 | higher |
| i64 | shared | Node | 17.15 | 17.38 | 16.99 | 17.145 | 17.075 | 17.203 | 18.683 | higher |
| i64 | shared | Chromium | 18.55 | 20.8 | 16.15 | 16.2 | 16.15 | 20.3 | 16.7 | higher |
| i64 | shared | Firefox | 26.0 | 26.0 | 27.5 | 27.0 | 26.0 | 27.0 | 31.0 | tied |
| i64 | shared | WebKit | 92.0 | 94.0 | 93.0 | 93.5 | 93.5 | 92.0 | 94.5 | tied |
| i64 | fixed | Node | 17.257 | 17.41 | 17.047 | 16.853 | 16.928 | 17.264 | 18.025 | higher |
| i64 | fixed | Chromium | 15.75 | 15.45 | 15.05 | 15.1 | 14.65 | 15.3 | 16.45 | higher |
| i64 | fixed | Firefox | 16.5 | 16.0 | 16.0 | 16.0 | 16.0 | 16.0 | 17.0 | higher |
| i64 | fixed | WebKit | 43.0 | 43.0 | 44.5 | 44.0 | 45.0 | 44.0 | 45.0 | lower |
| i64 | wasm | Node | 3.436 | 3.714 | 3.082 | 3.139 | 3.083 | 3.505 | 4.077 | higher |
| i64 | wasm | Chromium | 5.5 | 4.9 | 3.9 | 3.9 | 4.0 | 4.6 | 4.5 | higher |
| i64 | wasm | Firefox | 4.0 | 5.0 | 4.0 | 4.0 | 4.0 | 4.0 | 5.0 | tied |
| i64 | wasm | WebKit | 4.5 | 5.0 | 5.0 | 5.0 | 5.0 | 5.0 | 6.0 | lower |

### Private total controls

The A and B instances for each build use identical bytes. The main table uses A. Each median pools all 22 retained samples across both schedules. Counts show the current build faster, tied and slower in matched rounds against the previous build, separately for A and B.

| Width | Caller | Engine | New A | New B | Old A | Old B | A paired | B paired |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | shared | Node | 8.608 | 8.493 | 8.959 | 8.954 | 20/0/2 | 20/0/2 |
| i32 | shared | Chromium | 10.85 | 11.0 | 11.05 | 11.0 | 16/0/6 | 13/1/8 |
| i32 | shared | Firefox | 10.0 | 10.0 | 10.0 | 10.0 | 10/10/2 | 15/7/0 |
| i32 | shared | WebKit | 51.0 | 51.0 | 50.5 | 51.0 | 9/4/9 | 10/5/7 |
| i32 | fixed | Node | 8.994 | 9.052 | 9.244 | 9.245 | 19/0/3 | 20/0/2 |
| i32 | fixed | Chromium | 11.5 | 11.3 | 11.5 | 11.45 | 11/1/10 | 13/0/9 |
| i32 | fixed | Firefox | 12.0 | 12.0 | 12.0 | 12.0 | 8/11/3 | 6/8/8 |
| i32 | fixed | WebKit | 9.0 | 9.0 | 9.0 | 9.0 | 8/10/4 | 7/7/8 |
| i32 | wasm | Node | 3.41 | 3.408 | 3.702 | 3.697 | 17/0/5 | 19/0/3 |
| i32 | wasm | Chromium | 4.6 | 4.6 | 4.3 | 4.3 | 2/1/19 | 2/0/20 |
| i32 | wasm | Firefox | 4.0 | 4.0 | 4.5 | 5.0 | 8/10/4 | 9/11/2 |
| i32 | wasm | WebKit | 4.0 | 4.0 | 4.0 | 4.0 | 9/11/2 | 8/13/1 |
| i64 | shared | Node | 17.15 | 17.146 | 17.38 | 17.444 | 16/0/6 | 20/0/2 |
| i64 | shared | Chromium | 18.55 | 18.4 | 20.8 | 20.8 | 22/0/0 | 21/0/1 |
| i64 | shared | Firefox | 26.0 | 27.0 | 26.0 | 26.0 | 6/4/12 | 7/1/14 |
| i64 | shared | WebKit | 92.0 | 93.0 | 94.0 | 93.0 | 12/3/7 | 9/4/9 |
| i64 | fixed | Node | 17.257 | 17.039 | 17.41 | 17.322 | 11/0/11 | 15/0/7 |
| i64 | fixed | Chromium | 15.75 | 15.5 | 15.45 | 15.6 | 9/0/13 | 12/1/9 |
| i64 | fixed | Firefox | 16.5 | 16.0 | 16.0 | 17.0 | 5/10/7 | 12/7/3 |
| i64 | fixed | WebKit | 43.0 | 44.0 | 43.0 | 44.0 | 10/6/6 | 9/2/11 |
| i64 | wasm | Node | 3.436 | 3.387 | 3.714 | 3.791 | 20/0/2 | 19/0/3 |
| i64 | wasm | Chromium | 5.5 | 4.4 | 4.9 | 4.85 | 9/0/13 | 22/0/0 |
| i64 | wasm | Firefox | 4.0 | 4.0 | 5.0 | 4.0 | 8/9/5 | 2/11/9 |
| i64 | wasm | WebKit | 4.5 | 5.0 | 5.0 | 5.0 | 9/9/4 | 7/10/5 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. The independent acceptance test was not run.

### Private total code size

Instruction counts in bytes include all defined functions compiled by V8 on this host. The separate loop modules are excluded.

| Width | Program | Wasm bytes | Functions | Optimized bytes | Without inlining |
| --- | ---: | ---: | ---: | ---: | ---: |
| i32 | Kern | 430 | 6 | 1240 | 904 |
| i32 | 33f447f | 475 | 6 | 1276 | 940 |
| i32 | C | 268 | 3 | 328 | 328 |
| i32 | C++ | 268 | 3 | 328 | 328 |
| i32 | Zig | 277 | 3 | 320 | 320 |
| i32 | AssemblyScript | 215 | 3 | 324 | 324 |
| i32 | Rust | 385 | 3 | 400 | 400 |
| i64 | Kern | 363 | 6 | 1216 | 856 |
| i64 | 33f447f | 397 | 6 | 1244 | 884 |
| i64 | C | 271 | 3 | 340 | 340 |
| i64 | C++ | 271 | 3 | 340 | 340 |
| i64 | Zig | 280 | 3 | 332 | 332 |
| i64 | AssemblyScript | 216 | 3 | 340 | 340 |
| i64 | Rust | 398 | 3 | 436 | 436 |

## Direct task entries

Kern uses the SDK at `33f447f`.

Median milliseconds for 1,048,576 events on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The shared loop calls each export from one JavaScript call site per width. Fixed uses a dedicated wrapper per target. The Wasm loop imports the same export and runs one call per event inside WebAssembly. Lower times are better.

| Width | Caller | Engine | Kern | 3d3ecec | C | C++ | Zig | AssemblyScript | Rust | Kern vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | shared | Node | 8.767 | 9.321 | 8.618 | 8.728 | 8.509 | 8.706 | 9.214 | higher |
| i32 | shared | Chromium | 11.6 | 11.7 | 10.2 | 10.05 | 10.05 | 11.05 | 11.3 | higher |
| i32 | shared | Firefox | 10.0 | 10.0 | 10.0 | 9.0 | 10.0 | 10.0 | 11.0 | higher |
| i32 | shared | WebKit | 52.0 | 51.0 | 50.0 | 50.0 | 52.0 | 50.0 | 50.5 | higher |
| i32 | fixed | Node | 9.279 | 9.494 | 8.296 | 8.417 | 8.356 | 9.173 | 9.799 | higher |
| i32 | fixed | Chromium | 11.8 | 12.0 | 10.9 | 10.6 | 10.5 | 11.1 | 11.7 | higher |
| i32 | fixed | Firefox | 13.0 | 12.5 | 12.0 | 12.0 | 11.5 | 12.0 | 13.0 | higher |
| i32 | fixed | WebKit | 9.0 | 10.0 | 8.0 | 8.0 | 8.0 | 8.5 | 9.0 | higher |
| i32 | wasm | Node | 3.813 | 3.945 | 3.055 | 3.257 | 3.129 | 3.549 | 4.036 | higher |
| i32 | wasm | Chromium | 5.75 | 6.05 | 4.15 | 4.0 | 3.8 | 4.6 | 5.25 | higher |
| i32 | wasm | Firefox | 5.0 | 5.0 | 4.0 | 4.0 | 4.0 | 4.0 | 5.0 | higher |
| i32 | wasm | WebKit | 4.0 | 5.0 | 3.0 | 4.0 | 3.0 | 4.0 | 4.0 | higher |
| i64 | shared | Node | 17.606 | 17.643 | 17.189 | 17.09 | 17.245 | 17.731 | 18.826 | higher |
| i64 | shared | Chromium | 20.4 | 20.6 | 15.85 | 17.05 | 16.4 | 20.0 | 16.5 | higher |
| i64 | shared | Firefox | 30.0 | 28.0 | 28.0 | 30.5 | 27.0 | 29.0 | 30.5 | higher |
| i64 | shared | WebKit | 93.5 | 96.0 | 95.5 | 96.0 | 96.0 | 95.0 | 99.0 | lower |
| i64 | fixed | Node | 17.509 | 17.358 | 17.023 | 16.85 | 16.953 | 17.403 | 18.111 | higher |
| i64 | fixed | Chromium | 15.7 | 15.9 | 15.85 | 15.7 | 15.6 | 16.1 | 16.4 | higher |
| i64 | fixed | Firefox | 17.0 | 17.0 | 17.0 | 17.0 | 17.0 | 16.0 | 18.0 | higher |
| i64 | fixed | WebKit | 45.5 | 45.0 | 47.0 | 45.0 | 44.5 | 46.5 | 46.5 | higher |
| i64 | wasm | Node | 3.724 | 3.852 | 3.413 | 3.371 | 3.116 | 3.54 | 4.076 | higher |
| i64 | wasm | Chromium | 5.05 | 4.65 | 3.9 | 4.3 | 3.95 | 4.75 | 4.55 | higher |
| i64 | wasm | Firefox | 5.0 | 5.0 | 4.0 | 4.0 | 4.0 | 4.0 | 5.0 | higher |
| i64 | wasm | WebKit | 5.0 | 5.0 | 5.0 | 5.0 | 5.0 | 5.0 | 6.0 | tied |

### Direct entry controls

The A and B instances for each build use identical bytes. The main table uses A. Each median pools all 22 retained samples across both schedules. Counts show the current build faster, tied and slower in matched rounds against the previous build, separately for A and B.

| Width | Caller | Engine | New A | New B | Old A | Old B | A paired | B paired |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | shared | Node | 8.767 | 8.965 | 9.321 | 9.303 | 19/0/3 | 18/0/4 |
| i32 | shared | Chromium | 11.6 | 10.8 | 11.7 | 11.5 | 15/2/5 | 18/0/4 |
| i32 | shared | Firefox | 10.0 | 10.0 | 10.0 | 11.0 | 6/10/6 | 9/8/5 |
| i32 | shared | WebKit | 52.0 | 51.0 | 51.0 | 51.5 | 8/5/9 | 10/5/7 |
| i32 | fixed | Node | 9.279 | 9.263 | 9.494 | 9.47 | 16/0/6 | 17/0/5 |
| i32 | fixed | Chromium | 11.8 | 11.3 | 12.0 | 12.0 | 19/0/3 | 17/0/5 |
| i32 | fixed | Firefox | 13.0 | 12.0 | 12.5 | 12.0 | 6/5/11 | 8/11/3 |
| i32 | fixed | WebKit | 9.0 | 10.0 | 10.0 | 9.0 | 16/6/0 | 7/10/5 |
| i32 | wasm | Node | 3.813 | 3.886 | 3.945 | 3.941 | 15/0/7 | 12/0/10 |
| i32 | wasm | Chromium | 5.75 | 4.4 | 6.05 | 5.3 | 18/2/2 | 22/0/0 |
| i32 | wasm | Firefox | 5.0 | 4.0 | 5.0 | 5.0 | 13/8/1 | 12/8/2 |
| i32 | wasm | WebKit | 4.0 | 4.0 | 5.0 | 4.5 | 12/9/1 | 8/11/3 |
| i64 | shared | Node | 17.606 | 17.492 | 17.643 | 17.696 | 10/0/12 | 11/0/11 |
| i64 | shared | Chromium | 20.4 | 20.4 | 20.6 | 20.85 | 15/2/5 | 15/0/7 |
| i64 | shared | Firefox | 30.0 | 27.0 | 28.0 | 28.0 | 9/1/12 | 13/1/8 |
| i64 | shared | WebKit | 93.5 | 97.5 | 96.0 | 95.5 | 11/2/9 | 8/4/10 |
| i64 | fixed | Node | 17.509 | 17.377 | 17.358 | 17.488 | 11/0/11 | 14/0/8 |
| i64 | fixed | Chromium | 15.7 | 16.15 | 15.9 | 16.3 | 16/0/6 | 12/2/8 |
| i64 | fixed | Firefox | 17.0 | 16.5 | 17.0 | 17.0 | 9/5/8 | 14/3/5 |
| i64 | fixed | WebKit | 45.5 | 44.0 | 45.0 | 45.5 | 10/3/9 | 13/3/6 |
| i64 | wasm | Node | 3.724 | 3.703 | 3.852 | 3.891 | 17/0/5 | 20/0/2 |
| i64 | wasm | Chromium | 5.05 | 4.9 | 4.65 | 4.75 | 3/0/19 | 5/2/15 |
| i64 | wasm | Firefox | 5.0 | 4.0 | 5.0 | 5.0 | 12/5/5 | 10/8/4 |
| i64 | wasm | WebKit | 5.0 | 5.0 | 5.0 | 5.0 | 7/10/5 | 4/15/3 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct. The independent acceptance test was not run.

### Direct entry code size

Instruction counts in bytes include all defined functions compiled by V8 on this host. The separate loop modules are excluded.

| Width | Program | Wasm bytes | Functions | Optimized bytes | Without inlining |
| --- | ---: | ---: | ---: | ---: | ---: |
| i32 | Kern | 475 | 6 | 1276 | 940 |
| i32 | 3d3ecec | 509 | 8 | 1620 | 1176 |
| i32 | C | 268 | 3 | 328 | 328 |
| i32 | C++ | 268 | 3 | 328 | 328 |
| i32 | Zig | 277 | 3 | 320 | 320 |
| i32 | AssemblyScript | 215 | 3 | 324 | 324 |
| i32 | Rust | 385 | 3 | 400 | 400 |
| i64 | Kern | 397 | 6 | 1244 | 884 |
| i64 | 3d3ecec | 413 | 6 | 1316 | 956 |
| i64 | C | 271 | 3 | 340 | 340 |
| i64 | C++ | 271 | 3 | 340 | 340 |
| i64 | Zig | 280 | 3 | 332 | 332 |
| i64 | AssemblyScript | 216 | 3 | 340 | 340 |
| i64 | Rust | 398 | 3 | 436 | 436 |

## Signed overflow comparisons

Kern uses the SDK at `3d3ecec`.

Median milliseconds for 1,048,576 events on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The shared loop calls each export from one JavaScript call site per width. Fixed uses a dedicated wrapper per target. The Wasm loop imports the same export and runs one call per event inside WebAssembly. Lower times are better.

| Width | Caller | Engine | Kern | 3f69ee1 | C | C++ | Zig | AssemblyScript | Rust | Kern vs fastest peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | shared | Node | 9.301 | 9.453 | 8.548 | 8.486 | 8.526 | 8.759 | 9.244 | higher |
| i32 | shared | Chromium | 11.6 | 12.85 | 10.3 | 10.85 | 10.05 | 11.2 | 12.2 | higher |
| i32 | shared | Firefox | 11.0 | 11.0 | 10.0 | 10.0 | 10.0 | 10.0 | 11.0 | higher |
| i32 | shared | WebKit | 52.0 | 54.5 | 52.0 | 51.0 | 53.0 | 52.5 | 51.5 | higher |
| i32 | fixed | Node | 9.54 | 9.946 | 8.363 | 8.289 | 8.318 | 9.238 | 9.724 | higher |
| i32 | fixed | Chromium | 12.35 | 13.4 | 11.1 | 11.25 | 11.25 | 11.8 | 12.65 | higher |
| i32 | fixed | Firefox | 13.0 | 13.0 | 11.0 | 11.0 | 12.0 | 12.0 | 13.0 | higher |
| i32 | fixed | WebKit | 10.0 | 10.0 | 9.0 | 9.0 | 9.0 | 9.0 | 10.0 | higher |
| i32 | wasm | Node | 3.919 | 4.029 | 3.03 | 3.08 | 3.057 | 3.435 | 3.983 | higher |
| i32 | wasm | Chromium | 5.7 | 7.15 | 4.15 | 4.1 | 4.0 | 4.85 | 5.3 | higher |
| i32 | wasm | Firefox | 5.0 | 5.0 | 4.0 | 4.0 | 4.0 | 4.0 | 5.0 | higher |
| i32 | wasm | WebKit | 4.0 | 5.0 | 3.0 | 3.0 | 3.0 | 4.0 | 4.0 | higher |
| i64 | shared | Node | 17.575 | 18.675 | 17.079 | 17.045 | 17.309 | 17.352 | 18.773 | higher |
| i64 | shared | Chromium | 21.1 | 21.05 | 17.0 | 17.0 | 16.65 | 21.65 | 17.6 | higher |
| i64 | shared | Firefox | 32.0 | 29.0 | 31.5 | 29.5 | 28.0 | 27.0 | 32.0 | higher |
| i64 | shared | WebKit | 97.0 | 96.5 | 93.5 | 94.5 | 96.0 | 97.5 | 99.0 | higher |
| i64 | fixed | Node | 17.307 | 17.697 | 16.993 | 17.012 | 16.878 | 17.209 | 18.068 | higher |
| i64 | fixed | Chromium | 16.3 | 16.85 | 15.8 | 15.6 | 15.9 | 16.3 | 17.0 | higher |
| i64 | fixed | Firefox | 18.0 | 18.0 | 16.0 | 16.0 | 17.5 | 16.0 | 18.0 | higher |
| i64 | fixed | WebKit | 47.0 | 44.5 | 47.5 | 46.0 | 45.5 | 45.5 | 47.5 | higher |
| i64 | wasm | Node | 3.829 | 3.895 | 3.431 | 3.208 | 3.116 | 3.813 | 4.093 | higher |
| i64 | wasm | Chromium | 4.7 | 4.65 | 3.95 | 4.0 | 4.1 | 4.8 | 4.95 | higher |
| i64 | wasm | Firefox | 5.0 | 5.0 | 4.0 | 4.0 | 4.0 | 4.0 | 5.0 | higher |
| i64 | wasm | WebKit | 5.0 | 5.0 | 5.0 | 5.0 | 5.0 | 5.0 | 6.0 | tied |

### Same binary controls

The A and B instances for each build use identical bytes. The main table uses A. Each median pools all 22 retained samples across both schedules. Counts show the current build faster, tied and slower in matched rounds against the previous build, separately for A and B.

| Width | Caller | Engine | New A | New B | Old A | Old B | A paired | B paired |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i32 | shared | Node | 9.301 | 9.299 | 9.453 | 9.452 | 15/0/7 | 18/0/4 |
| i32 | shared | Chromium | 11.6 | 11.95 | 12.85 | 13.0 | 14/0/8 | 14/0/8 |
| i32 | shared | Firefox | 11.0 | 10.5 | 11.0 | 11.0 | 6/8/8 | 15/6/1 |
| i32 | shared | WebKit | 52.0 | 51.5 | 54.5 | 53.0 | 10/5/7 | 11/4/7 |
| i32 | fixed | Node | 9.54 | 9.455 | 9.946 | 9.973 | 18/0/4 | 19/0/3 |
| i32 | fixed | Chromium | 12.35 | 13.0 | 13.4 | 12.35 | 18/0/4 | 13/1/8 |
| i32 | fixed | Firefox | 13.0 | 12.5 | 13.0 | 13.0 | 9/6/7 | 10/8/4 |
| i32 | fixed | WebKit | 10.0 | 10.0 | 10.0 | 10.0 | 10/10/2 | 12/5/5 |
| i32 | wasm | Node | 3.919 | 3.972 | 4.029 | 4.076 | 15/0/7 | 12/0/10 |
| i32 | wasm | Chromium | 5.7 | 5.65 | 7.15 | 5.55 | 13/0/9 | 4/4/14 |
| i32 | wasm | Firefox | 5.0 | 5.0 | 5.0 | 6.0 | 6/11/5 | 10/8/4 |
| i32 | wasm | WebKit | 4.0 | 5.0 | 5.0 | 5.0 | 13/7/2 | 9/11/2 |
| i64 | shared | Node | 17.575 | 17.647 | 18.675 | 18.706 | 20/0/2 | 20/0/2 |
| i64 | shared | Chromium | 21.1 | 21.85 | 21.05 | 20.85 | 1/0/21 | 2/0/20 |
| i64 | shared | Firefox | 32.0 | 28.0 | 29.0 | 28.0 | 7/4/11 | 11/2/9 |
| i64 | shared | WebKit | 97.0 | 94.5 | 96.5 | 97.0 | 13/2/7 | 13/4/5 |
| i64 | fixed | Node | 17.307 | 17.397 | 17.697 | 17.728 | 17/0/5 | 19/0/3 |
| i64 | fixed | Chromium | 16.3 | 16.0 | 16.85 | 16.85 | 11/1/10 | 13/3/6 |
| i64 | fixed | Firefox | 18.0 | 18.0 | 18.0 | 19.0 | 13/3/6 | 11/7/4 |
| i64 | fixed | WebKit | 47.0 | 45.5 | 44.5 | 46.0 | 6/4/12 | 14/3/5 |
| i64 | wasm | Node | 3.829 | 3.834 | 3.895 | 3.94 | 15/0/7 | 14/0/8 |
| i64 | wasm | Chromium | 4.7 | 4.85 | 4.65 | 5.1 | 8/3/11 | 18/1/3 |
| i64 | wasm | Firefox | 5.0 | 5.0 | 5.0 | 5.0 | 11/10/1 | 8/12/2 |
| i64 | wasm | WebKit | 5.0 | 5.0 | 5.0 | 5.0 | 7/14/1 | 10/12/0 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct. The independent acceptance test was not run.

### Code size for the paired builds

Instruction counts in bytes include all defined functions compiled by V8 on this host. The separate loop modules are excluded.

| Width | Program | Wasm bytes | Functions | Optimized bytes | Without inlining |
| --- | ---: | ---: | ---: | ---: | ---: |
| i32 | Kern | 509 | 8 | 1620 | 1176 |
| i32 | 3f69ee1 | 542 | 8 | 1688 | 1208 |
| i32 | C | 268 | 3 | 328 | 328 |
| i32 | C++ | 268 | 3 | 328 | 328 |
| i32 | Zig | 277 | 3 | 320 | 320 |
| i32 | AssemblyScript | 215 | 3 | 324 | 324 |
| i32 | Rust | 385 | 3 | 400 | 400 |
| i64 | Kern | 413 | 6 | 1316 | 956 |
| i64 | 3f69ee1 | 447 | 6 | 1352 | 992 |
| i64 | C | 271 | 3 | 340 | 340 |
| i64 | C++ | 271 | 3 | 340 | 340 |
| i64 | Zig | 280 | 3 | 332 | 332 |
| i64 | AssemblyScript | 216 | 3 | 340 | 340 |
| i64 | Rust | 398 | 3 | 436 | 436 |

## JavaScript Number calls

These measurements use the compiler at `3f69ee1`. See [private totals](#private-totals) for the current build.

Median milliseconds for 1,048,576 events on Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Each schedule retains 11 rounds after three warmups. The pooled rows use every sample from both schedules.

### One shared call site

| Run | Kern | C | C++ | Zig | AssemblyScript | Rust | JavaScript | Kern vs fastest Wasm peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node forward | 10.371 | 8.514 | 8.41 | 8.566 | 8.956 | 9.67 | 8.976 | higher |
| Node reverse | 9.923 | 9.099 | 8.464 | 8.587 | 9.031 | 9.685 | 8.984 | higher |
| Node pooled | 10.35 | 8.651 | 8.447 | 8.574 | 8.984 | 9.677 | 8.98 | higher |
| Chromium forward | 10.9 | 9.7 | 9.9 | 9.8 | 10.5 | 11 | 9.6 | higher |
| Chromium reverse | 10.8 | 9.8 | 9.7 | 9.7 | 10.1 | 10.9 | 9.5 | higher |
| Chromium pooled | 10.85 | 9.8 | 9.85 | 9.7 | 10.2 | 10.95 | 9.55 | higher |
| Firefox forward | 12 | 11 | 11 | 11 | 10 | 12 | 13 | higher |
| Firefox reverse | 11 | 10 | 10 | 10 | 10 | 11 | 13 | higher |
| Firefox pooled | 12.0 | 10.5 | 10.5 | 10.0 | 10.0 | 11.0 | 13.0 | higher |
| WebKit forward | 56 | 53 | 54 | 54 | 54 | 54 | 9 | higher |
| WebKit reverse | 54 | 51 | 51 | 50 | 52 | 52 | 9 | higher |
| WebKit pooled | 54.5 | 52.5 | 51.0 | 52.5 | 53.0 | 52.5 | 9.0 | higher |

### A separate call site for each method

The same loop calls a JavaScript wrapper with one fixed target. Each implementation gets its own wrapper.

| Run | Kern | C | C++ | Zig | AssemblyScript | Rust | JavaScript | Kern vs fastest Wasm peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node forward | 11.011 | 9.506 | 9.574 | 9.602 | 10.336 | 10.696 | 9.488 | higher |
| Node reverse | 12.009 | 9.469 | 9.81 | 9.527 | 10.249 | 11.106 | 9.487 | higher |
| Node pooled | 11.374 | 9.477 | 9.665 | 9.565 | 10.278 | 10.827 | 9.487 | higher |
| Chromium forward | 11.2 | 9.9 | 9.9 | 10 | 10.4 | 11.3 | 10.1 | higher |
| Chromium reverse | 11.4 | 9.6 | 9.7 | 9.7 | 10.1 | 11 | 9.7 | higher |
| Chromium pooled | 11.3 | 9.75 | 9.85 | 9.85 | 10.2 | 11.1 | 9.8 | higher |
| Firefox forward | 15 | 12 | 13 | 13 | 14 | 13 | 14 | higher |
| Firefox reverse | 14 | 12 | 13 | 12 | 12 | 13 | 13 | higher |
| Firefox pooled | 14.0 | 12.0 | 13.0 | 12.0 | 13.0 | 13.0 | 13.0 | higher |
| WebKit forward | 11 | 9 | 10 | 9 | 10 | 10 | 10 | higher |
| WebKit reverse | 11 | 10 | 9 | 9 | 10 | 10 | 9 | higher |
| WebKit pooled | 11.0 | 10.0 | 10.0 | 9.0 | 10.0 | 10.0 | 10.0 | higher |

### Conversions and argument checks

Pooled medians. Convert and Convert SDK take Numbers, use the i64 module and convert each result back to Number. The SDK columns include argument validation. The two BigInt controls start and end with BigInt64Array data, so their input and output costs differ.

| Engine | Fixed i32 | Convert | SDK i32 | Convert SDK | BigInt | Fixed BigInt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 11.374 | 35.528 | 15.165 | 36.326 | 16.112 | 15.083 |
| Chromium | 11.3 | 39.5 | 17.8 | 41.3 | 18.9 | 14.8 |
| Firefox | 14.0 | 25.0 | 18.5 | 27.0 | 32.0 | 20.0 |
| WebKit | 11.0 | 29.5 | 14.0 | 30.0 | 49.5 | 44.0 |

The identity controls return their argument unchanged. These times include array access and call dispatch.

| Engine | Shared i32 | Fixed i32 | Shared i64 | Fixed i64 |
| --- | ---: | ---: | ---: | ---: |
| Node | 7.48 | 6.452 | 14.739 | 12.81 |
| Chromium | 8.9 | 6.85 | 13.95 | 10.7 |
| Firefox | 10.0 | 12.0 | 28.0 | 17.0 |
| WebKit | 58.5 | 9.0 | 45.5 | 41.0 |

Counts of lower, equal and higher times in matched rounds. The first column compares the two SDK bindings. Every other comparison uses the fixed Kern i32 call site against the named fixed target.

| Engine | SDK vs Convert SDK | Convert | C | C++ | Zig | AssemblyScript | Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 22/0/0 | 22/0/0 | 0/0/22 | 0/0/22 | 0/0/22 | 1/0/21 | 4/0/18 |
| Chromium | 22/0/0 | 22/0/0 | 2/1/19 | 5/0/17 | 1/0/21 | 3/0/19 | 11/1/10 |
| Firefox | 22/0/0 | 22/0/0 | 1/0/21 | 1/1/20 | 0/0/22 | 2/3/17 | 2/9/11 |
| WebKit | 22/0/0 | 22/0/0 | 1/3/18 | 0/2/20 | 0/0/22 | 2/3/17 | 2/6/14 |

Host flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct. Small differences are uncertain.

### Number module sizes

V8 instruction bytes cover all defined functions. The i64 control is the unmodified rolling sum.

| Module | Wasm bytes | Functions | Optimized bytes | Without inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern | 542 | 8 | 1688 | 1208 |
| C | 268 | 3 | 328 | 328 |
| C++ | 268 | 3 | 328 | 328 |
| Zig | 277 | 3 | 320 | 320 |
| AssemblyScript | 215 | 3 | 324 | 324 |
| Rust | 385 | 3 | 400 | 400 |
| Kern i64 | 447 | 6 | 1352 | 992 |
| Identity | 56 | 2 | 32 | 32 |

## Rolling sum

This full-width study used the compiler at `a801805`. The same binary is the i64 baseline in the [paired study](#signed-overflow-comparisons).

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Median milliseconds for 1,048,576 calls. Each call receives one signed 64-bit sample and returns the sum of up to 64 valid samples. The last column compares raw Kern against the lowest Wasm peer median. C and C++ compiled to identical bytes. JavaScript uses BigInt.

| Run | Kern | C | C++ | Zig | AssemblyScript | Rust | JavaScript | Kern vs best Wasm peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node forward | 18.732 | 17.541 | 17.587 | 17.589 | 18.422 | 19.669 | 27.249 | higher |
| Node reverse | 20.354 | 18.144 | 18.547 | 18.482 | 18.55 | 19.943 | 28.047 | higher |
| Node pooled | 19.021 | 18.021 | 18.141 | 18.109 | 18.486 | 19.802 | 27.78 | higher |
| Chromium forward | 22.5 | 18 | 17.4 | 16.7 | 22.8 | 18.2 | 27.7 | higher |
| Chromium reverse | 20.7 | 16.6 | 17.4 | 16.6 | 21.5 | 17.3 | 26.2 | higher |
| Chromium pooled | 21.25 | 17.1 | 17.4 | 16.6 | 21.65 | 17.8 | 26.2 | higher |
| Firefox forward | 40 | 36 | 32 | 37 | 32 | 31 | 30 | higher |
| Firefox reverse | 30 | 35 | 31 | 38 | 29 | 35 | 21 | higher |
| Firefox pooled | 38.0 | 35.5 | 31.5 | 37.5 | 31.5 | 33.0 | 24.5 | higher |
| WebKit forward | 99 | 100 | 99 | 98 | 99 | 100 | 97 | higher |
| WebKit reverse | 99 | 100 | 104 | 104 | 102 | 101 | 100 | lower |
| WebKit pooled | 99.0 | 100.0 | 102.0 | 101.0 | 101.0 | 100.5 | 99.5 | lower |

### Event delivery

Pooled medians in milliseconds. Memory keeps the scalars in linear memory. Wrapper moves them into globals. 6934ee7 also guards eligible exports in place. Kern then removes checks proved redundant from private writes. Both SDK columns bind the same current module. Chunks sends one little-endian word per call. Batched sends 8,192 and delays results until the block is ready. These are different ways to deliver events to the same Kern algorithm.

| Engine | Memory | Wrapper | 6934ee7 | Kern | SDK a5f7827 | Kern SDK | Chunks | Batched |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 21.333 | 20.49 | 20.083 | 19.021 | 60.627 | 32.652 | 547.812 | 11.652 |
| Chromium | 34.3 | 22.1 | 21.15 | 21.25 | 60.45 | 31.15 | 714.15 | 9.3 |
| Firefox | 40.5 | 33.0 | 33.5 | 38.0 | 63.5 | 47.0 | 762.0 | 12.5 |
| WebKit | 104.0 | 102.5 | 100.0 | 99.0 | 102.0 | 69.0 | 1068.0 | 55.5 |

Matched rounds with lower, equal and higher elapsed time for the first method in each pair. Counts include both schedules. They describe the recorded runs and give no confidence guarantee.

| Engine | Wrapper vs memory | 6934ee7 vs wrapper | Kern vs 6934ee7 | SDK vs previous SDK | SDK vs chunks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Node | 14/0/8 | 17/0/5 | 15/0/7 | 22/0/0 | 22/0/0 |
| Chromium | 22/0/0 | 19/0/3 | 10/2/10 | 22/0/0 | 22/0/0 |
| Firefox | 14/1/7 | 10/0/12 | 6/2/14 | 19/0/3 | 22/0/0 |
| WebKit | 14/2/6 | 14/0/8 | 11/0/11 | 22/0/0 | 22/0/0 |

Host flags across these runs include cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct. Treat small differences as uncertain.

### Rolling sum order controls

Median milliseconds for 2,097,152 calls. A and B are separate instances made from identical bytes within each build. The reverse run swaps the creation order within each pair. The final columns count lower, equal and higher elapsed times for the new compiler against the previous one. Compare the spread within a build before interpreting differences between builds.

| Run | New A | New B | Old A | Old B | A paired | B paired |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Node forward | 43.616 | 43.427 | 43.954 | 44.184 | 10/0/1 | 7/0/4 |
| Node reverse | 37.359 | 37.924 | 37.645 | 38.525 | 6/0/5 | 6/0/5 |
| Chromium forward | 41.1 | 41.8 | 43.7 | 41.8 | 8/0/3 | 6/0/5 |
| Chromium reverse | 42.9 | 43.8 | 42.6 | 43.8 | 4/0/7 | 7/0/4 |
| Firefox forward | 69 | 71 | 67 | 65 | 4/0/7 | 4/0/7 |
| Firefox reverse | 66 | 66 | 65 | 67 | 5/1/5 | 4/2/5 |
| WebKit forward | 100 | 105 | 103 | 105 | 6/0/5 | 5/1/5 |
| WebKit reverse | 111 | 110 | 108 | 106 | 3/1/7 | 1/2/8 |

Host flags in the controls include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed.

### Rolling sum code size

Complete module sizes and V8 optimized instruction bytes for all defined functions on this host.

| Module | Wasm bytes | Functions | Optimized bytes | Without inlining |
| --- | ---: | ---: | ---: | ---: |
| Kern | 447 | 6 | 1352 | 992 |
| C | 271 | 3 | 340 | 340 |
| C++ | 271 | 3 | 340 | 340 |
| Zig | 280 | 3 | 332 | 332 |
| AssemblyScript | 216 | 3 | 340 | 340 |
| Rust | 398 | 3 | 436 | 436 |
| Kern memory | 569 | 8 | 1368 | 1268 |
| Kern wrapper | 513 | 8 | 1668 | 1208 |
| 6934ee7 | 505 | 6 | 1456 | 1096 |
| Chunks | 767 | 7 | 2868 | 1464 |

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
| Chromium 159.0.8154.58 | 11.60 | 31.00 | 12.60 | 42.40 | 67.80 | 44.30 |
| Firefox 162.0 | 12.00 | 27.00 | 12.00 | 25.00 | 37.00 | 29.00 |
| WebKit 27.2 | 15.00 | 22.00 | 14.00 | 67.00 | 67.00 | 67.00 |

## Calls with no output

Both paths use the same checked counter. Each row compares 15 shuffled rounds. Faster, equal and slower refer to `consume` versus `push` in the same round. Times are medians in milliseconds.

| Engine | Input | KiB | push | consume | Faster | Equal | Slower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | resident | 64 | 4.643 | 4.356 | 10 | 0 | 5 |
| Chromium | resident | 64 | 4.600 | 4.500 | 10 | 0 | 5 |
| Firefox | resident | 64 | 5.000 | 4.000 | 7 | 5 | 3 |
| WebKit | resident | 64 | 8.000 | 8.000 | 6 | 6 | 3 |
| Node | file | 64 | 10.288 | 9.670 | 10 | 0 | 5 |
| Chromium | file | 64 | 18.800 | 18.600 | 7 | 0 | 8 |
| Firefox | file | 64 | 44.000 | 43.000 | 11 | 1 | 3 |
| WebKit | file | 64 | 24.000 | 25.000 | 7 | 1 | 7 |
| Node | resident | 4 | 5.671 | 4.805 | 15 | 0 | 0 |
| Chromium | resident | 4 | 8.400 | 7.300 | 13 | 0 | 2 |
| Firefox | resident | 4 | 8.000 | 7.000 | 10 | 4 | 1 |
| WebKit | resident | 4 | 10.000 | 9.000 | 12 | 1 | 2 |
| Node | file | 4 | 9.971 | 9.717 | 11 | 0 | 4 |
| Chromium | file | 4 | 21.200 | 20.500 | 5 | 0 | 10 |
| Firefox | file | 4 | 48.000 | 45.000 | 8 | 3 | 4 |
| WebKit | file | 4 | 26.000 | 26.000 | 5 | 2 | 8 |

## One 16 MiB file with 64 KiB chunks

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 10.288 | 18.800 | 44.000 | 24.000 |
| Kern consume | 128 | 9.670 | 18.600 | 43.000 | 25.000 |
| Kern read | 192 | 10.950 | 21.700 | 47.000 | 26.000 |
| C aligned | 128 | 9.321 | 18.200 | 43.000 | 25.000 |
| C++ aligned | 128 | 9.860 | 17.800 | 42.000 | 26.000 |
| Rust | 128 | 12.246 | 21.900 | 48.000 | 28.000 |
| Zig SIMD | 128 | 10.094 | 18.100 | 43.000 | 27.000 |
| AssemblyScript SIMD | 128 | 10.380 | 20.600 | 44.000 | 25.000 |
| JavaScript | n/a | 84.814 | 99.800 | 84.000 | 35.000 |

## Four resident 16 MiB inputs with 64 KiB chunks

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 4.643 | 4.600 | 5.000 | 8.000 |
| Kern consume | 128 | 4.356 | 4.500 | 4.000 | 8.000 |
| Kern read | 192 | 6.921 | 6.800 | 7.000 | 11.000 |
| C aligned | 128 | 4.617 | 4.400 | 5.000 | 9.000 |
| C++ aligned | 128 | 4.376 | 4.200 | 5.000 | 8.000 |
| Rust | 128 | 14.643 | 12.800 | 14.000 | 18.000 |
| Zig SIMD | 128 | 5.736 | 5.600 | 6.000 | 10.000 |
| AssemblyScript SIMD | 128 | 5.738 | 5.400 | 6.000 | 9.000 |
| JavaScript | n/a | 280.978 | 319.600 | 97.000 | 45.000 |

## One 16 MiB file with 4 KiB chunks

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 9.971 | 21.200 | 48.000 | 26.000 |
| Kern consume | 128 | 9.717 | 20.500 | 45.000 | 26.000 |
| Kern read | 128 | 10.891 | 22.900 | 47.000 | 26.000 |
| C aligned | 128 | 9.410 | 20.100 | 44.000 | 27.000 |
| C++ aligned | 128 | 9.748 | 19.800 | 45.000 | 26.000 |
| Rust | 128 | 11.977 | 22.500 | 51.000 | 28.000 |
| Zig SIMD | 128 | 9.847 | 20.000 | 46.000 | 28.000 |
| AssemblyScript SIMD | 128 | 9.947 | 19.900 | 45.000 | 26.000 |
| JavaScript | n/a | 78.338 | 106.200 | 89.000 | 37.000 |

## Four resident 16 MiB inputs with 4 KiB chunks

Median milliseconds per block. Lower is faster.

| Implementation | Wasm KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 128 | 5.671 | 8.400 | 8.000 | 10.000 |
| Kern consume | 128 | 4.805 | 7.300 | 7.000 | 9.000 |
| Kern read | 128 | 7.414 | 7.400 | 9.000 | 11.000 |
| C aligned | 128 | 4.757 | 5.000 | 6.000 | 9.000 |
| C++ aligned | 128 | 4.526 | 4.300 | 5.000 | 9.000 |
| Rust | 128 | 14.657 | 13.800 | 15.000 | 20.000 |
| Zig SIMD | 128 | 5.468 | 5.500 | 7.000 | 10.000 |
| AssemblyScript SIMD | 128 | 5.832 | 5.700 | 7.000 | 11.000 |
| JavaScript | n/a | 276.369 | 317.300 | 105.000 | 46.000 |

## Streaming line endings

Milliseconds from a compiled module to the last owned output. Each cell is a median of 22 complete conversions. The previous SIMD version is `d008075`. [Protocol, controls and limits](#conversion-study).

| Engine | Input | Kern SIMD | Kern | d008075 | C | C++ | Zig | AssemblyScript | Rust | JavaScript |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | LF 8 MiB | 2.729 | 3.242 | 3.192 | 3.520 | 3.578 | 3.579 | 3.147 | 10.521 | 25.504 |
| Chromium | LF 8 MiB | 4.500 | 5.100 | 4.700 | 5.400 | 5.400 | 5.400 | 4.900 | 12.150 | 24.300 |
| Firefox | LF 8 MiB | 5.000 | 6.000 | 5.000 | 6.000 | 6.000 | 5.500 | 5.000 | 19.000 | 16.000 |
| WebKit | LF 8 MiB | 2.000 | 4.500 | 3.000 | 4.000 | 3.000 | 3.000 | 2.500 | 16.000 | 9.000 |
| Node | CRLF 4 MiB | 1.703 | 4.765 | 1.720 | 2.137 | 2.219 | 2.310 | 2.655 | 5.517 | 11.719 |
| Chromium | CRLF 4 MiB | 2.550 | 5.800 | 2.600 | 2.950 | 2.900 | 3.000 | 3.600 | 6.300 | 12.350 |
| Firefox | CRLF 4 MiB | 3.000 | 8.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 10.000 | 8.500 |
| WebKit | CRLF 4 MiB | 2.000 | 7.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 8.000 | 5.000 |
| Node | Binary 4 MiB | 1.501 | 4.548 | 1.509 | 1.749 | 1.712 | 1.802 | 1.773 | 5.292 | 9.737 |
| Chromium | Binary 4 MiB | 2.350 | 5.750 | 2.400 | 2.750 | 2.600 | 2.650 | 2.700 | 6.250 | 12.400 |
| Firefox | Binary 4 MiB | 2.000 | 8.000 | 2.500 | 2.500 | 3.000 | 3.000 | 3.000 | 10.000 | 8.000 |
| WebKit | Binary 4 MiB | 2.000 | 8.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 8.000 | 4.000 |
| Node | Dense 8 MiB | 3.408 | 10.791 | 3.521 | 18.976 | 19.046 | 17.934 | 18.594 | 14.465 | 22.869 |
| Chromium | Dense 8 MiB | 5.050 | 13.300 | 5.050 | 16.800 | 16.950 | 17.050 | 19.850 | 16.050 | 22.550 |
| Firefox | Dense 8 MiB | 5.000 | 14.000 | 5.000 | 23.500 | 24.000 | 24.000 | 21.000 | 20.000 | 21.500 |
| WebKit | Dense 8 MiB | 4.000 | 14.000 | 5.000 | 13.000 | 12.500 | 12.000 | 19.000 | 18.000 | 12.000 |

Previous time divided by Kern SIMD time ranged from 1.00× to 1.50× using unrounded medians. Compared with the lowest individual peer median at the displayed precision, Kern SIMD was lower in 12 cells, tied in 4 and higher in 0. C and C++ use identical Wasm.

| Engine | Input | Forward | Reverse | Pooled |
| --- | ---: | ---: | ---: | ---: |
| Node | LF | lower | lower | lower |
| Chromium | LF | lower | lower | lower |
| Firefox | LF | lower | tied | tied |
| WebKit | LF | tied | tied | lower |
| Node | CRLF | lower | lower | lower |
| Chromium | CRLF | lower | lower | lower |
| Firefox | CRLF | tied | tied | tied |
| WebKit | CRLF | tied | tied | tied |
| Node | Binary | lower | lower | lower |
| Chromium | Binary | lower | lower | lower |
| Firefox | Binary | lower | higher | lower |
| WebKit | Binary | tied | tied | tied |
| Node | Dense | lower | lower | lower |
| Chromium | Dense | lower | lower | lower |
| Firefox | Dense | lower | lower | lower |
| WebKit | Dense | lower | lower | lower |

### Paired converter results

Each cell counts rounds where the new SIMD time was lower / tied / higher than `d008075` on the same input. Times are rounded to 0.001 ms before comparing.

| Engine | Input | Forward | Reverse |
| --- | ---: | ---: | ---: |
| Node | LF | 7 / 0 / 4 | 9 / 0 / 2 |
| Chromium | LF | 4 / 1 / 6 | 7 / 0 / 4 |
| Firefox | LF | 4 / 4 / 3 | 4 / 4 / 3 |
| WebKit | LF | 3 / 2 / 6 | 6 / 4 / 1 |
| Node | CRLF | 7 / 0 / 4 | 5 / 0 / 6 |
| Chromium | CRLF | 6 / 1 / 4 | 5 / 3 / 3 |
| Firefox | CRLF | 3 / 2 / 6 | 2 / 4 / 5 |
| WebKit | CRLF | 5 / 4 / 2 | 4 / 3 / 4 |
| Node | Binary | 6 / 0 / 5 | 8 / 0 / 3 |
| Chromium | Binary | 4 / 3 / 4 | 6 / 2 / 3 |
| Firefox | Binary | 3 / 6 / 2 | 3 / 6 / 2 |
| WebKit | Binary | 4 / 5 / 2 | 8 / 2 / 1 |
| Node | Dense | 4 / 0 / 7 | 9 / 0 / 2 |
| Chromium | Dense | 2 / 3 / 6 | 6 / 0 / 5 |
| Firefox | Dense | 5 / 3 / 3 | 3 / 4 / 4 |
| WebKit | Dense | 6 / 0 / 5 | 5 / 6 / 0 |

### Longer converter controls

Median milliseconds over 11 rounds. Each version occupies two slots with identical Wasm. The input repeats the same tile four times as often. Each call starts a fresh instance.

| Engine | Input | Order | new A | old A | old B | new B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | LF 32 MiB | forward | 13.600 | 15.297 | 11.204 | 12.662 |
| Node | CRLF 16 MiB | forward | 7.392 | 7.147 | 6.859 | 6.862 |
| Node | Binary 16 MiB | forward | 5.814 | 6.244 | 5.982 | 9.788 |
| Node | Dense 32 MiB | forward | 14.484 | 14.100 | 15.288 | 17.623 |
| Chromium | LF 32 MiB | forward | 21.600 | 23.000 | 20.600 | 23.200 |
| Chromium | CRLF 16 MiB | forward | 11.700 | 11.700 | 14.400 | 11.400 |
| Chromium | Binary 16 MiB | forward | 11.600 | 11.100 | 10.800 | 10.800 |
| Chromium | Dense 32 MiB | forward | 21.200 | 24.300 | 20.700 | 21.600 |
| Firefox | LF 32 MiB | forward | 19.000 | 21.000 | 21.000 | 20.000 |
| Firefox | CRLF 16 MiB | forward | 12.000 | 13.000 | 13.000 | 12.000 |
| Firefox | Binary 16 MiB | forward | 10.000 | 10.000 | 11.000 | 10.000 |
| Firefox | Dense 32 MiB | forward | 20.000 | 21.000 | 20.000 | 20.000 |
| WebKit | LF 32 MiB | forward | 10.000 | 11.000 | 11.000 | 10.000 |
| WebKit | CRLF 16 MiB | forward | 8.000 | 7.000 | 8.000 | 7.000 |
| WebKit | Binary 16 MiB | forward | 5.000 | 7.000 | 6.000 | 6.000 |
| WebKit | Dense 32 MiB | forward | 15.000 | 14.000 | 14.000 | 13.000 |
| Node | LF 32 MiB | reverse | 14.386 | 12.690 | 15.281 | 12.879 |
| Node | CRLF 16 MiB | reverse | 7.020 | 6.994 | 7.078 | 6.852 |
| Node | Binary 16 MiB | reverse | 5.714 | 5.990 | 6.051 | 6.206 |
| Node | Dense 32 MiB | reverse | 14.816 | 15.053 | 14.636 | 14.732 |
| Chromium | LF 32 MiB | reverse | 21.600 | 20.000 | 23.100 | 21.200 |
| Chromium | CRLF 16 MiB | reverse | 10.900 | 11.200 | 12.000 | 10.900 |
| Chromium | Binary 16 MiB | reverse | 10.000 | 9.900 | 10.100 | 9.800 |
| Chromium | Dense 32 MiB | reverse | 23.300 | 20.300 | 23.800 | 22.000 |
| Firefox | LF 32 MiB | reverse | 18.000 | 20.000 | 20.000 | 19.000 |
| Firefox | CRLF 16 MiB | reverse | 13.000 | 13.000 | 12.000 | 12.000 |
| Firefox | Binary 16 MiB | reverse | 11.000 | 11.000 | 11.000 | 11.000 |
| Firefox | Dense 32 MiB | reverse | 20.000 | 21.000 | 21.000 | 21.000 |
| WebKit | LF 32 MiB | reverse | 11.000 | 10.000 | 10.000 | 11.000 |
| WebKit | CRLF 16 MiB | reverse | 7.000 | 7.000 | 8.000 | 7.000 |
| WebKit | Binary 16 MiB | reverse | 8.000 | 6.000 | 6.000 | 6.000 |
| WebKit | Dense 32 MiB | reverse | 16.000 | 16.000 | 15.000 | 15.000 |

Pooled median milliseconds for 44 observations per version. Each pool contains both copy labels in both orders. The same input tiles repeat.

| Engine | Input | Kern SIMD | d008075 |
| --- | ---: | ---: | ---: |
| Node | LF 32 MiB | 13.052 | 13.088 |
| Node | CRLF 16 MiB | 6.969 | 7.030 |
| Node | Binary 16 MiB | 5.924 | 6.083 |
| Node | Dense 32 MiB | 14.814 | 14.699 |
| Chromium | LF 32 MiB | 21.750 | 20.850 |
| Chromium | CRLF 16 MiB | 11.350 | 11.700 |
| Chromium | Binary 16 MiB | 10.650 | 10.800 |
| Chromium | Dense 32 MiB | 21.950 | 22.650 |
| Firefox | LF 32 MiB | 19.000 | 20.000 |
| Firefox | CRLF 16 MiB | 12.000 | 13.000 |
| Firefox | Binary 16 MiB | 10.000 | 11.000 |
| Firefox | Dense 32 MiB | 20.000 | 21.000 |
| WebKit | LF 32 MiB | 10.000 | 10.000 |
| WebKit | CRLF 16 MiB | 8.000 | 8.000 |
| WebKit | Binary 16 MiB | 6.000 | 6.000 |
| WebKit | Dense 32 MiB | 14.500 | 14.500 |

### Converter startup and memory

First-use milliseconds in forward / reverse order, including compilation for Wasm, instantiation and one 64 KiB input through EOF. These are single observations. A zero means the timer did not advance. Host code and inputs were already loaded. Memory is the linear capacity after opening a session. Native code sizes come from a separate V8 run with inlining disabled.

| Converter | Wasm B | V8 B | Linear KiB | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern SIMD | 3455 | 3912 | 192 | 0.983 / 0.385 | 1.300 / 0.500 | 8.000 / 0.000 | 6.000 / 1.000 |
| Kern | 1126 | 2904 | 192 | 0.583 / 0.468 | 0.600 / 0.900 | 5.000 / 3.000 | 1.000 / 5.000 |
| d008075 | 3361 | 3676 | 192 | 0.393 / 0.985 | 0.500 / 2.100 | 0.000 / 0.000 | 1.000 / 1.000 |
| C | 511 | 1360 | 192 | 1.002 / 0.210 | 0.600 / 0.400 | 1.000 / 1.000 | 6.000 / 1.000 |
| C++ | 511 | 1360 | 192 | 0.198 / 0.267 | 0.300 / 0.500 | 0.000 / 0.000 | 1.000 / 3.000 |
| Zig | 506 | 1364 | 192 | 0.256 / 2.336 | 0.800 / 2.800 | 0.000 / 0.000 | 2.000 / 3.000 |
| AssemblyScript | 315 | 808 | 192 | 0.245 / 0.309 | 0.300 / 0.800 | 0.000 / 1.000 | 1.000 / 2.000 |
| Rust | 336 | 736 | 192 | 2.229 / 1.535 | 1.500 / 0.800 | 0.000 / 2.000 | 1.000 / 4.000 |
| JavaScript | n/a | n/a | n/a | 1.501 / 1.823 | 2.300 / 1.900 | 2.000 / 4.000 | 2.000 / 4.000 |

## Counting fixed records in a full Kern program

Milliseconds for 12 fresh transactions, each processing 4,096 records of 64 bytes. The columns keep both runs separate. [Protocol and results](#record-study).

| Engine | 99c53c5 first | 99c53c5 second | Kern first | Kern second |
| --- | ---: | ---: | ---: | ---: |
| Node | 3.071 | 2.985 | 2.928 | 2.848 |
| Chromium | 2.900 | 3.200 | 2.800 | 3.300 |
| Firefox | 7.000 | 7.000 | 6.000 | 8.000 |
| WebKit | 9.000 | 8.000 | 8.000 | 8.000 |

## Calling a counter from JavaScript or Wasm

Milliseconds per 1,048,576 answers. Each cell is the median of the 30 retained blocks. JS makes one host call per answer. Wasm makes one host call per block.

### 64 bytes known at compile time

| Engine | Caller | Kern | C | C++ | AssemblyScript | Zig | Rust | 99c53c5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | JS | 11.865 | 11.076 | 11.082 | 13.347 | 11.083 | 16.221 | 13.907 |
| Node | Wasm | 2.924 | 2.846 | 2.844 | 5.170 | 2.844 | 9.059 | 4.910 |
| Chromium | JS | 12.800 | 12.600 | 13.050 | 12.650 | 12.400 | 17.800 | 14.400 |
| Chromium | Wasm | 2.800 | 2.900 | 2.900 | 2.900 | 2.800 | 9.100 | 4.900 |
| Firefox | JS | 10.000 | 10.000 | 9.500 | 12.000 | 9.000 | 15.500 | 13.000 |
| Firefox | Wasm | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 9.000 | 6.000 |
| WebKit | JS | 20.000 | 19.000 | 19.000 | 25.000 | 19.000 | 23.000 | 21.000 |
| WebKit | Wasm | 4.000 | 3.000 | 3.000 | 5.000 | 3.000 | 10.000 | 4.000 |

### 64 bytes passed at runtime

| Engine | Caller | Kern | C | C++ | AssemblyScript | Zig | Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | JS | 13.392 | 12.101 | 12.117 | 12.657 | 13.132 | 23.420 |
| Node | Wasm | 5.428 | 6.190 | 6.197 | 4.673 | 5.944 | 15.667 |
| Chromium | JS | 14.400 | 13.900 | 13.600 | 14.050 | 14.300 | 23.500 |
| Chromium | Wasm | 5.400 | 5.300 | 5.300 | 4.750 | 5.950 | 14.300 |
| Firefox | JS | 13.000 | 13.000 | 13.000 | 11.000 | 13.000 | 23.000 |
| Firefox | Wasm | 6.000 | 5.000 | 5.000 | 4.000 | 5.000 | 14.000 |
| WebKit | JS | 20.000 | 20.000 | 22.500 | 24.500 | 21.000 | 28.500 |
| WebKit | Wasm | 4.000 | 5.000 | 5.000 | 6.000 | 6.000 | 12.500 |

### All lengths from 0 through 127

| Engine | Caller | Kern | C | C++ | AssemblyScript | Zig | Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | JS | 14.657 | 14.132 | 14.137 | 17.335 | 17.139 | 24.757 |
| Node | Wasm | 7.625 | 7.496 | 7.495 | 8.828 | 10.054 | 17.740 |
| Chromium | JS | 16.000 | 15.100 | 15.100 | 18.600 | 17.900 | 24.300 |
| Chromium | Wasm | 7.600 | 7.300 | 7.300 | 8.900 | 9.600 | 15.600 |
| Firefox | JS | 15.000 | 15.500 | 15.000 | 16.500 | 15.000 | 24.000 |
| Firefox | Wasm | 7.500 | 6.000 | 6.000 | 9.000 | 8.000 | 17.000 |
| WebKit | JS | 22.000 | 23.000 | 24.000 | 31.000 | 25.000 | 30.000 |
| WebKit | Wasm | 7.000 | 7.000 | 7.000 | 11.000 | 9.000 | 14.000 |

## Repeating the same byte counters

Each row compares six size medians to the best peer median. The two earlier runs allocated a private memory for each driver. The last two runs give all drivers the same memory. The Wasm function bodies are identical across the first three runs. Only Kern SIMD changed in the last run. Times are rounded to the nearest microsecond before comparison so floating point residue cannot decide a tie.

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
| 9a71f46 | Node | 6 | 0 | 0 |
| 9a71f46 | Chromium | 4 | 1 | 1 |
| 9a71f46 | Firefox | 1 | 4 | 1 |
| 9a71f46 | WebKit | 0 | 6 | 0 |
| 9a71f46 | Total | 11 | 11 | 2 |
| Current | Node | 6 | 0 | 0 |
| Current | Chromium | 5 | 1 | 0 |
| Current | Firefox | 1 | 4 | 1 |
| Current | WebKit | 1 | 5 | 0 |
| Current | Total | 13 | 10 | 1 |

## Matched reduction in Kern and Clang

Median milliseconds per block across two runs of 21 rounds each. The second schedule mirrors the first. C paired and C++ paired use identical bytes. Their difference gives one indication of timing noise. [All rounds and check counts](count-matched.json) include the call counts for each size.

| Engine | Bytes | Kern | C aligned | AssemblyScript | C paired | C++ paired |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 64 | 6.457 | 6.139 | 6.260 | 5.745 | 5.668 |
| Node | 1,021 | 3.586 | 3.984 | 6.943 | 3.986 | 3.931 |
| Node | 4,093 | 4.098 | 5.061 | 11.562 | 4.852 | 4.930 |
| Node | 65,536 | 4.158 | 5.158 | 10.120 | 4.778 | 4.783 |
| Node | 524,309 | 4.490 | 5.779 | 11.293 | 5.070 | 5.193 |
| Node | 1,048,576 | 3.888 | 5.039 | 10.046 | 4.582 | 4.607 |
| Chromium | 64 | 7.400 | 7.150 | 7.300 | 7.050 | 7.000 |
| Chromium | 1,021 | 3.850 | 4.200 | 7.450 | 4.200 | 4.300 |
| Chromium | 4,093 | 4.300 | 5.300 | 12.100 | 5.200 | 5.150 |
| Chromium | 65,536 | 4.200 | 5.200 | 10.400 | 4.900 | 5.000 |
| Chromium | 524,309 | 3.900 | 5.000 | 10.000 | 4.700 | 4.700 |
| Chromium | 1,048,576 | 4.300 | 5.400 | 11.100 | 5.200 | 5.100 |
| Firefox | 64 | 7.000 | 7.000 | 6.000 | 7.000 | 7.000 |
| Firefox | 1,021 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 |
| Firefox | 4,093 | 5.000 | 6.000 | 16.000 | 6.000 | 7.000 |
| Firefox | 65,536 | 5.000 | 6.000 | 11.000 | 5.000 | 5.000 |
| Firefox | 524,309 | 4.000 | 5.000 | 11.000 | 5.000 | 5.000 |
| Firefox | 1,048,576 | 4.000 | 5.000 | 11.000 | 5.000 | 5.000 |
| WebKit | 64 | 9.000 | 9.000 | 11.000 | 9.000 | 10.000 |
| WebKit | 1,021 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 |
| WebKit | 4,093 | 5.000 | 5.000 | 13.000 | 5.000 | 5.000 |
| WebKit | 65,536 | 5.000 | 5.000 | 11.000 | 5.000 | 5.000 |
| WebKit | 524,309 | 4.000 | 5.000 | 10.000 | 5.000 | 5.000 |
| WebKit | 1,048,576 | 4.000 | 5.000 | 10.000 | 5.000 | 5.000 |

## Does allocation order matter?

Median milliseconds per 256 calls on 1 MiB. Each half contains four copies of each implementation, with 15 rounds per copy. First and last refer to construction order. All five runs use the same timed order. [Both sizes and every round](allocation.json).

| Engine | Layout | Kern first | Kern last | C first | C last |
| --- | ---: | ---: | ---: | ---: | ---: |
| Node | separate | 2.989 | 2.994 | 3.407 | 3.445 |
| Node | reversed | 3.046 | 3.043 | 3.429 | 3.474 |
| Node | common | 3.024 | 3.031 | 3.420 | 3.402 |
| Node | common-reversed | 3.142 | 3.109 | 3.543 | 3.519 |
| Node | occupied | 3.060 | 3.076 | 3.446 | 3.466 |
| Chromium | separate | 3.000 | 3.000 | 3.500 | 3.500 |
| Chromium | reversed | 3.100 | 3.100 | 3.600 | 3.500 |
| Chromium | common | 3.100 | 3.200 | 3.500 | 3.500 |
| Chromium | common-reversed | 3.000 | 3.000 | 3.400 | 3.400 |
| Chromium | occupied | 3.100 | 3.100 | 3.500 | 3.500 |
| Firefox | separate | 3.000 | 3.000 | 4.000 | 4.000 |
| Firefox | reversed | 3.000 | 3.000 | 4.000 | 4.000 |
| Firefox | common | 3.000 | 3.000 | 3.500 | 4.000 |
| Firefox | common-reversed | 3.000 | 3.000 | 4.000 | 4.000 |
| Firefox | occupied | 3.000 | 3.000 | 4.000 | 3.500 |
| WebKit | separate | 3.000 | 5.000 | 4.000 | 6.000 |
| WebKit | reversed | 3.000 | 5.000 | 4.000 | 6.000 |
| WebKit | common | 3.000 | 3.000 | 3.000 | 4.000 |
| WebKit | common-reversed | 3.000 | 3.000 | 3.000 | 3.000 |
| WebKit | occupied | 5.000 | 5.000 | 6.000 | 6.000 |

## Paired counters with 0 prior memories

Block medians in milliseconds over three trials of 15 rounds each. Both versions use the same memory. Faster and slower compare the current compiler with its predecessor in each round. Times are rounded to the nearest microsecond.

| Engine | Bytes | 9a71f46 | Current | Change | Faster | Equal | Slower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 64 | 4.243 | 4.210 | -0.8% | 28 | 1 | 16 |
| Node | 1,021 | 3.099 | 2.982 | -3.8% | 43 | 0 | 2 |
| Node | 4,093 | 3.681 | 3.632 | -1.3% | 25 | 0 | 20 |
| Node | 65,536 | 3.146 | 3.065 | -2.6% | 39 | 0 | 6 |
| Node | 524,309 | 3.081 | 3.017 | -2.1% | 41 | 0 | 4 |
| Node | 1,048,576 | 2.995 | 2.927 | -2.3% | 44 | 0 | 1 |
| Chromium | 64 | 5.300 | 5.200 | -1.9% | 31 | 3 | 11 |
| Chromium | 1,021 | 3.400 | 3.400 | +0.0% | 24 | 12 | 9 |
| Chromium | 4,093 | 3.900 | 3.900 | +0.0% | 18 | 13 | 14 |
| Chromium | 65,536 | 3.200 | 3.100 | -3.1% | 26 | 13 | 6 |
| Chromium | 524,309 | 3.100 | 3.000 | -3.2% | 29 | 11 | 5 |
| Chromium | 1,048,576 | 3.100 | 3.000 | -3.2% | 28 | 14 | 3 |
| Firefox | 64 | 10.000 | 9.000 | -10.0% | 23 | 11 | 11 |
| Firefox | 1,021 | 4.000 | 3.000 | -25.0% | 18 | 16 | 11 |
| Firefox | 4,093 | 7.000 | 7.000 | +0.0% | 15 | 11 | 19 |
| Firefox | 65,536 | 3.000 | 3.000 | +0.0% | 11 | 24 | 10 |
| Firefox | 524,309 | 3.000 | 3.000 | +0.0% | 14 | 21 | 10 |
| Firefox | 1,048,576 | 7.000 | 8.000 | +14.3% | 17 | 5 | 23 |
| WebKit | 64 | 5.000 | 6.000 | +20.0% | 5 | 12 | 28 |
| WebKit | 1,021 | 3.000 | 3.000 | +0.0% | 8 | 33 | 4 |
| WebKit | 4,093 | 4.000 | 4.000 | +0.0% | 7 | 31 | 7 |
| WebKit | 65,536 | 3.000 | 3.000 | +0.0% | 12 | 31 | 2 |
| WebKit | 524,309 | 3.000 | 3.000 | +0.0% | 2 | 39 | 4 |
| WebKit | 1,048,576 | 3.000 | 3.000 | +0.0% | 7 | 35 | 3 |

## Paired counters with 8 prior memories

Block medians in milliseconds over three trials of 15 rounds each. Both versions use the same memory. Faster and slower compare the current compiler with its predecessor in each round. Times are rounded to the nearest microsecond.

| Engine | Bytes | 9a71f46 | Current | Change | Faster | Equal | Slower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 64 | 4.229 | 4.195 | -0.8% | 26 | 0 | 19 |
| Node | 1,021 | 3.102 | 2.936 | -5.4% | 39 | 0 | 6 |
| Node | 4,093 | 3.746 | 3.673 | -1.9% | 36 | 0 | 9 |
| Node | 65,536 | 3.135 | 3.069 | -2.1% | 36 | 1 | 8 |
| Node | 524,309 | 3.053 | 2.967 | -2.8% | 44 | 0 | 1 |
| Node | 1,048,576 | 3.063 | 2.984 | -2.6% | 42 | 1 | 2 |
| Chromium | 64 | 5.400 | 5.300 | -1.9% | 27 | 6 | 12 |
| Chromium | 1,021 | 3.400 | 3.400 | +0.0% | 17 | 15 | 13 |
| Chromium | 4,093 | 3.900 | 3.900 | +0.0% | 14 | 8 | 23 |
| Chromium | 65,536 | 3.100 | 3.100 | +0.0% | 22 | 13 | 10 |
| Chromium | 524,309 | 3.100 | 3.000 | -3.2% | 33 | 6 | 6 |
| Chromium | 1,048,576 | 3.100 | 3.000 | -3.2% | 29 | 12 | 4 |
| Firefox | 64 | 9.000 | 10.000 | +11.1% | 22 | 5 | 18 |
| Firefox | 1,021 | 3.000 | 3.000 | +0.0% | 13 | 17 | 15 |
| Firefox | 4,093 | 7.000 | 7.000 | +0.0% | 20 | 10 | 15 |
| Firefox | 65,536 | 3.000 | 3.000 | +0.0% | 8 | 25 | 12 |
| Firefox | 524,309 | 3.000 | 3.000 | +0.0% | 14 | 24 | 7 |
| Firefox | 1,048,576 | 7.000 | 8.000 | +14.3% | 16 | 9 | 20 |
| WebKit | 64 | 5.000 | 6.000 | +20.0% | 8 | 17 | 20 |
| WebKit | 1,021 | 5.000 | 5.000 | +0.0% | 6 | 34 | 5 |
| WebKit | 4,093 | 6.000 | 6.000 | +0.0% | 8 | 29 | 8 |
| WebKit | 65,536 | 5.000 | 5.000 | +0.0% | 7 | 29 | 9 |
| WebKit | 524,309 | 5.000 | 5.000 | +0.0% | 9 | 24 | 12 |
| WebKit | 1,048,576 | 5.000 | 5.000 | +0.0% | 16 | 22 | 7 |

## Counter swap controls

Each pair uses one input and an identical shuffled schedule across 45 rounds. The last four columns show block medians in milliseconds. The [full record](count-control.json) retains all six sizes.

| Engine | Left | Right | 64 B left | 64 B right | 1 MiB left | 1 MiB right |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| WebKit | 9a71f46 | Kern | 6.000 | 6.000 | 3.000 | 3.000 |
| WebKit | Kern | 9a71f46 | 6.000 | 6.000 | 3.000 | 4.000 |
| WebKit | 9a71f46 | 9a71f46 | 6.000 | 6.000 | 3.000 | 3.000 |
| WebKit | Kern | Kern | 6.000 | 6.000 | 3.000 | 3.000 |
| Firefox | Kern | 9a71f46 | 5.000 | 6.000 | 3.000 | 3.000 |
| Firefox | 9a71f46 | 9a71f46 | 6.000 | 6.000 | 3.000 | 3.000 |
| Firefox | Kern | Kern | 5.000 | 5.000 | 3.000 | 3.000 |
| Firefox | 9a71f46 | Kern | 6.000 | 5.000 | 3.000 | 3.000 |

## Byte count at 4,093 bytes, fixed start

Median milliseconds for 65,536 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 22.073 | 21.600 | 26.000 | 22.000 |
| Kern SIMD | yes | 720 | 3.572 | 3.800 | 4.000 | 7.000 |
| C | yes | 332 | 40.001 | 31.600 | 35.000 | 37.000 |
| C SIMD | yes | 493 | 7.310 | 7.400 | 8.000 | 10.000 |
| C wide | yes | 782 | 4.126 | 4.300 | 5.000 | 8.000 |
| C aligned | yes | 906 | 3.901 | 4.000 | 4.000 | 7.000 |
| C++ | yes | 332 | 40.100 | 31.500 | 34.000 | 37.000 |
| C++ SIMD | yes | 493 | 7.342 | 7.400 | 7.000 | 10.000 |
| C++ wide | yes | 782 | 4.189 | 4.200 | 5.000 | 8.000 |
| C++ aligned | yes | 906 | 3.937 | 4.000 | 4.000 | 8.000 |
| Rust | yes | 344 | 40.171 | 32.000 | 35.000 | 38.000 |
| Zig | yes | 346 | 61.958 | 52.900 | 33.000 | 37.000 |
| Zig SIMD | yes | 539 | 7.361 | 7.400 | 8.000 | 11.000 |
| AssemblyScript | no | 122 | 139.513 | 139.600 | 138.000 | 137.000 |
| AssemblyScript SIMD | yes | 175 | 8.835 | 8.800 | 9.000 | 13.000 |

## Byte count at 1,048,576 bytes, fixed start

Median milliseconds for 256 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 21.420 | 21.400 | 26.000 | 18.000 |
| Kern SIMD | yes | 720 | 2.937 | 3.000 | 3.000 | 3.000 |
| C | yes | 332 | 38.961 | 31.000 | 34.000 | 30.000 |
| C SIMD | yes | 493 | 6.410 | 6.200 | 7.000 | 6.000 |
| C wide | yes | 782 | 3.472 | 3.500 | 4.000 | 3.000 |
| C aligned | yes | 906 | 3.242 | 3.200 | 4.000 | 3.000 |
| C++ | yes | 332 | 39.385 | 31.200 | 34.000 | 30.000 |
| C++ SIMD | yes | 493 | 6.223 | 6.300 | 7.000 | 6.000 |
| C++ wide | yes | 782 | 3.473 | 3.400 | 4.000 | 4.000 |
| C++ aligned | yes | 906 | 3.335 | 3.400 | 4.000 | 3.000 |
| Rust | yes | 344 | 39.022 | 31.300 | 34.000 | 30.000 |
| Zig | yes | 346 | 60.601 | 51.800 | 33.000 | 31.000 |
| Zig SIMD | yes | 539 | 6.240 | 6.300 | 7.000 | 6.000 |
| AssemblyScript | no | 122 | 139.250 | 137.200 | 137.000 | 133.000 |
| AssemblyScript SIMD | yes | 175 | 7.716 | 7.800 | 8.000 | 8.000 |

## Byte count at 64 bytes, rotating starts

Median milliseconds for 524,288 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 6.371 | 7.600 | 7.000 | 36.000 |
| Kern SIMD | yes | 720 | 4.174 | 5.000 | 5.000 | 33.000 |
| C | yes | 332 | 8.441 | 9.100 | 9.000 | 36.000 |
| C SIMD | yes | 493 | 4.368 | 5.100 | 5.000 | 33.000 |
| C wide | yes | 782 | 4.193 | 5.000 | 5.000 | 33.000 |
| C aligned | yes | 906 | 4.345 | 5.100 | 5.000 | 34.000 |
| C++ | yes | 332 | 8.407 | 9.000 | 9.000 | 36.000 |
| C++ SIMD | yes | 493 | 4.352 | 5.000 | 5.000 | 34.000 |
| C++ wide | yes | 782 | 4.244 | 5.000 | 5.000 | 33.000 |
| C++ aligned | yes | 906 | 4.347 | 5.300 | 6.000 | 34.000 |
| Rust | yes | 344 | 8.502 | 9.000 | 9.000 | 37.000 |
| Zig | yes | 346 | 10.719 | 10.200 | 8.000 | 36.000 |
| Zig SIMD | yes | 539 | 4.453 | 5.100 | 5.000 | 33.000 |
| AssemblyScript | no | 122 | 19.898 | 20.300 | 21.000 | 52.000 |
| AssemblyScript SIMD | yes | 175 | 4.229 | 5.100 | 4.000 | 33.000 |

## Byte count at 1,021 bytes, rotating starts

Median milliseconds for 131,072 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 11.770 | 12.600 | 14.000 | 19.000 |
| Kern SIMD | yes | 720 | 2.898 | 3.400 | 3.000 | 10.000 |
| C | yes | 332 | 21.428 | 18.600 | 18.000 | 25.000 |
| C SIMD | yes | 493 | 4.463 | 5.000 | 4.000 | 12.000 |
| C wide | yes | 782 | 3.485 | 3.900 | 4.000 | 10.000 |
| C aligned | yes | 906 | 3.194 | 3.500 | 3.000 | 10.000 |
| C++ | yes | 332 | 21.300 | 18.300 | 18.000 | 25.000 |
| C++ SIMD | yes | 493 | 4.463 | 4.900 | 4.000 | 12.000 |
| C++ wide | yes | 782 | 3.459 | 3.900 | 3.000 | 10.000 |
| C++ aligned | yes | 906 | 3.249 | 3.800 | 3.000 | 10.000 |
| Rust | yes | 344 | 21.412 | 18.700 | 18.000 | 25.000 |
| Zig | yes | 346 | 31.667 | 28.700 | 17.000 | 25.000 |
| Zig SIMD | yes | 539 | 4.597 | 5.200 | 5.000 | 12.000 |
| AssemblyScript | no | 122 | 71.877 | 74.800 | 67.000 | 73.000 |
| AssemblyScript SIMD | yes | 175 | 5.361 | 5.900 | 5.000 | 14.000 |

## Byte count at 65,536 bytes, rotating starts

Median milliseconds for 4,096 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 20.758 | 21.500 | 24.000 | 18.000 |
| Kern SIMD | yes | 720 | 3.003 | 3.100 | 3.000 | 3.000 |
| C | yes | 332 | 38.768 | 31.800 | 32.000 | 32.000 |
| C SIMD | yes | 493 | 6.217 | 6.600 | 6.000 | 6.000 |
| C wide | yes | 782 | 3.495 | 3.600 | 4.000 | 4.000 |
| C aligned | yes | 906 | 3.332 | 3.400 | 4.000 | 4.000 |
| C++ | yes | 332 | 38.614 | 31.100 | 32.000 | 32.000 |
| C++ SIMD | yes | 493 | 6.336 | 6.400 | 6.000 | 7.000 |
| C++ wide | yes | 782 | 3.475 | 3.600 | 4.000 | 4.000 |
| C++ aligned | yes | 906 | 3.368 | 3.500 | 3.000 | 4.000 |
| Rust | yes | 344 | 38.853 | 31.100 | 32.000 | 33.000 |
| Zig | yes | 346 | 60.444 | 52.800 | 31.000 | 32.000 |
| Zig SIMD | yes | 539 | 6.227 | 6.400 | 7.000 | 7.000 |
| AssemblyScript | no | 122 | 135.626 | 137.300 | 131.000 | 129.000 |
| AssemblyScript SIMD | yes | 175 | 7.705 | 7.800 | 8.000 | 8.000 |

## Byte count at 524,309 bytes, rotating starts

Median milliseconds for 512 calls. Lower is faster.

| Implementation | Vector | Driver bytes | Node | Chromium | Firefox | WebKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kern | no | 435 | 21.525 | 21.200 | 24.000 | 17.000 |
| Kern SIMD | yes | 720 | 2.869 | 2.900 | 3.000 | 3.000 |
| C | yes | 332 | 38.881 | 30.400 | 33.000 | 30.000 |
| C SIMD | yes | 493 | 6.207 | 6.200 | 6.000 | 6.000 |
| C wide | yes | 782 | 3.385 | 3.400 | 4.000 | 4.000 |
| C aligned | yes | 906 | 3.296 | 3.300 | 3.000 | 3.000 |
| C++ | yes | 332 | 38.544 | 30.400 | 32.000 | 30.000 |
| C++ SIMD | yes | 493 | 6.181 | 6.000 | 6.000 | 6.000 |
| C++ wide | yes | 782 | 3.428 | 3.300 | 4.000 | 3.000 |
| C++ aligned | yes | 906 | 3.270 | 3.300 | 3.000 | 3.000 |
| Rust | yes | 344 | 38.847 | 30.600 | 32.000 | 31.000 |
| Zig | yes | 346 | 60.314 | 51.200 | 31.000 | 30.000 |
| Zig SIMD | yes | 539 | 6.301 | 6.200 | 7.000 | 7.000 |
| AssemblyScript | no | 122 | 137.473 | 136.300 | 133.000 | 128.000 |
| AssemblyScript SIMD | yes | 175 | 7.633 | 7.600 | 8.000 | 7.000 |

## Same-run comparison with the previous compiler

Each row pools three runs of 15 paired rounds. Times are block medians in milliseconds. The percentage compares medians. The last three columns count individual rounds for the new compiler.

| Engine | Task | 0f89b78 | 9a71f46 | Change | Faster | Equal | Slower |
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
python3 bench/web/count_pair.py
python3 bench/web/count_pair.py --output build/web-bench/count-pair2.json
python3 bench/web/count_pair.py --output build/web-bench/count-pair3.json
python3 bench/web/count_control.py
python3 bench/web/count_matched.py
python3 bench/web/records.py --output build/web-bench/records-normal.json
python3 bench/web/records.py --reverse --output build/web-bench/records-reversed.json
python3 bench/web/records_native.py
git show 3f69ee1:docs/downloads/kern-web.zip > build/previous-events.zip
git show 3d3ecec:docs/downloads/kern-web.zip > build/previous-leaf.zip
git show 33f447f:docs/downloads/kern-web.zip > build/previous-balance.zip
prior=$(mktemp -d build/batch-ref.XXXXXXXX)
git archive 206e386 | tar -x -C "$prior"
make -C "$prior" kern
node bench/web/check_carry.mjs "$prior/kern"
node bench/web/check_carry.mjs --opt
python3 bench/web/unroll.py --previous "$prior/kern" --cpu 27
python3 bench/web/unroll.py --previous "$prior/kern" --cpu 27 --reverse
python3 bench/web/pages.py --cpu 27
git show 581ba1a:docs/downloads/slop-web.zip > build/previous-frames.zip
git show 5379aca:docs/downloads/slop-web.zip > build/stack-reference.zip
git show 902f5e6:docs/downloads/slop-web.zip > build/fill-reference.zip
python3 bench/web/fills_report.py
python3 bench/web/fills.py --cpu 27 --output build/fills-run
python3 bench/web/fills_report.py --input build/fills-run
git show 8a276e7:docs/downloads/slop-web.zip > build/radii-reference.zip
python3 bench/web/groups_report.py
node bench/web/test_groups.mjs
python3 bench/web/halfwords_codegen.py --groups
cmp build/web-bench/groups/tiers.json bench/web/history/groups/tiers.json
python3 bench/web/groups.py --cpu 27 --output build/groups-trial
python3 bench/web/groups_report.py --input build/groups-trial
git show bd3e111:docs/downloads/slop-web.zip > build/repeated-reference.zip
python3 bench/web/tiles_report.py
node bench/web/test_tiles.mjs
python3 bench/web/halfwords_codegen.py --tiles
cmp build/web-bench/tiles/tiers.json bench/web/history/tiles/tiers.json
python3 bench/web/tiles.py --cpu 27 --output build/tiles-run
python3 bench/web/tiles_report.py --input build/tiles-run
python3 bench/web/broadcast_report.py
python3 bench/web/test_broadcast.py
python3 bench/web/halfwords_codegen.py --broadcast
cmp build/web-bench/broadcast/tiers.json bench/web/history/broadcast/tiers.json
python3 bench/web/broadcast.py --cpu 27 --output build/broadcast-run
python3 bench/web/broadcast_report.py --input build/broadcast-run
# Use checkout bd3e111 for the repeated row comparison.
python3 bench/web/repeated_report.py
python3 bench/web/test_repeated.py
python3 bench/web/halfwords_codegen.py --repeated
cmp build/web-bench/repeated/tiers.json bench/web/history/repeated/tiers.json
python3 bench/web/repeated.py --cpu 27 --output build/repeated-trial
python3 bench/web/repeated_report.py --input build/repeated-trial
# Use checkout 8a276e7 for the circular distance comparison.
git show 6036412:docs/downloads/slop-web.zip > build/suffix-reference.zip
python3 bench/web/radii_report.py
python3 bench/web/test_radii.py
python3 bench/web/halfwords_codegen.py --radii
cmp build/web-bench/radii/tiers.json bench/web/history/radii/tiers.json
python3 bench/web/radii.py --cpu 27 --output build/radii-trial
python3 bench/web/radii_report.py --input build/radii-trial
# Use checkout 6036412 for the compiled suffix comparison.
python3 bench/web/suffix_report.py
python3 bench/web/test_suffix.py
python3 bench/web/halfwords_codegen.py --suffix
cmp build/web-bench/suffix/tiers.json bench/web/history/suffix/tiers.json
python3 bench/web/suffix.py --cpu 27 --output build/suffix-trial
python3 bench/web/suffix_report.py --input build/suffix-trial
# Use checkout 84811cb for the original six-language and two-dot comparisons.
python3 bench/web/six_report.py
python3 bench/web/test_six.py
python3 bench/web/halfwords_codegen.py --six
cmp build/web-bench/six/tiers.json bench/web/history/six/tiers.json
python3 bench/web/six.py --cpu 27 --output build/six-trial
python3 bench/web/six_report.py --input build/six-trial
python3 bench/web/palette_report.py
python3 bench/web/palette.py --cpu 27 --output build/palette-trial
python3 bench/web/palette_report.py --input build/palette-trial
# Use checkout 5379aca for the original stack renderer study.
python3 bench/web/stack_frames_report.py
python3 bench/web/stack_frames.py --cpu 27 --output build/stack-trial
python3 bench/web/stack_frames_report.py --input build/stack-trial
# Use checkout 581ba1a to rebuild the earlier halfword, swizzle, Q15 and constant placement studies.
python3 bench/web/halfwords.py --cpu 27
python3 bench/web/check_halfwords.py --input build/web-bench/halfwords
python3 bench/web/swizzle.py --cpu 27 --output build/swizzle-trial
python3 bench/web/swizzle_report.py --input build/swizzle-trial
# Use 484f6d0 for the historical four-vector runs below.
for shape in scene odd wide panorama; do
  python3 bench/web/pixels.py --loops "$shape" --cpu 27
  python3 bench/web/pixels.py --loops "$shape" --cpu 27 --reverse
done
for shape in scene odd wide panorama; do
  python3 bench/web/pixels.py --lanes "$shape" --cpu 27
  python3 bench/web/pixels.py --lanes "$shape" --cpu 27 --reverse
done
for shape in scene odd wide panorama; do
  python3 bench/web/pixels.py --quotients "$shape" --cpu 27
  python3 bench/web/pixels.py --quotients "$shape" --cpu 27 --reverse
done
for shape in panorama wide odd scene; do
  python3 bench/web/pixels.py --spans "$shape" --cpu 27
  python3 bench/web/pixels.py --spans "$shape" --cpu 27 --reverse
done
python3 bench/web/span_control.py --cpu 27
python3 bench/web/span_control.py --cpu 27 --reverse
python3 bench/web/columns_probe.py --cpu 27
for shape in scene odd wide panorama; do
  python3 bench/web/pixels.py --columns "$shape" --cpu 27
  python3 bench/web/pixels.py --columns "$shape" --cpu 27 --reverse
done
python3 bench/web/pixels.py --cpu 27
python3 bench/web/pixels.py --cpu 27 --reverse
python3 bench/web/pixels.py --cpu 27 --long
python3 bench/web/pixels.py --cpu 27 --long --reverse
python3 bench/web/vectors.py --cpu 27
python3 bench/web/vectors.py --cpu 27 --reverse
python3 bench/web/delivery.py --cpu 27
python3 bench/web/delivery.py --cpu 27 --reverse
python3 bench/web/carry.py --previous "$prior/kern" --cpu 27
python3 bench/web/carry.py --previous "$prior/kern" --cpu 27 --reverse
python3 bench/web/carry_copy.py --cpu 27
baseline=$(mktemp -d build/array-ref.XXXXXXXX)
git archive abcddf3 docs/web | tar -x -C "$baseline"
python3 bench/web/arrays.py --previous "$prior/kern" --baseline "$baseline/docs/web" --cpu 27
python3 bench/web/arrays.py --previous "$prior/kern" --baseline "$baseline/docs/web" --cpu 27 --reverse
python3 bench/web/signs.py --previous build/previous-events.zip --build
python3 bench/web/signs.py --previous build/previous-leaf.zip --build
python3 bench/web/signs.py --previous build/previous-balance.zip --cpu 27
python3 bench/web/signs.py --previous build/previous-balance.zip --cpu 27 --reverse
python3 bench/web/events.py --native --cpu 27
python3 bench/web/events.py --native --cpu 27 --reverse
python3 bench/web/events.py --numbers --native --cpu 27
python3 bench/web/events.py --numbers --native --cpu 27 --reverse
python3 bench/web/events_control.py --cpu 27
python3 bench/web/events_control.py --cpu 27 --reverse
python3 bench/web/normalize.py --cpu 27
python3 bench/web/normalize.py --cpu 27 --reverse
python3 bench/web/normalize_native.py
python3 bench/web/normalize_control.py --cpu 27
python3 bench/web/normalize_control.py --cpu 27 --reverse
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

Run the worker study and Node diagnostic after building the unroll modules. Their new samples and private traces go under `build/web-bench/delivery` and `build/web-bench/unroll` respectively. The [report](delivery_report.py) checks the measured loader bytes inside the SDK. Use the bindings at `80fc298` for the original array and unroll measurements.

The [array runner](arrays.py) checks the old bindings against [their recorded hashes](prior_sdk.py) before timing. The [report](arrays_report.py) checks the current loader hashes and requires the same compiler versions and module identities as the scalar caching study. Earlier measurements still refer to their original bindings. Run those experiments from the indicated revisions. New array timings and private observer traces go under `build/web-bench/arrays`.

Use `python3 bench/web/unroll.py --previous "$prior/kern" --build` for the same rebuild without timing. This prepares `build/web-bench/rows`, `build/web-bench/carry` and `build/web-bench/unroll` for `report.py --rebuilt`. To repeat the original batch timings, run `python3 bench/web/rows.py --cpu 27` with and without `--reverse` at `206e386`.

For the rolling sum and converter, select a permitted CPU and leave another available for observation. To verify all three comparisons without timing, run `python3 bench/web/signs.py --previous build/previous-events.zip --build` and repeat with `build/previous-leaf.zip` and `build/previous-balance.zip` before `report.py --rebuilt`. The archive hash selects the baseline. Reproduce the signed arithmetic timings at `3d3ecec` using `build/previous-events.zip` and the direct entry timings at `33f447f` using `build/previous-leaf.zip`. The older event commands measure whichever compiler is in the checkout. Use the indicated historical commits for the original experiments. Timed runs save new samples and private host traces under `build/web-bench/balance`, `build/web-bench/leaf`, `build/web-bench/signs`, `build/web-bench/events`, `build/web-bench/numbers` or `build/web-bench/normalize`. Run `python3 bench/web/events.py --numbers --build --native` to inspect the 32-bit builds without timing. Use `python3 bench/web/normalize.py --build` to rebuild the eight Wasm modules without timing. The [V8 inspection](normalize_native.py) checks them against the saved forward run before writing `native.json` and disassembly in that directory. Compare with [the archived diagnostic](normalize-v8.json) using the recorded Node version and architecture.

On Linux use `records.py --build` to rebuild the record binaries without timing them. It needs the drivers from `count.py` and `count_matched.py`. To reproduce the baseline, build the current [record source](record.kn) with the compiler at `99c53c5` and flags `--target wasm32 --io --stream --simd`. Compare its bytes with the assembled [archive](history/99c53c5/record.wat). The optional [native diagnostic](records_native.py) writes V8 disassembly and inlining traces under `build/web-bench/records`. It requires the recorded Node version to reproduce instruction counts.

Run [count_matched.py](count_matched.py) after [count.py](count.py). It compiles the new Clang controls, reuses three drivers and checks the original Clang exports and all five drivers at 29 sizes and 16 offsets. It reverses the initial list before repeating the same deterministic shuffle. This exchanges Kern and C++ timing slots, exchanges the two C slots and keeps AssemblyScript in its original slot. The schedules run in opposite order on alternating runtimes. Each uses the same input protocol and independent checks as the six-language study. The published run used the observer below with CPU 27.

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
