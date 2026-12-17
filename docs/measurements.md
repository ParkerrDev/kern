# Measurements

[Counting unequal bytes](../evaluation/residues/edit.md) in edit distance took 23.2% fewer x86-64 instructions and 47.3% fewer AArch64 instructions across 53,081 comparisons. Each equal pair cost one extra x86-64 instruction. Both Metal builds passed all 3,840 answers per target. These local QEMU counts cover only the comparison and update. They are unscored. See [the latest matched edit-distance results](https://metal-lang.org/leaderboard?kernel=edit#matched) for whole-program timings against C and the rest of the field.

[Reusing the quotient](../evaluation/residues/factors.md) saved one x86-64 division on each successful factor test. Across 40 inputs per program, the inner loops executed 133 divisions instead of 220 for totient and 148 instead of 242 for distinct prime factors. The compiler gained 410 text bytes and the suite shrank by 136 bytes. These local QEMU counts are unscored. See [the latest matched totient results](https://metal-lang.org/leaderboard?kernel=totient#matched) for whole-program timings.

[Adding two table entries](../evaluation/residues/indexed.md) reduced median paired CPU time for integer partitions by 32.7% at 160 inputs and 27.0% at 1,280. On the larger batch Metal still used 1.51 times as much CPU as C and took 1.6% longer than Go. Both sizes used less CPU than ZeroLang and Blood’s bawk. These are local, unscored observations on a shared Linux x86-64 machine under pressure and throttling. The [original leaderboard inputs](matched.csv) are unchanged.

[Decoding JSON escapes](../evaluation/json_columns/decode.md) compared Metal’s ljson with Blood’s bjq and the previous Metal build across 29 commands. Metal finished sooner than Blood in 1,731 of 1,740 timed pairs. Against the previous build, [30 of 58 elapsed-time intervals](../evaluation/json_columns/decode.csv) favored the change and 28 were inconclusive. Base64 near the scan thresholds took 3.4% and 2.5% longer by paired median. The executable grew from 66,822 to 68,382 bytes.

[Counting palindromes](../evaluation/centers/runs/cache.md) took 35.8% to 37.2% less time in [cache.kn](../evaluation/centers/runs/cache.kn) than in [short.c](../evaluation/centers/runs/short.c) at 256 inputs and 5.3% to 9.0% more at 4,096. Reversing the guard reduced the Metal loop’s time at 4,096 inputs by 7.6% to 11.4%. Saving the first byte had no consistent advantage. [First session](../evaluation/centers/runs/cache1.json.gz) · [Second session](../evaluation/centers/runs/cache2.json.gz)

Both comparisons used paired runs on a shared Linux x86-64 machine under CPU pressure and throttling. The results are local and unscored. Independent replication and native Arm64 timing remain open.

[WebAssembly rolling sums](../bench/web/window-triples.md) compared Metal with Rust, Zig and seven C loops. Metal led in 59 of [256 cases](../bench/web/history/window-triples/comparisons.csv), tied in 5 and lost in 2. The other 190 were uncertain. Both losses came on held-out 64-bit inputs. Zig won Broken in Node and Quartets in Chromium. Among the 24 held-out cases there were 3 leads, 1 tie and 18 uncertain results alongside those losses.

[Map insertion on x86-64](../evaluation/micro/map_writer.md) tested two Metal callers on 49 inputs. Both beat Clang, GCC and Rust on whole-process time for every map input. In [prepared runs](../evaluation/micro/history/map_writer/comparisons.csv), Clang beat the scalar caller 10 times and the batch caller twice. GCC beat the scalar caller once. Against the previous writer, the scalar caller improved on 19 inputs, slowed on 1 and was inconclusive on 29. The batch caller improved on 22 inputs, slowed on 4 and was inconclusive on 23. Each optimized executable grew by 152 bytes.

Both studies are local and unscored. Both recorded CPU pressure and throttling. Independent replication remains open.

[Checking only reachable branches](session.md#rechecking-calls-with-known-operations) reduced the median rebuild for the Rune Todo row count from 231.208 to 31.389 ms. The progress bar went from 203.623 to 18.383 ms and time to reject a stale click from 434.769 to 29.660 ms. The seven edit-distance results were inconclusive. Both Metal compilers used incremental sessions on a shared Linux laptop. [All 20 comparisons](dispatch.csv) · [Raw trials](../bench/dispatch.json) · [Method](../evaluation/builds/README.md#literal-calls)

[Following proof dependencies](session.md#tracking-changed-definitions) cut the median rebuild after an edit to pair selection from 35.337 to 12.587 ms. In Rune Todo, editing the progress bar took 202.373 ms instead of 283.533 ms. The row count edit got slower, from 218.506 to 228.471 ms. The other seven changes were inconclusive. Both compilers used incremental sessions. [All 20 comparisons](dependencies.csv) · [Raw trials](../bench/dependencies.json) · [Method](../evaluation/builds/README.md#proof-dependencies)

[Rebuilding after a proof edit](session.md#timing-the-edit) took 10.479 ms at the median with incremental checking and 34.000 ms with an ordinary session. Including startup and the first check, those medians were 43.807 ms and 67.344 ms. The [seven changes](incremental.csv) include an unchanged build and an early helper edit where neither mode had a clear lead. [Raw trials](../bench/incremental.json) · [Method](../evaluation/builds/README.md#incremental-proof-checks)

[The current replay](https://metal-lang.org/research#utilities) compares five Metal utilities with five Blood tools. See the [current medians and simultaneous intervals](blood-recheck.csv) and [launch samples](../bench/cli-recheck.json). Each update uses the full set of 24 commands and adjusts for all 72 comparisons together.

[An earlier 24-command replay](blood-architecture.md#type-restricted-size-queries) compared five Metal utilities with five Blood tools. Metal had the lower median in all 72 comparisons. All 72 simultaneous 95% intervals favored Metal. The empty-file search took 321.56 ms for Metal and 358.29 ms for Blood at the median. The adjusted ratio interval was 0.850 to 0.943. [Download the table](blood-typed.csv) or inspect the [previous build](blood-architecture.md#deferred-directory-lookups).

[Metal and Blood](blood-architecture.md) compares the five released tools and lists the remaining performance gaps. [Download the earlier 72 results](blood-joint.csv) or see the [60-round follow-up on three close searches](blood-tail.csv), the [original medians](blood.csv), the separate [six-command search replay](blood-search.csv) and [directory and disk results](blood-followups.csv).

[Spaces and tabs](blood-architecture.md#spaces-and-tabs). Metal finished first in 439 of 450 measured pairs against Blood bawk on 15 whitespace commands. All 45 adjusted intervals favored Metal across elapsed time, CPU time and peak RSS. Summing column 64 took 13.504 ms against 18.519 ms at the median. The shared Linux x86-64 laptop recorded CPU and I/O pressure and throttling. [Compare the 15 commands](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=words#compare) or [download the results](blood-words.csv). Both tools read the same four generated inputs. The commands cover a subset of AWK.

[Ranking with local totals](blood-architecture.md#ranking-with-local-totals). The latest ranked JSON replay favored Metal over Blood in all 44 adjusted comparisons. Metal finished first in 666 of 720 measured pairs. The top 64 by allocated size took 5.223 ms against 6.069 ms. Compared with the previous Metal build, the largest process peaked at a median 4,320 KiB instead of 14,640 KiB on the three parallel reports over 395,600 entries. Seven comparisons with that build favored the new version and 29 were inconclusive. The shared Linux x86-64 laptop recorded CPU pressure and throttling. [All 80 comparisons](blood-settled.csv).

[Ranked JSON reports](blood-architecture.md#ranked-json-reports). Metal had the lower median elapsed time in 12 of 12 ranked JSON reports against Blood and finished first in 338 of 360 measured pairs. The original source tree report took 5.04 ms against 5.81 ms at the median. The adjusted intervals favored Metal in 35 of 36 timing and largest-process comparisons and all eight whole-group memory comparisons. [Download all 44 comparisons](blood-ranked.csv).

[Parallel directory reports](blood-architecture.md#parallel-directory-reports). Both tools matched an independent walk on 896 launches of ten directory reports with two workers. Metal finished first in 285 of 300 measured pairs. The adjusted intervals favored Metal over Blood in 30 timing and largest-process comparisons and eight separate group memory comparisons. Listing 77,601 directories took a median 347 ms against 509 ms. Only the four long reports have whole-group measurements. The shared Linux x86-64 laptop recorded CPU and I/O pressure. Native Arm timing and independent evaluation remain open. [Paired intervals](blood-branches.csv)

[Directory totals against Blood](blood-architecture.md#directory-reports). Ten directory reports matched an independent walk on all 640 launches. Adjusted intervals favored Metal over Blood on all 30 comparisons. Listing 77,601 directories took a median 632.099 ms against 820.363 ms. Each target passed 157 checks and four large summary checks. The measurements used one worker on a shared x86-64 laptop. [Paired intervals](blood-subtrees.csv)

[Symbol names in 12 languages](blood-architecture.md#symbol-names-in-12-languages) exposed six searches where Metal took more elapsed and CPU time than Blood. On a retest of the same 16 searches after tuning, adjusted intervals favored Metal in all 48 comparisons against Blood and 44 of 48 against ripgrep. Both runs recorded CPU and I/O pressure. See the [first run](blood-annotations.csv) and [retest](blood-glyphs.csv).

[The combined Unicode retest](blood-architecture.md#packed-unicode-search-index) covered all 34 known searches. Adjusted intervals favored Metal in 102 of 102 comparisons with Blood and 102 of 102 with ripgrep. On 64 action words the median elapsed time fell from 3.021 to 2.224 ms. On 4,096 codes median peak memory fell from 1,440 to 960 KiB. Two small searches used more CPU than the previous Metal build. [Download all 306 comparisons](blood-packed.csv) or [inspect the 4,352 launches](../bench/cli-packed.json).

[Character and locale catalogs](blood-architecture.md#character-and-locale-catalogs) exposed six time losses against Blood on 12 reserved searches. After tuning, adjusted intervals favored Metal on all 36 catalog comparisons. In a separate retest of 22 earlier searches, 64 of 66 comparisons favored Metal and two were inconclusive. The new index used more memory than the previous source in ten catalog searches. [First run](blood-catalog.csv) · [Retest](blood-lexicon.csv) · [Regression check](blood-survey.csv)

[The shared Unicode index](blood-architecture.md#shared-unicode-index) cut median time on 256 stock codes from 18.372 to 2.797 ms. Blood took 4.470 ms. The first run lost to Blood on two of six reserved searches. After tuning on those inputs, simultaneous intervals favored Metal on all 66 comparisons with Blood and all 66 with ripgrep. [Download the retest](blood-indexed.csv).

[Large Unicode pattern sets](blood-architecture.md#large-unicode-pattern-sets) reduced median time for 17 flags from 19.325 ms to 0.565 ms. Adjusted intervals favored Metal over Blood on 47 of 48 comparisons, including all 15 on five reserved searches. Elapsed time on 64 diagnostic words remained inconclusive. [CSV](blood-wide.csv) · [Raw trials](../bench/cli-wide.json)

[Multiple Unicode patterns](blood-architecture.md#multiple-unicode-patterns) compares 18 sets and four single-pattern controls. The final run favored Metal on all 66 time and memory comparisons with Blood and all 66 with ripgrep. All 22 inputs had informed development. Relative to the preceding Metal build, the control-flow search improved from 1.660 to 1.086 ms while the single status search regressed from 1.837 to 1.911 ms. [CSV](blood-multiple.csv) · [2,816 launches](../bench/cli-multiple.json)

[Checking all three bytes](blood-architecture.md#checking-all-three-bytes) cut median elapsed time on the alternating pattern from 1.872 to 1.050 ms. Across 28 searches, including six new ones, Metal recorded lower medians than Blood and ripgrep on elapsed time, CPU time and peak memory. The standard 10,000 draws could not resolve the simultaneous intervals. The [CSV](blood-triples.csv) uses a supplemental 50,400 draws on the [same samples](../bench/cli-triples.json).

[Masked byte pairs](blood-architecture.md#masked-byte-pairs) reduced the Rust target search to 13.29 ms against 15.69 ms for Blood. Across 16 development searches and six reserved searches Metal won all 66 comparisons with Blood and all 66 with ripgrep. The alternating pattern regressed against the previous Metal version. The host recorded CPU pressure. [CSV](blood-streams.csv) · [2,816 launches](../bench/cli-streams.json)

[Long Unicode searches](blood-architecture.md#long-unicode-searches) favored Metal on 36 of 48 comparisons with Blood in the first run. Blood was faster on all five reserved Rust patterns. After tuning, Metal won 42 comparisons with Blood, lost three and left three inconclusive. It won all 48 comparisons with ripgrep. All four programs returned identical lines in order across 4,096 launches. Both runs saw CPU and I/O pressure. [CSV](blood-phrases.csv) · [First run](../bench/cli-phrases-before.json) · [Second run](../bench/cli-phrases.json)

[Unicode fixed strings](blood-architecture.md#unicode-fixed-strings) checked complete output for 15 patterns over 115,000 generated lines. The final run favored Metal on elapsed time, CPU time and peak RSS across all 45 comparisons with Blood and all 45 with ripgrep. These cases guided tuning. Both runs saw CPU pressure. [CSV](blood-folding.csv) · [First run](../bench/cli-folding-before.json) · [Final run](../bench/cli-folding.json)

[Repeated text with context checks](blood-architecture.md#repeated-text-with-context-checks) ran 15 patterns over 3,725 files. Metal finished before Blood in **450 of 450** timed pairs and before ripgrep in **450 of 450**. All 1,440 launches matched Python. [Patterns, medians and intervals](blood-guards.csv) · [Raw observations](../bench/cli-guards.json)

[The native decoder replay](blood-architecture.md#zstandard-search) used the same six Zstandard inputs. Metal had lower median elapsed time, CPU time and peak RSS than Blood and ripgrep on all six inputs. The simultaneous 95% intervals favored Metal in all 18 comparisons with each tool. It finished before Blood in 178 of 180 measured pairs and before ripgrep in 179 of 180. All 768 outputs matched Python. The laptop recorded CPU pressure and an increase in the CPU throttle counter. [Download the comparisons](blood-codec.csv).

[The first Zstandard decoder](blood-architecture.md#first-in-process-decoder) compared in-process decoding with Blood, ripgrep and the earlier pipeline. Metal used less peak memory than Blood on all six workloads. Blood had lower median elapsed and CPU times on all six. Adjusted intervals favored Blood on five for both measures and left the repeated lines unresolved. All 768 outputs matched Python. The laptop recorded CPU pressure, an increase in the CPU throttle counter and I/O pressure. [Download the comparisons](blood-zstandard.csv).

[Twelve regular expressions with alternatives](blood-architecture.md#regular-expression-alternatives) used ordered paths on one CPU. Metal finished before Blood in **359 of 360** measured pairs and before ripgrep in **360 of 360**. Across elapsed time, CPU time and peak RSS, simultaneous 95% intervals favored Metal in 36 of 36 comparisons with Blood and 36 of 36 with ripgrep. All 1,536 outputs matched Python. The laptop recorded CPU pressure, an increase in the CPU throttle counter, GPU throttling and I/O pressure. The executable grew by 6,128 bytes. [Download the comparisons](blood-choices.csv).

[Sixteen recursive commands](blood-architecture.md#recursive-search) started with one directory each, including discovery and filtering in the timing. Metal finished first in **474 of 480** timed pairs against Blood and **479 of 480** against ripgrep. The simultaneous 95% intervals favored Metal on elapsed time, CPU time and peak RSS for all 16 commands against both tools. All 1,536 outputs matched Python. The laptop recorded CPU pressure, an increase in the CPU throttle counter and GPU throttling. The executable grew by 20,137 bytes. [Download all comparisons](blood-recursive.csv).

[Twelve lookahead and lookbehind searches](blood-architecture.md#lookahead-and-lookbehind) used local patterns on 3,725 source files. Metal finished first in **350 of 360** timed pairs against Blood and **360 of 360** against ripgrep. Across elapsed time, CPU time and peak RSS, the simultaneous 95% intervals favored Metal in 36 of 36 comparisons with Blood and 36 of 36 with ripgrep. All 1,152 outputs matched Python. The laptop recorded CPU pressure, throttling and I/O pressure. The executable grew by 12,340 bytes. [Download all comparisons](blood-lookaround.csv).

[Eight searches for repeated text](blood-architecture.md#searches-for-repeated-text) include two patterns published by Blood. Metal finished first in **240 of 240** timed pairs against Blood and **240 of 240** against ripgrep. Across elapsed time, CPU time and peak RSS, the simultaneous 95% intervals favored Metal in 24 of 24 comparisons with Blood and 24 of 24 with ripgrep. All 768 outputs matched Python. The laptop recorded CPU pressure, throttling and I/O pressure. Metal supports a single capture and the executable grew by 6,664 bytes. [Download the comparisons](blood-backrefs.csv).

[Eight searches without fixed text](blood-architecture.md#searches-without-fixed-text) test repeated sets of bytes on 3,725 files. Metal finished first in **239 of 240** timed pairs against Blood and **240 of 240** against ripgrep. The simultaneous 95% intervals favored Metal on all 24 comparisons per tool across elapsed time, CPU time and peak RSS. The executable grew by 1,404 bytes. The laptop recorded CPU pressure, throttling and memory pressure. [Download all results](blood-runs.csv).

[Eight regular expression searches](blood-architecture.md#eight-regular-expression-searches) matched Python over 3,725 files. Metal finished first in 235 of 240 timed pairs against bgrep and 239 of 240 against ripgrep. All 48 adjusted intervals favored Metal across elapsed time, CPU time and peak RSS. The laptop recorded CPU pressure and throttling. [Download the comparisons](blood-regex.csv).

The [large disk comparison](blood-architecture.md#disk-usage-on-395600-entries) covers 395,600 entries below the root. Metal finished first in 120 of 120 pairs against bdu. All [12 timer intervals and eight memory intervals](blood-scale.csv) favored Metal. Separate memory launches included every worker. The hard-link tree differs from Blood’s own Linux benchmark.

The [12 disk summaries](blood-architecture.md#disk-summaries-against-bdu) compare ldu and bdu on two warm local trees. Metal finished first in 353 of 360 measured pairs. All [36 adjusted intervals](blood-space.csv) favored Metal. Each output matched GNU du and an independent file count by device and inode. Peak RSS covers the largest process only.

The [18 bawk categories](blood-architecture.md#eighteen-bawk-categories) use local programs and generated data. Metal finished first in 533 of 540 pairs. All [54 adjusted intervals](blood-awk.csv) favored Metal for elapsed time, CPU time and peak RSS. Seven operations overlap the earlier field study. Blood’s exact workload files remain unavailable. The shared laptop recorded CPU, I/O and memory pressure and throttling.

[Multiple JSON keys](blood-architecture.md#multiple-json-keys) · [All 54 comparisons](blood-compound.csv) · [Raw trials](../bench/cli-compound.json)

Across nine queries with multiple JSON keys, adjusted intervals favored Metal in 27 of 27 comparisons with Blood and 27 of 27 with jq. All 864 outputs matched Python. Grouping 150,000 requests by status and method took 169.04 ms at the median, against 706.95 ms in bjq and 1689.07 ms in jq. These warm-file runs used one logical CPU on a shared Linux laptop.

[JSON field updates](blood-architecture.md#json-field-updates) covers nine queries. Metal finished before Blood in **270 of 270** measured pairs and before jq in **270 of 270** on this laptop. [Commands, medians and intervals](blood-updates.csv) · [All 864 launches](../bench/cli-updates.json)

[JSON grouping and ordering](blood-architecture.md#json-grouping-and-ordering) covers nine queries. Metal finished before Blood in **270 of 270** measured pairs and before jq in **270 of 270** on this laptop. [Commands, medians and intervals](blood-groups.csv) · [All 864 launches](../bench/cli-groups.json)

The [five published bjq commands](blood-architecture.md#published-bjq-commands) used newly generated inputs of the published sizes. Metal finished before Blood in 150 of 150 pairs on those commands and 60 of 60 pairs on two extra cases. Replacing 2,500 keys took 2.64 ms with the updated writer, 157.20 ms with the previous compiler and 9.62 ms with bjq. The [CSV](blood-objects.csv) includes all 42 adjusted intervals. The shared host reported CPU pressure, I/O pressure and throttling.

The [JSON Lines comparison](blood-architecture.md#twelve-json-queries-against-bjq) covers 12 queries on two generated datasets. Metal ljson finished sooner in all 360 measured pairs against Blood bjq. All [36 simultaneous intervals](blood-queries.csv) favored Metal across elapsed time, CPU time and peak resident memory. The shared host recorded CPU pressure and throttling. Full jq coverage remains open.

The separate [field operation study](blood-architecture.md#ten-field-operations-against-bawk) compares one Metal utility with Blood bawk on three generated files from 57 MiB to 1.132 GB. Metal had lower medians and favorable adjusted intervals on [all 30 comparisons](blood-fields.csv). The [raw measurements](../bench/cli-fields.json) include host pressure warnings. These operations overlap earlier text tests.

See the [22-program Levenshtein run](../evaluation/distance/README.md#full-field) and [command-line benchmarks](../evaluation/cli/README.md) for the inputs and scope of the homepage charts.

## Rune scene updates

[Paired trials](../bench/bridge) compare the original per-bit CRC32C loop with hardware dispatch on identical Linux modules. Each call checks the full module before executing it. The [raw timings](bridge.json) include both CPU families, the runner IDs and the order of each batch. These trials measure the app's state updates before painting. They do not measure compiler speed, an entire UI frame or another language.

## Bitwise proof checks

[Fresh-process checks](word-checks.md) compare the same XOR, fault recovery and mask laws before and after automatic bitwise verification. The report includes failures, the explicit local mode, a clamp control and the original timings.

## Three programs

The [source study](tokens.md) counts the complete submissions. This follow-up builds or runs those same files for 11 configurations, including the same C programs with two compilers. Each configuration passed all 112 cases. The three functions do very little work. These results say more about tool startup, linking and process overhead than about sustained throughput.

| Program | Metal build | Strict build | GCC build | Clang build | Rust build | Strict ELF |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clamp | 0.236 ms | 0.252 ms | 23.243 ms | 33.078 ms | 99.232 ms | 580 B |
| Median | 0.224 ms | 0.261 ms | 22.911 ms | 32.442 ms | 99.802 ms | 588 B |
| Interval membership | 0.242 ms | 0.321 ms | 22.758 ms | 32.868 ms | 98.517 ms | 596 B |

These are medians of 31 measured blocks after two warmups. The [driver](../bench/matched.py) shuffles all 33 combinations within each block. Each build starts with a new output directory. The [raw record](../bench/matched.json) includes the execution order, tool versions, build settings, source hashes, program hashes, sizes and individual readings. Metal strict checked one exact law per program with the built-in order checker and external solvers disabled. It produced the same executable bytes as regular Metal in each case.

### How much longer did the other compilers take?

Each entry divides the other compiler's elapsed time by strict Metal's time in the same block. The geometric mean of those 31 ratios differs from dividing the two medians. Parentheses give simultaneous 95% intervals across all nine comparisons. The [paired analysis](../evaluation/stats/timings.py) resamples log ratios 10,000 times with seed 20261212 and applies a Bonferroni correction. The intervals describe this shared host and assume independent blocks. They cannot remove background load or differences in the amount of work each tool performs.

| Program | GCC / strict Metal | Clang / strict Metal | rustc / strict Metal |
| --- | ---: | ---: | ---: |
| Clamp | 89.77 (78.66 to 98.52) | 126.69 (112.47 to 137.87) | 374.68 (329.16 to 409.37) |
| Median | 84.66 (79.80 to 89.44) | 121.14 (114.43 to 127.80) | 362.78 (342.59 to 383.17) |
| Interval membership | 69.92 (66.87 to 72.72) | 101.35 (97.23 to 105.82) | 302.91 (290.01 to 315.66) |

These three Rust comparisons cleared the 100× build target locally. The [larger build studies](../evaluation/builds/README.md) exercise different programs and compiler profiles. No language-wide speed ratio follows from these observations.

### Run conditions

The test used one logical CPU on a shared Intel Core i9-14900HX running Linux x86-64. A low-priority process timed each command from `posix_spawn` through blocking `waitpid`, then checked the status and output. Commands included compiler startup and linking. Rust used an optimized build and a prepared `anyhow` dependency. Go used a warm build cache and one worker. GCC and Clang used `-O2`. GCC linked the assembly submissions against libc. Python, Ruby and Lua have launch and memory results only. File sizes exclude installed libraries. The tools differ in validation, startup, runtime support and optimization.

The first artifact per task and implementation ran the complete input set. Later builds had to produce byte-identical files. Every timed launch had to print the exact answer followed by a newline. The timed inputs were `42`, `73 9 42` and `9 42 73`. Timings include a write to a temporary file. Seven separate [memory observations](../bench/resident.py) used a full pipe to read resident memory at the first output write. This includes shared pages and can miss a higher peak.

With the [Metal revision](https://github.com/ParkerrDev/metal-lang/commit/4448379) used here, install the [benchmark dependencies](../Makefile), place the listed tools on PATH and choose an available CPU. The run used CPU 10. A new run writes to `build/matched.json`. It leaves the published observations intact.

```sh
make metal
nice -n 15 taskset -c 10 .venv/bin/python -B bench/matched.py
python3 -B -c 'from bench import matched as m; import json; print(m.build_intervals(json.loads(m.REPORT.read_bytes())))'
```

## Launch time and memory

### Register calls in key lookups

The [latest run](chain-registers.csv) compares [register calls](https://github.com/ParkerrDev/metal-lang/commit/fdd6028) with [the previous compiler](https://github.com/ParkerrDev/metal-lang/commit/b33935c) on the same high-level programs. The compiler keeps the argument in a register and puts groups of up to 32 comparisons in execution order. The 100,000-function program contains 100,000 comparisons and 3,124 jumps between groups. Its executable shrank from 4,200,514 to 1,716,148 bytes. Both versions check the whole file at startup.

| Functions | Build, ms | Prior build, ms | Launch, ms | Prior launch, ms | Peak RSS, KiB | Prior peak RSS, KiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 1.626 | 1.640 | 0.178 | 0.192 | 548 | 548 |
| 10,000 | 13.715 | 13.817 | 0.215 | 0.311 | 544 | 560 |
| 100,000 | 139.374 | 141.224 | 0.568 | 3.456 | 1,548 | 4,104 |

Metal used 0.163 times the previous launch time at the largest size (simultaneous 95% interval 0.150 to 0.176). Its build time ratio was 0.992 (0.974 to 1.011). None of the three build comparisons resolves a change in compilation speed. At 1,000 functions the launch comparison against prior Metal is also inconclusive.

The table below gives median time in milliseconds from process creation through exit, including one input and one printed answer. Every case ran on one logical CPU of a shared Intel Core i9-14900HX with Linux x86-64. Each median is the 15th of 30 ordered measurements after two warmups. The [raw archive](../bench/chain-registers.json) contains the input, order, tool versions, executable hashes, 720 measured launches and 180 measured builds. Compare ratios within a run. Background activity and CPU placement differed between runs.

| Compiler and flags | 1,000 functions | 10,000 functions | 100,000 functions |
| --- | ---: | ---: | ---: |
| Metal | 0.178 | 0.215 | 0.568 |
| Clang `-O2` | 0.385 | Build timed out | Build timed out |
| GCC `-O2` | 0.381 | Build timed out | Build timed out |
| Rust `-O2` | 0.526 | Build timed out | Build timed out |
| Clang `-O2 -fno-inline` | 0.388 | 0.488 | 1.294 |
| GCC `-O2 -fno-inline` | 0.416 | 0.826 | 4.773 |
| Clang development | 0.426 | 0.867 | 6.193 |
| GCC development | 0.463 | 1.259 | 8.787 |
| Rust development | 0.640 | 1.661 | 11.597 |

At 100,000 functions Clang with inlining disabled was the fastest peer measured. Metal took 0.447 times as long in paired blocks (0.429 to 0.464) and used 1,548 versus 5,108 KiB of peak resident memory. At 1,000 functions, ordinary optimized Clang, GCC and Rust all completed. Their executable sizes were 30,896, 34,976 and 371,512 bytes, respectively, compared with 17,683 bytes for Metal.

The optimized Rust builds used rustc 1.99.0 with optimization level 2, one code generation unit, stripped symbols and a prepared dependency. Each had a time limit of 210 seconds, 4 GiB of address space, a 256 MiB stack and 512 MiB worker stacks. The development and C executables match the earlier comparison byte for byte. Four missing C builds come from that trial. Two optimized Rust builds exceeded the time limit in this one. No timeout counts as a win. Startup overhead matters on this artificial workload, which cannot establish a general runtime or memory ranking.

The [register driver](../evaluation/builds/registers.py) checks all 111,000 comparisons, replacement values and group exits against the generated sources. It verifies the old code separately. The [proof](verification.md#register-calls) covers the order and result of a chain under the stated instruction model. The benchmark does not run external proof search.

### Conditional moves in key lookups

Metal can select between small integer literals and values already read by the comparison. For these simple comparisons the x86-64 compiler emits a conditional move. It keeps branches when evaluating the other arm could change the result or raise an error. The source programs are unchanged.

In the [paired trial](chain-select.csv), the 100,000-function executable shrank from 7,700,514 to 4,200,514 bytes. Its median peak resident memory fell from 7,460 to 4,104 KiB. Time from launch to exit fell from 6.688 to 2.769 ms. The geometric mean of paired time ratios was 0.444 with a simultaneous 95% interval of 0.410 to 0.486. The build time ratio was 1.015 (0.963 to 1.080). This run leaves the effect on compilation time unresolved.

| Functions | Build, ms | Prior build, ms | Launch, ms | Prior launch, ms | Peak RSS, KiB | Prior peak RSS, KiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 0.836 | 0.850 | 0.133 | 0.147 | 556 | 556 |
| 10,000 | 7.048 | 7.127 | 0.224 | 0.315 | 544 | 756 |
| 100,000 | 75.484 | 76.028 | 2.769 | 6.688 | 4,104 | 7,460 |

Each cell is the 15th of 30 ordered measurements after two warmups. The trial used one logical CPU on a shared Intel Core i9-14900HX running Linux. The following table compares median time from process creation to exit in milliseconds for the same arguments.

| Compiler and flags | 1,000 functions | 10,000 functions | 100,000 functions |
| --- | ---: | ---: | ---: |
| Metal | 0.133 | 0.224 | 2.769 |
| Clang 23.1.5 `-O2` | 0.246 | Timed out during build | Timed out during build |
| GCC 16.2.1 `-O2` | 0.259 | Timed out during build | Timed out during build |
| Clang `-O2 -fno-inline` | 0.264 | 0.324 | 0.845 |
| GCC `-O2 -fno-inline` | 0.292 | 0.662 | 4.455 |
| Clang development | 0.285 | 0.583 | 4.720 |
| GCC development | 0.335 | 1.006 | 7.640 |
| Rust development | 0.455 | 1.372 | 10.587 |

Clang with inlining disabled was fastest on the largest program. Metal took 3.286 times as long in paired measurements (3.063 to 3.568) and used less peak memory (4,104 versus 4,920 KiB). At 1,000 functions both ordinary optimized C executables were smaller than Metal's 42,514 bytes. Clang produced 30,896 bytes and GCC produced 34,976 bytes.

Each optimized C build had a wall-clock limit of 210 seconds, 3 GiB of address space and a 192 MiB stack. The timeouts leave four missing results. They do not count as wins. The separate runs with inlining disabled kept function boundaries available to the optimizer. Both optimized C profiles used stripped executables. The development builds used the [earlier study's settings](chain-builds.csv) and matched the archived binaries byte for byte. Linkage and runtime support differ across toolchains.

### How to reproduce both comparisons

The earlier [measurement driver](../evaluation/builds/selection.py) rebuilds each Metal executable with the integrated check for integer bounds and no external solver. The trials compare the [conditional moves](https://github.com/ParkerrDev/metal-lang/commit/83e13d0) against [the previous compiler](https://github.com/ParkerrDev/metal-lang/commit/e8926ea). Each pair ran in a shuffled order on one logical CPU. Every timed build started a new process with no output file. Before recording a time, the driver checked the exit status. After timing, it checked the complete output file against the initial build.

For the two Metal versions, Rust, GCC and Clang, each launch includes process creation, argument parsing, every function in the chain, printing one result and exit. Metal also checks the whole executable on startup. The timer measures elapsed time and peak resident memory with Linux `wait4`. Each implementation receives the same argument in a paired block. Seven checks per executable include the signed endpoints and values inside and outside the key set. Every timed answer must match. The [raw record](../bench/chain-select.json) includes both warmups and all 30 measured blocks, their order, arguments, file hashes and configuration.

The [Lean model](../proofs/Select.lean) proves that a match produces a negative result, which cannot match a later key. With all keys from zero through `n-1` represented, any order returns `-x-1` for an input in that range and `x` otherwise. The result fits a signed word. The driver checks the constants, argument slot, condition, return and every tail jump in all 111,000 emitted functions. The model assumes the instructions have their stated semantics. This is separate from [the executable clamp proof](verification.md#independent-checks).

Run from a full clone on x86-64 Linux with the same tools as the [chain builds](../bench/chain-builds.json) and GNU binutils. A clean working directory under `build` keeps any earlier measurements separate. The driver checks stripped compiler hashes and the original Rust library and development image hashes. Different toolchains can produce different bytes.

```sh
mkdir -p build
work=$(mktemp -d "$PWD/build/select.XXXXXXXX")
for rev in e8926ea 83e13d0 b33935c fdd6028; do
  mkdir "$work/$rev"
  git archive "$rev" | tar -xf - -C "$work/$rev"
  make -C "$work/$rev" slop
done
(cd bench/rust && cargo build --locked --release)
python3 -B -m evaluation.builds.selection --prepare-peers "$work/peers" \
  --library bench/rust/target/release/deps/libanyhow-686742d1c8b7bb63.rlib
for cc in gcc clang; do
  for size in 1000 10000 100000; do
    python3 -B -m evaluation.builds.selection --prepare-c "$cc" --size "$size" --no-inline \
      --optimized "$work" || echo "No separate-function $cc image for $size"
    python3 -B -m evaluation.builds.selection --prepare-c "$cc" --size "$size" \
      --optimized "$work" || echo "No optimized $cc image for $size"
  done
done
python3 -B -m evaluation.builds.selection --collect "$work/peers" \
  --current "$work/83e13d0/kern" --prior "$work/e8926ea/kern" \
  --optimized "$work" --out "$work/selection.json"
python3 -B -m evaluation.builds.registers --prepare-rust "$work" \
  --library bench/rust/target/release/deps/libanyhow-686742d1c8b7bb63.rlib
python3 -B -m evaluation.builds.registers --collect "$work/peers" \
  --current "$work/fdd6028/kern" --prior "$work/b33935c/kern" \
  --optimized "$work" --rust "$work" --out "$work/registers.json"
```

To recalculate the intervals from the published measurements without compiling anything, run `python3 -B -m evaluation.builds.registers` for the latest run or `python3 -B -m evaluation.builds.selection` for the previous one. The intervals are simultaneous across the paired build, launch and memory comparisons. A ratio below one favors the newer Metal build. An interval crossing one leaves the comparison unresolved. Background activity, the small number of blocks and the artificial shape of this program limit what the results establish.

### Previous startup trial

The earlier [launch trial](chain-startup.csv) uses the same GCC, Clang and Rust executables as the [chain build trial](chain-builds.csv). Each program visits every function in the chain. The timer includes process creation, input parsing, the chain, output and exit. Metal also checks its executable at startup. See [file integrity](resilience.md#file-integrity).

| Functions | Metal (ms) | Prior Metal (ms) | Clang (ms) | GCC (ms) | Rust (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 0.142 | 0.617 | 0.282 | 0.299 | 0.430 |
| 10,000 | 0.315 | 5.016 | 0.557 | 0.952 | 1.310 |
| 100,000 | 5.768 | 54.854 | 4.314 | 7.512 | 10.063 |

Each cell is the nearest-rank median (15th of 30 ordered launches) after two warmups on a shared Linux x86-64 laptop. Runtime inputs and order are paired. For 100,000 functions the estimated Metal to Clang time ratio is 1.179 with a simultaneous 95% interval of 0.998 to 1.373. That interval includes equality. Peak resident memory was 7,460 KiB for Metal and 7,456 KiB for prior Metal. The verifier adds 66 bytes to each x86-64 pure executable.

The [driver](../evaluation/builds/startup.py) compares the emitted function bytes with those of the previously checked image, audits the new file and checks every timed answer. The [raw runs](../bench/chain-startup.json) include order, inputs and executable identities. The C and Rust compilers used unoptimized development builds. The comparison does not establish performance against optimized production builds.

## Build scaling

Build figures below come from earlier compilers. The site's build chart uses the [later tail-call trial](chain-builds.csv) through 100,000 functions. In that trial Metal built the largest program in 87.601 ms. The paired Rust to Metal ratio was 88.99 with a simultaneous 95% interval of 64.02 to 98.70. This fell short of the 100× target. The previous startup trial reused those binaries for its baselines and rebuilt Metal with the updated verifier. [Earlier launch figures](chain-process.csv) remain available for reproduction.

On 2026-12-13 Metal built a chain of 10,000 functions in a median 17.183 ms. The previous compiler stopped at declaration 2,049. The [name index](verification.md#name-lookup) replaces a linear scan and packs argument types by arity. A one-argument function uses 200 bytes of metadata, down from 416. The larger capacity increases the x86-64 compiler's zero-initialized static reservation from 64,987,688 to 79,012,424 bytes. Resident memory depends on which pages the process touches.

| Functions | Metal, ms | Prior Metal, ms | Rust, ms | GCC, ms | Clang, ms | Paired Rust / Metal (95% interval) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 2.941 | 5.121 | 125.875 | 225.042 | 78.451 | 42.20× (40.67 to 43.42) |
| 10,000 | 17.183 | Capacity exceeded | 775.637 | 2,113.691 | 482.352 | 44.21× (42.75 to 45.50) |

| Functions | Metal ELF, bytes | Rust ELF, bytes | GCC ELF, bytes | Clang ELF, bytes |
| ---: | ---: | ---: | ---: | ---: |
| 1,000 | 82,443 | 493,368 | 100,512 | 112,816 |
| 10,000 | 820,443 | 1,357,368 | 858,272 | 1,050,800 |

File sizes exclude shared libraries. Runtime dependencies and default linkage differ. These figures describe the output files only. At 1,000 functions both Metal versions emitted the same bytes.

Each function checks a distinct key, maps a match to a negative result and passes the value to the preceding function. Every call traverses the whole chain. The [driver](../evaluation/builds/scale.py) checked every key and four other signed inputs for each compiler and size, then verified each output's bytes and seven inputs per build. The [replay tests](../evaluation/builds/test_scale.py) also run examples under AArch64 emulation. Metal rejects the 100,000-function source at the 1 MiB input limit. A shorter identity chain reaches 32,768 functions on both targets.

The timer covers one fresh compiler process through exit, including emission and linking for the chain. Each trial starts without an output file. Dependencies and filesystem caches are warm. The tools are Metal in its default profile, rustc 1.99.0 at optimization level zero with one codegen unit and a prebuilt `anyhow`, GCC 16.2.1 and Clang 23.1.5 at `-O0`. Each builds a complete CLI. Input equivalence covers canonical signed decimal arguments. Parsing, libraries, runtime and ABI differ. Separate exploratory optimized builds of the 10,000-function chain ended with a rustc segmentation fault and a 45-second GCC timeout. There is no optimized language ranking.

### Four utilities

Each cell shows median milliseconds for the compiler invocation. Both Metal revisions produced exactly the same bytes in both profiles. The `lfetch` timer includes solving and ends at the network module, before host assembly and linking. The [full application checks](../evaluation/builds/README.md#application-checks) cover the linked program.

| Tool | Prior fast | Fast | Prior optimized | Optimized |
| --- | ---: | ---: | ---: | ---: |
| lgrep | 2.064 | 1.672 | 2.035 | 1.670 |
| lfind | 2.673 | 1.945 | 2.610 | 1.873 |
| lls | 1.970 | 1.605 | 1.958 | 1.634 |
| lfetch | 9.768 | 8.845 | 9.837 | 8.852 |

[Raw observations](../bench/scale-builds.json) · [All 15 comparisons and intervals](scale-builds.csv) · [Reproduction](../evaluation/builds/README.md#deep-dependency-builds)

One shared Intel Core i9-14900HX Linux x86-64 host ran the driver and children on CPU 0. Two warmup blocks preceded 30 randomized blocks, with each compiler first in half of each pair. All 750 measured builds are retained, including a 9.396 s GCC observation. Times are nearest-rank medians. Ratios are geometric means of within-block ratios. Intervals use 10,000 paired bootstrap draws and simultaneous 95% coverage across 15 comparisons with Bonferroni tails. The local workload remains unscored and falls short of the 100× Rust goal.

## Strict builds

On 2026-12-13 the [order checker](language.md#integer-order-proofs) and Z3 produced identical executables for four small programs with separate strict laws. The full clamp uses a helper with input and output contracts, then checks idempotence and exclusion of out-of-range results. The shorter clamp proves equivalence to a conditional expression. Median and between each use three signed inputs.

| Program | Output | Metal with Z3, ms | Metal with order, ms | Paired Z3 time / order time |
| --- | --- | ---: | ---: | ---: |
| Full clamp | New | 9.573 | 0.878 | 11.44× |
| Full clamp | Replace | 9.591 | 0.953 | 10.48× |
| Clamp | New | 9.188 | 0.426 | 22.33× |
| Clamp | Replace | 9.973 | 0.475 | 20.46× |
| Median | New | 10.025 | 0.490 | 20.11× |
| Median | Replace | 9.877 | 0.559 | 18.08× |
| Between | New | 8.976 | 0.534 | 17.01× |
| Between | Replace | 9.297 | 0.633 | 15.04× |

The [Rust clamp](../bench/rust/src/main.rs) implements the same signed computation without the proof checks. Optimized rustc with a prepared `anyhow` dependency took 114.311 ms for a new file and 113.821 ms for replacement. The paired Rust / order ratios were 130.56× and 119.01× respectively. Rust's other two fixtures parse u32, so the Rust comparison covers only the signed clamp. This small public pilot cannot establish leadership in the registered clean or warm build suites.

The [original driver](../evaluation/builds/history/order-pilot.py) used one Intel Core i9-14900HX Linux x86-64 host, two warmup blocks and 30 measured blocks per case and output state. Each build launched a new compiler process. The order of the cases was randomized, with every permutation of the compilers equally represented per case. The measurement includes compiler startup through exit, with the same source, OS caches retained and dependencies prepared. Replacement starts with a previous executable. Neither state uses compiler sessions. The 540 measured builds each passed their output checks outside the timer. Each Metal image also passed its integrity check.

Times are nearest-rank medians. Ratios are geometric means of paired times. The [CSV](order-builds.csv) includes simultaneous 95% intervals from 10,000 paired bootstrap draws with Bonferroni correction over ten comparisons. The [raw observations](../bench/order-builds.json) include commands, tool and image hashes, example outputs and warmups.

```sh
make metal solver
(cd bench/rust && cargo build --locked --release)
python3 -B -m evaluation.builds.order --collect build/local-order.json
python3 -B -m evaluation.builds.order
```

The last command validates and analyzes the archived observations. The [collection command](../evaluation/builds/order.py) reconstructs the compiler used for the pilot in a temporary directory and writes a fresh record with its own driver hash.

## Clamp replay

The homepage uses the [latest checked run](../bench/clamp-recheck.json).
The date, compiler revision and observed host conditions travel with the raw
measurements. This small program limits one input to the range 0 through 100.
The timer includes process startup and output. The memory column samples
resident memory when the program writes its answer. Neither the timing nor
the memory sample enters the Language Index.

Run `make compare` with the full pilot toolchain installed. From the same
clean checkout, use the host log printed at the end to refresh the site.

```sh
python3 -m bench.clamp_study "$HOST_LOG" "$(git rev-parse HEAD)"
make site
make site-check
```

The importer checks the output digest, every trial, the field of implementations
and the token counts. The process log stays local.

## Original clamp benchmark pilot

Exploratory only. The host, sampling, workload and cache setup do not qualify for M1 or a comparative claim. These timings cannot establish a 100× compilation result, even when an individual ratio is larger.

One local run on 2026-12-12 on an Intel Core i9-14900HX, x86-64 Linux. Every program receives a valid, canonical signed decimal i64 and prints its value limited to 0 through 100. These are medians for one small command-line application. [Raw observations](../bench/results.json) and [driver](../bench/measure.py) are included.

| Implementation | Build ms | Launch through exit µs | ELF bytes | Source tokens | RSS at output KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Metal | 0.468 | 326.6 | 514 | 13 | 16 |
| Metal+laws | 9.131 | 304.7 | 623 | 89 | 20 |
| C | 27.629 | 569.7 | 14496 | 112 | 1988 |
| C++ | 165.805 | 1278.3 | 14480 | 126 | 4212 |
| Rust | 113.876 | 749.7 | 371592 | 98 | 2352 |
| Branches | 0.565 | 308.3 | 574 | 30 | 20 |
| Strict | 9.539 | 333.3 | 623 | 89 | 16 |
| Bend | 429.192 | 809.0 | 50064 | 255 | 2520 |
| Go | 58.595 | 1472.6 | 1601698 | 80 | 2532 |
| Lean | 347.717 | 2862.3 | 4484400 | 59 | 9304 |
| Swift | 295.878 | 2655.3 | 22368 | 44 | 9696 |
| Zig | 89.451 | 730.1 | 6008 | 130 | 2176 |
| Zero | 27.797 | 574.0 | 36296 | 116 | 1676 |
| Python | n/a | 9562.0 | n/a | 22 | 10052 |
| Ruby | n/a | 25984.7 | n/a | 19 | 13364 |
| Lua | n/a | 814.1 | n/a | 24 | 2680 |

Metal uses `min` and `max`. Branches expresses the same calculation with conditionals. Metal+laws adds a parameterized clamp, a precondition, a postcondition, idempotence and an impossibility claim. Strict challenges each external property against an arbitrary replacement function. The comparison programs have no proof workload. The 514-byte Metal executable includes decimal input, output and a startup checksum.

Rust took about 243 times as long to compile as plain Metal in this sample. With the full strict checks, the ratio was about 11.9. The strict build missed the 100 times goal. The 13-token Metal program benefits from implicit decimal input and output. Its proof-bearing counterpart takes 89 tokens. The [three-task token comparison](tokens.md) uses the short implementation with one additional law for its strict variant, so its strict counts differ from this table.

## Reproduction

Run `make compare` for the wider suite, or `make bench` for Metal, C, C++ and Rust. The wider suite installs Zig in the local virtual environment, uses available commands for the other languages, and writes `build/compare.json`. The compact suite writes `build/bench.json`. Put the extra toolchains on PATH. The [Zero 0.3.4 Linux musl x64 release](https://github.com/vercel-labs/zerolang/releases/tag/v0.3.4) was checked against release SHA-256 `f3b33204a559734e994f71400535fe047b2ede66a2c1dbea2a87a8ae5831fc50`. Set `GO` to the Go compiler path if your shell uses a version manager without a default toolchain.

The run used GCC/G++ 16.2.1, rustc 1.99.0, Go 1.26.11, Swift 6.4.3, Lean 4.34.0, Bend 2.0.40, Zig 0.17.1, Zero 0.3.4, Python 3.14.10, Ruby 3.4.13 and Lua 5.5.1. The Zero projection is imported before every compilation. Versions of source snapshots used for design can differ from installed toolchains.

## Method

- Seven fresh output builds after warmup in randomized order, with matching outputs checked at seven inputs including both i64 extremes. Compiler and linker startup count. Tool installation, dependency preparation, Metal bootstrap and the Rust dependency build are excluded. Toolchain caches can remain warm. The compact suite uses 15 builds.
- C and C++ use GCC with optimization and stripping. Rust uses optimized rustc with a prebuilt anyhow dependency. Swift uses `-O`, Go uses its usual optimizer and stripped output, and Zig uses ReleaseSmall with a fresh local cache. Lean emits C then uses leanc. Bend emits its default binary. Zero uses its tiny profile. The three script runtimes have no separate build or ELF measurement. The timings include differences between toolchains and runtime conventions.
- Process time covers spawning an executable, parsing one input, computing, writing to the null device and exiting. It uses 50 runs per case after warmup, or 100 for the compact suite. This does not isolate inner-loop performance.
- The [memory sampler](../bench/resident.py) takes seven separate measurements. A full pipe holds the child at its first output write. The sampler confirms a blocked pipe writer, reads Linux smaps_rollup, drains the pipe and checks the result. RSS includes shared resident pages. It is one point in time, distinct from peak use, compiler memory and incremental private memory. Hosts that hide wait channels or memory accounting can return unavailable readings.
- The token metric uses o200k_base on whole fixture files including whitespace, I/O and any separate laws. It excludes build files, libraries, graph artifacts and agent prompts. Error paths and valid input spellings outside the corpus differ. Zero's fixture handles canonical negative inputs before using its narrower parser. Bend accumulates a bounded positive result. Neither claims a general i64 parser.

## Checking the addition laws

[Method and reproduction](../evaluation/proof_tasks/README.md#addition-in-three-languages) · [Metal source](../examples/induction.kn) · [Raw observations](../bench/proof-addition.json) · [CSV](proof-addition.csv)

Each process checks one recursive definition and four proofs over all natural numbers. The three checkers also rejected all four false variants apiece. The first three public tasks share this definition. The fourth law is a helper.

| Checker | Elapsed ms | CPU ms | Peak RSS KiB | Source tokens | Source bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Metal | 0.826 | 0.630 | 556 | 115 | 313 |
| Lean | 242.113 | 257.885 | 492,788 | 310 | 886 |
| Bend | 175.565 | 482.733 | 115,104 | 542 | 1,266 |

Each timing and memory column reports the lower median across 30 shuffled blocks on a shared i9-14900HX. Elapsed time includes process startup. CPU time sums worker activity. The separate Lean replay of the Metal laws is outside the timer. Tokens cover the measured source files under `o200k_base`. This unscored pilot leaves 21 additional tasks, agent effort, independent validation and the cost of checking larger libraries open.

## Proofs about sets

[Metal, Lean and Bend](../evaluation/proof_tasks/README.md#sets-in-three-languages) checked self-union and membership on bit lists of arbitrary lengths. Median elapsed times were 0.517 ms, 142.420 ms and 99.456 ms respectively over 30 fresh processes per tool. The complete examples used 111, 426 and 451 source tokens. The clocks include startup and exclude the independent Lean replay. This pilot leaves authoring effort and the complete proof suite open. [CSV](proof-sets.csv) · [Trials](../bench/proof-sets.json)

## Pair direction

[Choosing the cheaper direction](../evaluation/distance/README.md#pair-direction) reduced elapsed time versus the prior Metal program by 16.7% on 88 words and 25.4% on 72. The paired intervals overlap equality against the new C and Rust programs. The [nine-program table](levenshtein-oriented.csv) includes fixed-order controls and the earlier executables. The [Metal source](../evaluation/distance/oriented.kn) adds checked laws. Its build took 64.21 ms at p50. A [separate check-and-build experiment](../evaluation/distance/README.md#cost-of-the-proofs) measured the cost of reusing a successful proof in a compiler session.

## Argument scanning

The [paired comparison](../evaluation/distance/README.md#argument-scanning) measured a 4.1% reduction in elapsed time on 88 words versus the previous compiler. Buffered Metal still took 4.1% longer than C. On 72 words neither comparison resolved a difference. Both lists favored Metal against Rust. The Rust to Metal warm build ratio was 248.21, with a simultaneous 95% interval of 236.86 to 259.21. Only this prepared program was timed here. The x86-64 executable grew by 140 bytes. The [separate argument test](../evaluation/distance/README.md#repeating-one-argument) found a benefit from 64 through 4,096 bytes at the tested lengths. See the [interactive race](https://parkerrdev.github.io/metal-lang/#distance), [medians](levenshtein-scan.csv) and [trials](../bench/distance-scan.json).

## Task loops

[Moving loop checks](../evaluation/distance/README.md#loop-checks) left the 88-word result inconclusive. On 72 words, buffered Metal's median fell from 3.81 to 3.65 ms. A 26.30 ms run for the previous compiler influenced the 10.2% paired reduction. That run used 4.04 ms of CPU time. Across all 30 pairs, process CPU time fell by 4.8%. C led by elapsed time on both lists. The new x86-64 executable grew by 189 bytes. The Rust to Metal warm build ratio was 255.05, with a simultaneous 95% interval of 217.20 to 302.11. This shared-host study used one application with prebuilt dependencies. The full warm and clean build targets remain open. See the [interactive race](https://parkerrdev.github.io/metal-lang/#distance), [medians](levenshtein-stream.csv) and [trials](../bench/distance-stream.json).

[Checked SIMD](../evaluation/distance/README.md#checked-simd) cut paired elapsed time by 7.4% on 88 words and 9.7% on 72 words against the previous optimized buffered Metal. C still took less time on both lists. The extra guards, scalar fallback and vector instructions added 345 bytes on x86-64. The Rust to Metal warm build ratio was 250.47, with a simultaneous 95% interval of 223.02 to 279.24. This is one application with prebuilt dependencies on a shared host. The full warm and clean build targets remain open. See the [interactive race](https://parkerrdev.github.io/metal-lang/#distance), [medians](levenshtein-vector.csv) and [trials](../bench/distance-vector.json).

The [optimized task profile](../evaluation/distance/README.md#optimized-profile) reduced buffered Metal's binary size by 4.6% on x86-64 and 19.6% on AArch64. The paired x86-64 timing intervals include no change between profiles. Optimized buffered Metal ran faster than Rust and slower than C on both lists. The Rust to Metal warm build ratio was 202.50, with a simultaneous 95% interval of 97.23 to 340.54. The lower bound falls below 100. Results cover one CLI with prepared dependencies on a busy shared machine. See the [interactive race](https://parkerrdev.github.io/metal-lang/#distance), [medians](levenshtein-optimized.csv) and [trials](../bench/distance-optimized.json).

In the [loop rotation comparison](../evaluation/distance/README.md#loop-rotation) buffered Metal took 9.1% less time than its previous build on 88 words. The interval on 72 words includes no change. The C version had lower point estimates on both inputs. The paired Rust to Metal warm build ratio was 296.99, with a simultaneous 95% interval of 234.21 to 382.57. The run used one program and prepared dependencies on a shared x86-64 machine. See the [interactive race](https://parkerrdev.github.io/metal-lang/#distance), [medians](levenshtein-rotation.csv) and [trials](../bench/distance-rotation.json).

The [call and index comparison](../evaluation/distance/README.md#registers-across-calls) measured 9.1% and 9.6% less elapsed time for the same buffered program on 88 and 72 words. Metal took 26% and 34% longer than C. It took 24% and 38% less time than Rust. The paired Rust to Metal warm build ratio was 263.13, with a simultaneous 95% interval of 189.71 to 339.34. This covers one program with dependencies already prepared. The interval comparing Metal's own warm builds includes one. See the [interactive race](https://parkerrdev.github.io/metal-lang/#distance), [medians](levenshtein-calls.csv) and [trials](../bench/distance-calls.json).

The [register reuse comparison](../evaluation/distance/README.md#register-reuse) rebuilt the same buffered Metal source with both compilers. Paired wall time fell by 15% on 88 words and 12% on 72. Buffered Metal finished sooner than Rust on both, but took 35% and 45% longer than C. The paired Rust to Metal warm build ratio was 207.03, with a simultaneous 95% interval of 191.25 to 223.94. The single CLI rebuild leaves project builds and cold caches untested. See the [interactive race](https://parkerrdev.github.io/metal-lang/#distance), [medians](levenshtein-registers.csv) and [trials](../bench/distance-registers.json).

The earlier [six-program comparison](../evaluation/distance/README.md#output-buffering-and-loop-code) holds the 64-column distance algorithm fixed. With both new loop code and batched writes, Metal took about 42% less paired wall time on 88 words and 53% less on 72 than the earlier direct program. Most of the reduction came from output batching. C remained faster on both lists. Against Rust the interval included a tie on 88 words and favored Metal on 72. These are exploratory measurements on a shared host. See the [interactive race](https://parkerrdev.github.io/metal-lang/#distance), [medians](levenshtein-focus.csv) and [trials](../bench/distance-focus.json).

The earlier [Levenshtein race](../evaluation/distance/README.md#64-columns-per-word) compares 15 programs in 30 randomized blocks per word list. The new Metal program processes 64 columns at a time. It used about 94% less paired wall time than the row program on 88 words and 90% less on 72. C and Rust ran the same algorithm faster on both lists. Load varied on the shared laptop. See the [interactive race](https://parkerrdev.github.io/metal-lang/#distance), [medians](levenshtein-words.csv) and [raw trials](../bench/distance-words.json).

A [separate warm build experiment](../evaluation/distance/README.md#warm-builds-of-the-15-programs) removed each executable and rebuilt it in 30 randomized blocks after two warmups. All outputs matched both lists. The Metal word program had a median build time of 0.687 ms. The paired Rust to Metal time ratio was 214.04, with a simultaneous 95% interval of 99.56 to 341.17. This experiment kept dependency and tool caches warm. The project-level incremental and clean build targets remain open.

The [earlier compiler comparison](../evaluation/distance/README.md#loop-register-comparison) held the row algorithm fixed. Metal took about 39% and 31% less time than its frame control. All eleven external programs ran faster. The [register reuse comparison](blood.md#register-reuse) covers four searches and four directory walks. Default Metal finished all four searches and the three large walks before Blood. Blood listed the smaller tree faster. Against Rust, Metal finished sooner on all walks and the filename search. Rust finished sooner on literal search. Counts and three-term search were inconclusive. Two incomplete attempts are archived separately. Parallel searches and walks spent more CPU time and used more sampled proportional memory than single-worker Metal where both were observed. The [public CPU task](../evaluation/micro/candidate.md) checks eight operations for correctness without assigning timing credit.

## Eight CPU operations

In the [paired CPU experiment](../evaluation/micro/candidate.md#paired-cpu-comparison), all [48 comparisons](cpu-results.csv) against previous Metal included equality. Across 24 whole-process requests, 23 intervals favored Metal against Rust, 17 against GCC and 19 against Clang. The other intervals included equality.

The [CPU launcher](../evaluation/micro/measure.py) records `ru_maxrss` from `wait4` as `maxrss_kib` for diagnostics. On the measurement host, increasing the launcher's resident memory raised this field even when the same child executable processed the same input. Exclude it from memory rankings. To compare resident memory, make a separate run and read each child's `smaps_rollup` at the ready and done markers before acknowledging them. Report RSS, proportional share (PSS) and private pages separately. These two snapshots can miss a temporary peak.

The [repeated byte search study](../evaluation/micro/candidate.md#repeated-byte-search) measured the helper from the ordinary executable. All 12 intervals favored Metal against its previous scanner. Ten favored Metal against the glibc wrapper. The two 4 KiB cases with a late hit or a miss were inconclusive. On a 1 MiB miss, Metal took 21.9% less time than previous Metal and 10.3% less than glibc. The first feature check counts in each timed batch. [Download all 24 comparisons](scan-batches.csv).

The [map study](../evaluation/micro/candidate.md#map-query-patterns) used unchanged lookup code. All ten intervals against previous Metal included equality. On prepared shuffled hits and misses Metal took 19.0% less time than Clang. The whole-process interval against Clang included equality. [Download the 40 comparisons](map-queries.csv).

The [field width trial](../evaluation/micro/candidate.md#decimal-field-widths) compared five unpadded inputs with 49,152 integers each. The ten intervals between the two Metal builds included equality. Of 30 comparisons with Rust and both C builds, 27 favored Metal. Short fields against GCC and Clang and counters against Clang remained unresolved on the prepared clock. [Download all 40 comparisons](decimal-widths.csv).

## What remains unknown

The [source token study](tokens.md) covers Haskell, D, Dart, Elixir, Julia, Mojo, HolyC, R and Cobalt. We have no matched build, speed or memory data for those submissions. The [earlier utility study](blood.md#byte-search) includes eight workloads, each with elapsed and CPU time. These comparisons use particular tools and public inputs on a shared host. On the 3,725-file tree the [new walker](blood.md#comparing-work-sharing) took 23.1% less elapsed time and 12.4% more CPU time than its predecessor. The [earlier 40-block comparison](blood.md#how-stable-are-the-timings) used different builds and worker settings.

No claim of broad superiority follows from a single clamp workload. The [fault tests](../tests/resilience.py) measure specific failure classes. Ten wrong median implementations were accepted by ordinary safety checking and rejected with the independent laws. That score is distinct from an agent mistake rate. Measuring the latter requires matched tasks, models, effort, budgets, independent tests and repeated trials across languages.
