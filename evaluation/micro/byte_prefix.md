# Early answers in byte search and comparison

Three prepared searches ran 15% to 19% faster than prior Kern on one x86-64 laptop. The first hit was between offsets 64 and 127. At offset 128 in an 8,192-byte search, Rust was faster. All whole-program results against prior Kern remain open. These are local development measurements outside the fixed suite. They carry no acceptance score.

## What the binaries do

The [C code](kernels.c) calls memchr for search and normalizes the sign of memcmp for comparison. In the prepared GCC binary these calls were at 0x156e and 0x13c5. Clang emitted them at 0x154a and 0x1507. The host libc selects AVX2 for search. It can reuse that decision and test successive 32-byte vectors. The [Rust source](../../bench/rust/src/bin/micro.rs) uses an iterator for search. The measured binary has a byte comparison at 0x1a067 and a loop back from 0x1a077. Slice comparison calls memcmp at 0x19e98. Other linked routines do not establish which code ran.

On a fresh 8 KiB search, [Kern](../../native/task/runtime.s) could execute three CPUID instructions and XGETBV after only 64 misses. Now it tests another four 16-byte SSE2 vectors in order before changing the shared byte or starting a probe. In the emitted search helper, an early hit branches to 0x3ad before the length check at 0x382 and locked update at 0x3a0. Completed decisions still skip the extra group. A direct check for cached AVX2 removed two branches from that path.

