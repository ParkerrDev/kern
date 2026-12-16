# Do the three slower searches affect record parsers?

Two [helper slowdowns](scan_restart.md#new-regressions) fit the original programs. **Both program comparisons remain unresolved.** The third would need 16 MiB of records in a 1 MiB input buffer. Its full program effect is still unmeasured. All three helper regressions stand.

The [study](scan_loops.py) compares [5f07f5c](https://github.com/ParkerrDev/metal-lang/commit/5f07f5c6b346025d3f628af1f6fe07b5e6d5119a) with [4b3aa82](https://github.com/ParkerrDev/metal-lang/commit/4b3aa826827cf93eb09b6ce02e2da79b6b79cf75). It rebuilt the ten variable-count binaries from the [previous study](history/scan_restart/programs.json) byte for byte. The [record parsers](scan_records.py) read a count, then search separate adjacent records. The isolated helper repeated a search on the same warm record. Historical data keys use `Kern` for Metal Lang.

## At the two matching widths

With 128 records and a first hit at byte 191, the new helper executed 13,612 instructions in each parser trace, up from 13,548. Neither version ran feature detection inside the helper. The traces used QEMU with CPU model `max`. The timings used native binaries.

Each ratio divides prepared time by prior Metal Lang time. Brackets give simultaneous 95% intervals within each schedule. Both schedules allow effects as large as the helper slowdowns at the two matching widths.

| Records | Width | First hit | First schedule | Second schedule |
| ---: | ---: | ---: | ---: | ---: |
| 128 | 256 | 191 | 0.980 [0.916, 1.040] | 0.992 [0.940, 1.071] |
| 128 | 4,096 | 191 | 0.992 [0.941, 1.049] | 1.003 [0.957, 1.051] |
| 128 | 8,191 | 128 | 0.974 [0.918, 1.028] | 0.968 [0.887, 1.035] |
| 7 | 131,072 | 128 | 0.970 [0.911, 1.031] | 0.978 [0.898, 1.044] |

The last two rows vary count and width separately. With a 13-byte offset, one count byte and one trailing key, 8,191 is the largest width for 128 records. Seven is the most 131,072-byte records that fit. Neither row answers what happens with 128 records of 131,072 bytes each.

## All 14 inputs

For 256 and 4,096 bytes the study covers hits at 127, 128, 191 and 192, plus misses. Two 311-byte layouts vary the matching positions within the third group or mix early hits, late hits and misses. The other two inputs cover the buffer limits. The [results](history/scan_loops/programs.json) include every input, program hash, interval and trace count.

Each cell counts faster / unresolved / slower comparisons for Metal Lang. Prepared time includes the start and completion signals around the work.

| Peer | Launch through exit | Prepared work |
| --- | ---: | ---: |
| Prior Slop | 0 / 14 / 0 | 0 / 14 / 0 |
| GCC | 14 / 0 / 0 | 13 / 1 / 0 |
| Clang | 14 / 0 / 0 | 7 / 7 / 0 |
| Rust | 14 / 0 / 0 | 13 / 1 / 0 |

The [timer](measure.py) checked answers and exits for 68,600 launches plus 34,300 prepared controls. The controls used three identical copies of Metal Lang and two identical copies of prior Metal Lang. All 28 comparisons between identical builds of the new version stayed open. Both comparisons with the previous version stayed open on every control input.

Each set ran two schedules with five warmup blocks and 240 timed blocks per input and mode. Each of the 120 program orders ran twice in timed blocks per schedule. The [analysis](two_fields.py) resamples both single blocks and groups of six. It keeps the wider interval, adjusted for all case and peer combinations within a schedule. A direction requires agreement across both schedules and both order-specific medians.

All four captures ran at low priority on logical CPU 10 of one Intel Core i9-14900HX on AC in performance mode. Each recorded CPU pressure and rising throttle counters. One control capture also recorded I/O pressure. Median system CPU activity ranged from 11.5% to 13.4%. Process and GPU readings were partial and energy counters were unavailable. Short activity can escape sampling. Independent evaluation remains open.

## Replay

Replay the [samples](history/scan_loops/samples.xz) and check the field boundaries, answers, traces and controls with Python and NumPy.

```sh
python3 -m evaluation.micro.scan_loops
python3 -m unittest evaluation.micro.test_scan_loops
```

For new measurements on Linux x86-64, extract the previous revision 4b3aa82 at `$prior`. Use an available logical CPU and fresh directories on disk for `$work` and `$out`. The runner requires the previous study's exact program images, libc and offline Cargo inputs, plus QEMU for instruction traces.

```sh
export CARGO_BUILD_JOBS=1 OPENBLAS_NUM_THREADS=1
make -C "$prior" -j1 slop-cross
make -j1 slop-cross
python3 -m evaluation.micro.scan_loops --collect "$cpu" --prior "$prior" --work "$work"
python3 -m evaluation.micro.scan_loops --export --prior "$prior" --work "$work" --archive "$out"
```
