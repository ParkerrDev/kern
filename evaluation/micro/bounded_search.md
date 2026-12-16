# How much work can a short sequence of searches do?

Metal Lang took **15.5% to 18.6% less prepared time** than prior Metal Lang on two, three or four 8 KiB fields with a first match at offset 2,048. The improvement held for both schedules of each program. Across all 30 cases, 16 prepared measurements improved over prior Metal Lang and 14 stayed open. None of the 30 full-process comparisons with prior Metal Lang resolved.

The isolated helper results were less favorable. Metal Lang lost 146 of 159 comparisons with libc in the first run. Of those, 129 losses persisted in both repeats. Four early matches took longer than prior Metal Lang in the first run. Two of those slowdowns repeated twice. All measurements are local development evidence on one Linux x86-64 machine. Acceptance and independent replication remain open.

## The change

A new process can spend longer detecting CPU features than searching a few small fields. [Earlier measurements](single_search.md) supported staying on SSE2 for a single search of up to 128 KiB. A pilot that applied that cutoff to arbitrary sequences slowed many batches of five or more calls. These batches can still pay for detection after doing extra work on SSE2.

The [compiler](../../src/task_native.s) now divides the same 128 KiB allowance by the maximum number of combined searches and comparisons when it can prove a bound of two, three or four. A task with at most one search keeps the single-search threshold even if comparisons repeat. These choices apply to optimized standalone x86-64 tasks without workers. They change one length operand in the search helper. The compiler assembles a table of constants, so the program performs no extra arithmetic.

| Maximum calls | Largest field below the new cutoff | First eligible length |
| ---: | ---: | ---: |
| 2 | 65,536 | 65,537 |
| 3 | 43,690 | 43,691 |
| 4 | 32,768 | 32,769 |

