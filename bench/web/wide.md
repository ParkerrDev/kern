# Wider floating-point batches

Metal Lang now loads wide rows a block at a time. For 32 f32 fields on Node, a batch took 30.1% to 33.1% less time than with [748a3dd](https://github.com/ParkerrDev/metal-lang/tree/748a3dda79a98fd225e9b2f69ca88dc6d1a610ac). Across eight functions and four engines the new compiler led its predecessor in 14 comparisons. The other 18 were uncertain. The eight-function module grew from 7,903 to 10,175 bytes. Node's optimized batch functions shrank from 12,184 to 8,920 bytes in total.

Against the fastest of six peers, Metal Lang led once, tied four times and left 27 comparisons uncertain. The lead was on Chromium for five f32 fields. No loss met the same threshold. Individual schedules did show slowdowns, including a 40% increase over the previous compiler on Firefox for eight f32 fields. These results apply to one machine and one formula. They do not establish a general ranking.

## What changed

The [previous compiler](points.md) already used SIMD for these functions. It assembled one column at a time from separate rows, then evaluated the expression. The [new compiler](../../src/wasm_float.s) loads a block the first time the expression reads any of its fields. For f32, four disjoint 16-byte loads read four fields in each of four rows. Eight shuffles put the fields in columns. For f64, two loads and two shuffles give two columns. Each complete block is loaded at most once. Individual lane loads handle the last few fields without reading into another row.

The batch checks the full input extent before the first write. The expression keeps its original order, including repeated or reordered arguments, and canonicalizes NaN results. Stores compact the results in place. The original scalar code handles leftover rows. The [Lean checks](../../proofs/WasmChunks.lean) cover the column permutations, block keys and read bounds. [Compiler tests](../../tests/wasm.mjs) check both precisions through 32 fields, repeated reads across blocks, exact memory ends, faults and unchanged suffixes. Rows with up to four fields retain their earlier code. The [Web SDK](../../docs/web.md#process-wider-rows) archive is unchanged.

## How we selected the layout

The [generator](wide_sources.py) computes the square root of the sum of squares from left to right. `len5f32` means five single-precision fields per row. The [Node search](wide_layouts.py) rewrites the loads in the earlier compiler's Wasm for every field count from five through 32 at both precisions. It keeps the guards, arithmetic, result store and scalar tail. Each sample includes 64 passes over 2,051 rows.

| Layout | When it loads | How it forms columns |
| --- | --- | --- |
| Prior | Before evaluation | Load each lane separately |
| Deferred | At first use | Load each lane separately |
| Columns | Before evaluation | Combine half rows, then take alternating fields |
| Interleave | Before evaluation | Alternate fields from row pairs, then join halves |
| Blocks | At first use | Same permutations as Columns |
| Unpack | At first use | Same permutations as Interleave |

We selected Unpack after looking at both exploratory runs. Its mean time ratios to Prior were 0.8013 for f32 and 0.9044 for f64. Blocks was close at 0.8018 and 0.9048. For f64, Blocks and Unpack have identical map bodies and optimized listings. The same is true of Columns and Interleave. Their small timing differences illustrate measurement noise. Unpack led Prior on all 28 f32 functions and 21 f64 functions. The remaining seven f64 comparisons were uncertain. Five, seven and nine f64 fields had slightly higher mean times with Unpack.

A rebuild checks the text and optimized listings of all 56 compiler maps against Unpack. The compiler and the experimental assembler encode the whole modules differently. The four-engine comparison uses fresh compiler output for five, eight, 16 and 32 fields at each precision. Other widths only have Node data.

## Peer code and machine instructions

[Peer generation](point_sources.py) uses the same compiler flags as the [point study](points.md). Clang compiles scalar C and C++ with SIMD enabled and contraction disabled. They give identical modules. C SIMD, Zig and AssemblyScript explicitly shuffle fields. Rust uses checked slices. The other languages receive valid input at byte 131,072 of memory 0, with a slice length for Rust. Metal Lang checks memory 1 starting at byte zero. Their interfaces and checks differ.

For 32 f32 fields the C SIMD assembly and AssemblyScript Wasm both use block loads and shuffles. In the [optimized Node listings](history/wide/compiled-code.json.gz), the earlier Metal Lang map contains 96 `vpinsrd` instructions. The new map has none and uses 64 packed unpack instructions. AssemblyScript uses 32 `vshufps` and 33 packed unpack instructions. All three contain 32 `vmulps`, 31 `vaddps` and one `vsqrtps`. AssemblyScript's optimized function is smaller at 1,688 bytes against Metal Lang's 1,904. These are static x86-64 counts from forced TurboFan compilation. We did not capture the machine code used in browser timing.

## What the comparison measures

The [driver](points/driver.js) reserves space for 256 bytes per row in this study. Each timed pass copies the input and a 16-byte guard, then calls raw Wasm. Reset measures the copy alone. Times exclude compilation, memory growth, binding and worker transfers. The JavaScript reference rounds each f32 operation, with both signs of zero, subnormals, overflow, infinities and NaNs with payloads in the inputs. After two warmup batches and every sample the driver checks the output, untouched suffix and guard byte for byte.

Two trials each use forward and reverse schedules. Creation, engines, cases and measurement order reverse together. Every entry occupies every timing position once per schedule. The fastest peer is selected separately in each schedule. A lead or loss requires the same direction in all four schedules and a gap larger than the largest difference between identical controls in each. The controls are copies of Metal Lang, Prior and C SIMD, plus C and C++. The Node search uses only Prior and its copy as controls. Four equal medians count as a tie. All other outcomes are uncertain. The ranges are descriptive. CPU pressure, throttling, I/O pressure, a monitoring gap and coarse timers limit precision.

The initial comparison used 96 passes over 8,195 rows. In the [second run](history/wide/second.json), Firefox reported five zero-duration arithmetic samples for `len5f32` in reverse order. The strict timing check failed. We retained the raw readings and excluded that function's entire 96-pass comparison across all engines. The [repeat](wide_repeat.py) uses 768 passes, the same modules and the same row count. Every scored arithmetic sample was positive. Some copy-only times were zero. The archive has 3,328 scored rounds, 192 excluded rounds and 96 diagnostic rounds.

Chromium's five-field f32 gap was unusually large. Metal Lang took 11.80 to 11.95 ms and the fastest peer, AssemblyScript, took 42.65 to 42.95 ms. The lead persisted with [eager optimization requested](wide_chromium.py) and in a separate [address check](wide_offset.py) that moved every peer's input 64 bytes later. Against Prior the address check was uncertain. The cause of the gap remains open. The diagnostic schedules are separate from the score.

## Reproduce

Use the revision that introduced this report with the [recorded tools](history/wide/compiled-builds.json), the Rust wasm32-unknown-unknown target and the [browser setup](README.md). Use system Chromium for the diagnostics. Compiler hashes use GNU Binutils 2.47 and `objcopy --strip-debug`. The first measurements used 748a3dd with only `src/wasm_float.s` replaced. The compiler built on 6d22436 includes the incremental proof updates. It reproduced the same Wasm and normalized machine code. The Chromium diagnostics used that integrated compiler.

| Artifact | SHA-256 |
| --- | --- |
| Prior compiler | `5197227281af9551787b99b2a8c87245673c8acdcdc5aaf7c90b0fb05b4a17bc` |
| First measured compiler | `7f208f3b9aa146b7ea77be5379831d59ea963224a72f98dd1552a82ecec4ed32` |
| Integrated compiler | `c2bbacae9276624e2be6fb0c57ecd74ae9a6b4203548221d9ebcda2a41e90581` |
| Metal Lang help text | `b8bbbc46d34cdbedad8b3cbba3f8a5c02584f5b4efd855cf19fc972ffdbf6023` |
| Metal Lang Web SDK | `9462ccd5cacdf59e1e31122f3f71898304c8e02a5fba8f16e4b795723d76808c` |

```sh
python3 bench/web/wide_report.py
python3 bench/web/test_wide_runs.py
root=build/web-bench/wide
mkdir -p "$root/src-748a3dd"
git archive 748a3dd Makefile src native | tar -x -C "$root/src-748a3dd"
make -j1 -C "$root/src-748a3dd" slop
cp "$root/src-748a3dd/slop" "$root/748a3dd"
make -j1 slop
python3 bench/web/wide_build.py layouts
python3 bench/web/wide_build.py compiled
python3 bench/web/wide_report.py --rebuilt
```

Both build directories retain generated sources, compiler assembly where available, binary disassembly, text and Node listings. WABT 1.0.42 can omit the memory index when printing a zero-extending vector load. The builder checks memory operands in binary disassembly and writes memory 1 explicitly in the rewritten sources. The [listing check](point_report.py) normalizes branch and call addresses and the two observed process-local floating-point masks. It preserves their page offsets and verifies the following vector AND. The [manifest](history/wide/SHA256SUMS) covers the archived files.

To collect fresh samples choose an available CPU and fresh directories. Keep the timings separate from the checked-in observations.

```sh
cpu=26
for tag in probe again; do python3 bench/web/wide_build.py layouts --cpu "$cpu" --trial "$tag"; done
for tag in first second; do python3 bench/web/wide_build.py compiled --cpu "$cpu" --trial "$tag"; done
for tag in long longer; do python3 bench/web/wide_repeat.py --cpu "$cpu" --trial "$tag"; done
for tag in eager confirm; do python3 bench/web/wide_chromium.py --cpu "$cpu" --trial "$tag"; done
for tag in offset shift; do python3 bench/web/wide_offset.py --cpu "$cpu" --trial "$tag"; done
python3 bench/web/wide_report.py --archive --input "$root/replay" --rebuilt
```

<!-- wide results -->

## Compiler comparison

| Slop against | Type | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| 748a3dd | f32 | 9 | 0 | 7 | 0 |
| 748a3dd | f64 | 5 | 0 | 11 | 0 |
| Fastest peer | f32 | 1 | 1 | 14 | 0 |
| Fastest peer | f64 | 0 | 3 | 13 | 0 |

| Engine | Function | 748a3dd | Peers | Time change vs 748a3dd | Fastest peer at least once |
| --- | --- | --- | --- | --- | --- |
| Node | len5f32 | lead | uncertain | -7.2% to -6.3% | AssemblyScript |
| Node | len8f32 | lead | uncertain | -15.9% to -13.7% | AssemblyScript |
| Node | len16f32 | lead | uncertain | -23.5% to -16.9% | AssemblyScript |
| Node | len32f32 | lead | uncertain | -33.1% to -30.1% | AssemblyScript |
| Node | len5f64 | uncertain | uncertain | -0.1% to +0.1% | C, C SIMD, AssemblyScript |
| Node | len8f64 | uncertain | uncertain | -1.1% to +0.5% | C SIMD, AssemblyScript |
| Node | len16f64 | lead | uncertain | -10.9% to -10.1% | AssemblyScript |
| Node | len32f64 | lead | uncertain | -25.6% to -16.0% | AssemblyScript |
| Chromium | len5f32 | lead | lead | -7.1% to -5.2% | AssemblyScript |
| Chromium | len8f32 | lead | uncertain | -16.0% to -13.6% | AssemblyScript |
| Chromium | len16f32 | uncertain | uncertain | -28.6% to -19.6% | AssemblyScript |
| Chromium | len32f32 | lead | uncertain | -38.2% to -32.5% | AssemblyScript |
| Chromium | len5f64 | uncertain | uncertain | -2.9% to +2.6% | C, C++, C SIMD, Rust |
| Chromium | len8f64 | uncertain | uncertain | -1.2% to +2.4% | C SIMD, AssemblyScript |
| Chromium | len16f64 | lead | uncertain | -37.3% to -9.2% | AssemblyScript |
| Chromium | len32f64 | lead | uncertain | -19.0% to -14.7% | AssemblyScript |
| Firefox | len5f32 | uncertain | uncertain | -16.7% to +0.0% | AssemblyScript |
| Firefox | len8f32 | uncertain | uncertain | -20.0% to +40.0% | C++, C SIMD, AssemblyScript |
| Firefox | len16f32 | uncertain | uncertain | -20.0% to +0.0% | Rust, AssemblyScript |
| Firefox | len32f32 | uncertain | uncertain | -12.5% to +0.0% | C, C++, Rust, AssemblyScript |
| Firefox | len5f64 | uncertain | uncertain | +0.0% to +14.3% | C, C SIMD, Rust, Zig, AssemblyScript |
| Firefox | len8f64 | uncertain | uncertain | +0.0% to +25.0% | C, C++, C SIMD, Rust, AssemblyScript |
| Firefox | len16f64 | uncertain | tie | -6.7% to +0.0% | C SIMD, AssemblyScript |
| Firefox | len32f64 | uncertain | uncertain | -3.4% to +3.6% | AssemblyScript |
| WebKit | len5f32 | uncertain | uncertain | -12.5% to -12.5% | C SIMD, AssemblyScript |
| WebKit | len8f32 | uncertain | tie | -14.3% to +0.0% | C SIMD, Zig, AssemblyScript |
| WebKit | len16f32 | lead | uncertain | -37.5% to -28.6% | Rust, AssemblyScript |
| WebKit | len32f32 | lead | uncertain | -60.0% to -54.2% | Rust, AssemblyScript |
| WebKit | len5f64 | uncertain | uncertain | -14.3% to +0.0% | C SIMD, Rust, AssemblyScript |
| WebKit | len8f64 | uncertain | tie | -20.0% to +0.0% | C++, C SIMD, AssemblyScript |
| WebKit | len16f64 | uncertain | tie | -20.0% to -11.1% | Rust, AssemblyScript |
| WebKit | len32f64 | lead | uncertain | -60.0% to -57.5% | C, C++, Rust, AssemblyScript |

## Chromium len5f32 diagnostics

Medians in milliseconds for 768 resets and calls. Only Default contributes to the comparison above.

| Setting | 748a3dd | Fastest peer |
| --- | --- | --- |
| Default | lead | lead |
| Eager | lead | lead |
| Offset | uncertain | lead |

| Run | Order | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| long | forward | 11.900 | 12.700 | 46.800 | 46.700 | 43.500 | 46.600 | 44.000 | 42.950 | 11.850 | 12.600 | 43.550 | 4.750 |
| long | reverse | 11.800 | 12.700 | 46.600 | 46.500 | 43.400 | 46.700 | 44.400 | 42.900 | 11.900 | 12.650 | 43.450 | 4.700 |
| longer | forward | 11.950 | 12.600 | 46.550 | 46.550 | 43.250 | 46.650 | 44.250 | 42.850 | 11.900 | 12.650 | 43.300 | 4.700 |
| longer | reverse | 11.800 | 12.650 | 46.400 | 46.350 | 43.200 | 46.500 | 44.100 | 42.650 | 11.800 | 12.600 | 43.200 | 4.650 |
| eager | forward | 11.900 | 12.700 | 46.750 | 46.600 | 43.350 | 46.650 | 44.400 | 42.900 | 11.900 | 12.700 | 43.450 | 4.800 |
| eager | reverse | 11.900 | 12.700 | 46.700 | 46.600 | 43.400 | 46.750 | 44.300 | 42.900 | 11.900 | 12.700 | 43.400 | 4.700 |
| confirm | forward | 11.950 | 12.700 | 46.700 | 46.750 | 43.600 | 46.800 | 44.500 | 43.000 | 11.950 | 12.700 | 43.550 | 4.750 |
| confirm | reverse | 12.000 | 12.900 | 46.950 | 46.850 | 43.800 | 47.250 | 44.700 | 43.000 | 12.000 | 12.850 | 43.800 | 4.800 |
| offset | forward | 12.000 | 12.850 | 48.500 | 47.250 | 44.350 | 48.000 | 44.700 | 43.600 | 11.900 | 12.600 | 43.900 | 4.600 |
| offset | reverse | 11.800 | 12.750 | 47.000 | 46.900 | 44.000 | 47.300 | 45.050 | 43.200 | 11.900 | 12.700 | 43.950 | 4.800 |
| shift | forward | 12.300 | 13.000 | 48.550 | 48.300 | 44.800 | 48.700 | 45.800 | 44.800 | 12.100 | 12.850 | 45.100 | 4.700 |
| shift | reverse | 12.800 | 13.550 | 49.450 | 50.200 | 46.400 | 49.950 | 48.200 | 45.750 | 12.650 | 13.350 | 46.850 | 5.000 |

## Node layout probes

The entries are geometric means of median time divided by the corresponding median for 748a3dd. Each field count has four schedules with equal weight. Lower is faster.

| Function | Deferred | Columns | Interleave | Blocks | Unpack | Unpack vs prior |
| --- | --- | --- | --- | --- | --- | --- |
| len5f32 | 1.0031 | 0.9211 | 0.9185 | 0.9312 | 0.9311 | lead |
| len6f32 | 0.9917 | 0.9177 | 0.9199 | 0.9212 | 0.9221 | lead |
| len7f32 | 0.9884 | 0.9397 | 0.9384 | 0.9190 | 0.9210 | lead |
| len8f32 | 0.9916 | 0.8777 | 0.8769 | 0.8612 | 0.8604 | lead |
| len9f32 | 0.8697 | 1.0966 | 0.8110 | 0.7929 | 0.7919 | lead |
| len10f32 | 0.9581 | 0.8948 | 0.8955 | 0.8757 | 0.8771 | lead |
| len11f32 | 0.9430 | 0.8912 | 0.8934 | 0.8680 | 0.8686 | lead |
| len12f32 | 0.9874 | 0.8619 | 0.8772 | 0.8224 | 0.8024 | lead |
| len13f32 | 0.9313 | 0.8704 | 0.8698 | 0.8477 | 0.8441 | lead |
| len14f32 | 0.9057 | 0.8467 | 0.8455 | 0.8153 | 0.8163 | lead |
| len15f32 | 0.9001 | 0.8583 | 0.8583 | 0.8184 | 0.8192 | lead |
| len16f32 | 0.9019 | 0.8444 | 0.8409 | 0.7804 | 0.7832 | lead |
| len17f32 | 0.8998 | 0.8764 | 0.8761 | 0.8310 | 0.8316 | lead |
| len18f32 | 0.8942 | 0.8760 | 0.8761 | 0.8205 | 0.8192 | lead |
| len19f32 | 0.8865 | 0.8847 | 0.8853 | 0.8213 | 0.8223 | lead |
| len20f32 | 0.8838 | 0.8708 | 0.8699 | 0.8096 | 0.8092 | lead |
| len21f32 | 0.8750 | 0.8866 | 0.8857 | 0.8066 | 0.8049 | lead |
| len22f32 | 0.8740 | 0.8762 | 0.8757 | 0.7923 | 0.7980 | lead |
| len23f32 | 0.8725 | 0.8785 | 0.8794 | 0.7894 | 0.7884 | lead |
| len24f32 | 0.9177 | 0.9061 | 0.9236 | 0.8082 | 0.8156 | lead |
| len25f32 | 0.8722 | 0.8796 | 0.8790 | 0.7846 | 0.7845 | lead |
| len26f32 | 0.8600 | 0.8758 | 0.8736 | 0.7768 | 0.7731 | lead |
| len27f32 | 0.8201 | 0.8436 | 0.8421 | 0.7573 | 0.7576 | lead |
| len28f32 | 0.7784 | 0.7719 | 0.7741 | 0.6807 | 0.6798 | lead |
| len29f32 | 0.7611 | 0.8034 | 0.7980 | 0.6988 | 0.6977 | lead |
| len30f32 | 0.7815 | 0.8164 | 0.8150 | 0.7244 | 0.7246 | lead |
| len31f32 | 0.7625 | 0.7941 | 0.7927 | 0.6994 | 0.6985 | lead |
| len32f32 | 0.7513 | 0.7844 | 0.7869 | 0.6750 | 0.6737 | lead |
| All f32 | 0.8849 | 0.8712 | 0.8625 | 0.8018 | 0.8013 |  |

| Function | Deferred | Columns | Interleave | Blocks | Unpack | Unpack vs prior |
| --- | --- | --- | --- | --- | --- | --- |
| len5f64 | 1.0017 | 1.0057 | 1.0080 | 1.0010 | 1.0074 | uncertain |
| len6f64 | 1.0019 | 1.0054 | 1.0002 | 1.0009 | 0.9995 | uncertain |
| len7f64 | 1.0034 | 1.0072 | 1.0068 | 1.0089 | 1.0064 | uncertain |
| len8f64 | 1.0004 | 1.0077 | 1.0033 | 1.0007 | 0.9964 | uncertain |
| len9f64 | 1.0006 | 1.0091 | 1.0144 | 1.0042 | 1.0080 | uncertain |
| len10f64 | 0.9997 | 0.9977 | 1.0023 | 0.9984 | 0.9981 | uncertain |
| len11f64 | 0.9853 | 0.9733 | 0.9767 | 0.9741 | 0.9676 | lead |
| len12f64 | 0.9854 | 0.9507 | 0.9498 | 0.9293 | 0.9228 | lead |
| len13f64 | 0.9546 | 0.9544 | 0.9557 | 0.9666 | 0.9640 | lead |
| len14f64 | 0.9453 | 0.9357 | 0.9325 | 0.9171 | 0.9204 | lead |
| len15f64 | 0.9547 | 0.9623 | 0.9669 | 0.9598 | 0.9589 | uncertain |
| len16f64 | 0.9393 | 0.9597 | 0.9587 | 0.8910 | 0.8907 | lead |
| len17f64 | 0.9447 | 0.9751 | 0.9796 | 0.9235 | 0.9230 | lead |
| len18f64 | 0.9530 | 0.9566 | 0.9562 | 0.8806 | 0.8823 | lead |
| len19f64 | 0.9459 | 1.0050 | 1.0057 | 0.9185 | 0.9226 | lead |
| len20f64 | 0.8992 | 0.9266 | 0.9265 | 0.8569 | 0.8566 | lead |
| len21f64 | 0.8628 | 0.9158 | 0.9158 | 0.8669 | 0.8661 | lead |
| len22f64 | 0.8616 | 0.8966 | 0.8986 | 0.8432 | 0.8434 | lead |
| len23f64 | 0.8723 | 0.9517 | 0.9510 | 0.8759 | 0.8750 | lead |
| len24f64 | 0.8540 | 0.9624 | 0.9633 | 0.8294 | 0.8288 | lead |
| len25f64 | 0.8640 | 0.9849 | 0.9862 | 0.8684 | 0.8680 | lead |
| len26f64 | 0.8494 | 0.9695 | 0.9682 | 0.8306 | 0.8311 | lead |
| len27f64 | 0.8558 | 0.9828 | 0.9834 | 0.8544 | 0.8536 | lead |
| len28f64 | 0.8517 | 0.9671 | 0.9692 | 0.8241 | 0.8243 | lead |
| len29f64 | 0.8638 | 0.9800 | 0.9807 | 0.8571 | 0.8583 | lead |
| len30f64 | 0.8656 | 0.9607 | 0.9617 | 0.8237 | 0.8232 | lead |
| len31f64 | 0.8625 | 0.9743 | 0.9738 | 0.8453 | 0.8443 | lead |
| len32f64 | 0.8871 | 0.9656 | 0.9648 | 0.8477 | 0.8466 | lead |
| All f64 | 0.9220 | 0.9690 | 0.9696 | 0.9048 | 0.9044 |  |

## Module and optimized code sizes

Wasm bytes include every export. The Node column sums optimized instruction bytes for the batch maps only. Different studies use different export counts.

| Study | Build | Maps | Wasm | Node |
| --- | --- | --- | --- | --- |
| layouts | Prior | 56 | 63826 | 96460 |
| layouts | Deferred | 56 | 63826 | 90764 |
| layouts | Columns | 56 | 82182 | 75532 |
| layouts | Interleave | 56 | 82182 | 74892 |
| layouts | Blocks | 56 | 82182 | 69004 |
| layouts | Unpack | 56 | 82182 | 68364 |
| compiled | Slop | 8 | 10175 | 8920 |
| compiled | Prior | 8 | 7903 | 12184 |
| compiled | C | 8 | 8397 | 12464 |
| compiled | C++ | 8 | 8397 | 12464 |
| compiled | C SIMD | 8 | 9993 | 11520 |
| compiled | Rust | 8 | 9539 | 14100 |
| compiled | Zig | 8 | 10437 | 11544 |
| compiled | AssemblyScript | 8 | 8744 | 9412 |

## Run conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Each file includes monitoring gaps. No external acceptance test ran.

| Run | Engines | Rows | Passes | CPU | Observations | Flags |
| --- | --- | --- | --- | --- | --- | --- |
| [probe](history/wide/probe.json) | 1 | 2051 | 64 | 26 | 18 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [again](history/wide/again.json) | 1 | 2051 | 64 | 26 | 17 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [first](history/wide/first.json) | 4 | 8195 | 96 | 26 | 96 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [second](history/wide/second.json) | 4 | 8195 | 96 | 26 | 94 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [long](history/wide/long.json) | 4 | 8195 | 768 | 26 | 32 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, sampling_gap |
| [longer](history/wide/longer.json) | 4 | 8195 | 768 | 26 | 33 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [eager](history/wide/eager.json) | 1 | 8195 | 768 | 26 | 14 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [confirm](history/wide/confirm.json) | 1 | 8195 | 768 | 26 | 14 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [offset](history/wide/offset.json) | 1 | 8195 | 768 | 26 | 14 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [shift](history/wide/shift.json) | 1 | 8195 | 768 | 26 | 15 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |

## Median milliseconds in the compiler comparison

Each entry has twelve samples per schedule. Each sample includes 768 resets and calls for len5f32 and 96 for the other functions. Reset times the copy alone.

### First run, forward order

| Engine | Function | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | len5f32 | 10.538 | 11.251 | 14.594 | 14.389 | 10.904 | 14.630 | 11.955 | 10.539 |
| Node | len8f32 | 1.866 | 2.220 | 2.782 | 2.782 | 1.961 | 2.786 | 2.155 | 1.849 |
| Node | len16f32 | 3.719 | 4.711 | 5.418 | 5.422 | 4.170 | 4.298 | 4.362 | 3.656 |
| Node | len32f32 | 7.580 | 11.246 | 8.903 | 8.891 | 9.068 | 8.477 | 9.344 | 7.508 |
| Node | len5f64 | 3.334 | 3.338 | 3.347 | 3.349 | 3.336 | 3.350 | 3.388 | 3.335 |
| Node | len8f64 | 3.965 | 4.010 | 4.195 | 4.179 | 3.975 | 4.217 | 4.320 | 3.968 |
| Node | len16f64 | 6.595 | 7.337 | 8.293 | 8.354 | 12.057 | 7.830 | 13.807 | 6.549 |
| Node | len32f64 | 14.223 | 19.129 | 16.297 | 16.455 | 23.742 | 15.979 | 25.453 | 14.217 |
| Chromium | len5f32 | 11.900 | 12.700 | 46.800 | 46.700 | 43.500 | 46.600 | 44.000 | 42.950 |
| Chromium | len8f32 | 2.100 | 2.500 | 3.100 | 3.100 | 2.200 | 3.050 | 2.400 | 2.100 |
| Chromium | len16f32 | 3.900 | 4.850 | 5.650 | 5.600 | 6.250 | 4.400 | 5.200 | 3.800 |
| Chromium | len32f32 | 7.700 | 12.450 | 9.200 | 9.000 | 9.300 | 8.500 | 9.500 | 7.700 |
| Chromium | len5f64 | 3.400 | 3.500 | 3.450 | 3.500 | 3.500 | 3.550 | 3.600 | 3.550 |
| Chromium | len8f64 | 4.300 | 4.200 | 4.400 | 4.450 | 4.200 | 4.400 | 4.500 | 4.200 |
| Chromium | len16f64 | 6.800 | 7.600 | 8.500 | 8.500 | 7.700 | 8.100 | 8.700 | 6.800 |
| Chromium | len32f64 | 14.200 | 17.250 | 16.350 | 16.250 | 27.700 | 16.100 | 28.250 | 14.100 |
| Firefox | len5f32 | 11.000 | 11.000 | 15.000 | 16.000 | 12.500 | 15.500 | 13.000 | 12.000 |
| Firefox | len8f32 | 3.500 | 2.500 | 4.500 | 3.500 | 3.500 | 4.500 | 4.000 | 4.000 |
| Firefox | len16f32 | 4.000 | 4.000 | 5.000 | 6.000 | 5.000 | 4.000 | 5.000 | 4.000 |
| Firefox | len32f32 | 8.000 | 8.000 | 9.000 | 9.000 | 12.000 | 9.000 | 12.000 | 9.000 |
| Firefox | len5f64 | 4.000 | 3.500 | 3.000 | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 |
| Firefox | len8f64 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 |
| Firefox | len16f64 | 7.000 | 7.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.500 | 7.000 |
| Firefox | len32f64 | 14.000 | 14.000 | 16.000 | 16.000 | 17.000 | 16.000 | 18.500 | 14.500 |
| WebKit | len5f32 | 14.000 | 16.000 | 19.000 | 19.000 | 14.000 | 19.000 | 17.000 | 15.000 |
| WebKit | len8f32 | 3.000 | 3.000 | 5.000 | 4.500 | 3.000 | 5.000 | 3.000 | 3.000 |
| WebKit | len16f32 | 5.000 | 7.000 | 7.000 | 6.000 | 6.000 | 5.500 | 6.500 | 6.000 |
| WebKit | len32f32 | 11.000 | 25.000 | 12.000 | 12.000 | 13.500 | 11.000 | 14.000 | 11.000 |
| WebKit | len5f64 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 |
| WebKit | len8f64 | 4.000 | 5.000 | 5.000 | 4.500 | 4.000 | 5.000 | 6.000 | 4.500 |
| WebKit | len16f64 | 8.000 | 10.000 | 9.000 | 10.000 | 9.000 | 8.000 | 11.000 | 8.000 |
| WebKit | len32f64 | 17.000 | 41.000 | 17.000 | 17.000 | 21.000 | 17.000 | 26.500 | 17.000 |

| Engine | Function | Slop | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- |
| Node | len5f32 | 10.538 | 10.750 | 11.321 | 10.905 | 3.355 |
| Node | len8f32 | 1.866 | 1.869 | 2.218 | 1.958 | 0.650 |
| Node | len16f32 | 3.719 | 3.726 | 4.714 | 4.154 | 1.431 |
| Node | len32f32 | 7.580 | 7.607 | 11.232 | 9.118 | 2.920 |
| Node | len5f64 | 3.334 | 3.339 | 3.339 | 3.340 | 0.815 |
| Node | len8f64 | 3.965 | 3.967 | 3.983 | 3.966 | 1.356 |
| Node | len16f64 | 6.595 | 6.570 | 7.348 | 11.989 | 3.008 |
| Node | len32f64 | 14.223 | 14.341 | 19.344 | 23.722 | 7.610 |
| Chromium | len5f32 | 11.900 | 11.850 | 12.600 | 43.550 | 4.750 |
| Chromium | len8f32 | 2.100 | 2.100 | 2.500 | 2.200 | 0.800 |
| Chromium | len16f32 | 3.900 | 3.900 | 4.900 | 4.400 | 1.550 |
| Chromium | len32f32 | 7.700 | 7.700 | 12.450 | 9.300 | 3.000 |
| Chromium | len5f64 | 3.400 | 3.500 | 3.500 | 3.500 | 0.950 |
| Chromium | len8f64 | 4.300 | 4.200 | 4.250 | 4.300 | 1.600 |
| Chromium | len16f64 | 6.800 | 6.800 | 7.550 | 7.800 | 3.050 |
| Chromium | len32f64 | 14.200 | 14.350 | 17.050 | 27.950 | 7.200 |
| Firefox | len5f32 | 11.000 | 10.000 | 11.000 | 12.000 | 4.000 |
| Firefox | len8f32 | 3.500 | 3.000 | 3.000 | 3.500 | 1.000 |
| Firefox | len16f32 | 4.000 | 4.000 | 4.000 | 5.000 | 1.500 |
| Firefox | len32f32 | 8.000 | 8.000 | 8.500 | 12.000 | 3.000 |
| Firefox | len5f64 | 4.000 | 3.500 | 4.000 | 3.500 | 1.000 |
| Firefox | len8f64 | 4.000 | 4.000 | 4.000 | 4.000 | 1.000 |
| Firefox | len16f64 | 7.000 | 7.000 | 6.000 | 8.000 | 3.000 |
| Firefox | len32f64 | 14.000 | 14.000 | 14.500 | 17.000 | 7.000 |
| WebKit | len5f32 | 14.000 | 14.000 | 16.000 | 16.000 | 4.000 |
| WebKit | len8f32 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |
| WebKit | len16f32 | 5.000 | 5.000 | 8.000 | 6.500 | 1.000 |
| WebKit | len32f32 | 11.000 | 11.000 | 25.000 | 14.000 | 3.000 |
| WebKit | len5f64 | 4.000 | 4.000 | 4.000 | 4.000 | 1.000 |
| WebKit | len8f64 | 4.000 | 4.500 | 5.000 | 5.000 | 1.000 |
| WebKit | len16f64 | 8.000 | 8.000 | 9.000 | 10.000 | 3.000 |
| WebKit | len32f64 | 17.000 | 17.000 | 41.000 | 25.000 | 7.000 |

### First run, reverse order

| Engine | Function | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | len5f32 | 10.336 | 11.127 | 14.452 | 14.445 | 10.844 | 14.457 | 11.898 | 10.381 |
| Node | len8f32 | 2.056 | 2.410 | 3.034 | 3.010 | 2.160 | 3.118 | 2.398 | 2.087 |
| Node | len16f32 | 4.966 | 5.979 | 6.666 | 6.663 | 5.366 | 5.501 | 5.557 | 4.868 |
| Node | len32f32 | 8.282 | 11.843 | 9.215 | 9.233 | 9.435 | 8.676 | 9.627 | 7.771 |
| Node | len5f64 | 3.939 | 3.943 | 3.914 | 3.944 | 3.933 | 3.952 | 4.002 | 3.950 |
| Node | len8f64 | 4.297 | 4.274 | 4.487 | 4.468 | 4.262 | 4.491 | 4.585 | 4.273 |
| Node | len16f64 | 6.762 | 7.550 | 8.504 | 8.578 | 7.755 | 8.156 | 8.630 | 6.820 |
| Node | len32f64 | 15.428 | 18.756 | 17.832 | 17.474 | 19.634 | 17.920 | 20.567 | 15.515 |
| Chromium | len5f32 | 11.800 | 12.700 | 46.600 | 46.500 | 43.400 | 46.700 | 44.400 | 42.900 |
| Chromium | len8f32 | 2.150 | 2.500 | 3.200 | 3.200 | 2.250 | 3.200 | 2.600 | 2.200 |
| Chromium | len16f32 | 4.000 | 5.600 | 5.800 | 5.800 | 4.400 | 4.550 | 4.700 | 3.900 |
| Chromium | len32f32 | 7.750 | 11.650 | 9.100 | 9.250 | 9.650 | 8.750 | 9.700 | 7.850 |
| Chromium | len5f64 | 3.600 | 3.600 | 3.700 | 3.650 | 3.600 | 3.550 | 3.700 | 3.600 |
| Chromium | len8f64 | 4.400 | 4.400 | 18.100 | 18.200 | 17.950 | 18.050 | 18.550 | 17.950 |
| Chromium | len16f64 | 6.900 | 11.000 | 8.750 | 8.550 | 10.350 | 8.200 | 13.150 | 7.100 |
| Chromium | len32f64 | 14.900 | 18.400 | 16.650 | 16.800 | 18.650 | 16.900 | 20.300 | 14.850 |
| Firefox | len5f32 | 10.000 | 12.000 | 16.000 | 16.000 | 12.000 | 16.000 | 14.000 | 11.500 |
| Firefox | len8f32 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| Firefox | len16f32 | 3.500 | 4.000 | 6.000 | 6.000 | 5.500 | 5.000 | 6.000 | 4.000 |
| Firefox | len32f32 | 8.000 | 9.000 | 9.000 | 9.000 | 12.000 | 9.000 | 13.000 | 9.000 |
| Firefox | len5f64 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| Firefox | len8f64 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 | 4.500 | 4.000 |
| Firefox | len16f64 | 7.000 | 7.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.500 | 7.000 |
| Firefox | len32f64 | 14.000 | 14.500 | 16.000 | 16.500 | 17.500 | 17.000 | 19.000 | 14.000 |
| WebKit | len5f32 | 14.000 | 16.000 | 19.000 | 19.000 | 16.000 | 19.000 | 16.000 | 13.000 |
| WebKit | len8f32 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 5.000 | 4.000 | 3.000 |
| WebKit | len16f32 | 5.000 | 8.000 | 9.000 | 9.000 | 6.500 | 7.000 | 7.000 | 6.000 |
| WebKit | len32f32 | 11.000 | 24.000 | 17.000 | 18.000 | 14.000 | 14.000 | 14.000 | 11.000 |
| WebKit | len5f64 | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 |
| WebKit | len8f64 | 4.000 | 4.500 | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 | 4.000 |
| WebKit | len16f64 | 8.000 | 10.000 | 11.000 | 11.000 | 11.000 | 11.000 | 12.000 | 8.000 |
| WebKit | len32f64 | 17.000 | 40.000 | 20.000 | 20.000 | 25.000 | 20.000 | 27.000 | 16.000 |

| Engine | Function | Slop | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- |
| Node | len5f32 | 10.336 | 10.339 | 11.264 | 10.837 | 3.339 |
| Node | len8f32 | 2.056 | 2.034 | 2.450 | 2.164 | 0.768 |
| Node | len16f32 | 4.966 | 5.034 | 5.955 | 5.355 | 2.565 |
| Node | len32f32 | 8.282 | 7.846 | 11.422 | 9.417 | 3.152 |
| Node | len5f64 | 3.939 | 3.942 | 3.943 | 3.949 | 0.972 |
| Node | len8f64 | 4.297 | 4.277 | 4.261 | 4.271 | 1.437 |
| Node | len16f64 | 6.762 | 6.810 | 7.533 | 7.710 | 3.087 |
| Node | len32f64 | 15.428 | 15.433 | 18.889 | 18.988 | 8.192 |
| Chromium | len5f32 | 11.800 | 11.900 | 12.650 | 43.450 | 4.700 |
| Chromium | len8f32 | 2.150 | 2.200 | 2.600 | 2.250 | 0.800 |
| Chromium | len16f32 | 4.000 | 4.000 | 5.600 | 4.400 | 1.600 |
| Chromium | len32f32 | 7.750 | 8.050 | 11.750 | 9.450 | 3.000 |
| Chromium | len5f64 | 3.600 | 3.600 | 3.600 | 3.600 | 0.950 |
| Chromium | len8f64 | 4.400 | 4.300 | 4.400 | 17.850 | 1.600 |
| Chromium | len16f64 | 6.900 | 6.900 | 11.050 | 10.550 | 3.100 |
| Chromium | len32f64 | 14.900 | 14.750 | 17.850 | 18.100 | 7.650 |
| Firefox | len5f32 | 10.000 | 11.000 | 11.000 | 12.500 | 3.500 |
| Firefox | len8f32 | 2.000 | 2.000 | 2.000 | 3.000 | 0.000 |
| Firefox | len16f32 | 3.500 | 4.000 | 5.000 | 5.500 | 1.000 |
| Firefox | len32f32 | 8.000 | 8.000 | 9.000 | 12.000 | 3.000 |
| Firefox | len5f64 | 4.000 | 3.000 | 4.000 | 4.000 | 1.000 |
| Firefox | len8f64 | 4.000 | 4.500 | 4.500 | 5.000 | 1.500 |
| Firefox | len16f64 | 7.000 | 7.000 | 7.000 | 8.000 | 3.000 |
| Firefox | len32f64 | 14.000 | 14.000 | 15.000 | 17.500 | 8.000 |
| WebKit | len5f32 | 14.000 | 14.000 | 15.000 | 14.000 | 3.000 |
| WebKit | len8f32 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |
| WebKit | len16f32 | 5.000 | 5.000 | 8.000 | 6.000 | 1.000 |
| WebKit | len32f32 | 11.000 | 10.000 | 24.000 | 13.000 | 3.000 |
| WebKit | len5f64 | 3.500 | 4.000 | 3.500 | 4.000 | 1.000 |
| WebKit | len8f64 | 4.000 | 4.000 | 5.000 | 4.000 | 2.000 |
| WebKit | len16f64 | 8.000 | 8.000 | 10.000 | 10.000 | 3.000 |
| WebKit | len32f64 | 17.000 | 17.000 | 40.500 | 21.000 | 8.000 |

### Second run, forward order

| Engine | Function | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | len5f32 | 10.339 | 11.134 | 14.456 | 14.472 | 10.848 | 14.423 | 11.880 | 10.393 |
| Node | len8f32 | 1.912 | 2.216 | 2.830 | 2.811 | 2.014 | 2.829 | 2.197 | 1.898 |
| Node | len16f32 | 3.945 | 5.158 | 5.925 | 5.752 | 4.333 | 4.495 | 4.712 | 3.827 |
| Node | len32f32 | 7.444 | 11.131 | 8.769 | 8.822 | 9.062 | 8.342 | 9.284 | 7.430 |
| Node | len5f64 | 3.293 | 3.296 | 3.305 | 3.311 | 3.291 | 3.307 | 3.345 | 3.298 |
| Node | len8f64 | 5.400 | 5.391 | 5.552 | 5.656 | 5.393 | 5.561 | 5.691 | 5.369 |
| Node | len16f64 | 6.588 | 7.390 | 8.545 | 8.367 | 7.547 | 7.836 | 8.486 | 6.621 |
| Node | len32f64 | 14.164 | 17.139 | 16.255 | 16.117 | 18.093 | 16.578 | 18.968 | 14.210 |
| Chromium | len5f32 | 11.950 | 12.600 | 46.550 | 46.550 | 43.250 | 46.650 | 44.250 | 42.850 |
| Chromium | len8f32 | 2.100 | 2.500 | 3.100 | 3.100 | 2.200 | 3.100 | 2.400 | 2.100 |
| Chromium | len16f32 | 4.150 | 5.200 | 5.900 | 5.900 | 5.200 | 4.700 | 5.550 | 4.150 |
| Chromium | len32f32 | 8.000 | 12.100 | 9.450 | 9.300 | 9.650 | 9.200 | 10.000 | 8.050 |
| Chromium | len5f64 | 3.400 | 3.400 | 3.400 | 3.400 | 3.400 | 3.400 | 3.500 | 3.400 |
| Chromium | len8f64 | 4.400 | 4.400 | 4.650 | 4.600 | 4.450 | 4.650 | 4.850 | 4.550 |
| Chromium | len16f64 | 6.900 | 7.600 | 8.600 | 8.500 | 7.500 | 8.100 | 8.800 | 6.900 |
| Chromium | len32f64 | 15.650 | 18.350 | 17.150 | 17.100 | 24.000 | 17.100 | 24.800 | 15.100 |
| Firefox | len5f32 | 11.000 | 11.000 | 17.000 | 16.000 | 13.500 | 16.000 | 13.000 | 12.000 |
| Firefox | len8f32 | 2.000 | 2.500 | 3.000 | 4.000 | 3.000 | 4.000 | 3.000 | 2.500 |
| Firefox | len16f32 | 4.000 | 5.000 | 6.000 | 6.000 | 6.000 | 5.000 | 6.000 | 5.000 |
| Firefox | len32f32 | 8.000 | 9.000 | 10.000 | 9.000 | 12.500 | 9.500 | 14.000 | 10.000 |
| Firefox | len5f64 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 |
| Firefox | len8f64 | 5.000 | 4.000 | 4.500 | 4.000 | 4.000 | 4.500 | 4.500 | 5.000 |
| Firefox | len16f64 | 7.000 | 7.500 | 8.500 | 8.000 | 8.000 | 8.500 | 9.000 | 7.000 |
| Firefox | len32f64 | 14.500 | 14.000 | 16.000 | 16.000 | 18.000 | 18.000 | 20.000 | 14.000 |
| WebKit | len5f32 | 14.000 | 16.000 | 19.000 | 19.000 | 14.000 | 19.000 | 17.000 | 15.000 |
| WebKit | len8f32 | 3.000 | 3.500 | 5.000 | 5.000 | 3.000 | 5.000 | 4.000 | 3.000 |
| WebKit | len16f32 | 5.000 | 7.000 | 6.000 | 7.000 | 6.000 | 5.000 | 7.000 | 6.000 |
| WebKit | len32f32 | 10.000 | 25.000 | 11.000 | 11.000 | 13.000 | 10.500 | 14.000 | 11.000 |
| WebKit | len5f64 | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 |
| WebKit | len8f64 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 6.000 | 4.500 |
| WebKit | len16f64 | 8.000 | 9.000 | 9.500 | 9.000 | 9.000 | 8.000 | 11.000 | 8.000 |
| WebKit | len32f64 | 16.000 | 40.000 | 17.000 | 17.000 | 21.000 | 17.000 | 26.000 | 16.000 |

| Engine | Function | Slop | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- |
| Node | len5f32 | 10.339 | 10.332 | 11.131 | 10.838 | 3.345 |
| Node | len8f32 | 1.912 | 1.918 | 2.241 | 2.007 | 0.666 |
| Node | len16f32 | 3.945 | 4.092 | 5.162 | 4.436 | 1.499 |
| Node | len32f32 | 7.444 | 7.486 | 11.183 | 9.122 | 2.888 |
| Node | len5f64 | 3.293 | 3.289 | 3.288 | 3.292 | 0.821 |
| Node | len8f64 | 5.400 | 5.393 | 5.429 | 5.392 | 2.812 |
| Node | len16f64 | 6.588 | 6.833 | 7.453 | 7.756 | 2.983 |
| Node | len32f64 | 14.164 | 14.221 | 17.748 | 17.806 | 7.506 |
| Chromium | len5f32 | 11.950 | 11.900 | 12.650 | 43.300 | 4.700 |
| Chromium | len8f32 | 2.100 | 2.100 | 2.500 | 2.150 | 0.800 |
| Chromium | len16f32 | 4.150 | 4.100 | 5.200 | 4.850 | 1.600 |
| Chromium | len32f32 | 8.000 | 8.050 | 12.000 | 9.850 | 3.300 |
| Chromium | len5f64 | 3.400 | 3.400 | 3.400 | 3.400 | 0.900 |
| Chromium | len8f64 | 4.400 | 4.400 | 4.400 | 4.400 | 1.550 |
| Chromium | len16f64 | 6.900 | 6.700 | 7.400 | 7.800 | 3.100 |
| Chromium | len32f64 | 15.650 | 14.850 | 18.100 | 23.900 | 7.800 |
| Firefox | len5f32 | 11.000 | 10.000 | 12.000 | 12.500 | 4.000 |
| Firefox | len8f32 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 |
| Firefox | len16f32 | 4.000 | 5.000 | 5.000 | 6.000 | 2.000 |
| Firefox | len32f32 | 8.000 | 9.000 | 9.000 | 13.000 | 4.000 |
| Firefox | len5f64 | 4.000 | 4.000 | 4.000 | 4.000 | 1.000 |
| Firefox | len8f64 | 5.000 | 4.500 | 4.000 | 4.000 | 2.000 |
| Firefox | len16f64 | 7.000 | 7.000 | 7.000 | 8.000 | 3.000 |
| Firefox | len32f64 | 14.500 | 15.000 | 15.000 | 18.000 | 8.000 |
| WebKit | len5f32 | 14.000 | 14.000 | 16.000 | 16.500 | 4.000 |
| WebKit | len8f32 | 3.000 | 3.000 | 4.000 | 3.000 | 1.000 |
| WebKit | len16f32 | 5.000 | 5.000 | 7.000 | 6.000 | 1.000 |
| WebKit | len32f32 | 10.000 | 11.000 | 24.000 | 14.000 | 3.000 |
| WebKit | len5f64 | 3.500 | 3.000 | 4.000 | 3.000 | 1.000 |
| WebKit | len8f64 | 4.000 | 4.000 | 5.000 | 5.000 | 1.500 |
| WebKit | len16f64 | 8.000 | 8.000 | 9.000 | 10.000 | 3.000 |
| WebKit | len32f64 | 16.000 | 16.500 | 40.500 | 24.500 | 7.000 |

### Second run, reverse order

| Engine | Function | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | len5f32 | 10.244 | 11.036 | 14.356 | 14.365 | 10.756 | 14.367 | 11.781 | 10.299 |
| Node | len8f32 | 1.819 | 2.155 | 2.714 | 2.716 | 1.910 | 2.715 | 2.100 | 1.801 |
| Node | len16f32 | 3.547 | 4.506 | 5.220 | 5.221 | 3.971 | 4.086 | 4.153 | 3.475 |
| Node | len32f32 | 7.443 | 11.054 | 8.749 | 8.699 | 8.995 | 8.276 | 9.130 | 7.342 |
| Node | len5f64 | 3.276 | 3.273 | 3.286 | 3.284 | 3.277 | 3.274 | 3.316 | 3.269 |
| Node | len8f64 | 3.971 | 4.005 | 4.189 | 4.166 | 3.970 | 4.201 | 4.289 | 3.966 |
| Node | len16f64 | 6.411 | 7.133 | 8.065 | 8.048 | 7.293 | 7.662 | 8.203 | 6.380 |
| Node | len32f64 | 14.108 | 16.805 | 16.059 | 15.894 | 17.398 | 15.962 | 18.576 | 14.004 |
| Chromium | len5f32 | 11.800 | 12.650 | 46.400 | 46.350 | 43.200 | 46.500 | 44.100 | 42.650 |
| Chromium | len8f32 | 1.900 | 2.200 | 2.800 | 2.800 | 2.000 | 2.800 | 2.150 | 1.900 |
| Chromium | len16f32 | 3.650 | 4.650 | 5.300 | 5.300 | 5.300 | 4.200 | 5.400 | 3.600 |
| Chromium | len32f32 | 8.600 | 12.750 | 10.050 | 10.150 | 10.300 | 9.550 | 10.450 | 8.600 |
| Chromium | len5f64 | 3.900 | 3.800 | 3.850 | 3.800 | 3.800 | 3.900 | 3.900 | 3.900 |
| Chromium | len8f64 | 4.000 | 4.050 | 16.800 | 16.800 | 16.400 | 16.700 | 16.950 | 16.550 |
| Chromium | len16f64 | 6.500 | 7.200 | 8.050 | 8.100 | 11.600 | 7.650 | 13.400 | 6.400 |
| Chromium | len32f64 | 14.200 | 16.800 | 16.150 | 16.050 | 17.600 | 16.500 | 18.650 | 14.150 |
| Firefox | len5f32 | 11.000 | 11.000 | 16.500 | 16.000 | 13.000 | 16.000 | 14.000 | 12.000 |
| Firefox | len8f32 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 |
| Firefox | len16f32 | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 4.000 |
| Firefox | len32f32 | 7.000 | 8.000 | 9.000 | 9.000 | 11.000 | 8.000 | 12.000 | 8.500 |
| Firefox | len5f64 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 |
| Firefox | len8f64 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 |
| Firefox | len16f64 | 7.000 | 7.000 | 8.000 | 8.000 | 7.000 | 8.000 | 8.000 | 7.000 |
| Firefox | len32f64 | 14.000 | 14.000 | 16.000 | 16.000 | 17.000 | 16.000 | 18.500 | 15.000 |
| WebKit | len5f32 | 14.000 | 16.000 | 19.000 | 19.000 | 17.000 | 19.000 | 16.000 | 13.000 |
| WebKit | len8f32 | 3.000 | 3.000 | 5.000 | 4.500 | 3.000 | 5.000 | 3.000 | 3.000 |
| WebKit | len16f32 | 5.000 | 7.000 | 8.000 | 8.000 | 6.000 | 7.000 | 6.000 | 5.000 |
| WebKit | len32f32 | 10.000 | 23.000 | 17.000 | 17.000 | 13.000 | 13.000 | 14.000 | 10.500 |
| WebKit | len5f64 | 3.000 | 3.500 | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 3.000 |
| WebKit | len8f64 | 5.000 | 5.000 | 6.000 | 6.000 | 5.500 | 6.000 | 7.000 | 5.000 |
| WebKit | len16f64 | 8.000 | 10.000 | 11.000 | 12.000 | 11.000 | 11.000 | 12.000 | 8.000 |
| WebKit | len32f64 | 17.000 | 40.000 | 20.000 | 20.000 | 25.000 | 21.500 | 27.000 | 16.000 |

| Engine | Function | Slop | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- |
| Node | len5f32 | 10.244 | 10.270 | 11.048 | 10.755 | 3.248 |
| Node | len8f32 | 1.819 | 1.819 | 2.152 | 1.908 | 0.635 |
| Node | len16f32 | 3.547 | 3.534 | 4.510 | 3.974 | 1.304 |
| Node | len32f32 | 7.443 | 7.408 | 11.029 | 9.103 | 2.957 |
| Node | len5f64 | 3.276 | 3.269 | 3.271 | 3.281 | 0.813 |
| Node | len8f64 | 3.971 | 3.967 | 3.981 | 3.962 | 1.422 |
| Node | len16f64 | 6.411 | 6.478 | 7.185 | 7.282 | 2.868 |
| Node | len32f64 | 14.108 | 14.157 | 16.939 | 17.365 | 7.479 |
| Chromium | len5f32 | 11.800 | 11.800 | 12.600 | 43.200 | 4.650 |
| Chromium | len8f32 | 1.900 | 1.900 | 2.200 | 2.000 | 0.750 |
| Chromium | len16f32 | 3.650 | 3.700 | 4.600 | 5.300 | 1.450 |
| Chromium | len32f32 | 8.600 | 8.600 | 12.950 | 10.400 | 3.300 |
| Chromium | len5f64 | 3.900 | 3.800 | 3.900 | 3.900 | 1.000 |
| Chromium | len8f64 | 4.000 | 4.000 | 4.000 | 16.400 | 1.450 |
| Chromium | len16f64 | 6.500 | 6.400 | 7.150 | 11.550 | 2.900 |
| Chromium | len32f64 | 14.200 | 14.150 | 17.750 | 18.150 | 7.600 |
| Firefox | len5f32 | 11.000 | 11.000 | 11.000 | 12.000 | 4.000 |
| Firefox | len8f32 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |
| Firefox | len16f32 | 4.000 | 4.000 | 4.000 | 4.500 | 1.000 |
| Firefox | len32f32 | 7.000 | 8.000 | 8.000 | 11.000 | 3.000 |
| Firefox | len5f64 | 3.000 | 3.000 | 3.000 | 3.500 | 1.000 |
| Firefox | len8f64 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 |
| Firefox | len16f64 | 7.000 | 7.000 | 6.000 | 8.000 | 3.000 |
| Firefox | len32f64 | 14.000 | 15.000 | 14.500 | 18.000 | 7.000 |
| WebKit | len5f32 | 14.000 | 14.000 | 16.000 | 14.000 | 4.000 |
| WebKit | len8f32 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |
| WebKit | len16f32 | 5.000 | 5.000 | 7.000 | 6.000 | 1.000 |
| WebKit | len32f32 | 10.000 | 10.000 | 24.000 | 12.500 | 2.500 |
| WebKit | len5f64 | 3.000 | 4.000 | 3.500 | 3.000 | 1.000 |
| WebKit | len8f64 | 5.000 | 5.000 | 5.000 | 4.500 | 2.000 |
| WebKit | len16f64 | 8.000 | 8.000 | 10.000 | 10.000 | 3.000 |
| WebKit | len32f64 | 17.000 | 17.000 | 40.000 | 21.000 | 8.000 |

## Excluded len5f32 timings at 96 passes

Medians in milliseconds. Zero counts exclude the copy-only timer.

| Run | Order | Engine | Zero samples | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| first | forward | Node | None | 1.312 | 1.406 | 1.833 | 1.834 | 1.370 | 1.835 | 1.504 | 1.313 | 1.307 | 1.408 | 1.370 | 0.407 |
| first | forward | Chromium | None | 1.600 | 1.700 | 6.500 | 6.400 | 6.050 | 6.500 | 6.150 | 5.900 | 1.700 | 1.700 | 6.000 | 0.700 |
| first | forward | Firefox | None | 2.000 | 2.000 | 4.000 | 4.000 | 4.500 | 3.500 | 3.500 | 2.500 | 2.000 | 3.500 | 3.000 | 1.000 |
| first | forward | WebKit | None | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |
| first | reverse | WebKit | None | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |
| first | reverse | Firefox | None | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 0.000 |
| first | reverse | Chromium | None | 1.400 | 1.550 | 2.000 | 2.000 | 1.400 | 2.000 | 1.650 | 1.500 | 1.400 | 1.500 | 1.500 | 0.450 |
| first | reverse | Node | None | 1.373 | 1.480 | 1.915 | 1.930 | 1.442 | 1.914 | 1.573 | 1.380 | 1.374 | 1.477 | 1.440 | 0.461 |
| second | forward | Node | None | 1.301 | 1.424 | 1.882 | 1.879 | 1.401 | 1.878 | 1.490 | 1.299 | 1.308 | 1.443 | 1.404 | 0.417 |
| second | forward | Chromium | None | 1.700 | 1.750 | 6.650 | 6.500 | 6.100 | 6.750 | 6.250 | 6.100 | 1.650 | 1.800 | 5.900 | 0.600 |
| second | forward | Firefox | None | 2.500 | 3.500 | 5.500 | 4.500 | 4.000 | 5.000 | 4.500 | 5.000 | 3.500 | 5.000 | 4.000 | 1.000 |
| second | forward | WebKit | None | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |
| second | reverse | WebKit | None | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |
| second | reverse | Firefox | C copy (1), Copy (1), AssemblyScript (3) | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 0.500 |
| second | reverse | Chromium | None | 1.300 | 1.400 | 1.800 | 1.800 | 1.400 | 1.800 | 1.500 | 1.300 | 1.300 | 1.400 | 1.400 | 0.400 |
| second | reverse | Node | None | 1.272 | 1.370 | 1.787 | 1.788 | 1.335 | 1.788 | 1.463 | 1.278 | 1.275 | 1.372 | 1.335 | 0.399 |
