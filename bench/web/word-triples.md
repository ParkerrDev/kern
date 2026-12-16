# Reading four rows of three signed words

Metal Lang now uses overlapping SIMD loads for named batch filters with three signed 32-bit inputs. The change cut time in all four revised filters on Node and Chromium. Against [b6633f2](median-pairs.md), the geometric mean time fell 24.3% on Node and 20.6% on Chromium. It rose 2.4% on Firefox and fell 29.3% on WebKit. Both of the latter engines had large differences between identical programs. Only the Firefox tie on `choose` was consistent there under the rule below.

Metal Lang led the original peers in eight of the 16 revised cases. The other eight were uncertain. With two more C implementations, Metal Lang led on Node for `ascending` and `choose`, tied on Firefox for `ascending` and **lost on Chromium for `intensity`**. The other twelve were uncertain. The comparison covers this host, input distribution and set of programs.

## Reading a column

Take four consecutive rows of three words each. The first load at byte 0 reads `a0 b0 c0 a1` and the second at byte 24 reads `a2 b2 c2 a3`. One shuffle selects the first and last word of each load. Offsetting both addresses by four bytes gives column b and another four gives c. All three columns together require six vector loads and three shuffles. This reads some bytes twice but avoids inserting nine individual lanes.

The [compiler](../../src/wasm_simd.s) only emits these loads for live arguments. It still checks the full extent before any store and passes up to three leftover rows to the scalar function. The last load ends at byte 48, exactly at the end of the group. The [Lean proof](../../proofs/WasmChunks.lean) covers every shuffle byte and read bound. The [boundary tests](../../tests/wasm.mjs) check 546,160 results with rotated inputs and proof-only parameters, all remaining input words and the trap before a write when the requested count exceeds capacity.

## Alternatives and costs

The [probe generator](triple_probes.py) requires a byte-exact WAT round trip of the previous library. It replaces only the reads for the four revised filters. Original, Copy and Reset use the same bytes. Reset measures the copy alone.

- Transpose shares three consecutive loads across all columns and uses five shuffles. It added 204 bytes to the module. It did well on Node, but 11 of its 16 WebKit medians equaled Original.
- Split shares the first two columns and reads the third separately. It used five loads and five shuffles and added 220 bytes.
- Overlap lowered all 16 medians on Node, Chromium and WebKit in the probes. Firefox had six lower medians, five equal and five higher. The compiled library must match Overlap byte for byte. It grew by 36 bytes to 2,728. The other 26 SDK modules stayed byte-identical.

In the [optimized Node listings](history/word-triples/code.json), the old `middle` loop used nine `vpinsrd` instructions for four rows. The new loop reads with six `vmovdqu` and combines them with three `vshufps` per group. V8 generated four copies of the new iteration. The complete function grew from 836 to 1,100 machine code bytes.

For `intensity` the expanded Chromium runs took 5.00 to 5.20 ms for Metal Lang and 4.20 to 4.40 ms for C overlap. Both use the same shuffle masks. In the optimized Node listings Clang's version interleaves loads and arithmetic and uses repeated vector constants. Metal Lang gathers the columns first and splats scalar constants. The listings do not tell us which instructions Chromium ran or explain the time gap on their own.

## Comparison protocol

The [full runs](triple_build.py) include the same six peer binaries as the [median study](median-pairs.md), covering C, C++, Rust, Zig and AssemblyScript. C and C++ produced identical bytes. The expanded runs add [C transpose and C overlap](triple_rows.c) using the arithmetic and scalar tails of the original [C SIMD implementation](filters.c). C receives a valid pointer and count. Metal Lang keeps its extent check. This experiment measures calls over existing memory, excluding compilation, instantiation, memory growth, SDK calls and workers.

The [driver](pair_runs.py) uses the [same harness](filters.js), seed, signed extremes and guard words for every program. Each entry runs twice for warmup, occupies each timed position once and precedes each other entry once per schedule. The reverse order also reverses module creation, filters and engines. Each comparison ran twice in both orders. The records retain all 24,320 timings across 2,432 rounds, including resets and the four unchanged filters. No reset time was subtracted.

Every run recorded CPU pressure and an increase in a throttle counter. The full runs also recorded I/O pressure. Times include the input copy. Differences between identical binaries limit how much weight to give small gaps.

## Reproduce

Check the saved records without running a benchmark.

```sh
(cd bench/web/history/word-triples && sha256sum -c SHA256SUMS)
python3 bench/web/test_triple_runs.py
python3 bench/web/triple_report.py
python3 bench/web/report.py
```

