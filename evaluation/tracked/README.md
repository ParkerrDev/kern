# Listing tracked paths from a Git index

[Metal lfind](../../utilities/lfind.kn) can now list the staged names in a repository without walking its files. We compared it with [Blood bfd 0.1.2](https://blood-lang.org/bfd) and Git 2.56.1 on Linux x86-64. These are local, unscored measurements of one task. The inputs are four synthetic indexes. They do not measure general search speed or the performance of the languages across programs.

In all four sessions Metal had lower sample medians than Blood for elapsed time, CPU time and peak resident memory on each of eight cases. Across the 32 comparisons per metric, the median paired Metal/Blood ratio ranged from 0.383 to 0.758 for elapsed time, 0.306 to 0.721 for CPU time and 0.150 to 0.462 for peak RSS. Metal took less elapsed time in 947 of 960 measured pairs and used less CPU time and peak RSS in all 960 pairs.

## Where the gap narrowed

The table gives median elapsed milliseconds for 65,536 entries with plain relative paths. Each cell shows [session 3](run3.json) followed by [session 4](run4.json). Every launch includes startup and writes its entire result to a pipe.

| Index | Query | Metal | Blood | Git |
| --- | --- | ---: | ---: | ---: |
| v2 | All | 8.948 / 8.967 | 12.983 / 12.376 | 11.010 / 10.884 |
| v2 | *.kn | 7.984 / 8.018 | 10.620 / 10.620 | 8.331 / 8.256 |
| v4 | All | 8.532 / 8.583 | 14.300 / 14.017 | 11.131 / 11.114 |
| v4 | *.kn | 7.812 / 7.585 | 12.406 / 12.158 | 8.595 / 8.420 |

Git came closest on the large v2 suffix query. The paired elapsed ratio intervals were [0.907, 1.011] and [0.897, 1.038]. CPU time was also inconclusive in both sessions. All four intervals include parity despite the lower Metal medians. The other 92 of 96 intervals against Git and all 96 against Blood were below one.

There is a size cost. With the same optimized build flags, adding index support grew lfind from 46,172 to 55,924 bytes on x86-64 and from 60,436 to 72,252 on AArch64. The measured x86-64 bfd was 1,743,888 bytes and supports a different set of operations. A development version of the reader lost to Blood on both large v2 queries in a short pilot. The measured implementation validates the whole snapshot once per candidate hash width, then replays the selected layout without repeating validation. A slash-free literal suffix can skip a second search for the basename. The pilot informed these changes and is excluded from the comparisons.

## What matched

The [runner](run.py) creates SHA-1 indexes with Git, using versions 2 and 4 and either 1,024 or 65,536 entries. Each name has the form `pkg/0000/src/File00000.kn`. Every fifth entry ends in `.kn` and the others end in `.txt`. All entries share one blob. There are no checked-out files. Each tool prints all names or the matching suffix, in order, terminated by NUL. We checked status and every byte against separately generated names for all 3,072 launches, including 192 warmups. We compare the suffix options only on these literal ASCII inputs.

* [Session 1](run1.json) and [session 2](run2.json) request a leading `./`. Git needs `--format=./%(path)`, so those runs include its formatter.
* Sessions 3 and 4 remove the prefix. Git uses plain `ls-files -z`, bfd strips the current directory prefix and lfind takes its implicit root. Each archive records the exact commands, input and output digests, tool sizes and digests, launch order and observations.

The [reader limits](../../docs/tasks.md#directories-and-traversal) include a regular index of at most 64 MiB and 4,095 output path bytes. It checks framing and skips optional extension payloads. It does not verify checksums. Split and sparse indexes and linked worktrees are outside this comparison. [Correctness tests](../../tests/lfind.py) cover both hash widths, v3, raw bytes, merge stages, malformed records and more. The [Lean replay](../../proofs/Traversal.md#tracked-paths) covers prefix reconstruction and selected executable observations. No native AArch64 timings were collected.

## Measurement and uncertainty

Each session used one logical CPU (26), nice 15, idle I/O priority and warm input caches. The [meter](../distance/measure.c) runs inside the same read-only bubblewrap setup for each tool. Elapsed time spans fork through child exit. The Python reader drains stdout concurrently and compares bytes after the run. Child CPU time and peak RSS in KiB come from `wait4`. Fixture creation, compilation and sandbox startup are outside the interval. Local observation recorded CPU pressure and increased throttle counters in all four sessions and I/O pressure in sessions 1, 2 and 4.

The runner shuffles case order in each block. After two warmup blocks it uses all six orders of the tools five times each per case, shuffled over 30 blocks. [The summary](summary.py) divides Metal's measurement by the peer's within each block and takes the median of those 30 ratios. It reports the fifth and 26th sorted ratios as an interval for the population median. Across 4 sessions, 8 cases, 3 metrics and 2 peers, the Bonferroni upper bound on any miss is `192 × 2 × sum(C(30,j), j=0..4) / 2^30`, about 1.14%, assuming independent identically distributed blocks within each comparison. Repeated inputs, scheduling and host pressure can introduce dependence or drift. Treat the intervals as conditional and keep the two output conventions separate.

## Reproduce

Run at this release with Python 3, Git, bubblewrap, a C compiler, the Metal build tools and the pinned bfd executable. The compiler was built from [140199fa](https://github.com/ParkerrDev/metal-lang/commit/140199fa9323d88a218a5385d493b32b1a2fb52c). Compare the recorded digests before interpreting a new run. The first two commands below verify the archives and print the 192 comparisons without running timings.

```sh
python3 -m unittest evaluation.tracked.test_tracked
python3 -m evaluation.tracked.summary
```

Choose one available CPU and an empty directory on disk. Keep the local process observations private. The runner refuses to replace an existing result.

```sh
set -eu
export TMPDIR=$(mktemp -d /var/tmp/tracked.XXXXXXXX)
bfd="$PWD/.research/blood/bfd-files/bfd"
cpu=26
nice -n 15 ionice -c3 taskset -c "$cpu" make -j1 kern
measure_index() {
    session=$1
    shift
    nice -n 15 ionice -c3 taskset -c "$cpu" python3 -m evaluation.observe run \
        -o "$TMPDIR/observer$session.json" -- python3 -m evaluation.tracked.run \
        --bfd "$bfd" "$@" "$TMPDIR/run$session.json"
}
measure_index 1 --seed 51688
measure_index 2 --seed 77303
measure_index 3 --seed 23845 --bare
measure_index 4 --seed 25122 --bare
python3 -m evaluation.tracked.summary "$TMPDIR"
```
