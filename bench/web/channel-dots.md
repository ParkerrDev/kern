# Weighted sums of clamped channels

In the [previous study](word-triples.md), Metal Lang lost the Chromium `intensity` comparison to a C loop with overlapping loads. The new Metal Lang loop led that same group in every Chromium schedule. For 32 passes over 131,075 rows, Metal Lang took 3.30 to 3.40 ms and C overlap took 4.05 to 4.30 ms. Metal Lang also led both new dot-product implementations compiled by Clang on Chromium.

The difference got smaller when we moved the constants outside the compiled C loops by hand. Metal Lang’s medians were lower in all four Chromium schedules, but one gap matched the difference between two identical Metal Lang binaries. **Against the full group, Metal Lang led on Node. Chromium, Firefox and WebKit were uncertain.** In both reverse WebKit schedules Metal Lang took 4 ms while the fastest peer took 3 ms. The identical Metal Lang copy took 3 ms.

Against c4d505b, intensity time fell 31.4% to 33.1% on Node, 32.0% to 34.9% on Chromium and 33.3% to 40.0% on Firefox. The WebKit medians fell too, but differences between identical programs were large enough to leave that result uncertain. These are local observations for this filter and distribution.

## How the loop works

The [example](../../docs/web/filters.kn) computes `(77*r + 150*g + 29*b + 128) / 256` after clamping each signed input to 0 through 255. The [compiler](../../src/wasm_simd.s) recognizes three distinct clamped fields with signed 16-bit weights, an optional signed 16-bit bias and an optional final shift that passed the existing range checks. A field without a multiplier has weight one. The weights can follow any order of the fields. A square and a doubled value may refer to the same input twice, so the compiler checks the actual operation before accepting a double.

1. Read four rows with three consecutive 16-byte loads. Saturate to signed halfwords and then unsigned bytes. This clamps even the most negative and most positive 32-bit inputs correctly.
2. Use the last four bytes of the packed vector for `1 0 1 0`. Two shuffles zero-extend the twelve input bytes into pairs of signed halfwords, one vector of `(r,g)` pairs and one of `(b,1)` pairs.
3. Two signed dot products give `77*r + 150*g` and `29*b + 128` in each lane. Add the results and apply the checked shift. The seed and both weight pairs are set up once outside the loop.

The bounds check still precedes the first store. Each group consumes exactly 48 bytes before writing 16 bytes. The last zero to three rows use the original scalar path. The [Lean lemmas](../../proofs/WasmChunks.lean) cover saturation, byte offsets and signed product and sum bounds. The [tests](../../tests/wasm.mjs) compare 52 supported expressions and 12 near misses against scalar output across 1,048,576 rows. They also check the untouched suffix and the trap on excessive counts.

## What changed in the measurements

The [first probes](channel_probes.py) start with a byte-for-byte WAT round trip of c4d505b. Const replaces scalar splats with full vector constants. Hoist moves the existing splats out of the loop. Stream interleaves column loads and arithmetic and StreamConst combines that order with vector constants. Dot packs the bias with the third coefficient. DotConst uses full vector constants, and DotAdd adds the bias separately.

The first Dot attempt failed the warmup check on word zero. Splitting a 32-bit splat of one into narrower lanes produced four ones where the shuffle needed alternating ones and zeroes. The first output was 533 instead of 149. A 64-bit splat of one gives the required word pattern. The [replay check](channel_report.py) rebuilds the rejected bytes and requires that exact failure on the first four rows. The failed attempt supplied no timing samples.

The [second probes](channel_weights.py) move each dot variant’s constants into a preheader. Preload produced the smallest of these three modules and the lowest Node median in all four schedules. The distributed SIMD library must equal Preload byte for byte. It shrank from 2,728 to 2,589 bytes. The other 26 SDK modules were unchanged.

