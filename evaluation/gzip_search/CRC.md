# CRC-32 and gzip search

The [first gzip comparison](README.md) found the largest time loss on repetitive text. A diagnostic build that skipped validation suggested checksum work accounted for much of that gap. **All measured programs here use their normal validation.** Both Metal builds now use [crcbytes](../../native/task/codecs.md#crcbytesinput-start-n-prior) for gzip headers and payloads. Both were faster than their previous versions on all six layouts in two local sessions.

For repetitive text, optimized Metal took 46.5% and 44.7% less paired elapsed time than Blood. The default build took 41.6% and 41.2% less. The default build still trailed Blood on the joined log and base64 by paired median, with intervals spanning parity. These are unscored Linux x86-64 observations of one literal search over four distinct streams. The six layouts include two pairs with identical uncompressed bytes.

## Elapsed time

Each cell gives session one and session two. The time columns are medians in milliseconds for the entire invocation. The last columns give medians of ratios within launch blocks. Values below one favor the new optimized build.

| Input | Metal default | Metal optimized | Blood | Optimized / Blood | Optimized / previous optimized |
| --- | ---: | ---: | ---: | ---: | ---: |
| Numbered log, 40 files | 31.874 / 32.096 | 27.665 / 27.289 | 32.003 / 32.044 | 0.857 / 0.853 | 0.680 / 0.675 |
| Same log, one file | 31.386 / 31.689 | 26.999 / 27.411 | 31.032 / 31.436 | 0.867 / 0.856 | 0.670 / 0.679 |
| Rust source, one file | 6.820 / 6.858 | 6.300 / 6.292 | 8.439 / 8.445 | 0.746 / 0.744 | 0.746 / 0.752 |
| Same source, 32 files | 7.503 / 7.634 | 6.815 / 7.007 | 9.394 / 9.588 | 0.721 / 0.724 | 0.767 / 0.773 |
| Repetitive text | 3.554 / 3.557 | 3.231 / 3.399 | 6.005 / 6.113 | 0.535 / 0.553 | 0.342 / 0.356 |
| Base64 literals | 15.107 / 15.210 | 12.475 / 13.057 | 14.662 / 14.872 | 0.849 / 0.855 | 0.744 / 0.767 |

Optimized Metal had lower paired medians than Blood throughout. Two of the twelve elapsed intervals crossed parity. The joined log in session one ranged from 0.824 to 1.275 and base64 in session two from 0.831 to 1.010. For default Metal, both log layouts and base64 crossed parity in both sessions. The other three default comparisons favored Metal in both sessions.

## CPU, memory and size

Optimized Metal used less CPU time than Blood on all six layouts in both sessions. Default Metal used less on five, with base64 inconclusive. Both builds improved CPU time over their previous versions throughout. The median Linux peak RSS readings were 546 to 760 KiB for the new Metal builds and 5,192 to 5,498 KiB for Blood. Peak RSS intervals against each previous build included parity throughout. These measurements include the small launcher's inherited resident pages and exclude untouched reserved address space.

Both binaries grew. The default build went from 179,883 to 180,107 bytes and the optimized one from 164,587 to 165,035. The published bgrep 0.1.7 executable was 3,116,040 bytes. Features and linking differ.

## What was measured

The [runner](crc.py) uses the same level 6 gzip fixtures, single-worker commands, independent LF-record oracle, read-only sandbox and [timer](../distance/measure.c) as the [original study](README.md). It also builds the [previous utility](https://github.com/ParkerrDev/metal-lang/blob/5197164549c3cca31bbb14a01600968ad44dc3b0/utilities/lgrep.kn) with the same compiler and flags as the new one. Both previous binaries match the images from master `51971645`. The two old source builds are concurrent controls in each block. No comparison uses timings from an earlier study.

[Session one](crc1.json) and [session two](crc2.json) each ran two warmups and 30 measured blocks per layout. Each set of five measured blocks shuffled the five programs, then used every cyclic rotation in random order. Each program took each position once per set. Layout order varied by block. All 1,920 launches including warmups returned zero and emitted exactly the expected bytes. The timer includes process launch, decoding, search and piped output. It excludes fixture creation and sandbox setup.

The [summary](crc.py) uses order statistics 5 and 26 of 30 paired ratios. The sum of two-sided binomial tail bounds over 144 intervals is below 0.009 under independent sampling of a common median within each series. Shared machine conditions can correlate blocks. Both observers recorded CPU, memory and I/O pressure and a rising throttle counter. These runs do not establish throughput on other processors, feature fallbacks, inputs or query modes.

## Reproduction

From the repository root, check the archived evidence and print all medians, paired wins, ratios and intervals.

```sh
python3 -m unittest evaluation.gzip_search.test_gzip_search evaluation.gzip_search.test_crc
python3 -m evaluation.gzip_search.crc
```

For new runs, use this revision with the [pinned fixtures and tools](README.md#replay), choose an available logical CPU and write observations to a new directory on disk. Keep local process traces private. Compare all executable and input hashes before interpreting timing differences.

```sh
make -j1 kern
export TMPDIR="$(mktemp -d /var/tmp/crc-search.XXXXXXXX)"
git show 5197164549c3cca31bbb14a01600968ad44dc3b0:utilities/lgrep.kn > "$TMPDIR/previous.kn"
for seed in 24562 24563
do
  ionice -c3 nice -n 15 taskset -c 26 python3 -m evaluation.observe run \
    -o "build/crc-observe-$seed.json" -- python3 -m evaluation.gzip_search.crc \
    --old "$TMPDIR/previous.kn" --bgrep .research/blood/bgrep-files/bgrep \
    --seed "$seed" "build/crc-$seed.json"
done
```
