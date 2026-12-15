# Comparing the same records at all 64 starting offsets

This page fixes the experiment before collecting its timings. A short prefix can fit in one 64-byte cache line at one address and cross two lines at another. The [previous four offsets](suffix_retry.md#where-alignment-matters) helped guide the new loop. This test gives every starting offset equal weight and keeps the record data fixed. The same developers chose the algorithm and the test. Independent evaluation remains open.

## Inputs

The [generator](line_sweep.py) produces 1,632 pairs of 557-byte records with a stride of 640 bytes. This new width is inside the optimized range. The stride keeps the same address residue throughout each invocation. The first difference occurs at each of the first 24 positions exactly 34 times in each direction. The following byte favors the opposite direction. The remaining bytes agree. Seed 53281973 fixes the records and their order.

Each case moves one unchanged sequence by 0 through 63 bytes in both inputs. Padding at the end decreases by the same amount. Each side always contains 1,044,543 bytes. Each reply contains 1,632 order bytes and a status byte. The [tests](test_line_sweep.py) check the packet, record contents, comparison signs, replies and launch orders. This family measures sensitivity to alignment for early differences at one width. It does not test ties, changing strides or throughput on arbitrary records.

## Programs

Use the same five prepared x86-64 programs as the concurrent comparison study. The candidate compares 16 bytes first and selects one eight-byte word at offset 0, 8 or 16. The release compares all 24 bytes first. The [C and Rust programs](window_comparisons.py) compare the same windows. Each program keeps its own data layout. The input offset is relative to the start of its own buffer.

| Program | SHA-256 of executable |
| --- | --- |
| Slop candidate | `cff2262ee8a0086927c52435535e0f2f0818e9ab41f26862d9416a7b5e013e9c` |
| Slop 2e2722e | `317d4b92668873e7d58c5e6eb3f893ae4f8042e35415b9b156fe4f5564b7a4f4` |
| GCC C | `c5dd31f7bdc18bf52eac59a993759fdb4a5dbf27ade9cf3c62031889722bd552` |
| Clang C | `fdaf5b41fc9bd92f702dc80827d8a4acd75fe314a7f2ca0b87701fd7de7e849f` |
| Rust | `6865447949adb8e667c705316bd789bc225d2e30cd671a1e48338fb393b5d054` |

## Decisions and reporting

Use [two schedules](two_fields.py) with seeds 24536243 and 84073109. In each schedule every offset gets five warmup blocks and 240 measured blocks. Each of the 120 launch orders occurs twice per offset after warmup. Check every reply. Start timing after preparation and stop before writing the reply. Retain synchronization time, all samples, host summaries and coverage gaps.

Report all 64 results against each peer separately from the 304 earlier inputs. Apply the existing simultaneous 95% bootstrap intervals to the 256 comparisons within each schedule. Use the outer limits from resampling single blocks and groups of six. A direction must hold for both intervals and both launch-order medians in both schedules. Otherwise leave the result open. Report the geometric mean of point estimates across all offsets for each peer and schedule as a descriptive summary. The offsets share data and do not constitute 64 independent workloads.

Run from the repository root. The collection command takes the output directory containing a completed [window run](argument_windows.py) with the five executables. Use the same compiler, tools, CPU and low priority settings as that run. The command without the collection option replays its local evidence.

```sh
python3 -B -m unittest evaluation.micro.test_line_sweep
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.line_sweep "$out" --collect "$CPU"
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.line_sweep "$out"
```
