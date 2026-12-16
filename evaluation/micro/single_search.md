# A single byte search can skip CPU detection

On one x86-64 laptop the optimized Metal Lang program finished 19 of 27 prepared searches faster than the previous compiler's program. The individual runs measured 7.3% to 17.5% less time on those inputs. The other eight results were inconclusive. **All 27 whole-process comparisons with prior Metal Lang remained inconclusive.** These are development measurements outside the scored suite.

## When the compiler can help

The [program](kernels.kn) reads a packet in a loop. When input ends, it calls a procedure and returns. That procedure can search once. Reading the next chunk and searching the completed packet cannot happen on the same trip back to the loop guard.

The [parser](../../src/task.s) counts searches that can reach a loop back edge, including calls in the guard. It drops the contribution of an arm that always returns when considering later statements. The [compiler](../../src/task_native.s) also tracks whether each procedure searches, directly or through an earlier procedure. Two such uses in any one procedure disqualify the task, even on mutually exclusive paths. Optimized standalone x86-64 tasks can use the higher threshold only when no repeat is possible. Worker callbacks, streams and network modules retain the normal threshold.

In the [earlier implementation](search_window.md), an 8 KiB miss could execute three CPUID instructions and XGETBV after about 2 KiB. The [Rust source](../../bench/rust/src/bin/micro.rs) used an iterator that compiled to a scalar byte loop. The [C programs](kernels.c) called memchr, which could reuse libc's CPU selection. The prepared binaries in this study match those earlier Rust and C images byte for byte.

