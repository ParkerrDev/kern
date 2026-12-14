# Public CPU operations in Kern

[The task](kernels.kn) implements all eight operations in the [KERNMIC1 protocol](README.md). The [runner](candidate.py) supplies the operation as the first argument and a single binary request on standard input. Kern decodes the packet, validates the ranges, performs the operation and returns the status byte and payload. It never receives a case identifier, recipe, seed or expected result.

The [tail call revision](../evidence/micro-tails.json) reproduced all 103 replies per target and all ten executable images. These runs cover native x86-64 and AArch64 under QEMU.

The [name index revision](../evidence/micro-names.json) reproduced all 103 replies per target and the same ten executable images. The CPU timings below still refer to the earlier compiler. The [new measurements](../../docs/measurements.md#build-scaling) time compilation separately.

The [optimized run](../evidence/micro-edges.json) returned all 103 expected replies on native x86-64 and emulated AArch64. Only x86-64 is timed. The [rebuild check](rebuild.py) reproduced all ten programs and tested another 2,097 inputs per ordinary executable.

The [order checker](../evidence/micro-order.json) and [paired recursion](../evidence/micro-bits.json) revisions reproduced the earlier [vector comparison images](../evidence/micro-lex.json). The core CPU and repeated comparison tables below use the new compiler against that earlier vector build. Sorting, map and decimal pattern studies retain their [original builds and sizes](../../docs/pattern-programs.csv).

## Paired CPU comparison

[Raw trials](../../bench/micro-edges.json.gz) · [Intervals](../../bench/micro-edges-intervals.json) · [CSV](../../docs/cpu-results.csv) · [Programs and tools](history/edges-images.json) · [Runner](compare.py)

On the 1 MiB comparison with a different final byte, the whole-process time ratio to previous Kern was 1.008 [0.923, 1.098]. Prepared time was 0.926 [0.579, 1.451]. Both intervals include equality. The [repeated calls](#repeated-byte-comparison) exercise warm buffers and reuse a CPU decision.

The [current task](kernels.kn) and [previous task](history/lex/kernels.kn) have identical source. The [x86-64 comparison](../../native/task/abi.md#byte-comparison) can now cover medium slices with a pair of overlapping windows and an optional middle check. The ordinary x86-64 executable grew 280 bytes to 9,888. The 9,576-byte AArch64 image stayed identical.

For **prepared 1 MiB inputs**, each number divides Kern time by baseline time using the geometric mean of paired ratios. Brackets show the simultaneous 95% interval. Below 1 favors Kern. An interval containing 1 leaves the difference unresolved. The [complete table](../../docs/cpu-results.csv) includes all three sizes and both timing methods.

| Operation | Previous Kern | Rust | C (GCC) | C (Clang) |
| --- | ---: | ---: | ---: | ---: |
| byte_scan | 0.871 [0.450, 1.736] | 0.143 [0.093, 0.218] | 0.764 [0.378, 1.442] | 0.919 [0.469, 1.690] |
| byte_copy | 0.940 [0.789, 1.131] | 0.879 [0.753, 1.049] | 0.919 [0.760, 1.127] | 0.930 [0.766, 1.114] |
| byte_compare | 0.926 [0.579, 1.451] | 0.986 [0.558, 1.722] | 1.053 [0.662, 1.638] | 1.080 [0.718, 1.632] |
| integer_parse | 1.065 [0.865, 1.293] | 0.344 [0.292, 0.409] | 0.472 [0.392, 0.568] | 0.479 [0.399, 0.580] |
| checked_add_loop | 0.912 [0.511, 1.595] | 0.837 [0.477, 1.532] | 0.665 [0.433, 1.020] | 0.842 [0.539, 1.351] |
| modular_add_loop | 0.689 [0.384, 1.189] | 1.012 [0.608, 1.764] | 0.764 [0.437, 1.326] | 0.802 [0.422, 1.385] |
| stable_sort | 0.982 [0.806, 1.196] | 0.335 [0.276, 0.386] | 0.670 [0.565, 0.777] | 0.594 [0.494, 0.703] |
| hash_map_lookup | 1.010 [0.836, 1.250] | 1.047 [0.847, 1.245] | 0.920 [0.758, 1.101] | 1.106 [0.890, 1.328] |

All 48 intervals against previous Kern included equality. Across the 24 whole-process requests, 22 intervals favored Kern against Rust, 21 against GCC and 21 against Clang. On prepared requests, three favored Kern against Rust, two against GCC and three against Clang. All other intervals included equality. These counts describe this public sample only.

### Program size

The [program inventory](../../docs/cpu-programs.csv) covers each whole source file and exact ordinary x86-64 executable. Counts include comments and whitespace with o200k_base. Formatting the current program left all four target and profile binaries unchanged.

| Program | Source tokens | With kernfmt | ELF bytes |
| --- | ---: | ---: | ---: |
| Kern | 1,106 | 1,287 | 9,888 |
| Previous Kern | 1,106 | 1,287 | 9,608 |
| Rust | 2,444 | | 516,088 |
| C (GCC) | 1,829 | | 16,664 |
| C (Clang) | 1,829 | | 16,680 |

Formatting Kern adds 181 tokens and preserves the ordinary executable bytes. The formatted task used 542 fewer tokens than the shared C source. Both C builds use the same source. The ELF sizes include the files as built without extra stripping. Rust uses Cargo's release defaults. The Rust and C executables require an ELF interpreter and exclude shared library bytes. Kern emits standalone executables. Runtime and library source, memory, dependency files, prompts, failed attempts, proofs and repairs are outside these counts. Total agent effort and comparable release sizes remain unmeasured.

### Experiment

The [builder](images.py) compiled the two Kern tasks with their respective optimized assembly compilers, [Rust](../../bench/rust/src/bin/micro.rs) in the locked release profile and [C](kernels.c) with GCC and Clang at C17 -O3. The C programs use libc for searching, comparison and copying. Rust uses safe slices and checked signed accumulation. All sort by stable byte passes and use linear probing for lookup. Their storage strategies, allocation and standard libraries differ. These are comparisons of concrete implementations on a shared Intel Core i9-14900HX Linux machine. Tool versions and binary digests are in the record. The rustc and cargo command hashes identify the local launchers.

The [timing harness](measure.py) launches one child per request, using fresh anonymous memory files for the three standard streams. It requires a successful exit, empty error stream and exact output bytes. No oracle work is timed. Every ordinary binary passed 103 public vectors and 362 extra probes. Each instrumented binary also passed the 322 successful requests. A rejected envelope can return before instrumentation.

* **Whole process** measures from immediately before spawn until the parent reaps the child. This includes input, preparation, the operation, serialization and exit. These executables have no timing markers.
* **Prepared inputs** uses separate binaries with two pipe exchanges. After reading, validating and copying the operands, the program signals readiness. The parent starts the clock, releases the child and stops on receipt of its completion marker before allowing output. Times include signaling, scheduling, dispatch, scratch allocation, page faults, computation and reply construction. No overhead is subtracted. Especially for 64 bytes, communication may dominate. These numbers do not measure instruction latency. Per-process CPU and peak RSS counters are retained for diagnostics only. The launcher can affect the reported high-water mark.

The 24 untransformed public core requests cover eight operations and three sizes. Seed 20261213 shuffles their 48 timing combinations and each combination's five programs in every block. We kept all three warmup blocks (720 launches) separate from all 30 measured blocks (7,200 launches). [Analysis](../stats/timings.py) uses nearest-rank medians and 10,000 bootstrap draws of paired log ratios, seed 20261212, with Bonferroni tails over all 192 intervals. With this many cells, the extreme bootstrap quantiles have coarse resolution. Repeated runs on shared hardware can move the intervals.

Replay the stored files without building any executables. For fresh runs, the ordinary CPU comparison uses the checkout compiler. The supplemental sort, map and decimal studies rebuild the pinned cross compiler for the measured revision automatically. They check each executable, input and tool against the recorded identities. Their new plans include the rebuild script. The [original collectors](history/lex) remain available for digest verification. The compiler contains a debug path, so byte-identical reconstruction requires the same build directory as the recorded run.

A fresh collection needs Linux x86-64, a built kern-cross, GCC, Clang, and the locked Rust dependencies in Cargo's offline cache.

```sh
python3 -B -m evaluation.micro.compare
make kern-cross
cargo fetch --locked --manifest-path bench/rust/Cargo.toml
python3 -B -m evaluation.micro.compare --out build/new-cpu
python3 -B -m evaluation.micro.compare --replay build/new-cpu
```

The [rebuild check](rebuild.py) also requires the recorded toolchains and formatter. It matches all ten program digests and rechecks the output streams. It tries all 256 byte values in each of eight decimal positions, final-byte ranges, full-size decimal replies and repeated map keys, and overflow at the end of long sums. The [inventory](footprint.py) uses the repository's token benchmark environment.

```sh
make fmt
python3 -B -m evaluation.micro.rebuild build/verify-cpu
.venv/bin/python -B -m evaluation.micro.footprint build/verify-cpu --check
```

The default replay checks the recorded tool and image identities against the frozen set, regenerates requests, checks replies, reconstructs the order and recomputes all intervals. Fresh collections record their own tool and image identities. The public cases informed tuning. None of these measurements qualifies for M1 or X-C-RUNTIME. The full 47-case family, independent baselines and evaluation, withheld inputs and required native hardware remain open.

### Stable sort by key pattern

[Raw trials](../../bench/lex-sort.json.gz) · [Intervals](../../bench/lex-sort-intervals.json) · [Both clocks](../../docs/sort-keys.csv) · [Runner](ordering.py) · [Replay checks](test_ordering.py)

Each request has 131,072 eight-byte records with a 32-bit unsigned key and a unique, nonmonotone tag. The expected output concatenates the records in each known key rank, preserving arrival order. It must agree with the independent stable sort oracle before timing. Each launch must return every byte in order.

Shuffled, ascending and descending inputs use distinct keys spanning the 32-bit range. The sparse pattern varies only the outer two bytes across 4,096 keys. The two-key pattern mixes zero and the maximum key equally. The last row has decreasing groups of four equal keys. Simply reversing that input would reverse each tie.

| Prepared 1 MiB | Previous Kern | Rust | C (GCC) | C (Clang) |
| --- | ---: | ---: | ---: | ---: |
| Shuffled | 0.928 [0.811, 1.034] | 0.720 [0.633, 0.807] | 0.853 [0.779, 0.937] | 0.868 [0.767, 0.967] |
| Two bytes vary | 1.002 [0.894, 1.117] | 0.602 [0.548, 0.656] | 0.759 [0.689, 0.842] | 0.748 [0.663, 0.826] |
| Two keys | 0.981 [0.873, 1.107] | 0.722 [0.637, 0.813] | 0.851 [0.767, 0.952] | 0.995 [0.905, 1.085] |
| All equal | 0.997 [0.814, 1.210] | 0.272 [0.228, 0.312] | 0.486 [0.372, 0.627] | 0.484 [0.414, 0.558] |
| Ascending | 1.013 [0.818, 1.266] | 0.159 [0.128, 0.195] | 0.186 [0.157, 0.217] | 0.191 [0.163, 0.225] |
| Descending | 1.032 [0.849, 1.265] | 0.148 [0.121, 0.177] | 0.180 [0.148, 0.215] | 0.180 [0.148, 0.213] |
| Reverse with ties | 0.950 [0.859, 1.047] | 0.678 [0.593, 0.781] | 0.855 [0.753, 0.962] | 0.890 [0.813, 0.977] |

Both Kern builds use the same sort. All 14 comparisons between them included equality. All 14 comparisons with Rust and 22 of 28 with the C programs favored Kern. Six comparisons with the C programs were inconclusive, including both clocks on the two-key input against Clang.

The [ten programs from the vector comparison study](history/lex-images.json) ran in randomized order with seed 205387, three warmup blocks and 30 measured blocks. The [timing method](#experiment) gives 210 warmup and 2,100 measured launches with a separate family of 56 simultaneous 95% intervals. These are public exploratory inputs. The two profiles on both targets also run the seven requests as [correctness checks](../../tests/micro_candidate.py).

Choose **Stable sort by key pattern** on the [benchmark page](../../docs/index.html#benchmarks). Run `python3 -B -m evaluation.micro.ordering` to replay or add `--out build/new-sort` for a fresh directory with the pinned tools.

### Map query patterns

[Raw trials](../../bench/lex-queries.json.gz) · [Intervals](../../bench/lex-queries-intervals.json) · [Both clocks](../../docs/map-queries.csv) · [Runner](map_workloads.py) · [Replay checks](test_map_workloads.py)

The public 1 MiB input alternates one hit with one miss per record. Its distinct even keys have different starting buckets. The odd misses land in empty buckets. This study uses the same ten executables but makes every miss start in an occupied bucket. The first three rows keep all inserted pairs and starting slots fixed. Only the high bit of the query key changes to select hits and misses.

Each request inserts 65,536 pairs, then runs 131,072 queries. The last three rows shuffle equal numbers of hits and misses. **Replacements** writes each of 4,096 keys 16 times. **Collisions** inserts 16 distinct keys in each of 4,096 starting buckets. The expected response follows directly from the final input position of each key. The dictionary oracle must agree before timing.

Both clocks favored Kern against the three external programs on all misses, mixed queries and replacements. All hits and collisions remained unresolved. The two Kern builds use the same map code. All ten intervals between them included equality. Every comparison includes reply construction.

| Prepared 1 MiB | Previous Kern | Rust | C (GCC) | C (Clang) |
| --- | ---: | ---: | ---: | ---: |
| All hits | 1.060 [0.888, 1.282] | 1.044 [0.874, 1.208] | 0.950 [0.782, 1.147] | 1.071 [0.882, 1.284] |
| All misses | 1.034 [0.875, 1.197] | 0.708 [0.623, 0.805] | 0.599 [0.525, 0.685] | 0.671 [0.574, 0.774] |
| Mixed | 0.905 [0.774, 1.060] | 0.738 [0.635, 0.857] | 0.637 [0.537, 0.743] | 0.804 [0.682, 0.937] |
| Replacements | 1.007 [0.870, 1.175] | 0.747 [0.659, 0.841] | 0.761 [0.648, 0.884] | 0.832 [0.718, 0.960] |
| Collisions | 0.972 [0.802, 1.195] | 0.987 [0.822, 1.185] | 0.953 [0.807, 1.154] | 0.975 [0.805, 1.212] |

Both clocks share a separate family of 40 simultaneous 95% intervals. Seed 348179 controls the requests and randomized launch order. The [same timing method](#experiment) gives 150 warmup and 1,500 measured launches. This exploratory study uses only public inputs.

Select **Map queries by pattern** on the [benchmark page](../../docs/index.html#benchmarks). Run `python3 -B -m evaluation.micro.map_workloads` to replay. Use `--out build/new-queries` for a fresh directory with the pinned toolchains. The [differential tests](../../tests/micro_candidate.py) also run the five requests on both targets in each profile.

### Repeated byte comparison

[Raw batches](../../bench/edges-batch.json.gz) · [Intervals](../../bench/edges-batch-intervals.json) · [CSV](../../docs/compare-batches.csv) · [Program identities](history/edges-batch.json) · [Replay tests](test_lex_batch.py)

At **256 bytes**, the new helper took 21.7% less time for a middle mismatch, 13.7% less for a last-byte mismatch and 10.0% less for equal inputs than the previous helper. The early mismatch was unresolved. Against checked glibc the equal case took 4.0% less time. The last-byte ratio of 0.978 [0.954, 1.002] leaves that case unresolved.

Five cases took longer than before. The 64-byte equal and last-byte cases rose 5.0% and 3.2%. A middle mismatch at 4,093 or 4,096 bytes cost 3.2% more. A final mismatch at 4,096 bytes cost 2.1% more. The other 28 comparisons to previous Kern were unresolved. Against checked glibc, 28 intervals favored Kern, two favored glibc (last byte at 4,093 and 4,096) and six included equality.

The table shows equal buffers. The interactive [benchmark page](../../docs/index.html#benchmarks) and CSV also cover a difference at byte four, the middle or the last byte. Median times divide batch time by calls. Ratios use paired geometric means. The 95% intervals are simultaneous over the 72 comparisons in this study alone.

| Input | Kern ns/call | Kern / previous Kern | Kern / checked glibc |
| --- | ---: | ---: | ---: |
| 8 B | 1.83 | 0.997 [0.966, 1.022] | 0.712 [0.686, 0.739] |
| 16 B | 1.83 | 0.994 [0.932, 1.080] | 0.750 [0.713, 0.808] |
| 31 B | 2.10 | 1.014 [0.966, 1.082] | 0.839 [0.797, 0.890] |
| 64 B | 2.47 | 1.050 [1.026, 1.077] | 0.897 [0.855, 0.937] |
| 256 B | 4.31 | 0.900 [0.872, 0.930] | 0.960 [0.937, 0.990] |
| 4,093 B | 49.26 | 1.033 [0.995, 1.101] | 1.027 [0.998, 1.055] |
| 4 KiB | 49.64 | 1.013 [0.990, 1.036] | 1.007 [0.980, 1.032] |
| 64 KiB | 1,035.66 | 1.007 [0.987, 1.023] | 0.912 [0.901, 0.926] |
| 1 MiB | 21,958.71 | 0.978 [0.923, 1.023] | 0.925 [0.894, 0.958] |

The [runner](lex_batch.py) rebuilds both ordinary Kern programs and requires the exact helper bytes to occur once in each. The new helper occupies 1,191 bytes, up from 913. The [call loop](lex_batch.c) supplies the same arguments indirectly to each function. Two small adapters place the length and cache address into Kern registers. The C wrapper checks both ranges, calls the host glibc `memcmp` and normalizes its sign. The measurements include these costs. They do not isolate libc or instruction latency.

Every batch starts with an empty dispatch byte. Input setup, the final byte-for-byte input checks and oracle construction are outside the timer. Every call must return the correct sign and a successful status. The two input offsets vary independently from 0 through 63. Blocks alternate operand order. A second difference of the opposite sign follows the first when space permits. Each batch repeats until about 32 MiB of prefix bytes per operand, capped at 262,144 calls.

Seed 805373 determines the inputs, order and offsets. Each of three warmup and 30 measured blocks covers all 36 inputs and three functions. The 3,564 batch observations include 324 warmups. No result from this public exercise counts toward acceptance.

```sh
python3 -B -m evaluation.micro.lex_batch
python3 -B -m evaluation.micro.lex_batch --rebuild
python3 -B -m evaluation.micro.lex_batch --out build/new-comparisons
```

### Repeated byte search

This separate study compares the cached scanner and its predecessor, both from before the native sort. It retains the original compiler pins and definitions of previous and current Kern.

[Raw batches](../../bench/lanes-batch.json.gz) · [Intervals](../../bench/lanes-batch-intervals.json) · [CSV](../../docs/scan-batches.csv) · [Binary identities](history/lanes-batch.json) · [Runner](scan_batch.py)

On a 1 MiB miss, the new scanner took **21.9% less time than previous Kern** and **10.3% less time than the glibc wrapper**. All 12 comparisons favored Kern against its previous scanner. Against glibc, ten favored Kern. The two 4 KiB comparisons with a final hit or no match were unresolved. In the [previous study](../../bench/seek-batch.csv), glibc led on seven cases.

Each batch starts with a fresh zero dispatch byte. The timed loop includes the first CPU feature check when the input requires it. Subsequent calls in that batch can reuse the decision. The identical argument setup passes a sixth register to all three functions. Only the new helper uses it. The five input arguments, data, offsets and number of calls follow the original plan.

Each time in the third column is the median batch time divided by calls per batch. Ratios use the geometric mean of the 30 paired time ratios. Brackets give simultaneous 95% intervals across these 24 comparisons. The three match positions are the fourth byte, the final byte and no match.

| Input | Match | Kern ns/call | Kern / previous Kern | Kern / glibc |
| --- | --- | ---: | ---: | ---: |
| 64 B | early | 1.37 | 0.863 [0.854, 0.885] | 0.605 [0.599, 0.619] |
| 64 B | last | 2.03 | 0.654 [0.644, 0.664] | 0.672 [0.659, 0.683] |
| 64 B | absent | 2.28 | 0.679 [0.671, 0.687] | 0.723 [0.698, 0.747] |
| 4 KiB | early | 1.37 | 0.856 [0.853, 0.860] | 0.601 [0.597, 0.605] |
| 4 KiB | last | 27.69 | 0.622 [0.600, 0.643] | 1.002 [0.964, 1.038] |
| 4 KiB | absent | 27.31 | 0.611 [0.585, 0.636] | 0.997 [0.959, 1.035] |
| 64 KiB | early | 1.37 | 0.853 [0.838, 0.868] | 0.601 [0.593, 0.610] |
| 64 KiB | last | 490.54 | 0.538 [0.522, 0.564] | 0.911 [0.892, 0.939] |
| 64 KiB | absent | 489.22 | 0.539 [0.521, 0.565] | 0.897 [0.867, 0.928] |
| 1 MiB | early | 1.37 | 0.852 [0.836, 0.867] | 0.601 [0.594, 0.609] |
| 1 MiB | last | 7,819.50 | 0.773 [0.757, 0.799] | 0.871 [0.842, 0.905] |
| 1 MiB | absent | 7,835.00 | 0.781 [0.755, 0.825] | 0.897 [0.871, 0.942] |

The [runner](scan_batch.py) extracts the previous and current x86-64 helpers and requires each byte sequence to occur exactly once in its pinned whole-process executable. It links these bytes into the same shared object as the glibc `memchr` wrapper. All three receive the same capacity, start, length and key. The wrapper checks the arguments and returns the same absolute end offset on a miss. A volatile function pointer keeps each call indirect. The timed loop checks every returned index. The runner checks the input again after timing.

Seed 298419 fixes input generation, case order, starting offsets from 0 to 63 and program order. Each of three warmup and 30 measured blocks includes every case and program. Early matches use 262,144 calls. Other cases read 16 MiB per batch, from 262,144 calls on 64-byte inputs down to 16 calls at 1 MiB. Clocks include the batch call, loop and result checks. Repeated queries can train branch prediction and reuse cached data. The glibc measurement includes a wrapper and library dispatch. This is a shared-host diagnostic, separate from whole-program results and scoring.

Replay with `python3 -B -m evaluation.micro.scan_batch`. Use `--seek` for the [previous trials](../../bench/seek-batch.json.gz) and [intervals](../../bench/seek-batch-intervals.json). Add `--rebuild` to verify the native helpers and library on the recorded toolchain. Use `--out build/new-scans` to collect into a new directory after building `kern-cross`. Select **Repeated byte search** on the [site](../../docs/index.html#benchmarks) for either comparison.

### Decimal field widths

[Raw trials](../../bench/lex-widths.json.gz) · [Intervals](../../bench/lex-widths-intervals.json) · [Both clocks](../../docs/decimal-widths.csv) · [Runner](decimals.py) · [Replay checks](test_decimals.py)

The main 1 MiB parsing fixture pads each line to 16 bytes including LF. To see what happens without padding, we used the same ten binaries and held the number of integers fixed at 49,152. Every field uses ordinary decimal notation followed by LF. The input size varies from 215,708 to 1,007,616 bytes. Every successful payload is 393,216 bytes.

* **Short** draws uniformly from -999 through 999.
* **Counter** increases from 0 through 49,151.
* **Mixed widths** chooses 1 through 19 digits uniformly, then a positive magnitude of that width within signed range and a random sign.
* **Full range** samples the entire signed 64-bit range uniformly.
* **Near limits** alternates the minimum and maximum, moving each one unit inward after each pair.

The table shows prepared Kern time divided by baseline time. The simultaneous 95% intervals apply to this separate family of 40 comparisons.

| Input | Previous Kern | Rust | C (GCC) | C (Clang) |
| --- | ---: | ---: | ---: | ---: |
| Short | 1.111 [0.961, 1.340] | 0.552 [0.497, 0.614] | 0.856 [0.759, 0.997] | 0.834 [0.760, 0.915] |
| Counter | 0.965 [0.832, 1.123] | 0.641 [0.540, 0.778] | 0.818 [0.697, 0.975] | 0.713 [0.607, 0.861] |
| Mixed widths | 0.937 [0.830, 1.032] | 0.436 [0.375, 0.500] | 0.664 [0.579, 0.758] | 0.620 [0.553, 0.697] |
| Full range | 1.006 [0.901, 1.132] | 0.407 [0.352, 0.465] | 0.735 [0.612, 0.885] | 0.741 [0.632, 0.879] |
| Near limits | 0.957 [0.813, 1.124] | 0.377 [0.333, 0.429] | 0.594 [0.506, 0.707] | 0.584 [0.509, 0.658] |

The two Kern programs share the parser. All ten comparisons between them included equality. Across this separate study, all 30 comparisons with external programs favored Kern.

The [runner](decimals.py) creates the expected binary output from the original integers and checks agreement with the byte oracle before timing. Seed 880819 determines the streams and randomized launch order. Three warmup blocks precede 30 measured blocks of 50 launches each. The two clocks and interval method follow the [main experiment](#experiment). No observations are pooled with that experiment. The host is shared, and absolute timings from separate runs can differ.

Replay with `python3 -B -m evaluation.micro.decimals`. To repeat collection with the recorded toolchains and exact compiler build, use `python3 -B -m evaluation.micro.decimals --out build/new-widths`. Select **Decimal fields by width** under **Input set** on the [benchmark page](../../docs/index.html#benchmarks) to switch clocks and baselines.

### Earlier comparisons

The first vector comparison build took 6.4% longer than checked glibc at 256 equal bytes and 13.1% longer for a final mismatch. Replay its [repeated calls](../../bench/lex-batch-results.csv) with `python3 -B -m evaluation.micro.lex_batch --lex` and its [CPU study](../../bench/micro-lex-results.csv) with `python3 -B -m evaluation.micro.compare --lex`. The [program inventory](../../bench/micro-lex-programs.csv), [raw comparison trials](../../bench/lex-batch.json.gz) and [raw CPU trials](../../bench/micro-lex.json.gz) retain their original baselines.

The [first packed sort build](history/radix/kernels.kn) reduced prepared 1 MiB sorting time by 42.6% against the task implementation. Whole-process time fell 17.0%. Replay the [trials](../../bench/micro-radix.json.gz) and [intervals](../../bench/micro-radix-intervals.json) with `python3 -B -m evaluation.micro.compare --radix`. Its [CPU results](../../bench/micro-radix-results.csv), [programs](../../bench/micro-radix-programs.csv), [key patterns](../../bench/radix-sort.csv), [map queries](../../bench/radix-queries.csv) and [field widths](../../bench/radix-widths.csv) remain available.

The [cached search build](history/lanes/kernels.kn) used the earlier task sort. The prepared 1 MiB sort ratio against GCC was 1.150 [0.947, 1.340]. Replay with `python3 -B -m evaluation.micro.compare --lanes`. The [trials](../../bench/micro-lanes.json.gz), [intervals](../../bench/micro-lanes-intervals.json), [table](../../bench/micro-lanes-results.csv), [programs](../../bench/micro-lanes-programs.csv), [map](../../bench/lanes-queries.csv) and [decimal](../../bench/lanes-widths.csv) tables are preserved.

The [direct lookup revision](history/probe/kernels.kn) took 18.8% less prepared time than Clang on shuffled queries. Its [map trials](../../bench/probe-queries.json.gz), [field trials](../../bench/probe-widths.json.gz), [CPU trials](../../bench/micro-probe.json.gz) and [intervals](../../bench/micro-probe-intervals.json) remain available. Use `--probe` to replay them with the corresponding runners.

The [strided insertion revision](history/gather/kernels.kn) took 1.163 times Clang's prepared time [1.024, 1.347] with mixed queries. See the [map trials](../../bench/gather-queries.json.gz), [map intervals](../../bench/gather-queries-intervals.json), [map table](../../bench/gather-queries.csv), [CPU trials](../../bench/micro-gather.json.gz), [intervals](../../bench/micro-gather-intervals.json), [CPU table](../../bench/micro-gather-results.csv), [programs](../../bench/micro-gather-programs.csv) and [width study](../../bench/gather-widths.csv). Rebuild with `python3 -B -m evaluation.micro.rebuild build/verify-gather --gather`. Pass `--gather` to the comparison, field width and map runners for the archived studies.

The [byte search revision](history/seek/kernels.kn) used scalar map updates. Prepared map lookup took 1.252 times Rust's time [1.015, 1.507] on the 1 MiB case. See the [raw trials](../../bench/micro-seek.json.gz), [intervals](../../bench/micro-seek-intervals.json), [table](../../bench/micro-seek-results.csv), [programs](../../bench/micro-seek-programs.csv) and [width study](../../bench/seek-widths.csv). Rebuild with `python3 -B -m evaluation.micro.rebuild build/verify-seek --seek` and replay with `python3 -B -m evaluation.micro.compare --seek`.

The [stream parser](history/fields/kernels.kn) reduced prepared time on 1 MiB of fixed-width decimal lines by 31.1% against the scalar parser. Its whole-process change remained unresolved. See the [raw trials](../../bench/micro-fields.json.gz), [intervals](../../bench/micro-fields-intervals.json), [table](../../bench/micro-fields-results.csv), [programs](../../bench/micro-fields-programs.csv) and [width study](../../bench/fields-widths.csv). Rebuild with `python3 -B -m evaluation.micro.rebuild build/verify-fields --fields` and replay with `python3 -B -m evaluation.micro.compare --fields`.

The [table checks](check_tables.py) compare all 1,920 archived CPU rows, 56 earlier sort rows, 160 earlier map rows and the 280 earlier [width rows](../../bench/decimal-widths.csv) with replayed trials. They check the medians, paired ratios, interval bounds, sizes, block counts and scoring flags. They also match the source and executable digests for all 50 archived program entries. Run `python3 -B -m unittest evaluation.micro.test_compare evaluation.micro.test_decimals evaluation.micro.test_ordering evaluation.micro.test_map_workloads`.

The [single-field parser](history/decimal/kernels.kn) reduced prepared 1 MiB parsing time by 54.3% against the map program. Its [raw trials](../../bench/micro-decimal.json.gz), [intervals](../../bench/micro-decimal-intervals.json), [results](../../bench/micro-decimal-results.csv), [inventory](../../bench/micro-decimal-programs.csv), [image hashes](history/decimal-images.json) and [functional run](../evidence/micro-decimal.json) are preserved. Replay with `python3 -B -m evaluation.micro.compare --decimal` or rebuild with `python3 -B -m evaluation.micro.rebuild build/decimal-cpu --decimal`. Replay the [width trials](../../bench/decimal-widths.json.gz) with `python3 -B -m evaluation.micro.decimals --decimal`. See [Decimal.lean](../../proofs/Decimal.lean) and [single-field tests](../../tests/decimal_fields.py).

The [map program](history/maps/kernels.kn) replaced the probing loop and occupancy array with a [bounded map](../../docs/tasks.md#bounded-maps). It saved 131,056 bytes of reserved storage. The 1 MiB whole-process map trial took 9.7% less time than the slice program. Prepared lookup was unresolved. Its [raw trials](../../bench/micro-maps.json.gz), [intervals](../../bench/micro-maps-intervals.json), [results](../../bench/micro-maps-results.csv), [inventory](../../bench/micro-maps-programs.csv), [image hashes](history/maps-images.json) and [functional run](../evidence/micro-maps.json) are preserved. See [Probing.lean](../../proofs/Probing.lean), [Map32.lean](../../proofs/Map32.lean) and [map tests](../../tests/maps.py). Replay with `python3 -B -m evaluation.micro.compare --maps` or rebuild with `python3 -B -m evaluation.micro.rebuild build/map-cpu --maps`.

The [slice program](history/slices/kernels.kn) replaced three loops with [checked comparison and reductions](../../docs/tasks.md#checked-slice-operations). The [previous CPU trial](../../bench/micro-slices.json.gz), [intervals](../../bench/micro-slices-intervals.json), [results](../../bench/micro-slices-results.csv), [inventory](../../bench/micro-slices-programs.csv), [image hashes](history/slices-images.json) and [functional run](../evidence/micro-slices.json) preserve this step. Prepared 1 MiB comparison, signed sum and modular sum took 60.2%, 65.6% and 53.2% less time than their handwritten predecessors. See the [slice model](../../proofs/Slices.lean), [arithmetic model](../../proofs/Micro.lean) and [protected tests](../../tests/slices.c). Replay with `python3 -B -m evaluation.micro.compare --slices` or rebuild with `python3 -B -m evaluation.micro.rebuild build/slice-cpu --slices`.

The [preceding trial data](../../bench/micro-fold.json.gz), [intervals](../../bench/micro-fold-intervals.json), [complete table](../../bench/micro-fold-results.csv) and [program sizes](../../bench/micro-fold-programs.csv) cover the [handwritten loops](history/fold/kernels.kn) against their [predecessor](history/pool/kernels.kn). That revision introduced packed decimal groups, packed records, stable radix passes only for varying key bytes and sign tests for checked addition. [Both targets](../evidence/micro-fold.json) returned the same 103 replies. The optimized images grew from 8,816 to 9,344 bytes on x86-64 and from 12,192 to 12,984 bytes on AArch64.

Replay the earlier data with `python3 -B -m evaluation.micro.compare --fold`. To [reconstruct the previous cross compiler](../builds/prior_compiler.py) and repeat its byte checks use `python3 -B -m evaluation.micro.rebuild build/old-cpu --fold`. This requires the same checkout path and toolchains for identical compiler debug sections. The validation checks the original runner hashes using the [archived scripts](history/fold) and the input hashes recorded at the time.

## Earlier functional runs

The [work sharing build](../evidence/micro-pool.json) matched the previous two kernel binaries byte for byte and returned all 103 expected replies on each target.

The [list induction build](../evidence/micro-seq.json) reproduced the prior optimized executables and all 103 replies on native x86-64 and emulated AArch64.

The [argument scanner run](../evidence/micro-scan.json) matched all 103 replies on each target. The optimized executable grew from 8,675 to 8,816 bytes on x86-64 and from 11,976 to 12,192 bytes on AArch64.

The [natural induction revision](../evidence/micro-induction.json) retained the optimized kernel binaries and reproduced all 103 replies on each target.

The [loop check revision](../evidence/micro-stream.json) matched all 103 replies on each target and preserved both optimized kernel binaries. These unchanged programs give regression coverage. [Targeted tests](../../tests/shift_registers.py) cover the new instructions.

The [checked SIMD compiler](../evidence/micro-vector.json) reproduced the preceding optimized kernel binaries on x86-64 and AArch64. All 103 replies per target matched. [Separate loop tests](../../tests/vector.py) exercise the new vector instructions.

The [optimized profile run](../evidence/micro-optimized.json) matched 103 replies across all 30 public cases on each target. The x86-64 executable shrank from 8,979 to 8,675 bytes. The AArch64 executable shrank from 14,088 to 11,976 bytes. Those checks used QEMU for AArch64. To repeat the run, build `kern-cross` and use `python3 -B -m evaluation.micro.candidate build/optimized-kernels --emulate --opt` with a fresh output directory. [The previous runner](history/rotation/candidate.py) records the original command without the new option.

The [loop rotation run](../evidence/micro-rotation.json), [integer layout compiler run](../evidence/micro-layouts.json), [standalone run with session support](../evidence/micro-session.json), [conditional proof compiler run](../evidence/micro-axioms.json), [call and index run](../evidence/micro-calls.json), [register reuse run](../evidence/micro-registers.json), [scalar run](../evidence/micro-scalars.json) and [word run](../evidence/micro-words.json) cover 30 BS-MICRO cases and 103 replies per target. The 24 core inputs each have a second, transformed request. The six boundary cases supply the remaining 55 requests. All replies matched the existing byte oracle on Linux x86-64 and under AArch64 user-mode emulation. The receipt identifies both images, the compiler, emulator, source, runner, case recipes, requests and replies.

With loop rotation, constant division and direct word reads, the same source compiled to 8,979 bytes on x86-64 and 14,088 bytes on AArch64, down from 9,155 and 14,352 bytes. All request and response digests matched the preceding run.

## Reproduce

Run from the repository root on Linux x86-64. Use a new directory each time. Leave off `--emulate` for the host alone. The two-target run requires `qemu-aarch64-static`.

```sh
make solver kern-cross
python3 -B -m evaluation.micro.candidate build/micro-public --emulate
python3 -B -m evaluation.micro --suite BS-MICRO --check build/micro-public/x86_64
python3 -B -m evaluation.micro --suite BS-MICRO --check build/micro-public/aarch64
make micro-test
```

The extra tests exercise invalid headers, unsigned offsets above the signed limit, 16-byte alignment residues, overflow ordering, duplicate keys and the largest decimal output. The offline replay regenerates the expected replies and checks every stored digest.

## Implementation limits

Each operand has a separate 1 MiB region aligned to a 16-byte boundary in task storage. The task rejects larger operands with status 4. Its input buffer reserves one extra byte to detect trailing data. Valid decimal output needs at most four bytes per input byte. Only a successful request writes a payload. Parsing checks the final LF before the first number, checks each field’s syntax before its signed bound and waits for the entire stream to pass before storing any words. The negative limit allows one more unit than the positive limit.

The checked sum rejects the first overflowing signed prefix, even if later words would cancel it. The modular sum uses eight unsigned lanes and folds the remaining words in order. The [earlier implementation](../evidence/micro-loops.json) used two 32-bit halves. The replay requires identical requests, results and fixture identities across both runs. The [stable sort](../../docs/verification.md#stable-record-sorting) moves full records between the work and reply buffers, skipping constant key bytes. Ordered input can be copied directly. Only strictly decreasing keys allow unconditional reversal. The map selects a power of two from 512 through 131,072 slots. Load is at most one half. Linear probing starts at the low bits of each key, preserving the prescribed collision bucket. Repeated insertions replace earlier values before any lookups run. Every query key comes from a 32-bit field. The two queries use a signed fallback of -2^32. Its low half is zero and its arithmetic right shift by 32 gives -1. A hit shifts to zero and keeps the stored value in the low half. The task adds one to each high half to get the tag. If both values are negative it skips both stores, relying on the fresh zero-initialized reply buffer of a single-request process. Otherwise it writes two five-byte records.

These checks cover public functionality. Input decoding, allocation, serialization, process startup and emulation make this harness unsuitable for isolated kernel timings. The six BS-ASM cases have separate ABI and machine-code obligations. The independent adapter review, held-out instances, native AArch64 runs, qualified baselines and scoring remain open.
