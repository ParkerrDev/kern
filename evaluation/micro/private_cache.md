# A private CPU feature byte for Metal Lang

A standalone x86-64 task without workers has only one writer to its CPU feature byte. Metal Lang can update that byte with a store. On one laptop this helped 125 of 636 helper conditions with a fresh decision for each operation sequence. **All 48 program comparisons with prior Metal Lang were inconclusive.** The measurements cover public development inputs. The scored results remain open.

## What the machine runs

The [C source](kernels.c) calls memchr and memcmp. The prepared GCC binary calls memchr at 0x156e and Clang at 0x154a. The local glibc 2.44 memchr resolved to __memchr_avx2 at offset 0x175ec0 in libc. Its loop at 0x175fc0 compares four 32-byte vectors, combines the masks with three OR instructions and tests one mask per 128 bytes. It can reuse a CPU decision across calls. The [Rust iterator](../../bench/rust/src/bin/micro.rs) compiled to a scalar byte loop for the search.

The [Metal Lang helpers](../../native/task/runtime.s) initially use SSE2 and share a feature byte. The [previous optimization](single_search.md) already delayed detection through 128 KiB for eligible single searches. A miss in the first 128 bytes could still execute a locked write even if the caller never needed AVX2.

The [compiler](../../src/task_native.s) now specializes both helpers in standalone optimized x86-64 tasks without workers. It replaces each of three conditional updates with a two-byte NOP and a plain store, keeping the addressing byte. It replaces each of two final exchanges with a store to the same address. The old exchanged value was dead. The feature tests, checked ranges and thresholds are unchanged. Workers and network modules retain the synchronized instructions. Streams reject these operations. The [ABI](../../native/task/abi.md#forward-byte-search) and [verification notes](../../docs/verification.md#checked-slices) cover the assumptions.

Both measured programs changed in 14 instruction bytes and their CRC-32C seal. Their sizes stayed at 12,352 and 12,658 bytes. The study cross compiler gained 60 text bytes and grew from 335,352 to 335,584 bytes including debug information. Compilation time and memory effects remain open. The [repeat check](private_repeats.py) also compared 12 builds with 2 to 2,048 searches and checked 168 executions. It rejects changes outside the five instruction sites and seal.

## Results

Each [program](private_cache.py) ran 12 inputs for each of byte search and byte comparison. Process times include startup, I/O and exit. Prepared times include synchronization after input preparation. These [program intervals](private_cache.json) combine two schedules. The historical image key `Kern` denotes Metal Lang and `Prior` denotes the compiler from `c41664f`. The candidate used the same native sources as that version with the cache change, built after the site update at `35ec7f3`.

| Workload | Faster | Open | Slower |
| --- | ---: | ---: | ---: |
| Process against prior Slop | 0 | 24 | 0 |
| Prepared against prior Slop | 0 | 24 | 0 |
| Process against GCC C, Clang C and Rust | 72 | 0 | 0 |
| Prepared against GCC C | 24 | 0 | 0 |
| Prepared against Clang C | 23 | 1 | 0 |
| Prepared against Rust | 15 | 9 | 0 |

The [helper runner](prefix_batches.py) compared extracted instructions against prior Metal Lang and bounds-checked libc. The [timer](prefix_batches.c) checks every answer. Each operation sequence uses a search (`s`), comparison (`c`), both orders (`cs`, `sc`), two comparisons followed by a search and another comparison (`ccsc`), or a search without cache storage (`null`). The 106 length and position pairs emphasize transition points. A first position equal to the length means a miss or equal inputs.

| Helper conditions | Faster than prior Slop | Open | Slower | Faster than libc | Open | Slower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Reset before each sequence](history/private_cache/fresh.csv) | 125 | 511 | 0 | 71 | 118 | 447 |
| [Time one sequence](history/private_cache/once.csv) | 2 | 634 | 0 | 11 | 311 | 314 |
| [Share state across four sequences](history/private_cache/repeat.csv) | 0 | 636 | 0 | 35 | 174 | 427 |
| [Rejected wider loop, reset each time](history/private_cache/pair.csv) | 22 | 572 | 42 | 101 | 81 | 454 |

