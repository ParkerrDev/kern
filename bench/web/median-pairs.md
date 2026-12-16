# Two signed 64-bit medians per iteration

The three losses in the [original filter study](named-simd.md) were all 64-bit medians. The new Metal Lang loop led the original peers in Node, Chromium and Firefox. WebKit remained uncertain. After giving C the same three-comparison algorithm, the comparison with the fastest peer was **uncertain on all four engines**. The results cover this input distribution and this host.

Against the previous compiler, the four schedules on each engine showed 23.8% to 25.7% less time on Node, 23.1% to 24.3% less on Chromium and 35.7% to 42.9% less on Firefox. The WebKit gaps sometimes matched the difference between identical binaries. The SIMD filter module grew by 38 bytes, from 2,654 to 2,692. The other 26 SDK modules stayed byte-identical.

## Why three comparisons work

The [compiler](../../src/wasm_simd.s) checks for an expression equivalent to `max(min(a,b),min(max(a,b),c))` or its min/max dual on three distinct arguments. It checks both operands and the signed comparison of every select, following the decoded expression through its scratch locals. Argument names and the order of the three inputs do not matter. Both the [built-in median](../../docs/web.md#use-two-lanes-at-a-time) and the [explicit expression](../../docs/web/filters.kn) take this path.

Compute the masks for `a < b`, `a < c` and `b < c` independently. When the first two masks differ, take a. Otherwise take c if the first and third differ, and b if they agree. Two XORs and two bitwise selections suffice because each comparison fills its lane with zeroes or ones. Equal values can exchange positions without changing the result. No differences or sums of the input words are needed.

Three consecutive loads cover the interleaved rows. Three shuffles produce the vectors (a₀,a₁), (b₀,b₁) and (c₀,c₁). The full-region check still precedes the first store and the odd row still calls the scalar function. The [signed lemmas](../../proofs/WasmSigned.lean) cover the rank identity and masks. The [layout proof](../../proofs/WasmChunks.lean) covers the byte positions and cursor advances. The [tests](../../tests/wasm.mjs) compare 193 valid forms and ten similar expressions across 343 triples each, including ties and both signed limits.

## What the probes changed

The [probes](pair_probes.py) edit just the named map in c8d9b23’s output. The harness checks a byte-exact round trip before accepting any variant. WABT placed the argument metadata after the code on the first attempt, so the script restores its original section order. The controls include the scalar build, two copies of the unchanged SIMD module and a reset-only measurement.

- Zero initializes the high lane with zero before replacing it. Shuffle uses three vector loads. Shared reuses the first comparison for both minimum and maximum. Rank uses three pairwise comparisons.
- ZeroRank and ShuffleRank combine the load and selection changes. ShuffleShared keeps the older min/max network with a shared test. ShuffleTwice duplicates the complete ShuffleRank iteration before handling leftover pairs. The extra unrolled loop cost 339 bytes over ShuffleRank and showed no consistent advantage.
- The compiler output must match ShuffleRank byte for byte. On the unrelated `choose64` mask filter, the shuffle variant slowed WebKit in the forward order. The compiler leaves that loop alone. The unusually long Firefox mask blocks included a 16 ms reset-only median in the forward order.

For Node, the [optimized listings](history/median-pairs/code.json) show three contiguous loads, two `vpblendw` and one `vpalignr` per pair in the Metal Lang loop. The old loop used three `vmovddup` and `vpinsrq` pairs. Each old pair used four signed comparisons. The new pair uses three. V8 produced three copies of the original iteration and four copies of the new one. That explains why both complete listings contain twelve `vpcmpgtq` instructions. Node’s generated code does not establish what the other engines executed.

## Comparison protocol

The [full runs](pair_build.py) include the same six peer binaries as the earlier study. The expanded runs include two [additional C loops](pair_rank.c) using the same formula, one with individual lanes and one with the same shuffles. The C versions receive valid pointers and lengths. Metal Lang retains its extent check. The comparison excludes invalid inputs, instantiation, memory growth, SDK calls and workers.

The [driver](pair_runs.py) reuses the [original harness](filters.js) with an explicit memory base per module. Data, row count, guard words, two warmup blocks and result validation are identical. Each entry appears once in each timed position and once next to every other entry in each direction. Reversing the schedule also reverses creation, case and engine order. Both full runs include all eight filters. Both expanded runs measure only `median64`. The tables below retain all observations in the medians. The JSON files also retain every individual timing for the seven unchanged loops.

Host monitoring recorded CPU pressure and increases in a throttle counter, plus I/O pressure in some runs. Copying is part of the measurement and often accounts for most of a block. Gaps between identical programs and changes across orders limit what can be inferred. No numbers were subtracted or dropped.

## Reproduce

Check the saved records without building or timing.

```sh
(cd bench/web/history/median-pairs && sha256sum -c SHA256SUMS)
python3 bench/web/test_pair_runs.py
python3 bench/web/pair_report.py
python3 bench/web/report.py
```

For a rebuild, use [b6633f2](https://github.com/ParkerrDev/metal-lang/tree/b6633f2) and the [compiler versions](history/median-pairs/builds.json), the Rust wasm32-unknown-unknown target and the [browser setup](README.md). Run in a clean checkout with a disk-backed `TMPDIR`. The scripts save compiler assembly where available, Wasm, WAT and optimized Node code under `compiled`.

```sh
out=build/web-bench/median-pairs
mkdir -p "$out/src-c8d9b23"
git archive c8d9b23ce757dd292e5f2195b35c45e3788d372d Makefile src native | tar -xf - -C "$out/src-c8d9b23"
make -j1 -C "$out/src-c8d9b23" slop
cp "$out/src-c8d9b23/slop" "$out/c8d9b23"
make -j1 slop wasm-proofs
python3 tools/web_sdk.py --check
python3 bench/web/pair_probes.py
python3 bench/web/pair_build.py
python3 bench/web/pair_report.py --rebuilt
```

With GNU Binutils 2.47 and `objcopy --strip-debug`, the prior compiler hashed to `7185ccf5b9f206e16212dce81ec6bba4ab67b327b8a7fcb251a4fc501b43fd01`. The timed compiler used c8d9b23 with this Wasm change and hashed to `1f93d0622a25cb0877a9e10b3a580c109facf4aba03aa32ab9a3196ed6d1057a`. The Metal Lang help text hashed to `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a`. The SDK SHA-256 was `5ae9cecd9268634265654b2298afe9467cbf0f6ca6eb9c810e58f24bea8cd3cc`.

To collect independent timings choose an available CPU, leaving a second CPU available for observation. Start with fresh trial folders. The host monitor refuses to overwrite existing logs. Keep process traces private.

```sh
cpu=26
python3 bench/web/pair_probes.py --cpu "$cpu"
python3 bench/web/pair_build.py --cpu "$cpu"
trial=$(mktemp -d "$out/replay.XXXXXXXX")
for tag in median64 choose64 first second matched repeat; do
  cp "$out/$tag/runs.json" "$trial/$tag.json"
done
cp "$out/compiled/builds.json" "$out/compiled/code.json" "$trial/"
(cd "$trial" && sha256sum builds.json code.json median64.json choose64.json first.json second.json matched.json repeat.json >SHA256SUMS)
python3 bench/web/pair_report.py --input "$trial" --rebuilt
```

<!-- median-pairs results -->

## Median results

The first two comparisons use the full runs. The third includes the two additional C loops in the median-only runs. A lead or loss must survive both orders in both runs. In each schedule the difference must exceed the larger of the two absolute gaps between identical programs (Slop and Copy, C and C++). A tie requires equality in all four schedules. Remaining cases are uncertain. This descriptive rule gives no confidence interval.

The percentages show the change in time from c8d9b23 in the full runs. F means forward and R means reverse. Negative values mean less time.

| Engine | vs c8d9b23 | vs original peers | vs expanded peers | 1 F | 1 R | 2 F | 2 R |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | lead | lead | uncertain | -24.1% | -25.7% | -25.1% | -23.8% |
| Chromium | lead | lead | uncertain | -23.9% | -24.3% | -24.2% | -23.1% |
| Firefox | lead | lead | uncertain | -42.9% | -40.7% | -35.7% | -42.9% |
| WebKit | uncertain | uncertain | uncertain | -20.0% | -8.3% | -16.7% | -8.3% |

## All eight filters

Each cell gives the result against c8d9b23 followed by the result against the fastest original peer per schedule. Seven filters retained the previous Wasm bodies and optimized Node listings. Their timing differences provide a check on variation.

| Filter | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- |
| clip | uncertain / lead | uncertain / lead | uncertain / uncertain | uncertain / uncertain |
| lower | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain |
| middle | uncertain / uncertain | uncertain / lead | uncertain / uncertain | uncertain / uncertain |
| ascending | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain |
| choose | uncertain / uncertain | uncertain / lead | uncertain / uncertain | uncertain / uncertain |
| intensity | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain | uncertain / uncertain |
| median64 | lead / lead | lead / lead | lead / lead | uncertain / uncertain |
| choose64 | uncertain / lead | uncertain / lead | uncertain / uncertain | tie / uncertain |

## Optimized Node code

Module bytes cover all eight functions except in C lanes and C shuffle, which export only the median. Loop bytes and instruction counts cover the whole optimized median export, including loop copies and tails. They exclude separate callees. V8 may unroll different loops by different factors. C and C++ emitted identical binaries.

| Build | Wasm bytes | Loop bytes | vpcmpgtq | vpinsrq | vpblendw | vpalignr | vpxor |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Slop | 2692 | 1052 | 12 | 0 | 8 | 4 | 8 |
| Original | 2654 | 1096 | 12 | 9 | 0 | 0 | 0 |
| C | 1567 | 456 | 0 | 0 | 0 | 0 | 0 |
| C SIMD | 3229 | 1088 | 12 | 9 | 0 | 0 | 0 |
| Rust | 3731 | 1328 | 9 | 10 | 0 | 0 | 0 |
| Zig | 1653 | 428 | 0 | 0 | 0 | 0 | 0 |
| AssemblyScript | 819 | 428 | 0 | 0 | 0 | 0 | 0 |
| C lanes | 324 | 676 | 9 | 9 | 0 | 0 | 6 |
| C shuffle | 354 | 724 | 12 | 0 | 8 | 4 | 8 |

## Medians in milliseconds

Each entry includes 32 copies and calls over 131,075 rows, except Reset which only copies. Original is c8d9b23. Scalar is the same source without SIMD. Copy duplicates Original for the probes and Slop in the compiled tests. Each block ends with a complete output and suffix check.

### Full run 1

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 8.3121 | 10.9538 | 11.7598 | 11.6854 | 10.1963 | 15.4861 | 10.8409 | 11.6454 | 8.377 | 5.3833 |
| Node | reverse | 8.2048 | 11.0372 | 11.5206 | 11.5466 | 10.0738 | 15.5437 | 10.5661 | 11.4127 | 8.2629 | 5.3482 |
| Chromium | forward | 8.45 | 11.1 | 11.9 | 11.8 | 10.25 | 15.2 | 11.0 | 11.8 | 8.6 | 5.55 |
| Chromium | reverse | 8.25 | 10.9 | 11.7 | 11.65 | 10.3 | 14.9 | 10.8 | 11.6 | 8.4 | 5.45 |
| Firefox | forward | 8.0 | 14.0 | 12.0 | 12.0 | 14.0 | 16.0 | 11.5 | 11.5 | 8.0 | 5.0 |
| Firefox | reverse | 8.0 | 13.5 | 11.0 | 12.0 | 14.0 | 16.0 | 11.0 | 11.0 | 8.0 | 5.5 |
| WebKit | forward | 10.0 | 12.5 | 13.0 | 13.0 | 11.0 | 16.0 | 11.5 | 13.0 | 11.0 | 6.0 |
| WebKit | reverse | 11.0 | 12.0 | 12.0 | 12.0 | 11.0 | 16.0 | 11.0 | 12.0 | 10.0 | 5.0 |

### Full run 2

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 8.1618 | 10.9036 | 11.6734 | 11.6368 | 10.126 | 15.4431 | 10.79 | 11.4951 | 8.2764 | 5.3907 |
| Node | reverse | 8.3473 | 10.9536 | 11.7366 | 11.7553 | 10.3219 | 15.6812 | 10.8401 | 11.6015 | 8.4259 | 5.3978 |
| Chromium | forward | 8.3 | 10.95 | 11.85 | 11.8 | 10.2 | 14.85 | 10.9 | 11.6 | 8.45 | 5.35 |
| Chromium | reverse | 8.5 | 11.05 | 11.95 | 11.9 | 10.35 | 15.3 | 11.0 | 11.65 | 8.45 | 5.5 |
| Firefox | forward | 9.0 | 14.0 | 11.5 | 12.0 | 14.0 | 16.0 | 10.5 | 11.5 | 9.0 | 5.0 |
| Firefox | reverse | 8.0 | 14.0 | 12.0 | 12.0 | 14.0 | 16.5 | 11.0 | 11.0 | 8.0 | 5.0 |
| WebKit | forward | 10.0 | 12.0 | 12.0 | 12.0 | 10.0 | 15.0 | 11.0 | 12.0 | 10.5 | 5.0 |
| WebKit | reverse | 11.0 | 12.0 | 12.0 | 12.0 | 11.0 | 16.0 | 11.0 | 12.0 | 10.0 | 5.5 |

### Expanded peers 1

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C lanes | C shuffle | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 8.1475 | 10.8108 | 11.7521 | 11.6019 | 10.1004 | 15.329 | 10.6059 | 11.7995 | 9.4282 | 8.8545 | 8.1705 | 5.2807 |
| Node | reverse | 8.1368 | 10.681 | 11.4932 | 11.4869 | 9.8905 | 15.1546 | 10.558 | 11.2644 | 8.5756 | 8.1599 | 8.2382 | 5.317 |
| Chromium | forward | 8.2 | 10.8 | 11.55 | 11.45 | 9.95 | 14.6 | 10.65 | 11.4 | 8.6 | 8.25 | 8.25 | 5.3 |
| Chromium | reverse | 8.3 | 10.55 | 11.5 | 11.4 | 9.95 | 14.6 | 10.7 | 11.4 | 8.7 | 8.1 | 8.4 | 5.3 |
| Firefox | forward | 9.0 | 14.0 | 12.0 | 12.0 | 14.5 | 16.0 | 11.0 | 11.5 | 10.0 | 9.0 | 9.0 | 6.0 |
| Firefox | reverse | 8.5 | 14.0 | 11.5 | 11.5 | 14.5 | 16.0 | 11.5 | 11.0 | 10.0 | 8.0 | 8.0 | 5.0 |
| WebKit | forward | 10.0 | 12.5 | 12.5 | 13.0 | 11.0 | 16.0 | 11.0 | 12.0 | 13.0 | 11.0 | 11.0 | 6.0 |
| WebKit | reverse | 10.0 | 12.0 | 15.0 | 15.0 | 10.5 | 16.0 | 11.0 | 12.0 | 10.0 | 10.0 | 10.0 | 6.0 |

### Expanded peers 2

| Engine | Order | Slop | Original | C | C++ | C SIMD | Rust | Zig | AssemblyScript | C lanes | C shuffle | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 8.2712 | 10.8182 | 11.6671 | 11.7462 | 10.3344 | 15.557 | 10.8147 | 11.6641 | 8.8428 | 8.3893 | 8.3993 | 5.4022 |
| Node | reverse | 8.4873 | 11.1695 | 12.0774 | 12.4102 | 10.6629 | 15.7455 | 10.9865 | 11.7854 | 8.9691 | 8.5352 | 8.6283 | 5.6337 |
| Chromium | forward | 8.25 | 10.6 | 11.45 | 11.55 | 10.0 | 14.6 | 10.6 | 11.25 | 8.8 | 8.35 | 8.25 | 5.3 |
| Chromium | reverse | 8.35 | 10.9 | 11.65 | 11.7 | 10.2 | 14.95 | 10.95 | 11.6 | 8.7 | 8.3 | 8.3 | 5.35 |
| Firefox | forward | 9.0 | 14.5 | 12.0 | 12.0 | 15.0 | 17.0 | 11.5 | 12.0 | 10.0 | 9.0 | 9.0 | 6.0 |
| Firefox | reverse | 8.0 | 14.0 | 12.0 | 12.0 | 15.0 | 16.5 | 11.0 | 12.0 | 9.5 | 8.0 | 9.0 | 5.0 |
| WebKit | forward | 9.0 | 11.0 | 12.0 | 12.0 | 10.0 | 15.0 | 10.0 | 12.0 | 11.5 | 10.0 | 10.0 | 5.0 |
| WebKit | reverse | 10.5 | 12.0 | 15.0 | 15.0 | 11.0 | 15.0 | 11.0 | 12.0 | 10.0 | 10.0 | 10.0 | 5.0 |

### Median probes

| Engine | Order | Original | Zero | Shuffle | Shared | Rank | ZeroRank | ShuffleShared | ShuffleRank | ShuffleTwice | Scalar | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 10.5291 | 9.8654 | 9.8586 | 10.3567 | 8.9896 | 8.1811 | 9.7332 | 8.061 | 8.1768 | 10.2369 | 10.5601 | 5.237 |
| Node | reverse | 10.4711 | 9.8898 | 9.7807 | 10.3298 | 8.8772 | 8.1327 | 9.6435 | 8.156 | 8.0336 | 10.1385 | 10.5576 | 5.2328 |
| Chromium | forward | 10.5 | 9.9 | 9.9 | 10.4 | 8.9 | 8.1 | 9.7 | 8.2 | 8.1 | 10.25 | 10.5 | 5.25 |
| Chromium | reverse | 10.55 | 9.9 | 9.85 | 10.5 | 8.9 | 8.05 | 9.75 | 8.1 | 8.1 | 10.2 | 10.6 | 5.2 |
| Firefox | forward | 14.0 | 14.0 | 13.0 | 14.0 | 9.0 | 9.0 | 13.0 | 8.0 | 8.0 | 11.0 | 13.5 | 5.5 |
| Firefox | reverse | 14.0 | 14.0 | 14.0 | 14.0 | 9.0 | 9.0 | 13.0 | 8.0 | 8.0 | 11.5 | 14.0 | 5.5 |
| WebKit | forward | 11.5 | 10.0 | 11.0 | 11.0 | 10.0 | 10.0 | 11.0 | 9.0 | 10.0 | 13.0 | 12.0 | 5.0 |
| WebKit | reverse | 12.0 | 11.0 | 11.0 | 12.0 | 11.0 | 9.5 | 11.0 | 9.0 | 10.0 | 10.0 | 11.5 | 5.0 |

### Mask selection probes

| Engine | Order | Original | Zero | Shuffle | Scalar | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | forward | 7.2545 | 7.0984 | 7.0531 | 7.4392 | 7.1665 | 5.2897 |
| Node | reverse | 7.4565 | 7.1764 | 7.0899 | 7.5199 | 7.2271 | 5.3418 |
| Chromium | forward | 7.2 | 7.25 | 7.0 | 7.4 | 7.2 | 5.3 |
| Chromium | reverse | 7.15 | 7.15 | 7.15 | 7.5 | 7.2 | 5.3 |
| Firefox | forward | 17.0 | 21.0 | 18.0 | 21.0 | 19.0 | 16.0 |
| Firefox | reverse | 16.0 | 15.5 | 16.0 | 20.0 | 16.5 | 14.0 |
| WebKit | forward | 8.0 | 8.0 | 9.0 | 8.0 | 8.0 | 5.0 |
| WebKit | reverse | 9.0 | 8.0 | 9.0 | 8.0 | 9.0 | 5.5 |

## Run conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Local observations only. Each observation file records gaps in monitoring coverage. No external acceptance test ran.

| Raw data | Entries per round | CPU | Samples | Flags |
| --- | --- | --- | --- | --- |
| [median64](history/median-pairs/median64.json) | 12 | 26 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [choose64](history/median-pairs/choose64.json) | 6 | 26 | 15 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [first](history/median-pairs/first.json) | 10 | 26 | 64 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [second](history/median-pairs/second.json) | 10 | 26 | 63 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [matched](history/median-pairs/matched.json) | 12 | 26 | 28 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [repeat](history/median-pairs/repeat.json) | 12 | 26 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
