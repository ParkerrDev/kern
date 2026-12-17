# Levenshtein distance

[Interactive results](https://metal-lang.org/#distance) · [Medians](../../docs/levenshtein-words.csv) · [Samples and intervals](../../bench/distance-words.json) · [Build samples](../../bench/distance-word-builds.json) · [Kern source](blocks.kn)

How many single-byte insertions, deletions and substitutions turn one word into another? Each program reads ASCII words from argv and prints one decimal distance per line, in input order for every pair of indices i < j. The checker computes Myers bit vectors with unbounded Python integers. Before timing the new word programs, a second implementation uses the [Wagner-Fischer recurrence](distance.kn) to check the full output on both lists. Every timed program must match the complete byte stream. Failed commands, missing samples and mismatched output stop the run.

| Pinned input | Words | Unordered pairs | DP cells | Distance sum |
| --- | ---: | ---: | ---: | ---: |
| [input.txt](https://github.com/bddicken/languages/blob/48fce55eef1aab3d88cbc969ae0824d6fca31fcc/levenshtein/input.txt) | 88 | 3,828 | 227,982,515 | 1,454,164 |
| [levenshtein-words.txt](https://github.com/bddicken/languages/blob/48fce55eef1aab3d88cbc969ae0824d6fca31fcc/levenshtein/levenshtein-words.txt) | 72 | 2,556 | 44,238,515 | 554,324 |

The interactive race starts with the larger list. Both runs use the unordered pairs from [xlab's gist](https://gist.github.com/xlab/6cad629efa6b6a8bb611913e535a5210). The [upstream suite](https://github.com/bddicken/languages/tree/48fce55eef1aab3d88cbc969ae0824d6fca31fcc/levenshtein) has different protocols, including a legacy run in both directions and a timed function with warmups. We measure complete CLI processes. The clips do not establish an identical host or timing protocol. Keep their reported times separate from this experiment.

## Same algorithm, two implementations of the inner loop

[Myers results](../../docs/levenshtein-myers.csv) · [Scalar results](../../docs/levenshtein-rows.csv) · [All launches](../../bench/distance-methods.json) · [Runner and schedule](methods.py)

The homepage opens with seven programs that use the same direction rule and 64-bit Myers algorithm. Switch to scalar rows to compare the two implementations that update one cell at a time. Both methods are outside the Language Index. A result labeled ASM x86-64 describes one handwritten loop with a C driver. Metal also runs as x86-64 machine code.

For the Myers control, the runner moves the inner loop of [oriented.c](oriented.c) to a separate object. It links the exact same driver object once with the [assembly loop](stripe.s) and once with the extracted C loop. This tenth build isolates the loop change and stays out of the seven-program display. The ordinary C build keeps the function together. C++ compiles that same source as C++20.

Each of two sessions visits both lists, reversing list order in the second session. On each list, all ten builds get a warmup and 20 timed blocks. Within each ten-block cycle each build occupies every position once and follows each other build once. Every launch must print the reference output. Before timing, a separate 325-pair check includes empty words, duplicates and lengths around 64-bit boundaries up to 1,024 bytes.

The race shows each program's median across 40 timings per list. Research counts first finishes within the same block and reports the median of paired time ratios, which can differ from a ratio of medians. All timings include process launch, setup and output. Two lists on one shared host cannot establish a general ordering. Inspect the host warnings alongside the results.

## Earlier mixed field

[All 22 programs](../../docs/levenshtein-field.csv) · [Individual measurements](../../bench/distance-field.json) · [Runner](field.py) · [Earlier film results](../../docs/levenshtein-film.csv)

This is a comparison of **programs that may choose different algorithms**. It has no weight in the [matched Language Index](https://metal-lang.org/leaderboard). All 22 entries run in three shuffled rounds on each list. The 132 complete outputs must match the oracle byte for byte. Medians include process launch through exit. Three samples give a rough ordering, especially on a shared host.

The assembly entry combines a [C driver](driver.c) with a [handwritten x86-64 loop](distance.s). It computes one cell at a time. [Metal](oriented.kn), [C](oriented.c), C++, Rust, Pomarlang and Kova use bit vectors and select a direction for each pair. C++ compiles the C program in C++20 mode. Metal emits x86-64 instructions too. Neither program represents a limit on what that instruction set can do.

### Earlier four-program control

The [control](control.py) adds [scalar Metal](distance.kn) to the assembly, C and Metal binaries from the full field. The two Metal builds use the same compiler and flags. Each list gets one warmup per program and 12 measured runs. In each cycle of four runs per program, each entry appears once at every position and follows each other entry once within a block. The runner checks every answer, including warmups.

For lengths m and n, the scalar method visits m × n cells. With 64-bit blocks, choose the smaller of ceil(m / 64) × n and ceil(n / 64) × m. Those are different units of work, not instruction counts. On 88 words that gives 227,982,515 cells or 3,662,775 block updates. On 72 words it gives 44,238,515 cells or 723,831 block updates. Compare the two scalar programs and the two bit-vector programs separately. Even then buffering and memory layout can differ.

[Current medians and limitations](https://metal-lang.org/research#assembly) · [Raw control blocks](../../bench/distance-control.json) · [Compiler versions and field samples](../../bench/distance-field.json)

Use the [field toolchains](../leaderboard#repeat-the-experiment), the pinned solver, the Rust benchmarks built in release mode and the [pinned inputs](inputs.py). From a clean Linux x86-64 checkout, choose an available logical CPU and run the following commands.

```sh
make kern
.venv/bin/python -m evaluation.distance.field --cpu 4
.venv/bin/python -m evaluation.distance.methods --cpu 4 build/methods.json
cp build/methods.json bench/distance-methods.json
make site
make site-check
```

Use a clean checkout and a fresh output path for each repeat. The full field automatically collects the four-program control. The separate method run verifies its retained binaries against those records before timing. To repeat just the control with the same retained binaries, run `.venv/bin/python -m evaluation.distance.control`. Any change to the field receipt invalidates the old control.

## Pair direction

[Nine implementations](../../docs/levenshtein-oriented.csv) · [Raw trials](../../bench/distance-oriented.json) · [Kern](oriented.kn) · [C](oriented.c) · [Rust](../../bench/rust/src/bin/oriented.rs)

Choosing the direction of each pair cut Kern's paired elapsed time by 16.7% on 88 words and 25.4% on 72 words compared with the previous buffered program. C and Rust also benefited. Kern had the lowest observed median elapsed time on each list, but the simultaneous intervals comparing Kern with C and Rust all include equality. Neither list establishes a winner among the three.

### Choosing the direction

`pairdist` measures byte edits between each unordered pair of command-line arguments. Give it up to 128 arguments of at most 1,024 bytes each. Duplicate or empty arguments are valid. With a pinned solver available, try this from the checkout root.

```sh
make pairdist
build/pairdist kitten sitting kitten
```

The three lines are `3`, `0` and `3`. The first argument pairs with every later argument, then the second with every later argument, and so on. The program validates lengths before publishing answers.

The inner loop updates a block of 64 columns at once. For a pattern of length m and a text of length n it runs `ceil(m/64) * n` times. With 65 bytes against 64, one direction takes 128 updates and the other takes 65. Reversal preserves edit distance. Each program picks the lower count and keeps input order on a tie. This minimizes block updates. It leaves per-pair setup, cache traffic, branches and output costs outside the estimate.

| Words | Pairs | Reversed | Equal work | Original updates | Selected updates |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 88 | 3,828 | 2,485 | 330 | 4,273,139 | 3,662,775 |
| 72 | 2,556 | 1,493 | 66 | 961,139 | 723,831 |

A pattern's masks are built once. All comparisons selecting that pattern run together. For zero-based indices i below j, the result goes into slot `j*(j-1)/2+i` regardless of direction. The complete upper triangle holds 8,128 two-byte results in 16,256 bytes. A separate pass prints the answers in the original order.

### What was checked

Kern checks seven laws and impossibility claims along with the helper contracts and arithmetic obligations. The selector takes two work counts. For distinct indices exactly one call wins, it cannot choose a higher count, and ties go to the earlier index. The index function is symmetric, puts valid pairs in range and prevents collisions between distinct sorted pairs. Its invalid-input sentinel is outside the table. Three of the 36 solver queries establish that the preconditions have witnesses. The other 33 must return `unsat`.

The [Lean model](../../proofs/PairDistance.lean) reverses edit alignments by exchanging insertions and deletions and reversing each substitution. It constructs a minimum from the standard recurrence and proves equality of minimum costs in both directions. Replacing aligned bytes and inserting or deleting the rest gives an upper bound of 1,024 edits for valid inputs. The model proves that a 16-bit unsigned integer preserves every such minimum. It also checks selection, the triangular address formula and bounds. All 21 theorems replay with `leanchecker` without axiom dependencies. Neither the model nor the helper contracts prove that every machine instruction implements these definitions or that the 64-bit recurrence computes an optimal alignment.

The [differential tests](../../tests/pair_distance.py) check 10,900 distances per executable across six builds. They compare both Kern profiles on native x86-64 and emulated AArch64 with C and Rust on x86-64, using an unbounded-integer oracle and a separate dynamic programming matrix for small inputs. On each target the optimized helpers choose the correct direction for all 1,050,625 ordered combinations of lengths from 0 to 1,024. An instrumented build exposes the chosen order, address and update count for every one of 8,128 pairs. The tests also check overlong input, empty batches, source maps, six rejected proof mutations, preservation of the prior executable and cache invalidation after each failure.

### Reading the race

* **Kern, C and Rust** choose a direction and batch output. Kern uses the same stripe code as the previous buffered source. Rust reuses its row storage and clears the relevant slice on each comparison.
* **Fixed** uses the corresponding new result layout and output code but always works in input order. The [runner](oriented.py) generates each fixed control from the measured source. Kern retains the address proofs and omits the unused work selector. Compare each new program with its fixed control to isolate the effect of scheduling.
* **Prior** rebuilds the three earlier programs. All three reproduce the [previous executable bytes](../../bench/distance-scan.json). Earlier Rust also differed in its output buffering and initialization. Its total change includes those effects.

The [runner](oriented.py) shuffled all nine programs within each of two warmup and 30 measured blocks on each list. Every timed invocation on logical CPU 4 started a fresh process. All 576 outputs matched the pinned byte streams. The study also rebuilt all nine programs in 32 shuffled blocks with the destination removed and checked both lists after each of those 288 builds. It used seed 781529 for runtime and 781530 for builds. Builds inherited the shared host's full affinity. The Rust dependency was prebuilt. The CSV gives the 15th sorted value of each set of 30 measured trials. Times include launch through exit.

Each entry below divides the first program's elapsed time by the second's. The paired geometric means and simultaneous 95% intervals use 10,000 bootstrap draws and a Bonferroni correction across 16 elapsed comparisons. CPU time and build time have separate families of 16 and eight comparisons. Shared laptop load was uncontrolled. All these measurements are exploratory.

| Programs | 88 words | 72 words |
| --- | ---: | ---: |
| Kern / Kern fixed | 0.832 [0.759, 0.910] | 0.700 [0.605, 0.785] |
| Kern / Kern prior | 0.833 [0.748, 0.911] | 0.746 [0.677, 0.818] |
| C / C fixed | 0.860 [0.793, 0.931] | 0.728 [0.654, 0.805] |
| C / C prior | 0.868 [0.787, 0.943] | 0.837 [0.746, 0.935] |
| Rust / Rust fixed | 0.797 [0.750, 0.836] | 0.735 [0.676, 0.797] |
| Rust / Rust prior | 0.554 [0.530, 0.574] | 0.361 [0.327, 0.394] |
| Kern / C | 0.963 [0.881, 1.054] | 0.923 [0.822, 1.033] |
| Kern / Rust | 1.014 [0.958, 1.092] | 0.935 [0.860, 1.011] |

### Cost of the proofs

The Kern program grew from 3,536 to 4,888 bytes. The current C and Rust executables are 14,528 and 382,456 bytes. Complete source counts were 1,276 tokens for Kern, 911 for C and 1,259 for Rust using `o200k_base`. Only Kern includes source laws. Source size excludes prompts, repairs and failures.

A fresh compiler process for the new Kern program took 64.21 ms at p50 compared with 1.41 ms previously. The paired build ratio was 44.30 [39.05, 47.71]. The fixed Kern control still checks the triangular table and took 63.09 ms. Kern divided by C was 0.4811 [0.4042, 0.5544] and by Rust was 0.1665 [0.1526, 0.1806]. The 100-fold build target remains open.

A [separate run](../../bench/distance-reuse.json) compares a check followed by a build of the identical file. Each pair starts with either two compiler processes or one new [compiler session](../../docs/session.md) with an empty cache. Every session checks all 36 queries, then reuses the successful transcript after verifying that the complete context still matches. The [client](reuse.py) verifies the executable hash and a separate batch of distances after each pair. It measures from outside the compiler through receipt of the build reply, including the supervisor launch in the pair time and excluding shutdown and output validation. The two warmup and 30 measured blocks used seed 539213. The ratios use a separate three-comparison family.

| Stage | Two processes, p50 ms | Session, p50 ms | Session / two processes |
| --- | ---: | ---: | ---: |
| Check | 38.923 | 41.303 | 1.0126 [0.8707, 1.1901] |
| Build after check | 45.880 | 1.206 | 0.0282 [0.0248, 0.0323] |
| Complete pair | 81.578 | 43.123 | 0.5032 [0.4294, 0.5908] |

### Replay and collect

Use the [word comparison dependencies](#repeat-the-word-comparison), the local solver from `make solver`, Lean 4.34.0 with `leanchecker` and `qemu-aarch64-static`. Replay the archives from the checkout root.

```sh
make distance-oriented-test
python3 -B -m evaluation.distance.oriented
python3 -B -m evaluation.distance.reuse
make distance-test
```

To repeat the timings with the same toolchain, use new output paths. The runner verifies the original images and launcher against the pinned run. The session client requires the same compiler, solver and output image as the archived nine-program study, plus a Linux read lease on the solver. The movie uses the archived 88-word run. Rebuilding it requires the canvas and FFmpeg setup below.

```sh
make prepare-comparison
CC=clang .venv/bin/python -B -m evaluation.distance.oriented --cpu 4 --out build/my-race.json
python3 -B -m evaluation.distance.reuse --out build/my-pairs.json
make distance-oriented-video
```

## Argument scanning

[Medians](../../docs/levenshtein-scan.csv) · [Trials](../../bench/distance-scan.json) · [Earlier run](../../bench/distance-scan-initial.json)

With 88 words, buffered Kern took 12.031 ms at the median, behind C at 11.505 ms and ahead of the previous Kern at 12.418 ms and Rust at 18.697 ms. The paired estimates put Kern 4.1% ahead of the previous compiler and 4.1% behind C. With 72 words, the medians were 3.052 ms for Kern, 3.004 ms for C, 3.172 ms for the previous Kern and 6.610 ms for Rust. On that list the intervals overlap equality against both the previous compiler and C.

The same [buffered](buffered.kn) and [direct](blocks.kn) sources ran under both compilers with `--opt`. The new compiler [scans arguments in blocks](../../docs/tasks.md#argument-scanning) and shortens some x86-64 instructions. These timings combine both changes and include output. The frozen control reproduces the [previous binaries](../../bench/distance-induction.json). The first run preceded the addition of recoverable argument errors. Its six executable hashes match the repeat. Its buffered ratios against the previous Kern were 0.955 [0.914, 1.017] and 0.941 [0.882, 1.024] respectively.

Each entry divides the first program's elapsed time by the second's. The shared x86-64 Linux host ran all launches on CPU 4. Seed 641043 determined the order of two warmups and 30 measured blocks for each list, for 384 launches in all. Each family uses geometric means of paired ratios with simultaneous 95% intervals from 10,000 paired bootstrap draws and a Bonferroni correction.

| Programs | 88 words | 72 words |
| --- | ---: | ---: |
| Kern scan / Scan direct | 0.628 [0.599, 0.654] | 0.528 [0.494, 0.559] |
| Kern scan / Prior stream | 0.959 [0.931, 0.995] | 0.959 [0.913, 1.010] |
| Kern scan / Prior direct | 0.612 [0.594, 0.632] | 0.476 [0.452, 0.498] |
| Kern scan / C (u64) | 1.041 [1.007, 1.077] | 1.032 [0.991, 1.071] |
| Kern scan / Rust (u64) | 0.629 [0.591, 0.662] | 0.462 [0.438, 0.485] |
| Scan direct / Prior direct | 0.975 [0.932, 1.028] | 0.901 [0.846, 0.961] |
| Prior stream / Prior direct | 0.638 [0.620, 0.658] | 0.496 [0.461, 0.531] |

The separate warm build family covers 192 launches including warmups. Buffered Kern divided by the prior compiler was 1.01603 [0.94788, 1.10248], by C 0.01177 [0.01089, 0.01284] and by Rust 0.00403 [0.00386, 0.00422]. Direct Kern divided by the prior compiler was 1.08407 [0.99352, 1.22858]. The Rust to Kern warm build ratio was 248.21, with a simultaneous 95% interval of 236.86 to 259.21. This single prepared workload cannot establish a clean build or suite-wide target.

The buffered executable grew from 3,396 to 3,536 bytes on x86-64 and from 3,804 to 4,020 bytes on AArch64. Direct output grew from 3,020 to 3,160 and from 3,308 to 3,524 bytes respectively. The [differential check](../../tests/word_distance.py) compared 10,900 distances per executable across 38 builds and checked rejection of oversized inputs. AArch64 checks used emulation. To repeat the x86-64 study run `make distance-scan DISTANCE_FLAGS="--cpu 4"`. Use `make distance-scan-video` to render the archived results.

## Repeating one argument

The [isolated task](argument.kn) copies the same argument 32,768 times, prints the accumulated byte count, then writes the final copy. The [runner](arguments.py) checks both outputs and the exit status on every launch. The two compilers and launcher match the distance comparison. Seed 735301 shuffles the four lengths and compiler order within two warmups and 30 measured blocks, for 256 processes. Timings include startup and exit.

| Argument bytes | Kern median, ms | Prior median, ms | Kern / prior |
| ---: | ---: | ---: | ---: |
| 8 | 0.495 | 0.538 | 0.987 [0.915, 1.055] |
| 64 | 0.426 | 1.276 | 0.350 [0.316, 0.423] |
| 256 | 0.821 | 3.754 | 0.222 [0.209, 0.234] |
| 4096 | 4.855 | 37.226 | 0.145 [0.127, 0.165] |

The four paired intervals use the same simultaneous method. They include equality for eight bytes. For longer inputs the new compiler reduced elapsed time. The repetition amplifies scanning and copying costs. It does not predict a typical CLI speedup. Run `python3 -B -m evaluation.distance.arguments` to check the [archive](../../bench/argument-scan.json) or add `--out build/argument-repeat.json` to collect a new trace after building the distance compilers.

## Loop checks

[Medians](../../docs/levenshtein-stream.csv) · [Trials and intervals](../../bench/distance-stream.json) · [Loop rules](../../docs/tasks.md#checked-shifts-and-loop-versioning)

Moving invariant checks out of the loop had mixed results. On 88 words, buffered Kern took a median 14.75 ms against 14.65 ms with the preceding compiler. The paired interval includes no change. On 72 words, the medians were 3.65 and 3.81 ms. The paired estimate gives a 10.2% reduction, with a wide interval. The earlier compiler had a 26.30 ms run in block 26. All samples were retained. For direct output the 72-word reduction was 4.5%, with no clear change on 88 words.

As a follow-up, we checked process CPU time (user plus system) for the same launches. Block 26 used 4.04 ms of CPU time during those 26.30 ms of elapsed time. Buffered Kern's paired CPU ratios against the prior compiler were 1.009 [0.982, 1.040] on 88 words and 0.952 [0.913, 0.995] on 72 words. The latter suggests a 4.8% reduction. This exploratory analysis has a separate family of 14 intervals. It cannot identify the cause of the wait. [The CPU test](test_distance.py) recomputes both intervals from the trial log with `focus.analyze(raw, focus.STREAM, measure="cpu")`.

Buffered Kern took 7.3% longer than C on 88 words and 6.3% longer on 72 words. It took 33.4% and 52.5% less time than Rust. These trials measure the whole process including startup and output. The implementations handle output differently.

All four Kern entries use `--opt`. Within each pair the [buffered](buffered.kn) or [direct](blocks.kn) source is identical. The control compiler uses `FIXED_SHIFT` to reproduce both previous SIMD executables exactly. The C and Rust binaries match the preceding study too. The new x86-64 versions grew by 189 bytes to 3,396 and 3,020 bytes. On AArch64 they shrank by 96 bytes to 3,804 and 3,308 bytes. Only x86-64 was timed.

Each cell divides the first program's elapsed time by the second's. The geometric mean of the paired ratios can differ from a ratio of medians. Simultaneous 95% intervals across 14 comparisons use 10,000 paired bootstrap draws with Bonferroni correction.

| Programs | 88 words | 72 words |
| --- | ---: | ---: |
| Kern stream / Prior SIMD | 1.010 [0.982, 1.040] | 0.898 [0.698, 0.996] |
| Stream direct / Prior direct | 0.973 [0.944, 1.003] | 0.955 [0.920, 0.987] |
| Kern stream / Stream direct | 0.624 [0.599, 0.651] | 0.469 [0.452, 0.488] |
| Prior SIMD / Prior direct | 0.601 [0.584, 0.618] | 0.499 [0.451, 0.647] |
| Kern stream / Prior direct | 0.607 [0.586, 0.628] | 0.448 [0.431, 0.467] |
| Kern stream / C (u64) | 1.073 [1.005, 1.139] | 1.063 [1.002, 1.117] |
| Kern stream / Rust (u64) | 0.666 [0.648, 0.684] | 0.476 [0.460, 0.495] |

Each list ran in shuffled order for two warmup and 30 measured blocks on logical CPU 4 of a shared i9-14900HX (seed 910519). All 384 launches returned the expected bytes. Each of the 192 warm builds reproduced the expected executable and passed both lists outside the build timer. The trial log records build affinity.

Buffered Kern's median warm build took 1.432 ms. Paired build ratios against the previous compiler were 0.95601 [0.80254, 1.14396] for buffered output and 1.09990 [0.98351, 1.25238] for direct output. The ratios of buffered Kern to C and Rust were 0.01050 [0.00901, 0.01227] and 0.00392 [0.00331, 0.00460]. The Rust to Kern ratio was 255.05, with a simultaneous 95% interval of 217.20 to 302.11. Those intervals cover four build comparisons. Dependencies were prepared, including a prebuilt Rust argument adapter. This one small command cannot establish a clean build or suite-wide speedup.

Run `make distance-stream DISTANCE_FLAGS="--cpu 4"` with an available CPU number. The [differential test](../../tests/word_distance.py) checks 10,900 distances per executable across 32 executables and rejects oversized words. Use `make distance-stream-video` to render the archive. Both lists appear under **Loop checks** in the site player.

A [repeat after adding natural induction](../../bench/distance-induction.json) reproduced all six binaries byte for byte. On 88 words, buffered Kern took 14.50 ms against C at 13.28 ms. On 72 words the medians were 3.62 ms and 3.62 ms. Paired elapsed ratios against C were 1.066 [1.021, 1.114] and 1.027 [0.908, 1.150]. Against Rust the ratios were 0.653 [0.607, 0.696] and 0.472 [0.438, 0.519]. The smaller input no longer shows a clear difference from C. This is a regression check on a shared host. The original video and table retain the first set of observations.

## Checked SIMD

[Medians](../../docs/levenshtein-vector.csv) · [Trials and intervals](../../bench/distance-vector.json) · [Loop rules](../../docs/tasks.md#checked-simd)

With 88 words, the median time for buffered Kern fell from 14.41 to 13.29 ms. With 72 words it fell from 3.85 to 3.51 ms. Across paired trials, SIMD reduced elapsed time by 7.4% and 9.7% respectively. Kern took 11.0% and 12.7% longer than C and 32.3% and 49.8% less time than Rust. Each process includes startup and output. The implementations handle output differently.

All four Kern programs used `--opt`. The scalar control builds the same compiler sources with `SCALAR_ONLY` and reproduces the previous optimized executables byte for byte. Both C and Rust also reproduce the preceding executables. The [buffered](buffered.kn) and [direct](blocks.kn) versions use the same distance algorithm. Only the former batches output. Both gained 345 bytes on x86-64 and 332 bytes on AArch64. The buffered executable now occupies 3,207 and 3,900 bytes respectively. Timing covers x86-64 only.

Each cell divides the first program's time by the second's. The table shows geometric means of paired ratios with simultaneous 95% intervals over 14 comparisons from 10,000 paired bootstrap draws with Bonferroni correction.

| Programs | 88 words | 72 words |
| --- | ---: | ---: |
| Kern SIMD / Kern scalar | 0.926 [0.895, 0.974] | 0.903 [0.874, 0.930] |
| SIMD direct / Scalar direct | 0.957 [0.926, 0.986] | 0.945 [0.907, 0.979] |
| Kern SIMD / SIMD direct | 0.603 [0.579, 0.634] | 0.467 [0.453, 0.486] |
| Kern scalar / Scalar direct | 0.623 [0.602, 0.647] | 0.489 [0.478, 0.504] |
| Kern SIMD / Scalar direct | 0.577 [0.554, 0.606] | 0.442 [0.433, 0.452] |
| Kern SIMD / C (u64) | 1.110 [1.076, 1.158] | 1.127 [1.099, 1.155] |
| Kern SIMD / Rust (u64) | 0.677 [0.656, 0.705] | 0.502 [0.484, 0.522] |

Each list ran for two warmup and 30 measured blocks in shuffled order (seed 836519) on logical CPU 4 of a shared i9-14900HX. All 384 launches returned the expected bytes. Each of the 192 warm builds reproduced its executable and passed both word lists outside the build timer. Builds used the host affinity recorded in the report.

Buffered Kern's median warm build took 1.380 ms. SIMD to scalar ratios were 0.95975 [0.83705, 1.08032] for buffered output and 0.99629 [0.89327, 1.09343] for direct output. Ratios of buffered SIMD to C and Rust were 0.01123 [0.01014, 0.01229] and 0.00399 [0.00358, 0.00448]. The Rust to Kern ratio was 250.47, with a simultaneous 95% interval of 223.02 to 279.24. Build intervals form a separate family of four. This comparison uses prepared dependencies, including a prebuilt Rust `anyhow` library, and one small command. It cannot establish a clean build or suite-wide speedup.

Run `make distance-vector DISTANCE_FLAGS="--cpu 4"` with an available CPU number. The [differential test](../../tests/word_distance.py) first checks 10,900 distances per executable across 26 executables and rejects oversized words. Use `make distance-vector-video` to render the archive. Both lists appear under **Checked SIMD** in the site player.

## Optimized profile

[Medians](../../docs/levenshtein-optimized.csv) · [Samples and intervals](../../bench/distance-optimized.json) · [Runner](focus.py)

The [optimized profile](../../docs/tasks.md#optimized-profile) shrank the buffered program from 2,999 to 2,862 bytes on x86-64 and from 4,440 to 3,568 bytes on AArch64. The direct version fell from 2,605 to 2,486 bytes on x86-64 and from 3,836 to 3,072 bytes on AArch64. Only the x86-64 versions were timed.

The timing intervals include no change between profiles for both programs and both word lists. On 88 and 72 words respectively, optimized buffered Kern took 14% and 25% more elapsed time than C and 27% and 45% less than Rust. These are whole-process results, including different output implementations. Batching output cut Kern's elapsed time by 38% and 51% compared with printing each distance separately.

The two buffered entries use [the same source](buffered.kn). The two direct entries use [a separate source](blocks.kn). Within each pair, the compiler and flags are identical apart from `--opt`. The default profile reproduced the preceding binaries. The C and Rust binaries also match the preceding study.

Each entry divides the first program's elapsed time by the second's. The table shows geometric means of paired ratios with simultaneous 95% intervals over 14 comparisons from 10,000 paired bootstrap draws with a Bonferroni correction.

| Programs | 88 words | 72 words |
| --- | ---: | ---: |
| Kern --opt / Kern default | 1.000 [0.937, 1.059] | 1.004 [0.865, 1.130] |
| Opt direct / Default direct | 1.014 [0.962, 1.093] | 0.999 [0.947, 1.063] |
| Kern --opt / Opt direct | 0.619 [0.564, 0.671] | 0.489 [0.455, 0.526] |
| Kern default / Default direct | 0.628 [0.605, 0.658] | 0.487 [0.460, 0.520] |
| Kern --opt / Default direct | 0.627 [0.584, 0.678] | 0.489 [0.443, 0.534] |
| Kern --opt / C (u64) | 1.143 [1.041, 1.231] | 1.250 [1.198, 1.321] |
| Kern --opt / Rust (u64) | 0.735 [0.649, 0.794] | 0.551 [0.529, 0.581] |

Each list ran for two warmup and 30 measured blocks, with shuffled input and program order (seed 483953). All 384 launches on logical CPU 4 of a shared i9-14900HX returned the expected output. Each of the 192 separately timed warm builds reproduced its binary and passed both lists outside the build timer. Builds used the host affinity in the report.

The median optimized buffered build took 1.150 ms. The optimized to default ratios were 1.54545 [0.57460, 4.39889] for buffered output and 0.85623 [0.29437, 2.70758] for direct output. The buffered ratios against C and Rust were 0.01663 [0.00892, 0.03426] and 0.00494 [0.00294, 0.01028]. The Rust to Kern ratio was 202.50, with a simultaneous 95% interval of 97.23 to 340.54. The four warm build intervals form a separate family. The host was busy, the intervals are wide and the lower bound is below 100. This measures one CLI with prepared dependencies. Clean builds and the project-wide goal remain open.

An [initial run](../../bench/distance-optimized-initial.json) preceded the session key capacity correction. Its six executables match the rerun byte for byte. Both runs have intervals spanning one for the two buffered profiles. The table uses the corrected build only.

Run `make distance-optimized DISTANCE_FLAGS="--cpu 4"` on a host with logical CPU 4, or select an available CPU. Use `make distance-optimized-video` to render the archived results. Both lists appear under **Optimized profile** in the player.

## Loop rotation

[Medians](../../docs/levenshtein-rotation.csv) · [Samples and intervals](../../bench/distance-rotation.json) · [Runner](focus.py)

On 88 words, the [buffered Kern program](buffered.kn) took 9.1% less elapsed time than the same source built with the preceding compiler. On 72 words the estimate was 5.6% lower, with an interval that includes no change. The direct program's intervals include no change on both inputs. C recorded the lowest paired time estimates on both lists. The gap between C and buffered Kern was clear on the smaller list. Kern took 30% and 44% less elapsed time than Rust. These whole-process timings include output. The C, Rust and Kern versions have different I/O implementations.

The [compiler](../../docs/tasks.md#native-loop-lowering) moves eligible loop tests to the bottom, simplifies division by constant powers of two and loads checked array operands directly into a second register. This study measures those edits together. The `HEAD_TEST` control reproduced both [preceding binaries](#registers-across-calls). The C and Rust binaries also matched the prior run. Both Kern builds shrank by 154 bytes on x86-64 and 264 on AArch64. The buffered binaries occupy 2,999 and 4,440 bytes, respectively. Only x86-64 was timed.

Each entry is the geometric mean of paired wall times, first program divided by second. The brackets give simultaneous 95% intervals over 14 comparisons from 10,000 paired bootstrap draws with a Bonferroni correction.

| Programs | 88 words | 72 words |
| --- | ---: | ---: |
| Kern buffered / Prior buffered | 0.909 [0.835, 0.976] | 0.943 [0.869, 1.014] |
| Kern direct / Prior direct | 0.986 [0.896, 1.141] | 0.939 [0.864, 1.036] |
| Kern buffered / Kern direct | 0.557 [0.473, 0.621] | 0.473 [0.412, 0.522] |
| Prior buffered / Prior direct | 0.604 [0.561, 0.653] | 0.470 [0.437, 0.511] |
| Kern buffered / Prior direct | 0.549 [0.506, 0.596] | 0.444 [0.414, 0.476] |
| Kern buffered / C (u64) | 1.175 [0.967, 1.324] | 1.297 [1.198, 1.392] |
| Kern buffered / Rust (u64) | 0.703 [0.637, 0.752] | 0.564 [0.519, 0.613] |

The run used two warmups and 30 measured blocks per list, with shuffled input and program order (seed 829183). Each of 384 launches ran on logical CPU 4 of the shared i9-14900HX and returned the expected byte stream. Each of the 192 separately timed warm builds reproduced its binary and passed both lists outside the build timer. Builds used the host affinity recorded in the report.

The median buffered Kern build took 1.094 ms. The warm build ratios were 0.79254 [0.40105, 1.21597] against the prior buffered build and 0.77187 [0.62415, 0.91844] for direct output versus prior direct. The buffered ratios against C and Rust were 0.00908 [0.00761, 0.01092] and 0.00337 [0.00261, 0.00427]. Inverting the Rust estimate gives 296.99, with a simultaneous 95% interval of 234.21 to 382.57. The four build intervals form a separate family. These builds link one CLI against prepared dependencies. The experiment leaves clean and project-wide builds open.

Use `make distance-rotation DISTANCE_FLAGS="--cpu 4"` for a fresh run on a host with CPU 4 available. Use `make distance-rotation-video` to render the archived measurements. Both inputs appear under **Loop rotation** in the player.

## Registers across calls

[Medians](../../docs/levenshtein-calls.csv) · [Samples and intervals](../../bench/distance-calls.json) · [Runner](focus.py)

For the same [buffered program](buffered.kn), paired elapsed time fell by 9.1% on 88 words and 9.6% on 72. Kern took 24% and 38% less time than Rust, and 26% and 34% more time than C. These are whole processes with different output strategies. The direct Kern build on 88 words had an upper interval endpoint just above one (1.00004), so that comparison remains inconclusive.

One call to `stripe` previously kept the initialization and scoring loops of `distance` on the stack. The [new compiler](../../docs/tasks.md#native-loop-lowering) saves registers around the call, reuses bounds after stores and simplifies index updates. The x86-64 build also reuses shift checks and selects bits directly. The paired comparison measures these changes together. The `LEAF_ONLY` control reproduced both [earlier binaries](#register-reuse), and C and Rust retained the same binary hashes. The two Kern builds each shrank by 181 bytes on x86-64 and 360 on AArch64. The buffered binaries now occupy 3,153 and 4,704 bytes, respectively. Only x86-64 was timed.

Each entry is the geometric mean of paired wall times, first program divided by second. The brackets give simultaneous 95% intervals over 14 comparisons from 10,000 paired bootstrap draws with a Bonferroni correction.

| Programs | 88 words | 72 words |
| --- | ---: | ---: |
| Kern buffered / Prior buffered | 0.909 [0.866, 0.971] | 0.904 [0.847, 0.992] |
| Kern direct / Prior direct | 0.910 [0.837, 1.000] | 0.857 [0.804, 0.914] |
| Kern buffered / Kern direct | 0.614 [0.577, 0.659] | 0.496 [0.459, 0.551] |
| Prior buffered / Prior direct | 0.615 [0.578, 0.673] | 0.470 [0.426, 0.511] |
| Kern buffered / Prior direct | 0.559 [0.515, 0.629] | 0.425 [0.387, 0.475] |
| Kern buffered / C (u64) | 1.261 [1.186, 1.372] | 1.343 [1.208, 1.515] |
| Kern buffered / Rust (u64) | 0.762 [0.715, 0.826] | 0.618 [0.573, 0.693] |

The run used two warmups and 30 measured blocks per list, with shuffled input and program order (seed 730331). Each of 384 launches ran on logical CPU 4 of the shared i9-14900HX and returned the expected byte stream. Each of the 192 separately timed warm builds reproduced its binary and passed both lists outside the build timer. Builds used the host affinity recorded in the report.

The median buffered Kern build took 0.792 ms. The warm build ratios were 1.21228 [0.86726, 1.78546] against the prior buffered build and 1.08031 [0.98242, 1.20208] for direct output versus prior direct. The buffered ratios against C and Rust were 0.01081 [0.00840, 0.01527] and 0.00380 [0.00295, 0.00527]. Inverting the Rust estimate gives 263.13, with a simultaneous 95% interval of 189.71 to 339.34. The four build intervals form a separate family. These builds link one CLI against prepared dependencies. The experiment leaves clean and project-wide builds open.

Use `make distance-calls DISTANCE_FLAGS="--cpu 4"` for a fresh run on a host with CPU 4 available. Use `make distance-calls-video` to render the archived measurements. Both inputs appear under **Registers across calls** in the player.

## Register reuse

[Medians](../../docs/levenshtein-registers.csv) · [Samples and intervals](../../bench/distance-registers.json) · [Runner](focus.py)

Kern's buffered program took 15% less elapsed time on 88 words and 12% less on 72 than the previous compiler's buffered build. It finished sooner than Rust on both lists, but took 35% and 45% longer than C. C used fewer source tokens, 605 against Kern's 686. Rust used 843. On 88 words Rust used less median CPU time than Kern despite the longer wait for output.

The [compiler](../../docs/tasks.md#native-loop-lowering) now keeps selected locals in registers through their last use, reuses free registers and simplifies some x86-64 operations. Both Kern sources are unchanged. The prior build uses `MIRROR_FRAME` and reproduces both [earlier executables](#output-buffering-and-loop-code) byte for byte. The C and Rust binaries also match. The new buffered and direct executables each dropped 106 bytes on x86-64, to 3,334 and 2,940 bytes. Both AArch64 versions dropped 92 bytes, to 5,064 and 4,460 bytes. Only x86-64 was timed.

Each cell gives the geometric mean of the first program's wall time divided by the second's in each block. Brackets give simultaneous 95% intervals over 14 comparisons, using 10,000 paired bootstrap draws and a Bonferroni correction. The six lanes show whole processes with their respective output strategies. Compare the same source across builds to isolate the compiler changes as a group.

| Programs | 88 words | 72 words |
| --- | ---: | ---: |
| Kern buffered / Prior buffered | 0.849 [0.825, 0.871] | 0.876 [0.723, 0.982] |
| Kern direct / Prior direct | 0.853 [0.831, 0.875] | 0.877 [0.730, 0.968] |
| Kern buffered / Kern direct | 0.619 [0.606, 0.632] | 0.504 [0.475, 0.547] |
| Prior buffered / Prior direct | 0.622 [0.608, 0.640] | 0.505 [0.411, 0.605] |
| Kern buffered / Prior direct | 0.528 [0.516, 0.541] | 0.442 [0.368, 0.493] |
| Kern buffered / C (u64) | 1.354 [1.322, 1.390] | 1.455 [1.370, 1.590] |
| Kern buffered / Rust (u64) | 0.862 [0.836, 0.888] | 0.693 [0.641, 0.763] |

Two warmups preceded 30 measured blocks per input on logical CPU 4 of the shared i9-14900HX. The runner shuffled both input and program order using seed 593471. All 384 launches matched the complete byte stream. The 192 separate warm builds each reproduced the corresponding binary and passed both inputs outside the timer. Builds used the host affinity recorded in the report.

The buffered program's median warm build took 0.725 ms. Its paired time relative to the prior build was 1.00305 [0.91746, 1.09172]. For direct output the ratio was 0.90918 [0.83133, 0.98349]. Against C and Rust the buffered build ratios were 0.01329 [0.01237, 0.01432] and 0.00483 [0.00447, 0.00523]. Inverting the Rust estimate gives 207.03, with a simultaneous 95% interval of 191.25 to 223.94. The four build intervals form a separate family. This single warm CLI rebuild cannot establish the project-level warm or clean build target.

Run `make distance-registers DISTANCE_FLAGS="--cpu 4"` to collect a fresh local report. Use `make distance-registers-video` to render the archived run. The site offers both lists under **Register reuse**.

## Output buffering and loop code

[All eight measurements](../../docs/levenshtein-focus.csv) · [Trials and intervals](../../bench/distance-focus.json) · [Runner](focus.py)

Batching output accounted for the largest reduction. The [direct version](blocks.kn) writes each distance and its newline separately. The [buffered version](buffered.kn) reserves 8 KiB, uses [putnum](../../docs/tasks.md#rules) to append decimal values, and writes a batch whenever fewer than 21 bytes remain or the program finishes. The preparation, stripe and distance procedures are identical. C uses stdio with a final flush. Rust writes each line through locked stdout. All six programs count the same 64 columns per word. These are end-to-end times, including differences in output handling.

Each Kern version ran with both loop implementations. **Prior** uses the same compiler sources built with `BASE_LOOPS`. It retains six register slots and the previous lowering of index checks and word operations. Its direct executable matches the earlier 15-program experiment byte for byte. Both peer binaries also match that experiment. **Kern** uses up to ten register slots, reuses valid index bounds and can combine simple word operands without pushing them on the stack. The compiler comparison measures these changes together.

For each list the runner shuffled six programs in each of two warmups and 30 measured blocks, with the processes pinned to logical CPU 4 on the same shared i9-14900HX. Each of the 384 executions matched the complete expected output. All 192 warm builds reproduced their respective binaries and passed both lists outside the build timer. The site offers both lists under **Output buffering**. These six lanes play at one eighth of the usual speed for time and CPU views. The ratios in this table divide the first program's wall time by the second's within each block. Brackets give simultaneous 95% intervals for the geometric means, using 10,000 bootstrap resamples with a Bonferroni correction over all 14 comparisons.

| Programs | 88 words | 72 words |
| --- | ---: | ---: |
| Kern direct / Prior direct | 0.930 [0.917, 0.944] | 0.939 [0.892, 0.990] |
| Kern buffered / Prior buffered | 0.880 [0.841, 0.911] | 0.938 [0.879, 0.995] |
| Prior buffered / Prior direct | 0.655 [0.635, 0.685] | 0.506 [0.481, 0.542] |
| Kern buffered / Kern direct | 0.620 [0.611, 0.633] | 0.505 [0.473, 0.545] |
| Kern buffered / Prior direct | 0.577 [0.566, 0.589] | 0.474 [0.454, 0.495] |
| Kern buffered / C (u64) | 1.574 [1.545, 1.608] | 1.616 [1.524, 1.708] |
| Kern buffered / Rust (u64) | 0.979 [0.948, 1.013] | 0.755 [0.711, 0.798] |

The two changes together reduced paired wall time by about 42% and 53%. The median times of the buffered Kern program were 18.485 ms and 4.976 ms. C remained faster on both lists. The Rust comparison was inconclusive on 88 words and favored Kern on 72. CPU time, executable size, source tokens, peak RSS and warm build measurements in the CSV are descriptive. This run cannot establish general language rankings or a clean-build speedup.

Use the [word comparison setup](#repeat-the-word-comparison), then run the following. The runner writes a fresh report under `build/`. The video target uses the checked-in trials, so a new run leaves the published comparison intact.

```sh
make distance-focus DISTANCE_FLAGS="--cpu 4"
make distance-focus-video
```

## 64 columns per word

The [Kern](blocks.kn), [C](blocks.c) and [Rust](../../bench/rust/src/bin/blocks.rs) programs marked u64 all use the same bit-parallel algorithm. For each first word they prepare character masks once, then advance 64 columns at a time through every remaining word. Two arrays carry distance changes across block boundaries. The programs accept up to 128 words of up to 1,024 bytes each. The [additional tests](../../tests/word_distance.py) check 10,900 distances per executable, including empty strings, reversed inputs and edits near a block boundary. They also check the Python reference against a full matrix on batches up to 257 bytes per word.

Changing the algorithm cut the paired time for Kern by about 94% on 88 words and 90% on 72 words relative to Kern (row) in this run. Both Kern programs used the same compiler. C (u64) and Rust (u64) finished sooner on both lists. These times include argument handling and output. Kern copies arguments into buffers and issues separate writes for each number and newline. C uses stdio and Rust locks stdout. The run does not isolate the cost of any one difference.

The [runner](paired.py) rebuilt the three word programs, the row control and all eleven earlier compiled competitors. Each ran twice for warmup and 30 more times per input on logical CPU 4 of a shared Intel Core i9-14900HX. Each block shuffled list order and then program order. All 900 timed and 60 warmup replies matched. The raw report retains the compiler hashes used for timing. Moving the unsigned AArch64 templates into the task module later changed compiler hashes. Rebuilding both timed Kern programs reproduced their exact executable bytes.

Times below are nearest-rank medians. Ratios are geometric means of 30 paired wall times, **Kern (u64) / comparison**. Brackets give simultaneous 95% intervals from 10,000 paired bootstrap resamples with Bonferroni correction over 28 comparisons. The site uses ratios of medians in the opposite direction. Load varied considerably, and the intervals cannot remove that source of uncertainty. These are unscored development measurements. The [CSV](../../docs/levenshtein-words.csv) includes CPU time, peak RSS, executable bytes, source tokens and a separate set of warm build measurements.

| Implementation | 88 words, ms | Kern / comparison | 72 words, ms | Kern / comparison |
| --- | ---: | ---: | ---: | ---: |
| C (u64) | 18.77 | 3.046 [2.499, 3.694] | 5.09 | 3.832 [3.439, 4.247] |
| Rust (u64) | 31.55 | 1.819 [1.451, 2.230] | 10.97 | 1.628 [1.439, 1.829] |
| CleverLang | 51.88 | 1.071 [0.867, 1.298] | 14.16 | 1.392 [1.174, 1.631] |
| Kern (u64) | 55.25 | reference | 21.05 | reference |
| Mk SIMD | 61.54 | 0.925 [0.772, 1.127] | 14.50 | 1.288 [1.033, 1.584] |
| Mk scalar | 241.70 | 0.217 [0.169, 0.265] | 52.51 | 0.353 [0.290, 0.428] |
| ObjC | 309.96 | 0.164 [0.135, 0.199] | 57.37 | 0.290 [0.225, 0.360] |
| C | 316.41 | 0.172 [0.134, 0.210] | 62.47 | 0.291 [0.243, 0.345] |
| Go | 340.76 | 0.147 [0.129, 0.171] | 91.85 | 0.224 [0.197, 0.262] |
| Rust | 378.15 | 0.132 [0.102, 0.168] | 78.64 | 0.236 [0.204, 0.280] |
| Bun Compiled | 400.92 | 0.138 [0.113, 0.168] | 96.34 | 0.186 [0.134, 0.233] |
| Zig | 415.72 | 0.126 [0.107, 0.149] | 74.85 | 0.231 [0.182, 0.285] |
| ASM x86-64 | 462.65 | 0.113 [0.092, 0.140] | 86.87 | 0.196 [0.166, 0.225] |
| Swift | 672.67 | 0.077 [0.062, 0.094] | 171.58 | 0.120 [0.099, 0.143] |
| Kern (row) | 710.04 | 0.062 [0.047, 0.080] | 202.26 | 0.097 [0.081, 0.114] |

## Warm builds of the 15 programs

The [build runner](builds.py) measures a separate experiment on the same laptop. It removes the executable, starts the compiler and waits for it to exit, including linking. It uses the same flags and sources as the runtime comparison. The [receipt](../../bench/distance-word-builds.json) records both compiler identities for Kern via its link to the runtime report. Every rebuilt Kern executable must match the timed image byte for byte. Every executable, including warmups, must produce the full output for both lists outside the timing window.

Builds use the normal CPU affinity and warm toolchain caches. Toolchain installation, the prebuilt Rust dependency, source preparation, input checks and executable hashing are outside the timer. Some tools can reuse compiled work. The native launcher measures elapsed time with a monotonic clock. Linux wait4 supplies CPU time and peak resident memory. The latter records the largest individual process, includes shared memory and can reflect the launcher's initial footprint. It does not sum concurrent processes. A build is shared by the two input sizes, so its values appear twice in the CSV.

The runner shuffles all 15 commands twice for warmup and in 30 subsequent blocks. Each interval below uses the same paired method as the runtime comparison with a separate family of 14 comparisons. The build times cover one program per entry. The 100× targets require warm incremental edits and clean dependency-inclusive builds across the frozen project workloads. Both targets remain open.

All 480 builds succeeded and produced correct replies in 960 full-list checks. Fourteen programs reproduced their timed executable bytes on every rebuild. Swift produced different hashes with a constant byte count. For the u64 programs, the paired estimate of Rust build time divided by Kern build time was 214.04, with a simultaneous 95% interval of 99.56 to 341.17. This is the reciprocal of the unrounded ratio in the [report](../../bench/distance-word-builds.json). Even on this single workload, the lower limit falls below 100. The host was shared and load varied across blocks.

| Program | Elapsed, ms | Kern / comparison | CPU, ms | Peak RSS, KiB |
| --- | ---: | ---: | ---: | ---: |
| Kern (row) | 0.585 | 1.13778 [1.02683, 1.25757] | 0.449 | 552 |
| Kern (u64) | 0.687 | reference | 0.529 | 752 |
| Mk SIMD | 5.581 | 0.10636 [0.05689, 0.18225] | 5.651 | 15,244 |
| Mk scalar | 5.612 | 0.12971 [0.07237, 0.27377] | 5.845 | 15,376 |
| ObjC | 52.901 | 0.01277 [0.00815, 0.02149] | 52.292 | 111,364 |
| C | 55.098 | 0.01405 [0.01024, 0.03059] | 54.522 | 109,788 |
| ASM x86-64 | 57.212 | 0.01229 [0.00907, 0.02084] | 56.449 | 107,016 |
| C (u64) | 57.786 | 0.01388 [0.01052, 0.02958] | 56.964 | 110,944 |
| Go | 63.629 | 0.00957 [0.00522, 0.01874] | 113.631 | 54,956 |
| Bun Compiled | 101.848 | 0.00732 [0.00500, 0.01697] | 98.710 | 227,516 |
| Zig | 122.614 | 0.00556 [0.00386, 0.01044] | 158.065 | 108,532 |
| Rust | 141.061 | 0.00472 [0.00271, 0.01001] | 151.752 | 125,548 |
| Rust (u64) | 160.804 | 0.00467 [0.00293, 0.01004] | 244.862 | 136,948 |
| Swift | 288.037 | 0.00253 [0.00182, 0.00527] | 286.745 | 144,284 |
| CleverLang | 1021.087 | 0.00075 [0.00057, 0.00163] | 1131.611 | 141,880 |

## Repeat the word comparison

With the toolchains and video dependency listed below, these commands check 14 executables on 10,900 distances each, write fresh measurements under `build` and render the saved site data. Only the x86-64 runs are timed. QEMU checks all three Kern programs built with each compiler for AArch64. The tests also print prior and current executable sizes, compare source rows between compilers and require byte-identical outputs with and without source maps.

```sh
make distance-word-test
make distance-word-bench DISTANCE_FLAGS="--cpu 4"
make distance-word-builds BUILD_FLAGS="--runtime build/distance-words.json"
make distance-word-video
```

## Loop register comparison

[CSV](../../docs/levenshtein-loops.csv) · [Raw samples](../../bench/distance-loops.json) · [Kern source](distance.kn)

This earlier comparison isolated register reuse in the row program. Against the same compiler with register reuse and guarded updates disabled, the paired ratios imply about 39% less time on 88 words and 31% less on 72. The task source and output were identical. The new image uses 2,134 bytes, the frame control 2,266. Eleven other compiled programs still finished sooner on both lists. In particular, Kern used about twice Rust's time.

The [runner](paired.py) rebuilt every compiled entry from the earlier race and checked its source hashes. On Linux x86-64 it pinned each process to logical CPU 4, ran two warmup blocks and measured 30 more per list. Each block shuffled list order and then all 13 executables within each list. Every exit and every byte of the reply had to match. The receipt includes warmups, timing order, program hashes, wall time, CPU time and peak RSS. The website and CSV use the nearest-rank median. The website divides those medians by Kern for its table. No build times were collected for this run. Token counts reuse the unchanged program files.

Here each ratio is the geometric mean of the 30 within-block **Kern / comparison** wall times. Smaller than one favors Kern. Brackets give simultaneous 95% intervals from 10,000 paired bootstrap resamples with Bonferroni correction over 24 comparisons. These are exploratory results for two fixed lists on a shared laptop. The intervals cannot account for uncontrolled host load or selection of workloads. This regression contributes no M1 cases or scores.

| Implementation | 88 words, ms | Kern / comparison | 72 words, ms | Kern / comparison |
| --- | ---: | ---: | ---: | ---: |
| CleverLang | 31.89 | 14.352 [13.533, 14.748] | 7.90 | 12.591 [12.287, 12.888] |
| Mk SIMD | 37.60 | 12.356 [12.115, 12.601] | 8.31 | 11.975 [11.477, 12.373] |
| Mk scalar | 151.66 | 3.052 [3.015, 3.090] | 30.33 | 3.237 [2.957, 3.361] |
| C | 194.91 | 2.371 [2.331, 2.405] | 37.35 | 2.664 [2.585, 2.736] |
| ObjC | 199.81 | 2.319 [2.270, 2.365] | 37.69 | 2.652 [2.610, 2.702] |
| Go | 220.50 | 2.101 [2.084, 2.119] | 48.20 | 2.072 [2.022, 2.119] |
| Rust | 237.68 | 1.949 [1.930, 1.971] | 49.71 | 2.013 [1.979, 2.050] |
| Bun Compiled | 251.90 | 1.834 [1.770, 1.877] | 57.09 | 1.756 [1.726, 1.800] |
| Zig | 279.22 | 1.652 [1.623, 1.679] | 46.33 | 2.157 [2.094, 2.214] |
| ASM x86-64 | 302.09 | 1.523 [1.496, 1.548] | 56.50 | 1.772 [1.747, 1.802] |
| Swift | 401.68 | 1.132 [1.060, 1.162] | 84.12 | 1.192 [1.168, 1.219] |
| Kern | 462.10 | reference | 99.52 | reference |
| Kern (frame) | 757.52 | 0.613 [0.605, 0.621] | 145.57 | 0.687 [0.678, 0.700] |

To repeat the comparison with the toolchains described below, start with the repository environment prepared for the race. This writes a separate receipt under `build`. The exporter reads the saved site data.

```sh
make prepare-comparison build/kern-frame
CC=clang .venv/bin/python -m evaluation.distance.paired --cpu 4
make distance-test
NODE_PATH="$PWD/build/race/node_modules" node evaluation/distance/export.cjs --paired
```

## Earlier three-run comparison

[CSV](../../docs/levenshtein.csv) · [Raw samples](../../bench/distance.json)

The original 19 entries include scripts and an older Kern compiler. This run remains available separately in the site selector.

The race ranks these particular programs. The playback holds for half a second, then a one-second program takes two seconds to cross the track. Each trip reverses at the edge. Non-runtime views scale the median lane to one crossing per second. The table gives each measurement divided by Kern's, so a ratio below one means a smaller measurement.

- Runtime, CPU and peak RSS are medians of three fresh processes per input on one logical CPU. A seeded shuffle interleaves all programs and inputs each round. The native launcher measures fork through exit with CLOCK_MONOTONIC and collects user plus system CPU time and peak resident KiB with wait4. Shared pages and the small launcher inherited before exec can affect RSS, particularly for tiny programs.
- Build time includes compiler startup and linking, with the executable removed and toolchain caches warm. The Rust dependency is prebuilt. Mk can reuse cached work. Building compilers, downloading dependencies and preparing source files are outside the clock. Build runs use the host's normal affinity. This receipt uses a separate warm build pass after the runtime trials to correct timer polling overhead. The Swift rebuild had the same size and a different binary hash. The recorded hashes identify the executables used in the runtime trials.
- File size counts the executable, including Bun's embedded runtime where present. Shared libraries and external runtimes are excluded. Scripts have no build or executable measurement.
- Source counts use o200k_base over the program files, including drivers, comments and helper functions, excluding toolchains, libraries and the benchmark harness. These are source tokens, with no agent work logs. Both Mk variants include the complete linked source, as does CleverLang.
- The scalar ports share a one-row recurrence, keeping the previous diagonal in a register or local. Kern uses a checked task with a 1,024-byte word limit. No proof of algorithmic correctness is claimed. The largest input word is 750 bytes. Rust caps the list at 128. Objective-C dispatches once per pair to the same C recurrence. The x86-64 entry uses a hand-written scalar inner loop with the C driver. JavaScript runs unchanged in four configurations. PHP JIT is checked before the run.
- [Mk](https://pastebin.com/8mRh8GDp) uses the original scalar and SIMD routines. CleverLang uses the gist's distance function, with its package line removed for standalone compilation and a CLI appended. Clang lowers its vectors on this AVX2 host. Blood's [compiler](https://github.com/anomalyco/blood) was unavailable. The [assembly clip](https://x.com/JuliaScript/status/2131806149724795153/video/1) labels both assembly numbers as estimates. The AVX-512 row cannot run natively here. The site excludes estimates. The logo strip comes from the supplied clips.
- Three trials on a shared laptop are exploratory. Precision in the raw receipt does not establish statistically significant differences or acceptance credit.

## Reproduce on x86-64 Linux

Install clang, libobjc, Swift, Go, Rust, Node, Bun, Deno, Ruby, Python, PHP with OPcache, CleverLang 0.2.3 and Mk 0.12.0. Put their commands on PATH. Use the tool versions in the receipt. Make prepares Kern, Zig, tiktoken and Rust's dependency. The first run fetches the two inputs, gist and Mk source into build/race, checking their hashes before use.

```sh
make distance-bench DISTANCE_FLAGS="--cpu 4"
make site
make site-check
npm install --prefix build/race --ignore-scripts @napi-rs/canvas@1.2.1
make distance-video
```

Omit DISTANCE_FLAGS to use the first allowed CPU. The video exporter needs FFmpeg with libx264 and uses Nimbus Mono PS if installed. Optional movie exports go to build/race. The web player uses plain JavaScript and browser animations. The test and site generation targets work offline with the saved receipt and the repository's normal site dependencies.
