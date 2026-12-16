# Four fields and one CPU feature decision

On one Linux x86-64 laptop Metal Lang took 14.8% and 16.7% less time than prior Metal Lang to process four prepared 4,096-byte fields with the first difference or hit at byte 128. The whole-program intervals crossed parity on both schedules. This local experiment carries no acceptance score.

## Why four calls mattered

The [program](four_fields.py) compares two fields separately, searches a third and compares a fourth. The three comparison signs form a balanced ternary number. Multiplying by one more than the field width and adding the search position preserves every answer, including a miss. All five programs receive the same two buffers and return the same signed word. The last field includes any remainder. The [additional checks](field_checks.py) cover all 27 sign triples, independent positions, opposite later differences, misses and uneven splits.

GCC 16.2.1 and Clang 23.1.5 emitted three `memcmp` calls and one `memchr`. In the process binaries the calls appeared at offsets 0x1313, 0x132d, 0x1345 and 0x1365 for GCC and 0x1587, 0x159b, 0x15b1 and 0x15cf for Clang. Rust 1.99.0 called `memcmp` through the same relocation three times and compared individual bytes at 0x1923e in the search loop. The host's glibc 2.44 selected AVX2 implementations. Both use `vpcmpeqb` and `vpmovmskb` on 32-byte lanes. A process can reuse that choice.

With a fresh feature byte the first two comparisons in prior Metal Lang advanced the count from zero to three to six. After 128 misses the search paid for three CPUID instructions and XGETBV. The fourth call reused the decision. The [earlier experiment](private_cache.md) reset the byte before each sequence on warm data. Its 39.99 times libc result applied to that helper sequence.

For a standalone optimized task without workers, streams or a network host, the [compiler](../../src/task_native.s) now replaces the two pending updates with five-byte NOPs when at most four searches and comparisons can execute. It retains detection for large inputs and still records partial and final decisions. On the 4 KiB case a QEMU trace showed no helper probe. Both programs still executed their startup CPUID. Only the two instruction slots and the seal changed. The process images stayed at 12,668 bytes and the prepared images at 12,974. GNU size reported 150 more text bytes for the cross compiler on the measurement base. Compile time and memory use remain unscored.

The [parser](../../src/task.s) counts both operations through earlier procedures. A possible repeat through a loop guard or body rules out this shortcut. The bound includes alternative branches. [Repeated searches](repeated_search.py) produced identical images at 2, 3, 4, 16, 128 and 2,048 iterations in both modes. The [proof](../../proofs/ByteScan.lean) checks bound addition given valid inputs. Compiler selection and instruction behavior have [separate tests](../../tests/slices.py).

## Program timings

The [program results](history/four_fields/programs.json) cover 16 inputs in each mode. Metal Lang uses the historical image key `Kern`. Prior Metal Lang was built from `47bad2e`. The candidate used that version plus the native changes here. Rebuilding with the intervening WebAssembly changes produced the same two timed executables.

| Measurement | Peer | Slop faster | Open | Slop slower |
| --- | --- | ---: | ---: | ---: |
| Whole program | Prior Slop | 0 | 16 | 0 |
| Whole program | GCC C, Clang C and Rust | 48 | 0 | 0 |
| Prepared | Prior Slop | 13 | 3 | 0 |
| Prepared | GCC C and Clang C | 32 | 0 | 0 |
| Prepared | Rust | 15 | 1 | 0 |

Prepared time includes synchronization after the buffers have been loaded. Whole-program time includes process startup, I/O and exit. The [paired analysis](two_fields.py) uses two schedules, each with five warmups and 240 measured blocks. Every order of the five implementations occurs twice per input after warmup. It uses the outer endpoints of simultaneous 95% intervals across inputs, modes and peers from individual blocks and groups of six. Both schedules and both order medians must agree. The 65,537-byte fields with first answer at 211 stayed open against prepared Rust.

## Extracted helper timings

Each row compares a policy against prior Metal Lang and bounds-checked libc separately. The [probe builder](field_batches.py) checks the complete helper bytes and their page offsets. The [timer](prefix_batches.c) checks every return value. In the CSV files `c` means comparison and `s` means search. A position equal to the length indicates equal data or an absent byte.

| Policy and timer | Faster than prior | Open | Slower | Faster than libc | Open | Slower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Reset before each sequence](history/four_fields/fresh.csv) | 128 | 199 | 0 | 40 | 54 | 233 |
| [Time a single sequence](history/four_fields/once.csv) | 280 | 374 | 0 | 15 | 414 | 225 |
| [Rejected counter limit with resets](history/four_fields/hold.csv) | 21 | 306 | 0 | 31 | 62 | 234 |

The reset timer includes 4 to 12 independent decisions per target on the same warm data. Each target pays for the reset. With 4,096-byte fields and first answers at 128 the `ccsc` sequence took 3.01% of prior Metal Lang time and 125.45% of libc time. Timing just one sequence gave 6.23% and 109.39% respectively. The latter comparison to libc remained open. The single-sequence run also tested two, three and four comparisons without a search. Four equal 131,071-byte comparisons took 2.39% longer than prior Metal Lang on average. The interval ran from 2.56% faster to 5.54% slower.

The rejected variant wrote three on every deferral. A second comparison of at least 8,192 bytes still triggered detection. On the 8,192-byte `ccsc` sequence with answers at 128 it took 42.33 times libc time. The shipped policy took 1.28 times libc time under the reset protocol.

The ratios above are geometric means over four placements. Each pair of program offsets runs with the original and reversed slot order plus duplicate code as a control. Each run has six warmups and 60 measured blocks balancing all six orders. The [intervals](copy_intervals.py) use 112,000 paired block resamples and Bonferroni tails for the 109 inputs and two peers within each sequence type. CSV bounds span the placements. A direction must hold across placements and the duplicate control must remain open. The single-sequence run had 19 controls with a direction. Those cells remain open. No correction covers multiple families or studies.

All timings used logical CPU 10 of a Core i9-14900HX laptop on AC in performance mode under low CPU and I/O priority. Both program captures flagged CPU pressure and increases in a throttle counter. All 18 helper captures recorded a throttle counter increase, eight flagged CPU pressure and three flagged I/O pressure. No measurements were dropped for load. Three observations per helper capture cannot resolve every competing process. Other machines, energy, independent replication and the many losses to libc remain open.

## Reproduction

The [archive](history/four_fields/samples.xz) contains 78,400 program trials and 1,553,904 helper timings including warmups. Two lines of program data precede the little-endian timing triples. The [receipts](history/four_fields/receipts.json) pin the probes, schedules and raw sample hashes. Local process inventories stay private. To recompute every interval and decision from the archived data, run this command with Python and NumPy.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.field_replay
```

For new measurements use Linux x86-64 with the offline toolchains and set CPU to an available logical CPU. Use a fresh directory on disk. The collection commands retain the system observations locally.

```sh
mkdir -p build
d=$(mktemp -d "$PWD/build/fields.XXXXXXXX")
mkdir "$d/prior" "$d/tmp"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
git archive 47bad2e | tar -xf - -C "$d/prior"
make -j1 -C "$d/prior" slop-cross
make -j1 slop-cross
python3 -B -m evaluation.micro.four_fields "$d/fields" --prior "$d/prior/slop-cross" --collect "$CPU"
python3 -B -m evaluation.micro.field_checks "$d/fields"
python3 -B -m evaluation.micro.repeated_search --prior "$d/prior/slop-cross"
python3 -B -m evaluation.micro.field_batches "$d" --collect "$CPU"
python3 -B -m evaluation.micro.field_replay --export "$d" "$d/export"
```