The [compiled comparisons](channel_build.py) retain the previous C, C++, Rust, Zig and AssemblyScript binaries, including the two [C load layouts](triple_rows.c). The [new C source](channel_dots.c) gives Clang both ways of adding the bias. C dot moved and C add moved are additional WAT edits to Clang’s binaries. The script checks a byte-exact round trip before moving the three or four constants. It leaves Clang’s addresses, loop, arithmetic and remainder handling intact.

The [Node listings](history/channel-dots/code.json) show two `vpackssdw`, one `vpackuswb`, two `vpshufb` and two `vpmaddwd` instructions per four rows for both Metal Lang and C dot moved. Both optimized functions contain four copies of that group. V8 still materializes the two shuffle masks in each copy. Metal Lang’s optimized function grew by 420 bytes in each of the separate Node and Chromium diagnostics.

## Protocol and limits

The [driver](pair_runs.py) and [harness](filters.js) use the same signed extremes, seed, guard words and warmups as before. Metal Lang checks its memory extent and C receives valid pointers and counts. Each entry occupies each position once and precedes each other entry once. Reversing the schedule also reverses creation, engine and case order. Each trial ran twice in both orders. The full runs cover all eight filters. The other runs measure intensity alone.

All 20,800 timings across 1,888 rounds are retained, including copy-only controls. Input resets are included with no subtraction. The measurements exclude instantiation, memory growth, SDK calls and workers. Every run recorded CPU pressure and an increase in a throttle counter. Some runs recorded I/O pressure. Timer resolution and variation between identical binaries limit the conclusions.

## Reproduce

Check the saved records without timing.

```sh
(cd bench/web/history/channel-dots && sha256sum -c SHA256SUMS)
python3 bench/web/test_channel_runs.py
python3 bench/web/channel_report.py
python3 bench/web/report.py
```