For a rebuild use [c4d505b](https://github.com/ParkerrDev/metal-lang/tree/c4d505b), the [recorded toolchain](history/word-triples/builds.json), the Rust wasm32-unknown-unknown target and the [browser setup](README.md). Use a clean checkout and a disk-backed `TMPDIR`. The build saves Wasm, WAT, compiler assembly where available and optimized Node code under `compiled` and `variants`.

```sh
out=build/web-bench/word-triples
mkdir -p "$out/src-b6633f2"
git archive b6633f27ed68ea9f02888782390054474a7f3400 Makefile src native | tar -xf - -C "$out/src-b6633f2"
make -j1 -C "$out/src-b6633f2" slop
cp "$out/src-b6633f2/slop" "$out/b6633f2"
make -j1 slop wasm-proofs
python3 tools/web_sdk.py --check
python3 bench/web/triple_probes.py
python3 bench/web/triple_build.py
python3 bench/web/triple_report.py --rebuilt
```

With GNU Binutils 2.47 and `objcopy --strip-debug`, b6633f2 hashed to `1f93d0622a25cb0877a9e10b3a580c109facf4aba03aa32ab9a3196ed6d1057a`. The timed compiler used b6633f2 and this change to `src/wasm_simd.s`. It hashed to `0fc8494c3f18245851124b5eb8f4f9882c9a7d477e661bda6bfb6e99b3d8acda`. The combined build on 1e39d92 hashed to `50c02d814edf92c7799a47e1162edcab06865472b9284112d44cdddd7c5419c1` and reproduced the recorded modules and Node listings. Metal Lang help text hashed to `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a`. The SDK SHA-256 was `83e1572d04de2536bbee971cef251e24e96140e011114b8b1a8e7a2816cfc459`.

To collect new timings, choose an available CPU and leave another available for monitoring. Use fresh trial folders. The monitor refuses to overwrite a previous capture. Keep the process traces private.

```sh
cpu=26
python3 bench/web/triple_probes.py --cpu "$cpu"
python3 bench/web/triple_build.py --cpu "$cpu"
trial=$(mktemp -d "$out/replay.XXXXXXXX")
for tag in probes again first second matched repeat; do
  cp "$out/$tag/runs.json" "$trial/$tag.json"
done
cp "$out/compiled/builds.json" "$out/compiled/code.json" "$trial/"
(cd "$trial" && sha256sum builds.json code.json probes.json again.json first.json second.json matched.json repeat.json >SHA256SUMS)
python3 bench/web/triple_report.py --input "$trial" --rebuilt
```

<!-- word-triples results -->

## Four revised filters

The first two results per row use the full runs. The third includes both extra C programs in the expanded runs. A lead or loss requires the same direction in all four schedules, with each gap larger than the greater absolute difference between the identical binaries (Slop and Copy, C and C++). A tie requires equality in all four. Other outcomes are uncertain. This rule describes the sample and gives no confidence interval.

Percentages give the change in time from b6633f2 in each full run, forward (F) and reverse (R). Negative numbers mean less time.

| Filter | Engine | vs b6633f2 | vs original peers | vs expanded peers | 1 F | 1 R | 2 F | 2 R |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| middle | Node | lead | lead | uncertain | -30.0% | -30.9% | -28.7% | -30.6% |
| middle | Chromium | lead | lead | uncertain | -25.6% | -25.0% | -23.7% | -22.7% |
| middle | Firefox | uncertain | uncertain | uncertain | +0.0% | +33.3% | -12.5% | +0.0% |
| middle | WebKit | uncertain | uncertain | uncertain | -40.0% | -28.6% | -33.3% | -28.6% |
| ascending | Node | lead | lead | lead | -24.3% | -28.2% | -25.9% | -25.5% |
| ascending | Chromium | lead | lead | uncertain | -24.4% | -24.7% | -25.3% | -24.1% |
| ascending | Firefox | uncertain | uncertain | tie | -11.1% | +14.3% | +0.0% | -11.1% |
| ascending | WebKit | uncertain | uncertain | uncertain | -33.3% | -35.7% | -25.0% | -16.7% |
| choose | Node | lead | lead | lead | -31.3% | -31.0% | -30.8% | -31.2% |
| choose | Chromium | lead | lead | uncertain | -27.3% | -25.0% | -25.7% | -24.7% |
| choose | Firefox | tie | uncertain | uncertain | +0.0% | +0.0% | +0.0% | +0.0% |
| choose | WebKit | uncertain | uncertain | uncertain | -12.5% | -33.3% | -25.0% | -33.3% |
| intensity | Node | lead | lead | uncertain | -7.7% | -7.4% | -8.7% | -8.5% |
| intensity | Chromium | lead | lead | loss | -5.5% | -5.4% | -7.3% | -7.4% |
| intensity | Firefox | uncertain | uncertain | uncertain | +0.0% | +0.0% | +25.0% | +11.1% |
| intensity | WebKit | uncertain | uncertain | uncertain | -33.3% | -28.6% | -33.3% | -23.1% |

Each change below uses the geometric mean of 16 time ratios to b6633f2 across the four revised filters in the full runs. Copy runs the same bytes as Slop. Reset only copies the inputs.

| Engine | Slop | Copy | Reset |
| --- | --- | --- | --- |
| Node | -24.3% | -24.2% | -61.5% |
| Chromium | -20.6% | -20.8% | -59.9% |
| Firefox | +2.4% | +2.4% | -52.0% |
| WebKit | -29.3% | -24.0% | -66.0% |

## All eight filters

Each cell shows the comparison with b6633f2 followed by the comparison with the fastest original peer in each schedule. Four unchanged maps provide a check on variation.

| Filter | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- |
| clip | uncertain / lead | uncertain / lead | uncertain / uncertain | uncertain / uncertain |
| lower | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain |
| middle | lead / lead | lead / lead | uncertain / uncertain | uncertain / uncertain |
| ascending | lead / lead | lead / lead | uncertain / uncertain | uncertain / uncertain |
| choose | lead / lead | lead / lead | tie / uncertain | uncertain / uncertain |
| intensity | lead / lead | lead / lead | uncertain / uncertain | uncertain / uncertain |
| median64 | uncertain / lead | uncertain / lead | uncertain / lead | uncertain / uncertain |
| choose64 | uncertain / uncertain | uncertain / lead | uncertain / uncertain | uncertain / uncertain |

## Probe selection

Each row uses 16 median time ratios to Original across four filters, two runs and both orders. The change is the geometric mean of those ratios minus one. Counts compare individual medians directly, without applying the rule for the compiled comparisons. Copy duplicates Original.

| Engine | Probe | Change | Lower | Equal | Higher |
| --- | --- | --- | --- | --- | --- |
| Node | Transpose | -24.0% | 16 | 0 | 0 |
| Node | Overlap | -23.4% | 16 | 0 | 0 |
| Node | Split | -20.2% | 16 | 0 | 0 |
| Node | Copy | +0.8% | 5 | 0 | 11 |
| Chromium | Transpose | -20.2% | 16 | 0 | 0 |
| Chromium | Overlap | -21.1% | 16 | 0 | 0 |
| Chromium | Split | -19.3% | 15 | 1 | 0 |
| Chromium | Copy | +0.2% | 5 | 2 | 9 |
| Firefox | Transpose | +0.2% | 6 | 7 | 3 |
| Firefox | Overlap | -2.4% | 6 | 5 | 5 |
| Firefox | Split | -1.7% | 5 | 3 | 8 |
| Firefox | Copy | -4.6% | 6 | 7 | 3 |
| WebKit | Transpose | +0.5% | 2 | 11 | 3 |
| WebKit | Overlap | -26.3% | 16 | 0 | 0 |
| WebKit | Split | -2.1% | 5 | 9 | 2 |
| WebKit | Copy | -5.3% | 7 | 9 | 0 |

## Optimized Node code

The last four columns cover the whole optimized middle function, including unrolled copies and tails. They exclude separate callees. C and C++ were identical. The extra C programs export four functions. Other module sizes include all eight filters.

| Build | Wasm bytes | Code bytes | vpinsrd | vshufps | vpshufb |
| --- | --- | --- | --- | --- | --- |
| Slop | 2728 | 1100 | 0 | 12 | 0 |
| Original | 2692 | 836 | 9 | 0 | 0 |
| C | 1567 | 428 | 0 | 0 | 0 |
| C SIMD | 3229 | 740 | 9 | 0 | 0 |
| Rust | 3731 | 992 | 9 | 0 | 0 |
| Zig | 1653 | 396 | 0 | 0 | 0 |
| AssemblyScript | 819 | 420 | 0 | 0 | 0 |
| C transpose | 1932 | 940 | 0 | 20 | 0 |
| C overlap | 1842 | 932 | 0 | 9 | 0 |
| Split | 2912 | 1164 | 0 | 16 | 0 |
| Transpose | 2896 | 1100 | 0 | 20 | 0 |

## Medians in milliseconds

Each cell covers 32 copies and calls over 131,075 rows. Reset only copies. Original is b6633f2. Copy duplicates Original for probes and Slop in the compiled runs. The driver checks the result and the complete suffix after each block.

<details><summary>Full run 1</summary>

### middle

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 2.9067 | 4.1519 | 8.5621 | 8.7299 | 4.2082 | 6.2257 | 7.7732 | 8.4876 | 2.9754 | 1.722 |
| Node | reverse | 2.7535 | 3.9831 | 8.4327 | 8.4354 | 4.0173 | 6.0517 | 7.5625 | 8.3486 | 2.7369 | 1.607 |
| Chromium | forward | 2.9 | 3.9 | 8.7 | 8.65 | 4.1 | 6.25 | 7.8 | 8.5 | 2.9 | 1.7 |
| Chromium | reverse | 3.0 | 4.0 | 8.75 | 8.8 | 4.2 | 6.4 | 7.9 | 8.7 | 2.95 | 1.75 |
| Firefox | forward | 4.0 | 4.0 | 9.0 | 8.0 | 5.0 | 5.5 | 8.0 | 8.0 | 4.0 | 2.0 |
| Firefox | reverse | 4.0 | 3.0 | 8.5 | 8.0 | 4.0 | 5.5 | 8.0 | 8.0 | 4.0 | 2.0 |
| WebKit | forward | 3.0 | 5.0 | 9.0 | 9.0 | 5.0 | 8.0 | 7.5 | 9.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 7.0 | 9.0 | 9.0 | 5.0 | 8.0 | 8.0 | 9.0 | 4.0 | 2.0 |

### ascending

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 3.0487 | 4.0275 | 5.5993 | 5.6773 | 4.0618 | 6.6687 | 5.6713 | 7.8036 | 3.0779 | 1.6321 |
| Node | reverse | 3.3202 | 4.624 | 6.1001 | 6.1344 | 4.4179 | 7.2183 | 6.1779 | 8.501 | 3.3265 | 1.8136 |
| Chromium | forward | 3.1 | 4.1 | 6.0 | 6.1 | 4.2 | 6.7 | 6.15 | 7.8 | 3.1 | 1.8 |
| Chromium | reverse | 3.2 | 4.25 | 6.4 | 6.35 | 4.35 | 6.9 | 6.45 | 8.05 | 3.2 | 1.8 |
| Firefox | forward | 4.0 | 4.5 | 6.0 | 6.0 | 5.0 | 6.0 | 6.0 | 8.0 | 4.0 | 2.0 |
| Firefox | reverse | 4.0 | 3.5 | 6.0 | 6.0 | 4.0 | 6.5 | 6.0 | 8.0 | 4.0 | 1.5 |
| WebKit | forward | 3.0 | 4.5 | 6.0 | 6.0 | 5.0 | 8.0 | 6.0 | 7.0 | 5.0 | 2.0 |
| WebKit | reverse | 4.5 | 7.0 | 6.0 | 6.0 | 5.0 | 8.0 | 6.0 | 7.0 | 3.5 | 2.0 |

### choose

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 2.7711 | 4.0331 | 4.5748 | 4.6263 | 4.0724 | 5.8257 | 4.7731 | 5.2039 | 2.7691 | 1.6368 |
| Node | reverse | 2.9644 | 4.2976 | 4.9712 | 4.9311 | 4.332 | 6.1548 | 5.1845 | 5.5241 | 2.9608 | 1.8749 |
| Chromium | forward | 2.8 | 3.85 | 4.85 | 4.7 | 4.1 | 5.95 | 5.0 | 5.3 | 2.8 | 1.7 |
| Chromium | reverse | 3.0 | 4.0 | 4.95 | 5.0 | 4.25 | 6.1 | 5.2 | 5.3 | 3.0 | 1.8 |
| Firefox | forward | 4.0 | 4.0 | 5.0 | 6.0 | 4.0 | 5.5 | 6.0 | 5.5 | 4.0 | 2.0 |
| Firefox | reverse | 4.0 | 4.0 | 5.0 | 6.0 | 4.0 | 6.0 | 6.0 | 5.0 | 4.0 | 2.0 |
| WebKit | forward | 3.5 | 4.0 | 5.0 | 5.0 | 5.0 | 7.5 | 5.0 | 6.0 | 4.5 | 2.0 |
| WebKit | reverse | 4.0 | 6.0 | 5.0 | 5.0 | 4.5 | 7.0 | 5.0 | 6.0 | 4.0 | 2.0 |

### intensity

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 5.082 | 5.5038 | 11.3329 | 11.3811 | 5.507 | 9.1938 | 19.3306 | 14.6444 | 5.131 | 1.7098 |
| Node | reverse | 5.124 | 5.5354 | 11.4381 | 11.4468 | 5.4704 | 9.3268 | 19.4826 | 14.3536 | 5.0797 | 1.676 |
| Chromium | forward | 5.2 | 5.5 | 9.4 | 9.45 | 5.5 | 9.5 | 18.7 | 14.45 | 5.2 | 1.8 |
| Chromium | reverse | 5.3 | 5.6 | 9.5 | 9.5 | 5.6 | 9.45 | 18.9 | 14.85 | 5.25 | 1.7 |
| Firefox | forward | 5.0 | 5.0 | 10.0 | 10.0 | 5.0 | 7.0 | 19.0 | 16.0 | 5.0 | 2.0 |
| Firefox | reverse | 5.0 | 5.0 | 9.0 | 10.0 | 5.0 | 7.5 | 19.0 | 16.0 | 5.0 | 2.0 |
| WebKit | forward | 4.0 | 6.0 | 9.0 | 9.0 | 6.0 | 9.0 | 31.0 | 15.0 | 6.0 | 2.0 |
| WebKit | reverse | 5.0 | 7.0 | 9.0 | 9.0 | 6.0 | 8.5 | 30.0 | 14.5 | 4.0 | 2.0 |

</details>

<details><summary>Full run 2</summary>

### middle

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 2.9384 | 4.1216 | 8.6014 | 8.5764 | 4.195 | 6.2701 | 7.8026 | 8.5563 | 2.88 | 1.7053 |
| Node | reverse | 2.8794 | 4.1518 | 8.4011 | 8.4405 | 4.1495 | 6.1901 | 7.595 | 8.4424 | 2.908 | 1.7009 |
| Chromium | forward | 2.9 | 3.8 | 8.6 | 8.6 | 4.2 | 6.2 | 7.7 | 8.5 | 2.9 | 1.75 |
| Chromium | reverse | 2.9 | 3.75 | 8.35 | 8.25 | 4.05 | 6.0 | 7.45 | 8.2 | 2.85 | 1.7 |
| Firefox | forward | 3.5 | 4.0 | 8.0 | 8.5 | 4.0 | 5.0 | 8.0 | 8.0 | 4.0 | 2.0 |
| Firefox | reverse | 4.0 | 4.0 | 9.0 | 8.5 | 4.0 | 5.0 | 8.0 | 9.0 | 4.0 | 2.0 |
| WebKit | forward | 3.0 | 4.5 | 9.0 | 9.0 | 5.0 | 7.5 | 7.0 | 8.0 | 4.5 | 2.0 |
| WebKit | reverse | 5.0 | 7.0 | 9.0 | 9.5 | 5.0 | 8.0 | 8.0 | 9.0 | 4.0 | 2.0 |

### ascending

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 3.1485 | 4.247 | 5.814 | 5.8134 | 4.1577 | 6.8219 | 5.7915 | 8.0358 | 3.1568 | 1.7299 |
| Node | reverse | 2.9732 | 3.9898 | 5.4222 | 5.4824 | 3.9484 | 6.4821 | 5.4771 | 7.5486 | 2.9876 | 1.6922 |
| Chromium | forward | 3.1 | 4.15 | 6.0 | 6.0 | 4.2 | 6.7 | 6.3 | 7.9 | 3.1 | 1.7 |
| Chromium | reverse | 3.15 | 4.15 | 5.9 | 6.0 | 4.25 | 6.7 | 6.1 | 7.8 | 3.1 | 1.7 |
| Firefox | forward | 4.0 | 4.0 | 6.0 | 6.0 | 4.0 | 6.0 | 6.0 | 8.0 | 4.0 | 2.0 |
| Firefox | reverse | 4.0 | 4.5 | 6.5 | 6.0 | 4.0 | 6.0 | 6.0 | 8.0 | 4.0 | 2.0 |
| WebKit | forward | 3.0 | 4.0 | 6.0 | 6.0 | 4.0 | 8.0 | 6.0 | 7.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 6.0 | 6.0 | 6.0 | 4.0 | 7.0 | 6.0 | 7.0 | 3.0 | 2.0 |

### choose

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 2.8372 | 4.1015 | 4.6983 | 4.7026 | 4.0976 | 5.9107 | 4.8763 | 5.251 | 2.8426 | 1.7413 |
| Node | reverse | 2.7412 | 3.9829 | 4.4805 | 4.5091 | 3.9597 | 5.7089 | 4.7064 | 5.0679 | 2.7438 | 1.7041 |
| Chromium | forward | 2.75 | 3.7 | 4.6 | 4.6 | 4.0 | 5.7 | 4.9 | 5.1 | 2.8 | 1.75 |
| Chromium | reverse | 2.9 | 3.85 | 4.8 | 4.8 | 4.1 | 5.9 | 5.0 | 5.3 | 2.9 | 1.7 |
| Firefox | forward | 4.0 | 4.0 | 5.0 | 5.0 | 5.0 | 5.0 | 6.0 | 5.0 | 3.5 | 2.0 |
| Firefox | reverse | 4.0 | 4.0 | 5.0 | 5.0 | 4.0 | 6.0 | 6.0 | 5.5 | 4.0 | 2.0 |
| WebKit | forward | 3.0 | 4.0 | 5.0 | 5.0 | 5.0 | 7.0 | 5.0 | 6.0 | 4.0 | 2.0 |
| WebKit | reverse | 4.0 | 6.0 | 4.5 | 5.0 | 4.0 | 7.0 | 5.0 | 6.0 | 3.0 | 1.5 |

### intensity

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 5.1053 | 5.5895 | 11.4227 | 11.3916 | 5.4638 | 9.2936 | 19.453 | 14.347 | 5.1086 | 1.7217 |
| Node | reverse | 4.9615 | 5.4195 | 10.9649 | 11.0533 | 5.3375 | 8.9856 | 18.7917 | 13.9955 | 4.9579 | 1.7355 |
| Chromium | forward | 5.1 | 5.5 | 9.15 | 9.25 | 5.45 | 9.05 | 18.15 | 14.35 | 5.1 | 1.6 |
| Chromium | reverse | 5.0 | 5.4 | 8.9 | 8.9 | 5.3 | 8.85 | 17.85 | 13.75 | 5.0 | 1.65 |
| Firefox | forward | 5.0 | 4.0 | 9.0 | 9.0 | 4.0 | 7.0 | 18.5 | 16.0 | 5.0 | 2.0 |
| Firefox | reverse | 5.0 | 4.5 | 10.0 | 9.0 | 5.0 | 7.0 | 19.0 | 16.0 | 5.0 | 2.0 |
| WebKit | forward | 4.0 | 6.0 | 9.0 | 9.0 | 6.0 | 8.0 | 30.0 | 14.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 6.5 | 9.0 | 8.0 | 5.0 | 8.0 | 29.0 | 14.0 | 4.0 | 1.0 |

</details>

<details><summary>Expanded peers 1</summary>

### middle

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 2.9601 | 4.2625 | 8.8543 | 8.8554 | 4.2775 | 6.3664 | 7.9628 | 8.6341 | 3.133 | 3.4815 | 3.0191 | 1.7629 |
| Node | reverse | 2.8023 | 3.9641 | 8.234 | 8.2519 | 3.9835 | 5.9355 | 7.446 | 8.0954 | 2.8935 | 3.3186 | 2.7973 | 1.6186 |
| Chromium | forward | 3.0 | 3.9 | 8.7 | 8.6 | 4.1 | 6.2 | 7.8 | 8.5 | 3.1 | 3.35 | 2.9 | 1.7 |
| Chromium | reverse | 2.8 | 3.7 | 8.3 | 8.2 | 4.0 | 5.95 | 7.4 | 8.1 | 2.9 | 3.25 | 2.8 | 1.6 |
| Firefox | forward | 4.0 | 4.0 | 10.0 | 10.0 | 5.0 | 6.0 | 12.5 | 13.0 | 6.5 | 6.5 | 4.5 | 2.0 |
| Firefox | reverse | 4.0 | 4.0 | 9.0 | 9.0 | 4.0 | 5.0 | 8.0 | 8.0 | 4.0 | 5.0 | 4.0 | 2.0 |
| WebKit | forward | 3.0 | 5.0 | 9.0 | 9.0 | 5.0 | 8.0 | 8.0 | 9.0 | 5.0 | 5.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 6.0 | 12.0 | 12.0 | 5.0 | 8.0 | 8.0 | 9.0 | 4.0 | 4.0 | 4.0 | 2.0 |

### ascending

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 3.1712 | 4.2044 | 5.8415 | 5.8469 | 4.2024 | 6.9022 | 5.8447 | 8.0661 | 3.3736 | 3.786 | 3.1733 | 1.7236 |
| Node | reverse | 3.0962 | 4.1128 | 5.7123 | 5.6806 | 4.1305 | 6.7437 | 5.7309 | 7.9102 | 3.282 | 3.6837 | 3.0906 | 1.6377 |
| Chromium | forward | 3.1 | 4.1 | 5.85 | 5.9 | 4.2 | 6.7 | 6.15 | 7.85 | 3.2 | 3.4 | 3.1 | 1.7 |
| Chromium | reverse | 3.1 | 4.2 | 5.95 | 5.9 | 4.2 | 6.7 | 6.1 | 7.85 | 3.2 | 3.5 | 3.1 | 1.7 |
| Firefox | forward | 4.0 | 5.0 | 6.0 | 6.0 | 4.0 | 6.0 | 6.0 | 8.0 | 5.0 | 5.0 | 4.0 | 2.0 |
| Firefox | reverse | 4.0 | 4.0 | 6.0 | 6.5 | 4.0 | 6.0 | 6.0 | 8.0 | 4.0 | 4.0 | 4.0 | 2.0 |
| WebKit | forward | 3.0 | 5.0 | 6.0 | 6.0 | 5.0 | 8.0 | 6.0 | 7.0 | 5.0 | 5.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 7.0 | 9.0 | 9.0 | 5.0 | 8.0 | 6.0 | 8.0 | 5.0 | 4.0 | 4.0 | 2.0 |

### choose

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 2.8575 | 4.1494 | 4.7185 | 4.6765 | 4.0928 | 5.9232 | 4.929 | 5.3111 | 2.9657 | 3.3013 | 2.8398 | 1.716 |
| Node | reverse | 2.8233 | 4.1186 | 4.732 | 4.6791 | 4.1439 | 5.9186 | 4.9163 | 5.2784 | 2.9939 | 3.3156 | 2.8518 | 1.7112 |
| Chromium | forward | 2.8 | 3.85 | 4.8 | 4.8 | 4.1 | 5.9 | 5.0 | 5.25 | 3.0 | 3.3 | 2.9 | 1.6 |
| Chromium | reverse | 2.95 | 3.9 | 4.8 | 4.8 | 4.15 | 5.9 | 5.05 | 5.3 | 2.95 | 3.3 | 2.8 | 1.65 |
| Firefox | forward | 3.0 | 4.0 | 5.5 | 5.0 | 4.0 | 5.0 | 6.0 | 5.0 | 4.0 | 4.0 | 4.0 | 1.5 |
| Firefox | reverse | 4.0 | 4.0 | 5.5 | 5.5 | 4.0 | 5.5 | 6.0 | 5.0 | 4.0 | 4.0 | 4.0 | 1.0 |
| WebKit | forward | 4.0 | 4.0 | 5.0 | 5.0 | 4.0 | 7.0 | 4.5 | 6.0 | 4.0 | 5.0 | 4.0 | 2.0 |
| WebKit | reverse | 5.0 | 7.0 | 8.0 | 8.0 | 5.0 | 8.0 | 5.0 | 6.0 | 4.5 | 4.0 | 4.0 | 2.0 |

### intensity

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 5.1361 | 5.5363 | 11.4092 | 11.4126 | 5.4693 | 9.3143 | 19.4485 | 14.7131 | 5.1626 | 5.1108 | 5.1417 | 1.681 |
| Node | reverse | 5.0427 | 5.4353 | 11.023 | 11.232 | 5.4075 | 9.0053 | 18.7066 | 14.5077 | 5.088 | 4.9675 | 5.012 | 1.6555 |
| Chromium | forward | 5.1 | 5.5 | 9.3 | 9.3 | 5.5 | 9.4 | 18.6 | 14.4 | 4.4 | 4.2 | 5.1 | 1.7 |
| Chromium | reverse | 5.2 | 5.65 | 9.35 | 9.4 | 5.65 | 9.4 | 18.9 | 14.4 | 4.5 | 4.4 | 5.2 | 1.7 |
| Firefox | forward | 5.0 | 4.0 | 9.0 | 9.0 | 4.0 | 7.0 | 18.0 | 15.0 | 5.0 | 4.0 | 5.0 | 2.0 |
| Firefox | reverse | 5.0 | 6.0 | 10.0 | 10.0 | 5.0 | 8.0 | 20.0 | 17.0 | 6.0 | 5.0 | 5.0 | 2.0 |
| WebKit | forward | 4.0 | 6.0 | 9.0 | 9.0 | 6.0 | 9.0 | 30.0 | 14.0 | 6.0 | 5.5 | 5.0 | 2.0 |
| WebKit | reverse | 6.0 | 7.0 | 11.0 | 11.0 | 6.0 | 9.0 | 32.0 | 15.0 | 7.0 | 5.0 | 5.0 | 2.0 |

</details>

<details><summary>Expanded peers 2</summary>

### middle

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 3.0342 | 4.3078 | 8.8848 | 8.8208 | 4.2681 | 6.3738 | 8.069 | 8.7493 | 3.1284 | 3.5703 | 3.1445 | 1.7112 |
| Node | reverse | 2.8659 | 4.0875 | 8.5341 | 8.495 | 4.0745 | 6.1338 | 7.59 | 8.3002 | 2.9299 | 3.3897 | 2.8481 | 1.6793 |
| Chromium | forward | 2.9 | 3.9 | 8.6 | 8.7 | 4.2 | 6.3 | 7.75 | 8.5 | 3.0 | 3.3 | 2.9 | 1.8 |
| Chromium | reverse | 2.8 | 3.8 | 8.4 | 8.45 | 4.1 | 6.05 | 7.6 | 8.3 | 3.0 | 3.3 | 2.9 | 1.65 |
| Firefox | forward | 4.0 | 4.5 | 9.5 | 9.5 | 4.0 | 7.5 | 8.0 | 9.0 | 5.0 | 4.5 | 4.0 | 2.0 |
| Firefox | reverse | 4.0 | 4.0 | 9.0 | 8.5 | 4.0 | 5.5 | 8.0 | 8.0 | 4.0 | 4.0 | 4.0 | 2.0 |
| WebKit | forward | 3.0 | 4.5 | 9.0 | 9.0 | 5.0 | 7.0 | 7.0 | 9.0 | 4.0 | 5.0 | 4.0 | 1.0 |
| WebKit | reverse | 4.5 | 6.0 | 11.0 | 11.5 | 4.5 | 7.0 | 7.0 | 8.0 | 4.0 | 4.0 | 3.0 | 1.5 |

### ascending

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 3.1741 | 4.2409 | 5.8343 | 5.7637 | 4.2224 | 6.9272 | 5.799 | 8.0439 | 3.3531 | 3.7325 | 3.1836 | 1.7155 |
| Node | reverse | 3.0458 | 4.0433 | 5.7038 | 5.6379 | 4.0879 | 6.6294 | 5.5649 | 7.7548 | 3.2596 | 3.6495 | 3.0235 | 1.643 |
| Chromium | forward | 3.1 | 4.1 | 6.0 | 6.1 | 4.2 | 6.7 | 6.2 | 7.9 | 3.15 | 3.5 | 3.2 | 1.75 |
| Chromium | reverse | 3.0 | 4.2 | 5.75 | 5.8 | 4.2 | 6.75 | 6.0 | 7.8 | 3.2 | 3.4 | 3.1 | 1.7 |
| Firefox | forward | 4.0 | 4.0 | 6.0 | 6.0 | 4.5 | 6.0 | 6.0 | 8.0 | 4.0 | 4.0 | 4.0 | 2.0 |
| Firefox | reverse | 4.0 | 4.0 | 6.0 | 6.0 | 4.0 | 6.0 | 6.0 | 8.0 | 4.0 | 4.0 | 4.0 | 1.5 |
| WebKit | forward | 3.0 | 5.0 | 6.0 | 6.0 | 5.0 | 8.0 | 6.0 | 8.0 | 5.0 | 5.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 6.0 | 8.5 | 9.0 | 4.0 | 7.5 | 6.0 | 7.0 | 5.0 | 4.0 | 3.0 | 2.0 |

### choose

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 2.9287 | 4.1947 | 4.779 | 4.7828 | 4.2091 | 6.0241 | 5.015 | 5.3921 | 3.0228 | 3.3297 | 2.918 | 1.7795 |
| Node | reverse | 2.8386 | 4.134 | 4.6859 | 4.6643 | 4.1213 | 5.86 | 4.9127 | 5.3194 | 2.942 | 3.3121 | 2.8228 | 1.7059 |
| Chromium | forward | 2.8 | 3.85 | 4.8 | 4.8 | 4.1 | 5.9 | 5.0 | 5.3 | 3.0 | 3.4 | 2.9 | 1.7 |
| Chromium | reverse | 2.8 | 3.85 | 4.75 | 4.75 | 4.1 | 5.85 | 5.0 | 5.3 | 3.0 | 3.3 | 2.8 | 1.7 |
| Firefox | forward | 4.0 | 4.0 | 5.5 | 6.0 | 5.0 | 5.5 | 6.0 | 5.0 | 4.0 | 3.5 | 4.0 | 2.0 |
| Firefox | reverse | 4.0 | 4.0 | 5.5 | 5.0 | 5.0 | 5.0 | 6.0 | 5.0 | 4.0 | 4.0 | 4.0 | 2.0 |
| WebKit | forward | 4.0 | 5.0 | 5.0 | 5.0 | 5.0 | 8.0 | 5.0 | 6.0 | 4.5 | 5.0 | 4.0 | 2.0 |
| WebKit | reverse | 4.0 | 6.0 | 7.5 | 7.5 | 4.5 | 7.0 | 5.0 | 6.0 | 4.0 | 4.0 | 3.0 | 1.5 |

### intensity

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C transpose | C overlap | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 5.2534 | 5.647 | 11.7184 | 11.781 | 5.5719 | 9.495 | 19.9179 | 14.6455 | 5.2987 | 5.2371 | 5.2681 | 1.728 |
| Node | reverse | 4.9863 | 5.5519 | 11.3553 | 11.3624 | 5.42 | 9.2181 | 19.2421 | 14.2029 | 5.0808 | 5.0718 | 5.0769 | 1.6632 |
| Chromium | forward | 5.15 | 5.55 | 9.4 | 9.35 | 5.5 | 9.3 | 18.65 | 14.4 | 4.5 | 4.2 | 5.1 | 1.7 |
| Chromium | reverse | 5.0 | 5.5 | 9.15 | 9.3 | 5.5 | 9.2 | 18.65 | 14.3 | 4.4 | 4.2 | 5.1 | 1.65 |
| Firefox | forward | 5.0 | 5.0 | 10.0 | 9.0 | 5.0 | 7.0 | 19.5 | 16.0 | 5.0 | 4.0 | 5.0 | 2.0 |
| Firefox | reverse | 5.0 | 5.0 | 9.5 | 10.0 | 5.0 | 7.0 | 19.5 | 16.5 | 5.0 | 5.0 | 5.0 | 2.0 |
| WebKit | forward | 4.0 | 6.0 | 9.0 | 9.0 | 6.0 | 8.0 | 30.5 | 14.0 | 6.5 | 6.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 7.0 | 11.0 | 10.0 | 6.0 | 9.0 | 30.0 | 14.0 | 6.0 | 4.0 | 4.0 | 2.0 |

</details>

<details><summary>Probes 1</summary>

### middle

| Engine | Order | Original | Transpose | Overlap | Split | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.7184 | 3.1996 | 3.3774 | 3.5621 | 4.7444 | 1.9844 |
| Node | reverse | 4.0826 | 2.9486 | 2.9462 | 3.125 | 4.1031 | 1.6723 |
| Chromium | forward | 4.3 | 3.3 | 3.3 | 3.5 | 4.35 | 1.9 |
| Chromium | reverse | 4.6 | 3.45 | 3.35 | 3.7 | 4.65 | 1.95 |
| Firefox | forward | 6.5 | 11.0 | 9.0 | 8.5 | 6.5 | 5.0 |
| Firefox | reverse | 4.0 | 4.0 | 4.5 | 4.0 | 4.0 | 2.0 |
| WebKit | forward | 5.0 | 5.0 | 4.0 | 5.0 | 5.0 | 2.0 |
| WebKit | reverse | 4.5 | 5.0 | 4.0 | 4.0 | 4.0 | 2.0 |

### ascending

| Engine | Order | Original | Transpose | Overlap | Split | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.4908 | 3.3514 | 3.4334 | 3.4553 | 4.4994 | 1.8694 |
| Node | reverse | 4.5275 | 3.4092 | 3.3001 | 3.4244 | 4.5544 | 1.8903 |
| Chromium | forward | 4.9 | 3.65 | 3.75 | 3.7 | 4.7 | 2.0 |
| Chromium | reverse | 4.65 | 3.65 | 3.6 | 3.6 | 4.8 | 1.85 |
| Firefox | forward | 11.0 | 11.0 | 7.0 | 8.5 | 9.5 | 3.5 |
| Firefox | reverse | 9.5 | 8.5 | 8.5 | 10.0 | 9.5 | 4.5 |
| WebKit | forward | 5.0 | 5.0 | 4.0 | 5.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 5.0 | 3.0 | 4.5 | 5.0 | 2.0 |

### choose

| Engine | Order | Original | Transpose | Overlap | Split | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.4665 | 3.1676 | 3.1427 | 3.2073 | 4.509 | 1.8422 |
| Node | reverse | 4.5695 | 3.0122 | 3.131 | 3.2956 | 4.4895 | 1.9849 |
| Chromium | forward | 4.5 | 3.3 | 3.3 | 3.2 | 4.6 | 2.2 |
| Chromium | reverse | 4.5 | 3.25 | 3.3 | 3.35 | 4.55 | 1.95 |
| Firefox | forward | 4.0 | 5.0 | 4.0 | 4.5 | 4.0 | 2.0 |
| Firefox | reverse | 8.0 | 7.0 | 8.0 | 6.5 | 7.5 | 5.5 |
| WebKit | forward | 5.0 | 4.5 | 4.0 | 5.0 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 5.0 | 4.0 | 5.0 | 5.0 | 2.0 |

### intensity

| Engine | Order | Original | Transpose | Overlap | Split | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 6.0677 | 5.7348 | 5.6896 | 5.9398 | 6.2617 | 1.9616 |
| Node | reverse | 5.8182 | 5.4554 | 5.4278 | 5.6656 | 6.1126 | 1.7647 |
| Chromium | forward | 5.95 | 5.7 | 5.6 | 5.6 | 5.95 | 1.9 |
| Chromium | reverse | 6.6 | 6.35 | 5.95 | 6.2 | 6.35 | 1.95 |
| Firefox | forward | 5.0 | 5.0 | 4.5 | 5.5 | 5.0 | 2.0 |
| Firefox | reverse | 11.0 | 10.5 | 11.5 | 10.0 | 10.0 | 3.5 |
| WebKit | forward | 7.0 | 7.0 | 5.0 | 7.0 | 6.0 | 1.5 |
| WebKit | reverse | 7.0 | 7.5 | 4.5 | 7.0 | 6.5 | 2.0 |

</details>

<details><summary>Probes 2</summary>

### middle

| Engine | Order | Original | Transpose | Overlap | Split | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.6928 | 3.2726 | 3.3194 | 3.5108 | 4.7249 | 2.0459 |
| Node | reverse | 4.1169 | 2.8103 | 2.954 | 3.0706 | 4.231 | 1.6687 |
| Chromium | forward | 4.4 | 3.3 | 3.35 | 3.5 | 4.45 | 1.9 |
| Chromium | reverse | 3.9 | 3.0 | 2.95 | 3.1 | 4.0 | 1.7 |
| Firefox | forward | 8.5 | 9.0 | 10.0 | 9.5 | 11.0 | 4.5 |
| Firefox | reverse | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 2.0 |
| WebKit | forward | 5.0 | 5.0 | 3.0 | 4.5 | 4.0 | 2.0 |
| WebKit | reverse | 5.0 | 5.0 | 4.0 | 5.0 | 4.5 | 2.0 |

### ascending

| Engine | Order | Original | Transpose | Overlap | Split | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.392 | 3.182 | 3.2092 | 3.2612 | 4.2676 | 1.8071 |
| Node | reverse | 4.1835 | 3.1811 | 3.1503 | 3.261 | 4.3056 | 1.7179 |
| Chromium | forward | 4.1 | 3.15 | 3.1 | 3.05 | 4.1 | 1.7 |
| Chromium | reverse | 4.4 | 3.45 | 3.25 | 3.35 | 4.35 | 1.9 |
| Firefox | forward | 11.0 | 8.0 | 9.5 | 12.0 | 7.5 | 3.0 |
| Firefox | reverse | 9.0 | 8.0 | 7.5 | 7.5 | 9.5 | 3.5 |
| WebKit | forward | 5.0 | 5.0 | 4.0 | 5.0 | 5.0 | 2.0 |
| WebKit | reverse | 4.5 | 4.0 | 3.0 | 4.5 | 4.0 | 1.5 |

### choose

| Engine | Order | Original | Transpose | Overlap | Split | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 4.2555 | 2.9077 | 2.9007 | 3.1506 | 4.1947 | 1.7325 |
| Node | reverse | 4.2899 | 2.9142 | 2.9206 | 3.1573 | 4.2669 | 1.7816 |
| Chromium | forward | 4.3 | 3.1 | 3.2 | 3.15 | 4.25 | 1.8 |
| Chromium | reverse | 4.0 | 3.0 | 2.95 | 3.0 | 4.1 | 1.75 |
| Firefox | forward | 8.0 | 8.0 | 6.5 | 9.0 | 9.5 | 3.5 |
| Firefox | reverse | 9.5 | 9.5 | 9.5 | 5.5 | 6.0 | 4.0 |
| WebKit | forward | 5.0 | 5.0 | 4.0 | 4.5 | 5.0 | 2.0 |
| WebKit | reverse | 5.0 | 5.0 | 4.0 | 4.5 | 5.0 | 2.0 |

### intensity

| Engine | Order | Original | Transpose | Overlap | Split | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 6.2195 | 5.9185 | 5.9805 | 6.0886 | 6.3955 | 2.0234 |
| Node | reverse | 5.6695 | 5.3352 | 5.2594 | 5.3134 | 5.6 | 1.7473 |
| Chromium | forward | 5.95 | 5.8 | 5.7 | 5.95 | 6.05 | 1.8 |
| Chromium | reverse | 6.05 | 5.45 | 5.3 | 5.5 | 5.85 | 1.7 |
| Firefox | forward | 5.0 | 5.0 | 5.0 | 5.0 | 5.0 | 1.0 |
| Firefox | reverse | 11.5 | 11.0 | 13.5 | 13.5 | 10.5 | 4.0 |
| WebKit | forward | 7.0 | 8.0 | 5.0 | 8.0 | 7.0 | 2.0 |
| WebKit | reverse | 7.0 | 7.0 | 4.5 | 7.5 | 6.5 | 2.0 |

</details>

## Run conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Observation files record monitoring gaps. No external acceptance test ran.

| Raw data | Entries per round | CPU | Samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/word-triples/probes.json) | 6 | 26 | 21 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [again](history/word-triples/again.json) | 6 | 26 | 21 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [first](history/word-triples/first.json) | 10 | 26 | 63 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [second](history/word-triples/second.json) | 10 | 26 | 62 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [matched](history/word-triples/matched.json) | 12 | 26 | 46 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [repeat](history/word-triples/repeat.json) | 12 | 26 | 46 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