For comparisons of at least 256 bytes without a cached AVX2 decision, Kern reuses the final window checks at offset 64. Only two matching groups can reach dispatch. The original bases and length keep the existing size thresholds. The [ABI](../../native/task/abi.md#forward-byte-search) and [verification notes](../../docs/verification.md) cover range checks, alignment, feature states and proof limits.

This costs space. The search helper grew from 850 to 948 bytes and comparison from 1,823 to 1,856. The ordinary CPU program grew from 12,180 to 12,312 bytes. The prepared program grew from 12,482 to 12,618. These are file sizes, excluding shared libraries.

## Program timings

Each ratio divides candidate time by prior Kern time. The intervals cover all cases and peers within a run. Positions start at zero.

| Prepared search | First hit | Run 1 ratio and interval | Run 2 ratio and interval |
| ---: | ---: | ---: | ---: |
| 8,192 B | 73 | 0.813 [0.741, 0.868] | 0.816 [0.779, 0.853] |
| 8,192 B | 127 | 0.847 [0.809, 0.887] | 0.834 [0.763, 0.940] |
| 32,768 B | 107 | 0.855 [0.813, 0.899] | 0.836 [0.803, 0.870] |

The [prefix results](byte_prefix.json) cover nine size and position pairs for each operation. The [two-field rerun](prefix_two_fields.json) checks the [previous workload](two_fields.md) with its original seven widths. An open result does not prove equal speed or preservation of an earlier gain.

| Workload and control | Faster | Open | Slower |
| --- | ---: | ---: | ---: |
| Prefix, process vs prior Kern | 0 | 18 | 0 |
| Prefix, prepared vs prior Kern | 3 | 15 | 0 |
| Prefix, process vs GCC C, Clang C and Rust | 54 | 0 | 0 |
| Prefix, prepared vs GCC C, Clang C and Rust | 47 | 6 | 1 |
| Two fields, process vs prior Kern | 0 | 7 | 0 |
| Two fields, prepared vs prior Kern | 0 | 7 | 0 |
| Two fields, process vs GCC C, Clang C and Rust | 21 | 0 | 0 |
| Two fields, prepared vs GCC C, Clang C and Rust | 15 | 6 | 0 |

The prepared search loss against Rust was 10.1% and 7.7% at offset 128. At this position Kern pays for CPU detection after the additional group misses. Search at the same length and position against Clang stayed open. All nine prepared comparisons against prior Kern stayed open.

The [program runner](byte_prefix.py) uses the ordinary CPU programs, the packet oracle and the [two-field schedule and estimator](two_fields.py). Each case has five warmups and 240 measured blocks per run, with every permutation of five programs twice. Each observation starts a new process. The prepared measurement includes synchronization after input preparation. The process measurement includes launch, input, computation, output and exit. Both studies together scheduled 122,500 launches including warmups, excluding separate correctness checks. The 95% bounds use paired log ratios, Bonferroni tails, and the wider envelope from resampling single blocks and groups of six. Both runs and both execution orders must agree on direction.

## Isolated costs

The [2,176 conditions](prefix_batches.csv) deliberately oversample early exits. A count of favorable conditions cannot predict application speed.

| Conditions | Control | Faster | Open | Slower |
| --- | --- | ---: | ---: | ---: |
| Earlier 1,616 | Prior Kern | 364 | 1,244 | 8 |
| Added 560 | Prior Kern | 200 | 344 | 16 |
| All | Prior Kern | 564 | 1,588 | 24 |
| All | Bounds-checked libc | 268 | 747 | 1,161 |

Of the 564 improvements, 562 were in offsets 64 through 127. Eight regressions were earlier than 64 and 16 were at or beyond 128. The worst confirmed slowdown by geometric mean across placements was 10.9% for 2,048 comparisons of 33,131 bytes differing at 128. The worst loss to libc was 29.5 times its time for one 8,241-byte search hitting at 128. The control can reuse the host's CPU selection.

Of the [previous 149 regressions](byte_dispatch.csv), 29 conditions improved against the immediately preceding helper, 119 stayed open and one got slower again. This comparison does not establish recovery against the older baseline. Of the previous 126 gains, 25 improved further and 101 were open. An earlier prototype without the shorter cached branch had nine confirmed regressions in already classified searches on the original grid. Consolidating the short comparison tails also hurt the 33 to 64 byte range in exploratory runs. That variant was discarded.

The [helper runner](prefix_batches.py) and [timed loop](prefix_batches.c) use the [same controls and naming](two_fields.md#costs-in-isolated-helpers) as before. The added edge rows vary the first position from 0 through 193 at five new lengths. They cover one, four and 2,048 calls plus searches forced to each completed decision. Times include answer checks and the timer. Each batch uses warm buffers, a fresh feature byte unless specified, and randomized offsets. Both slot orders and the identical control ran at the process and prepared offsets. Columns A1, A2, B1 and B2 give ratios in those four distinct placements, with lower values favoring Kern. Six warmups and 60 measured blocks balance the six program orders. The direction test uses 112,000 paired block resamples with simultaneous 95% bounds per batch family. Agreement in all four placements and an inconclusive identical control are required. There is no adjustment across families.

## Reproduction and limits

Prior Kern was built from 6fc4506. Helper measurements used that tree with the runtime change. Program measurements used 0209c73 with the same change. The ordinary Kern executables matched across those candidate builds. Both helpers occurred exactly once in each corresponding program, including the two-field programs. The public helper runner regenerated the six measured probe binaries and schedules byte for byte.

The Intel Core i9-14900HX host was on AC in performance mode. Trials used logical CPU 10 at low priority. Throttle counters increased. The observer also reported CPU pressure during program runs and GPU throttling during some captures. No samples were dropped for load. Process sampling can miss short jobs. Energy, independent replication and other CPUs remain unverified.

Run from this revision on Linux x86-64 with AVX2 enabled, the CPU benchmark dependencies, NumPy and offline Cargo inputs. Set CPU to a permitted logical CPU. Use a fresh directory on disk. Local samples may include process information.

```sh
mkdir -p build
study=$(mktemp -d "$PWD/build/prefix.XXXXXXXX")
mkdir "$study/prior" "$study/tmp"
export TMPDIR="$study/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
git archive 6fc4506 | tar -xf - -C "$study/prior"
make -j1 -C "$study/prior" cross
make -j1 cross
for module in byte_prefix two_fields
do
    python3 -B -m "evaluation.micro.$module" "$study/$module" --prior "$study/prior/kern-cross" --collect "$CPU"
    python3 -B -m "evaluation.micro.$module" "$study/$module" --prior "$study/prior/kern-cross"
done
python3 -B -m evaluation.micro.prefix_batches "$study/byte_prefix" "$study/batches" --prior "$study/prior" --collect "$CPU"
python3 -B -m evaluation.micro.prefix_batches "$study/byte_prefix" "$study/batches" --prior "$study/prior"
```

The commands without a collection flag validate the local captures and recompute the summaries. Replaying an old observation requires its local artifacts.
