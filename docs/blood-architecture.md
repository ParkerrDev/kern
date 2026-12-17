# Metal and Blood

[Current 24-command study](https://metal-lang.org/research#utilities) · [72 comparisons](blood-recheck.csv) · [Raw trials](../bench/cli-recheck.json) · [Repeat the study](../evaluation/cli/README.md#replay-on-17-december-2026-utc)

The current comparison uses the same commands as the [earlier size-query study](#type-restricted-size-queries) below. Each run has its own medians and simultaneous intervals. · [2,976 launches](../bench/cli-typed.json) · [Reproduce](../evaluation/cli/README.md#type-restricted-size-queries)

[Pruning directories](#pruning-directories) · [Four untimed queries](../evaluation/cli/prune.py)

[Sparse columns](fields.md#sparse-columns) · [First loss](../bench/cli-sparse-fields.csv) · [Group counts](../bench/cli-grouped-fields.csv) · [Repeat](../bench/cli-grouped-fields-repeat.csv)

[Shared decimal loop](fields.md#shared-decimal-loop) · [28 commands with two Metal builds and bawk](../bench/cli-shared-decimal.csv)

[Short separator searches](fields.md#short-separator-searches) · [28 commands against bawk and the previous runtime](../bench/cli-short-skip.csv)

[Short decimal fields](fields.md#short-decimal-fields) · [28 commands with two compilers and bawk](../bench/cli-short-digits.csv)

[Threshold filters](#threshold-filters) · [28 commands against bawk](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=thresholds#compare) · [168 comparisons](blood-thresholds.csv)

[Two-column operations](#two-column-operations) · [20 commands against bawk](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=columns#compare) · [180 comparisons](blood-field-pairs.csv)

[Scanning long records](#scanning-long-records-in-pairs) · [Two runs and 180 comparisons](blood-word-blocks.csv)

[Spaces and tabs](#spaces-and-tabs) · [15 commands against bawk](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=words#compare) · [45 comparisons](blood-words.csv)

[Ranking with local totals](#ranking-with-local-totals) · [Two Metal builds and Blood](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=settled#compare) · [80 comparisons](blood-settled.csv)

[Ranked JSON reports](#ranked-json-reports) · [12 commands](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=ranked#compare) · [44 comparisons](blood-ranked.csv)

[Parallel reports](#parallel-directory-reports) · [Two workers](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=branches#compare) · [38 comparisons](blood-branches.csv)

[Directory reports](#directory-reports) · [10 queries](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=subtrees#compare) · [30 comparisons](blood-subtrees.csv)

[Symbol names in 12 languages](#symbol-names-in-12-languages) · [16 reserved searches](blood-annotations.csv) · [16 retests](blood-glyphs.csv)

[Packed Unicode search index](#packed-unicode-search-index) · [34 known searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=packed#compare) · [306 comparisons](blood-packed.csv)

[Character and locale catalogs](#character-and-locale-catalogs) · [12 reserved searches](blood-catalog.csv) · [12 retests](blood-lexicon.csv) · [22 project searches](blood-survey.csv)

[Shared Unicode index](#shared-unicode-index) · [22 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=indexed#compare) · [198 comparisons](blood-indexed.csv) · [2,816 launches](../bench/cli-indexed.json)

[16 to 256 Unicode patterns](#large-unicode-pattern-sets) · [16 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=wide#compare) · [144 comparisons](blood-wide.csv) · [2,048 launches](../bench/cli-wide.json)

[Multiple Unicode patterns](#multiple-unicode-patterns) · [22 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=multiple#compare) · [198 comparisons](blood-multiple.csv) · [2,816 launches](../bench/cli-multiple.json)

[Checking all three bytes](#checking-all-three-bytes) · [28 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=triples#compare) · [252 comparisons](blood-triples.csv) · [3,584 launches](../bench/cli-triples.json)

[Masked byte pairs](#masked-byte-pairs) · [22 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=streams#compare) · [198 comparisons](blood-streams.csv) · [2,816 launches](../bench/cli-streams.json)

[Long Unicode searches](#long-unicode-searches) · [16 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=phrases#compare) · [144 comparisons](blood-phrases.csv) · [2,048 launches](../bench/cli-phrases.json)

[Unicode fixed strings](#unicode-fixed-strings) · [15 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=folding#compare) · [90 comparisons](blood-folding.csv) · [1,440 launches](../bench/cli-folding.json)

[Repeated text with context checks](#repeated-text-with-context-checks) · [All 15 patterns](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=guards#compare) · [90 comparisons](blood-guards.csv) · [1,440 launches](../bench/cli-guards.json)

[Multiple JSON keys](#multiple-json-keys) · [Nine queries](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=compound#compare) · [54 comparisons](blood-compound.csv) · [864 launches](../bench/cli-compound.json)

[Stable JSON grouping](#json-grouping-and-ordering) · [Nine queries](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=groups#compare) · [54 comparisons](blood-groups.csv) · [864 launches](../bench/cli-groups.json)

[Streaming JSON updates](#json-field-updates) · [Nine queries](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=updates#compare) · [54 comparisons](blood-updates.csv) · [864 launches](../bench/cli-updates.json)

**First priority, December 15, 2026.** Beat each released Blood tool on the same inputs, including CPU cost and memory. Extend the comparison to the language when both compilers and equivalent submissions are available.

## Pruning directories

Blood’s `bfd --prune` skips the children of matching directories. [Metal’s walker](../utilities/lfind.kn) now supports [`-prune` inside an expression](tasks.md#directories-and-traversal). On [the previous revision](https://github.com/ParkerrDev/metal-lang/blob/2e2de86642af1011a481a3ff53a9e4a5c63cbbf3/utilities/lfind.kn), lfind rejected the action with status 2.

The [replay](../evaluation/cli/prune.py) creates 12 branches with nested matches, hidden directories and newlines in filenames. Metal, Blood bfd 0.1.2 and GNU find matched the expected path multisets in all four queries. The replay checks successful exit, empty diagnostics and NUL termination. It removes a trailing directory slash from Blood’s records and ignores traversal order.

| Basenames matching `skip*` | Paths per run |
| --- | ---: |
| All matches without pruning | 96 |
| Prune every match | 48 |
| Prune only matching directories and report those directories | 24 |
| Select files before pruning, so every directory stays searchable | 60 |

```sh
make -j1 build/lfind build/lfind.arm
python3 -B evaluation/cli/prune.py /path/to/bfd
```

Metal ran on Linux x86-64 and under AArch64 QEMU. Blood ran on Linux x86-64. Both used worker limits of one and two. GNU find ran once per query. The [scheduler checks](../tests/frontier.py) also cover short-circuit evaluation, negation, repeated roots and attempts to open skipped children. See the [finite traversal checks and proof limits](../proofs/Traversal.md).

**Costs and limits.** The x86-64 executable grew from 59,282 to 60,466 bytes and AArch64 from 86,044 to 87,692. With `-prune`, the parent skips speculative subtree expansion. Eligible directories need inspection before opening, and narrow roots may stay serial. The fixture uses physical paths and unrestricted searches. It measures neither runtime nor memory and leaves the 24-command study unchanged. All results here are local and unscored.

## Type-restricted size queries

In the [original size-query study](blood-typed.csv), Metal had the lower median in all 72 comparisons. All 72 simultaneous 95% intervals favored Metal. Five Metal utilities ran 24 commands against five released Blood tools. Each command measured elapsed time, CPU time and peak resident memory for the largest process. All 2,976 launches passed the output checks.

| Measure | Lower Metal median | Favors Metal | Inconclusive | Favors Blood |
| --- | ---: | ---: | ---: | ---: |
| Elapsed time | 24/24 | 24 | 0 | 0 |
| CPU time | 24/24 | 24 | 0 | 0 |
| Peak RSS per process | 24/24 | 24 | 0 | 0 |

| Blood utility | Commands | Lower elapsed median for Metal | Lower CPU median | Lower peak RSS median | Adjusted comparisons favoring Metal |
| --- | ---: | ---: | ---: | ---: | ---: |
| bgrep | 6 | 6 | 6 | 6 | 18/18 |
| bfd | 7 | 7 | 7 | 7 | 21/21 |
| bdu | 1 | 1 | 1 | 1 | 3/3 |
| bawk | 5 | 5 | 5 | 5 | 15/15 |
| bjq | 5 | 5 | 5 | 5 | 15/15 |

### Finding empty files

[Seven directory searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=walk#compare) · [Prior replay](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=lookup#compare) · [Source](https://github.com/ParkerrDev/metal-lang/blob/4c83209e9bba6ef741f9ebe375e2c32d550413ac/utilities/lfind.kn)

The empty-file search took 321.56 ms for Metal and 358.29 ms for Blood at the median. The adjusted ratio interval was 0.850 to 0.943. Metal finished first in 48 of the 60 measured pairs. Both tools returned the same 16,400 paths from 395,600 entries.

```sh
lfind -j2 -P big -type f -size 0c '!' -path '*/.*'
bfd -j 2 -t f -t e '' big
```

A directory cannot satisfy `-type f`. The walker still checks search access and cycles, but it can visit the directory without reading its size. A size test on a file still requires fresh metadata. The optimization also applies if the type test comes second. The general evaluator handles disjunctions and intermediate actions. See the [proof and assumptions](../proofs/Traversal.md#law-013). The [replay tests](../tests/frontier.py) compare both evaluators, including a case that needs directory sizes.

**Which changes are included.** The [previous build](#deferred-directory-lookups) had one unresolved comparison, elapsed time on empty files. Only lfind changed among the five utility sources. The compiler also adopted [16 KiB copies for large disjoint buffers](../evaluation/micro/copy_tiles.md). All five Metal executables changed. The lfind binary grew from 46,876 to 47,064 bytes. The same commands, Blood releases, timer, reference outputs and inputs were used. The two studies ran at different times, so their differences cannot isolate the effect of either implementation change.

**How to read the results.** The closest supported lead was elapsed time for visible paths. Metal measured 231.09 ms and Blood 252.34 ms. The adjusted interval was 0.866 to 0.986. The ratios divide Metal by Blood. Values below one favor Metal. Each tool’s median averages its middle two measurements. The intervals use paired geometric means, 10,000 bootstrap draws and a Bonferroni adjustment over this study’s 72 comparisons. The adjustment does not cover earlier experiments or the choice of optimizations.

**Scope.** Two warmups and 60 measured rounds on two logical CPUs of a shared Linux x86-64 laptop. The observer recorded CPU pressure, an increase in the CPU throttle counter and I/O pressure. Both all-paths rows list the same names with different bfd flags. The memory measurement is the maximum for a single process. This study covers warm runs of these 24 commands. Cold storage, total worker memory, language-wide comparisons and independent acceptance remain open.

## Deferred directory lookups

[All 24 commands](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=lookup#compare) · [72 comparisons](blood-lookup.csv) · [2,976 launches](../bench/cli-lookup.json) · [Reproduce](../evaluation/cli/README.md#deferred-directory-lookups)

The [new walker](https://github.com/ParkerrDev/metal-lang/tree/92c0e3c78f0e4e43af1f300660ea5093ba7451ab) ran against bfd on the same 395,600 entries as before. The full replay covered five Metal utilities and five released Blood tools. All 2,976 launches passed their output checks. **Metal had the lower median in all 72 comparisons. The simultaneous 95% intervals favored Metal in 71. Only elapsed time for finding empty files remained inconclusive.**

| Measure | Lower Metal median | Favors Metal | Inconclusive | Favors Blood |
| --- | ---: | ---: | ---: | ---: |
| Elapsed time | 24/24 | 23 | 1 | 0 |
| CPU time | 24/24 | 24 | 0 | 0 |
| Peak RSS per process | 24/24 | 24 | 0 | 0 |

**Where a lead remains unproven**

| Command | Measure | Metal | Blood | Paired 95% interval | Result |
| --- | --- | ---: | ---: | ---: | --- |
| Empty files | Elapsed time | 338.30 ms | 348.92 ms | 0.934 to 1.005 | Inconclusive |

### Seven searches against bfd

[Compare all commands in this build](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=lookup#compare) · [Previous build](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=previous#compare)

The adjusted elapsed intervals favored Metal on 6 of these seven searches. The previous Metal column comes from a separate run. Only the two current columns are paired. The ratio is Metal divided by Blood. Values below one favor Metal.

| Directory query | Previous Metal ms | Current Metal ms | Blood ms | Current paired 95% interval | Favors |
| --- | ---: | ---: | ---: | ---: | --- |
| All paths (`-H -I`) | 237.44 | 218.89 | 244.19 | 0.869 to 0.970 | Metal |
| Visible paths | 235.09 | 224.50 | 246.12 | 0.857 to 0.949 | Metal |
| All paths (`-u`) | 238.99 | 220.41 | 240.93 | 0.885 to 0.965 | Metal |
| JPEG files | 210.60 | 198.76 | 230.38 | 0.839 to 0.918 | Metal |
| Symbolic links | 206.31 | 190.10 | 229.96 | 0.809 to 0.882 | Metal |
| Digit before .rs | 219.53 | 209.42 | 245.38 | 0.799 to 0.892 | Metal |
| Empty files | 337.07 | 338.30 | 348.92 | 0.934 to 1.005 | Inconclusive |

The three full listings were inconclusive in the previous study. Each favored Metal in this run. The empty-file search still needs file sizes. Its median elapsed time was 3.0% lower for Metal, but the interval includes a small Blood lead.

**What changed.** The [walker](../utilities/lfind.kn) can now check search permission and open a child in one lookup. The [Linux adapter](../native/task/fs.md) resolves `name/.` with [openat2](https://man7.org/linux/man-pages/man2/openat2.2.html) and rejects symlinks along that path. A worker can use the inode of the opened directory’s own dot record to rule out a cycle. Matching inode numbers require a full device comparison. The worker resolves pending identities before sharing a subtree or discarding cached descriptors. Size filters still request metadata. Missing dot records and unsupported kernels take the ordinary lookup path.

**Cost and checks.** The lfind executable grew from 44,040 to 46,876 bytes. The other four Metal programs, all five Blood programs and the timer were byte-identical to the previous replay. Complete output records still fit in 4,096-byte batches. The native and emulated adapters each passed 253 filesystem checks. The [traversal model](../proofs/Traversal.md) assumes stable, accurate directory records. It proves the deferred comparison under that assumption. The assembly and its correspondence to the model remain outside the proof.

**Scope.** Two logical CPUs on a shared Linux x86-64 laptop with warm inputs. The observer recorded CPU pressure, an increase in the CPU throttle counter and I/O pressure. Two warmups preceded 60 randomized paired rounds. Both all-paths rows ask Metal for the same listing while varying the bfd flags. Each median averages the middle two measurements. The intervals use paired geometric mean ratios and 10,000 bootstrap draws with Bonferroni adjustment across all 72 comparisons. These local measurements cover the listed commands. Language-wide performance, broader feature parity and independent acceptance remain open.

## Five utilities on one revision

[All 24 commands](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=previous#compare) · [72 comparisons](blood-utilities.csv) · [2,976 launches](../bench/cli-utilities.json) · [Reproduce](../evaluation/cli/README.md#five-utilities-on-one-revision)

The [Metal build](https://github.com/ParkerrDev/metal-lang/tree/f68054e3f0a93f8db613afcd5113472d93641e80) ran all 24 commands through five utilities. Each output passed its independent check across two warmups and 60 measured rounds. Metal had the lower median in 71 of 72 comparisons. The simultaneous 95% intervals favored Metal in 69 and left 3 inconclusive.

| Measure | Lower Metal median | Favors Metal | Inconclusive | Favors Blood |
| --- | ---: | ---: | ---: | ---: |
| Elapsed time | 23/24 | 21 | 3 | 0 |
| CPU time | 24/24 | 24 | 0 | 0 |
| Peak RSS per process | 24/24 | 24 | 0 | 0 |

**Where a Metal lead remains unproven.** These intervals estimate the paired ratio of Metal to Blood. A ratio below one favors Metal.

| Command | Measure | Metal | Blood | Simultaneous 95% interval | Result |
| --- | --- | ---: | ---: | ---: | --- |
| All paths (-H -I) | Elapsed time | 237.44 ms | 238.05 ms | 0.948 to 1.048 | Inconclusive |
| Visible paths | Elapsed time | 235.09 ms | 242.45 ms | 0.933 to 1.026 | Inconclusive |
| All paths (-u) | Elapsed time | 238.99 ms | 235.25 ms | 0.955 to 1.058 | Inconclusive |

**Closest supported lead.** The JPEG search took 210.60 ms for Metal and 224.91 ms for Blood. The adjusted interval was 0.908215896335 to 0.999867209991. Its upper end rounds to one at three decimal places. The lead needs confirmation on a quieter host. The other two previously unsettled searches, symbolic links and numbered Rust files, also favored Metal in this run.

**What changed since the [earlier build](#one-build-across-all-24-commands).** The same 43 generated inputs, directory tree, source files, Blood releases and timer were used. The five Metal executables accept operations at launch. The earlier fixed-schema record processor and dedicated disk counter are absent. Both disk tools now print the same apparent size and path. Both search tools handle compressed input internally. The other 23 Blood commands are unchanged. Two all-path rows use different Blood flags and produce the same paths.

**Directory output.** The native reader checks record widths, terminators and slashes in one pass. A cancellation test exposed a separate problem in the earlier walker. Interrupting a large pipe write could truncate a path. The new walker keeps every batch within 4,096 bytes, including terminators, for atomic blocking Linux pipe writes. This changes output costs on large listings. Both versions differ in other ways, so this comparison cannot isolate the cost of that change. See the [record model](../proofs/Traversal.md#directory-records) and [interruption test](../tests/streaming.py).

**Executable sizes.** Counts include one file-only search in which lfind and bgrep list the source tree. The sizes are the timed files on disk. They exclude external dependencies and are separate from the 72 timing and memory comparisons. Metal implements a subset of the peer query languages.

| Language | Program | Bytes | Commands |
| --- | --- | ---: | ---: |
| Metal | lgrep | 110,303 | 5 |
| Metal | lfind | 44,040 | 8 |
| Metal | ldu | 14,272 | 1 |
| Metal | lfields | 35,348 | 5 |
| Metal | ljson | 39,959 | 5 |
| Blood | bgrep | 3,116,040 | 6 |
| Blood | bfd | 1,743,888 | 7 |
| Blood | bdu | 1,596,640 | 1 |
| Blood | bjq | 2,411,472 | 5 |
| Blood | bawk | 1,596,336 | 5 |

**Scope.** Two logical CPUs, warm Linux x86-64, a shared laptop. The observer recorded CPU pressure, an increased CPU throttle count and I/O pressure. The runner randomized commands and tool order inside each block. Each paired geometric mean uses 10,000 bootstrap draws and Bonferroni correction across all 72 comparisons. Repeated rounds may be correlated. The memory metric is the largest process peak. Whole-group memory, cold execution, native AArch64 and independent evaluation remain open.

## Zstandard search

[Compare six workloads](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=codec#compare) · [54 comparisons](blood-codec.csv) · [768 launches](../bench/cli-codec.json) · [Reproduce](../evaluation/cli/README.md#native-decoder-replay)

On 40 compressed files, Metal’s median time fell from **25.95 ms to 12.39 ms**. Blood took 19.40 ms. Both lgrep builds ran in the same measurement blocks. The earlier binary and the compressed input hashes match the [first in-process study](#first-in-process-decoder).

Metal had lower median elapsed time, CPU time and peak RSS than Blood and ripgrep on all six inputs. The simultaneous 95% intervals favored Metal in all 18 comparisons with each tool. It finished before Blood in 178 of 180 measured pairs and before ripgrep in 179 of 180. The laptop recorded CPU pressure and an increase in the CPU throttle counter.

| Input | Matches | Metal ms | Blood ms | ripgrep ms | Earlier lgrep ms | Metal KiB | Blood KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Numbered lines, 40 files | 11,960 | 12.39 | 19.40 | 48.49 | 25.95 | 552 | 5,622 |
| Numbered lines, one file | 11,960 | 13.93 | 21.38 | 18.68 | 30.89 | 4,560 | 9,214 |
| Source, one file | 3,037 | 4.02 | 4.42 | 5.92 | 6.47 | 2,400 | 7,072 |
| Source, 32 files | 3,037 | 4.39 | 7.24 | 28.96 | 7.46 | 556 | 4,920 |
| Repeated lines | 4,096 | 3.22 | 4.19 | 5.75 | 4.32 | 4,320 | 9,010 |
| Base64 records | 256 | 3.81 | 4.56 | 6.32 | 6.04 | 2,400 | 7,296 |

**What changed.** The [Metal program](../utilities/lgrep.kn) parses the frames, constructs entropy tables, manages history and verifies checksums. Three [assembly operations](../native/task/codecs.md) handle the inner loops. The x86-64 decoder reads four independent Huffman streams together, copies repeated bytes forward and updates four checksum lanes. The compiler rejects conflicting borrows. The native operations check table slots, bit ranges, distances and output bounds during execution. The executable shrank from 110,695 to 110,303 bytes.

**Closest result.** On the single source file Metal took 4.02 ms and Blood took 4.42 ms. The adjusted interval for their paired elapsed-time ratio was 0.895 to 0.935. The table counts intervals below, crossing or above one for Metal divided by each comparator. All 54 comparisons share a single correction.

| Comparator | Measure | Favors lgrep | Inconclusive | Favors comparator |
| --- | --- | ---: | ---: | ---: |
| Blood | Elapsed time | 6 | 0 | 0 |
| Blood | CPU time | 6 | 0 | 0 |
| Blood | Peak RSS | 6 | 0 | 0 |
| ripgrep | Elapsed time | 6 | 0 | 0 |
| ripgrep | CPU time | 6 | 0 | 0 |
| ripgrep | Peak RSS | 6 | 0 | 0 |
| Previous | Elapsed time | 6 | 0 | 0 |
| Previous | CPU time | 6 | 0 | 0 |
| Previous | Peak RSS | 1 | 5 | 0 |

**Checks and limits.** All 768 launches produced the matching lines in the expected order. The [direct tests](../tests/codec_ops.py) ran 482 cases on each of four builds, plus short buffers and compiler rejections. All 761 [search checks](../tests/lgrep.py) passed per build. [Nine Lean theorems](../proofs/Search.md#zstandard) cover local properties. Decoder correctness as a whole remains open. Timings cover warm inputs on one logical CPU of a shared x86-64 Linux laptop, with two warmups and 30 measured rounds. AArch64 used emulation for correctness only. These results leave other formats, external dictionaries, windows above 16 MiB and cold storage untested.

## First in-process decoder

[Compare six workloads](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=zstandard#compare) · [54 comparisons](blood-zstandard.csv) · [768 launches](../bench/cli-zstandard.json) · [Reproduce the run](../evaluation/cli/README.md#zstandard-search)

The first [in-process lgrep](tasks.md#zstandard) read Zstandard files without starting another process. Metal used less peak memory than Blood on all six workloads. Blood had lower median elapsed and CPU times on all six. Adjusted intervals favored Blood on five for both measures and left the repeated lines unresolved. Metal finished first in 14 of 180 measured pairs against bgrep and 117 of 180 against ripgrep. The laptop recorded CPU pressure, an increase in the CPU throttle counter and I/O pressure.

| Input | Matches | Metal ms | Blood ms | ripgrep ms | Pipeline ms | Metal KiB | Blood KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Numbered lines, 40 files | 11,960 | 27.28 | 20.16 | 50.82 | 16.35 | 756 | 5,612 |
| Numbered lines, one file | 11,960 | 32.42 | 22.44 | 19.75 | 19.73 | 4,800 | 9,240 |
| Source, one file | 3,037 | 6.86 | 4.69 | 6.28 | 6.21 | 2,400 | 7,010 |
| Source, 32 files | 3,037 | 7.85 | 7.51 | 30.33 | 5.51 | 556 | 4,890 |
| Repeated lines | 4,096 | 4.64 | 4.53 | 6.09 | 6.10 | 4,320 | 8,986 |
| Base64 records | 256 | 6.36 | 4.90 | 6.71 | 6.76 | 2,400 | 7,306 |

**File layout matters.** The first two rows contain the same 800,000 lines. The next two contain the same 61,150 lines of source. Joining files changes both the number of opens and the compressed bytes. The 40 numbered files occupy 1,047,524 bytes together. The single frame occupies 403,658 bytes. Despite reading fewer bytes, lgrep took longer and touched more memory in the single frame. The earlier pipeline was fastest on the 40 files. These results led to the [native decoder replay](#zstandard-search).

**Measurement.** Each program searched for `fn` followed by a space. All 768 outputs matched the lines selected from the input bytes by Python, in order. Each group had two warmups and 30 measured rounds on one logical CPU of a shared Linux x86-64 laptop. The pipeline uses Bash to connect zstd 1.6.0 to the earlier lgrep. Both Metal binaries used the same compiler. Peak RSS is the high-water mark reported by `wait4`. It does not sum the simultaneous memory of subprocesses.

The table counts simultaneous 95% intervals below, across or above one for Metal divided by each comparator. The correction includes all 54 comparisons.

| Comparator | Measure | Favors lgrep | Inconclusive | Favors comparator |
| --- | --- | ---: | ---: | ---: |
| Blood | Elapsed time | 0 | 1 | 5 |
| Blood | CPU time | 0 | 1 | 5 |
| Blood | Peak RSS | 6 | 0 | 0 |
| ripgrep | Elapsed time | 4 | 0 | 2 |
| ripgrep | CPU time | 4 | 0 | 2 |
| ripgrep | Peak RSS | 6 | 0 | 0 |
| Pipeline | Elapsed time | 1 | 2 | 3 |
| Pipeline | CPU time | 2 | 0 | 4 |
| Pipeline | Peak RSS | 6 | 0 | 0 |

**Cost and scope.** The lgrep executable grew from 84,799 to 110,695 bytes. The decoder supports windows up to 16 MiB and checks frame sizes and optional checksums. It does not load external dictionaries. [761 checks](../tests/lgrep.py) passed on each of four builds, including AArch64 under emulation. [Six Lean theorems](https://github.com/ParkerrDev/metal-lang/blob/97023f4ba4ec423d7383b7d1360d3fd739468bb8/proofs/Zstandard.lean) covered local bounds and copying in this version. Full decoder correctness, cold files and other compression formats remain open.

## Regular expression alternatives

[Compare twelve searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=choices#compare) · [108 comparisons](blood-choices.csv) · [1,536 launches](../bench/cli-choices.json) · [Reproduce](../evaluation/cli/README.md#regular-expression-alternatives)

A search for `TODO|FIXME|HACK` has no single word that every match must contain. The previous program ran the expression on each line. The new program keeps the next position of each word and skips lines before the earliest hit. Both versions found 1,368 matching lines. Median elapsed time fell from 327.16 ms to 34.53 ms. Blood took 38.70 ms.

Metal finished before Blood in **359 of 360** measured pairs and before ripgrep in **360 of 360**. Across elapsed time, CPU time and peak RSS, simultaneous 95% intervals favored Metal in 36 of 36 comparisons with Blood and 36 of 36 with ripgrep. The laptop recorded CPU pressure, an increase in the CPU throttle counter, GPU throttling and I/O pressure.

| Pattern | Matching lines | Metal ms | Blood ms | ripgrep ms | Previous ms | Ahead of Blood |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `TODO\|FIXME\|HACK` | 1,368 | 34.53 | 38.70 | 66.98 | 327.16 | 30/30 |
| `panic!\|unreachable!\|unimplemented!\|todo!` | 2,590 | 37.03 | 42.77 | 67.10 | 328.41 | 30/30 |
| `extern "(C\|system\|Rust)"` | 2,153 | 28.44 | 39.64 | 54.38 | 28.52 | 30/30 |
| `\b(usize\|isize)\b` | 14,939 | 33.60 | 39.98 | 69.98 | 327.52 | 30/30 |
| `\b(u\|i)(8\|16\|32\|64\|128)\b` | 78,859 | 64.28 | 76.99 | 143.27 | 331.28 | 30/30 |
| `#\[(test\|bench\|ignore\|should_panic)\]` | 6,382 | 37.08 | 44.89 | 58.28 | 38.05 | 30/30 |
| `pub (struct\|enum\|trait) [A-Z]\w+` | 3,743 | 36.97 | 43.66 | 57.68 | 36.83 | 30/30 |
| `^[ \t]*(///\|//!) [A-Z]` | 62,896 | 41.80 | 92.46 | 83.45 | 322.37 | 30/30 |
| `\b(Ok\|Err\|Some\|None)\(` | 21,184 | 39.30 | 44.57 | 67.08 | 181.12 | 29/30 |
| `(use\|mod) [a-z_]+;` | 2,672 | 34.06 | 41.73 | 69.20 | 334.55 | 30/30 |
| `\.(unwrap\|expect\|clone)\(` | 10,500 | 35.55 | 41.74 | 68.96 | 54.86 | 30/30 |
| `https?://(github\.com\|doc\.rust-lang\.org\|crates\.io)/` | 4,515 | 30.77 | 37.01 | 68.95 | 30.75 | 30/30 |

**What changed.** The [matcher](tasks.md#alternatives) follows alternatives through the compiled expression. A match of `(use|mod) [a-z_]+;` must contain either `use ` or `mod `. At a hit, the matcher checks for a nonempty run of lowercase letters or underscores ending at a semicolon. When a path has more complicated conditions, it uses the strings to skip impossible lines and runs the full expression on the rest. If a path can match without a literal or the planner runs out of space, ordinary matching remains available.

**How to read the results.** The columns below count paired intervals entirely below one, overlapping one or entirely above one for the new lgrep divided by the comparator. The correction covers all 108 comparisons, including the previous build.

| Comparator | Measure | Favors new lgrep | Inconclusive | Favors comparator |
| --- | --- | ---: | ---: | ---: |
| Blood | Elapsed time | 12 | 0 | 0 |
| Blood | CPU time | 12 | 0 | 0 |
| Blood | Peak RSS | 12 | 0 | 0 |
| ripgrep | Elapsed time | 12 | 0 | 0 |
| ripgrep | CPU time | 12 | 0 | 0 |
| ripgrep | Peak RSS | 12 | 0 | 0 |
| Previous | Elapsed time | 9 | 3 | 0 |
| Previous | CPU time | 9 | 3 | 0 |
| Previous | Peak RSS | 0 | 12 | 0 |

Nine elapsed intervals favored the new lgrep over the previous version. Three controls already used a common literal. Calling conventions, public type names and repository links all had inconclusive timing intervals between versions. For the last two, the new median rose by 0.14 ms and 0.02 ms respectively. Peak RSS comparisons between the two builds were inconclusive for every pattern. The only measured pair that Blood won was a search for result and option constructors.

**Cost and checks.** The executable grew from 78,671 to 84,799 bytes. The previous build reproduced the exact binary from the [recursive study](#recursive-search). All 1,536 outputs matched Python byte for byte, including filenames and order. [707 correctness checks](../tests/lgrep.py) passed on each of four builds. [Five Lean theorems](../proofs/ChoiceSearch.lean) describe when a set of strings covers every accepting path and how a delimiter bounds a class run. The implementation does not yet produce a proof for each plan.

**Scope.** These local patterns ran on one logical CPU of a shared Linux x86-64 laptop. All four tools received the same ordered list of 3,725 warm source files with 2,118,903 lines. AArch64 used emulation for correctness only. These results do not measure directory discovery or the full [bgrep workload](https://blood-lang.org/bgrep). Unicode, cold storage and expressions with no useful literal or class filter remain open.

## Recursive search

[Compare 16 commands](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=recursive#compare) · [All 96 comparisons](blood-recursive.csv) · [1,536 launches](../bench/cli-recursive.json) · [Reproduce](../evaluation/cli/README.md#recursive-search)

Each program started with one directory. The timer included walking it, applying ignore rules, sorting entries, searching files and writing output. On the project fixture, rules reduced 3,734 regular files to 1,606 visible paths. Listing those paths took 3.55 ms with lgrep, 4.38 ms with bgrep and 8.16 ms with ripgrep at the median.

Metal finished first in **474 of 480** timed pairs against Blood and **479 of 480** against ripgrep. The simultaneous 95% intervals favored Metal on elapsed time, CPU time and peak RSS for all 16 commands against both tools. The smallest percentage lead over bgrep on median elapsed time came from the literal TODO search on the source tree. Metal lost three of those 30 pairs. The laptop recorded CPU pressure, an increase in the CPU throttle counter and GPU throttling.

| Arguments after common lgrep flags | Output | Metal ms | Blood ms | ripgrep ms | Ahead of Blood |
| --- | ---: | ---: | ---: | ---: | ---: |
| `--files tree` | 3,623 paths | 6.12 | 8.70 | 13.49 | 30/30 |
| `--files --hidden --no-ignore tree` | 3,725 paths | 6.33 | 8.67 | 8.69 | 30/30 |
| `-F TODO tree` | 292 lines | 32.34 | 34.68 | 41.64 | 27/30 |
| `-Fl unsafe tree` | 1,305 paths | 25.63 | 29.69 | 40.47 | 30/30 |
| `-Fn 'pub struct ' tree` | 5,521 lines | 33.49 | 39.01 | 47.69 | 30/30 |
| `-E 'fn [a-z_]+\(' tree` | 49,855 lines | 44.92 | 52.94 | 52.74 | 30/30 |
| `-P '(\w+) == \1' tree` | 242 lines | 33.98 | 37.77 | 438.33 | 28/30 |
| `-P '(?<=fn )\w+(?=\(&self\b)' tree` | 11,184 lines | 35.40 | 39.05 | 212.89 | 29/30 |
| `--files project` | 1,606 paths | 3.55 | 4.38 | 8.16 | 30/30 |
| `--files --hidden --no-ignore project` | 3,734 paths | 6.31 | 8.62 | 8.83 | 30/30 |
| `-F TODO project` | 17 lines | 11.61 | 13.14 | 18.36 | 30/30 |
| `-E 'fn [a-z_]+\(' project` | 20,194 lines | 15.58 | 18.52 | 22.38 | 30/30 |
| `--files -g '*.rs' tree` | 3,076 paths | 6.47 | 8.85 | 13.98 | 30/30 |
| `-g '**/mod.rs' -F TODO tree` | 8 lines | 9.45 | 11.60 | 17.21 | 30/30 |
| `-g '*.rs' -g '!**/tests/**' -F TODO tree` | 274 lines | 26.56 | 29.92 | 36.25 | 30/30 |
| `-g 'project/src/**/mod.rs' -F 'fn ' project` | 2,511 lines | 4.85 | 6.70 | 9.85 | 30/30 |

**Why the order matters.** Sort each directory before descending and `a/x` appears before `a.rs`. Sorting complete paths would reverse those two. The [walker](../utilities/lgrep.kn) keeps a stack of directory entries and active rules. It discards a directory’s rules on exit and queues selected paths in visit order. Fixed strings, byte regexes, backreferences and lookaround share this queue. Parallel workers can process adjacent ranges. These timings use one worker and one logical CPU for all three tools.

**Checks and cost.** An independent Python reference used explicit fixture membership tests and byte patterns. All 1,536 ordered outputs matched, including path prefixes and line numbers. The [test suite](../tests/lgrep.py) passed 653 checks on each of four builds. [Six Lean theorems](../proofs/RecursiveSearch.lean) cover priority, restoring parent rules and ordered filtering. The executable grew from 58,534 to 78,671 bytes with the same compiler and flags. The queue reserves 64 MiB of virtual space for paths. Peak RSS measures resident pages.

**Scope.** This is a local comparison with [Blood bgrep 0.1.7](https://blood-lang.org/bgrep) and ripgrep 16 on warm Linux x86-64 files. AArch64 used emulation for correctness only. [Directory rules](tasks.md#recursive-search) cover a byte subset, with no global or ancestor Git configuration. The tree must stay stable between discovery and opening. Cold storage, Unicode and full compatibility with Git remain open. The other search studies below use explicit files.

## Symbol names in 12 languages

[First run](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=annotations#compare) · [Retest](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=glyphs#compare) · [Original intervals](blood-annotations.csv) · [Retest intervals](blood-glyphs.csv) · [Reproduce](../evaluation/cli/README.md#symbol-names-in-12-languages)

The scanner that beat Blood on the [34 earlier searches](#packed-unicode-search-index) lost six of the next 16 on both elapsed and CPU time. All six used patterns with many non-ASCII characters. After a change to the index, Metal took less elapsed time, CPU time and peak resident memory than Blood on each of the 16 searches. The second run used the same inputs we had just tuned on.

We [fixed the inputs, commands and expected output hashes](https://github.com/ParkerrDev/metal-lang/commit/7ad966000e009dd5994859c1018c6202d2c0b558) before the first run. Each process read 46,752 rows of [CLDR 46](https://www.unicode.org/Public/cldr/46/core.zip) symbol names and keywords, totaling 3,451,283 bytes. Each language supplied a file of 64 names. Four more searches used 32 Japanese names, 256 names across languages, 128 symbols and an inverted search excluding 64 names. A scalar trie and a separate substring scan agreed on the expected lines. All 4,096 launches across the two runs returned those lines in order.

### Where the time went

In Tamil the previous scanner made 1,577,127 calls to check complete matches. It could not use a shared filter for any of the 64 names. The [new scanner](https://github.com/ParkerrDev/metal-lang/commit/accecc87d3bc6a9ce755b9ace20d1b087991ec66) uses the final byte of one character and the first three bytes of the next. When all spellings fit in 15 slots, it indexes the combinations and checks the full pattern from the second character. A later byte can reject more candidates when spelling widths and the byte value are predictable. All 64 Tamil patterns qualified. The scanner made 3,647 full checks with the same work limit.

Here are the six searches that lost to Blood in the first run. All four time columns are elapsed medians in milliseconds from the **retest**, so they compare programs running in the same rounds. The final column gives simultaneous 95% bounds for the paired Metal to Blood time ratio.

| Search | Prior Metal | Metal | Blood | ripgrep | Ratio interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hindi | 318.061 | 6.646 | 14.093 | 11.204 | 0.465 to 0.499 |
| Thai | 150.253 | 6.424 | 13.809 | 6.519 | 0.453 to 0.499 |
| Tamil | 331.160 | 8.063 | 17.667 | 8.110 | 0.445 to 0.474 |
| Georgian | 100.726 | 6.913 | 91.567 | 13.607 | 0.069 to 0.080 |
| 256 names | 309.636 | 13.673 | 185.858 | 76.966 | 0.071 to 0.075 |
| Inverted | 100.139 | 10.425 | 51.557 | 16.646 | 0.194 to 0.217 |

### What the comparison supports

Each run used one logical CPU per command, randomized order, two warmup rounds and 30 measured rounds. The paired bootstrap used 10,000 draws and a Bonferroni adjustment over 144 comparisons per run. Each of three peers contributes 16 searches times three measures. Bounds below one favor Metal. The two runs have separate adjustments.

| Peer | First run, lower / unresolved / higher | Retest, lower / unresolved / higher |
| --- | ---: | ---: |
| Blood | 36 / 0 / 12 | 48 / 0 / 0 |
| ripgrep | 28 / 4 / 16 | 44 / 4 / 0 |
| Prior Metal in that run | 11 / 35 / 2 | 27 / 21 / 0 |

Metal finished sooner than Blood in 479 of 480 measured pairs in the retest. Elapsed and CPU time against ripgrep remained unresolved for Tamil and Thai. Against the previous scanner, elapsed time was unresolved for English, French and the 32-name Japanese set. The executable grew from 145,043 to 149,579 bytes. Greek and Russian still needed scalar restarts.

The [first run](../bench/cli-annotations.json) compared Metal revisions `5d19886` and `8de9f6c`. The [retest](../bench/cli-glyphs.json) compared `accecc8` and `5d19886`. Both scanners in the retest produced identical native binaries under either compiler image. The compiler change between runs affected WebAssembly. The timer, Blood and ripgrep binaries stayed identical. [Counters](../bench/cli-annotations-probe.json) came from separate untimed builds.

Both runs recorded CPU and I/O pressure and increased throttle counters on one shared Linux x86-64 laptop. The 1,052 checks per target include emulated AArch64. [Lean checks](../proofs/Search.md#unicode-fixed-strings) cover filter properties under stated assumptions. Native Arm timing, new reserved inputs, independent review and the wider evaluation remain open.

## Packed Unicode search index

[Compare 34 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=packed#compare) · [306 results](blood-packed.csv) · [Raw timings](../bench/cli-packed.json) · [Reproduce](../evaluation/cli/README.md#combined-unicode-retest)

**On the 64 action words that were inconclusive in the [previous study](#regression-check-on-the-earlier-22-searches), Metal now took 2.224 ms and Blood took 2.984 ms.** Both returned the same 5,631 lines. Metal finished first in all 30 measured pairs for this search. The paired Metal to Blood ratio intervals were 0.719 to 0.788 for elapsed time and 0.732 to 0.771 for CPU time.

### What changed

The [previous scanner](https://github.com/ParkerrDev/metal-lang/commit/8de9f6c31fbe49a3f384078b0888f4ee769144e6) indexed 56 of the 64 words. For example, the letter `k` in `make` can also match the three-byte Kelvin sign. The [new scanner](https://github.com/ParkerrDev/metal-lang/commit/5d19886434fa06d1d5a2ede5fae3583c00fe9c2c) can index both four-byte prefixes even when one ends inside a character. It checks the entire match before returning a row. The [instrumented builds](../bench/cli-packed-probe.json) counted 64 indexed words, zero candidates from individual scans instead of 17,519, and 6,263 full checks instead of 6,890. Neither scanner exhausted its work budget on this query.

Each of the 65,536 bucket heads now occupies two bytes. A link stores the previous head and pattern number together. On 4,096 character codes the median peak resident set fell from 1,440 to 960 KiB. Blood used 9,952 KiB. The Metal executable grew from 142,963 to 145,043 bytes.

### Retest on known inputs

The [catalog retest](blood-lexicon.csv) and [project retest](blood-survey.csv) supplied the same inputs, patterns and expected outputs. The new run randomized all 34 searches together. The table shows median elapsed milliseconds including startup. Both Metal sources used the same compiler.

| Query | Lines returned | Metal | Prior source | Blood | ripgrep |
|:--|--:|--:|--:|--:|--:|
| 64 action words | 5,631 | 2.224 | 3.021 | 2.984 | 17.926 |
| 64 codes | 81 | 3.130 | 2.995 | 4.097 | 5.455 |
| 4,096 codes | 5,953 | 10.495 | 11.173 | 15.476 | 2,489.665 |
| 64 names | 68 | 3.709 | 3.604 | 4.283 | 11.887 |
| Latin script | 728 | 1.466 | 1.815 | 7.064 | 9.534 |
| Exclude 64 names | 19,060 | 4.476 | 4.599 | 8.559 | 8.410 |

All 4,352 launches returned the expected output. Metal had the lower median elapsed time, CPU time and peak RSS on every search against both Blood and ripgrep. The adjusted intervals favored Metal on all 102 comparisons with each tool. Metal finished sooner in 1,013 of 1,020 measured pairs against Blood and 1,020 of 1,020 against ripgrep.

| Compared with prior Metal | Favors new | Inconclusive | Favors prior |
|:--|--:|--:|--:|
| Elapsed time | 11 | 23 | 0 |
| CPU time | 15 | 17 | 2 |
| Peak RSS | 18 | 16 | 0 |

**Two CPU regressions remain.** On 64 character codes CPU time rose from 2.879 to 3.0105 ms. On 64 character names it rose from 3.491 to 3.591 ms. Both elapsed time intervals included a tie. Intervals use paired geometric ratios. Medians can move in a different direction, as with peak RSS for 64 codes.

### Limits of this result

The runner used bgrep 0.1.7, ripgrep 16.0.0 and both Metal builds on one logical CPU of a shared Linux x86-64 laptop. Each query had two warmups and 30 measured rounds per tool. The laptop recorded CPU and I/O pressure and increased throttle counters. The standard 10,000 bootstrap draws cannot estimate the Bonferroni tail at 1 in 12,240. The archive retains those unresolved intervals. The table uses 61,200 supplemental draws from the same samples for simultaneous 95% intervals across all 306 comparisons.

Each build passed 1,044 executable checks on its target, including AArch64 under emulation. The [Lean notes](../proofs/Search.md#unicode-fixed-strings) cover slot bounds, packed links and prefix choices. Full scanner refinement, independent testing on unseen inputs and native Arm timing remain open. These results cover fixed-string search on known inputs. Broader language and compiler comparisons remain open.

## Character and locale catalogs

[First run](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=catalog#compare) · [Catalog retest](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=lexicon#compare) · [Project retest](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=survey#compare) · [Reproduce all three](../evaluation/cli/README.md#character-and-locale-catalogs)

**The first catalog run exposed six searches where Blood was faster.** The revised scanner took 4.516 ms to return 19,060 lines without any of 64 names. The previous Metal source took 273.363 ms in the same run. Blood took 8.407 ms. Both Metal builds used the same compiler for this comparison.

### First run on reserved inputs

We [committed the queries and expected output hashes](https://github.com/ParkerrDev/metal-lang/commit/df0035be44b45a9e2532e5cecaa7e790b2681de2) before measuring the [released scanner](https://github.com/ParkerrDev/metal-lang/commit/668494225437773bab8303cba496bef9dc2b179e). The 12 searches use 40,116 records from the [Unicode 16 character database](https://www.unicode.org/Public/16.0.0/ucd/) and 19,167 localized display names from [CLDR 46](https://www.unicode.org/Public/cldr/46/). A pattern file selects terms from one or more languages. Each locale search reads all 18 locales. The verifier uses a separate trie of folded characters, then compares the count and ordered hash of the original output lines.

The [first run](../bench/cli-catalog.json) favored Metal in [24 of 36 comparisons](blood-catalog.csv) with Blood. Blood had lower elapsed and CPU time on 64 codes, 4,096 codes, both character name sets, the Arabic and Hebrew set and the inverted search. Metal used less peak resident memory in every case. Against ripgrep, 30 comparisons favored Metal, four favored ripgrep and two were inconclusive.

### What changed in the scanner

The [scanner](https://github.com/ParkerrDev/metal-lang/commit/8de9f6c31fbe49a3f384078b0888f4ee769144e6) checks two possible start positions with one lookup. For a filter such as `abcd`, it records both `abc` and `bcd`. If the three bytes starting at the second position have an empty bucket, neither position can match. The scanner still checks actual characters on a hit. It can also pair two UTF-8 characters that each occupy two bytes and add all their case variants to the index. Inverted search now emits the rows between verified hits.

For 4,096 codes, the [separate instrumented builds](../bench/cli-catalog-probe.json) counted 20,946 calls to the full comparison routine, down from 290,603. The shared index stayed within its work limit in every block. The earlier version fell back to individual scans 28 times. The [Lean proofs](../proofs/Search.md#unicode-fixed-strings) cover the skip rule under a marking assumption, spelling combinations and inverted row order. Full refinement of the scanner remains open.

### Retest after tuning

The 12 searches were known during tuning. Each column gives the median elapsed time in milliseconds including startup. The [raw samples](../bench/cli-lexicon.json) and [108 comparisons](blood-lexicon.csv) include CPU time and peak resident memory.

| Query | Lines returned | Metal | Previous source | Blood | ripgrep |
|:--|--:|--:|--:|--:|--:|
| 64 codes | 81 | 2.860 | 4.161 | 3.923 | 5.225 |
| 512 codes | 711 | 4.281 | 6.456 | 10.033 | 90.334 |
| 1,024 codes | 1,397 | 5.597 | 9.020 | 11.304 | 277.250 |
| 4,096 codes | 5,953 | 10.946 | 85.743 | 15.019 | 2,460.777 |
| 64 character names | 68 | 3.542 | 7.184 | 4.293 | 11.653 |
| 256 character names | 319 | 5.791 | 18.764 | 13.079 | 53.055 |
| Spanish, French, German and Vietnamese | 728 | 1.716 | 1.654 | 6.865 | 9.383 |
| Japanese, Chinese and Korean | 74 | 1.810 | 1.821 | 3.265 | 5.080 |
| Ukrainian and Russian | 89 | 1.958 | 7.708 | 21.174 | 6.976 |
| Arabic and Hebrew | 76 | 1.490 | 6.573 | 3.582 | 6.460 |
| 256 names across 18 locales | 447 | 15.025 | 26.583 | 32.114 | 52.863 |
| Exclude 64 names | 19,060 | 4.516 | 273.363 | 8.407 | 8.388 |

The adjusted intervals favored Metal in all 36 comparisons with Blood and all 36 with ripgrep. Metal finished sooner in 358 of 360 measured pairs with Blood. Against the previous Metal source, 20 comparisons improved, 12 regressed and four were inconclusive. The Latin script query slowed on both time measures. Ten memory comparisons regressed. On 4,096 codes, median peak RSS rose from 960 to 1,440 KiB. Blood used 9,896 KiB. The Metal executable grew from 137,547 to 142,963 bytes.

### Regression check on the earlier 22 searches

The [project retest](../bench/cli-survey.json) used the same four executables as the catalog retest on the [22 earlier workloads](#shared-unicode-index). The [adjusted intervals](blood-survey.csv) favored Metal in 64 of 66 comparisons with Blood and all 66 with ripgrep.

The remaining two comparisons cover **64 action words**. Median elapsed time was 3.266 ms for Metal and 3.328 ms for Blood. Median CPU time was 3.1565 ms and 3.1095 ms respectively. The adjusted Metal to Blood intervals were 0.962 to 1.036 for elapsed time and 0.990 to 1.043 for CPU. Both include a tie. The previous Metal source took 2.828 ms elapsed. Across the 22 searches, five comparisons favored the revised scanner, 24 favored the previous source and 37 were inconclusive.

### Measurement limits

All 5,888 launches across the three studies matched the reference. Each study used bgrep 0.1.7, ripgrep 16.0.0 and two Metal versions on one logical CPU of a shared x86-64 Linux laptop. The [x86 compiler changed](https://github.com/ParkerrDev/metal-lang/commit/6281c31) after the first run. The two retests used that compiler for both Metal sources. Each search had two warmups and 30 measured rounds in randomized order. Each study used 10,000 paired bootstrap draws with Bonferroni adjustment across its own 108 or 198 comparisons. All three recorded CPU pressure and throttle counter increases. The two catalog studies also recorded I/O pressure.

The executable suite passed 1,036 checks on Linux x86-64 and 1,036 under AArch64 emulation. Native Arm timing, independent acceptance and overall language comparisons remain open.

## Shared Unicode index

[Compare 22 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=indexed#compare) · [198 comparisons](blood-indexed.csv) · [First run](../bench/cli-indexed-before.json) · [Retest](../bench/cli-indexed.json) · [Reproduce](../evaluation/cli/README.md#shared-unicode-index)

**Looking up 256 stock codes took 2.797 ms with Metal and 4.470 ms with Blood.** In the same run, the first version of the index took 18.372 ms. Each tool found the same 52 lines in 10,000 inventory records.

### What changed between runs

The [first index](https://github.com/ParkerrDev/metal-lang/commit/c226b8b1df921b6153423724146712524db15f69) resolved the earlier uncertainty on 64 diagnostic words. Metal had lower elapsed time, CPU time and peak resident memory than Blood on all 16 familiar searches. Six more searches were reserved before timing. Blood was faster on action words and inventory codes, and ripgrep was faster on inventory and depot codes. Those differences held for both elapsed and CPU time. The adjusted intervals favored Metal on 62 of 66 comparisons against each tool.

The first planner chose filters separately. Many stock codes then competed for the same bucket. The [first counters](../bench/cli-indexed-before-probe.json) show the scanner exhausted its work allowance on all ten inventory blocks and checked a full pattern 346,397 times.

The [revised planner](https://github.com/ParkerrDev/metal-lang/commit/668494225437773bab8303cba496bef9dc2b179e) looks for three adjacent characters with only single-byte case variants. It samples the input and raises the estimated frequency of a triple each time a pattern chooses its bucket. This steers later patterns away from common prefixes. With 40 or more eligible patterns, one scan checks the shared table. Full comparisons reject collisions. The [work limit](tasks.md) still switches to individual searches when a block gets too expensive.

The [second counters](../bench/cli-indexed-probe.json) show 24,483 full comparisons on inventory and no switches. Depot searches switched once. On the action words, 62 of 64 patterns could share the scan, up from 55. The counters come from separate instrumented executables.

### Retest on the same inputs

All times below are median elapsed milliseconds including startup. Both Metal versions ran alongside Blood and ripgrep in the second study. The [CSV](blood-indexed.csv) includes all 22 pattern lists, CPU times, peak resident memory and simultaneous intervals.

| Search | Lines returned | Metal | First index | Blood | ripgrep |
|:--|--:|--:|--:|--:|--:|
| 64 diagnostic words | 977 | 1.129 | 1.180 | 1.808 | 14.990 |
| 64 action words | 5,631 | 2.655 | 3.423 | 3.099 | 18.693 |
| 77 geometry terms | 4,701 | 2.597 | 3.116 | 5.767 | 16.099 |
| 65 command flags | 103 | 2.106 | 1.960 | 3.714 | 5.303 |
| 72 Python names | 353 | 2.212 | 2.535 | 6.391 | 6.627 |
| 256 stock codes | 52 | 2.797 | 18.372 | 4.470 | 6.640 |
| 96 depot codes | 353 | 3.382 | 6.591 | 13.463 | 4.463 |

Metal had lower medians and the adjusted intervals favored it in all **66 comparisons with Blood** and all 66 with ripgrep. It finished sooner in 650 of 660 measured pairs with Blood and 659 of 660 with ripgrep. The tightest result against Blood came from action words. The geometric mean of the paired elapsed time ratios was 0.862, with an adjusted 95% interval of 0.827 to 0.907.

Against the first index, the revised planner improved elapsed and CPU time on seven searches. The other 52 comparisons were inconclusive. For example, the median rose on 65 command flags, while the adjusted ratio interval spanned 0.940 to 1.329. The executable grew from 139,963 to 141,123 bytes.

### Scope and replay

The [generator](../evaluation/cli/index_inputs.py) retains all [16 earlier searches](#large-unicode-pattern-sets). Four additions use 18,937 lines of committed project code and documentation. Two use generated inventory records. Every one of the 5,632 launches across both runs matched the count and ordered hash of original lines selected by a Unicode 16 simple case folding reference.

Each run used bgrep 0.1.7, ripgrep 16.0.0 and two lgrep versions built by the same compiler. The tools shared one logical CPU on a Linux x86-64 laptop. Each search had two warmups and 30 randomized measured rounds. Each run used 10,000 paired bootstrap draws with Bonferroni adjustment across 198 comparisons. Both runs recorded CPU pressure and increases in the throttle counter.

The [search suite](../tests/lgrep.py) passed 1,022 checks on Linux x86-64 and 1,022 under AArch64 emulation. The [Lean lemmas](../proofs/Search.md) cover key arithmetic, bucket membership, the final load and the work allowance. Proving that the complete executable implements the model remains open. The retest used known inputs. Independent workloads, native Arm timings and comparisons outside these fixed-string searches remain separate work.

## Large Unicode pattern sets

[Compare 16 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=wide#compare) · [Time and memory](blood-wide.csv) · [Raw samples](../bench/cli-wide.json) · [Reproduce](../evaluation/cli/README.md#large-unicode-pattern-sets)

**Adding a seventeenth flag used to raise median search time from 0.545 ms to 19.325 ms. The new build took 0.540 ms and 0.565 ms respectively.** Both searches found the same four lines. With 256 session IDs, the median fell from 222.047 ms to 2.341 ms. Blood took 10.059 ms and ripgrep took 8.519 ms on that input.

### What the comparison supports

Metal had lower median elapsed time, CPU time and peak resident memory than Blood and ripgrep on all 16 searches. The simultaneous 95% intervals favored Metal on **47 of 48** comparisons with Blood and 48 of 48 with ripgrep. Metal finished sooner in 472 of 480 measured pairs with Blood and all 480 with ripgrep.

**Elapsed time for 64 diagnostic words remains unresolved.** Metal finished sooner in 29 of 30 rounds. Its slowest run took 4.943 ms. The paired geometric mean ratio was 0.928 and the adjusted interval included one. The analysis retains every measured round.

The last five rows were reserved before timing. They cover 5,544 lines from the Rune application and another 2,000 generated log lines. Metal finished sooner in 149 of 150 measured pairs with Blood on these rows. All 15 comparisons with each external tool favored Metal. The other 11 rows informed development.

Each time is the median in milliseconds. The last column gives the adjusted ratio interval against Blood. A ratio below one favors Metal.

| Search | Lines found | Metal | Blood | ripgrep | Prior lgrep | Ratio interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 flags | 4 | 0.540 | 1.035 | 2.924 | 0.545 | 0.501 to 0.782 |
| 17 flags | 4 | 0.565 | 1.045 | 3.101 | 19.325 | 0.512 to 0.562 |
| 32 flags | 4 | 0.703 | 1.144 | 3.896 | 35.691 | 0.506 to 0.650 |
| 64 flags | 24 | 1.060 | 1.223 | 4.755 | 70.367 | 0.848 to 0.930 |
| 16 diagnostic words | 236 | 0.744 | 1.108 | 4.366 | 0.731 | 0.643 to 0.888 |
| 17 diagnostic words | 241 | 0.667 | 1.148 | 4.506 | 19.069 | 0.486 to 0.618 |
| 32 diagnostic words | 643 | 0.978 | 1.319 | 8.660 | 32.970 | 0.618 to 0.769 |
| 64 diagnostic words | 977 | 1.503 | 1.692 | 13.990 | 57.157 | 0.860 to 1.147 |
| 17 session IDs | 17 | 0.547 | 1.588 | 2.510 | 16.362 | 0.322 to 0.446 |
| 64 session IDs | 64 | 0.907 | 3.207 | 3.777 | 58.730 | 0.278 to 0.348 |
| 256 session IDs | 256 | 2.341 | 10.059 | 8.519 | 222.047 | 0.229 to 0.235 |
| Rune, 24 keywords | 938 | 0.886 | 1.272 | 5.430 | 23.489 | 0.674 to 0.718 |
| Rune, 48 layout terms | 1,172 | 1.138 | 1.524 | 12.291 | 45.105 | 0.713 to 0.771 |
| Rune, 32 extensions | 99 | 0.793 | 1.083 | 2.695 | 33.939 | 0.700 to 0.908 |
| Log, 24 multilingual terms | 1,205 | 0.937 | 2.440 | 4.977 | 15.095 | 0.376 to 0.408 |
| Log, 128 task IDs | 128 | 1.453 | 5.662 | 4.258 | 119.579 | 0.252 to 0.264 |

### How the queue works

The [previous scanner](https://github.com/ParkerrDev/metal-lang/blob/f684568be705fae763ca971c18eb5d3ee9c3ca1b/utilities/lgrep.kn) checked each row separately once there were more than 16 patterns. The [new scanner](https://github.com/ParkerrDev/metal-lang/blob/c849f938f175eb92b5a302765e7ed7623c3f8cee/utilities/lgrep.kn) gives every nonempty pattern a cursor. For 17 to 4,096 patterns it keeps verified hits in a binary min-heap. After emitting a row once, it advances only the cursors for hits in that row. Misses stay out of the heap until the next block. The planner also estimates how often both ends of a pair occur, using only gaps with fixed byte widths. The [proof notes](../proofs/Search.md#unicode-fixed-strings) explain what the model assumes about heap updates.

Compared with the previous build, both time measurements improved on all 14 searches above the old limit. The intervals for the two 16-pattern controls and all 16 memory comparisons were inconclusive. The executable grew by 3,048 bytes to 138,059 bytes. The larger cursor and spelling tables reserve more address space. A process peak RSS measurement only counts resident pages.

### Inputs and limits

The [input definitions](../evaluation/cli/wide_inputs.py) and scanner were [committed together](https://github.com/ParkerrDev/metal-lang/commit/c849f938f175eb92b5a302765e7ed7623c3f8cee) before timing. The first 11 searches use 5,109 project lines and a 2,000-line log segment. The reserved searches use separate Rune files and another segment from the same log generator. A Python reference applied Unicode 16 simple case folding and checked the count and ordered hash of all original matching lines. All 2,048 launches matched.

The [runner](../evaluation/cli/wide.py) used bgrep 0.1.7, ripgrep 16.0.0 and two lgrep sources built with the same Metal compiler. Each case used two warmups and 30 randomized measured rounds on one Linux x86-64 CPU. Intervals use 10,000 paired bootstrap draws with Bonferroni adjustment across all 144 comparisons in this study. The shared host recorded CPU pressure and an increase in the throttle counter.

The executable suite passed 1,011 checks on Linux x86-64 and 1,011 under AArch64 emulation, including 4,096 patterns in ascending and descending order and 4,096 ties. Timings stop at 256 patterns. Very large sets, inverted searches, native Arm performance, different machines and independent acceptance remain open.

## Multiple Unicode patterns

[Compare 22 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=multiple#compare) · [Time and memory](blood-multiple.csv) · [Final samples](../bench/cli-multiple.json) · [Reproduce all three runs](../evaluation/cli/README.md#multiple-unicode-patterns)

**Metal had lower medians than Blood and ripgrep for elapsed time, CPU time and peak resident memory on all 22 searches.** The adjusted 95% intervals favored Metal on all 66 comparisons with each external peer. Metal finished sooner in 654 of 660 measured pairs with Blood and 656 of 660 with ripgrep. All patterns were known by this run. This measures the tested commands on one machine.

### What changed across three runs

1. [Separate cursors](https://github.com/ParkerrDev/metal-lang/commit/491528ca6aab90ed33f3e455a654b396b34408cf) let up to 16 patterns share a sample of the input. Each keeps its first verified hit in the remaining rows. The scanner outputs the earliest matching row once and keeps later hits. In the [first run](../bench/cli-multiple-before.json), the eight-message search took 1.356 ms at the median against 47.533 ms for Metal’s previous per-row matcher. Against Blood, 41 of 48 comparisons favored Metal. Blood won both time metrics for function names, exception names and command flags. One elapsed interval was inconclusive.
2. [Shorter filters](https://github.com/ParkerrDev/metal-lang/commit/ccf5e3d1c920b35087f00e837ba6b50e76fb7297) let short patterns use three adjacent characters. Variable-width prefixes are checked while walking backward. The [second run](../bench/cli-multiple-middle.json) included six new sets chosen before timing, on previously unused rows of the same log generator and project archive. It resolved the earlier losses to Blood and favored Metal in 64 of 66 comparisons. For `while `, `else ` and `return ` together, Blood had the lower median elapsed time, 1.783 ms against 1.834 ms. Both time intervals overlapped one.
3. [Adjacent pairs](https://github.com/ParkerrDev/metal-lang/commit/fd01f2a4d1a7f60cb204406bc544a659906534d1) can replace the single-character filter when the scanner cannot use three characters. For example, the long s in `elſe` takes two UTF-8 bytes. The first two letters still occupy one byte each. The new filter checks those two letters and confirms the rest of the word. The [final run](../bench/cli-multiple.json) reused all 22 searches from run 2.

The table gives median elapsed milliseconds in the final run. Each row counts once even if it matches several patterns. The [CSV](blood-multiple.csv) contains every pattern, all three metrics and the paired intervals.

| Search | Matching lines | Metal | Blood | ripgrep | Previous lgrep |
| --- | ---: | ---: | ---: | ---: | ---: |
| Eight service messages | 404 | 1.413 | 4.285 | 7.919 | 1.373 |
| Overlapping words and duplicates | 1,011 | 0.994 | 1.773 | 2.819 | 1.029 |
| Four entry points | 105 | 0.730 | 1.312 | 2.748 | 0.720 |
| Eight error names | 139 | 1.055 | 1.537 | 5.090 | 1.060 |
| Sixteen command flags | 124 | 1.268 | 1.608 | 3.021 | 1.279 |
| Control flow | 1,213 | 1.086 | 1.628 | 2.724 | 1.660 |
| Metal utilities | 121 | 0.806 | 1.401 | 2.564 | 0.838 |
| One status value | 12,000 | 1.911 | 2.236 | 3.466 | 1.837 |

Against the preceding Metal version, the final change reduced both time metrics on control flow and CPU time on utility names. It increased both time metrics for `status=ok` alone, which matched every row. The other 61 comparisons were inconclusive. The optimized x86-64 program grew from 133,867 to 135,011 bytes. The effect of that growth on other uses remains open.

### Scope and checks

The [input generator](../evaluation/cli/multi_inputs.py) uses two disjoint 12,000-line log segments and two disjoint systematic samples from 245,208 project lines. Eighteen commands pass 2 to 16 patterns with `-e`. Four one-pattern searches check for regressions. All four tools read the same bytes on one Linux x86-64 CPU. Every launch had to match the count and ordered hash of the original lines selected by a Python reference using Unicode 16 simple folds. Every run included bgrep 0.1.7, ripgrep 16.0.0 and two lgrep sources built with the same compiler within that run.

Each run used two warmups and 30 randomized measured rounds per case. Across the three runs, all 7,680 launches matched the reference. Each analysis used 10,000 paired bootstrap draws and two-sided Bonferroni correction across its own comparisons. The final family contains 198 comparisons. A favorable result requires the upper bound of the simultaneous 95% interval for the geometric mean ratio to be below one. The intervals do not adjust for tuning across runs. CPU pressure and an increase in the throttle counter occurred in all runs. The first two also recorded I/O pressure. Independent inputs, machines and formal acceptance remain open.

[Executable checks](../tests/lgrep.py) passed 997 cases on Linux x86-64 and 997 under AArch64 emulation. [Lean](../proofs/Search.md#unicode-fixed-strings) checks how valid cursors combine and which later positions can be reused. It also checks the spelling capacity and how an exact pair or triple combines with a reverse prefix and a forward suffix. Correct decoding, individual cursor positions and generated machine instructions remain assumptions.

## Checking all three bytes

[Compare all 28 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=triples#compare) · [Time and memory](blood-triples.csv) · [Raw samples](../bench/cli-triples.json) · [Reproduce](../evaluation/cli/README.md#checking-all-three-bytes)

**Metal recorded lower median elapsed time, CPU time and peak resident memory than Blood and ripgrep on each of 28 searches.** It finished sooner in 835 of 840 measured pairs with Blood and 838 of 840 with ripgrep. The six new searches accounted for 180 of those pairs per peer. All 180 favored Metal against each peer.

### The alternating pattern

The [previous scanner](#masked-byte-pairs) slowed down on a repeated `abab` prefix ending in `aaba`. Its mask found 8,135 possible pairs of letters b three bytes apart. Checking the intervening a still left 4,096 full comparisons. The [revised scanner](https://github.com/ParkerrDev/metal-lang/commit/d112376ef5d438411a7a30446190ed16fb632802) checks all three folded bytes at the selected position before comparing the rest of the pattern. Only 57 positions passed.

On this input, median elapsed time fell from 1.872 to 1.050 ms and CPU time from 1.780 to 0.957 ms. Blood took 46.608 ms elapsed and ripgrep took 4.608 ms. The x86-64 executable grew by 208 bytes to 131,579 bytes. Both Metal versions used the same compiler.

The [counter](../evaluation/cli/triple_probe.py) also recorded a drop from 4,096 full comparisons to 50 for a new pattern starting with the Kelvin sign and long s. These characters have spellings with different UTF-8 widths, so checking a discarded match can require walking back through its prefix. Median elapsed time fell from 2.925 to 0.983 ms. For the bracket pattern both scanners made 57 full comparisons. The timed executables contained no counters.

### Six new patterns

We [committed the patterns and inputs](https://github.com/ParkerrDev/metal-lang/blob/d112376ef5d438411a7a30446190ed16fb632802/evaluation/cli/triple_inputs.py) with the change before timing them. Four search 16,384 generated lines. Two search the same 245,208 project lines as the earlier study. The other 22 patterns were already known. Times below are median elapsed milliseconds.

| Search | Lines matched | Metal | Blood | ripgrep | Previous lgrep |
| --- | ---: | ---: | ---: | ---: | ---: |
| Three-letter cycle | 58 | 0.941 | 28.520 | 4.432 | 0.938 |
| Brackets and braces | 57 | 0.997 | 19.998 | 3.600 | 0.986 |
| Repeated status words | 52 | 0.907 | 9.917 | 4.868 | 0.871 |
| Variable-width prefix | 50 | 0.983 | 6.741 | 4.233 | 2.925 |
| Resolved file path | 126 | 2.143 | 3.704 | 6.631 | 2.159 |
| ValueError handler | 10 | 2.281 | 3.096 | 5.774 | 2.281 |

### What the measurements support

All four tools read identical bytes on one Linux x86-64 CPU. Two warmups and 30 shuffled measured rounds per pattern produced 3,584 launches. Each matched the count and ordered output hash from a Python reference using Unicode 16 simple case folding. The host recorded CPU pressure and an increase in its throttle counter. This measures fixed-string searches on standard input with bgrep 0.1.7 and ripgrep 16.0.0. It does not measure file discovery, compilation or performance on other machines.

The standard 10,000 bootstrap draws leave the simultaneous 95% bounds unresolved. A two-sided Bonferroni correction across 252 comparisons needs at least 10,080 draws to resolve one rank per tail. We retained this result in `intervals` and computed a **supplemental** analysis after collection using 50,400 draws, five ranks per tail. It uses the same 30 paired observations per case, seed 20261212 and geometric mean ratios. The table and CSV use these supplemental intervals. Their upper ends were below one on all 84 comparisons with each external peer. Against the [previous Metal source](https://github.com/ParkerrDev/metal-lang/tree/f4b7c7ea2b1d47ca6d78d93c49bb1d14ae0cc111), only the two time metrics on the alternating and variable-width patterns cleared that threshold. The other 80 comparisons were inconclusive. This is an exploratory result. The evaluation contract remains open.

[Search checks](../tests/lgrep.py) passed 952 cases on Linux x86-64 and 952 under AArch64 emulation. The [Lean model](../proofs/UnicodeSearch.lean) checks that the triple fits inside the block for a valid pair with gap at least two and that an actual match passes all three comparisons. The model assumes correct decoding and byte scans. It does not verify the native executable.

## Masked byte pairs

[Compare all 22 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=streams#compare) · [Time and memory](blood-streams.csv) · [Raw samples](../bench/cli-streams.json) · [Reproduce](../evaluation/cli/README.md#masked-byte-pairs)

**Metal used less elapsed time, CPU time and peak resident memory than Blood and ripgrep on all 22 searches.** Each tool read the same bytes on a single Linux x86-64 CPU. Metal finished first in 655 of 660 timed pairs with Blood and 660 of 660 with ripgrep. All four tools returned every matching line in the original order.

### Six reserved searches

We [committed the six searches](https://github.com/ParkerrDev/metal-lang/commit/52e64b25096224c05b9eee2f31d8cf03007c25a4) before timing either scanner on this input. The stream contains 245,208 lines from 1,118 source and documentation files at [the previous revision](https://github.com/ParkerrDev/metal-lang/tree/0f42e33266a16623a1c28454442bf1579e66bd60). These are new queries on a familiar project. Both tables report median elapsed milliseconds over 30 measured rounds.

| Pattern | Matching lines | Metal | Blood | ripgrep | Previous lgrep |
| --- | ---: | ---: | ---: | ---: | ---: |
| FROM PATHLIB IMPORT PATH | 514 | 2.057 | 2.795 | 6.059 | 3.160 |
| raise ValueError( | 579 | 2.189 | 3.296 | 5.813 | 3.143 |
| ſelf.assertEqual( | 3,445 | 2.855 | 4.511 | 6.862 | 3.980 |
| subprocess.run([str( | 7 | 2.043 | 3.258 | 5.862 | 2.510 |
| --TARGET AARCH64 -- | 7 | 1.826 | 2.764 | 3.401 | 1.996 |
| return subprocess.run | 22 | 2.116 | 3.315 | 6.363 | 3.331 |

On these six patterns, Metal won all 18 comparisons with each external peer. It finished sooner in 177 of 180 timed pairs with Blood. This test uses one project and one shared computer. Independent datasets and other hosts remain open.

### Sixteen development searches

These patterns guided tuning. They use the [same logs, repeated text and Rust source stream](#long-unicode-searches) as the previous study. Blood previously led on both time metrics for the Rust target attribute and on CPU time for the repeated a prefix. All three comparisons now favor Metal.

| Pattern | Matching lines | Metal | Blood | ripgrep | Previous lgrep |
| --- | ---: | ---: | ---: | ---: | ---: |
| Straße gesperrt in Wien | 348 | 1.641 | 3.340 | 5.209 | 2.535 |
| SERVICE DE VÉRIFICATION TERMINÉ | 364 | 1.771 | 3.439 | 11.350 | 2.563 |
| Καταγραφή ολοκληρώθηκε | 348 | 3.596 | 7.221 | 5.557 | 3.690 |
| СЕРВИС ОБНОВЛЕНИЯ ДАННЫХ | 379 | 1.839 | 9.511 | 6.102 | 1.978 |
| Transport to 𐐀eseret via Kelvin | 374 | 1.292 | 2.732 | 5.299 | 2.716 |
| queue size exceeds 25 µm limit | 344 | 1.936 | 6.116 | 5.453 | 2.066 |
| session opened for user | 371 | 2.134 | 3.670 | 13.218 | 2.990 |
| 処理完了 ログファイルの保存先は東京 | 337 | 1.502 | 2.822 | 2.561 | 1.696 |
| 128 × a, then b | 62 | 0.938 | 1.685 | 4.823 | 1.714 |
| 96 × σ, then µ | 58 | 1.156 | 232.421 | 7.247 | 1.156 |
| 16 × abab, then aaba | 57 | 1.812 | 46.365 | 4.374 | 1.648 |
| #[DERIVE(DEBUG, CLONE | 628 | 13.033 | 18.559 | 17.852 | 16.510 |
| #[cfg(target_arch = " | 1,312 | 13.291 | 15.691 | 18.116 | 16.672 |
| pub conſt fn new( | 142 | 13.334 | 38.682 | 36.202 | 24.146 |
| Some(Ordering::Less) | 15 | 12.911 | 18.978 | 30.096 | 15.789 |
| https://github.com/rust-lang/rust | 245 | 13.221 | 18.744 | 30.809 | 14.503 |

**Cost of the change.** Against the previous lgrep, Metal won 40 comparisons, lost two and left 24 inconclusive. The alternating pattern took 1.81 ms instead of 1.65 ms. Both its elapsed and CPU time increased. Neither time metric separated the builds on repeated sigma. Peak RSS was inconclusive for every comparison with the previous version. The new executable grew by 1,776 bytes to 131,371 bytes. Both Metal sources were compiled with the same compiler in this run.

A separate diagnostic build reported a distance of three at pattern offset 63 in the alternating search. Counting every position in the [repeated-text input](../evaluation/cli/phrase_inputs.py) gives 8,135 masked matches for two letters b three bytes apart. Testing for the letter a immediately after the first b leaves 4,096. The previous three-byte filter matched baa at only 57 positions. These are whole-input counts before line skipping and full verification. They explain why a wider gap can add work even when it reduces the number of scans.

### What changed in the scanner

The [native pair operation](tasks.md#rules) looks for two masked bytes at a fixed distance. A single scan can cover the ASCII case variants of a required substring. The mask also merges some punctuation. The [scanner](../utilities/lgrep.kn) checks the middle character and verifies the complete pattern. A common UTF-8 lead can replace several searches for different spellings. Only numbered row output requires counting every skipped line. Match totals remain checked.

[Guarded memory tests](../tests/pair.c) covered all 256 masks, overlapping matches and end-of-buffer reads. [Search checks](../tests/lgrep.py) passed 943 cases on each of Linux x86-64 and emulated AArch64. The [Lean models](../proofs/Search.md#line-numbers) cover the output projection and necessary filter conditions. The instruction implementations still need independent verification. The new primitive currently requires a native target.

The runner used two warmups and 30 shuffled rounds per pattern with bgrep 0.1.7, ripgrep 16.0.0 and both lgrep versions. Each of the 2,816 launches had to match the Python reference based on Unicode 16 simple folds. The paired geometric mean ratios use 10,000 bootstrap draws and simultaneous 95% intervals with Bonferroni correction across 198 comparisons. A win requires the upper bound below one. The host recorded CPU pressure and an increase in its throttle counter. The results concern case-insensitive fixed strings on standard input. File discovery, source assembly, regular expressions and compiler speed fall outside this measurement.

## Long Unicode searches

[Compare the searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=phrases#compare) · [All three metrics](blood-phrases.csv) · [First run](../bench/cli-phrases-before.json) · [Second run](../bench/cli-phrases.json) · [Reproduce](../evaluation/cli/README.md#long-unicode-searches)

**Blood was faster on all five reserved Rust searches in the first run.** We chose the [16 patterns](../evaluation/cli/phrase_inputs.py) before timing the Rust searches. The first 11 came from generated logs and repeated text used during development. On the Rust stream, Metal took 58.11 ms to find the constructor pattern with long s. Blood took 35.96 ms. Blood also won on the repeated a prefix. Across all 16 searches Metal won 36 of 48 comparisons with Blood and lost 12.

We then tuned on all 16 patterns. [lgrep](../utilities/lgrep.kn) now samples across the first complete block so file headers have less influence. For long patterns it can search for a rare three-byte sequence and check a later byte when every intervening spelling has a fixed width of one byte. On x86-64 with AVX2, [the substring scan](../native/task/runtime.s) checks the first and last bytes of 128 possible triples together. It only skips a group if every start fails. The matcher verifies the complete pattern and falls back to prefix matching when too many candidates survive.

**In the second run**, Metal won 42 of 48 comparisons with Blood. It used less peak memory on all 16 searches. Blood won elapsed and CPU time on the target architecture attribute and CPU time on the repeated a prefix. Elapsed time on that prefix and both time metrics on the Deseret phrase were inconclusive. Metal won all 48 comparisons with ripgrep. Against the previous lgrep source it won the 32 time comparisons. All 16 peak memory comparisons with that version were inconclusive.

The table gives median elapsed times in milliseconds for the second run. The first eight rows search 90,000 log lines. The next three search 12,288 lines of repeated text. The last five read one stream of 2,118,903 lines from 3,725 Rust files. Each file ends with a line feed in the stream, adding 81 bytes to the 73,000,241 original bytes. Timing excludes file discovery and concatenation.

| Pattern | Matching lines | Metal | Blood | ripgrep | Previous lgrep |
| --- | ---: | ---: | ---: | ---: | ---: |
| Straße gesperrt in Wien | 348 | 2.401 | 3.244 | 5.022 | 33.661 |
| SERVICE DE VÉRIFICATION TERMINÉ | 364 | 2.478 | 3.261 | 10.363 | 39.289 |
| Καταγραφή ολοκληρώθηκε | 348 | 3.428 | 6.469 | 5.255 | 3.686 |
| СЕРВИС ОБНОВЛЕНИЯ ДАННЫХ | 379 | 1.935 | 8.671 | 5.696 | 4.862 |
| Transport to 𐐀eseret via Kelvin | 374 | 2.600 | 2.680 | 5.233 | 17.087 |
| queue size exceeds 25 µm limit | 344 | 2.051 | 5.634 | 5.209 | 3.630 |
| session opened for user | 371 | 2.953 | 3.577 | 11.867 | 36.279 |
| 処理完了 ログファイルの保存先は東京 | 337 | 1.694 | 2.795 | 2.662 | 4.738 |
| 128 × a, then b | 62 | 1.629 | 1.582 | 4.418 | 28.884 |
| 96 × σ, then µ | 58 | 1.198 | 208.423 | 6.747 | 14.346 |
| 16 × abab, then aaba | 57 | 1.589 | 41.537 | 4.145 | 21.726 |
| #[DERIVE(DEBUG, CLONE | 628 | 15.675 | 17.693 | 17.128 | 25.675 |
| #[cfg(target_arch = " | 1,312 | 16.102 | 15.060 | 17.242 | 27.104 |
| pub conſt fn new( | 142 | 22.714 | 35.920 | 33.636 | 78.525 |
| Some(Ordering::Less) | 15 | 15.083 | 17.964 | 28.044 | 146.447 |
| https://github.com/rust-lang/rust | 245 | 14.040 | 17.830 | 29.057 | 52.340 |

Each run used one CPU per tool on a shared Linux x86-64 machine. Two warmups and 30 measured rounds per pattern gave 2,048 launches per run. The runner shuffled tools and patterns in the same order across runs. Python applied Unicode 16 simple case folding independently and checked all matching bytes in order. The [CSV](blood-phrases.csv) reports paired geometric mean ratios with simultaneous 95% intervals over 144 comparisons. A win requires the entire interval below one.

The compiler changed between runs. Each run built both Metal programs with its own compiler and the same [previous search source](https://github.com/ParkerrDev/metal-lang/blob/29727027b23bd0123aa3cde4e84e1a89b73b9609/utilities/lgrep.kn). The bgrep 0.1.7 and ripgrep 16.0.0 binaries stayed fixed. Both runs recorded CPU and I/O pressure and an increase in the CPU throttle counter. These results describe tuned utility workloads. Fresh source inputs, other machines and Unicode regular expressions remain open.

[Search tests](../tests/lgrep.py) passed 928 checks on Linux x86-64 and 928 under AArch64 emulation. [Guarded memory tests](../tests/wide_scan.c) cover both ends of three-byte matches near a protected page. The [Lean model](../proofs/Search.md#unicode-fixed-strings) checks conditions for skipping candidates. It assumes correct decoding and byte searches.

## Unicode fixed strings

[Compare the searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=folding#compare) · [All three metrics](blood-folding.csv) · [First run](../bench/cli-folding-before.json) · [Second run](../bench/cli-folding.json) · [Reproduce](../evaluation/cli/README.md#unicode-fixed-strings)

Metal’s `lgrep` finished first in 447 of 450 timed pairs with Blood’s `bgrep` and 448 of 450 with ripgrep. It had lower median elapsed time, CPU time and peak RSS for each of the 15 searches against both programs. All 90 simultaneous 95% intervals for the paired ratios fell below one.

Each program read the same 115,000 generated lines from standard input. The table gives median elapsed time in milliseconds over 30 measured rounds. The output comparison covers the original line bytes and order.

| Pattern | Matching lines | Metal | Blood | ripgrep |
| --- | ---: | ---: | ---: | ---: |
| KELVIN | 249 | 3.172 | 4.038 | 5.444 |
| Σίγμα | 253 | 2.317 | 6.224 | 5.292 |
| Straße | 242 | 2.434 | 4.449 | 5.395 |
| данные | 216 | 2.363 | 14.769 | 5.642 |
| ÅNGSTRÖM | 281 | 2.629 | 3.495 | 5.514 |
| µm | 237 | 3.886 | 6.355 | 4.421 |
| 𐐀emo | 235 | 2.482 | 6.401 | 5.313 |
| 東京 | 258 | 2.118 | 2.789 | 2.985 |
| ẞ | 516 | 2.386 | 4.350 | 3.766 |
| ſtatus | 11,287 | 4.276 | 5.570 | 6.920 |
| Ä | 250 | 2.255 | 2.805 | 3.738 |
| ΔΕΛΤΑ | 232 | 2.302 | 6.300 | 5.374 |
| tábla | 238 | 2.376 | 2.823 | 5.315 |
| élément | 242 | 2.506 | 2.761 | 5.368 |
| Ωmega | 248 | 2.640 | 4.137 | 5.258 |

### What changed after the first run

The first build had 39 favorable comparisons with Blood, one loss on CPU time for `élément` and five inconclusive results. A frequent letter caused many failed checks. The second build also checks whether the next byte could start any spelling of the following letter. For `élément` the CPU medians in the second run were 2.372 ms for Metal and 2.640 ms for Blood. The search executable grew from 125,731 to 126,699 bytes.

The [command](tasks.md#lgrep) uses [Unicode 16 simple folding](https://www.unicode.org/Public/16.0.0/ucd/CaseFolding.txt). For example, `ẞ` matches `ß` and stays distinct from `SS`. The second build passed 909 checks on Linux x86-64 and another 909 under AArch64 emulation. [Five theorems](../proofs/Search.md#unicode-fixed-strings) cover the filters and scalar search model. They assume correct decoding and complete spelling classes.

**Limits.** Both runs used the same patterns and generated log. They guided tuning. The runs were separate, so timing changes across builds can include shifts in host load. Each program ran on one logical CPU of a shared laptop with warm input. Both runs recorded CPU pressure and an increase in the throttle counter. The second also recorded I/O pressure. The comparison covers short fixed strings. Longer patterns, real logs, Unicode regular expressions and other platforms need separate measurements.

## Assertions beside a separator

Which repeated fields start with `user` and end in `id`? The [matcher](../utilities/lgrep.kn) can now test the two sides of a colon without consuming extra characters.

```sh
make -j1 lgrep
printf 'user_id:user_id\nid:id\nuser:user\n' | build/lgrep -Pnx '(\w+)(?<=id):(?=user)\1'
```

Only `1:user_id:user_id` passes. The [previous version](https://github.com/ParkerrDev/metal-lang/blob/114517f21701e09fa49a0cc04035ed93e3fabad6/utilities/lgrep.kn) rejected the pattern. The colon stays in the same place when the matcher tries a shorter copy. [Lean](../proofs/Search.md#a-single-backreference) checks when the two tests at that position can be reused.

**Six searches on Rust source.** [Metal and Blood](../bench/cli-separators.json) each matched the independent [Python byte matcher](../evaluation/cli/regex.py) on exit status, line count and the SHA256 of the complete ordered output. Each program read the same 3,725 paths containing 2,118,903 LF records. The [patterns](../evaluation/cli/separators.py) illustrate the grammar. A line can occur in more than one search.

| Search | Matching lines |
| --- | ---: |
| Repeated field name | 321 |
| Repeated name across `::` | 1,131 |
| Assignment to the same name | 4,435 |
| Equal numeric range endpoints | 127 |
| Repeated lowercase word | 155 |
| Repeated path component | 174 |

**Checks and cost.** The [shared corpus](../tests/lgrep.py) uses 24 patterns and six flag combinations on 1,418 ASCII records. The previous Metal build rejected all 144 commands. The new build and Blood bgrep 0.1.7 agreed with Python on all 144. All 1,374 local utility checks passed with both default and optimized builds on Linux x86-64 and emulated AArch64.

| Executable bytes | Previous | With inner checks |
| --- | ---: | ---: |
| x86-64 | 181,915 | 183,171 |
| AArch64 | 281,248 | 283,056 |
| x86-64 optimized | 166,227 | 167,395 |
| AArch64 optimized | 239,776 | 241,480 |

The [grammar](tasks.md#repeated-text) still allows one capture and eight lookarounds. An assertion cannot split the separator or refer to the capture. [Replay these checks](../evaluation/cli/README.md#assertions-beside-a-separator). This local comparison is unscored and includes no timing measurements.

## Repeated text with context checks

[Compare all 15 searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=guards#compare) · [90 comparisons](blood-guards.csv) · [1,440 launches](../bench/cli-guards.json) · [Reproduce](../evaluation/cli/README.md#repeated-text-with-context-checks)

Which field initializers repeat the field name immediately before a comma? The last pattern below matched 37 lines. It checks for a space on the left, captures a word, compares it with the word after the colon and checks for the comma. [The new matcher](tasks.md#repeated-text) combines a single repeated capture with assertions at either edge.

Metal finished before Blood in **450 of 450** timed pairs and before ripgrep in **450 of 450**. The table counts 15 patterns across elapsed time, CPU time and peak resident memory. All 90 intervals use one simultaneous 95% adjustment.

| Other tool | Lower Metal median | Favors Metal | Inconclusive | Favors other tool |
| --- | ---: | ---: | ---: | ---: |
| Blood bgrep 0.1.7 | 45/45 | 45 | 0 | 0 |
| ripgrep 16.0.0 | 45/45 | 45 | 0 | 0 |

Median elapsed time in milliseconds on 3,725 warm files. The last column counts rounds where Metal finished before Blood.

| Pattern | Matching lines | Metal | bgrep | ripgrep | Ahead of Blood |
| --- | ---: | ---: | ---: | ---: | ---: |
| `(?<!\w)(\w+)::\1\b` | 1,162 | 42.55 | 177.12 | 207.33 | 30/30 |
| `\b(\w+)::\1(?=\()` | 70 | 42.89 | 72.14 | 230.06 | 30/30 |
| `\b(\w+) == \1(?!\w)` | 111 | 29.18 | 34.65 | 409.89 | 30/30 |
| `(?<= )(\w+) = \1\b` | 4,754 | 52.81 | 139.85 | 333.77 | 30/30 |
| `(?<!\w)(\w+)\s+\1(?!\w)` | 347 | 269.95 | 1215.05 | 361.08 | 30/30 |
| `\b(\w+): \1\b(?!:)` | 373 | 52.60 | 110.29 | 410.69 | 30/30 |
| `(?<=/)(\w+)/\1(?!\w)` | 188 | 60.28 | 77.51 | 170.18 | 30/30 |
| `(?<![0-9])(\d+)\.\.\1(?![0-9])` | 127 | 27.56 | 35.84 | 168.10 | 30/30 |
| `(?<!\.)\b(\w+)\.\1(?!\w)` | 4,755 | 57.80 | 228.58 | 247.07 | 30/30 |
| `(?<!\w)([a-z]+)\s+\1(?![a-z])` | 180 | 263.24 | 1062.88 | 317.67 | 30/30 |
| `(?<!:)(\w+)::\1(?!:)` | 6,463 | 46.29 | 285.76 | 254.56 | 30/30 |
| `(?<!-)(\w+)-\1(?!-)` | 3,835 | 45.09 | 550.42 | 224.09 | 30/30 |
| `(?<= )(\w+) == \1(?!\w)` | 41 | 28.91 | 35.94 | 328.94 | 30/30 |
| `(?<!:)(\w+)::\1(?=::)` | 901 | 46.56 | 282.28 | 272.49 | 30/30 |
| `(?<= )(\w+): \1(?=,)` | 37 | 56.65 | 103.81 | 333.25 | 30/30 |

**Why shorter matches matter.** The longest repeated string can fail a context check while a shorter one passes. The matcher uses the same prefix table as fixed-string search to try the remaining widths. [Lean](../proofs/RepeatedSearch.lean) proves this retry rule given the correct table, longest overlap and predicate. It leaves parsing, byte comparisons and machine code to separate checks. The new optimized executable takes 112,435 bytes. The preceding 24-command study used a different lgrep build.

**Checks and limits.** All 1,440 launches matched Python on exit status, line count and the full ordered output across 2,118,903 records. The [868 checks](../tests/lgrep.py) passed on x86-64 and emulated ARM64 with both default and optimized builds. Only Linux x86-64 was timed. Each program ran on one logical CPU on the same shared laptop. Host observations recorded CPU pressure, CPU throttling, I/O pressure, memory pressure. These locally chosen patterns cover byte searches with one capture. That timing study did not include [checks beside a separator](#assertions-beside-a-separator). Unicode, multiple captures and more general separators remain open.

## Lookahead and lookbehind

[Compare twelve searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=lookaround#compare) · [All 72 comparisons](blood-lookaround.csv) · [1,152 launches](../bench/cli-lookaround.json) · [Reproduce](../evaluation/cli/README.md#lookahead-and-lookbehind)

Which names follow `fn ` and precede a shared receiver? The fifth pattern below found 11,184 matching lines. It uses lookbehind to check the text on the left and lookahead to check the text on the right. [Blood reports both categories](https://blood-lang.org/bgrep). We chose twelve local patterns because the published rows do not specify those expressions.

Metal finished first in **350 of 360** timed pairs against Blood and **360 of 360** against ripgrep. Across elapsed time, CPU time and peak RSS, the simultaneous 95% intervals favored Metal in 36 of 36 comparisons with Blood and 36 of 36 with ripgrep. The laptop recorded CPU pressure, throttling and I/O pressure.

Median elapsed time in milliseconds on 3,725 warm source files. The last column counts measured rounds where Metal finished sooner than bgrep.

| Pattern | Matching lines | Metal | bgrep 0.1.7 | ripgrep 16.0.0 | Ahead of Blood |
| --- | ---: | ---: | ---: | ---: | ---: |
| `(?<=fn )\w+` | 91,827 | 35.64 | 54.95 | 319.60 | 28/30 |
| `pub(?= fn )` | 30,407 | 30.90 | 40.41 | 146.08 | 30/30 |
| `(?<!pub )fn \w+` | 61,481 | 37.13 | 53.02 | 144.66 | 30/30 |
| `fn (?!test_)\w+\(` | 70,097 | 41.66 | 54.80 | 149.44 | 27/30 |
| `(?<=fn )\w+(?=\(&self\b)` | 11,184 | 30.77 | 35.66 | 221.56 | 30/30 |
| `\bimpl(?=<[^>]+>)` | 5,631 | 30.25 | 33.51 | 139.02 | 28/30 |
| `//(?=.*TODO)` | 273 | 28.13 | 31.80 | 164.52 | 30/30 |
| `//(?!/)[^\n]+` | 267,632 | 98.95 | 119.46 | 170.99 | 29/30 |
| `(?<![A-Za-z0-9_])unsafe\b` | 41,936 | 31.82 | 41.92 | 144.12 | 30/30 |
| `impl(?!\s+.*\bfor\b)\s+\w+` | 2,354 | 33.90 | 39.96 | 142.27 | 30/30 |
| `\bpub (?=(?:unsafe )?fn )\w+` | 36,990 | 39.82 | 49.94 | 142.70 | 29/30 |
| `fn (?=[a-z_]+\()(?!.{0,16}_test\b)\w+` | 49,829 | 42.38 | 66.14 | 146.58 | 29/30 |

**How the matcher works.** The output contains complete lines. A positive check at the outer edge can sometimes consume the text it checks without changing which lines qualify. For other cases, [lgrep](tasks.md#lookaround) tests short conditions directly. It scans forward for general lookbehind and backward for lookahead, marking matching positions in a shared byte per gap. Nested checks run first. A transition that reads the marks depends on its position and stays out of the ordinary transition cache.

**Checks and cost.** All 1,152 outputs matched the independent Python reference, including filenames and line order. The [test suite](../tests/lgrep.py) passed 603 checks on each of four builds. [Five Lean lemmas](../proofs/Lookaround.lean) cover edge checks, reversal and overlapping starts. The executable grew from 46,194 to 58,534 bytes with the same compiler and flags. General lookaround can use an extra byte per position in the longest record. Only Linux x86-64 was timed. AArch64 used emulation. The byte grammar permits eight stored tests and keeps backreferences separate. The [recursive study](#recursive-search) covers local ignore files. Unicode, general PCRE support and cold files remain open.

## Searches for repeated text

[Compare the searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=backrefs#compare) · [48 comparisons](blood-backrefs.csv) · [All 768 launches](../bench/cli-backrefs.json) · [Reproduce](../evaluation/cli/README.md#searches-for-repeated-text)

[Blood’s bgrep benchmarks](https://blood-lang.org/bgrep) include two cases with different winners against ripgrep. The first, `(\w+) == \1`, has a fixed separator. The second, `(\w+)\s+\1\b`, can match across one or more whitespace bytes. We ran both patterns and six related searches locally with byte matching, explicit paths and a single CPU. Blood’s published numbers use other inputs and versions.

Metal finished first in **240 of 240** timed pairs against Blood and **240 of 240** against ripgrep. Across elapsed time, CPU time and peak RSS, the simultaneous 95% intervals favored Metal in 24 of 24 comparisons with Blood and 24 of 24 with ripgrep. The laptop recorded CPU pressure, throttling and I/O pressure.

Median elapsed time in milliseconds over 30 measured rounds. The last column counts rounds where Metal finished sooner than bgrep.

| Pattern | Matching lines | Metal | bgrep 0.1.7 | ripgrep 16.0.0 | Ahead of Blood |
| --- | ---: | ---: | ---: | ---: | ---: |
| `(\w+) == \1` | 242 | 29.05 | 35.14 | 454.36 | 30/30 |
| `(\w+)\s+\1\b` | 9,084 | 273.68 | 1,373.41 | 682.43 | 30/30 |
| `\b(\w+)\s+\1\b` | 347 | 275.56 | 714.14 | 426.46 | 30/30 |
| `(\w+)::\1` | 7,542 | 45.45 | 111.16 | 251.14 | 30/30 |
| `(\w+)\.\1\b` | 10,175 | 58.02 | 152.69 | 269.68 | 30/30 |
| `(\w+) != \1` | 65 | 28.50 | 32.28 | 456.85 | 30/30 |
| `\b(\w+) = \1\b` | 5,092 | 52.23 | 125.80 | 407.78 | 30/30 |
| `(\w+)-\1\b` | 123 | 42.81 | 84.08 | 221.50 | 30/30 |

**How it works.** A backreference repeats text matched earlier in the same expression. For example, `xyzabc == abcdef` matches the first pattern because `abc` appears on both sides of the separator. The [new matcher](tasks.md#repeated-text) first finds the separator. A word boundary fixes the length of the capture on that side. Without a boundary, the matcher looks for a common suffix and prefix. Long runs reuse the fixed-string prefix table. Each match stays within one line.

**Checks and limits.** All 768 launches matched Python byte for byte, including filenames and line order, over 3,725 warm files with 2,118,903 records. [Five Lean lemmas](../proofs/RepeatedSearch.lean) cover the overlap test and word boundary reasoning. The [search suite](../tests/lgrep.py) passed 412 checks on each of four builds. Only Linux x86-64 was timed. AArch64 used emulation. Metal supports one capture with a disjoint separator. The [later lookaround study](#lookahead-and-lookbehind) covers assertions separately. Multiple captures, Unicode and general PCRE support remain open. The same compiler and flags produced a 46,194-byte executable, up 6,664 bytes from the [previous version](#searches-without-fixed-text).

## Searches without fixed text

[Compare eight searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=runs#compare) · [72 comparisons](blood-runs.csv) · [All 1,024 launches](../bench/cli-runs.json) · [Reproduce](../evaluation/cli/README.md#searches-without-fixed-text)

A query for five consecutive digits can match `12345` or `90210`. It has no single string to search for first. The earlier [lgrep](https://github.com/ParkerrDev/metal-lang/blob/09f4fc04bdb99c61d0833a684a567869ccfdf127/utilities/lgrep.kn) checked the expression on every line. It took **306.25 ms** for this query. With the new [findrun operation](tasks.md#byte-search), it took **43.79 ms**.

Metal finished first in **239 of 240** timed pairs against Blood and **240 of 240** against ripgrep. The simultaneous 95% intervals favored Metal on all 24 comparisons per tool across elapsed time, CPU time and peak RSS. The laptop recorded CPU pressure, throttling and memory pressure.

Elapsed medians in milliseconds on 3,725 warm source files. The final column counts measured rounds where Metal finished ahead of bgrep. The high-byte pattern had an unusually large gap, so each query is shown separately.

| Search | Matching lines | Metal | bgrep 0.1.7 | ripgrep 16.0.0 | Previous lgrep | Ahead of Blood |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Five or more digits | 50,893 | 43.79 | 73.56 | 110.55 | 306.25 | 30/30 |
| Uppercase words | 62,410 | 68.66 | 150.44 | 156.25 | 322.87 | 30/30 |
| Deep indentation | 26,128 | 78.79 | 486.74 | 136.35 | 304.22 | 30/30 |
| Three or more high bytes | 1,477 | 32.15 | 2,515.13 | 146.81 | 307.48 | 30/30 |
| Symbol runs | 1,207 | 36.90 | 123.24 | 68.76 | 304.66 | 30/30 |
| Uppercase inside lowercase | 142 | 100.04 | 189.30 | 147.65 | 314.27 | 30/30 |
| Uppercase names ending in digits | 12,395 | 132.05 | 141.88 | 148.51 | 304.23 | 29/30 |
| Trailing punctuation | 69,948 | 93.46 | 229.77 | 154.72 | 312.97 | 30/30 |

**What changed.** A 32-byte bitmap describes a set of bytes. The scanner tests successive groups of 32 bytes on AVX2 or 16 on AArch64 and SIMD WebAssembly. Consecutive groups overlap, so a run can cross a window boundary. Clearing the LF bit prevents a run from spanning two records. A full expression still checks anchors, word boundaries and surrounding characters. Alternation or an optional group can make a run unnecessary. Those cases retain the general matcher.

**Cost.** The same compiler and flags built both versions. The previous executable exactly matched the hash in the earlier regex study. The new executable grew from 38,126 to 39,530 bytes. The new build finished first in 240 of 240 paired trials against the old one and all 16 adjusted timing intervals favored it. All eight peak RSS comparisons with the earlier build were inconclusive.

**Checks and limits.** Python independently selected every line, including the filename and output order, for all four executables. [Five Lean lemmas](../proofs/ByteRun.lean) model the bitmap and skip rules. [11,521 checks per build](../tests/find_skip.mjs) exercise the byte scanner. The complete [search suite](../tests/lgrep.py) passed 306 checks per build. Only Linux x86-64 was timed. AArch64 used emulation. These local patterns extend the [bgrep comparison](https://blood-lang.org/bgrep) with one logical CPU, explicit paths and byte semantics. The [alternatives study](#regular-expression-alternatives) covers paths with different literals. Patterns without a useful filter, Unicode, cold files and full Git filtering remain open.

## Eight regular expression searches

[Compare the searches](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=regex#compare) · [All 48 comparisons](blood-regex.csv) · [Raw trials](../bench/cli-regex.json) · [Reproduce](../evaluation/cli/README.md#byte-regular-expressions)

[Blood’s function search](https://blood-lang.org/bgrep) uses `fn [a-z_]+\(`. Metal’s [lgrep](tasks.md#lgrep) previously rejected `-E`. It now finds the same 49,855 lines as bgrep, ripgrep and Python on this local source tree. The median elapsed time was **43.23 ms** for Metal, **53.30 ms** for Blood and **68.89 ms** for ripgrep.

The eight commands read 3,725 Rust source tree files in path order. All 768 launches matched Python byte for byte. Metal finished first in **235 of 240** timed pairs against Blood and **239 of 240** against ripgrep. All 48 simultaneous 95% intervals favored Metal. The laptop recorded CPU pressure and throttling.

Medians show **Metal / bgrep 0.1.7 / ripgrep 16.0.0**. Each command used one logical CPU. Peak RSS measures resident memory for the process.

| Search | Lines printed | Elapsed ms | CPU ms | Peak KiB |
| --- | ---: | ---: | ---: | ---: |
| Function names | 49,855 | 43.23 / 53.30 / 68.89 | 42.02 / 51.07 / 68.45 | 1,044 / 8,072 / 7,812 |
| Public types and traits | 3,743 | 38.41 / 45.92 / 60.15 | 37.85 / 45.27 / 59.78 | 1,026 / 8,530 / 7,806 |
| Derive attributes | 3,090 | 29.97 / 44.08 / 61.25 | 29.64 / 43.44 / 60.82 | 1,044 / 8,332 / 7,824 |
| Result and Option returns | 3,789 | 33.90 / 38.94 / 59.97 | 33.56 / 38.18 / 59.57 | 836 / 8,266 / 7,822 |
| Punctuated doc comments | 52,411 | 77.91 / 517.70 / 92.24 | 76.89 / 511.95 / 91.17 | 1,040 / 8,536 / 7,836 |
| Generic implementations | 5,295 | 30.73 / 48.78 / 59.66 | 30.49 / 47.81 / 58.84 | 1,038 / 8,068 / 7,818 |
| Constant names | 53,683 | 41.76 / 52.78 / 70.43 | 40.32 / 50.18 / 69.61 | 832 / 8,316 / 7,812 |
| Unsafe functions | 12,242 | 37.89 / 42.23 / 60.91 | 37.62 / 40.90 / 60.09 | 1,042 / 8,072 / 7,812 |

**Where time went.** A required literal lets [lgrep](../utilities/lgrep.kn) skip entire blocks of unrelated lines. After a failed match with no active alternatives, the matcher can jump to the next required prefix. Other expressions use a bounded Thompson machine with cached transitions. [Four Lean theorems](../proofs/RegexSearch.lean) cover the literal filter and reuse of correct cache entries under stated assumptions. The [tests](../tests/lgrep.py) cover 266 cases per build on native x86-64 and emulated AArch64, including cache exhaustion.

**Scope.** We used a warm Linux x86-64 source tree with 73,000,241 bytes and 2,118,903 LF records. All three tools received the same explicit paths, byte semantics and full filename-prefixed output. This isolates search from directory traversal. The [separate run study](#searches-without-fixed-text) covers eight expressions without literal filters. Unicode, global Git rules and cold storage remain open. The published Blood command inspired the first query. These measurements use our own machine and input.

## Ranking with local totals

[Compare with Blood](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=settled#compare) · [80 comparisons](blood-settled.csv) · [Raw rounds](../bench/cli-settled.json) · [Reproduce](../evaluation/cli/README.md#ranked-reports-with-local-totals)

Metal finished first in **666 of 720** timed pairs against Blood. The adjusted intervals favored Metal in all 44 comparisons with Blood on these reports. That covers elapsed time, CPU time and largest-process memory on twelve commands, plus two measures of whole-group memory on the four longest reports.

**The question.** In the [earlier study](#ranked-json-reports), elapsed time for the top 64 source entries by allocated size was inconclusive. We kept all twelve commands and all three trees. This time the median for that command was **5.223 ms for Metal and 6.069 ms for Blood**. Metal finished first in 50 of 60 rounds. The adjusted interval for the paired elapsed ratio was 0.815 to 0.967. The earlier Metal build also took 5.237 ms at the median in this run. The new build’s interval against that build was 0.891 to 1.098. The result against Blood is clear in this replay, but the effect of this specific change on that command remains uncertain.

### When a worker can finish a directory

A worker used to send every directory record back to the parent. Most of those totals were final already. A file with several names can still change which directory gets its bytes. For each such file, the worker marks the directory containing its first name in byte order. The winning name across all workers must be a local winner somewhere. Walking toward the root marks every ancestor that could still receive those bytes.

The worker can now finish every unmarked directory. It sends the largest of them, the accumulated totals at the roots of its assigned branches and the unresolved paths. The parent compares the remaining hard-link names, credits each identity once and finishes the marked directories. When a worker has at most twice the requested result count in new directories, it sends the original records to avoid ranking the same small list twice.

On the linked tree, the two-worker apparent-size report transferred **933,668 bytes**, down from **7,042,314**. The source tree’s top 64 on-disk entries needed **20,938 bytes**, down from **83,962**. The transfers were unchanged on three other parallel queries. These are byte counts between workers and parent from separate instrumented builds. They exclude the final JSON. The executable grew from 49,214 to 51,622 bytes. Blood bdu measured 1,596,640 bytes.

The [model of early completion](../proofs/EarlyTotals.lean) checks that marking reaches ancestors and that deferring the possible hard-link charges preserves the totals. It also proves that compact IDs preserve order and totals when the receiver reconstructs the same edges and starting charges. The proof assumes correct owner information, directory order, parent edges and input amounts. The [executable tests](../tests/ldu.py) also exercise the transfer format, cross-worker ties, folded directory counts, global limits and the cutoff in both directions. Linux x86-64 and emulated AArch64 each passed the 72 new comparisons. Both targets produced the same rankings with all 4,096 slots in each list filled.

### Time, process memory and bytes transferred

The first three measurement columns give medians in the order **Metal / Blood / previous Metal**. RSS is the peak for the largest process in KiB. The final column compares bytes sent by the two Metal builds, current first. Serial walks have no worker transfer. Size means apparent bytes and disk means allocated bytes.

| Report | Elapsed (ms) | CPU (ms) | RSS (KiB) | Transfer (bytes) |
| --- | ---: | ---: | ---: | ---: |
| Source · top 20 by size, defaults | 4.865 / 5.781 / 5.160 | 8.748 / 10.302 / 8.684 | 552.0 / 3,532.0 / 752.0 | 7,098 / 77,018 |
| Source · top 20 by size, 1 CPU | 7.971 / 9.477 / 8.030 | 7.743 / 9.117 / 7.879 | 756.0 / 3,576.0 / 556.0 | Serial |
| Source · top 64 on disk, 2 CPUs | 5.223 / 6.069 / 5.237 | 9.297 / 10.684 / 9.203 | 552.0 / 3,566.0 / 548.0 | 20,938 / 83,962 |
| Source · top 256 by size, 2 CPUs | 5.950 / 7.974 / 5.862 | 9.812 / 13.281 / 9.916 | 756.0 / 3,832.0 / 546.0 | 115,672 / 115,672 |
| Source · top 12 to depth 2, 1 CPU | 7.829 / 9.045 / 8.012 | 7.711 / 8.911 / 7.826 | 554.0 / 3,560.0 / 656.0 | Serial |
| Mixed · top 20 by size, 2 CPUs | 2.623 / 3.747 / 2.694 | 4.408 / 5.822 / 4.585 | 652.0 / 3,498.0 / 652.0 | 13,379 / 13,379 |
| Mixed · top 16 on disk, 1 CPU | 3.788 / 4.872 / 3.917 | 3.623 / 4.716 / 3.817 | 556.0 / 3,810.0 / 552.0 | Serial |
| Mixed · top 100 counting links, 2 CPUs | 2.704 / 3.894 / 2.703 | 4.444 / 6.306 / 4.365 | 552.0 / 3,546.0 / 756.0 | 12,924 / 12,924 |
| Linked · top 20 by size, 2 CPUs | 369.002 / 469.284 / 393.120 | 709.808 / 828.662 / 720.190 | 4,320.0 / 63,506.0 / 14,640.0 | 933,668 / 7,042,314 |
| Linked · top 20 on disk, 2 CPUs | 366.707 / 473.856 / 392.676 | 711.633 / 820.761 / 720.678 | 4,320.0 / 63,592.0 / 14,640.0 | 933,662 / 7,042,308 |
| Linked · top 32 to depth 2, 2 CPUs | 383.303 / 468.440 / 405.419 | 710.877 / 822.414 / 722.234 | 4,320.0 / 55,540.0 / 14,640.0 | 932,836 / 7,039,994 |
| Linked · top 20 by size, 1 CPU | 680.907 / 770.623 / 682.060 | 677.053 / 768.130 / 680.214 | 7,920.0 / 51,352.0 / 7,920.0 | Serial |

Against the earlier Metal build, **seven of 36** adjusted comparisons favored the new version. On the three parallel reports over the linked tree, median peak RSS for the largest process fell from **14,640 to 4,320 KiB** and CPU time decreased. The top 20 by allocated size also showed an elapsed improvement, from 392.676 to 366.707 ms. The remaining 29 intervals included a tie. The new build had slightly higher elapsed medians for the top 256 source entries and the mixed tree counting each name.

### Memory for the entire process group

Separate runs measured only the current Metal build and Blood. These are median sampled peaks in KiB, Metal first. Summed RSS counts shared pages in each process. PSS divides them proportionally. Sampling can miss a short peak. Only the four reports on the linked tree ran long enough to sample the full group reliably.

| Report | Summed RSS | PSS |
| --- | ---: | ---: |
| Linked · top 20 by size, 2 CPUs | 8,368.0 / 59,052.0 | 8,249.5 / 57,019.0 |
| Linked · top 20 on disk, 2 CPUs | 8,712.0 / 58,074.0 | 8,600.5 / 56,069.0 |
| Linked · top 32 to depth 2, 2 CPUs | 8,332.0 / 59,232.0 | 8,216.0 / 57,253.0 |
| Linked · top 20 by size, 1 CPU | 7,976.0 / 51,522.0 | 7,976.0 / 49,677.0 |

### How to read this replay

The [runner](../evaluation/cli/settled.py) built both Metal sources with the same compiler. The earlier executable matched the hash from the first study. The same Blood binary ran the same arguments against read-only inputs. The independent checker verified the sizes and membership of all three lists plus their summary fields. Equal-size entries at the cutoff can differ between languages. The untimed probes additionally required both Metal builds to return identical reports after removing the counter field.

Timing used two warmups and 60 measured rounds, up from 30 in the first study. Memory used two warmups and 30 measured rounds. Each phase shuffled the order of commands and programs within rounds. The 95% intervals use geometric means of paired ratios with 10,000 bootstrap draws and a Bonferroni adjustment over 72 timing and largest-process comparisons, separately over eight whole-group comparisons. The analysis assumes independent rounds. The shared Linux x86-64 laptop recorded CPU pressure and an increase in the throttle counter.

These inputs informed development. A pilot with one CPU assigned to each child gave mixed timings and longer worst cases. Copying path bytes eight at a time also had mixed effects. Neither experiment is in the measured builds. More rounds on a shared laptop still leave cold caches, other filesystems, unseen workloads and other hardware open.

## Ranked JSON reports

[Compare the 12 reports](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=ranked#compare) · [44 comparisons](blood-ranked.csv) · [1,024 launches](../bench/cli-ranked.json) · [Reproduce](../evaluation/cli/README.md#ranked-json-reports-against-bdu)

Metal had the lower median elapsed time in 12 of 12 ranked JSON reports against Blood and finished first in 338 of 360 measured pairs. The original source tree report took 5.04 ms against 5.81 ms at the median. Ranking the 20 largest entries by apparent size on the linked tree with two workers took 374.10 ms against 474.59 ms. Both tools matched the independent walk on all 1,024 launches, including warmups and memory runs.

The [earlier disk test](#follow-up-on-disk-usage) asked Metal for one total while Blood also ranked files and directories. Here both programs produced the complete JSON report. The first pair ran `--json -a tree` on the same 3,725 source files and 969 directories with automatic worker selection and two logical CPUs available. All remaining pairs set the same worker count and CPU limit for both tools. The mixed tree includes a sparse file, symlinks and hard links. The largest tree has 395,600 entries below the root and 298,000 visits to hard-linked files.

### What counts as a match

The [independent walk](../evaluation/cli/ranked_inputs.py) calculates the two byte totals, file and directory counts, depth, descendant counts and each entry’s share of the total. It checks every returned path and field and compares the complete sequence of sizes in each of three lists. Two files tied for the last place can give different correct paths. The check rejects a repeated path within a list. It requires a nonnegative integer for the scan time reported by each tool. The external timer includes writing JSON, and validation runs outside the timer.

[Metal’s implementation](tasks.md#ranked-json-reports) retains up to the requested number of ordinary files per worker, resolves linked names in the parent and ranks directories once their totals are complete. Merging the ordered file and directory lists gives the combined ranking. [Fifteen Lean theorems](../proofs/Ranked.lean) cover the ranking model, name storage and steps in percentage rounding. The heap implementation, runtime and filesystem remain outside the proof. [Separate tests](../tests/ldu.py) checked each ranking against a second walk across worker counts on Linux x86-64 and emulated AArch64.

### Time to return all three lists

Each pair shows Metal first and Blood second. The row count is the length of the combined list. Size means apparent bytes. Disk means allocated bytes. Times are medians in milliseconds. RSS is the median peak in KiB of the largest individual process. The final column counts pairs where Metal finished first.

| Report | Rows | Elapsed | CPU | RSS | First of 30 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Source · top 20 by size, defaults | 20 | 5.043 / 5.809 | 9.248 / 10.354 | 546.0 / 3,440.0 | 25 |
| Source · top 20 by size, 1 CPU | 20 | 8.267 / 9.382 | 8.064 / 9.162 | 756.0 / 3,592.0 | 29 |
| Source · top 64 on disk, 2 CPUs | 64 | 5.299 / 6.162 | 9.448 / 10.855 | 544.0 / 3,474.0 | 24 |
| Source · top 256 by size, 2 CPUs | 256 | 5.946 / 8.166 | 10.156 / 13.652 | 756.0 / 3,732.0 | 28 |
| Source · top 12 to depth 2, 1 CPU | 12 | 8.214 / 9.367 | 8.087 / 9.169 | 552.0 / 3,544.0 | 29 |
| Mixed · top 20 by size, 2 CPUs | 20 | 2.806 / 3.753 | 4.624 / 5.909 | 652.0 / 3,564.0 | 29 |
| Mixed · top 16 on disk, 1 CPU | 16 | 4.077 / 5.019 | 3.963 / 4.879 | 764.0 / 3,818.0 | 29 |
| Mixed · top 100 counting links, 2 CPUs | 100 | 2.789 / 3.951 | 4.638 / 6.390 | 758.0 / 3,448.0 | 28 |
| Linked · top 20 by size, 2 CPUs | 20 | 374.101 / 474.591 | 721.436 / 825.644 | 14,640.0 / 63,478.0 | 28 |
| Linked · top 20 on disk, 2 CPUs | 20 | 371.619 / 466.081 | 721.812 / 831.801 | 14,640.0 / 63,510.0 | 30 |
| Linked · top 32 to depth 2, 2 CPUs | 32 | 377.016 / 474.394 | 725.483 / 825.626 | 14,640.0 / 55,626.0 | 29 |
| Linked · top 20 by size, 1 CPU | 20 | 687.550 / 775.558 | 685.526 / 773.525 | 7,920.0 / 51,402.0 | 30 |

### Memory while ranking the linked tree

Only the four long reports allowed reliable sampling of the whole group. The serial builds use one process each. At two workers, Metal uses a parent and two children while Blood uses threads. These figures are medians of sampled peaks in KiB. Summed RSS counts shared pages in each process. PSS divides them among processes. Sampling can miss a short peak, and the separate timing runs can have different peaks.

| Report | Summed RSS | PSS |
| --- | ---: | ---: |
| Linked · top 20 by size, 2 CPUs | 14,854.0 / 58,010.0 | 14,854.0 / 55,985.0 |
| Linked · top 20 on disk, 2 CPUs | 14,832.0 / 63,688.0 | 14,832.0 / 61,699.0 |
| Linked · top 32 to depth 2, 2 CPUs | 13,798.0 / 58,080.0 | 13,798.0 / 56,057.5 |
| Linked · top 20 by size, 1 CPU | 7,972.0 / 51,492.0 | 7,972.0 / 49,706.5 |

The adjusted intervals favored Metal in 35 of 36 timing and largest-process comparisons and all eight whole-group memory comparisons. Elapsed time for the top 64 source entries by allocated bytes was inconclusive. Metal finished first in 24 pairs, but the adjusted ratio interval of 0.798 to 1.009 includes a tie. The ratios divide Metal by Blood within each pair and take the geometric mean. The 95% bootstrap intervals use 10,000 draws and a Bonferroni adjustment within each family. They assume independent rounds.

The [command and input fingerprints](https://github.com/ParkerrDev/metal-lang/commit/c5dd8df) predate the ranking code. Pilot runs on these trees led to packing short paths and copying unescaped runs of bytes together. Treat these as tuned results on known, warm local inputs. Both phases used two warmups and 30 measured pairs in shuffled order. The shared Linux x86-64 laptop recorded CPU and I/O pressure and an increase in the CPU throttle counter. Cold caches, other filesystems, full option coverage, other hardware and a broader language verdict remain open.

## Parallel directory reports

[Compare two workers](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=branches#compare) · [38 comparisons](blood-branches.csv) · [896 launches](../bench/cli-branches.json) · [Reproduce](../evaluation/cli/README.md#parallel-directory-reports-against-bdu)

Metal printed the sizes of **77,601 directories in 347 ms**. Blood took 509 ms. The median sampled peak across the whole process group, with shared pages counted proportionally, was 12.0 MiB for Metal and 54.8 MiB for Blood. All 640 timing launches and 256 separate memory launches matched an independent Python walk.

Metal finished first in 285 of 300 measured pairs. Adjusted intervals favored Metal on all 30 comparisons of elapsed time, CPU time and largest-process RSS, and on all eight comparisons of sampled group memory. Counting every hard link separately was the closest elapsed result. Metal won 24 of 30 pairs there, with a paired ratio interval of 0.837 to 0.944.

### How the workers combine results

A linked file can appear in two workers' directories. Adding their final totals would count it twice. Instead, each worker returns its ordinary charges and a record for each distinct linked file. The parent merges records by device and inode, selects the least complete path or combines the common ancestors, and only then rolls the charges up the tree. A depth limit changes which rows print. It never prunes this walk.

The parent scans through any chain of single children until the tree branches. It uses the byte sizes of those directories to estimate how to divide work, leaving at least one root for each worker that actually started. A pilot on this source tree showed that splitting by directory count gave one worker most of the files. These are retests on known inputs. Byte size can predict fanout poorly on another filesystem.

The new [ordered output operation](tasks.md#collect-worker-output) writes into a bounded parent buffer. Its 96 MiB limit in ldu is a virtual address reservation. The memory figures below measure resident pages. A worker failure or an oversized result stops the command before it emits any report rows. Workers do not share writable task memory.

[Thirteen additional Lean theorems](../proofs/Capture.lean) check bounded concatenation, split coverage, disjoint ranges and parent order after translating worker IDs. They assume correct input streams and a valid directory tree. The proofs do not verify the native runtime or the filesystem. The [executable checks](../tests/ldu.py) cover partial launches, insufficient capacity, unreadable directories and links shared across branches. Linux x86-64 and emulated AArch64 each passed 325 checks plus ten on the large linked tree and 96 on an uneven tree with 233 directories and 933 aliases. The latter covers every worker count from one through sixteen. The complete 77,601-row output matched byte for byte on both targets at one and two workers.

### Time and largest process

Each pair of figures shows Metal first and Blood second. Times are median milliseconds. RSS is the median peak for the largest individual process, in KiB. The last column counts pairs where Metal finished first.

| Report | Rows | Elapsed | CPU | RSS | First of 30 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Source · bytes to depth 1 | 26 | 4.810 / 6.099 | 8.877 / 10.834 | 756.0 / 3,546.0 | 29 |
| Source · allocated KiB to depth 4 | 557 | 4.967 / 6.129 | 9.142 / 10.800 | 550.0 / 3,542.0 | 28 |
| Source · all 969 directories | 969 | 4.834 / 6.190 | 8.834 / 10.945 | 754.0 / 3,426.0 | 29 |
| Mixed · bytes per directory | 70 | 2.592 / 3.839 | 4.374 / 6.059 | 652.0 / 3,556.0 | 29 |
| Mixed · allocated KiB per directory | 70 | 2.610 / 3.626 | 4.373 / 5.552 | 752.0 / 3,564.0 | 29 |
| Mixed · count every name | 70 | 2.446 / 3.280 | 4.170 / 5.329 | 756.0 / 3,472.0 | 28 |
| Linked · bytes to depth 2 | 2,161 | 346.498 / 482.189 | 665.877 / 848.697 | 12,000.0 / 55,680.0 | 29 |
| Linked · allocated KiB to depth 1 | 81 | 374.113 / 499.967 | 726.643 / 854.564 | 12,000.0 / 55,700.0 | 30 |
| Linked · count every name to depth 2 | 2,161 | 340.296 / 392.435 | 649.663 / 749.373 | 11,040.0 / 16,550.0 | 24 |
| Linked · all 77,601 directories | 77,601 | 346.577 / 509.452 | 672.999 / 868.269 | 12,000.0 / 63,808.0 | 30 |

### Memory across all workers

These figures are median sampled peaks in KiB. Summed RSS counts a shared page once per process. Proportional set size (PSS) divides the page across the processes that share it. The two columns can peak at different times.

| Report | Summed RSS | PSS |
| --- | ---: | ---: |
| Linked · bytes to depth 2 | 10,764.0 / 61,496.0 | 10,764.0 / 59,465.0 |
| Linked · allocated KiB to depth 1 | 10,220.0 / 58,896.0 | 10,220.0 / 56,879.0 |
| Linked · count every name to depth 2 | 9,806.0 / 16,594.0 | 9,806.0 / 14,559.0 |
| Linked · all 77,601 directories | 12,308.0 / 58,152.0 | 12,308.0 / 56,105.0 |

The two-worker version trades some memory and CPU work for lower elapsed time. In the [earlier one-worker study](#directory-reports), the same full report took 632 ms, used 628 ms of CPU and peaked at 6,720 KiB in one process. The two-worker run used 673 ms of CPU and peaked at 12,000 KiB in the largest process. The studies ran at different times with different Metal builds, so the difference cannot be attributed solely to worker count. The measured ldu binary grew from 22,894 to 28,474 bytes. The bdu binary was 1,596,640 bytes and includes additional features.

### What the measurements cover

Both tools requested two workers with `-j 2` and shared the same two logical CPUs on one Linux x86-64 laptop. The [one-worker study](#directory-reports) used the same trees, expected rows and bdu release. Each phase used two warmups and 30 measured pairs per command in shuffled order. Startup and output count toward elapsed time. CPU time sums user and system time. The checker sorted complete rows outside timing to allow different sibling orders. Independent snapshots checked the inputs before and after the run.

The [memory sampler](../evaluation/cli/group_memory.py) ran separately before timing. It sampled the parent and both workers for Metal and the single multithreaded Blood process. It required at least ten observations of the full group on each launch. Short peaks can fall between samples. The six short reports have no group memory result.

Each comparison uses the geometric mean of paired Metal to Blood ratios and 10,000 paired bootstrap draws. The simultaneous 95% intervals use separate adjustments for 30 elapsed, CPU and largest-process measurements and eight group memory measurements. The laptop recorded CPU and I/O pressure and increased CPU throttle counters. These warm runs leave cold storage, native Arm performance, other filesystems and independent evaluation open.

## Directory reports

[Interactive results](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=subtrees#compare) · [30 adjusted comparisons](blood-subtrees.csv) · [All 640 launches](../bench/cli-subtrees.json) · [Reproduce](../evaluation/cli/README.md#directory-reports-against-bdu)

Metal finished first in **294 of 300 measured pairs**. All 30 simultaneous 95% intervals favored Metal on elapsed time, CPU time and peak resident memory. For the full report of 77,601 directories, median elapsed time was 632.099 ms for Metal and 820.363 ms for Blood. All 640 launches matched the independent walk.

### Which directory owns a hard link?

Two programs can agree on the root and disagree on every child. [Blood’s bdu documentation](https://blood-lang.org/bdu) describes assigning a shared file to the lowest common ancestor of its names. In the tested Linux x86-64 release, the directory rows from `bdu 0.1.1 -j 1` agreed with choosing the bytewise least complete path. This observation applies to the reports below. It does not establish how the other views or platforms handle links.

For example, our mixed tree has two names for the same 57-byte file, `a/f` and `a-sibling/g`. The hyphen in the second path sorts before the slash in the first. Both programs assigned the 57 bytes to `a-sibling`. The order in which directories were created would give a different answer. With `ldu --lca` the bytes go directly to the root. With `-l`, each name contributes the full 57 bytes. The main comparison uses matching flags and excludes the extra `--lca` mode.

The [implementation](https://github.com/ParkerrDev/metal-lang/blob/2c5e1a17c0dc38378ab7f38fd424d84c51e36ba3/utilities/ldu.pig) numbers parents before children. It defers the charge for each linked file until the winning name is known, then adds child totals to parents in reverse order. The depth limit affects only the final output. Each directory rounds its own completed total once.

### One CPU on three trees

Each pair of numbers gives Metal and Blood medians in that order. The final column counts rounds in which Metal finished first, out of 30. Byte reports use apparent file and symlink sizes. Allocated KiB reports use 512-byte block counts including directories.

| Report | Output rows | Elapsed ms | CPU ms | Peak RSS KiB | First |
| --- | ---: | ---: | ---: | ---: | ---: |
| Source · bytes to depth 1 | 26 | 8.267 / 9.767 | 8.066 / 9.627 | 764.0 / 3,572.0 | 29 |
| Source · allocated KiB to depth 4 | 557 | 8.606 / 10.091 | 8.395 / 9.910 | 554.0 / 3,518.0 | 28 |
| Source · all 969 directories | 969 | 8.168 / 10.000 | 7.934 / 9.799 | 758.0 / 3,460.0 | 30 |
| Mixed · bytes per directory | 70 | 3.893 / 5.543 | 3.795 / 5.409 | 656.0 / 3,834.0 | 30 |
| Mixed · allocated KiB per directory | 70 | 4.074 / 5.140 | 3.939 / 5.024 | 552.0 / 3,812.0 | 28 |
| Mixed · count every name | 70 | 3.831 / 4.984 | 3.736 / 4.806 | 548.0 / 3,574.0 | 29 |
| Linked · bytes to depth 2 | 2,161 | 632.003 / 811.583 | 629.963 / 808.041 | 6,480.0 / 51,380.0 | 30 |
| Linked · allocated KiB to depth 1 | 81 | 695.419 / 812.387 | 692.628 / 809.758 | 6,480.0 / 51,378.0 | 30 |
| Linked · count every name to depth 2 | 2,161 | 615.730 / 704.799 | 613.527 / 701.150 | 6,000.0 / 14,060.0 | 30 |
| Linked · all 77,601 directories | 77,601 | 632.099 / 820.363 | 628.442 / 816.716 | 6,720.0 / 51,374.0 | 30 |

The [registered inputs and expected outputs](https://github.com/ParkerrDev/metal-lang/commit/d7d75b3d1f8fd0a86114022b1ad2c91f7b892574) cover a source tree with 4,694 entries including the root, a mixed tree with 2,116 aliases, 128 symlinks and a sparse file, and 80 linked copies with 395,600 entries below the root. The largest tree contains 298,000 hard-link visits to 3,725 distinct files. The independent Python walk credits each selected filename to every containing directory. The checker sorts complete output rows outside timing and checks their count and digest. The tools may enumerate siblings in different orders.

One worker ran per process, on the same logical CPU. The timer includes startup and output. Each report used two warmups and 30 measured pairs in randomized order. Paired bootstrap ratios use 10,000 draws with two-sided Bonferroni adjustment across all 30 comparisons. The measured binaries are 22,894 bytes for Metal and 1,596,640 for Blood. The latter also supports interactive and other modes beyond this comparison.

The closest upper bound was 0.930 for elapsed time on the source tree at depth four. These warm runs used one shared Linux x86-64 laptop with CPU and I/O pressure and increased throttle counters. See the [two-worker follow-up](#parallel-directory-reports) for the same reports with more than one worker.

[Eleven Lean theorems](../proofs/DirectorySizes.lean) cover the subtree sum and prove that both the least path rank and the lowest common ancestor are independent of encounter order. They assume correct paths, identities and parent relationships. Each target passed [157 checks and four large summary checks](../tests/ldu.py). Four reduced-capacity builds per target also rejected exhausted tables or path buffers before printing a row. Arm ran under emulation. See the [command limits](tasks.md#directory-totals) for memory bounds, path encoding and aggregation rules.

## Disk usage on 395,600 entries

[Compare elapsed time](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=scale#compare) · [See all workers’ memory](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=scale&measure=pss#compare) · [Intervals](blood-scale.csv) · [Raw trials](../bench/cli-scale.json) · [Reproduce](../evaluation/cli/README.md#whole-group-memory-on-a-large-tree)

Metal finished first in **120 of 120** measured pairs against [Blood bdu 0.1.1](https://blood-lang.org/bdu). Both programs matched GNU du and an independent Python walk on every launch of the completed study. All 12 timer intervals and eight separate memory intervals favored Metal. Each family uses simultaneous 95% intervals.

The tree contains 314,000 regular file names, 4,000 symlinks and 77,600 directories below the root. The walk found 298,000 names for just 3,725 linked files. Both tools reported **96,440 KiB allocated** and **73,055,441 apparent bytes**. This local tree stresses hard links. Blood’s Linux benchmark uses a different tree with 373,787 files, 30,580 directories and eight cores. Its published timings are separate.

Medians show **Metal / Blood**. The memory columns include the parent and every worker. Summed RSS counts shared pages in each process. [Proportional set size (PSS)](https://docs.kernel.org/filesystems/proc.html) divides those pages among the processes using them.

| Command | Elapsed ms | CPU ms | Summed RSS KiB | PSS KiB | First of 30 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Allocated KiB, 1 CPU | 601.95 / 756.74 | 598.89 / 753.72 | 1,180.0 / 51,520.0 | 1,162.0 / 49,720.0 | 30 |
| Allocated KiB, 2 CPUs | 340.76 / 467.20 | 623.68 / 817.50 | 2,428.0 / 63,610.0 | 1,262.0 / 61,632.5 | 30 |
| Apparent bytes, 1 CPU | 582.24 / 750.87 | 579.30 / 748.50 | 1,184.0 / 51,490.0 | 1,164.0 / 49,674.0 | 30 |
| Apparent bytes, 2 CPUs | 308.51 / 464.52 | 606.13 / 816.62 | 2,424.0 / 63,900.0 | 1,262.0 / 61,920.5 | 30 |

**What failed.** On the first large walk, the [earlier ldu](https://github.com/ParkerrDev/metal-lang/blob/2fae236d14819897abf9efc9dfc8d951dc3e58df/utilities/ldu.pig) exhausted a 6 MiB buffer that held up to 262,144 linked visits before it started a worker. Both single-worker modes exited with status 2 and no total. The archive records those separate controls under `previous_limit`. [The new walk](tasks.md#measure-a-directory) checks identities during traversal. If a parallel walk sees hard links before it splits, a worker revisits just that directory to count them. The 262,144 reservation limit on new identities still applies. A [Lean theorem](../proofs/ClaimPair.lean) proves that changing the order or multiplicity of visits preserves the total for stable weights and successful ordered publication. Filesystem behavior and the machine implementation of publication remain assumptions.

**How memory was measured.** The [sampler](../evaluation/cli/group_memory.py) ran 256 separate launches before the 256 timer launches. Each phase included two warmups and 30 measured blocks. It collected 45,254 stable process lists and skipped 418 incomplete scans, with at least 85 full-group scans per launch. The sums come from successive reads of Linux smaps_rollup. Brief peaks can fall between samples. The timer also records the [largest individual process high-water mark](https://man7.org/linux/man-pages/man2/getrusage.2.html) in the CSV.

**Run history.** Two attempts stopped before the final input check. The first finished the timing phase, then stopped on an executable path mismatch. The second observed the Python launch image during the transition to bdu. The archive preserves their complete blocks under `incomplete_attempts`. Neither attempt contributes scores. In the full run, the sampler waited for the pinned executable identity before collecting memory and rejected any different executable after that point. It skipped 2 observations of the launch image. This warm-cache study ran on one shared x86-64 Linux laptop with CPU pressure, CPU throttling and I/O pressure. It covers one summary per invocation. Directory rankings, other filesystems and cold storage remain open.

## Disk summaries against bdu

[Compare the 12 commands](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=space#compare) · [Medians and intervals](blood-space.csv) · [All 768 launches](../bench/cli-space.json) · [Reproduce](../evaluation/cli/README.md#disk-summaries-against-bdu)

Metal finished first in **353 of 360** measured pairs against [Blood bdu 0.1.1](https://blood-lang.org/bdu). On the mixed tree, the two-CPU apparent size check took **2.19 ms** for Metal and **3.74 ms** for Blood. All 36 simultaneous 95% intervals favored Metal on these two local trees. The test covers a single directory total. Blood also supports per-directory reporting and other output formats.

Every launch matched both an independent Python walk and GNU du. The source tree has 3,725 regular files and 969 directories. It uses 80,440 KiB on disk and contains 73,000,241 apparent bytes. The mixed tree has 2,112 extra hard links, 128 symlinks and a 32 GiB sparse file. It uses 1,024 KiB on disk here and contains 34,374,128,657 apparent bytes. Both trees fit on one device. The `-x` rows measure the cost of checking that boundary. A separate test mounts another filesystem under the root and checks that `-x` skips it.

Cells give median **Metal / Blood** values. The last column counts how often Metal finished first.

| Workload | Elapsed ms | CPU ms | Peak RSS KiB | First of 30 |
| --- | ---: | ---: | ---: | ---: |
| Source, allocated KiB, 1 CPU | 8.04 / 9.29 | 7.89 / 9.15 | 760 / 3,586 | 29 |
| Source, allocated KiB, 2 CPUs | 4.65 / 5.81 | 8.73 / 10.34 | 548 / 3,456 | 30 |
| Source, apparent bytes, 1 CPU | 7.84 / 9.42 | 7.64 / 9.25 | 756 / 3,558 | 30 |
| Source, apparent bytes, 2 CPUs | 4.55 / 5.93 | 8.26 / 10.52 | 758 / 3,446 | 29 |
| Source, allocated KiB with -x, 1 CPU | 7.94 / 9.22 | 7.81 / 9.06 | 552 / 3,564 | 30 |
| Source, allocated KiB with -x, 2 CPUs | 4.57 / 5.88 | 8.60 / 10.52 | 552 / 3,438 | 30 |
| Mixed, allocated KiB, 1 CPU | 3.91 / 4.62 | 3.80 / 4.51 | 760 / 3,802 | 29 |
| Mixed, allocated KiB, 2 CPUs | 2.37 / 3.34 | 3.99 / 5.01 | 548 / 3,808 | 27 |
| Mixed, apparent bytes, 1 CPU | 3.76 / 5.12 | 3.64 / 4.99 | 556 / 3,820 | 30 |
| Mixed, apparent bytes, 2 CPUs | 2.19 / 3.74 | 3.59 / 5.84 | 758 / 3,752 | 30 |
| Mixed, allocated KiB with -x, 1 CPU | 3.55 / 4.57 | 3.45 / 4.44 | 548 / 3,808 | 30 |
| Mixed, allocated KiB with -x, 2 CPUs | 2.27 / 3.39 | 3.86 / 4.91 | 542 / 3,714 | 29 |

**How it works.** [ldu](tasks.md#measure-a-directory) requests block counts and file identities relative to the open directory. It totals ordinary files immediately. Only entries with multiple links need a shared lookup. Workers compare the complete device and inode pair before adding a contribution. This avoids a table entry for each ordinary file. It works for one total because the directory that wins a shared file makes no difference to the sum. Per-directory totals would require a rule for assigning that file. [The Lean model](../proofs/ClaimPair.lean) covers arithmetic, memory layout and unique winners in an ordered model. Correct atomic publication remains an assumption.

**Scope.** One shared x86-64 Linux laptop ran two warmups and 30 shuffled rounds with matching CPU affinity and worker limits. The host recorded CPU pressure and throttling. Peak RSS reports the largest process high-water mark. This earlier study did not sample the memory of all live workers. Input caches were warm. These trees are much smaller than Blood’s published Linux workload. The 14,272-byte ldu executable supports a narrower command set than the 1,596,640-byte bdu executable. These timings exclude compilation and do not establish language-wide performance.

## Eighteen bawk categories

[Interactive comparison](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=awk#compare) · [Medians and intervals](blood-awk.csv) · [All 1,152 launches](../bench/cli-awk.json) · [Reproduce](../evaluation/cli/README.md#eighteen-bawk-categories)

Metal had lower median elapsed time, CPU time and peak resident memory on all 18 local workloads against [Blood bawk 0.1.1](https://blood-lang.org/bawk). All 54 simultaneous 95% intervals favored Metal. Metal finished first in 533 of 540 measured pairs. Blood finished first four times on literal replacement and once each on projection, decimal filtering and the sum loop.

**Scope.** We mapped the 18 published labels to [programs and fixtures](../evaluation/cli/awk.py) that anyone can regenerate. Blood’s original inputs and complete benchmark scripts were unavailable. Seven rows repeat earlier field operations on the same table. Sixteen commands use one 35,348-byte [lfields executable](fields.md) on generated inputs around 57 MiB. The last two use separately compiled Metal programs. The 1,596,336-byte bawk executable accepts general AWK source. Metal handles a narrower range of operations. Timings include parsing the AWK command and exclude native compilation. They do not compare compiler speed.

Each cell gives **Metal / Blood** medians. The last column counts how often Metal finished first in 30 rounds.

| Workload | Elapsed ms | CPU ms | Peak RSS KiB | First of 30 |
| --- | ---: | ---: | ---: | ---: |
| Sum a column | 26.15 / 47.84 | 25.88 / 47.52 | 764 / 3,318 | 30 |
| Print the first field | 30.93 / 45.36 | 29.01 / 44.99 | 556 / 3,402 | 30 |
| Count by key | 32.52 / 54.31 | 32.28 / 54.01 | 756 / 3,808 | 30 |
| Match a status pattern | 34.29 / 182.40 | 31.94 / 181.27 | 552 / 3,598 | 30 |
| Find a literal status | 22.04 / 41.46 | 19.91 / 41.12 | 548 / 3,392 | 30 |
| Reorder three fields | 94.46 / 117.95 | 89.59 / 117.53 | 756 / 3,370 | 29 |
| Align two fields | 123.48 / 551.59 | 118.08 / 549.71 | 658 / 3,448 | 30 |
| Count words | 132.94 / 223.05 | 132.48 / 222.40 | 764 / 4,020 | 30 |
| Replace all matches | 40.03 / 49.80 | 33.61 / 48.71 | 656 / 3,384 | 26 |
| Filter and sum CSV | 36.04 / 48.37 | 35.80 / 48.08 | 758 / 3,356 | 30 |
| Sum two columns | 36.65 / 45.32 | 36.33 / 45.05 | 656 / 3,404 | 30 |
| Filter two decimals | 70.71 / 84.06 | 66.83 / 82.80 | 556 / 3,398 | 29 |
| Select columns 1, 2 and 8 | 38.93 / 71.03 | 36.78 / 70.56 | 756 / 3,378 | 30 |
| Average by key | 44.81 / 59.08 | 44.52 / 58.78 | 552 / 3,514 | 30 |
| Sum weighted maxima | 64.87 / 97.76 | 64.60 / 97.40 | 656 / 3,582 | 30 |
| Summarize two columns | 82.37 / 348.96 | 81.75 / 348.10 | 554 / 3,624 | 30 |
| Sum ten million terms | 0.16 / 0.58 | 0.11 / 0.52 | 756 / 3,168 | 29 |
| Plot the Mandelbrot set | 54.74 / 167.56 | 54.45 / 167.06 | 762 / 3,604 | 30 |

**What changed.** When two fields are needed in column order, lfields skips intervening separators and keeps the two spans. For a contiguous prefix and one later field it copies two slices. The filter compares exact decimal billionths. The statistics command updates the mean and variance in one pass. The [sum loop](../examples/progression.mlang) uses a [checked formula](tasks.md#checked-sums-of-arithmetic-progressions) when its bounds and accumulator allow it. [Six proofs](../proofs/Progression.lean) cover the arithmetic model. The [plot](../examples/mandelbrot.mlang) evaluates a 600 by 300 grid using binary64.

**Uncertainty.** One shared Linux x86-64 laptop ran each command on the same logical CPU, with two warmups and 30 shuffled rounds. Every output matched GNU awk 5.4.1 after sorting only unordered results. The closest upper bound was 0.955 for elapsed time on replacement, with a paired ratio of 0.827. The intervals use 10,000 paired bootstrap draws and a Bonferroni adjustment across all 54 comparisons. The host recorded CPU, I/O and memory pressure and throttling. Repeat on independent hardware and unseen datasets before generalizing.

## Multiple JSON keys

[Compare the results](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=compound#compare) · [54 comparisons](blood-compound.csv) · [864 launches](../bench/cli-compound.json) · [Reproduce](../evaluation/cli/README.md#multiple-json-keys)

**Grouping 150,000 requests by status and HTTP method took 169.04 ms in Metal, 706.95 ms in Blood and 1689.07 ms in jq at the median.** The programs returned the same 35 groups. Requests with equal keys stayed in their original order.

```sh
ljson group status method
bjq -c -s 'group_by([.status,.method])'
jq -c -s 'group_by(.status,.method)'
```

Metal finished before Blood in **270 of 270** measured pairs and before jq in **270 of 270**. The table counts elapsed time, CPU time and peak resident memory for each query. The 95% intervals adjust for all 54 comparisons together.

| Other tool | Lower Metal median | Favors Metal | Inconclusive | Favors other tool |
| --- | ---: | ---: | ---: | ---: |
| Blood bjq 0.1.1 | 27/27 | 27 | 0 | 0 |
| jq 1.8.2 | 27/27 | 27 | 0 | 0 |

The first three measurements are median elapsed times in milliseconds. The last column gives median peak RSS in KiB for Metal, Blood and jq in that order.

| Query | Output elements | Metal | Blood | jq | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| Group by status and method | 35 | 169.04 | 706.95 | 1689.07 | 37,200 / 256,944 / 256,018 |
| Count each method and status | 35 | 110.40 | 1335.24 | 1257.73 | 36,960 / 959,162 / 256,072 |
| First request by user name and status | 24,665 | 129.17 | 560.94 | 1149.71 | 37,680 / 249,746 / 256,056 |
| Order by zone and temperature | 65,536 | 18.36 | 162.40 | 347.21 | 7,680 / 59,230 / 58,668 |
| Count each temperature and zone | 59,203 | 19.82 | 496.82 | 512.47 | 7,680 / 336,090 / 94,254 |
| Group mixed triples | 489 | 7.27 | 18.68 | 49.48 | 1,680 / 14,720 / 12,686 |
| Order by rank, flag and key | 8,193 | 7.01 | 18.76 | 50.81 | 1,680 / 14,520 / 12,636 |
| First row per flag, key and rank | 489 | 6.05 | 16.83 | 45.06 | 1,440 / 13,754 / 12,628 |
| Count mixed triples | 489 | 5.65 | 40.58 | 42.71 | 1,440 / 41,140 / 12,636 |

**What changed.** The [utility](https://github.com/ParkerrDev/metal-lang/blob/d9ff6b2d5648838522c9fc3beac0727a62dbdea9/utilities/ljson.kn) reads all requested paths in one pass and sorts row numbers. With narrow integer ranges it sorts the last column first, keeping the order on ties as it works back to the first column. Otherwise it merges sorted runs by the first field that differs. It reuses a record buffer for key types and decoded string lengths. The optimized x86-64 executable grew from 56,679 to 59,375 bytes.

**Correctness.** Python checked each output byte, including the final newline, against an independent stable sort. The [model](../proofs/JsonGroups.lean) covers tie handling, column precedence and storage bounds given valid ranks and spans. The [tests](../tests/ljson.py) passed 398 cases on each of four builds, default and optimized for x86-64 and emulated AArch64. All four reproduced the nine original single-key outputs. The model leaves the parser, compiler and emitted instructions outside the proof.

**Scope.** The generated inputs contain 150,000 requests, 65,536 sensor readings and 8,193 records with mixed keys. The last file mixes absent and null fields, booleans, integers, escaped bytes and Unicode. A pilot tested both key spellings for each peer. We kept the faster spelling overall for each before collecting these trials. The commands ran in shuffled order on one logical CPU of a shared Linux x86-64 laptop with warm files. The observer recorded CPU pressure, an increase in the CPU throttle counter and I/O pressure. These results cover two or three scalar paths and a [bounded batch](jsonlines.md#grouping-and-ordering). They leave arbitrary jq programs, cold input, other platforms and a compiler comparison open.

## JSON field updates

[Compare the results](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=updates#compare) · [54 comparisons](blood-updates.csv) · [864 launches](../bench/cli-updates.json) · [Reproduce](../evaluation/cli/README.md#json-field-updates)

**Adding seven to the duration of each of 150,000 requests took 63.71 ms in Metal, 218.55 ms in Blood and 1302.57 ms in jq.** The [ljson command](jsonlines.md#update-one-field-per-record) was `add ms 7`. Both jq implementations ran `.ms |= . + 7` with compact output. Elapsed medians include reading, parsing, editing and writing the complete stream.

Metal finished before Blood in **270 of 270** timed pairs and before jq in **270 of 270**. The table counts elapsed time, CPU time and peak resident memory separately for each query. We adjusted the 95% intervals across all 54 paired comparisons.

| Other tool | Lower Metal median | Favors Metal | Inconclusive | Favors other tool |
| --- | ---: | ---: | ---: | ---: |
| Blood bjq 0.1.1 | 27/27 | 27 | 0 | 0 |
| jq 1.8.2 | 27/27 | 27 | 0 | 0 |

Elapsed medians are in milliseconds. The final column lists median peak RSS in KiB for Metal, Blood and jq, in that order.

| Query | Records | Metal | Blood | jq | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| Add 7 ms to each duration | 150,000 | 63.71 | 218.55 | 1302.57 | 764 / 4,152 / 3,342 |
| Fill missing user names | 150,000 | 62.44 | 225.52 | 1378.53 | 760 / 4,090 / 3,342 |
| Delete request traces | 150,000 | 60.67 | 396.38 | 791.59 | 554 / 4,148 / 3,352 |
| Double each temperature | 65,536 | 11.41 | 53.47 | 362.94 | 552 / 4,156 / 3,346 |
| Subtract the starting sequence number | 65,536 | 11.03 | 44.51 | 363.98 | 756 / 4,096 / 3,330 |
| Set the event type | 8,193 | 2.79 | 10.29 | 34.26 | 556 / 4,070 / 3,346 |
| Append text to titles | 8,193 | 2.89 | 13.46 | 59.20 | 764 / 4,158 / 3,348 |
| Append two tags | 8,193 | 2.81 | 13.47 | 59.86 | 656 / 4,148 / 3,352 |
| Delete nested titles | 8,193 | 2.72 | 21.45 | 32.62 | 760 / 4,150 / 3,346 |

**How edits work.** The [program](../utilities/ljson.kn) compacts a batch, resolving duplicate fields, then scans all prefixes of the selected path together. It copies the unchanged bytes around each edit. A precomputed object supplies missing parents. [Seven Lean theorems](../proofs/JsonUpdates.lean) check byte replacement, separator handling and missing parents given valid spans. The [275 executable checks](../tests/ljson.py) passed on native x86-64 and emulated ARM64 for default and optimized builds.

**Scope.** The first three queries use the 22,705,322-byte access log from the earlier study. The next two use signed sensor readings and sequence numbers. The last four use sparse nested records with nulls, escaped strings and arrays. All 864 launches matched the independent Python output digest and line count. These are local inputs and expressions. Metal supports six single-path edits with checked signed 64-bit arithmetic. [Blood](https://blood-lang.org/bjq) and jq support general expressions. This comparison leaves arbitrary filters, floating-point updates, very large records and error behavior open.

All three tools ran sequentially on one logical CPU with warm inputs on a shared Linux x86-64 laptop. The monitor recorded CPU pressure, an increase in the CPU throttle counter and I/O pressure. Peak RSS measures resident pages, excluding untouched buffer capacity. Independent runs and ARM64 timing remain open.

## JSON grouping and ordering

[Compare the results](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=groups#compare) · [54 comparisons](blood-groups.csv) · [864 launches](../bench/cli-groups.json) · [Reproduce](../evaluation/cli/README.md#json-grouping-and-ordering)

**Grouping 150,000 requests by status took 87.31 ms in Metal, 481.82 ms in Blood and 1269.48 ms in jq.** Each program returned the same seven groups with the requests inside each group in the original order. [Metal's ljson](jsonlines.md#grouping-and-ordering) takes a single field path. The two jq implementations accept general expressions.

Metal finished before Blood in **270 of 270** measured pairs and before jq in **270 of 270**. The table counts elapsed time, CPU time and peak resident memory separately for each query. The 95% intervals use a single adjustment across all 54 paired comparisons.

| Other tool | Lower Metal median | Favors Metal | Inconclusive | Favors other tool |
| --- | ---: | ---: | ---: | ---: |
| Blood bjq 0.1.1 | 27/27 | 27 | 0 | 0 |
| jq 1.8.2 | 27/27 | 27 | 0 | 0 |

The first three columns of times are elapsed medians in milliseconds. The last column reports median peak RSS in KiB for Metal, Blood and jq in that order.

| Query | Output elements | Metal | Blood | jq | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| Group by HTTP status | 7 | 87.31 | 481.82 | 1269.48 | 29,520 / 235,770 / 251,744 |
| Count requests by method | 5 | 68.54 | 930.41 | 892.29 | 32,160 / 961,046 / 251,700 |
| First request per user ID | 56,781 | 59.01 | 383.47 | 971.07 | 29,760 / 207,054 / 251,696 |
| Order by temperature | 65,536 | 14.13 | 112.27 | 285.57 | 5,520 / 42,188 / 56,434 |
| Count readings by zone | 73 | 7.25 | 164.95 | 218.06 | 5,280 / 156,360 / 56,272 |
| Group mixed keys | 17 | 3.78 | 10.67 | 31.76 | 960 / 11,126 / 11,484 |
| Order by mixed keys | 8,193 | 3.68 | 10.54 | 31.52 | 960 / 11,144 / 11,502 |
| First record per mixed key | 17 | 2.68 | 9.06 | 25.26 | 764 / 10,888 / 11,438 |
| Count each mixed key | 17 | 2.69 | 25.89 | 25.70 | 756 / 33,952 / 11,484 |

**How the order is preserved.** The program compares row numbers using decoded scalar keys. For closely spaced integers it counts each key, assigns separate output ranges and places rows in input order. Other unsorted inputs use a merge that takes the left row on a tie. The [six Lean results](../proofs/JsonGroups.lean) cover stable merges, maximal equal groups, range bounds and the location of each integer bucket write in the model. They assume correct ranks and spans. The [188 executable checks](../tests/ljson.py) passed on x86-64 and emulated ARM64 in both default and optimized builds.

**Inputs and limits.** The first three queries use the earlier 22,705,322-byte access log. The next two use 65,536 sensor readings. The last four mix missing, null, boolean, signed integer and string keys across 8,193 rows. [Blood](https://blood-lang.org/bjq) reports grouping on its own corpus. These are local expressions and generated data. All 864 launches matched the Python reference including output order and the final LF. The grouping commands accept up to 32 MiB and 262,152 rows. General jq expressions, fractional keys and container keys remain outside this comparison.

Each tool ran on one logical CPU with warm input on the same shared Linux x86-64 laptop. The host monitor recorded CPU pressure, an increase in the CPU throttle counter and I/O pressure. ARM64 timing and independent evaluation remain open.

## Published bjq commands

[Interactive comparison](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=objects#compare) · [Medians and intervals](blood-objects.csv) · [All 672 launches](../bench/cli-objects.json) · [Reproduce](../evaluation/cli/README.md#published-bjq-commands)

[Metal ljson](jsonlines.md) finished before Blood bjq in all 150 measured pairs on the five [published commands](https://blood-lang.org/bjq). Metal also had lower median CPU time and peak resident memory on every command. Both extra cases favored Metal in all 60 elapsed pairs. All 21 simultaneous 95% intervals against Blood favored Metal.

The first three numeric columns give **Metal / Blood** medians. The last column shows the previous Metal compiler running identical source. The first five rows follow the public commands. The last two are additional tests.

| Operation | Elapsed ms | CPU ms | Peak RSS KiB | Previous ms |
| --- | ---: | ---: | ---: | ---: |
| Read names | 30.37 / 37.08 | 29.46 / 35.93 | 548 / 4,024 | 30.72 |
| Read names with key sorting | 30.70 / 37.36 | 30.15 / 36.53 | 760 / 4,024 | 30.68 |
| Project error details | 37.08 / 45.95 | 35.70 / 44.00 | 546 / 4,218 | 37.03 |
| Compact each record | 38.14 / 65.83 | 37.53 / 60.49 | 556 / 3,988 | 43.23 |
| Convert 5,000 entries | 1.17 / 3.68 | 1.08 / 3.56 | 738 / 7,420 | 1.15 |
| Sort every object | 55.81 / 226.07 | 54.27 / 217.42 | 756 / 3,972 | 67.15 |
| Replace 2,500 keys | 2.64 / 9.62 | 2.49 / 9.32 | 1,200 / 12,576 | 157.20 |

**What changed.** With 2,500 keys each overwritten once, the previous [writer](https://github.com/ParkerrDev/metal-lang/blob/8af2d5788bb0721995e6825865321c4efdbb5903/native/task/json_compact.c) moved all intervening bytes on every update. The [new writer](../native/task/json_compact.c) records the newest byte range at the original key position, then collects the surviving fields once. Elapsed time fell from 157.20 to 2.64 ms. With insufficient space for a second copy, unsorted objects use an in-place fallback that can still take quadratic time. The compiler also changed short copies to cover the ends of the token.

The corrected intervals against the earlier build support elapsed and CPU improvements for compacting, sorting and repeated keys. The other 15 intervals against that build are inconclusive, including all memory comparisons. The [Lean proofs](../proofs/JsonObjects.lean) cover a model of replacement, key order, offset packing and conditional bounds. Full parser and machine code verification remain open.

**Scope.** The local run used Linux x86-64 bjq 0.1.1. Blood reports its own comparison against jq on Apple hardware. Our generated logs and array match the published sizes and record counts. Their contents are independently generated. Both name commands produce identical scalars, so five commands cover four distinct outputs. Sorting every object exercises key ordering on the same log. The repeated-key array uses escaped and literal UTF-8 keys. All outputs matched Python and jq 1.8.2. Each launch checked the full byte stream.

The timer included startup on one logical CPU. The shared host reported CPU pressure, I/O pressure and throttling. The executable sizes were 39,959 bytes for ljson and 2,411,472 for bjq. The tools differ in scope. ljson offers bounded operations and preserves number spelling. bjq implements a much wider query language. These exploratory results leave general jq compatibility, the original input bytes, other machines, compiler benchmarks and independent acceptance open.

## Twelve JSON queries against bjq

[Interactive comparison](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=queries#compare) · [Medians and paired intervals](blood-queries.csv) · [All 768 launches](../bench/cli-queries.json) · [Reproduce](../evaluation/cli/README.md#json-queries-against-bjq)

[Metal ljson](jsonlines.md) finished sooner than [Blood bjq 0.1.1](https://blood-lang.org/bjq) in all 360 measured pairs on one shared Linux x86-64 laptop. It also used less median CPU time and peak resident memory in each of the 12 cases. All 36 simultaneous 95% intervals favored Metal. The closest elapsed medians on the access log were for counting requests. Summing signed sensor readings gave the largest relative time saving.

Cells show **Metal / Blood** medians. Lower is better.

| Query | Input | Elapsed ms | CPU ms | Peak RSS KiB |
| --- | --- | ---: | ---: | ---: |
| Count requests | Access | 25.42 / 30.08 | 25.21 / 29.81 | 656 / 3,976 |
| Count status ≥ 400 | Access | 27.60 / 33.75 | 27.35 / 33.43 | 550 / 4,026 |
| First ID | Access | 25.44 / 30.20 | 25.19 / 29.91 | 554 / 3,996 |
| Last ID | Access | 25.79 / 31.21 | 25.56 / 30.89 | 554 / 4,050 |
| Sum durations | Access | 27.07 / 42.23 | 26.81 / 41.92 | 756 / 12,210 |
| Read user names | Access | 31.18 / 38.26 | 29.57 / 36.16 | 556 / 4,038 |
| Project error details | Access | 38.19 / 48.66 | 35.87 / 45.10 | 554 / 4,246 |
| Count readings | Sensors | 3.61 / 4.53 | 3.51 / 4.41 | 762 / 3,952 |
| Count temperatures ≥ 0 | Sensors | 4.67 / 6.38 | 4.55 / 6.27 | 762 / 4,144 |
| First sequence number | Sensors | 3.65 / 4.60 | 3.50 / 4.45 | 760 / 3,978 |
| Last sequence number | Sensors | 4.03 / 4.87 | 3.91 / 4.74 | 556 / 3,972 |
| Sum temperatures | Sensors | 4.65 / 9.67 | 4.53 / 9.48 | 756 / 7,624 |

The access log matches Blood’s published 150,000 records and 22,705,322 bytes. We generated the contents, varying key order, nesting, whitespace, missing names, UTF-8 and escapes. A second generator produced 65,536 signed readings in 2,358,473 bytes. Both tools read the same bytes. For the last ID, bjq used direct indexing with `.[-1].id`. Reversing the whole input would add work to Blood’s side.

**How ljson works.** One executable accepts field paths at launch. The [native scanner](../native/task/json_spans.c) checks each complete batch, retaining offsets and lengths for selected fields. The [Metal program](../utilities/ljson.kn) decodes raw strings, reduces integers and writes selected tokens. Counting needs no value tree. Paths can change without recompiling. The [eight Lean theorems](../proofs/JsonSpans.lean) cover a model of replacement and bounds. Full parser and compiler correctness remain open.

**Limits.** Both tools ran on the same logical CPU in shuffled order. Each output matched an independent Python reference. The host reported CPU pressure and throttling. Peak RSS measures resident pages, excluding untouched buffer space. The CLI reserves buffers for records up to 16 MiB. This replay covers a subset of jq and uses different hardware and input content from Blood’s published comparison. It leaves compact reserialization, general jq expressions, updates, grouping, large arrays, multicore performance and language-level comparisons open.

## Threshold filters

Blood used less CPU in the [earlier run](#two-column-operations) of
`above 1 45 4 4`. On a repeat with 393,216 tab-separated records,
[lfields](../utilities/lfields.kn) used 13.10 ms of CPU at the median,
compared with 14.50 ms for bawk 0.1.1 and 15.28 ms for the
[previous lfields](https://github.com/ParkerrDev/metal-lang/blob/f45b38f3277a8b454cdc9f0994360131d775642b/utilities/lfields.kn).
The paired CPU ratio against Blood was 0.906 with a simultaneous
95% interval from 0.876 to 0.942. Elapsed time favored Metal in 26
of the 30 rounds. The previous executable matched the earlier study's
candidate byte for byte.

The filter checks that column 4 exists on every row. It looks for the
end of that field only if column 1 exceeds 45. Short signed integers
can skip a search for a decimal point. Adjacent comparisons of the
same column use the highest cutoff. The [rules](fields.md#thresholds-in-argument-order)
and [proofs](../proofs/FieldScan.lean) cover why a later test cannot
move across a different column.

| Median elapsed time in ms | Metal | Blood | Previous Metal |
| --- | ---: | ---: | ---: |
| Column 1 then 4 | 13.57 | 14.90 | 15.88 |
| Column 4 then 1 | 15.43 | 21.40 | 17.60 |
| Column 12 alone | 16.52 | 39.86 | 44.86 |
| Four tests of decimal column 3 | 8.65 | 26.03 | 17.85 |
| Columns 1, 4 and 1 in order | 23.25 | 48.16 | 26.63 |

The [complete comparison](blood-thresholds.csv) repeats all 20 original
commands and adds eight filters. Adjusted intervals favored Metal
over Blood for elapsed time, CPU time and peak RSS on all 28 commands.
Against the previous Metal build, 19 elapsed and 18 CPU comparisons
favored the new one. The other 47 were inconclusive, including all 28
memory comparisons. The sparse conditional sum had a higher median
elapsed time (7.51 vs 7.32 ms). The executable grew by 1,700 bytes to
41,540 bytes. A trial sharing the filter loop with conditional sums
slowed several sums, so the two operations keep separate loops.

These are development results for five generated inputs and a limited
set of AWK operations. The [2,688 launches](../bench/cli-thresholds.json)
ran one tool at a time on one logical CPU of a shared Linux x86-64
laptop. The observer recorded CPU and I/O pressure and throttling.
A separate verification job ran on another core. The tests are local
and unscored. [Reproduce the study](../evaluation/cli/README.md#threshold-filters).

## Two-column operations

On 393,216 rows, summing column 1 when column 12 was positive took
16.30 ms in [lfields](https://github.com/ParkerrDev/metal-lang/blob/898f6030a1436d89489815cfb8d2e9cc0d65c34c/utilities/lfields.kn), 42.50 ms in Blood bawk
0.1.1 and 45.88 ms in [the previous utility](https://github.com/ParkerrDev/metal-lang/blob/51be72bb2765883ad0255b5d1a308ea43ae83867/utilities/lfields.kn).
Those are local median elapsed times. Metal now locates the test
field first and skips the addition on rejected rows. The
[field rules](fields.md#two-columns-with-a-literal-separator) explain
how a missing field still fails.

A three-round pilot found losses to bawk when the condition came last
in two, four and twelve columns. An initial 16-command run with the
new scan left both timing comparisons for `above 4 4 1 45` unresolved.
We added a direct signed parse for whole values and expanded the study
to include the opposite order and three fractional controls. All 20
commands ran again with all four executables. These are development
inputs. They do not measure a general AWK interpreter or constitute an
independent score.

| Baseline | Lower elapsed time | Lower CPU time | Lower peak RSS | Losses | Inconclusive |
| --- | ---: | ---: | ---: | ---: | ---: |
| Blood bawk | 19 | 19 | 20 | 1 | 1 |
| Previous utility | 16 | 17 | 0 | 1 | 26 |
| New scan with previous decimal parser | 5 | 5 | 0 | 1 | 49 |

Counts favor the final Metal build when the adjusted interval lies
below one. Losses and inconclusive results cover all three metrics.
The [CSV](blood-field-pairs.csv) includes each median, paired geometric
ratio and simultaneous 95% interval.

* Blood used less CPU for `above 1 45 4 4` (15.03 vs 16.10 ms).
  The elapsed medians were 17.10 and 18.05 ms. The elapsed ratio
  interval of 0.968 to 1.123 leaves the order open.
* The dense conditional sum used more peak memory than the previous
  utility (760 vs 544 KiB). The executable grew from 38,024 to
  39,840 bytes. The intermediate build occupied 39,492 bytes.
* Testing the same fractional column twice used more CPU than the
  intermediate build (12.13 vs 11.94 ms). The paired CPU ratio
  interval was 1.006 to 1.113. Fractional parsing remains open.

Each tool ran on one logical CPU on a shared Linux x86-64 laptop.
The [2,560 launches](../bench/cli-field-pairs.json) include two warmup
blocks and 30 measured blocks. The observer recorded CPU and I/O
pressure, throttling and monitoring overhead. Power readings were
incomplete. Results are local and unscored.
[Reproduce the comparison](../evaluation/cli/README.md#two-column-operations).

## Scanning long records in pairs

The x86-64 scanner now classifies 32 bytes at a time on records of at
least 128 bytes. [lfields](../utilities/lfields.kn) uses it for fields
separated by spaces and tabs. In two local runs, both CPU and elapsed
time improved for five of the 15 commands compared with the
[previous Metal build](https://github.com/ParkerrDev/metal-lang/commit/3391f16f4a6f1e7b5a5437e5049b961c41e31ed2).
In each run, the other 35 comparisons with that build were inconclusive,
including every peak RSS comparison. All 45 comparisons against bawk
0.1.1 favored Metal in each run.

[All 180 intervals](blood-word-blocks.csv) · [2,880 launches](../bench/cli-word-blocks.json) · [Replay](../evaluation/cli/README.md#scanning-long-records-in-pairs) · [Word boundaries](fields.md#how-whitespace-scanning-works)

| Command | CPU ratio in run 1 | CPU ratio in run 2 |
| --- | ---: | ---: |
| Sum word 64 | 0.935 | 0.937 |
| Print words 64, 1 and 32 | 0.934 | 0.926 |
| Sum words 3 and 59 | 0.932 | 0.922 |
| Sum after a long payload | 0.891 | 0.896 |
| Print two words after a long payload | 0.892 | 0.892 |

Ratios are paired geometric means of new CPU time divided by previous
CPU time. For the last command, CPU medians went from 9.874 to 8.671 ms
and from 11.315 to 10.000 ms. The adjusted intervals were 0.843 to 0.929
and 0.866 to 0.919. The same long records also had a filter with no clear
gain. On ragged rows, median CPU time rose from 9.188 to 9.700 ms in
the first run. The executable grew from 41,540 to 41,684 bytes.

**Why keep the short path?** An exploratory build paired every complete
32-byte block. Several short projections got slower. The final build
uses the wider loop only when at least four such blocks are available.
The [runtime](../native/task/runtime.s) still uses SSE2. It joins two
16-bit masks, then computes the changes between word and separator
bytes once for the pair.

**What the binaries show.** In the released x86-64-v3 bawk 0.1.1,
the instructions at file offset `0x80639` load two 32-byte vectors.
The constants at `0x16be69` and `0x16be6a` are space and tab. The code
combines the comparison masks into a 64-bit value and skips a block
when every byte is a separator. In the previous lfields, the loop at
`0x8ab2` classified 16 bytes. The revised executable tests the length
at that offset and starts the paired loads at `0x8abc`. These are static
observations on the exact images identified in the archive. They do
not establish which bawk path ran on any command.

**Scope.** Each run used a different logical CPU on the same shared
Linux x86-64 laptop. Each had two warmups and 30 randomized measured
blocks. All outputs matched the Python and GNU awk references. Each
run uses 10,000 paired bootstrap draws with a simultaneous 95% adjustment
over 90 comparisons. The adjustment excludes the exploratory choice
of cutoff and does not combine runs. Other jobs were active and no
host pressure trace was recorded for these runs. These development
measurements are unscored. Cold storage, other processors and the
unchanged AArch64 scanner remain outside the timing comparison.

## Spaces and tabs

[Compare the commands](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=words#compare) · [Medians and intervals](blood-words.csv) · [All 960 launches](../bench/cli-words.json) · [Reproduce](../evaluation/cli/README.md#spaces-and-tabs)

Metal finished first in 439 of 450 measured pairs against Blood bawk on 15 whitespace commands. All 45 adjusted intervals favored Metal across elapsed time, CPU time and peak RSS. Summing column 64 took 13.504 ms against 18.519 ms at the median. The shared Linux x86-64 laptop recorded CPU and I/O pressure and throttling.

The [earlier field comparison](#ten-field-operations-against-bawk) used a literal tab. A second tab made an empty column. With the default field rule in [Blood bawk 0.1.1](https://blood-lang.org/bawk), a run of spaces and tabs forms one boundary. Metal now offers the same rule with [lfields -w](fields.md). For example, both commands below print the sum of the 64th word on each row.

```sh
lfields -w sum 64 < wide
bawk '{s+=$64} END {print s+0}' < wide
```

The first seven commands read 180,000 access records. The next two read 120,000 rows with missing columns. Three use 45,000 rows of 65 signed numbers. The final three use 8,192 records with a long second word. Each file ends without a newline. Values below are medians in **Metal / Blood** order.

| Command | Elapsed ms | CPU ms | Peak KiB |
| --- | ---: | ---: | ---: |
| Print the first word | 7.013 / 8.831 | 6.295 / 8.472 | 554.0 / 3,382.0 |
| Print words 6, 2, 4 and 2 | 19.082 / 21.513 | 17.605 / 21.069 | 554.0 / 3,394.0 |
| Sum response bytes | 8.074 / 9.404 | 7.809 / 9.130 | 656.0 / 3,384.0 |
| Match 5xx status codes | 9.735 / 34.857 | 8.930 / 34.562 | 554.0 / 3,592.0 |
| Select WARN records | 2.935 / 6.552 | 2.696 / 6.359 | 548.0 / 3,384.0 |
| Sum durations for status above 399 | 10.492 / 11.517 | 10.261 / 11.313 | 552.0 / 3,386.0 |
| Count records by host | 8.212 / 10.476 | 7.979 / 10.246 | 544.0 / 3,590.0 |
| Find rows missing word 4 | 5.452 / 7.531 | 5.139 / 7.373 | 656.0 / 3,380.0 |
| Print words 1, 4 and 8 | 9.530 / 15.054 | 8.968 / 14.819 | 554.0 / 3,374.0 |
| Sum column 64 | 13.504 / 18.519 | 13.240 / 18.249 | 556.0 / 3,424.0 |
| Print columns 64, 1 and 32 | 15.666 / 21.210 | 15.052 / 20.959 | 656.0 / 3,400.0 |
| Sum columns 3 and 59 | 13.717 / 15.834 | 13.524 / 15.576 | 556.0 / 3,380.0 |
| Find rare warnings in long rows | 6.025 / 25.641 | 5.817 / 25.405 | 764.0 / 3,384.0 |
| Sum values after long payloads | 8.305 / 25.525 | 8.104 / 25.275 | 756.0 / 3,624.0 |
| Print words 8 and 6 in long rows | 8.829 / 25.346 | 8.514 / 24.911 | 556.0 / 3,372.0 |

The x86-64 scanner compares 16 bytes with space and tab. Each change between a word and a separator marks one offset. The scan stops after the last requested word. A projection can then reuse those offsets in any order. A nonempty literal filter searches whole blocks for candidates before checking the selected column. [Algorithm and limits](fields.md#how-whitespace-scanning-works)

We [fixed the cases](https://github.com/ParkerrDev/metal-lang/commit/ef90d35b9d97eb534a09bf50971771f5f5babf44) before [implementing the scanner](https://github.com/ParkerrDev/metal-lang/commit/ea630a6c66ce97b1a4a03b060ef5145206a622a8). Python and GNU awk agreed on each output. Every launch checked the full line count and digest. Only the 157 host counts can change order. All 30 measured rounds ran on one logical CPU after two warmup rounds. The [intervals](blood-words.csv) cover paired geometric ratios with a Bonferroni correction across 45 comparisons.

These are generated inputs. Metal dispatches a fixed set of operations and Blood accepts AWK programs. The comparison does not measure general AWK support, compilation, other CPUs or independent acceptance.

## Ten field operations against bawk

[Interactive comparison](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=fields#compare) · [Medians and paired intervals](blood-fields.csv) · [All 640 launches](../bench/cli-fields.json) · [Reproduce](../evaluation/cli/README.md#field-operations-against-bawk)

On one shared Linux x86-64 laptop, [lfields](fields.md) had lower median elapsed time, CPU time and peak RSS than [bawk 0.1.1](https://blood-lang.org/bawk) on all ten queries across three generated files. All 30 simultaneous 95% intervals favored Metal. It finished sooner in 297 of 300 measured pairs. The 1.132 GB sum took 15.5% less time. The largest relative gain came from matching three-byte status codes, where Metal used a fixed digit mask and bawk evaluated the equivalent regular expression.

Each cell gives **Metal / Blood** medians. Lower is better.

| Operation | Input | Elapsed ms | CPU ms | Peak RSS KiB |
| --- | ---: | ---: | ---: | ---: |
| Sum column 3 | 57 MiB | 26.02 / 47.49 | 25.80 / 47.14 | 656 / 3,316 |
| Print column 1 | 57 MiB | 30.39 / 45.29 | 28.00 / 44.70 | 556 / 3,400 |
| Count by key | 57 MiB | 31.20 / 53.98 | 30.98 / 53.49 | 756 / 3,824 |
| Match 5xx | 57 MiB | 33.31 / 183.84 | 31.06 / 183.29 | 758 / 3,546 |
| Select 404 | 57 MiB | 21.57 / 41.27 | 19.52 / 40.88 | 556 / 3,362 |
| Print columns 5, 1, 3 | 57 MiB | 89.98 / 119.51 | 85.11 / 117.19 | 760 / 3,400 |
| Replace api with web | 57 MiB | 39.18 / 49.73 | 33.05 / 48.55 | 760 / 3,388 |
| Select WARN | 220 MiB | 43.23 / 80.33 | 39.78 / 79.86 | 552 / 3,394 |
| Sum column 6 | 220 MiB | 89.14 / 105.48 | 88.77 / 105.07 | 556 / 3,388 |
| Sum column 6 | 1.132 GB | 439.84 / 520.44 | 438.61 / 518.62 | 554 / 3,400 |

**Why the later columns got faster.** The first implementation restarted the checked delimiter search for every column. The [compiler change](https://github.com/ParkerrDev/metal-lang/commit/ac460f11bff937bf21c063c7837da2daee7dc247) lets one checked search skip a chosen number of matches. The x86-64 helper compares 16 bytes and consumes matching positions in order. The [Lean model](../proofs/FieldScan.lean) shows when a block can be skipped. The model assumes accurate comparison masks. [Differential tests](../tests/find_skip.mjs) check the emitted behavior on x86-64, emulated AArch64 and scalar and SIMD WebAssembly.

**What the utility does.** One executable accepts columns and predicates at launch. It skips records without a nonempty literal, checks the selected field of each candidate and performs equal-width substitutions in place. Counts use open addressing, full key comparisons and a dense list in first-seen order. The 17,203-byte executable implements six bounded operations. The 1,596,336-byte bawk binary implements a much broader AWK language. Peak RSS measures pages touched during this workload. It excludes untouched buffer capacity.

**Scope.** These ten local comparisons use three generated tab-separated files. The large logs repeat a block of 65,536 variable-width records. Some operations overlap the earlier 24-command study. Blood publishes 18 workloads and results from several machines. Its source corpora and full workload matrix still need matching replays. Quoted CSV, arbitrary AWK programs, Unicode behavior, high-cardinality keys, cold storage and other processors remain open.

The runner pinned both programs to the same logical CPU and shuffled their order over two warmups and 30 measured rounds. It checked the complete output after each launch. Host monitoring flagged CPU pressure, throttling, memory pressure and I/O pressure. Repeat on quiet, independent machines before generalizing.

## One build across all 24 commands

[Compare all 24 variants](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=all#compare) · [Medians and intervals](blood-joint.csv) · [Raw trials](../bench/cli-joint.json) · [Reproduce](../evaluation/cli/README.md#one-build-across-all-24-commands)

The [December 14 build](https://github.com/ParkerrDev/metal-lang/tree/d9b7d5e169860794107358123017104c2cbfce23) had lower medians on all 24 commands for elapsed time, CPU time and per-process peak RSS. **The paired intervals supported 69 of those 72 leads.** Three elapsed comparisons were inconclusive in this run. All three search a 395,600-entry directory tree with Blood bfd 0.1.2.

| Metric | Lower Metal median | Adjusted interval favors Metal | Inconclusive |
| --- | ---: | ---: | ---: |
| Elapsed time | 24/24 | 21/24 | 3 |
| CPU time | 24/24 | 24/24 | 0 |
| Peak RSS per process | 24/24 | 24/24 | 0 |

| Unsettled elapsed time | Metal (ms) | Blood (ms) | Metal finished first | Paired ratio and simultaneous 95% interval |
| --- | ---: | ---: | ---: | ---: |
| JPEG files | 213.98 | 220.13 | 22/30 | 0.985 (0.936 to 1.044) |
| Symbolic links | 205.41 | 220.16 | 24/30 | 0.949 (0.904 to 1.005) |
| Digit before .rs | 218.82 | 232.70 | 24/30 | 0.950 (0.907 to 1.007) |

For each command the runner shuffled the two tools and checked each output outside the timer before launching the next tool. It also shuffled the 24 commands in each round. Two warmup rounds and 30 measured rounds gave 1,536 launches. Every result matched an independent answer and the original output digest. The raw file retains both warmups. The median columns average the middle two values. Ratios use the geometric mean of paired Metal / Blood observations. Intervals use 10,000 bootstrap draws and Bonferroni correction across all 72 comparisons. A ratio below one favors Metal. An interval crossing one leaves the lead unresolved.

These are warm runs on two logical CPUs of a shared x86-64 Linux laptop. CPU and I/O pressure rose and the processor reported throttling. Correlated rounds could make the intervals too narrow. The RSS measurement is the highest individual process peak. Total concurrent memory, cold inputs and native ARM64 need separate runs.

**What the tools did.** Two directory flags produce the same paths. Text and JSON programs specialize in fixed input formats. Blood interprets general queries. This earlier Metal run included Bash and zstd. Blood decompresses internally. The disk case checks the same apparent byte count. Blood also produces a ranked JSON report. The [separate summary comparison](#follow-up-on-disk-usage) measures a narrower output difference. These runs cover selected programs, leaving compiler speed, proof strength, agent cost and other published workloads open.

## Three close file searches

[Explore the follow-up](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=focus#compare) · [Download intervals for both baselines](blood-tail.csv) · [Raw trials](../bench/cli-tail.json) · [Reproduce](../evaluation/cli/README.md#three-close-file-searches)

We reran exactly the three directory commands with inconclusive elapsed time in the 24-command study. In this separate 60-round experiment the simultaneous 95% intervals favored Metal over Blood bfd on all three commands for elapsed time, CPU time and per-process peak RSS. The earlier results above stay unchanged.

| Command | Metal (ms) | Earlier walker (ms) | Blood (ms) | Metal finished before Blood | Paired elapsed ratio vs Blood and simultaneous 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| JPEG files | 209.40 | 215.11 | 221.76 | 45/60 | 0.951 (0.920 to 0.985) |
| Symbolic links | 205.13 | 204.80 | 221.17 | 50/60 | 0.921 (0.893 to 0.952) |
| Digit before .rs | 215.91 | 219.70 | 233.76 | 44/60 | 0.934 (0.904 to 0.965) |

**What improved.** A worker can test the end of a filename in the directory record before building a path. The [new walker](https://github.com/ParkerrDev/metal-lang/commit/5d68251a6b57d13545c7948e4613058eba742356) used 412.80 ms of CPU for JPEG files against 423.24 ms with the previous source. For numbered Rust files it used 424.15 ms against 432.22 ms. Both CPU reductions held up after adjustment. The link query needs no filename test and showed no clear CPU change. All elapsed and RSS differences between the two Metal versions were inconclusive. The executable grew by 876 bytes, from 43,589 to 44,465.

**What we checked.** Both walkers used the same newer compiler, so the comparison isolates the source change. The Blood executable, timer, commands and path multisets match the 24-command study. Independent path checks passed for all 558 launches, including two warmup rounds. The [slice and suffix proofs](../proofs/Traversal.md#streaming-leaves-in-parallel) cover the mathematical model. Separate tests check the compiled programs on x86-64 Linux and emulated ARM64 Linux.

The same shared laptop showed CPU and I/O pressure and throttling. This follow-up uses a fresh set of rounds with a separate adjustment across 18 comparisons. It cannot turn the earlier 69 supported results into a single 72-result sweep. The [five-utility run](#five-utilities-on-one-revision) covers all 24 commands on a shared laptop. A quiet-host replication remains open.

## Original comparison and separate experiments

[Original comparison](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=original#compare) · [Original medians](blood.csv) · [Original method](../evaluation/cli/README.md#replay-the-blood-comparison)

In the original study on one shared Linux laptop Metal had the lower median elapsed time in 18 of 24 command variants, lower CPU time in 21 and lower peak RSS in 24. Two flag combinations enumerate the same paths. The totals count both. Four Metal elapsed medians were within 5% of Blood's. A change in ranking between runs matters more than the color of a close cell.

## Six search commands

[Compare search results](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=search#compare) · [Download medians](blood-search.csv) · [Samples and intervals](../bench/cli-scans.json) · [Reproduce](../evaluation/cli/README.md#six-search-commands)

Metal had lower median elapsed time, CPU time and per-process peak RSS than **Blood bgrep 0.1.7 on all six commands**. The simultaneous 95% intervals favored Metal on all 18 comparisons. The three-pattern query had been nearly tied on CPU time in the original study. It now used 39.52 ms against 43.36 ms for Blood, with the same 11,594 matching lines.

| Command | Output rows | Metal (ms) | Blood (ms) | Previous compiler (ms) | Metal faster than Blood | Paired elapsed ratio and simultaneous 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Three patterns | 11,594 | 26.25 | 42.40 | 29.20 | 30/30 | 0.630 (0.612 to 0.657) |
| Literal text | 92,382 | 36.26 | 41.83 | 38.24 | 29/30 | 0.865 (0.835 to 0.896) |
| Matching file names | 2,551 | 12.71 | 27.11 | 12.83 | 30/30 | 0.503 (0.466 to 0.567) |
| Per-file line counts | 3,725 | 21.86 | 36.12 | 24.04 | 30/30 | 0.624 (0.602 to 0.662) |
| List source files | 3,725 | 3.85 | 4.64 | 3.89 | 26/30 | 0.877 (0.818 to 0.962) |
| Search compressed files | 11,960 | 14.87 | 20.54 | 14.98 | 29/30 | 0.733 (0.713 to 0.771) |

**What changed.** The [compiler](https://github.com/ParkerrDev/metal-lang/commit/924a8fa7081f69aa6be4068435daa023404a06c9) can check 32 possible substring starts at once on AVX2 hardware. It counts four vectors of bytes per step and widens the totals before any byte can overflow. The [runtime rules](../native/task/abi.md#counting-bytes-and-finding-substrings) preserve the baseline x86-64 path when AVX2 is unavailable. [Nine Lean theorems](../proofs/WideScan.lean) cover the bounds and filtering rules. [Protected-page tests](../tests/wide_scan.py) run the emitted machine bytes with three emulated CPU profiles and on the host.

**What the compiler improved.** Both compiler versions built the same sources. Compared with the [previous compiler](https://github.com/ParkerrDev/metal-lang/tree/cedfee34b47dd94637b271e8939af03f6ceae6ba), elapsed time improved for literal text, per-file counts and three patterns. CPU time also improved for matching file names. All other differences against the previous compiler remain inconclusive. The optimized lgrep executable grew from 22,727 to 23,419 bytes. The lfind executable grew from 43,313 to 43,693 bytes.

**What was measured.** Both sides used 3,725 source-tree files for the first five commands. Metal used lfind for enumeration. The compressed query used 40 separate files. Metal’s time includes the shell and external zstd decoder. Blood decompresses internally. The CSV lists executable sizes for the search tools alone. The [runner](../evaluation/cli/scans.py) checked the output of all 576 launches against independently reconstructed records. Metal also had to preserve operand order on text output.

**Limits.** Thirty measured rounds followed two warmups. The paired ratio is the geometric mean of Metal time divided by Blood time. The bootstrap took 10,000 draws across 36 comparisons, assuming independent rounds. This was a warm run on two logical CPUs of a shared x86-64 Linux laptop. The host observer saw CPU and I/O pressure and increased throttling. RSS is the largest individual process peak. Cold storage, full process-tree memory and native ARM64 speed remain open. Each study here has its own controls. The six search rows leave the original 24-command totals unchanged.

## Seven directory queries

[Compare the follow-ups](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=followups#compare) · [Download medians](blood-followups.csv) · [Samples and intervals](../bench/cli-batches.json) · [Replay](../evaluation/cli/README.md#seven-directory-queries)

Metal recorded lower median elapsed time, CPU time and per-process peak RSS than Blood in **all seven directory queries**. The adjusted 95% intervals support an elapsed-time lead on three commands, visible paths and both all-path runs. The other four elapsed comparisons remain inconclusive. The intervals favor Metal on CPU time and peak RSS for every query. These results cover bfd on one fixture. The original 24-command comparison above remains a separate study.

| Query | Paths | Metal (ms) | Blood (ms) | Earlier Metal (ms) | Metal faster than Blood | Paired elapsed ratio and simultaneous 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Visible paths | 385,040 | 213.93 | 241.59 | 234.97 | 25/30 | 0.896 (0.844 to 0.957) |
| All paths, -H -I | 395,600 | 213.09 | 230.47 | 229.87 | 22/30 | 0.930 (0.874 to 0.986) |
| All paths, -u | 395,600 | 214.50 | 232.00 | 227.63 | 24/30 | 0.923 (0.876 to 0.975) |
| Empty files | 16,400 | 326.19 | 337.42 | 340.99 | 22/30 | 0.972 (0.926 to 1.027) |
| JPEG files | 16,000 | 215.13 | 218.19 | 217.10 | 19/30 | 1.000 (0.962 to 1.036) |
| Symbolic links | 4,000 | 204.75 | 217.63 | 203.41 | 21/30 | 0.934 (0.861 to 1.006) |
| Numbered Rust files | 13,680 | 219.71 | 232.86 | 219.09 | 20/30 | 0.952 (0.890 to 1.019) |

**Costs against the previous walker.** Both versions were rebuilt with the same compiler. Metal’s executable grew by 293 bytes to 43,313 bytes. The previous walker had lower elapsed medians for links and numbered Rust files, lower CPU medians for links and empty files, and lower peak RSS on four queries. The adjusted intervals support improvements over the previous walker in elapsed and CPU time for the three high-output commands. All other changes against that walker remain uncertain.

**How the output changed.** [Blood’s bfd design](https://blood-lang.org/bfd) locks stdout once per 64 KiB flush. That suggested a way to cut the number of writes without splitting records between producers. The [walker](https://github.com/ParkerrDev/metal-lang/blob/f044f8636b2a8f31c23ab22080b9005939283065/utilities/lfind.kn) now accumulates complete paths in 64 KiB batches. Workers take turns during a [checked write](tasks.md#sharing-work), including the short final batch. A lock on a private pipe coordinates just that worker group. The kernel releases it if a worker exits. The parent checks every worker’s status and reports failure if one dies. The walker also reuses each directory’s prefix test across all its chunks. The [Lean checks](../proofs/Traversal.md#streaming-leaves-in-parallel) cover the prefix rule, visit multiplicity and output bounds. The [runtime tests](../tests/pool.py) cover interleaving and worker failure.

**How to read the rows.** Each all-path row uses the same Metal command and a different set of Blood flags. They return identical records. The table gives ordinary medians and the geometric mean of paired Metal/Blood ratios. A ratio below one favors Metal. The 10,000-draw bootstrap assumes independent rounds and adjusts for all 42 comparisons across seven commands, two peers and three measures. Peak RSS covers one process. It cannot establish memory use across all workers.

**Scope.** The [runner](../evaluation/cli/listing.py) checked all 672 launches against an independent scan and the archived output digests. Both Metal builds used the same compiler. A clean rebuild from the published revision included a concurrent WebAssembly update and produced both measured Linux executables byte for byte. Blood bfd 0.1.2 and Metal each used two workers on a warm synthetic tree on two logical CPUs. The host observer recorded 219 samples. CPU pressure and increased throttling were present. Hidden-name filtering on this tree covers a subset of Blood's ignore behavior. Repeat on quiet machines, real ignore rules and cold storage before drawing broader conclusions.

### Earlier replay with 4 KiB writes

[Original samples](../bench/cli-listing.json) · [Replay instructions](../evaluation/cli/README.md#seven-directory-queries)

The [earlier walker](https://github.com/ParkerrDev/metal-lang/blob/54e79ac1f1fe88df0f4ea6020956e98c7aa47482/utilities/lfind.kn) had lower median elapsed time in five of seven command variants. Median CPU time and per-process peak RSS were lower in all seven. Blood still finished sooner on visible paths and on one way of listing all paths. Only the link and numbered Rust file queries had simultaneous 95% elapsed-time intervals wholly below one.

| Query | Paths | Metal (ms) | Blood (ms) | Earlier Metal (ms) | Metal faster than Blood | Paired elapsed ratio and simultaneous 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Visible paths | 385,040 | 255.39 | 249.94 | 284.76 | 12/30 | 1.036 (0.963 to 1.123) |
| All paths, -H -I | 395,600 | 257.71 | 248.72 | 271.58 | 11/30 | 1.000 (0.935 to 1.066) |
| All paths, -u | 395,600 | 239.96 | 254.29 | 264.25 | 17/30 | 0.970 (0.909 to 1.031) |
| Empty files | 16,400 | 346.22 | 361.11 | 373.22 | 20/30 | 0.964 (0.911 to 1.020) |
| JPEG files | 16,000 | 224.71 | 230.82 | 222.22 | 17/30 | 0.989 (0.937 to 1.048) |
| Symbolic links | 4,000 | 216.74 | 229.76 | 218.30 | 23/30 | 0.931 (0.871 to 0.988) |
| Numbered Rust files | 13,680 | 234.96 | 261.41 | 230.72 | 19/30 | 0.943 (0.893 to 0.994) |

In that study the executable grew from 40,087 to 43,116 bytes and the host recorded CPU pressure, I/O pressure and increased throttling. The two all-path commands disagreed on the faster tool. Compare versions within the same run. The compiler and background load changed between studies.

## Follow-up on disk usage

[Compare the follow-ups](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=followups#compare) · [Download medians](blood-followups.csv) · [Raw samples and intervals](../bench/cli-disk.json) · [Replay](../evaluation/cli/README.md#disk-usage-follow-up)

The earlier [Metal walker](https://github.com/ParkerrDev/metal-lang/blob/28a399b04e3cabcb7b8c2f4d91c353fdc1c608fb/evaluation/cli/usage.kn) took **4.47 ms** to total 73,000,241 bytes across 3,725 regular files and 969 directories. Blood's fastest median was **5.89 ms** with two threads and a one-line summary. Metal finished sooner in 58 of 60 measured rounds. Its median elapsed time fell 44% compared with the earlier serial walker. Its median CPU time rose 7% and the executable grew by 2,690 bytes.

| Program | Elapsed (ms) | CPU (ms) | Peak RSS (KiB) | Executable (bytes) |
| --- | ---: | ---: | ---: | ---: |
| Metal, two workers | 4.47 | 8.39 | 548 | 9,492 |
| [Previous Metal](https://github.com/ParkerrDev/metal-lang/blob/6578959015dd045f82eb84499b6501a18dd5dd8f/evaluation/cli/usage.kn), serial | 8.01 | 7.84 | 756 | 6,802 |
| Blood bdu 0.1.1, automatic | 5.90 | 10.69 | 3,472 | 1,596,640 |
| Blood, two threads | 5.89 | 10.63 | 3,452 | 1,596,640 |
| Blood, one thread | 9.43 | 9.27 | 3,592 | 1,596,640 |
| Blood, original JSON report | 6.03 | 10.86 | 3,436 | 1,596,640 |

Each timing and memory entry is a median. The [runner](../evaluation/cli/disk.py) shuffled six commands in each of two warmup rounds and 60 measured rounds. All 372 results matched an independent sum. Blood's three summary commands print a byte count and path. Its JSON mode also ranks entries. Metal prints the count alone. The [matched JSON study](#ranked-json-reports) and [later replay](#ranking-with-local-totals) measure both tools producing all three lists. The same Metal samples appear in all four comparisons.

For Metal divided by two-thread Blood, the geometric mean of the paired elapsed ratios was 0.773 with a simultaneous 95% interval of 0.740 to 0.819. The corresponding CPU interval was 0.775 to 0.812. The bootstrap adjusts for 15 comparisons and assumes independent rounds. The runs used a warm tree on two logical CPUs of a shared Linux laptop. CPU throttling increased during the run. Peak RSS measures an individual process peak and cannot establish total process-tree memory. The measurements cover ordinary files on a stable tree. Metal rejects links and does not implement Blood's general disk analysis.

The parent counts any initial files once. Each worker takes a disjoint slice of directories, keeps a private stack and offers spare directories to the other worker. A successful directory open checks entries tagged as directories. Regular files still need metadata. [Checked worker sums](tasks.md#checked-worker-sums) reject overflow or a failed child before the program prints a total. The [Lean model](../proofs/JobSum.lean) proves properties of the result slots and addition. It assumes correct distribution of input work.

## Follow-up on numbered Rust files

For `*[0-9].rs`, a match must start its last four bytes with a digit. The new walker computes the width once and tests only those four bytes. The same rule applies to any fixed sequence of byte classes, question marks, escaped bytes and literals after leading stars. A second variable-length part still uses the original matcher.

The [follow-up](../bench/cli-suffix.json) reran the same 395,600-entry tree on two CPUs. The [runner](../evaluation/cli/suffix.py) shuffled all three tools in each round. All 96 launches, including two warmup rounds, matched the expected output digest.

| Program | Median elapsed (ms) | Median CPU (ms) | Median peak RSS (KiB) | Executable (bytes) |
| --- | ---: | ---: | ---: | ---: |
| Metal with fixed-width matching | 253.97 | 481.35 | 542 | 40,027 |
| Blood bfd 0.1.2 | 267.12 | 493.60 | 4,828 | 1,743,888 |
| [Previous Metal](https://github.com/ParkerrDev/metal-lang/blob/d58a380f01cdaf95fd1e0ba6371df8e68c798146/utilities/lfind.kn) | 276.41 | 536.35 | 548 | 38,959 |

Metal finished ahead of Blood in 19 of 30 measured rounds and used less CPU in 21. It used less CPU than its previous build in 29 rounds. The executable grew by 1,068 bytes. This was a shared laptop with CPU throttling and I/O contention. The small lead over Blood needs replication. The original 24-row table keeps its measurements so a later run of one workload cannot change the total.

The [Lean proof](../proofs/Traversal.lean) establishes that a sequence of one-byte predicates after leading stars needs only one candidate position. The [executable tests](../tests/frontier.py) check pattern selection and fallbacks on both CPU families. The parser and generated instructions remain outside that proof.

## Six slower elapsed medians in the original comparison

| Command | Metal (ms) | Blood (ms) | First thing to measure |
| --- | ---: | ---: | --- |
| Find numbered Rust files | 276.48 | 235.12 | See the separate 30-round follow-up above |
| List all paths with -H -I | 264.65 | 237.47 | Bytes copied per path and time blocked on the output pipe |
| List all paths with -u | 273.73 | 249.46 | Same normalized result as the row above, different Blood options |
| List visible paths | 275.18 | 257.00 | Work on ignored subtrees and cost of testing each complete path |
| Find empty files | 347.85 | 344.16 | Total metadata calls and how long the last worker ran alone |
| Sum apparent sizes | 7.76 | 5.89 | See the separate 60-round disk study above |

CPU time also favored Blood for visible paths, numbered Rust files and three literal alternatives. The last difference was about 0.02 ms. Elapsed time on three alternatives favored Metal. For disk usage Metal used 7.67 ms of CPU against 10.62 ms, yet took longer to return the result. Reducing wait time and reducing work are separate problems.

### What changed

* A size condition used to disable every worker. [lfind](../utilities/lfind.kn) now shares directory work while still reading actual metadata for size comparisons. The previous walker, rebuilt with the same compiler, took 705.48 ms on empty files. The new one took 347.85 ms. The old and new walkers used 540 and 752 KiB of median peak RSS. The extra workers cost memory.
* The compiler now accepts `try childmeta(fd,path,start,n,info) else { return 1; }`. Both [x86-64](../native/task/fs-x86_64.s) and [ARM64](../native/task/fs-aarch64.s) validate a single component and return ten metadata words. The [disk program](../evaluation/cli/usage.kn) reads names from the directory buffer and builds full paths only for directories. Tests compare the result with a full lookup, including a renamed parent, links, permission errors, invalid slices and overlapping storage.
* A glob with stars surrounding a literal now compiles to one bounded substring search. This includes the hidden-path filter `*/.*`. The [first pass](../bench/cli-paths-initial.json) took 342.25 ms on visible paths, the [second](../bench/cli-paths.json) 275.18 ms. Those runs were separated in time. A paired experiment is still needed to isolate the effect of the glob change.
* [Streaming records](../evaluation/cli/stream.kn) used less elapsed time, CPU time and peak RSS than Blood on all ten text and JSON rows. The simultaneous 95% intervals for those 30 ratios lie below one in the [paired study](../bench/cli-records.json). The program assumes fixed column and key order, known spacing and unescaped strings. The two Blood tools interpret queries. Broader formats and arbitrary queries remain open.

## What Blood makes public

The [pinned repository](https://github.com/anomalyco/blood/tree/5a34411bb54248d821159028fedd37de91f726ec) contains project material and no compiler or standard library source. The [language overview](https://blood-lang.org/) describes per-definition rechecking, value semantics, lexical ownership, typed service and failure requirements, and range proofs. These are published design claims. The five binaries let us test program behavior. They cannot establish compiler speed, source cost or proof strength.

| Tool and version tested | Public design | Coverage still missing here |
| --- | --- | --- |
| [bgrep 0.1.7](https://blood-lang.org/bgrep) | Vector comparisons narrow the possible start positions of a literal. Native decompression handles Zstandard. | Unicode regexes, fresh long case-insensitive searches, more than one repeated capture, assertions that split the separator, expressions with no useful filter, full Git filtering, larger Zstandard windows, cold files and real traces. |
| [bfd 0.1.2](https://blood-lang.org/bfd) | Workers can take directory work from other workers. Complete path output and literal patterns have dedicated paths. | The full option matrix, skewed real trees, expensive output destinations and cold storage. |
| [bdu 0.1.1](https://blood-lang.org/bdu) | Directory records are consumed in batches. Linux requests selected metadata relative to the parent and can use cached attributes. | Local reports cover shared files, parallel scans and ranked JSON on three trees. Compare the published trees, cold storage, changing inputs and other platforms. |
| [bjq 0.1.1](https://blood-lang.org/bjq) | Simple field chains can read bytes directly. Other expressions keep general query behavior. | Local tests cover the five published commands, scalar and compound keys, ordering, deduplication, reductions and nine field updates. Compare larger arrays, number formatting and error behavior next. |
| [bawk 0.1.1](https://blood-lang.org/bawk) | A plan selected from compiled operations can use a vector literal filter, a lazy DFA or a general matcher. | Local replays cover literal delimiters, [spaces and tabs](#spaces-and-tabs), grouped counts and rare matches on long rows. Open questions include the original corpora, general expressions, Unicode, quoted CSV support and cold reads. |

The upstream sites use several machines, tool versions and corpora. No upstream speedup enters the local scores.

## What changed in ZeroLang

The [old compiler example](https://github.com/vercel-labs/zerolang/tree/7e1a64d27cc37671df31c6370890bce86f5135e1) and our 0.3.4 clamp results belong to an earlier design. In [v0.10.0](https://github.com/vercel-labs/zerolang/releases/tag/v0.10.0) an agent edits executable bytes. A fixed Linux x86-64 host supplies up to 4,096 input bytes to a small scalar routine. Its 128-byte limit applies to the routine. It excludes the rest of the executable. Comparing that limit with the size of a complete Metal process would be misleading.

The later [December 14 source snapshot](https://github.com/vercel-labs/zerolang/tree/ab1f704d1e07eb82a19530f01e5dcac7cad564c6) also contains a [second in-process decoder](https://github.com/vercel-labs/zerolang/blob/ab1f704d1e07eb82a19530f01e5dcac7cad564c6/src/verify/cross-check.ts). Its [loop analysis](https://github.com/vercel-labs/zerolang/blob/ab1f704d1e07eb82a19530f01e5dcac7cad564c6/src/verify/loops.ts) checks progress and boundedness. The [artifact contract](https://github.com/vercel-labs/zerolang/blob/ab1f704d1e07eb82a19530f01e5dcac7cad564c6/docs/artifact-contract.md) ties an edit to the original bytes and revision. The [evaluation plan](https://github.com/vercel-labs/zerolang/blob/ab1f704d1e07eb82a19530f01e5dcac7cad564c6/docs/gates.md) separates initial authoring from later changes. Passing examples and checking safe memory ranges leave functional equivalence as a separate obligation.

The [December 15 catalog contract](https://github.com/vercel-labs/zerolang/blob/726e9d33ce6fb49cce37a79104a3788166fb8d59/docs/artifact-contract.md#12-verified-routine-catalog) records a version, bytes, calling convention, bounds and digests for each reusable routine. A routine upgrade creates a new baseline. For a fair comparison, count the shipped bytes of every embedded routine on both sides. Report how many bytes the agent wrote separately. Treat changed routine versions as dependency changes, even when the caller's instructions stay identical.

Use two comparisons for this design. First, give each routine the same input, calling convention, byte budget and independent law. Count proof and verifier time, code bytes and cycles. Then compare complete programs on a sequence of edits, charging the envelope, checks, failed edits, retries, prompt, diagnostic and output tokens. Keep unsupported instructions and exhausted budgets visible.

## Proposed Metal architecture

[Incremental compiler sessions](session.md#which-proofs-survive-an-edit) track changes through generated definitions. The [first implementation](session.md#timing-the-edit) could reuse two of 30 checks after an edit to pair selection. The [next implementation](session.md#tracking-changed-definitions) reused 20. In a paired comparison median rebuild time fell from 35.337 to 12.587 ms. In Rune Todo the progress bar edit got faster and the row count edit got slower despite skipping 75 checks. A [follow-up experiment](session.md#rechecking-calls-with-known-operations) compared the next two Metal revisions. With a known operation number, the compiler could skip 99 checks on the row count edit. Its median rebuild fell from 231.208 to 31.389 ms. Time to reject a stale click fell from 434.769 to 29.660 ms. The seven distance comparisons were inconclusive. A direct compiler comparison with Blood remains open.

1. **Check one definition at a time.** Key a result by normalized body, public contract, ownership and effect requirements, direct dependencies, target features and checker versions. A private body edit should invalidate its proof and executable bytes. A changed public law must also invalidate every dependent proof. Compare cold checks, no-op checks and single edits with an empty and a populated cache.
2. **Compile common operations once.** Lower Metal tasks to bounded byte slices, typed records, explicit resources and checked reductions. Recognize literal filters, field projections and suffix classes before entering a row loop. Keep a general implementation as the differential oracle. Use the fast path only where its assumptions hold. Reject an unsupported input or resume the general implementation before any output is duplicated.
3. **Share a directory engine.** Use the same bounded reader for listing, filtering and disk usage. Carry parent handles locally, transfer independent subtrees, combine checked per-worker totals once and coalesce complete output records. Measure syscall count, bytes copied, the slowest worker and output wait. Preserve diagnostics, hard-link behavior, link policy, ordering promises and file freshness on every path.
4. **Keep target specialization local.** Give each routine a portable specification. Permit generated code, checked assembly and literal instructions to compete against that law. Recheck operand ranges, control flow, stack effects and the actual linked call target. A digest identifies a candidate. It cannot prove the candidate implements the law. The [desktop proof](word-replay.md#linked-desktop-callers) demonstrates a bounded part of this design.
5. **Reject misleading wins.** Freeze inputs, peer versions, flags, tool dependencies and independent expected outputs before a run. Report wall and CPU time, process-tree memory, executable and deployment size, edit latency and tokens per accepted result independently. Repeat on quiet x86-64 and ARM64 hosts. Treat equality, unsupported rows and uncertainty as open. Nothing in these local results qualifies as independent acceptance.
