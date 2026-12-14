# Delaying CPU detection on long searches

Kern used to lose to Rust at offset 128 in a prepared 8,192-byte search. In a rerun of the original study the changed program finished in 89.3% and 89.6% of Rust's time. The comparison with prior Kern was 84.2% and 82.2%. Whole-program timings against prior Kern remained open. The gains have costs in longer batches.

## Why offset 128 mattered

In the [earlier study](byte_prefix.md), the Rust binary followed a byte loop at 0x1a067. The [source](../../bench/rust/src/bin/micro.rs) uses iterator position. GCC and Clang compiled the [C search](kernels.c) to calls to the host memchr. CPU selection in libc can be reused across calls.

Prior Kern could execute three CPUID instructions and XGETBV after only 128 misses. The cost of that probe dominated an early answer on this host. The [new helper](../../native/task/runtime.s) checks 30 aligned groups of 64 bytes on the first two eligible long searches. Alignment puts the first unchecked offset between 2,033 and 2,048. An earlier hit can finish on SSE2. An empty prefix still triggers a full probe. The third eligible search can probe after 128 misses. Searches and comparisons share the count. A final or partial CPU decision keeps its previous behavior.

A prototype that skipped detection on every early hit made some batches of 2,048 calls more than 70% slower in exploratory runs. The bounded delay keeps repeated searches eligible for AVX2. The [ABI](../../native/task/abi.md#forward-byte-search) covers the shared byte and missing storage. [Lean models](../../proofs/ByteScan.lean) and [protected pages](../../tests/slices.c) check the new bounds, first hit and restart. These checks do not prove an instruction-level refinement.

The search helper grew from 948 to 991 bytes. The process program grew from 12,312 to 12,352 bytes and the prepared program from 12,618 to 12,658. These file sizes exclude shared libraries.

## Program results

The [original cases rerun](search_prefix.json) use the earlier 18 search and comparison inputs. The [long-search study](search_window.json) uses fresh orders for 16 searches. Both include the 8 KiB case with its first hit at 128. They share a host, so agreement is local replication only.

In the [previous measurements](byte_prefix.json), prepared Kern took 1.101 and 1.077 times as long as Rust on that case. Here are the new paired time ratios with simultaneous intervals for the same input. Positions start at zero. Each ratio is a geometric mean of paired measurements, so it can differ from the ratio of two medians.

| Prepared 8,192 B, hit 128 | Peer | Run 1 | Run 2 |
| --- | --- | ---: | ---: |
| Original cases rerun | Rust | 0.893 [0.841, 0.948] | 0.896 [0.842, 0.942] |
| Long searches | Rust | 0.880 [0.791, 0.944] | 0.920 [0.877, 0.965] |
| Original cases rerun | Prior Kern | 0.842 [0.802, 0.882] | 0.822 [0.763, 0.869] |
| Long searches | Prior Kern | 0.834 [0.797, 0.874] | 0.853 [0.819, 0.891] |

The table below counts each input once per peer within a study. External comparisons cover the same C source built with GCC and Clang, plus Rust. Both studies used byte-identical programs in both modes. The input at offset 128 appears in both studies. An open result leaves the direction uncertain.

| Workload and peer | Faster | Open | Slower |
| --- | ---: | ---: | ---: |
| Original cases, process, external | 54 | 0 | 0 |
| Original cases, prepared, external | 48 | 6 | 0 |
| Original cases, process, prior Kern | 0 | 18 | 0 |
| Original cases, prepared, prior Kern | 1 | 17 | 0 |
| Long searches, process, external | 48 | 0 | 0 |
| Long searches, prepared, external | 33 | 15 | 0 |
| Long searches, process, prior Kern | 0 | 16 | 0 |
| Long searches, prepared, prior Kern | 7 | 9 | 0 |

The seven prepared gains over prior Kern in the long study had first hits at 128, 129, 319, 515, 1,023, 1,357 and 1,999. Near the limit the advantage disappeared. At 65,536 bytes with a hit at 2,048, the prepared ratios against Rust were 1.048 and 1.070. The first interval included one. A confirmed win on a process with startup costs says little about its search loop.

## Calls in isolation

[All 3,466 conditions](search_window.csv) include the [previous grid](prefix_batches.csv) and 1,290 added cases around the transition. The density of positions around the cutoff makes these counts a poor estimate of typical application performance. A1 and A2 use the original code slots at the process and prepared offsets. B1 and B2 swap the slots. The ratios quoted below are geometric means across these four placements.

| Grid and peer | Faster | Open | Slower |
| --- | ---: | ---: | ---: |
| Previous grid, prior Kern | 6 | 2,162 | 8 |
| Added cases, prior Kern | 361 | 817 | 112 |
| Previous grid, libc | 287 | 701 | 1,188 |
| Added cases, libc | 13 | 175 | 1,102 |

Of the 120 regressions against prior Kern, 101 came from batches of 3, 4 or 16 searches on the added grid. The largest confirmed slowdown was 4.82% in a batch of 16 at length 23,785 and offset 1,921. The third qualifying call can still pay for detection after two searches with narrower vectors. At offsets 2,033 through 2,047 on long slices, alignment can change whether detection is needed. Those rows alone accounted for 241 gains and 78 regressions.

For the added cases at lengths of at least 8,192 and offsets 128 through 2,032, all 24 single searches and all 24 pairs beat prior Kern. At 3, 4 and 16 calls there were 6, 5 and 9 regressions respectively, with the rest open. All 24 at each of 128 and 2,048 calls remained open.

Libc was faster in 2,290 conditions. At 8,192 bytes and offset 128, a single search with fresh state took 0.034 times the prior Kern time but 1.105 times the libc time, open against libc. At the same length and offset 2,081 without storage, Kern took 26.21 times the libc time. Avoiding the probe for more late answers without slowing repeated calls remains an open problem.

## Methods and reproduction

Both studies use the [prefix runner](byte_prefix.py) and the [same statistical controls](byte_prefix.md#program-timings). The process measurements include startup, I/O and exit. Prepared measurements include synchronization after input preparation. Two schedules per study use each ordering of five programs twice in 240 measured blocks after five warmups. Each output must match the oracle. The decision requires both execution orders and both runs to agree with 95% simultaneous intervals, using the wider envelope from resampling single blocks and groups of six. The two studies together scheduled 166,600 timed launches including warmups.

The [helper runner](prefix_batches.py) uses the [earlier controls](two_fields.md#costs-in-isolated-helpers), including independent offsets, both slot orders, duplicate code and a bounds-checked libc adapter. Each placement and control uses six warmups and 60 measured blocks with every ordering equally represented. Ratios below one favor Kern. The intervals use 112,000 paired block resamples per family with Bonferroni tails. Every position must agree and the identical control must remain open. No correction is made across families. Search and comparison results include answer checks and timer overhead on warm inputs.

The 1,290 added rows use five lengths from 8,191 to 131,072. Each length covers 26 positions including every offset from 2,032 through 2,048. `windowN` repeats a search N times with a fresh feature byte at batch start. The 2,048-call group omits late hits and misses. `windowcs` and `windowsc` pair comparison and search in the indicated order. `windownull` runs one search without storage. Each is checked at the process and prepared offsets with original and swapped slots.

This unscored development study ran at low priority on logical CPU 10 of an Intel Core i9-14900HX laptop on AC in performance mode. The observer recorded CPU pressure, increasing throttle counts and intermittent I/O pressure. Background work continued. No sample was removed for load. Short processes can escape sampling. Energy, other CPUs and independent evaluation remain open.

The control compiler came from ecf2ddb. The rerun used f89404d with the changed helper, and the longer program study used 8ada99d with the same change. The intervening work included WebAssembly and Cargo manifest changes. The helper experiment used programs from the first rerun.

Run from the revision containing this study on Linux x86-64 with AVX2, the CPU benchmark dependencies, NumPy and offline Cargo inputs. Set CPU to an available logical CPU. Each collection needs a new directory. Keep raw process samples local.

```sh
mkdir -p build
study=$(mktemp -d "$PWD/build/window.XXXXXXXX")
mkdir "$study/prior" "$study/tmp"
export TMPDIR="$study/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
git archive ecf2ddb | tar -xf - -C "$study/prior"
make -j1 -C "$study/prior" cross
make -j1 cross
python3 -B -m evaluation.micro.byte_prefix "$study/base" --prior "$study/prior/kern-cross" --collect "$CPU"
python3 -B -m evaluation.micro.byte_prefix "$study/base" --prior "$study/prior/kern-cross"
python3 -B -m evaluation.micro.byte_prefix "$study/long" --prior "$study/prior/kern-cross" --window --collect "$CPU"
python3 -B -m evaluation.micro.byte_prefix "$study/long" --prior "$study/prior/kern-cross" --window
python3 -B -m evaluation.micro.prefix_batches "$study/base" "$study/helpers" --prior "$study/prior" --window --collect "$CPU"
python3 -B -m evaluation.micro.prefix_batches "$study/base" "$study/helpers" --prior "$study/prior" --window
```

Commands without a collection flag replay the local samples. Replaying an older observation requires the original runner, binaries and local artifacts.
