# Searching gzip files with lgrep and Blood

The [DEFLATE follow-up](DEFLATE.md) compares the new Huffman decoder with the previous Metal source and bgrep in two sessions. Both Metal builds led on elapsed time, CPU and peak RSS across all six layouts. Both executables grew.

The [CRC follow-up](CRC.md) compares the original decoder below with the native checksum operation on the same inputs.

The previous lgrep searched gzip bytes as plain input. Version 0.8.0 reads the members in Metal. On two local runs, the optimized build used less elapsed and CPU time than bgrep 0.1.7 for the same Rust source in one file and 32 files. It took longer on both log layouts and repetitive text. The base64 comparison was inconclusive. **The default build lost all six time comparisons.** Both Metal builds used less peak resident memory throughout.

These are unscored measurements of one fixed byte string on four distinct byte streams in six layouts. They do not measure general search speed or reproduce Blood's upstream benchmarks. The [original input recipes](../cli/zstandard.py) and [earlier Zstandard results](../../bench/cli-zstandard.json) are unchanged.

## Elapsed time

Each cell gives the two session medians in milliseconds for a complete invocation. Lower is better. The last column divides optimized Metal time by Blood time within each block, then takes the median of those ratios.

| Input | Default Metal | Metal with `--opt` | Blood | Paired ratio |
| --- | ---: | ---: | ---: | ---: |
| 800,000 numbered lines in 40 files | 48.63 / 49.25 | 38.96 / 39.57 | 32.07 / 32.23 | 1.222 / 1.220 |
| Same lines in one file | 50.08 / 48.78 | 39.75 / 38.83 | 31.76 / 31.51 | 1.247 / 1.248 |
| Rust source in one file | 9.66 / 9.64 | 8.21 / 8.16 | 8.40 / 8.43 | 0.978 / 0.976 |
| Same source in 32 files | 10.41 / 10.36 | 8.80 / 8.70 | 9.50 / 9.47 | 0.927 / 0.921 |
| Repetitive text | 12.94 / 12.95 | 9.49 / 9.47 | 6.05 / 6.11 | 1.576 / 1.555 |
| Base64 literals | 19.52 / 19.36 | 15.75 / 15.47 | 14.79 / 14.77 | 1.029 / 1.038 |

The largest remaining gap is the repetitive input. Its 24,151 compressed bytes expand to 6,942,720 bytes. The measurements include decoding, validation, matching and output. They do not isolate the cost of any one step. The optimized CPU ratios here were 1.447 and 1.443. For the source layouts they were 0.945 and 0.944 in one file, 0.896 and 0.894 in shards.

Median Linux peak RSS ranged from 548 to 764 KiB for Metal and 5,202 to 5,542 KiB for Blood. This measures resident pages, including the small launcher's inherited footprint. The reserved address space is much larger. The default executable grew from 166,275 to 179,883 bytes, the optimized one from 152,883 to 164,643. The previous sizes use the same compiler and flags on [the previous source](https://github.com/ParkerrDev/metal-lang/blob/1d53af74ee958f9453648e52773c6f106f610dc1/utilities/lgrep.kn). The published Blood binary was 3,116,040 bytes. Features and linking differ.

## Conditions and uncertainty

[Session one](run1.json) and [session two](run2.json) used CPU 26, nice 15, idle I/O priority, Python 3.14.10 and zlib 1.4. Level 6 gzip files have zero timestamps. Each program searched for the literal `fn ` with one worker and no filename prefix. The [runner](run.py) compared every stdout byte and required exit zero in all 1,152 invocations, including warmups. The reference selects LF records from the uncompressed bytes. The [meter](../distance/measure.c) includes fork, exec and piped output inside a fresh read-only sandbox. Sandbox setup and compression are outside the timer.

Each session shuffled the six layouts in each block. For each layout it discarded two warmup triples, then balanced all six launch orders five times each. The [summary](summary.py) reports wall time, CPU time, peak RSS, paired wins, median ratios and the fifth and twenty-sixth ordered ratios of 30. For independent observations of a common median, the exact binomial tail bound summed over all 72 intervals is below 0.005. This bound is conditional. Repeated blocks can be correlated. Both local observers recorded CPU and I/O pressure and a rising throttle counter. The second also recorded memory pressure. The optimized base64 elapsed intervals span one in both runs.

## Replay

Run the archive checks and print every interval from the repository root.

```sh
python3 -m unittest evaluation.gzip_search.test_gzip_search
python3 -m evaluation.gzip_search.summary
```

For a fresh comparison, use Linux x86-64, the compiler at `1d53af74`, the accompanying lgrep source, bubblewrap, a C compiler and the [pinned Blood binary and Rust library corpus](../../docs/blood.md#reproduction). Use an available CPU and a new directory on disk. The runner verifies the corpus and Blood binary before timing. Compare executable, compiler, input and output hashes before comparing results.

```sh
make -j1 kern
export TMPDIR="$(mktemp -d /var/tmp/gzip-search.XXXXXXXX)"
for seed in 12042 12043
do
  ionice -c3 nice -n 15 taskset -c 26 python3 -m evaluation.observe run \
    -o "build/gzip-observe-$seed.json" -- python3 -m evaluation.gzip_search.run \
    --bgrep .research/blood/bgrep-files/bgrep --seed "$seed" "build/gzip-$seed.json"
done
```

Keep observation traces local. For decoder limits and error behavior see the [command guide](../../docs/tasks.md#gzip), [tests](../../tests/lgrep.py) and [proof scope](../../proofs/Search.md#gzip).
