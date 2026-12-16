# Shortening the prefetch distance without changing the loop layout

**On the 981-byte records at a 1,024-byte stride, Metal Lang took 22.8% and 24.6% less time between markers than the 24-stride build.** It beat GCC C, Clang C and Rust on this input in both schedules. The ratios for complete processes against prior Metal Lang were 0.9909 and 0.9877. Both intervals included one.

The result extends to new layouts at the same stride. Of the 216 timed inputs, 13 improved against prior Metal Lang between markers, 203 remained unresolved and none clearly regressed. All 13 gains were at stride 1,024. We kept the shorter distance for those gains. The 16-stride build still lost to Clang C on three inputs. Process times beat the three external programs on all 216 inputs and stayed unresolved against prior Metal Lang throughout. These are development results on one laptop.

## What changed

The [previous study](prefix_hints.md) found a slowdown between markers at a 1,024-byte stride. Keeping that stride in short exploratory runs reproduced the problem with other record widths. We tried different hint instructions and distances, including a version that shortened the lead only for multiples of 1,024. We selected a fixed 16-stride lead for the full comparison. The new version has no additional branch, alignment test or stride-specific behavior.

The two Metal Lang executables each occupy 14,346 bytes. The [patch](history/lookahead.patch) changes one immediate at file offset 0x2870. The instruction at 0x286d multiplies the stride in R13 by 16 instead of 24. The only other differing bytes are in the trailing checksum. At 0x2887 the loop checks the last permitted start before executing the same four `prefetchnta` instructions. It still hints both endpoints of the first 24 bytes on each side, then uses the same [word selection](selected_word.md) and fallback.

On the measurement CPU, Linux reports 64 sets of 12 ways and 64-byte lines in the first-level data cache. A 1,024-byte step advances by 16 lines. Considering line numbers modulo 64, a fixed endpoint visits four residues before repeating. The two input buffers are 1 MiB apart and have the same residues. A shorter lead reduces the number of future records between the hint and the load. This pattern motivates testing neighboring strides. It does not establish where the processor placed a prefetched line, whether the request completed or the cause of a timing difference.

