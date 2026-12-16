# File search and directory traversal

For the latest results, see [Metal Lang and Blood](blood-architecture.md). For the five workload groups and their inputs, see the [command-line benchmarks](../evaluation/cli/README.md). This archive covers the earlier search and traversal studies.

Exploratory only. Local runs on 2026-12-12 and 2026-12-13 on a shared Intel Core i9-14900HX laptop, x86-64 Linux 7.3.6, 30 logical CPUs, with other user workloads active. These runs do not qualify for M1 or an acceptance claim. [Earlier raw observations](../bench/blood.jsonl) and [driver](../evaluation/blood/published.py) are included.

## Cached byte search

The table reports paired timing ratios. Values below one indicate less elapsed time for Metal Lang. An interval that includes one leaves the difference unresolved.

[Raw samples](../bench/blood-lanes.jsonl) · [Paired intervals](../bench/blood-lanes-intervals.json) · [Time, memory and size](utility-results.csv) · [Validator](../evaluation/blood/workers.py)

Each cell divides Metal Lang elapsed time by the baseline. The 95% intervals cover all 56 comparisons simultaneously. The three programs use different concurrency strategies. Each workload includes three warmups and 30 measured blocks with the same inputs and peer executables as the [previous trial](#byte-search).

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.572 [0.534, 0.610] | 0.843 [0.796, 0.913] | 0.621 [0.574, 0.663] |
| Filenames | 0.351 [0.315, 0.382] | 0.456 [0.422, 0.494] | 0.413 [0.377, 0.449] |
| Counts | 0.365 [0.323, 0.409] | 0.722 [0.675, 0.774] | 0.395 [0.349, 0.442] |
| Three terms | 0.373 [0.332, 0.417] | 0.818 [0.752, 0.877] | 0.413 [0.373, 0.450] |
| List files | 0.943 [0.875, 1.022] | 0.488 [0.448, 0.534] | 0.493 [0.438, 0.557] |
| All paths | 0.774 [0.741, 0.806] | 0.856 [0.831, 0.889] | 0.231 [0.219, 0.242] |
| JPEG paths | 0.777 [0.736, 0.821] | 0.856 [0.810, 0.903] | 0.231 [0.219, 0.246] |
| Symlinks | 0.712 [0.617, 0.815] | 0.795 [0.688, 0.900] | 0.236 [0.218, 0.264] |

| Workload | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 15.80 | 25.10 | 43.44 | 24.69 | 2,649 | 416 |
| Filenames | 5.70 | 13.27 | 26.38 | 12.95 | 1,368 | 352 |
| Counts | 11.77 | 28.68 | 43.99 | 27.81 | 786 | 348 |
| Three terms | 12.18 | 29.48 | 47.78 | 29.08 | 2,118 | 368 |
| List files | 2.42 | 4.85 | 8.90 | 4.76 | 656 | 128 |
| All paths | 59.85 | 259.42 | 804.67 | 258.06 | 1,133 | 132 |
| JPEG paths | 58.15 | 253.30 | 747.07 | 252.24 | 1,148 | 136 |
| Symlinks | 61.65 | 270.32 | 792.65 | 259.52 | 1,127 | 132 |

Elapsed and CPU times are medians. CPU time includes all workers. The memory column reports the largest observed proportional set size across five extra process-tree runs. A launcher-only observation cannot establish parallel worker memory usage. Short peaks can escape sampling. See the [full table](utility-results.csv) for other programs, memory measures and file sizes.

## Byte search

With the [updated scanner](tasks.md#byte-search), all eight elapsed-time intervals favored Metal Lang over Blood. Against Rust, three favored Metal Lang (filenames, counts and file listing). The other five included equality. All eight intervals favored Metal Lang's default worker limit over its single-worker run. The tools use different concurrency strategies and total CPU time differs from elapsed time.

[Raw samples](../bench/blood-seek.jsonl) · [Paired intervals](../bench/blood-seek-intervals.json) · [Time, memory and size](../bench/blood-seek-table.csv) · [Validator](../evaluation/blood/workers.py)

Each cell divides Metal Lang elapsed time by the baseline in the column heading. Intervals use the same simultaneous 95% procedure over all 56 comparisons as the [earlier run](#work-sharing). Each of the eight cases has three warmups and 30 shuffled blocks with all six configurations. Every one of the 1,440 measured launches matched the required output. The corpus, seed, commands and comparator binaries matched the earlier run. The new x86-64 compiler added 364 bytes each to `lgrep` and `lfind`. Comparisons across separate runs cannot isolate the effect of that change.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.581 [0.485, 0.682] | 1.022 [0.891, 1.177] | 0.688 [0.589, 0.799] |
| Filenames | 0.316 [0.285, 0.351] | 0.412 [0.350, 0.476] | 0.397 [0.340, 0.456] |
| Counts | 0.439 [0.359, 0.539] | 0.711 [0.585, 0.846] | 0.448 [0.381, 0.541] |
| Three terms | 0.401 [0.340, 0.478] | 0.875 [0.723, 1.061] | 0.392 [0.334, 0.458] |
| List files | 0.847 [0.718, 0.949] | 0.532 [0.449, 0.625] | 0.429 [0.369, 0.494] |
| All paths | 0.754 [0.587, 0.990] | 0.818 [0.610, 1.106] | 0.219 [0.176, 0.293] |
| JPEG paths | 0.755 [0.651, 0.898] | 0.920 [0.805, 1.063] | 0.247 [0.207, 0.298] |
| Symlinks | 0.761 [0.637, 0.932] | 0.946 [0.824, 1.092] | 0.222 [0.190, 0.262] |

| Workload | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 25.79 | 37.32 | 60.09 | 35.91 | 2,649 | 412 |
| Filenames | 9.08 | 21.50 | 40.90 | 21.10 | unobserved | 348 |
| Counts | 19.60 | 35.09 | 79.20 | 34.48 | 1,752 | 352 |
| Three terms | 25.10 | 64.82 | 98.14 | 63.61 | 1,947 | 368 |
| List files | 3.58 | 8.72 | 15.16 | 8.56 | unobserved | 124 |
| All paths | 89.08 | 394.02 | 935.10 | 390.56 | 1,131 | 128 |
| JPEG paths | 78.28 | 330.38 | 1003.12 | 329.04 | 1,148 | 136 |
| Symlinks | 71.07 | 340.65 | 890.72 | 338.84 | 1,131 | 128 |

Elapsed and CPU times are medians. CPU time includes the workers. Proportional set size (PSS) is the largest observed sum from five extra process-tree runs. Sampling can miss brief peaks. If the sampler saw only the launcher for parallel Metal Lang, the table says unobserved. Memory sampling missed one complete launch of the count workload in the [first attempt](../bench/blood-seek-missed.jsonl). The validator rejects that record. Both tables above use the full rerun.

## Work sharing

Listing 3,725 files took Metal Lang a median 4.30 ms, Blood 4.39 ms and Rust 7.54 ms. Metal Lang used 34.8% less elapsed time than Rust across the paired runs. The interval against Blood spans 31.9% less time to 17.8% more, so the lead remains unresolved. The [direct comparison](#comparing-work-sharing) found a 23.1% reduction in elapsed time against the previous Metal Lang walker on this tree.

Metal Lang finished all four searches sooner than Blood. The intervals against Rust favored Metal Lang for filenames, counts and file listing. All other comparisons against these tools include equality. Metal Lang's default worker setting reduced elapsed time on seven workloads compared with a single worker. The literal search was inconclusive. All eight used more median CPU time and more sampled memory at the default setting.

Metal Lang ran `lgrep` and `lfind`, Blood ran `bgrep` and `bfd`, and Rust ran ripgrep and `fd`. For the file list, Blood and Rust used their search tools with `--files`. The four searches used the library tree. The last three walks used a separate 395,600-entry tree.

On small roots the [walker](../utilities/lfind.kn) starts up to eight workers. When one finds a directory with more siblings to visit, it can [pass the subtree](tasks.md#sharing-work) to another process. A full pool leaves the work local. Broad trees still use direct partitions with up to 16 workers. The optimized x86-64 walker grew from 32,747 to 36,217 bytes. The 20,780-byte search executable is unchanged.

The [complete run](../bench/blood-pool.jsonl) includes 1,440 timed launches. Each of eight workloads ran with six configurations, three warmups and 30 shuffled blocks using seed 371429. All configurations matched the expected exit status, record count and normalized output. The ordered and serial Metal Lang searches produced identical byte streams. Listing also matched the [independent path inventory](../bench/blood-workers-files.txt.gz), including multiplicities.

Each ratio is the geometric mean of paired elapsed times, Metal Lang divided by the column heading. Below 1 means less time for Metal Lang. The [simultaneous 95% intervals](../bench/blood-pool-intervals.json) use 10,000 paired bootstrap draws and Bonferroni correction across 56 comparisons. Intervals containing 1 leave the comparison unresolved.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.546 [0.340, 0.883] | 1.262 [0.723, 2.238] | 0.789 [0.532, 1.325] |
| Filenames | 0.306 [0.260, 0.338] | 0.430 [0.395, 0.474] | 0.378 [0.325, 0.428] |
| Counts | 0.383 [0.335, 0.424] | 0.727 [0.604, 0.877] | 0.400 [0.357, 0.464] |
| Three terms | 0.387 [0.232, 0.702] | 1.118 [0.699, 1.814] | 0.432 [0.262, 0.747] |
| List files | 0.939 [0.681, 1.178] | 0.652 [0.574, 0.767] | 0.343 [0.239, 0.451] |
| All paths | 0.726 [0.429, 1.322] | 0.649 [0.347, 1.141] | 0.172 [0.120, 0.251] |
| JPEG paths | 0.884 [0.534, 1.398] | 0.842 [0.509, 1.342] | 0.216 [0.142, 0.321] |
| Symlinks | 0.894 [0.723, 1.114] | 0.806 [0.605, 1.061] | 0.220 [0.176, 0.292] |

| Workload | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 49.15 | 58.97 | 96.81 | 57.69 | 2,522 | 412 |
| Filenames | 11.50 | 29.63 | 53.29 | 28.60 | 1,648 | 352 |
| Counts | 20.33 | 53.15 | 81.15 | 52.26 | 1,696 | 352 |
| Three terms | 28.41 | 70.00 | 90.44 | 68.67 | 2,111 | 368 |
| List files | 4.30 | 11.09 | 17.32 | 10.92 | 644 | 120 |
| All paths | 125.19 | 1087.58 | 1581.79 | 1025.37 | 1,127 | 124 |
| JPEG paths | 182.74 | 966.31 | 2081.94 | 945.52 | 1,080 | 136 |
| Symlinks | 111.44 | 510.70 | 1300.76 | 487.17 | 1,063 | 128 |

Times are medians. CPU time includes child processes. The memory columns show the largest sampled process tree PSS from five additional launches per configuration. Proportional set size divides shared pages among processes. Short peaks can be missed. The [full table](../bench/blood-pool-table.csv) includes Blood and Rust, sampled RSS and executable sizes.

The [first run](../bench/blood-pool-missed.jsonl) missed the fifth memory observation for Metal Lang file listing. The [second run](../bench/blood-pool-interrupted.jsonl) stopped during the sixth workload. The [replay tests](../evaluation/blood/test_sharing.py) require rejection of both attempts. All estimates above come from one subsequent complete run with the same plan and binaries.

### Repeat with checked slices

The [repeat](../bench/blood-slices.jsonl) used a new compiler and the same six utility binaries, corpus, scope and seed. All 1,440 timed launches matched the reference. The [56 simultaneous intervals](../bench/blood-slices-intervals.json) again favored Metal Lang over Blood on all four searches and over Rust on filenames, counts and listing. Two more intervals favored Metal Lang over Blood in this run, for JPEG paths and symlinks. Both had included equality in the earlier run. The binaries were identical, so these changes show how the result can vary on this shared machine. The main chart retains the original run.

An [interrupted attempt](../bench/blood-slices-interrupted.jsonl) ended during the sixth workload with exit status 143. The [validator tests](../evaluation/blood/test_workers.py) reject the incomplete record and check the full repeat independently. No measurements were combined.

## Comparing work sharing

On the library tree, work sharing reduced elapsed time by 23.1% and raised total CPU time by 12.4%. On the flat tree, elapsed time fell 13.7% and CPU time fell 25.7%. The remaining four elapsed intervals include equality. CPU time fell 5.3% on the skewed tree and rose 4.8% on the balanced tree. The single and broad trees showed no clear CPU difference.

| Tree | Old ms | New ms | Elapsed ratio | Old CPU ms | New CPU ms | CPU ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Library | 4.52 | 3.55 | 0.769 [0.720, 0.826] | 11.73 | 13.00 | 1.124 [1.060, 1.202] |
| Skew | 2.96 | 3.13 | 1.016 [0.949, 1.079] | 14.20 | 13.34 | 0.947 [0.910, 0.989] |
| Single | 2.71 | 2.83 | 0.986 [0.926, 1.045] | 11.55 | 11.50 | 1.020 [0.958, 1.078] |
| Balanced | 3.07 | 3.11 | 1.031 [0.996, 1.070] | 11.50 | 12.14 | 1.048 [1.011, 1.083] |
| Flat | 2.23 | 2.15 | 0.863 [0.804, 0.921] | 5.88 | 4.60 | 0.743 [0.713, 0.774] |
| Broad | 3.07 | 3.07 | 1.008 [0.955, 1.071] | 18.35 | 18.48 | 1.017 [0.980, 1.056] |

The [pair runner](../evaluation/blood/sharing.py) compiles the [previous source](../evaluation/blood/archive/frontier/lfind.kn) and [pool source](../evaluation/blood/archive/pool/lfind.kn) with the same optimized compiler. Each image must match its own archived utility executable. This measures the combined change in worker limit and transfers. The [six trees](#comparing-the-two-walkers) range from the 3,725-file library to synthetic skewed, flat and broad layouts.

The [396 launches](../bench/traversal-pool.json) use three warmup pairs and 30 timed pairs per tree. Seed 893433 shuffles both tree order and the order within each pair. Every launch checks the exit status and sorted path multiset. Times include launch, pipe draining and exit. Milliseconds are medians. Ratios compare new to old using paired geometric means with simultaneous 95% intervals across all 12 comparisons. The comparison runs directly on the host. The utility experiment above uses a sandbox, so compare times within each experiment.

Replay the records offline from the project root.

```sh
python3 -B -m evaluation.blood.workers --lanes bench/blood-lanes.jsonl
python3 -B -m evaluation.blood.workers --seek bench/blood-seek.jsonl
python3 -B -m evaluation.blood.workers --pool bench/blood-pool.jsonl
python3 -B -m evaluation.blood.workers --slices bench/blood-slices.jsonl
python3 -B -m evaluation.blood.sharing
make blood-test
```

For fresh trials, prepare the [utility fixtures](#reproduction) and build Metal Lang first. Use new output paths. The [stream parser build](../evaluation/evidence/fields/profile-tools.json), [decimal field build](../evaluation/evidence/decimal/profile-tools.json) and [bounded map build](../evaluation/evidence/maps/profile-tools.json) reproduced all 16 tool images across profiles and targets. The [map update](../evaluation/evidence/gather/profile-tools.json) reproduced the same 16 images as the [byte search build](../evaluation/evidence/seek/profile-tools.json). The [direct lookup compiler](../evaluation/evidence/probe/profile-tools.json) also reproduced all 16 images. The [writeback compiler](../evaluation/evidence/owed/profile-tools.json) reproduced all 16 cached search images. The [packed sort compiler](../evaluation/evidence/radix/profile-tools.json) also reproduced all 16. The [byte comparison compiler](../evaluation/evidence/lex/profile-tools.json) also reproduced all 16. The [overlapping comparison build](../evaluation/evidence/edges/profile-tools.json) preserved all 16 utility images. The [name index build](../evaluation/evidence/names/profile-tools.json) reproduced all 16 again. The [tail call build](../evaluation/evidence/tails/profile-tools.json) preserved those images. Use `--tails` for new runs, `--lanes` for the recorded cached search trial and `--seek` for the earlier scanner. The archived `--pool` report checks the [previous compiler files](../evaluation/builds/prior_compiler.py). The separate walker comparison reconstructs the older compiler in a temporary directory before compiling either walker.

```sh
python3 -B -m evaluation.blood.pool --collect build/utility-trial.jsonl
python3 -B -m evaluation.blood.workers --tails build/utility-trial.jsonl
python3 -B -m evaluation.blood.sharing --out build/traversal-trial.json
```

## Subtree scheduling

Metal Lang finished the four searches sooner than Blood. Blood listed the 3,725 files faster. Metal Lang took 20.3% longer, with a simultaneous interval from 10.7% to 30.1% longer. Against Rust the intervals favored Metal Lang for filenames, counts, three terms and file listing. The other comparisons with each competitor include equality. All eight workloads finished sooner at Metal Lang's default limit than with a single worker. Every one also used more median CPU time.

The [subtree walker](../evaluation/blood/archive/frontier/lfind.kn) can split the contents of small directories among workers. On this tree, 1,311 files sit under a single top-level entry. The [previous walker](../evaluation/blood/archive/lfind-root.kn) assigned that entire entry to one worker. See the [direct comparison](#comparing-the-two-walkers) to isolate the change. The optimized x86-64 walker grew from 29,976 to 32,747 bytes. The compiler and search executable are unchanged.

The [full run](../bench/blood-frontier.jsonl) includes 1,440 timed launches on a shared host. Each workload had three warmups and 30 shuffled rounds with seed 371429. Every tool matched the reference exit status, record count and normalized output digest. Ordered and serial Metal Lang search output matched byte for byte. The [file listing check](../evaluation/blood/test_workers.py) also uses a separate inventory.

Ratios are geometric means of paired elapsed times, Metal Lang divided by the named program. Below 1 favors Metal Lang. The simultaneous 95% intervals use 10,000 paired bootstrap draws and a Bonferroni correction over [56 comparisons](../bench/blood-frontier-intervals.json). These are tool comparisons for this machine and workload. No acceptance scores follow from them.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.607 [0.521, 0.800] | 0.991 [0.878, 1.140] | 0.683 [0.578, 0.946] |
| Filenames | 0.295 [0.256, 0.330] | 0.446 [0.415, 0.480] | 0.396 [0.338, 0.475] |
| Counts | 0.354 [0.319, 0.390] | 0.648 [0.589, 0.704] | 0.380 [0.330, 0.436] |
| Three terms | 0.348 [0.262, 0.450] | 0.842 [0.685, 0.987] | 0.375 [0.303, 0.474] |
| List files | 1.203 [1.107, 1.301] | 0.651 [0.601, 0.705] | 0.604 [0.543, 0.681] |
| All paths | 0.902 [0.691, 1.187] | 0.825 [0.610, 1.093] | 0.250 [0.204, 0.314] |
| JPEG paths | 0.883 [0.653, 1.145] | 0.922 [0.697, 1.209] | 0.222 [0.177, 0.286] |
| Symlinks | 0.906 [0.654, 1.283] | 1.061 [0.762, 1.549] | 0.232 [0.172, 0.329] |

| Workload | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 35.34 | 56.03 | 88.86 | 55.17 | 2,611 | 416 |
| Filenames | 10.98 | 29.25 | 52.43 | 28.53 | 1,292 | 348 |
| Counts | 19.18 | 51.96 | 79.86 | 50.81 | 1,776 | 352 |
| Three terms | 22.79 | 60.06 | 94.42 | 59.17 | 2,103 | 368 |
| List files | 3.70 | 6.46 | 10.18 | 6.36 | unobserved | 116 |
| All paths | 109.71 | 488.11 | 1243.59 | 459.70 | 1,059 | 116 |
| JPEG paths | 97.23 | 482.90 | 1188.03 | 456.75 | 995 | 124 |
| Symlinks | 83.49 | 347.94 | 1003.70 | 346.05 | 1,059 | 120 |

Elapsed and CPU times are medians. CPU time includes joined workers. Five extra runs sampled each process tree. The memory columns give the largest sampled sum of proportional set sizes (PSS), which divide shared pages among processes. Peaks can be missed. Only the parent was observed during parallel file listing, so that memory result is unknown. The [full table](../bench/blood-frontier-table.csv) includes Blood, Rust, resident memory and executable sizes.

## Comparing the two walkers

On the library tree, splitting small subtrees reduced paired elapsed time by 9.3% and CPU time by 5.4%. On the skewed tree and the one with a single top-level directory, elapsed time fell by 49.1% and 48.3%. CPU time rose by 29.4% and 116.5%. The balanced tree used 38% less CPU time. The elapsed intervals for balanced, flat and broad trees include equality. The flat case has a slower point estimate.

| Tree | Old ms | New ms | Elapsed ratio | Old CPU ms | New CPU ms | CPU ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Library | 7.72 | 7.15 | 0.907 [0.870, 0.947] | 21.36 | 20.66 | 0.946 [0.912, 0.975] |
| Skew | 10.40 | 5.52 | 0.509 [0.471, 0.543] | 20.38 | 26.92 | 1.294 [1.230, 1.348] |
| Single | 8.54 | 4.70 | 0.517 [0.477, 0.557] | 8.29 | 18.99 | 2.165 [1.996, 2.335] |
| Balanced | 5.25 | 5.08 | 0.978 [0.942, 1.010] | 33.13 | 20.53 | 0.620 [0.595, 0.652] |
| Flat | 3.48 | 3.78 | 1.070 [0.999, 1.140] | 10.30 | 10.70 | 1.038 [0.994, 1.079] |
| Broad | 5.21 | 5.29 | 1.023 [0.969, 1.080] | 33.60 | 34.01 | 1.002 [0.967, 1.038] |

Library is the [pinned corpus](../bench/blood-workers-files.txt.gz). The other five trees contain empty files. Skew has 16 top-level directories, one with 64 branches and each other with one. Single has one directory with 64 branches. Balanced has 16 with four each. Broad has 64 with one each. Each branch holds 12 directories of four files each. Flat has 16 directories of 500 files each.

The [archived pair runner](../evaluation/blood/archive/frontier/runner.py) rebuilds both sources with the same compiler and checks both executable hashes against the archived tool runs. It runs `lfind -P tree -type f` directly on the host. The Blood comparison runs inside a sandbox. Compare within each experiment. The timer includes launch, pipe draining and exit. Every exit status and complete sorted path multiset is checked, including warmups. The [raw record](../bench/traversal-frontier.json) includes 396 launches, three warmup pairs and 30 measured pairs per tree. Seed 158743 shuffles tree order and which walker goes first. Milliseconds are medians. Ratios use paired geometric means of new over old, with simultaneous 95% intervals across 12 cells.

A forced repeated directory identity exposed an extra diagnostic in the [first build](../evaluation/blood/archive/lfind-frontier-initial.kn). The serial fallback now handles a nonzero worker result explicitly. Its [earlier tool run](../bench/blood-frontier-initial.jsonl), [intervals](../bench/blood-frontier-initial-intervals.json) and [walker pairs](../bench/traversal-frontier-initial.json) remain separate. All rows above use the corrected executable.

## Argument scanning

Metal Lang finished sooner than Blood in seven of the eight workloads. Listing files took 41% longer than Blood. The intervals against Rust favor Metal Lang for filenames, counts, three terms and listing files. The other four comparisons with Rust include equality. Using the default worker limit reduced elapsed time on all eight workloads compared with a single Metal Lang worker. It also raised the median CPU cost in every case. The memory sampler saw only the parent during Metal Lang file listing, so the table leaves that parallel memory result unobserved.

The [listing check](../evaluation/blood/test_workers.py) reconstructs the expected output from the [pinned file list](../bench/blood-workers-files.txt.gz). The 3,725 files fall under 27 top-level entries. An even split across 16 workers would give each at most 233 files. The [walker used in that run](../evaluation/blood/archive/lfind-root.kn) keeps each top-level entry together, so one worker gets at least the 1,311 files under `vendor`. These counts describe an imbalance in assigned files. They do not measure time per worker or establish why Blood finished sooner.

These [Metal Lang builds](../evaluation/builds/README.md#application-checks) use `--opt`. The scanner increased the size of lgrep to 20,780 bytes and lfind to 29,976 bytes. The default limit is 16 workers. The `-j1` runs request one worker. Each row compares complete programs on this machine. The workloads and the tool implementations differ too much to attribute an elapsed time difference to a language or compiler change alone.

The [complete repeat](../bench/blood-scan.jsonl) covered 1,440 timed launches. Three warmups preceded 30 shuffled rounds per workload with seed 371429. All commands matched the original exit status, record count and normalized digest. Ordered and serial Metal Lang search output matched byte for byte. The [first attempt](../bench/blood-scan-missed.jsonl) missed one Metal Lang memory sample while listing files. The verifier rejected the full attempt. No samples carry over to this table.

Each ratio divides Metal Lang's elapsed time by the named program's time in the same round. Lower values favor Metal Lang. The geometric means have simultaneous 95% intervals over [56 comparisons](../bench/blood-scan-intervals.json) from 10,000 paired bootstrap draws with a Bonferroni correction.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.545 [0.507, 0.592] | 1.003 [0.884, 1.113] | 0.653 [0.608, 0.697] |
| Filenames | 0.319 [0.290, 0.337] | 0.455 [0.422, 0.503] | 0.407 [0.369, 0.458] |
| Counts | 0.406 [0.377, 0.435] | 0.737 [0.664, 0.827] | 0.426 [0.386, 0.476] |
| Three terms | 0.400 [0.333, 0.488] | 0.846 [0.726, 0.978] | 0.399 [0.334, 0.466] |
| List files | 1.407 [1.176, 1.674] | 0.827 [0.731, 0.931] | 0.725 [0.599, 0.922] |
| All paths | 0.681 [0.577, 0.832] | 0.835 [0.686, 1.007] | 0.224 [0.188, 0.276] |
| JPEG paths | 0.668 [0.547, 0.852] | 0.849 [0.702, 1.027] | 0.225 [0.188, 0.265] |
| Symlinks | 0.753 [0.642, 0.866] | 0.960 [0.821, 1.125] | 0.222 [0.184, 0.263] |

| Workload | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 37.76 | 59.50 | 94.58 | 58.41 | 2,654 | 412 |
| Filenames | 11.94 | 29.77 | 54.33 | 28.96 | 1,579 | 352 |
| Counts | 21.02 | 50.69 | 82.80 | 49.89 | 1,611 | 352 |
| Three terms | 23.46 | 62.26 | 94.78 | 61.42 | 2,031 | 368 |
| List files | 7.23 | 10.45 | 19.84 | 10.20 | unobserved | 112 |
| All paths | 72.95 | 373.60 | 954.22 | 370.96 | 1,063 | 112 |
| JPEG paths | 80.76 | 352.27 | 1022.15 | 350.19 | 1,003 | 120 |
| Symlinks | 84.48 | 369.67 | 1051.03 | 367.69 | 995 | 116 |

Elapsed and CPU times are medians. CPU time includes worker time. Five extra runs per configuration sampled each process tree. Proportional set size (PSS) divides shared pages among processes. The table reports the largest observed sum. A sample can miss a brief peak. Memory is unobserved when only the parent was seen for a parallel run. The [full table](../bench/blood-scan-table.csv) includes Blood, Rust, RSS and executable sizes.

## Optimized profile

Metal Lang finished sooner than Blood on seven of the eight workloads. Listing files was the exception. Metal Lang took 21% longer than Blood there. Against Rust, the intervals favor Metal Lang for filename search, counts and file listing. The other five Rust intervals include one.

The first complete run favored Rust on literal search. The repeat did not separate the two on that workload. The first run was also inconclusive for all paths and symlinks against Blood. These differences matter on a shared host. Both runs favor Metal Lang over Blood for literal search, filenames, counts, three terms and JPEG paths, and both favor Blood for file listing.

Both Metal Lang configurations use [`--opt`](tasks.md#optimized-profile). The worker limit defaults to 16. The `-j1` configuration runs serially. The lgrep executable shrank from 21,224 to 20,636 bytes and lfind from 30,714 to 29,836 bytes. The [application checks](../evaluation/builds/README.md#application-checks) also cover lls and lfetch on both targets. These trials compare the tools. They cannot isolate the effect of the compiler flag on elapsed time.

The [runner](../evaluation/blood/optimized.py) checked all [1,440 timed launches](../bench/blood-optimized.jsonl) against the original record counts, normalized digests and exit status. Both Metal Lang search configurations also matched byte for byte. Three warmups preceded 30 shuffled rounds (seed 371429). Each ratio divides Metal Lang elapsed time at the default worker limit by the baseline in the same round. The table shows geometric means with simultaneous 95% intervals for [56 comparisons](../bench/blood-optimized-intervals.json), using 10,000 paired bootstrap draws with a Bonferroni correction.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.547 [0.452, 0.645] | 1.089 [0.912, 1.343] | 0.643 [0.545, 0.764] |
| Filenames | 0.310 [0.255, 0.369] | 0.484 [0.424, 0.584] | 0.419 [0.373, 0.485] |
| Counts | 0.436 [0.333, 0.579] | 0.732 [0.590, 0.942] | 0.403 [0.333, 0.490] |
| Three terms | 0.429 [0.353, 0.531] | 0.855 [0.704, 1.055] | 0.430 [0.344, 0.521] |
| List files | 1.212 [1.091, 1.392] | 0.760 [0.662, 0.868] | 0.671 [0.576, 0.818] |
| All paths | 0.665 [0.564, 0.790] | 0.865 [0.707, 1.106] | 0.212 [0.177, 0.257] |
| JPEG paths | 0.689 [0.579, 0.840] | 0.926 [0.798, 1.116] | 0.218 [0.191, 0.254] |
| Symlinks | 0.714 [0.604, 0.858] | 0.962 [0.856, 1.132] | 0.217 [0.192, 0.261] |

| Workload | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 37.53 | 58.85 | 90.18 | 57.43 | 2,631 | 412 |
| Filenames | 11.62 | 27.67 | 53.96 | 26.90 | 1,595 | 352 |
| Counts | 11.53 | 27.98 | 42.28 | 27.65 | 1,764 | 352 |
| Three terms | 22.89 | 41.97 | 85.50 | 41.30 | 2,224 | 368 |
| List files | 6.86 | 9.96 | 19.61 | 9.79 | unobserved | 112 |
| All paths | 64.70 | 336.37 | 845.72 | 334.47 | 1,063 | 116 |
| JPEG paths | 70.63 | 333.09 | 860.23 | 331.43 | 995 | 124 |
| Symlinks | 66.17 | 332.88 | 858.17 | 331.01 | 1,063 | 112 |

Elapsed time and CPU time are medians. CPU time includes joined workers. Five extra launches per configuration sampled the process tree. Proportional set size (PSS) apportions shared pages among processes. The table reports the largest sampled sum. If the sampler captured only the parent of a parallel run, its memory result is unobserved. The [full table](../bench/blood-optimized-table.csv) includes competing tools, resident memory and sizes.

The [first complete run](../bench/blood-optimized-initial.jsonl) and [its intervals](../bench/blood-optimized-initial-intervals.json) used the compiler before a session capacity correction. Its utility executables match this run byte for byte. The sampler missed a Metal Lang file listing in the [first corrected run](../bench/blood-optimized-missed.jsonl). The verifier rejected that entire run. This table uses the subsequent complete repeat. Three interrupted collection attempts also contribute no samples.

## Loop rotation

Metal Lang finished sooner than Blood on filename search, counts, three terms, JPEG paths and symlinks. Blood finished sooner when listing the smaller tree. Against Rust, the simultaneous intervals favor Metal Lang for filename search, file listing and JPEG paths. The other intervals include one. The upper bound on JPEG paths against Rust is close to one. Several search intervals are wide on this shared host.

The three large walks used 20% to 22% of serial Metal Lang's elapsed time and about 2.3 to 2.5 times its CPU time. The [new compiler](tasks.md#native-loop-lowering) reduced lgrep from 21,244 to 21,224 bytes and lfind from 30,806 to 30,714 bytes. Comparisons across different runs cannot isolate the effect of these compiler changes on elapsed time.

The [driver](../evaluation/blood/ordered.py) checked all [1,440 timed launches](../bench/blood-rotation.jsonl) against the original record counts, normalized digests and exit status. Default and serial Metal Lang search results also matched byte for byte. Three warmups preceded 30 shuffled rounds (seed 371429). Each ratio divides default Metal Lang elapsed time by the baseline in the same round. Brackets give simultaneous 95% intervals across [56 comparisons](../bench/blood-rotation-intervals.json), using geometric means, 10,000 paired bootstrap draws and a Bonferroni correction.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.666 [0.356, 1.178] | 1.402 [0.709, 2.672] | 0.830 [0.493, 1.431] |
| Filenames | 0.333 [0.255, 0.417] | 0.447 [0.376, 0.514] | 0.382 [0.307, 0.459] |
| Counts | 0.400 [0.239, 0.652] | 0.760 [0.481, 1.154] | 0.400 [0.224, 0.705] |
| Three terms | 0.500 [0.317, 0.850] | 1.138 [0.587, 2.149] | 0.496 [0.301, 0.845] |
| List files | 1.266 [1.159, 1.370] | 0.886 [0.829, 0.963] | 0.684 [0.637, 0.733] |
| All paths | 0.898 [0.585, 1.403] | 0.906 [0.592, 1.408] | 0.221 [0.158, 0.302] |
| JPEG paths | 0.740 [0.611, 0.900] | 0.782 [0.584, 0.999] | 0.207 [0.177, 0.244] |
| Symlinks | 0.763 [0.621, 0.929] | 0.940 [0.760, 1.176] | 0.199 [0.170, 0.237] |

| Workload | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 83.57 | 103.53 | 106.58 | 90.25 | 2,602 | 412 |
| Filenames | 9.29 | 24.12 | 42.90 | 23.43 | unobserved | 352 |
| Counts | 22.28 | 54.81 | 78.94 | 53.84 | 1,713 | 352 |
| Three terms | 39.21 | 93.33 | 107.85 | 86.38 | 2,265 | 368 |
| List files | 7.79 | 11.30 | 21.69 | 11.03 | unobserved | 108 |
| All paths | 155.30 | 831.67 | 1978.30 | 814.85 | 1,063 | 116 |
| JPEG paths | 70.57 | 364.23 | 892.94 | 362.37 | 1,063 | 120 |
| Symlinks | 73.69 | 401.35 | 904.20 | 399.17 | 1,059 | 112 |

Elapsed and CPU times are medians. CPU time includes joined workers. Five extra launches per configuration sampled the process tree. Proportional set size (PSS) apportions shared pages among processes. The table gives the largest observed sum. For filename search and file listing only the parent was captured on the default Metal Lang runs. Worker memory remains unknown. See the [complete table](../bench/blood-rotation-table.csv) for the competing tools, resident memory and sizes.

## Registers across calls

On the [preceding compiler](tasks.md#native-loop-lowering), Metal Lang finished before Blood on all four searches and three large walks. Blood listed files on the smaller tree faster. Against Rust, Metal Lang led on filename search, counts and the four walks. Neither literal nor three-term search separated from Rust at the simultaneous 95% level.

The three large walks took 21% to 23% of serial Metal Lang's elapsed time and used about 2.8 to 3.0 times its CPU time. The default lgrep and lfind executables occupy 21,244 and 30,806 bytes. Timing across separate runs on this shared machine cannot isolate the effect of the compiler changes.

The [driver](../evaluation/blood/ordered.py) checked all [1,440 timed launches](../bench/blood-calls.jsonl) against the original record counts, normalized digests and exit status. Default and serial Metal Lang search results also matched byte for byte. Three warmups preceded 30 shuffled rounds (seed 371429). Each ratio divides default Metal Lang elapsed time by the baseline in the same round. Brackets give simultaneous 95% intervals across [56 comparisons](../bench/blood-calls-intervals.json), using geometric means, 10,000 paired bootstrap draws and a Bonferroni correction.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.600 [0.543, 0.670] | 0.932 [0.861, 1.049] | 0.685 [0.623, 0.772] |
| Filenames | 0.346 [0.313, 0.379] | 0.481 [0.451, 0.515] | 0.433 [0.409, 0.456] |
| Counts | 0.405 [0.371, 0.448] | 0.704 [0.647, 0.768] | 0.422 [0.388, 0.459] |
| Three terms | 0.481 [0.433, 0.525] | 0.981 [0.870, 1.093] | 0.489 [0.436, 0.538] |
| List files | 1.238 [1.094, 1.402] | 0.644 [0.572, 0.720] | 0.734 [0.630, 0.856] |
| All paths | 0.735 [0.685, 0.767] | 0.839 [0.816, 0.860] | 0.214 [0.207, 0.222] |
| JPEG paths | 0.757 [0.734, 0.781] | 0.845 [0.816, 0.875] | 0.233 [0.227, 0.239] |
| Symlinks | 0.782 [0.740, 0.821] | 0.879 [0.838, 0.919] | 0.227 [0.218, 0.236] |

| Workload | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 16.70 | 24.83 | 42.70 | 24.40 | 2,582 | 416 |
| Filenames | 5.63 | 13.24 | 27.06 | 12.91 | unobserved | 352 |
| Counts | 9.51 | 22.20 | 38.88 | 21.87 | 1,748 | 352 |
| Three terms | 14.09 | 28.13 | 46.85 | 27.78 | 2,141 | 368 |
| List files | 3.17 | 4.14 | 8.44 | 4.04 | unobserved | 108 |
| All paths | 52.12 | 247.10 | 685.25 | 245.75 | 995 | 112 |
| JPEG paths | 55.69 | 241.07 | 707.89 | 239.90 | 998 | 124 |
| Symlinks | 53.85 | 237.53 | 670.82 | 236.59 | 995 | 116 |

Elapsed and CPU times are medians. CPU time includes joined workers. Five extra launches per configuration sampled the process tree. Proportional set size (PSS) apportions shared pages among processes. The table gives the largest observed sum. For filename search and file listing only the parent was captured on the default Metal Lang runs. Worker memory remains unknown. See the [complete table](../bench/blood-calls-table.csv) for the competing tools, resident memory and sizes.

The [first run](../bench/blood-calls-missed.jsonl) missed every snapshot on one file-listing launch. The validator rejected the run and the full experiment was repeated. The tables use only the complete repeat.

## Register reuse

Metal Lang finished the four searches and three large directory walks before Blood. Blood listed the smaller tree faster. Against Rust, Metal Lang finished sooner on all four walks and the filename search. Rust finished sooner on literal search. The counts and three-term comparisons were inconclusive. On the full walk, using workers brought the median wait down from 284 ms to 60 ms while raising CPU time from 280 ms to 801 ms.

Search times varied on this shared machine. In the rejected first attempt, the medians for literal and three-term search favored Metal Lang over Rust. In the complete repeat both medians favored Rust. These local timings do not establish a stable ordering across hosts.

On the [earlier compiler](tasks.md#native-loop-lowering), lgrep occupies 21,356 bytes and lfind 31,038 bytes on x86-64. The [driver](../evaluation/blood/ordered.py) checked all 1,440 [measured launches](../bench/blood-registers.jsonl) against the original output counts, normalized digests and exit status. Both Metal Lang search configurations also matched serial output byte for byte. This comparison includes the ordered relay fix. Runs on different occasions cannot isolate its cost or the effect of the compiler change.

The entries below divide default Metal Lang elapsed time by each baseline's time in the same round. A ratio below one favors Metal Lang. Brackets give simultaneous 95% intervals across [56 comparisons](../bench/blood-registers-intervals.json). The experiment used seed 371429, three warmups and 30 shuffled rounds. The analysis uses geometric means, 10,000 paired bootstrap draws and Bonferroni correction. An interval containing one leaves the direction unresolved.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.641 [0.581, 0.709] | 1.298 [1.088, 1.515] | 0.777 [0.679, 0.876] |
| Filenames | 0.528 [0.372, 0.810] | 0.586 [0.398, 0.942] | 0.557 [0.398, 0.876] |
| Counts | 0.462 [0.386, 0.556] | 0.897 [0.757, 1.066] | 0.503 [0.413, 0.615] |
| Three terms | 0.481 [0.430, 0.540] | 1.102 [0.991, 1.228] | 0.472 [0.423, 0.527] |
| List files | 1.376 [1.244, 1.525] | 0.761 [0.698, 0.836] | 0.703 [0.619, 0.805] |
| All paths | 0.793 [0.726, 0.906] | 0.831 [0.709, 0.937] | 0.227 [0.207, 0.258] |
| JPEG paths | 0.762 [0.724, 0.801] | 0.853 [0.823, 0.892] | 0.218 [0.207, 0.230] |
| Symlinks | 0.784 [0.744, 0.829] | 0.901 [0.865, 0.942] | 0.223 [0.210, 0.237] |

| Workload | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 29.13 | 36.98 | 52.03 | 35.77 | 2,192 | 416 |
| Filenames | 13.59 | 27.06 | 31.84 | 20.67 | 1,338 | 352 |
| Counts | 16.70 | 32.22 | 48.91 | 31.64 | 1,156 | 352 |
| Three terms | 20.60 | 39.18 | 59.16 | 38.62 | 1,967 | 368 |
| List files | 4.18 | 5.97 | 11.31 | 5.87 | unobserved | 112 |
| All paths | 59.80 | 283.89 | 800.83 | 280.36 | 995 | 112 |
| JPEG paths | 58.41 | 261.70 | 761.03 | 260.58 | 1,059 | 124 |
| Symlinks | 56.53 | 251.86 | 714.15 | 250.79 | 995 | 112 |

Elapsed and CPU times are medians. CPU time includes joined workers. Five extra launches per configuration supplied process tree snapshots. Proportional memory (PSS) divides shared pages across processes. The [current comparison](utility-results.csv) also gives resident memory (RSS), which counts each mapping. Both use the largest observed sum. Sampling can miss peaks and excludes kernel pipe memory. Where only a launcher was seen for parallel Metal Lang, the memory cells are empty. The site's separate [worker limit results](worker-limits.csv) use the earlier builds below.

The [archived table](../bench/blood-registers-table.csv) retains the original tool measurements. The [first attempt](../bench/blood-registers-missed.jsonl) missed an entire snapshot run for the short file listing. A [second attempt](../bench/blood-registers-interrupted.jsonl) stopped with status 143 after six workloads. The validator rejects both. The table uses only the complete repeat with the same inputs, plan and binaries. On the short listing the sampler saw the Metal Lang parent on all five launches but missed its workers, so the table omits that memory comparison.

## Ordered search

On 3,725 explicit file operands, the new [lgrep](tasks.md#lgrep) took 35% to 61% less elapsed time than the same executable with `-j1`. It used more CPU time and memory. It finished all four searches before Blood's bgrep and three before Rust's ripgrep. The literal search against ripgrep was inconclusive. On the smaller tree Blood listed files faster. Metal Lang's unchanged lfind finished the three larger walks before both default peers.

Each entry is the geometric mean of elapsed time ratios within matched rounds, default Metal Lang divided by the named program. Ratios below one favor Metal Lang. Brackets show simultaneous 95% bootstrap intervals across [56 comparisons](../bench/blood-ordered-intervals.json), with 10,000 draws and Bonferroni correction. An interval containing one leaves the direction unresolved. The [earlier table](../bench/blood-ordered-table.csv) gives individual medians, which can produce a different ratio.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.611 [0.560, 0.664] | 1.020 [0.951, 1.088] | 0.645 [0.591, 0.698] |
| Filenames | 0.366 [0.327, 0.406] | 0.469 [0.421, 0.519] | 0.393 [0.337, 0.455] |
| Counts | 0.414 [0.383, 0.444] | 0.702 [0.642, 0.764] | 0.420 [0.376, 0.463] |
| Three terms | 0.446 [0.399, 0.500] | 0.880 [0.760, 0.987] | 0.449 [0.399, 0.500] |
| List files | 1.198 [1.080, 1.328] | 0.618 [0.562, 0.674] | 0.714 [0.623, 0.822] |
| All paths | 0.743 [0.720, 0.766] | 0.824 [0.797, 0.851] | 0.219 [0.212, 0.226] |
| JPEG paths | 0.752 [0.724, 0.779] | 0.849 [0.826, 0.874] | 0.221 [0.214, 0.228] |
| Symlinks | 0.766 [0.728, 0.809] | 0.863 [0.820, 0.901] | 0.226 [0.216, 0.237] |

| Search | Elapsed, ms | Serial, ms | CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 19.27 | 30.16 | 47.44 | 29.71 | 2,677 | 412 |
| Filenames | 5.62 | 14.02 | 26.44 | 13.79 | 1,486 | 348 |
| Counts | 9.99 | 22.40 | 38.93 | 22.06 | 1,767 | 352 |
| Three terms | 12.14 | 26.99 | 45.53 | 26.61 | 1,943 | 364 |

The [driver](../evaluation/blood/ordered.py) ran six configurations for each of eight workloads, with three warmups and 30 shuffled rounds using seed 371429. All [1,440 timed launches](../bench/blood-ordered.jsonl) matched the expected status, record counts and normalized digests. Both Metal Lang search modes also matched the earlier serial stream byte for byte, including operand order. Walks permit reordering. The x86-64 executables measure 21,389 bytes for lgrep and 31,066 bytes for lfind. These inputs were available during development.

Elapsed time includes launch, output through a pipe and exit. CPU time includes joined workers. Five additional launches per configuration sample the process tree. The largest observed sum of proportional memory (PSS) apportions shared pages. Resident memory (RSS) counts them in each process. Sequential snapshots can miss peaks and exclude kernel pipe storage. The default Metal Lang file listing finished too quickly to observe a worker, so those memory cells are blank.

### Search worker limits

The [separate run](../bench/blood-search-limits.jsonl) used seed 460817, three warmups and 30 measured rounds. All 960 searches matched the serial bytes and status. The table gives median elapsed milliseconds by worker limit. The [CSV](worker-limits.csv) includes CPU costs for searches and walks.

| Search | 1 | 2 | 4 | 6 | 8 | 10 | 12 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 27.63 | 28.69 | 27.93 | 27.24 | 23.45 | 20.49 | 22.44 | 19.37 |
| Filenames | 12.88 | 10.55 | 7.41 | 6.65 | 6.05 | 5.84 | 5.95 | 5.71 |
| Counts | 28.90 | 21.52 | 16.08 | 15.07 | 11.93 | 11.18 | 11.21 | 11.40 |
| Three terms | 30.70 | 23.95 | 21.03 | 17.04 | 13.28 | 12.69 | 13.16 | 12.10 |

Only the literal search separated sixteen workers from both eight and twelve in the [28 simultaneous comparisons](../bench/blood-search-limits-intervals.json). Ten workers had the lowest median for counts. The best limit depends on the workload and host.

To replay the archives, run `make blood-test` or compare each report directly.

```sh
python3 -B -m evaluation.blood.frontier
python3 -B -m evaluation.blood.frontier --initial
python3 -B -m evaluation.blood.workers --frontier bench/blood-frontier.jsonl | cmp - bench/blood-frontier-intervals.json
python3 -B -m evaluation.blood.workers --frontier-initial bench/blood-frontier-initial.jsonl | cmp - bench/blood-frontier-initial-intervals.json
python3 -B -m evaluation.blood.workers --scan bench/blood-scan.jsonl | cmp - bench/blood-scan-intervals.json
python3 -B -m evaluation.blood.workers --optimized bench/blood-optimized.jsonl | cmp - bench/blood-optimized-intervals.json
python3 -B -m evaluation.blood.workers --optimized-initial bench/blood-optimized-initial.jsonl | cmp - bench/blood-optimized-initial-intervals.json
python3 -B -m evaluation.blood.workers --rotation bench/blood-rotation.jsonl | cmp - bench/blood-rotation-intervals.json
python3 -B -m evaluation.blood.workers --calls bench/blood-calls.jsonl | cmp - bench/blood-calls-intervals.json
python3 -B -m evaluation.blood.workers --registers bench/blood-registers.jsonl | cmp - bench/blood-registers-intervals.json
python3 -B -m evaluation.blood.ordered | cmp - bench/blood-ordered-intervals.json
python3 -B -m evaluation.blood.search_limits | cmp - bench/blood-search-limits-intervals.json
```

For new runs, prepare the fixtures under [Reproduction](#reproduction), then choose unused output paths. The [limit driver](../evaluation/blood/search_limits.py) and [walk driver](../evaluation/blood/widths.py) require the earlier executables. Replay their archived intervals offline.

```sh
make blood-optimized BLOOD_OUT=build/tools.jsonl
python3 -B -m evaluation.blood.workers --tails build/tools.jsonl > build/tools-intervals.json
python3 -B -m evaluation.blood.sharing --out build/walker-pairs.json
```

## Worker comparison

The [completed repeat](../bench/blood-workers.jsonl) compares eight workloads on the same host. Four searches pass 3,725 files to each tool. The file-listing case walks the same tree. The final three walks visit a separate fixture with 395,600 entries. Metal Lang uses lgrep for search and lfind for walks. Blood uses bgrep and bfd, Rust uses ripgrep and fd. The file-listing case uses bgrep and ripgrep with `--files`.

On this run the default lfind took about 77% less elapsed time than the same executable with `-j1` across the three large walks. It consumed about 2.9 times the CPU time. It finished those walks before the default Blood and Rust tools. Blood listed the smaller tree faster and its single-worker JPEG and symlink filters beat serial Metal Lang. Default ripgrep was faster on literal matches, counts and three terms.

Each cell gives the geometric mean of paired elapsed times, Metal Lang divided by the column tool. Values below one favor Metal Lang. The brackets give simultaneous 95% intervals across [all 44 comparisons](../bench/blood-workers-intervals.json), including the single-worker peers. An interval containing one is inconclusive. The [earlier table](../bench/blood-workers-table.csv) reports per-tool medians separately.

| Workload | Blood | Rust | Metal Lang `-j1` |
| --- | ---: | ---: | ---: |
| Literal | 0.903 [0.812, 0.992] | 1.373 [1.264, 1.509] | single thread |
| Filenames | 0.817 [0.730, 0.927] | 1.109 [0.999, 1.224] | single thread |
| Counts | 0.984 [0.902, 1.077] | 1.592 [1.479, 1.721] | single thread |
| Three terms | 0.976 [0.887, 1.070] | 1.929 [1.831, 2.033] | single thread |
| List files | 1.203 [1.080, 1.341] | 0.616 [0.556, 0.690] | 0.692 [0.597, 0.805] |
| All paths | 0.761 [0.691, 0.823] | 0.816 [0.748, 0.869] | 0.233 [0.219, 0.253] |
| JPEG paths | 0.760 [0.728, 0.798] | 0.848 [0.813, 0.891] | 0.223 [0.216, 0.235] |
| Symlinks | 0.768 [0.698, 0.819] | 0.849 [0.693, 0.932] | 0.227 [0.214, 0.236] |

| Walk | Median elapsed, ms | Serial, ms | Median CPU, ms | Serial CPU, ms | Sampled PSS, KiB | Serial PSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All paths | 56.67 | 251.06 | 735.22 | 249.85 | 995 | 112 |
| JPEG paths | 56.14 | 248.81 | 710.44 | 247.78 | 1,063 | 120 |
| Symlinks | 57.50 | 249.58 | 715.98 | 248.68 | 995 | 116 |

The [worker implementation](tasks.md#worker-groups) launches up to 16 private processes on eligible walks. A four-round exploratory sweep informed the default. The longer follow-up below tests that choice. These fixtures are development inputs. The resulting x86-64 lfind is 31,066 bytes and lgrep is 16,388 bytes.

Three warmup blocks precede 30 measured blocks per workload, with order shuffled using seed 236117. All 1,320 timed launches matched the expected record counts, normalized stream digests and exit status. Output order may vary. The [driver](../evaluation/blood/published.py) measures launch through exit with stdout piped. CPU time includes user and system work charged by wait4, including children reaped by the tool.

Five extra untimed launches per tool and workload sample Linux smaps_rollup for the parent and its direct worker processes. The largest observed sum of proportional memory (PSS) apportions shared pages. The resident sum (RSS) counts shared pages in each process. These samples can miss peaks, and the process reads are sequential. The default file-listing run had no sample with a child present, so its memory fields are blank. The older VmHWM field measures only the launcher.

An [earlier attempt](../bench/blood-workers-interrupted.jsonl) produced all rows but the shell exited with status 143. Its [diagnostic intervals](../bench/blood-workers-interrupted-intervals.json) put Metal Lang versus Rust on all paths at 1.011 [0.956, 1.071]. The repeat used the same plan, completed successfully and is the only run in that table. The variation on this shared host limits conclusions about the lead over other tools.

Run the [offline checks](../evaluation/blood/workers.py) with `make blood-test`. They reconstruct the commands using the [file list](../bench/blood-workers-files.txt.gz), check every block against the original output reference and regenerate both sets of intervals. These measurements use the [previous serial search](../evaluation/blood/archive/groups/lgrep.kn) and its original compiler. To replay the archived results, run the following command.

```sh
python3 -B -m evaluation.blood.workers | cmp - bench/blood-workers-intervals.json
```

### Worker limits

The [follow-up](../bench/blood-widths.jsonl) varied only the requested limit on the same lfind binary. All 960 measured processes matched the reference. These medians in milliseconds come from a separate 30-block run with three warmups and seed 908631. See the [elapsed and CPU table](worker-limits.csv), [28 simultaneous intervals](../bench/blood-widths-intervals.json) and [driver](../evaluation/blood/widths.py).

| Walk | 1 | 2 | 4 | 6 | 8 | 10 | 12 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| List files | 5.28 | 4.18 | 3.41 | 3.02 | 3.24 | 3.18 | 3.28 | 3.31 |
| All paths | 242.21 | 135.42 | 79.26 | 66.41 | 62.50 | 58.26 | 56.90 | 54.04 |
| JPEG paths | 241.30 | 134.02 | 79.97 | 64.36 | 62.22 | 58.78 | 56.61 | 55.87 |
| Symlinks | 237.83 | 133.31 | 79.44 | 62.61 | 61.12 | 57.61 | 56.39 | 55.03 |

Sixteen workers had the lowest median on all three large walks. Against twelve workers the simultaneous interval favored sixteen for all paths and was inconclusive on both filters. Moving from eight to sixteen consumed about 67% more CPU time on the full walk for about 14% less paired elapsed time. On the smaller tree six had the lowest median. The interval comparing sixteen with six included one.

```sh
python3 -B -m evaluation.blood.widths | cmp - bench/blood-widths-intervals.json
```

## Extended loop registers

The [serial rerun](../bench/blood-scalars.jsonl) uses seed 179211, three warmups and 30 measured blocks. The new loop code changed lfind to 28,645 bytes. The lgrep executable still measures 16,388 bytes. All 1,200 measured processes matched the expected normalized output and exit status. These [simultaneous 95% intervals](../bench/blood-scalars-intervals.json) cover all 32 comparisons. Ratios below one mean Metal Lang took less time within the same blocks.

| Case | Blood | Blood `-j1` | Rust | Rust `-j1` |
| --- | ---: | ---: | ---: | ---: |
| literal `fn ` | 0.953 [0.884, 1.031] | 0.886 [0.830, 0.952] | 1.102 [1.033, 1.186] | 0.715 [0.663, 0.772] |
| `-l fn` | 0.818 [0.751, 0.884] | 0.839 [0.773, 0.902] | 1.059 [0.981, 1.157] | 0.418 [0.371, 0.460] |
| `-c fn` | 0.927 [0.869, 0.995] | 0.930 [0.856, 1.013] | 1.566 [1.444, 1.701] | 0.548 [0.517, 0.586] |
| 3-way alternation | 0.975 [0.872, 1.080] | 0.953 [0.845, 1.071] | 1.773 [1.573, 2.038] | 0.676 [0.603, 0.760] |
| `--files` | 1.908 [1.698, 2.128] | 0.719 [0.618, 0.845] | 1.093 [0.958, 1.238] | 0.731 [0.636, 0.844] |
| default `''` (-H -I) | 3.499 [3.273, 3.784] | 0.933 [0.826, 1.042] | 3.713 [3.455, 3.967] | 0.613 [0.545, 0.665] |
| `-e jpg` | 3.437 [3.328, 3.568] | 1.141 [1.114, 1.176] | 3.904 [3.794, 4.030] | 0.714 [0.698, 0.735] |
| `-t l` | 3.377 [3.248, 3.500] | 1.127 [1.098, 1.157] | 3.690 [3.565, 3.810] | 0.719 [0.707, 0.732] |

On this run Metal Lang used less wall time than single-threaded Rust tools across all eight rows. Both default-thread tools were faster on all three large directory walks. Even with a single thread, Blood was faster on JPEG and symlink filters. For matching filenames and counting lines, the comparison with default-thread Blood favored Metal Lang. Changes in host load prevent attributing differences between runs to a compiler change.

```sh
make build/lgrep build/lfind
python3 -m evaluation.blood.published --warmup 3 --runs 30 --seed 179211 --out build/blood-scalars.jsonl
python3 -m evaluation.blood.uncertainty build/blood-scalars.jsonl > build/blood-scalars-intervals.json
```

## Loop register build

A [30-block rerun](../bench/blood-loops.jsonl) used the same corpus, three warmups and seed 137919. The optimized x86-64 executables measure 16,388 bytes for lgrep and 28,657 for lfind. All 1,200 timed processes matched the expected normalized output and exit status. The [intervals](../bench/blood-loops-intervals.json) use the same analysis as the earlier repeat. Each cell gives the geometric mean of Metal Lang time divided by competitor time and a simultaneous 95% interval across all 32 comparisons. Values below one favor Metal Lang.

| Case | Blood | Blood `-j1` | Rust | Rust `-j1` |
| --- | ---: | ---: | ---: | ---: |
| literal `fn ` | 0.896 [0.811, 0.999] | 0.893 [0.839, 0.957] | 1.305 [1.210, 1.416] | 0.616 [0.581, 0.662] |
| `-l fn` | 0.839 [0.711, 0.955] | 0.813 [0.724, 0.907] | 1.081 [0.958, 1.241] | 0.412 [0.364, 0.466] |
| `-c fn` | 0.986 [0.890, 1.056] | 0.980 [0.905, 1.047] | 1.613 [1.511, 1.719] | 0.537 [0.503, 0.570] |
| 3-way alternation | 0.931 [0.870, 0.992] | 0.944 [0.883, 1.003] | 1.873 [1.763, 1.988] | 0.680 [0.647, 0.710] |
| `--files` | 2.044 [1.754, 2.408] | 0.745 [0.624, 0.902] | 1.188 [1.043, 1.365] | 0.724 [0.612, 0.853] |
| default `''` (-H -I) | 3.483 [3.373, 3.594] | 1.042 [1.016, 1.069] | 3.902 [3.814, 4.006] | 0.622 [0.593, 0.649] |
| `-e jpg` | 3.065 [2.950, 3.182] | 1.119 [1.077, 1.169] | 3.410 [3.304, 3.503] | 0.692 [0.676, 0.708] |
| `-t l` | 3.228 [3.098, 3.361] | 1.125 [1.095, 1.165] | 3.642 [3.487, 3.815] | 0.715 [0.695, 0.737] |

Directory traversal remains a clear gap against both default-thread tools. Single-threaded Blood remained faster on the all-paths, JPEG and symlink rows. This comparison ran the new Metal Lang executables against other tools. It cannot isolate the effect of the code generator across different sessions.

```sh
make build/lgrep build/lfind
python3 -m evaluation.blood.published --warmup 3 --runs 30 --seed 137919 --out build/blood-loops.jsonl
python3 -m evaluation.blood.uncertainty build/blood-loops.jsonl > build/blood-loops-intervals.json
```

## Earlier frame build

In the 40-block repeat, Metal Lang's time intervals were lower on all eight rows against single-threaded ripgrep and fd. Against single-threaded Blood, the intervals favored Metal Lang on literal output, matching filenames and file listing. They favored Blood on JPEG filtering and symlink selection. Counting, three-pattern search and listing all paths were inconclusive. Default-thread Blood was faster on all four traversal rows. Metal Lang used less sampled resident memory and shipped smaller executables in this comparison.

Host load changed substantially between rows and between runs. The first 15-block run and the repeat disagree on some rankings. Compare tools within the same blocks. The absolute times here do not predict performance on an isolated host.

## What was run

The original study used the search and traversal workloads from [bgrep](https://blood-lang.org/bgrep) and [bfd](https://blood-lang.org/bfd). Each workload compares three implementations on the same local input with a warm cache and piped output.

Blood does not name its trees, so the corpus is pinned here instead. `tree` is the `library` directory of rust-src for rustc 1.101.0-nightly (41089d07a 2026-10-27): 3,725 files, 73.0 MB. `big` is 80 hard-linked copies of it, each with 200 empty `.jpg` files and 50 dangling symlinks: 395,600 entries, 314,000 files and 4,000 links. Blood's rows used 2,530 files for bgrep and 296,111 to 373,809 for bfd.

| Tool | Version | Bytes |
| --- | --- | ---: |
| Metal Lang lgrep | 0.1.0 | 16,520 |
| Metal Lang lfind | 0.1.0 | 28,729 |
| Blood bgrep | 0.1.7, x86-64-v3 | 3,116,040 |
| Blood bfd | 0.1.2, x86-64-v3 | 1,743,888 |
| ripgrep | 16.0.0 | 4,268,912 |
| fd | 10.5.2 | 3,615,848 |

## Median wall time, ms

| Row | Metal Lang | Blood | Blood `-j1` | Rust | Rust `-j1` | Ratio | Lower blocks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| literal `fn ` | 87.18 | 80.30 | 96.10 | 87.15 | 124 | 0.91 | 11/15 |
| `-l fn` | 28.58 | 39.65 | 34.25 | 32.22 | 79.66 | 0.83 | 11/15 |
| `-c fn` | 66.98 | 48.34 | 54.13 | 51.41 | 118 | 1.24 | 4/15 |
| 3-way alternation | 61.64 | 55.48 | 59.80 | 23.67 | 80.13 | 1.03 | 9/15 |
| `--files` | 15.61 | 12.37 | 15.40 | 14.91 | 18.90 | 1.01 | 9/15 |
| default `''` (-H -I) | 850 | 362 | 986 | 249 | 1498 | 0.86 | 10/15 |
| `-e jpg` | 609 | 114 | 487 | 103 | 774 | 1.25 | 5/15 |
| `-t l` | 375 | 95.79 | 326 | 81.51 | 462 | 1.15 | 4/15 |

The ratio divides Metal Lang's median by Blood's single-threaded median. The last column counts blocks where Metal Lang took less time than single-threaded Blood. The unmarked Blood and Rust columns use their default thread counts. The first four rows search `tree`, `--files` lists it, and the last three traverse `big`.

These are the original 15 blocks for the frame build. The separate repeat below keeps every configuration and uses geometric mean time ratios within paired blocks.

## How stable are the timings?

Relative to single-threaded Blood, the repeat estimates about 22% less time for file listing. The all-paths interval spans equal time. JPEG and symlink filtering still take about 14% and 12% longer. With the tools' default thread counts, ripgrep is faster at all four searches and fd is faster at the three large traversals.

A separate [repeat run](../bench/blood-repeat.jsonl) used 40 randomized blocks after three warmups. It kept all eight rows and four competitor configurations, for 1,600 timed executions. The [analysis](../evaluation/blood/uncertainty.py) checks the recorded block order, exits and normalized outputs against the original fixture results, then runs the [paired timing procedure](../evaluation/stats/timings.py). The [full report](../bench/blood-intervals.json) includes pointwise and simultaneous intervals.

Each entry gives the geometric mean of paired Metal Lang time divided by competitor time, followed by the simultaneous 95% interval. A ratio below 1 favors Metal Lang. The 10,000 resamples use Bonferroni tails across all 32 comparisons. The rows below use fresh observations and a different statistic from the median table above. These are exploratory estimates on a shared laptop. The procedure assumes independent blocks, which this run cannot guarantee.

| Workload | Blood | Blood `-j1` | Rust | Rust `-j1` |
| --- | ---: | ---: | ---: | ---: |
| literal `fn ` | 0.858 [0.800, 0.913] | 0.807 [0.751, 0.870] | 1.475 [1.409, 1.564] | 0.608 [0.578, 0.637] |
| `-l fn` | 0.842 [0.771, 0.919] | 0.795 [0.711, 0.881] | 1.140 [1.069, 1.223] | 0.398 [0.369, 0.431] |
| `-c fn` | 0.941 [0.841, 1.049] | 0.917 [0.815, 1.048] | 1.696 [1.559, 1.865] | 0.514 [0.464, 0.563] |
| 3-way alternation | 1.013 [0.935, 1.110] | 1.029 [0.959, 1.124] | 2.025 [1.909, 2.181] | 0.672 [0.613, 0.732] |
| `--files` | 2.072 [1.874, 2.282] | 0.785 [0.684, 0.901] | 1.054 [0.937, 1.194] | 0.785 [0.693, 0.886] |
| default `''` (-H -I) | 3.453 [3.321, 3.599] | 1.017 [0.979, 1.056] | 3.823 [3.646, 4.013] | 0.622 [0.595, 0.651] |
| `-e jpg` | 3.497 [3.356, 3.642] | 1.135 [1.095, 1.178] | 3.788 [3.613, 3.976] | 0.701 [0.674, 0.731] |
| `-t l` | 3.517 [3.366, 3.675] | 1.123 [1.088, 1.159] | 3.865 [3.698, 4.022] | 0.713 [0.688, 0.742] |

## Peak resident memory, KiB

| Row | Metal Lang | Blood | Blood `-j1` | Rust | Rust `-j1` |
| --- | ---: | ---: | ---: | ---: | ---: |
| literal `fn ` | 110256 | 110256 | 110256 | 14304 | 7984 |
| `-l fn` | 348 | 6320 | 6184 | 25604 | 8112 |
| `-c fn` | 348 | 8156 | 8200 | 9648 | 8160 |
| 3-way alternation | 364 | 7792 | 7788 | 9808 | 40952 |
| `--files` | 104 | 6000 | 23768 | 6884 | 5120 |
| default `''` (-H -I) | 112 | 18796 | 3932 | 41536 | 9776 |
| `-e jpg` | 120 | 16664 | 3968 | 31308 | 10016 |
| `-t l` | 108 | 15704 | 3872 | 25828 | 9132 |

These are sampled post-exec `VmHWM` values, the largest of five extra runs. Metal Lang's tools are static and map no shared libraries.

## Directory traversal

The [current walker](../utilities/lfind.kn) checks directory identities through opened descriptors. In physical mode without size tests it can use known regular-file and symlink types from searchable directory records. It retains up to 16 parent handles for short relative opens, falling back to the full path if necessary. It also recognizes globs made of leading stars followed by literal bytes. See the [semantics and limits](tasks.md) and [traversal proof](../proofs/Traversal.md).

The [paired measurements](../bench/task-walk.json) compare the previous 24,937-byte program with the 28,729-byte frame build. Each row alternated both builds for ten pairs on CPU 4 with the parent on the same CPU. The time includes process creation, draining the pipe and waiting for exit. Every output was byte-identical, every exit succeeded and warmup write counts were unchanged. The last column gives writes per run. These are ratios of medians on a busy machine.

| Traversal | Previous median, ms | New median, ms | Speedup | Writes |
| --- | ---: | ---: | ---: | ---: |
| `--files` | 14.59 | 8.52 | 1.71× | 41 |
| default `''` (-H -I) | 1,571.41 | 1,119.64 | 1.40× | 4,351 |
| `-e jpg` | 2,112.10 | 1,210.69 | 1.74× | 88 |
| `-t l` | 747.57 | 441.91 | 1.69× | 18 |

The [prior run](../bench/blood-search.jsonl), [prior repeat](../bench/blood-search-repeat.jsonl) and [intervals](../bench/blood-search-intervals.json) predate the traversal change and retain the block search measurements.

## Block search

The current [lgrep](../utilities/lgrep.kn) searches complete blocks for up to 16 short, nonempty fixed strings. It keeps the next match for each pattern, skips whole runs of unselected rows and emits a matching row once, even when multiple patterns overlap. It keeps the failure-link matcher for other queries and incomplete records. See the [selection rules](tasks.md) and [proof scope](../proofs/Search.md).

The [earlier five-way run](../bench/blood-bulk.jsonl) used the per-row matcher. To measure the change under the same load, the [paired run](../bench/task-blocks.json) alternated both binaries for ten pairs per search. Parent and child shared CPU 4. Every run returned the same bytes and status as the previous binary. The extra code grew the executable from 12,251 to 16,520 bytes.

| Search | Previous median, ms | New median, ms | Previous writes | New writes |
| --- | ---: | ---: | ---: | ---: |
| literal `fn ` | 95.33 | 32.54 | 2,867 | 2,867 |
| `-l fn` | 32.54 | 16.28 | 5,102 | 2,551 |
| `-c fn` | 104.73 | 27.27 | 14,900 | 3,725 |
| 3-way alternation | 286.83 | 31.49 | 1,808 | 1,808 |

## Earlier changes

After the [first comparison](../bench/blood-original.jsonl), the compiler shortened common x86-64 instructions. Then Metal Lang gained [checked byte operations](tasks.md), which let lgrep scan a read in place and both tools batch output. Both builds below predate block search.

The [paired measurements](../bench/task-bulk.json) isolate the second change. Each pair uses the same explicit arguments, host and fixture. The launcher and child share CPU 4, so draining the pipe competes with writing it. These timings are comparable within each pair only. The harness checked the exact stdout hash and successful exit on every run. It read Linux `syscw` during a separate warmup, then timed six pairs, alternating which binary ran first.

| Workload | Before batching, ms | After batching, ms | Earlier writes | Batched writes |
| --- | ---: | ---: | ---: | ---: |
| Literal output | 850.19 | 98.00 | 369,528 | 2,867 |
| List matches | 79.42 | 39.48 | 5,102 | 5,102 |
| Count matches | 314.23 | 107.83 | 14,900 | 14,900 |
| Three patterns | 959.11 | 343.69 | 46,376 | 1,808 |
| List files | 13.89 | 7.78 | 3,725 | 41 |
| All paths | 1,246.25 | 559.01 | 395,600 | 4,351 |
| JPEG paths | 659.67 | 608.62 | 16,000 | 88 |
| Symlinks | 865.27 | 945.87 | 4,000 | 18 |

The symlink result was unstable. Twelve additional pairs gave 578.59 ms before and 550.34 ms after. The two runs disagree on the direction. Both sample sets are retained.

## Method

- Every tool runs inside one bubblewrap sandbox per row with a read-only corpus, no network and a cleared environment. A worker inside the sandbox times each process from spawn to exit and drains its output through a pipe.
- Three warmup blocks, then 15 measured blocks. The five sides run once per block in a seeded shuffled order, so background load falls on all of them.
- The worker checks every exit status and saves the raw stdout digest with each timed sample. After timing, it sorts every distinct stream and checks the normalized digest and line count against the other runs and other tools. Path rows remove a leading `./` and trailing slashes. This comparison permits reordered lines. Separate utility tests check exact order and bytes.
- lgrep cannot walk directories. All sides of the four search rows receive the same 3,725 explicit file operands. ripgrep and bgrep run with `-a` so that no side skips a file as binary, and `-c` uses `--include-zero` to match lgrep's zero counts.
- The alternation row is `struct `, `enum ` and `trait ` as three fixed strings. Blood does not publish its pattern.
- The traversal rows pass `-H -I --no-follow` to fd and bfd. lfind uses `-P` with `-mindepth 1`, `-name '*.jpg'` or `-type l`.
- This archive excludes PCRE and compressed input. See the [newer compressed search study](../evaluation/cli/README.md) for the 40-file Zstandard run.

## Reproduction

Install ripgrep 16.0.0, fd 10.5.2, bubblewrap and the rust-src component. Place the verified Blood release binaries under `.research/blood`. Use the following commands.

```sh
make utilities
python3 -m evaluation.blood.published --prepare "$(rustc +nightly --print sysroot)/lib/rustlib/src/rust/library"
make blood-bench
make blood-repeat
make blood-test
```

The two measurement targets write fresh five-way results to `build/blood.jsonl` and `build/blood-repeat.jsonl`. The repeat also writes intervals under `build`. Use the [ordered search commands](#ordered-search) for six-way comparisons with a serial Metal Lang control. The driver refuses a corpus or a Blood binary whose SHA-256 differs from its pinned value.

For a paired comparison, save both previous Metal Lang binaries in a directory such as `build/previous` before rebuilding. The [paired driver](../evaluation/blood/paired.py) takes that directory and an available logical CPU. The earlier binaries used for the recorded pairs are identified by hash in the receipt.

```sh
python3 -m evaluation.blood.paired build/previous --cpu 4 --pairs 10 > build/pairs.json
python3 -m evaluation.blood.paired build/previous --cpu 4 --tool lfind --pairs 10 > build/traversal.json
python3 -m evaluation.blood.paired build/previous --cpu 4 --row 8 --pairs 12 > build/links.json
```