The reset run times 4 to 64 independent dispatch states on the same warm inputs. Each target pays for the reset inside the timed region. This isolates the early updates without repeating the clock calls. It does not model starting a new process. The single-sequence run includes ten cases where duplicate code showed a timing difference. Those cases remain open. All identical controls in the other runs were inconclusive.

With a fresh decision, a 256-byte search that hit at 128 took 74.2% of prior Metal Lang time and 119.5% of libc time. The ratios are geometric means across four placements. A large deficit remains when several calls exhaust the two deferrals. At length 4,096 with the first difference and match at 128, the reset `ccsc` sequence took 39.99 times libc time. Its search can pay for CPU detection after the two comparisons.

An earlier screen tried [checking two SSE2 groups together](history/private_cache/paired.patch). A repeat with the reset protocol produced the rejected row above. It added 136 bytes and made some early matches slower. A 131,073-byte search without storage that hit at 217 took 17.0% longer. This implementation is outside the shipped compiler.

## How to read the evidence

Each program schedule has five warmups and 240 measured blocks. Every order of five programs appears twice in the measured blocks. The [program analysis](two_fields.py) requires both schedules and both order medians to agree. It uses the outer bounds of simultaneous 95% intervals from individual blocks and groups of six.

Each helper condition uses six warmups and 60 measured blocks, balancing six permutations. Each of two program placements runs in both code slot orders plus a duplicate control. The [analysis](copy_intervals.py) draws 112,000 paired block resamples with Bonferroni tails over both peers and all inputs in each operation family. CSV columns a1 and a2 are the original placements, b1 and b2 the reversed placements. Low and high are the outer endpoints across placements. The [decision](copy_positions.py) requires one direction across all four and an inconclusive duplicate control. There is no correction across families or studies. Open leaves the direction unresolved. Counts do not predict application speed.

The runs used logical CPU 10 on an Intel Core i9-14900HX laptop on AC in performance mode, under low scheduling and I/O priority. All 24 helper captures recorded an increase in a throttle counter. Eight flagged CPU pressure and one flagged I/O pressure. A program run flagged GPU throttling. Other work continued. No timings were removed for load. Three system observations per helper capture cannot attribute every short event. Other processors, energy, independent replication and acceptance scoring remain open.

## Replay

The [archive](history/private_cache/samples.xz) contains 117,600 program launches and 3,022,272 helper timings including warmups. The first two lines are checked numerical program records. Subsequent little-endian triples encode elapsed nanoseconds in scheduled order. The [receipts](history/private_cache/receipts.json) pin original sample hashes, probes, schedules and the host libc. The [offline replay](private_replay.py) reconstructs each helper sample file and verifies its digest before recomputing the tables. Local process inventories stay private. The program resource fields are unscored.

Run the following from this revision with Python and NumPy.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.private_replay
```

For new captures, use Linux x86-64 with AVX2 and the offline benchmark toolchains. Set CPU to an available logical CPU. Keep local captures in a new directory.

```sh
mkdir -p build
d=$(mktemp -d "$PWD/build/private.XXXXXXXX")
mkdir "$d/prior" "$d/tmp"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
git archive c41664f | tar -xf - -C "$d/prior"
make -j1 -C "$d/prior" slop-cross
make -j1 slop-cross
python3 -B -m evaluation.micro.private_cache "$d/private" --prior "$d/prior/slop-cross" --collect "$CPU"
python3 -B -m evaluation.micro.private_repeats "$d/repeats" --prior "$d/prior/slop-cross"
for mode in fresh once repeat; do
    source="$d/private"
    if test "$mode" = repeat; then source="$d/repeats/4"; fi
    python3 -B -m evaluation.micro.prefix_batches "$source" "$d/$mode" --prior "$d/prior" --cache "$mode" --collect "$CPU"
    python3 -B -m evaluation.micro.prefix_batches "$source" "$d/$mode" --prior "$d/prior" --cache "$mode"
done
```

For the rejected variant, extract another archive of `c41664f`, apply the [patch](history/private_cache/paired.patch) there with `patch -p1`, and copy this revision's evaluation directory over its evaluation directory. In that tree rebuild the cross compiler, run the program command with a separate output directory, then use that output as the source for both helper commands with mode `fresh` and destination `$d/pair`. The rejected comparison uses only the extracted helpers. To export the four local studies together run `python3 -B -m evaluation.micro.private_replay --export "$d" "$d/export"`.