The [C and Rust programs](window_comparisons.py) use the same libraries and code as the previous run. We checked their executable hashes and disassembly. GCC calls `memcmp` at 0x13e8 and Clang at 0x154b. Rust makes the indirect call at 0x19f4f through the relocation at 0x5f070. The [earlier inspection](suffix_retry.md#what-the-binaries-do) identifies the host implementation. The experiment compares those programs as built.

## Original regression

Each entry gives the geometric mean of paired Metal Lang-to-peer time ratios and the adjusted interval for that schedule. The earlier regression compared 24 strides with an older two-hint loop. This experiment directly compares 16 and 24 strides with four hints. It cannot combine the estimates from separate experiments into a measured comparison with the older loop.

| Clock | Peer | Schedule 1 | Schedule 2 | Result |
| --- | --- | ---: | ---: | --- |
| Markers | Prior Slop | 0.7719 [0.7427, 0.8008] | 0.7544 [0.6748, 0.8007] | faster |
| Markers | GCC C | 0.7763 [0.7462, 0.8083] | 0.7656 [0.7283, 0.8006] | faster |
| Markers | Clang C | 0.7824 [0.7502, 0.8167] | 0.7762 [0.7388, 0.8099] | faster |
| Markers | Rust | 0.7951 [0.7615, 0.8287] | 0.8326 [0.7922, 0.8744] | faster |
| Process | Prior Slop | 0.9909 [0.9791, 1.0037] | 0.9877 [0.9649, 1.0005] | open |
| Process | GCC C | 0.7754 [0.7657, 0.7861] | 0.7828 [0.7747, 0.7912] | faster |
| Process | Clang C | 0.7685 [0.7588, 0.7790] | 0.7732 [0.7552, 0.7834] | faster |
| Process | Rust | 0.7094 [0.7010, 0.7187] | 0.7115 [0.6964, 0.7200] | faster |

## Between the markers

Read the counts in order as **faster / unresolved / slower** for Metal Lang against the named peer. A joint win requires a win over all three external programs. A single external win counts as a joint loss. Other joint comparisons stay unresolved. The median columns give each input and schedule equal weight.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Earlier stride cases | 1 / 31 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 31 / 1 / 0 | 31 / 1 / 0 | 0.9955 |
| Packed and alternating | 0 / 24 / 0 | 24 / 0 / 0 | 20 / 3 / 1 | 14 / 10 / 0 | 10 / 13 / 1 | 1.0003 |
| All 64 starts | 0 / 64 / 0 | 56 / 8 / 0 | 45 / 19 / 0 | 31 / 33 / 0 | 18 / 46 / 0 | 0.9989 |
| Around 1,024 | 12 / 36 / 0 | 39 / 9 / 0 | 31 / 15 / 2 | 38 / 10 / 0 | 29 / 17 / 2 | 0.9893 |
| Around 2,048 | 0 / 48 / 0 | 47 / 1 / 0 | 40 / 8 / 0 | 37 / 11 / 0 | 35 / 13 / 0 | 0.9970 |

The [fixed protocol](lookahead.md) specifies the two new groups. Each row below includes 12 layouts from four widths and three starting positions. The three starts place Metal Lang's initial 24 bytes within a line, over the boundary only for the third word, or over the boundary for the first load. At strides 16 bytes either side of the center, the placement rotates after that first record.

| Stride | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,008 | 0 / 12 / 0 | 11 / 1 / 0 | 11 / 1 / 0 | 10 / 2 / 0 | 9 / 3 / 0 | 0.9931 |
| 1,024 | 12 / 0 / 0 | 8 / 4 / 0 | 4 / 8 / 0 | 8 / 4 / 0 | 4 / 8 / 0 | 0.8060 |
| 1,040 | 0 / 12 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 0.9924 |
| 1,088 | 0 / 12 / 0 | 8 / 4 / 0 | 4 / 6 / 2 | 8 / 4 / 0 | 4 / 6 / 2 | 0.9974 |
| 2,032 | 0 / 12 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 0.9983 |
| 2,048 | 0 / 12 / 0 | 11 / 1 / 0 | 4 / 8 / 0 | 2 / 10 / 0 | 0 / 12 / 0 | 0.9975 |
| 2,064 | 0 / 12 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 0.9942 |
| 2,112 | 0 / 12 / 0 | 12 / 0 / 0 | 12 / 0 / 0 | 11 / 1 / 0 | 11 / 1 / 0 | 0.9981 |

All 12 new layouts at stride 1,024 improved between markers. The median ratio against prior Metal Lang was 0.8060, or 19.4% less time. None of the 36 layouts at 1,008, 1,040 or 1,088 had a clear change against prior Metal Lang. At stride 1,088, Clang beat Metal Lang on the 701-byte and 989-byte records at start 27. For that start, the Clang buffers put bytes 0 through 31 in one line. Metal Lang's third word extends into the next line.

The 48 layouts around 2,048 show no clear change against prior Metal Lang. Each has 384 records, compared with 960 in the first group. The results give no basis for assuming that every power-of-two stride benefits. The counts at the center of the second group also show the gap between beating each peer occasionally and beating all three together. None of the 12 inputs at 2,048 cleared the joint criterion between markers.

## Complete processes

These durations cover launch through exit on the same observations. The marker clock includes the start handshake. It omits the initial copies and other process work. An improvement inside the markers can be small compared with the variation in total time.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Earlier stride cases | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 0.9995 |
| Packed and alternating | 0 / 24 / 0 | 24 / 0 / 0 | 24 / 0 / 0 | 24 / 0 / 0 | 24 / 0 / 0 | 1.0004 |
| All 64 starts | 0 / 64 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 1.0000 |
| Around 1,024 | 0 / 48 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 0.9994 |
| Around 2,048 | 0 / 48 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 1.0007 |

## All slower results

| Clock | Study | Input | Reference | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | ---: | ---: |
| Markers | early | 211-packed-29 | Clang C | 1.0753 [1.0292, 1.1200] | 1.0854 [1.0493, 1.1192] |
| Markers | near | 701-step-1088-27 | Clang C | 1.1191 [1.0450, 1.2241] | 1.0719 [1.0097, 1.1503] |
| Markers | near | 989-step-1088-27 | Clang C | 1.1406 [1.0705, 1.2159] | 1.0702 [1.0138, 1.1356] |

## Which cases reached this instruction

The [trace check](lookahead_trace.py) ran both Metal Lang executables on all 400 earlier record inputs and all 96 additional inputs under QEMU. It checked the replies and markers, the multiplier bytes, cursor, guard operands and instruction sequence through the first demand load. The [recorded counts](history/lookahead/traces.json) use one hint group for the four hints on a future record. A null row means the compact guard did not run.

Both builds reached this loop on the same 120 earlier cases and all 96 new ones. They compared 272,267 records in the loop apiece after the initial samples. The earlier build issued 267,083 hint groups and the new build issued 268,811. A shorter lead means eight fewer records at the end of each batch skip the hints. That adds 6,912 hint instructions over one pass through the timed inputs. The remaining 280 earlier inputs did not reach the compact loop. Their replies were checked and they contribute no timings.

The [Lean model](../../proofs/ByteOrder.lean) now proves the guard and bounds for any lookahead up to 256 strides. It also proves the cutoff for an arbitrary lead and a final partial stride. On these full compact scans, the final 16 records issue no hints with the new build. The proofs concern arithmetic and the trace concerns execution. Neither establishes a hardware cache hit.

## Resident memory

In a separate run, the [memory sampler](lookahead_memory.py) used the [marker launcher](marker_memory.md) to read each child's `smaps_rollup` while it waited at ready and again at done. It checked every reply. Each of two schedules used five cyclic rotations of a shuffled program order for each input. That balances launch positions, leaving some pairs of consecutive launches untested. The [10,800 executions](history/lookahead/memory.xz) are separate from the timing samples.

RSS counts resident pages. PSS weights shared pages by the number of processes sharing them. Private memory adds the private clean and dirty pages. Each number in KiB below is the median of the 432 per-input, per-schedule medians. These snapshots cannot establish peak memory.

| Program | Ready RSS | Done RSS | Ready PSS | Done PSS | Ready private | Done private |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Slop | 3,936 | 3,940 | 3,936 | 3,940 | 3,936 | 3,940 |
| Prior Slop | 3,936 | 3,940 | 3,936 | 3,940 | 3,936 | 3,940 |
| GCC C | 5,556 | 5,560 | 4,012 | 4,016 | 4,008 | 4,012 |
| Clang C | 5,552 | 5,556 | 4,008 | 4,012 | 4,004 | 4,008 |
| Rust | 6,272 | 6,272 | 4,377 | 4,377 | 4,372 | 4,372 |

For each peer, counts give **lower / identical / higher / mixed**. A direction requires both schedules to agree. These are descriptive comparisons of sample medians with no statistical verdict.

| Marker | Reference | RSS | PSS | Private |
| --- | --- | ---: | ---: | ---: |
| Ready | Prior Slop | 14 / 68 / 6 / 128 | 14 / 68 / 6 / 128 | 14 / 68 / 6 / 128 |
| Ready | GCC C | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 |
| Ready | Clang C | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 |
| Ready | Rust | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 |
| Done | Prior Slop | 14 / 68 / 6 / 128 | 14 / 68 / 6 / 128 | 14 / 68 / 6 / 128 |
| Done | GCC C | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 |
| Done | Clang C | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 |
| Done | Rust | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 | 216 / 0 / 0 / 0 |

The two Metal Lang builds had the same aggregate median at both markers. The differences within an input and schedule ranged from 4 KiB less to 8 KiB more for the new build. There is no consistent memory gain against prior Metal Lang. Across the external programs, the smallest median differences at done favored Metal Lang by 1,612 KiB of RSS, 67 KiB of PSS and 64 KiB of private memory. Those are separate minima. We did not use the launcher's high-water mark because it can include memory inherited from the parent.

## Measurement limits

The [programs, seeds and decision rule](lookahead.md) were published at `495ae9a` before timing the new 96 inputs. The other 120 had been used in development. Each case used five warmup blocks followed by 240 measured blocks for each of two schedules. Every one of the 120 launch permutations occurs twice per measured schedule. All five programs ran in each block, giving 518,400 measured executions and 10,800 warmups. Status and every reply were checked.

The [paired estimator](two_fields.py) uses the envelope of simultaneous 95% intervals from individual blocks and groups of six consecutive blocks. The adjustment covers all case and peer comparisons within one group, clock and schedule. It does not span all studies or exploratory choices. Both intervals and both launch-order medians must favor the same program in both schedules. Unresolved results cannot establish equality.

The [ten timing captures](history/lookahead/hosts.json) contain 744 readings with a nominal one-second interval. The machine reported AC power and the performance profile throughout. Every capture recorded CPU pressure above 5% and a rise in a throttle counter. Four reported I/O pressure above 5%. Median CPU utilization across captures ranged from 6.6% to 21.0%. Both separate memory captures also reported the CPU warnings. Other checks shared logical CPU 6 with the observer. The programs ran at low priority on logical CPU 10.

Smallest observed clock steps ranged from 26 to 32 ns. They do not bound measurement error. The counters cannot assign throttling to this program. Process and GPU data were partial, short processes can escape sampling, energy counters were incomplete and no wall power meter was available. Independent replication, sustained use, energy and performance on other machines remain open.

## Replay and reproduce

Recompute both clocks from the [raw archives](history/lookahead/receipts.json) and rebuild the tables from the reports. Use Python and NumPy from the checkout root. The replay also supports `--clock markers` and `--clock process` separately.

```sh
export OPENBLAS_NUM_THREADS=1
python3 -B -m evaluation.micro.lookahead_replay
python3 -B -m evaluation.micro.lookahead_tables
python3 -B -m evaluation.micro.lookahead_memory
```

For a new measurement, set `CPU` to an available logical CPU and leave another available for observation. Use Linux x86-64 with GCC, Clang, Rust, the Metal Lang build tools and the [recorded build versions](history/lookahead/stride.json). The runner requires matching executable hashes for this exact comparison. The instruction check needs `qemu-x86_64-static` with instruction logging.

```sh
set -eu
repo=$PWD
mkdir -p build
d=$(mktemp -d "$PWD/build/lookahead.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 52b1895 | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/lookahead.patch
git archive 495ae9a evaluation/micro/lookahead.py | tar -xf - -C "$d/current"
make -j1 -C "$d/prior" slop slop-cross
make -j1 -C "$d/current" slop slop-cross
cd "$d/current"
out="$PWD/build/run"
for group in stride early sweep near far
do
    python3 -B -m evaluation.micro.lookahead "$out" "$group" --prior "$d/prior/slop-cross" --collect "$CPU"
done
cd "$repo"
python3 -B -m evaluation.micro.lookahead_replay --export "$out" "$out/export"
python3 -B -m evaluation.micro.lookahead_trace "$out/stride/prepared"
python3 -B -m evaluation.micro.lookahead_memory --collect "$out/stride/prepared" "$d/residency" --cpu "$CPU"
```

The trace command checks the saved counts. Add `--export` and redirect output to a fresh file to save a local copy.
