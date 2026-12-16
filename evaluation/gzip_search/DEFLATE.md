# Decoding more of a gzip stream per load

The [previous comparison](CRC.md) left two losses in the default build. On the joined log and base64 text, default Metal's median elapsed time exceeded Blood's in both sessions. [lgrep](../../utilities/lgrep.kn) now prepares the length and distance fields when building a Huffman tree. It reads enough compressed bits in one checked load for a short literal followed by a complete match. On literal runs it can emit up to five bytes from that word.

In two local sessions, the default build took about **23% less paired elapsed time on the joined log** and **17% less on base64** than Blood bgrep 0.1.7. Across six layouts it finished sooner in 345 of 360 measured pairs. The optimized build did so in 349. All elapsed, CPU time and peak RSS intervals against Blood favored Metal for both builds. These are unscored results for one fixed byte search on four byte streams in six layouts. The inputs were known during development.

## Elapsed time

Each cell shows session one and session two. Times are medians in milliseconds per invocation. Ratios are medians of the paired time ratios within launch blocks. The last two columns compare with the previous Metal source compiled in the same mode and run in those same blocks.

| Input | Blood | Default | Optimized | Default / Blood | Optimized / Blood | Default / previous | Optimized / previous |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Numbered log, 40 files | 32.134 / 32.165 | 24.783 / 24.756 | 19.654 / 19.614 | 0.773 / 0.772 | 0.610 / 0.608 | 0.775 / 0.777 | 0.668 / 0.673 |
| Same log, one file | 31.348 / 31.788 | 24.165 / 24.447 | 19.125 / 19.617 | 0.771 / 0.773 | 0.610 / 0.610 | 0.770 / 0.777 | 0.677 / 0.672 |
| Rust source, one file | 8.330 / 8.484 | 6.200 / 6.273 | 5.469 / 5.558 | 0.745 / 0.738 | 0.655 / 0.658 | 0.898 / 0.898 | 0.856 / 0.861 |
| Same source, 32 files | 9.439 / 9.569 | 6.949 / 7.014 | 6.119 / 6.204 | 0.737 / 0.739 | 0.651 / 0.650 | 0.921 / 0.929 | 0.875 / 0.867 |
| Repetitive text | 6.037 / 6.092 | 3.608 / 3.668 | 3.292 / 3.140 | 0.579 / 0.571 | 0.528 / 0.518 | 0.956 / 0.973 | 1.010 / 0.967 |
| Base64 literals | 14.718 / 14.959 | 12.212 / 12.310 | 10.621 / 10.777 | 0.833 / 0.831 | 0.717 / 0.699 | 0.797 / 0.817 | 0.755 / 0.734 |

**Repetitive text remains unresolved against the previous build.** In session one the optimized median paired elapsed ratio rose to 1.010 and the default CPU ratio reached 1.014. Every elapsed and CPU interval for that input against the previous build included parity. Both modes improved both time measures on the other five layouts in each session.

## Cost and limits

Both Metal modes used less CPU time and less peak RSS than Blood in all 360 measured pairs per mode. Median peak RSS ranged from 550 to 764 KiB for Metal and 5,154 to 5,466 KiB for Blood. The Linux measurement includes inherited resident pages of the small launcher and excludes untouched reserved address space. Every RSS interval against the previous Metal build included parity.

The default executable grew from 180,107 to 181,915 bytes and the optimized one from 165,043 to 166,419 bytes. The published bgrep binary was 3,116,040 bytes. Features and linkage differ. The previous optimized executable differs from the earlier CRC report because the compiler changed. The [runner](crc.py) rebuilds [both previous modes](https://github.com/ParkerrDev/metal-lang/blob/98b6499176bbe4d60a6384a64470a51ca9c8f382/utilities/lgrep.kn) with the same compiler as the new utility.

[Session one](deflate1.json) and [session two](deflate2.json) each used two warmups and 30 measured blocks per layout on Linux x86-64, pinned to CPU 26 at nice 15. Every group of five measured blocks balanced the five programs across all five launch positions. The [timer](../distance/measure.c) includes process startup, decoding, matching and piped output. All 1,920 launches including warmups returned zero and matched the independent [LF-record oracle](run.py). Each command searched for the literal `fn ` with one worker on the same level 6 gzip files in a read-only sandbox.

Intervals use the fifth and 26th sorted ratios of 30. The sum of binomial tail bounds over all 144 intervals is below 0.009 assuming independent samples of a common median within each series. Shared conditions can correlate blocks. Both sessions recorded CPU and I/O pressure and increases in the throttle counter. The second also recorded memory pressure. These trials do not establish speed on other hardware, cold storage or other search modes.

## Correctness and replay

The [executable tests](../../tests/lgrep.py) passed 1,207 cases per build on native x86-64 and emulated AArch64, in default and optimized modes. The new fixed-code stream exercises all 870 match code pairs with four endpoint choices each. A byte-at-a-time expansion and Python gzip agree on the expected output. A dynamic block begins the fast literal at bit offset seven. Its nine-bit literal and 48-bit match end exactly at the word boundary, including a reference 32,768 bytes back. Other cases move a match through all eight bit offsets and force an input refill during a fixed block. See the [packed field proofs and their limits](../../proofs/Search.md#gzip).

Check both sets of archives and print the full measurements, including paired wins and intervals, from the repository root.

```sh
python3 -m unittest evaluation.gzip_search.test_crc evaluation.gzip_search.test_gzip_search
python3 -m evaluation.gzip_search.crc --study deflate
```

For a fresh run use this revision, the [pinned bgrep and Rust library fixtures](../../docs/blood.md#reproduction), a C compiler, bubblewrap and an available CPU. Compare input, output, executable and compiler hashes before interpreting new results. Keep process traces local.

```sh
make -j1 kern
export TMPDIR="$(mktemp -d /var/tmp/deflate.XXXXXXXX)"
git show 98b6499176bbe4d60a6384a64470a51ca9c8f382:utilities/lgrep.kn > "$TMPDIR/previous.kn"
for seed in 31571 31572
do
  ionice -c3 nice -n 15 taskset -c 26 python3 -m evaluation.observe run \
    -o "$TMPDIR/observe-$seed.json" -- python3 -m evaluation.gzip_search.crc \
    --study deflate --old "$TMPDIR/previous.kn" --bgrep .research/blood/bgrep-files/bgrep \
    --seed "$seed" "$TMPDIR/deflate-$seed.json"
done
```