For a rebuild, use [33fa048](https://github.com/ParkerrDev/metal-lang/tree/33fa048), the [recorded toolchain](history/channel-dots/builds.json), the Rust wasm32-unknown-unknown target and the [browser setup](README.md) with system Chromium. Run from a clean checkout with a disk-backed `TMPDIR`. Build files, assembly, Wasm, WAT and Node disassembly go under `compiled` and `variants`. Chromium can buffer the final lines of its output. The separate size check compiles a named padding module afterwards and discards that section.

```sh
out=build/web-bench/channel-dots
mkdir -p "$out/src-c4d505b"
git archive c4d505b38b692c7e5589d144bc89ed60a5d7e6cc Makefile src native | tar -xf - -C "$out/src-c4d505b"
make -j1 -C "$out/src-c4d505b" slop
cp "$out/src-c4d505b/slop" "$out/c4d505b"
make -j1 slop wasm-proofs
python3 tools/web_sdk.py --check
python3 bench/web/channel_build.py
python3 bench/web/channel_chromium.py
python3 bench/web/channel_report.py --rebuilt
```

With GNU Binutils 2.47 and `objcopy --strip-debug`, c4d505b hashed to `50c02d814edf92c7799a47e1162edcab06865472b9284112d44cdddd7c5419c1`. The timed compiler used 4c83209 plus the change to `src/wasm_simd.s` and hashed to `38267e19eca5dbbbc6ad4b1a83c1fcb8e18066de737b62138c6939f02924d0ea`. The build on 921d1c5 matched that hash. The Metal Lang help text hashed to `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a`. The SDK SHA-256 was `7e5d23fc9218ceaeea152c4788e8b4660310ef31b7bd007713ad33440a161733`.

For independent timings, choose an available CPU and leave a second available for observation. Use new trial folders. The host monitor refuses to overwrite its logs. Keep the private process traces local.

```sh
cpu=26
python3 bench/web/channel_probes.py --cpu "$cpu"
python3 bench/web/channel_weights.py --cpu "$cpu"
python3 bench/web/channel_build.py --cpu "$cpu"
python3 bench/web/channel_chromium.py
trial=$(mktemp -d "$out/replay.XXXXXXXX")
for tag in probes again weights more first second matched repeat; do
  cp "$out/$tag/runs.json" "$trial/$tag.json"
done
cp "$out/compiled/builds.json" "$out/compiled/code.json" "$out/compiled/chromium.json" "$trial/"
(cd "$trial" && sha256sum builds.json code.json chromium.json probes.json again.json weights.json more.json first.json second.json matched.json repeat.json >SHA256SUMS)
python3 bench/web/channel_report.py --input "$trial" --rebuilt
```

<!-- channel-dots results -->

## Compiled intensity results

The first two comparisons use the full runs. The next three use the expanded runs. The original group has six builds from five languages. The layout group adds C transpose and C overlap. The dot group adds C dot and C add. The final group adds the two hand-edited C modules.

A lead or loss requires the same direction in both orders of both runs. In every schedule the difference from the comparison target must exceed both absolute gaps between identical programs (Slop and Copy, C and C++). The fastest peer is selected per schedule. A tie requires equality in all four schedules. Other outcomes are uncertain. This rule gives no confidence interval.

The percentages give the change in time from c4d505b in the full runs, forward (F) and reverse (R). Negative values mean less time.

| Engine | vs c4d505b | Original peers | Layouts | Dots | All | 1 F | 1 R | 2 F | 2 R |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | lead | lead | lead | lead | lead | -32.8% | -32.4% | -31.4% | -33.1% |
| Chromium | lead | lead | lead | lead | uncertain | -32.4% | -34.9% | -32.3% | -32.0% |
| Firefox | lead | lead | lead | uncertain | uncertain | -40.0% | -33.3% | -40.0% | -40.0% |
| WebKit | uncertain | lead | uncertain | uncertain | uncertain | -40.0% | -33.3% | -25.0% | -20.0% |

## All eight filters

Each cell gives the result against c4d505b followed by the comparison against the fastest original peer. Seven unchanged functions provide a check on variation.

| Filter | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- |
| clip | uncertain / lead | uncertain / lead | uncertain / uncertain | uncertain / uncertain |
| lower | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain |
| middle | uncertain / lead | uncertain / lead | uncertain / uncertain | uncertain / uncertain |
| ascending | uncertain / lead | uncertain / lead | uncertain / uncertain | uncertain / uncertain |
| choose | uncertain / lead | uncertain / lead | uncertain / uncertain | uncertain / uncertain |
| intensity | lead / lead | lead / lead | lead / lead | uncertain / lead |
| median64 | uncertain / lead | uncertain / lead | uncertain / lead | uncertain / uncertain |
| choose64 | uncertain / lead | uncertain / lead | uncertain / uncertain | uncertain / uncertain |

## Optimized Node code

Wasm bytes cover the full module. C transpose and C overlap export four filters. The dot programs in C export only intensity. Other modules contain eight filters. The remaining columns cover the optimized intensity function with unrolled copies and tails, excluding separate callees. C and C++ emitted identical binaries.

| Build | Wasm bytes | Code bytes | vpmulld | vpackssdw | vpackuswb | vpshufb | vpmaddwd |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Slop | 2589 | 1436 | 0 | 8 | 4 | 8 | 8 |
| Original | 2728 | 1016 | 3 | 0 | 0 | 0 | 0 |
| C | 1567 | 740 | 4 | 0 | 0 | 0 | 0 |
| C SIMD | 3229 | 1168 | 7 | 0 | 0 | 0 | 0 |
| Rust | 3731 | 1292 | 7 | 0 | 0 | 0 | 0 |
| Zig | 1653 | 960 | 0 | 0 | 0 | 0 | 0 |
| AssemblyScript | 819 | 560 | 0 | 0 | 0 | 0 | 0 |
| C transpose | 1932 | 1556 | 13 | 0 | 0 | 0 | 0 |
| C overlap | 1842 | 1108 | 7 | 0 | 0 | 0 | 0 |
| C dot | 468 | 1692 | 4 | 8 | 4 | 8 | 8 |
| C add | 489 | 1692 | 4 | 8 | 4 | 8 | 8 |
| C dot moved | 482 | 1596 | 4 | 8 | 4 | 8 | 8 |
| C add moved | 507 | 1612 | 4 | 8 | 4 | 8 | 8 |
| Const | 2808 | 1016 | 3 | 0 | 0 | 0 | 0 |
| Hoist | 2728 | 1416 | 9 | 0 | 0 | 0 | 0 |
| Stream | 2644 | 1416 | 9 | 0 | 0 | 0 | 0 |
| StreamConst | 2724 | 1536 | 9 | 0 | 0 | 0 | 0 |
| Dot | 2577 | 1500 | 0 | 8 | 4 | 8 | 8 |
| DotConst | 2613 | 1600 | 0 | 8 | 4 | 8 | 8 |
| DotAdd | 2582 | 1512 | 0 | 8 | 4 | 8 | 8 |
| PreloadConst | 2625 | 1436 | 0 | 8 | 4 | 8 | 8 |
| PreloadAdd | 2598 | 1448 | 0 | 8 | 4 | 8 | 8 |

## Chromium code sizes

The [separate Chromium run](channel_chromium.py) forced TurboFan and compiled all functions eagerly. This Chromium build printed instruction sizes without a disassembly. Neither diagnostic establishes which tier ran during each timed block.

| Program | Optimized intensity bytes |
| --- | --- |
| Original | 1020 |
| Slop | 1440 |
| C overlap | 1460 |
| C dot | 1504 |
| C add | 1504 |
| C dot moved | 1504 |
| C add moved | 1504 |

## Intensity medians in milliseconds

Each entry includes 32 copies and calls over 131,075 rows. Reset only copies. Original is c4d505b. Copy duplicates Original for probes and Slop in compiled comparisons. Every block ends with a full result and suffix check.

### Full run 1

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 3.4429 | 5.1203 | 11.3827 | 11.5075 | 5.4692 | 9.3283 | 19.4801 | 14.314 | 3.4279 | 1.6552 |
| Node | reverse | 3.4319 | 5.0777 | 11.5339 | 11.168 | 5.4987 | 9.0426 | 18.6669 | 14.7531 | 3.324 | 1.6344 |
| Chromium | forward | 3.75 | 5.55 | 10.3 | 10.45 | 6.0 | 10.2 | 20.3 | 16.5 | 3.85 | 1.8 |
| Chromium | reverse | 3.45 | 5.3 | 9.7 | 10.1 | 5.7 | 9.8 | 18.75 | 14.0 | 3.5 | 1.8 |
| Firefox | forward | 3.0 | 5.0 | 10.0 | 10.0 | 5.0 | 8.0 | 21.0 | 18.0 | 3.0 | 2.0 |
| Firefox | reverse | 4.0 | 6.0 | 10.0 | 11.0 | 6.0 | 8.0 | 21.5 | 18.0 | 4.0 | 2.0 |
| WebKit | forward | 3.0 | 5.0 | 10.0 | 9.5 | 7.0 | 9.0 | 34.0 | 16.0 | 4.0 | 2.0 |
| WebKit | reverse | 4.0 | 6.0 | 9.5 | 10.0 | 6.5 | 9.0 | 32.0 | 15.0 | 3.0 | 2.0 |

### Full run 2

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 3.5505 | 5.174 | 11.1671 | 11.2016 | 5.4938 | 9.4523 | 19.2047 | 14.5913 | 3.4328 | 1.7059 |
| Node | reverse | 3.3562 | 5.0179 | 11.0307 | 11.0485 | 5.3519 | 9.0112 | 18.7199 | 13.8962 | 3.3662 | 1.6539 |
| Chromium | forward | 3.35 | 4.95 | 9.05 | 9.25 | 5.4 | 9.3 | 18.4 | 13.9 | 3.35 | 1.7 |
| Chromium | reverse | 3.4 | 5.0 | 9.0 | 9.05 | 5.3 | 9.05 | 18.1 | 14.25 | 3.4 | 1.6 |
| Firefox | forward | 3.0 | 5.0 | 11.0 | 11.0 | 5.0 | 8.0 | 22.0 | 18.0 | 3.5 | 2.0 |
| Firefox | reverse | 3.0 | 5.0 | 9.0 | 9.0 | 5.0 | 7.0 | 18.0 | 15.0 | 3.0 | 1.0 |
| WebKit | forward | 3.0 | 4.0 | 9.0 | 9.0 | 6.0 | 8.0 | 30.5 | 15.0 | 4.0 | 2.0 |
| WebKit | reverse | 4.0 | 5.0 | 9.0 | 9.0 | 6.0 | 9.0 | 30.0 | 14.0 | 3.0 | 2.0 |

### Expanded run 1

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | C dot | C add | C dot moved | C add moved | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 3.3046 | 4.9829 | 11.0185 | 11.0925 | 5.3131 | 9.0224 | 18.7757 | 13.9138 | 4.9769 | 4.9562 | 4.2612 | 4.4354 | 3.485 | 3.4977 | 3.3445 | 1.6038 |
| Node | reverse | 3.2737 | 4.9087 | 10.9232 | 10.893 | 5.227 | 8.9265 | 18.6809 | 14.3771 | 4.9268 | 4.9303 | 4.171 | 4.3853 | 3.4248 | 3.462 | 3.2634 | 1.6416 |
| Chromium | forward | 3.3 | 4.9 | 8.9 | 8.9 | 5.2 | 8.85 | 17.9 | 13.8 | 4.2 | 4.05 | 3.5 | 3.6 | 3.4 | 3.4 | 3.3 | 1.6 |
| Chromium | reverse | 3.4 | 4.95 | 8.95 | 9.05 | 5.3 | 9.0 | 17.85 | 13.85 | 4.3 | 4.1 | 3.6 | 3.7 | 3.5 | 3.5 | 3.3 | 1.7 |
| Firefox | forward | 3.0 | 5.0 | 9.0 | 10.0 | 5.0 | 7.0 | 18.0 | 15.0 | 5.0 | 5.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 2.0 |
| Firefox | reverse | 3.0 | 5.0 | 9.0 | 9.0 | 5.0 | 7.0 | 18.0 | 15.5 | 5.0 | 5.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 2.0 |
| WebKit | forward | 3.0 | 4.0 | 9.0 | 9.0 | 6.0 | 9.0 | 30.0 | 14.0 | 7.0 | 6.0 | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 2.0 |
| WebKit | reverse | 4.0 | 5.0 | 11.0 | 11.0 | 7.0 | 9.0 | 31.0 | 16.0 | 6.5 | 4.5 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 2.0 |

### Expanded run 2

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | C dot | C add | C dot moved | C add moved | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 3.2764 | 4.9888 | 11.0915 | 11.0397 | 5.5148 | 9.3077 | 18.8339 | 14.6284 | 5.0516 | 4.9827 | 4.2424 | 4.4516 | 3.5222 | 3.5956 | 3.3568 | 1.6536 |
| Node | reverse | 3.3437 | 4.9608 | 10.9513 | 10.9647 | 5.2937 | 8.9109 | 18.6736 | 13.8309 | 5.0296 | 4.9574 | 4.2605 | 4.3759 | 3.4624 | 3.4795 | 3.3658 | 1.6642 |
| Chromium | forward | 3.4 | 5.15 | 9.1 | 9.1 | 5.45 | 9.05 | 18.2 | 14.2 | 4.35 | 4.2 | 3.6 | 3.7 | 3.55 | 3.5 | 3.4 | 1.7 |
| Chromium | reverse | 3.4 | 5.2 | 9.45 | 9.45 | 5.65 | 9.5 | 19.15 | 14.65 | 4.5 | 4.3 | 3.8 | 3.9 | 3.6 | 3.65 | 3.5 | 1.7 |
| Firefox | forward | 3.0 | 5.0 | 10.0 | 10.0 | 6.0 | 8.0 | 20.0 | 17.0 | 5.5 | 5.0 | 4.0 | 4.0 | 3.0 | 4.0 | 3.0 | 2.0 |
| Firefox | reverse | 3.5 | 5.0 | 10.0 | 10.0 | 5.0 | 7.0 | 19.0 | 16.0 | 5.0 | 5.0 | 3.0 | 3.0 | 3.0 | 4.0 | 3.0 | 2.0 |
| WebKit | forward | 3.0 | 5.0 | 9.5 | 9.0 | 6.0 | 9.0 | 32.0 | 15.0 | 7.0 | 6.0 | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 2.0 |
| WebKit | reverse | 4.0 | 5.0 | 11.0 | 11.0 | 8.0 | 9.0 | 33.0 | 17.0 | 7.0 | 4.0 | 3.0 | 3.0 | 3.0 | 4.0 | 3.0 | 2.0 |

### Operations 1

| Engine | Order | Original | Const | Hoist | Stream | StreamConst | Dot | DotConst | DotAdd | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.8831 | 4.9229 | 3.587 | 3.9694 | 4.8304 | 3.7163 | 4.1486 | 3.6986 | 4.8821 | 4.8728 | 4.8852 | 1.5952 |
| Node | reverse | 4.9333 | 4.9074 | 3.6538 | 4.035 | 4.8672 | 3.6992 | 4.1677 | 3.6949 | 4.9588 | 4.8746 | 4.8961 | 1.6256 |
| Chromium | forward | 4.95 | 4.9 | 3.6 | 4.1 | 4.1 | 3.7 | 3.5 | 3.65 | 4.2 | 4.05 | 4.9 | 1.6 |
| Chromium | reverse | 4.9 | 4.9 | 3.7 | 4.1 | 4.0 | 3.7 | 3.5 | 3.7 | 4.25 | 4.1 | 5.0 | 1.7 |
| Firefox | forward | 7.5 | 9.0 | 8.5 | 7.0 | 6.0 | 5.0 | 5.0 | 4.5 | 8.5 | 8.5 | 7.0 | 2.5 |
| Firefox | reverse | 6.0 | 7.5 | 8.0 | 7.0 | 5.5 | 5.0 | 4.0 | 4.5 | 8.5 | 8.5 | 8.5 | 2.0 |
| WebKit | forward | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 3.0 | 3.0 | 3.0 | 6.0 | 6.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 5.0 | 5.0 | 5.0 | 4.0 | 3.0 | 3.0 | 3.0 | 6.5 | 5.0 | 4.0 | 2.0 |

### Operations 2

| Engine | Order | Original | Const | Hoist | Stream | StreamConst | Dot | DotConst | DotAdd | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.8991 | 4.9312 | 3.635 | 4.0493 | 4.8566 | 3.6876 | 4.1813 | 3.7134 | 4.9157 | 4.8863 | 4.9397 | 1.696 |
| Node | reverse | 5.0462 | 5.0989 | 3.7334 | 4.1633 | 5.0378 | 3.7732 | 4.2782 | 3.7789 | 5.1605 | 5.0282 | 5.0867 | 1.69 |
| Chromium | forward | 4.95 | 4.9 | 3.7 | 4.1 | 4.1 | 3.7 | 3.6 | 3.7 | 4.3 | 4.1 | 4.95 | 1.6 |
| Chromium | reverse | 4.9 | 4.95 | 3.6 | 4.1 | 4.05 | 3.7 | 3.5 | 3.7 | 4.2 | 4.05 | 4.9 | 1.6 |
| Firefox | forward | 5.0 | 5.0 | 5.0 | 5.0 | 5.5 | 3.5 | 3.0 | 4.0 | 5.5 | 5.0 | 5.0 | 1.5 |
| Firefox | reverse | 7.5 | 7.0 | 7.0 | 7.0 | 9.0 | 5.0 | 6.5 | 5.0 | 8.5 | 8.5 | 9.0 | 3.0 |
| WebKit | forward | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 3.0 | 3.0 | 3.0 | 7.0 | 6.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 5.0 | 5.0 | 5.0 | 4.0 | 3.0 | 3.0 | 3.0 | 6.0 | 4.0 | 4.0 | 2.0 |

### Preloading 1

| Engine | Order | Original | Hoist | Dot | Preload | PreloadConst | PreloadAdd | C dot | C add | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.9194 | 3.6226 | 3.6808 | 3.3008 | 3.3335 | 3.3995 | 4.2136 | 4.4009 | 4.9232 | 1.682 |
| Node | reverse | 4.8528 | 3.5809 | 3.6908 | 3.2448 | 3.3002 | 3.3167 | 4.1819 | 4.3065 | 4.8629 | 1.5917 |
| Chromium | forward | 4.9 | 3.6 | 3.7 | 3.35 | 3.3 | 3.3 | 3.6 | 3.8 | 4.9 | 1.6 |
| Chromium | reverse | 5.05 | 3.7 | 3.7 | 3.3 | 3.3 | 3.35 | 3.55 | 3.8 | 4.95 | 1.6 |
| Firefox | forward | 8.5 | 9.5 | 7.0 | 7.0 | 7.0 | 5.0 | 6.0 | 6.5 | 10.5 | 3.0 |
| Firefox | reverse | 9.0 | 11.0 | 5.0 | 6.0 | 6.5 | 6.0 | 6.5 | 6.0 | 9.5 | 4.0 |
| WebKit | forward | 4.0 | 4.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 5.0 | 1.0 |
| WebKit | reverse | 5.0 | 5.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.5 | 4.0 | 2.0 |

### Preloading 2

| Engine | Order | Original | Hoist | Dot | Preload | PreloadConst | PreloadAdd | C dot | C add | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.8848 | 3.6223 | 3.6931 | 3.2478 | 3.309 | 3.3705 | 4.1963 | 4.3789 | 4.9189 | 1.5886 |
| Node | reverse | 4.9109 | 3.6246 | 3.6948 | 3.3255 | 3.3386 | 3.4037 | 4.2213 | 4.3753 | 4.9257 | 1.625 |
| Chromium | forward | 4.9 | 3.7 | 3.7 | 3.35 | 3.3 | 3.4 | 3.6 | 3.7 | 4.9 | 1.7 |
| Chromium | reverse | 5.0 | 3.7 | 3.7 | 3.3 | 3.3 | 3.3 | 3.5 | 3.75 | 4.9 | 1.6 |
| Firefox | forward | 9.0 | 9.5 | 7.0 | 5.0 | 6.0 | 6.0 | 6.0 | 6.0 | 10.0 | 3.0 |
| Firefox | reverse | 8.5 | 9.0 | 5.5 | 5.5 | 7.0 | 6.5 | 6.5 | 5.0 | 8.5 | 2.5 |
| WebKit | forward | 4.0 | 4.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 5.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 4.0 | 2.0 |

## Run conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Observation files record monitoring gaps. No external acceptance test ran.

| Raw data | Entries per round | CPU | Samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/channel-dots/probes.json) | 12 | 26 | 18 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [again](history/channel-dots/again.json) | 12 | 26 | 19 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [weights](history/channel-dots/weights.json) | 10 | 26 | 16 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [more](history/channel-dots/more.json) | 10 | 26 | 16 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [first](history/channel-dots/first.json) | 10 | 26 | 66 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [second](history/channel-dots/second.json) | 10 | 26 | 63 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [matched](history/channel-dots/matched.json) | 16 | 26 | 29 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [repeat](history/channel-dots/repeat.json) | 16 | 26 | 30 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