The [helper](../../native/task/runtime.s) still checks the same bounds and validates all features before entering AVX2. The compiler changes the immediate of one length comparison before sealing the image. For a fresh single search through 128 KiB, it keeps using SSE2. Above that size the previous path still applies. A completed or partially completed CPU decision from an earlier comparison keeps its usual meaning. A preliminary sweep found that staying on SSE2 for every length slowed some misses at 512 KiB and 1 MiB. The [ABI](../../native/task/abi.md#forward-byte-search) and [verification notes](../../docs/verification.md#checked-slices) cover the thresholds and proof limits.

Three instruction bytes and the CRC-32C trailer differed in each program. The helper stayed at 991 bytes. Process and prepared programs stayed at 12,352 and 12,658 bytes. On the study build the compiler itself grew from 321,984 to 322,288 bytes and the cross compiler from 334,464 to 335,240 bytes, including debug information. Compile time and memory effects remain unmeasured.

The measurements used the compiler changes on top of `f5abde5`. Rebuilding the candidate on `8bcecea` after the CLI and WebAssembly changes produced the same two program images byte for byte. The study retains the original compiler digests.

## Program results

The [paired results](single_search.json) compare the candidate with the Metal Lang compiler from `f5abde5`, two C builds and Rust. The measurement tools retain the historical image key `Kern` for Metal Lang and `Prior` for the control. Positions start at zero. Lower ratios favor the candidate. Each interval is simultaneous across inputs and peers in its run.

| Prepared miss | Run 1 time ratio to prior Slop | Run 2 time ratio to prior Slop |
| ---: | ---: | ---: |
| 8,192 B | 0.841 [0.798, 0.887] | 0.843 [0.801, 0.890] |
| 32,768 B | 0.852 [0.790, 0.903] | 0.857 [0.818, 0.896] |
| 65,536 B | 0.898 [0.828, 0.965] | 0.882 [0.844, 0.922] |
| 131,072 B | 0.913 [0.863, 0.970] | 0.922 [0.886, 0.962] |
| 131,073 B | 1.015 [0.963, 1.097] | 1.005 [0.966, 1.047] |

| Mode and peer | Faster | Open | Slower |
| --- | ---: | ---: | ---: |
| Prepared, prior Slop | 19 | 8 | 0 |
| Prepared, GCC C | 27 | 0 | 0 |
| Prepared, Clang C | 25 | 2 | 0 |
| Prepared, Rust | 26 | 1 | 0 |
| Process, prior Slop | 0 | 27 | 0 |
| Process, three external peers | 81 | 0 | 0 |

All three open prepared comparisons against external programs were above 128 KiB. They were a hit at offset 3,019 against Rust, a 131,073-byte miss against Clang, and a hit at 147,133 in 199,391 bytes against Clang. An open result leaves the direction uncertain.

The [follow-up](single_controls.json) used fresh lengths, offsets and keys. All eight hits in the extended region and all eight misses improved against both copies of the older program. Four earlier hits and four searches above the cutoff stayed open. All 48 comparisons of identical binaries stayed open. This is a local replication on the same hardware.

## Repeated calls and the rejected change

The first experiment used a 4 KiB search prefix for all long searches, including repeated ones. The [4,806 conditions](wider_prefix.csv) had 683 gains, 3,954 open results and 169 regressions against `78bc198`. The largest confirmed slowdown was 5.19% for 16 searches in 131,072 bytes at offset 2,971. Batches of 3, 4 and 16 searches accounted for 145 regressions. Those batches can pay for both extra SSE2 work and later detection. Libc won 3,471 conditions. This version was rejected.

The [repeat check](repeated_search.py) compiles tasks with 2, 3, 4, 16, 128 and 2,048 calls. Both modes emitted byte-identical programs with prior and current Metal Lang in all 12 comparisons. Seven inputs per build included the worst case above, for 168 checked executions. That demonstrates unchanged code for these programs. It does not establish equal time for arbitrary tasks.

The [single-search helper results](single_batches.csv) use the actual specialized helper and restrict the workload to one search. The grid covers 13 lengths, including both sides of the 128 KiB boundary. Each input runs a single fresh search, a search without storage, a comparison followed by a search, the reverse order, and a search between two preceding comparisons and one following comparison.

| Peer | Faster | Open | Slower |
| --- | ---: | ---: | ---: |
| Prior Slop | 331 | 374 | 0 |
| Bounds-checked libc | 3 | 111 | 591 |

For an 8,192-byte miss a fresh search took 10.3% of the previous Metal Lang time but 140.1% of libc time. At 131,073 bytes and a hit at 2,081, a fresh search still took 18.57 times libc time. These ratios use the geometric mean of four code placements. Startup costs and input handling help explain why program and isolated helper comparisons can point in different directions.

## Method and limits

The [runner](single_search.py) checks each answer and exit status. A process trial includes startup, I/O and exit. A prepared trial includes synchronization after input preparation. Each of two schedules uses five warmups and 240 measured blocks, covering each permutation of five programs twice. The [analysis](two_fields.py) takes the wider envelope of 95% simultaneous intervals from resampling single blocks and groups of six. Both runs and both order medians must agree. The primary study used 132,300 launches including warmups. The follow-up used 58,800 prepared launches with three copies of the candidate and two of the baseline. It requires the same direction against both baseline copies and open results against both identical copies.

The [helper runner](prefix_batches.py) checks outputs on warm buffers with randomized offsets, reversed code slots and a duplicate control. Six warmups and 60 measured blocks balance all six orders. The direction must hold in both slot orders at the process and prepared offsets with an inconclusive identical control. Each family uses 112,000 paired block resamples and Bonferroni tails. There is no correction across families or across studies. Inputs concentrate near the thresholds. Counts do not predict an application's workload.

These runs used logical CPU 10 on one Intel Core i9-14900HX laptop, on AC in performance mode and at low process priority. The observer recorded CPU pressure, rising throttle counts, intermittent I/O pressure and a GPU throttle warning during a helper run. Other local work continued. No observations were discarded for system load. Short processes may escape sampling. Independent replication, energy and other CPUs remain open.

## Reproduction

Run from the revision containing this study on Linux x86-64 with AVX2, the offline benchmark toolchains and NumPy. Set CPU to an available logical CPU. The following commands keep temporary data in a new build directory. Keep raw process records local.

```sh
mkdir -p build
study=$(mktemp -d "$PWD/build/single.XXXXXXXX")
mkdir "$study/prior" "$study/tmp"
export TMPDIR="$study/tmp" CARGO_BUILD_JOBS=1 OPENBLAS_NUM_THREADS=1
git archive f5abde5 | tar -xf - -C "$study/prior"
make -j1 -C "$study/prior" slop-cross
make -j1 slop-cross
python3 -B -m evaluation.micro.single_search "$study/run" --prior "$study/prior/slop-cross" --collect "$CPU"
python3 -B -m evaluation.micro.single_search "$study/run" --prior "$study/prior/slop-cross" --controls --collect "$CPU"
python3 -B -m evaluation.micro.prefix_batches "$study/run" "$study/helpers" --prior "$study/prior" --single --collect "$CPU"
python3 -B -m evaluation.micro.prefix_batches "$study/run" "$study/helpers" --prior "$study/prior" --single
python3 -B -m evaluation.micro.repeated_search --prior "$study/prior/slop-cross"
```

Omit the collection option to replay local samples. For the rejected wider prefix, extract two separate archives of `78bc198` and apply the [experiment patch](history/wider_prefix/run.patch) to the candidate with `patch -p1`. Build both with `make -j1 cross`. From the patched tree follow the [previous program and helper commands](search_window.md#methods-and-reproduction) using the unmodified archive as the prior tree. The patch adds 1,340 conditions and fresh orders to the previous extended grid.