The [ABI](../../native/task/abi.md#forward-byte-search) describes the 8,192-byte default, earlier hits, cached decisions and other exceptions. [Lean](../../proofs/ByteScan.lean) proves that the comparison on remaining length implements the intended cutoff. Subject to the call bound, the sum of field lengths below the cutoff is at most 131,072 bytes. The model assumes correct compiler accounting. [Protected-page checks](../../tests/slices.c) exercise the helper near all cutoffs. [Compiler tests](../../tests/slices.py) check direct calls, transitive calls, alternatives and loop back edges.

## What the programs did

The [generator](bounded_search.py) builds a program for each fixed count in each language. The first input byte must equal that count. Each program returns a 64-bit offset per field, or its width on a miss. All programs drop the separate byte comparison operation so the static count includes only the field searches. Metal Lang spells out the calls. C and Rust iterate over the validated fixed count. The independent oracle also covers malformed counts, uneven payloads, empty fields and byte values 0 and 255.

In the four-field process binaries, GCC 16.2.1 called `memchr` in a loop at 0x1325. Clang 23.1.5 issued four calls at 0x1532, 0x155d, 0x1580 and 0x15a3. Rust 1.99.0 unrolled its outer loop and used scalar byte comparisons at 0x19243, 0x19293, 0x192f4 and 0x19355. Metal Lang compared the remaining length at 0x1f2c. In the [instruction traces](history/bounded_search/trace.json), every process retained its startup CPUID. Of the 30 inputs, 24 previously needed three more CPUIDs and XGETBV. Six still did. Of the 18 inputs that skipped detection, 16 improved in prepared time.

The measurement base was [4e293a6](https://github.com/ParkerrDev/metal-lang/commit/4e293a6be7824ebff53fe5351edc910d06ccb376). The candidate added this compiler change. Both versions were also rebuilt on [1500da4](https://github.com/ParkerrDev/metal-lang/commit/1500da46b43e51952c128026ec7e3df85bdffa2e). All 12 measured Metal Lang executables and their traces matched the original receipts. Historical data keys use `Kern` for Metal Lang. The [trace checker](bounded_trace.py) verifies that only the operand and final checksum changed from the baseline in each pair.

Both compiler text sections grew by 35 bytes on the measurement base. The 1,005-byte helper stayed the same size. Process binaries for two, three and four fields stayed at 10,748, 10,984 and 11,080 bytes. Prepared binaries stayed at 11,054, 11,290 and 11,386 bytes. The [loop check](repeated_search.py) built 12 variable-loop images for two through 2,048 iterations. Every image was unchanged. Compile time and memory costs remain unmeasured.

## Program measurements

The [program archive](history/bounded_search/programs.json) includes the input and tool digests, complete measurements and host observations. Each cell counts faster / unresolved / slower for Metal Lang.

| Peer | Process | Prepared |
| --- | ---: | ---: |
| Prior Slop | 0 / 30 / 0 | 16 / 14 / 0 |
| GCC | 30 / 0 / 0 | 30 / 0 / 0 |
| Clang | 30 / 0 / 0 | 27 / 3 / 0 |
| Rust | 30 / 0 / 0 | 30 / 0 / 0 |

The table below gives prepared time divided by prior Metal Lang time. Lower is faster. Brackets show simultaneous 95% intervals within each count and schedule. The last row for each count tests a complete miss at the largest eligible SSE2 field width.

| Fields | Bytes per field | First hit | Schedule one | Schedule two |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 8,192 | 2,048 | 0.838 [0.804, 0.873] | 0.845 [0.806, 0.883] |
| 2 | 65,536 | Miss | 0.922 [0.865, 0.984] | 0.914 [0.879, 0.950] |
| 3 | 8,192 | 2,048 | 0.814 [0.748, 0.860] | 0.836 [0.783, 0.878] |
| 3 | 43,690 | Miss | 0.936 [0.891, 0.994] | 0.946 [0.901, 1.009] |
| 4 | 8,192 | 2,048 | 0.845 [0.804, 0.894] | 0.832 [0.776, 0.878] |
| 4 | 32,768 | Miss | 0.926 [0.888, 0.965] | 0.881 [0.822, 0.928] |

The [runner](two_fields.py) launched 147,000 processes across three counts, two seeds per count, ten inputs, two timing modes and five programs. Each schedule used five warmup blocks and 240 measured blocks. Each of the 120 program orders occurred twice per input. The [timer](measure.py) checks every exit and reply. Process time covers launch through exit. Prepared time includes start and completion signals. A direction needs agreement across both schedules and order-specific medians. The intervals use the wider bounds from resampling individual blocks and groups of six, across 80 comparisons per schedule.

## Helper costs

The [first helper run](history/bounded_search/helpers.csv) compared code extracted from the measured programs. Each sequence uses fresh Metal Lang dispatch state on warm data. Libc reuses its resolved implementation. The [harness](prefix_batches.c) checks every answer and includes those checks, indirect calls and loop overhead in the timer. Every helper search in a sequence uses the same warm field. Whole programs use separate fields.

There were 77 gains, 78 open comparisons and four losses against prior Metal Lang. All 60 conditions with a first hit or miss at or beyond 2,048 and a field width from 8,192 through the new limit improved. For two 8 KiB fields matching at 2,048, the geometric mean across placements and programs was 7.5% of prior Metal Lang time, still 1.44 times libc time. Libc won 146 conditions and 13 stayed open.

The [helper study](bounded_helpers.py) keeps the original code offsets within pages and swaps the helper positions. Both programs run both placements plus an identical-code control. Each schedule has six warmup blocks and 60 measured blocks. Each of six target orders occurs ten times. The analysis uses 112,000 paired bootstrap draws with simultaneous intervals across both peers and all 53 inputs for each count and placement. Both images and placements must agree. A resolved identical-code difference forces an open result.

## Does input order change the result?

The [order check](bounded_order.py) ran the same probes with the [original shuffle](history/bounded_search/shuffle.csv) and with [equal widths adjacent](history/bounded_search/group.csv) inside each block. Group order followed each width's first occurrence. Each row kept its alignments, target order and input. The process image ran the shuffle first and the prepared image ran the grouped version first. Each repeat flagged six conditions where the identical-code control showed a difference. Those conditions stayed open.

| Run | Against prior Slop | Against libc |
| --- | ---: | ---: |
| First run | 77 / 78 / 4 | 0 / 13 / 146 |
| Same shuffle | 71 / 84 / 4 | 0 / 17 / 142 |
| Grouped widths | 73 / 82 / 4 | 0 / 16 / 143 |
| Agreement in all three | 64 / 93 / 2 | 0 / 30 / 129 |

Of the 60 longer searches in the newly covered range, 57 improved in all three runs. Two losses also repeated in all three. The table includes every condition that lost against prior Metal Lang in any run. Each percentage is the increase in time from the geometric mean of four time ratios. An open cell means the timing controls or intervals did not resolve a direction.

| Fields | Width | First hit | First run | Same shuffle | Grouped widths |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 65,537 | 128 | 13.9% | 18.4% | 13.6% |
| 2 | 131,072 | 128 | 8.5% | Open | Open |
| 3 | 43,691 | 128 | 17.8% | Open | 18.0% |
| 3 | 131,072 | 128 | Open | 10.5% | Open |
| 4 | 32,769 | 128 | 23.3% | 19.8% | 21.1% |
| 4 | 32,769 | 2,048 | Open | 1.8% | Open |
| 4 | 131,072 | 128 | Open | Open | 11.2% |

The widths in all seven cases meet both versions' detection thresholds. The length branch has the same outcome in the two versions for each of these inputs. Grouping did not eliminate the two persistent losses. These runs do not isolate a cause. The program tests above used misses at these widths.

The [observations](history/bounded_search/order.json) for the [repeat samples](history/bounded_search/order.xz) show lower background activity than the initial runs. Median system CPU activity ranged from 1.6% to 7.7%. Throttle counters increased in 14 of 18 captures and 13 flagged I/O pressure.

## Do early matches slow the programs?

The [follow-up](bounded_edges.py) reused the 30 original binaries. It covered every field count, width and first hit that lost in any helper run. For each count, it tested the largest width below the cutoff, the cutoff itself and 131,072 bytes, each with a match at 128 and 2,048. These 18 conditions were chosen after the helper runs. They form a separate diagnostic set.

All seven helper losses **remained open** against prior Metal Lang in both program modes. The repeated two-field loss at 65,537 bytes had prepared time ratios of 0.982 [0.928, 1.033] and 1.002 [0.950, 1.075]. The repeated four-field loss at 32,769 bytes had ratios of 1.003 [0.951, 1.081] and 1.005 [0.929, 1.071]. These intervals still allow small slowdowns. The helper operated on the same warm field repeatedly. Programs read distinct fields and used a fixed packet offset of 37.

Only three prepared comparisons resolved against prior Metal Lang. In each case the first match was at 2,048 and the field width was one byte below the cutoff. Both schedules showed 12.4% to 15.7% less time.

| Fields | Width | Schedule one | Schedule two |
| ---: | ---: | ---: | ---: |
| 2 | 65,536 | 0.843 [0.784, 0.891] | 0.851 [0.787, 0.906] |
| 3 | 43,690 | 0.857 [0.823, 0.894] | 0.876 [0.826, 0.958] |
| 4 | 32,768 | 0.852 [0.811, 0.892] | 0.846 [0.804, 0.895] |

The [results](history/bounded_search/edges/programs.json) include QEMU execution counts for each process helper and a digest of counts by instruction offset. All 12 cases at or above the cutoff had matching digests across versions. In the three gains, Metal Lang executed more helper instructions but skipped three CPUID instructions. For four fields that was 2,496 instructions compared with 1,519 previously. Instruction counts alone cannot predict the cost of CPU detection.

| Peer | Process | Prepared |
| --- | ---: | ---: |
| Prior Slop | 0 / 18 / 0 | 3 / 15 / 0 |
| GCC | 18 / 0 / 0 | 18 / 0 / 0 |
| Clang | 18 / 0 / 0 | 12 / 6 / 0 |
| Rust | 18 / 0 / 0 | 9 / 9 / 0 |

The [samples](history/bounded_search/edges/samples.xz) cover 88,200 launches, including warmups. The same timing and order checks apply with 48 comparisons per count and schedule. All six captures flagged CPU pressure and rising throttle counters. One also flagged I/O pressure. Median system CPU activity ranged from 8.0% to 13.7% on the same host and power profile.

## Host and replay

The Intel Core i9-14900HX ran on AC power with the performance profile, timing on logical CPU 10. All 24 initial captures saw throttle counters increase. All six program captures and 17 of 18 helper captures flagged CPU pressure. Five program captures and six helper captures flagged I/O pressure. Median system CPU activity ranged from 12.9% to 29.0% across captures. GPU readings and process access were partial. Sampling can miss short-lived processes. Wall power and energy readings were unavailable. The [helper receipts](history/bounded_search/helpers.json) include numeric host observations.

Replay the [program samples](history/bounded_search/samples.xz) and [helper samples](history/bounded_search/helpers.xz) using Python and NumPy.

```sh
python3 -m evaluation.micro.bounded_search
python3 -m evaluation.micro.bounded_helpers
python3 -m evaluation.micro.bounded_order
python3 -m evaluation.micro.bounded_edges
python3 -m unittest evaluation.micro.test_bounded_search
```

To collect a new run, use this milestone and an extracted baseline in `$prior`. Select an available logical CPU and fresh directories on disk for `$work` and `$out`. Use the locked Rust dependencies offline.

```sh
make -C "$prior" -j1 slop-cross kern-cross
make -j1 slop-cross kern-cross
python3 -m evaluation.micro.bounded_search --collect "$cpu" --prior "$prior" --work "$work"
python3 -m evaluation.micro.bounded_helpers --collect "$cpu" --prior "$prior" --work "$work"
python3 -m evaluation.micro.bounded_search --export --prior "$prior" --work "$work" --archive "$out"
python3 -m evaluation.micro.bounded_trace --prior "$prior" --work "$work" --archive "$out"
python3 -m evaluation.micro.bounded_helpers --export --prior "$prior" --work "$work" --archive "$out"
python3 -m evaluation.micro.bounded_order --collect "$cpu" --work "$work" --archive "$out"
python3 -m evaluation.micro.bounded_order --export --work "$work" --archive "$out"
python3 -m evaluation.micro.bounded_edges --collect "$cpu" --work "$work" --archive "$out"
python3 -m evaluation.micro.bounded_edges --export --work "$work" --archive "$out"
```
