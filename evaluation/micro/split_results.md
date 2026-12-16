# When only the third word needs another cache line

Metal Lang spent less time between markers than its previous build on **13 of 280 inputs**. The remaining 267 were unresolved. All 13 gains occurred on the 52 inputs where the new probe ran. The median ratio over all inputs and schedules was 0.9982. Against GCC C, Clang C and Rust together, Metal Lang won 173, left 101 unresolved and lost six, all to Clang. From launch through exit Metal Lang beat all three on every packet. No process time difference against prior Metal Lang cleared the decision rule.

## What changed

The [window implementations](window_comparisons.py) compare the same packet in order and return one byte per pair. The disassembly shows calls to `memcmp` in the measured binaries at 0x13e8 in GCC C, 0x154b in Clang C and 0x19f4f in Rust. The three executable hashes and libc match the [earlier disassembly](suffix_retry.md#what-the-binaries-do). The AVX2 routine on this host can decide the order from the first 32 bytes. Clang places both buffers on a 64-byte boundary. Metal Lang starts each buffer 16 bytes into a line. On the [211-byte case](input_results.md), start 29 puts Clang's first 32 bytes at positions 29 through 60. Metal Lang's first 16 bytes are at 45 through 60. Its next eight span two lines.

The [x86-64 patch](history/split_hints.patch) keeps the first pair of prefetch hints 16 records ahead. It changes the second pair only when the first 16 bytes fit, byte 23 crosses the line, both buffers have matching line offsets, the stride preserves the alignment and the sample saw a mismatch in the first 16 bytes. All of the existing compact loop conditions still apply. At file offset 0x2917 two SSE2 loads compare the first 16 bytes five records ahead. On a mismatch the conditional move at 0x292f selects byte zero of that future record for the hint. On a match it selects byte 23. No result uses those loaded bytes. Other layouts still request byte 23 at distance 16.

The [protocol](split_hints.md) describes the pilots behind the five-record distance and guards. Reading ahead can cost more than it saves. The executable grew from 14,346 to 14,410 bytes and the loop moved. Timing the patch cannot isolate any one instruction, cache event or alignment effect.

## Three earlier losses to Clang

The [last distance study](lookahead_results.md) reported three losses between markers. These are fresh ratios on those same packets. Each row gives Metal Lang time divided by reference time with simultaneous intervals. Smaller favors Metal Lang. “Open” includes conflicting schedules.

| Earlier loss | Reference | Schedule 1 | Schedule 2 | Result |
| --- | --- | ---: | ---: | --- |
| 211-packed-29 | Prior Slop | 0.8465 [0.8052, 0.8935] | 0.8472 [0.8166, 0.8788] | faster |
| 211-packed-29 | Clang C | 0.9358 [0.8849, 0.9841] | 1.0313 [0.9720, 1.0796] | open |
| 701-step-1088-27 | Prior Slop | 0.9606 [0.9091, 1.0287] | 0.9344 [0.8823, 0.9884] | open |
| 701-step-1088-27 | Clang C | 1.0966 [1.0129, 1.1820] | 0.8791 [0.8127, 0.9358] | open |
| 989-step-1088-27 | Prior Slop | 0.9692 [0.9215, 1.0201] | 0.9388 [0.8842, 0.9975] | open |
| 989-step-1088-27 | Clang C | 1.0870 [1.0068, 1.1543] | 0.8981 [0.8279, 0.9611] | open |

On the 701-byte and 989-byte inputs the two schedules favor opposite programs. On 211 bytes one favors Metal Lang and one is inconclusive. None clears the rule against Clang. Across the 216 repeated inputs the joint count went from 123 wins, 90 unresolved and three losses to 119 wins, 97 unresolved and zero losses. Six earlier wins became unresolved and two earlier unresolved results became wins. These are separate studies with different schedules and system load. Use the paired comparison with prior Metal Lang within the new run to assess the patch.

## Between the markers

Counts are **faster / unresolved / slower** against the named program. A joint win requires beating all three external builds. Losing to any one counts as a joint loss. The last column is the median of per-input, per-schedule ratios. The probe rows regroup the same inputs by the [observed instruction path](history/split_hints/traces.json).

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Packed and alternating | 2 / 22 / 0 | 14 / 10 / 0 | 12 / 12 / 0 | 14 / 10 / 0 | 9 / 15 / 0 | 1.0001 |
| Around 1,024 | 1 / 47 / 0 | 41 / 7 / 0 | 32 / 16 / 0 | 38 / 10 / 0 | 30 / 18 / 0 | 0.9972 |
| Around 2,048 | 0 / 48 / 0 | 48 / 0 / 0 | 43 / 5 / 0 | 39 / 9 / 0 | 35 / 13 / 0 | 0.9947 |
| Earlier strides | 0 / 32 / 0 | 31 / 1 / 0 | 32 / 0 / 0 | 31 / 1 / 0 | 30 / 2 / 0 | 1.0026 |
| All 64 starts | 0 / 64 / 0 | 31 / 33 / 0 | 31 / 33 / 0 | 31 / 33 / 0 | 15 / 49 / 0 | 1.0000 |
| New short records | 10 / 22 / 0 | 32 / 0 / 0 | 22 / 4 / 6 | 32 / 0 / 0 | 22 / 4 / 6 | 0.9917 |
| New long records | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 1.0041 |
| Earlier, probe on | 3 / 25 / 0 | 28 / 0 / 0 | 4 / 24 / 0 | 28 / 0 / 0 | 4 / 24 / 0 | 0.9668 |
| Earlier, probe off | 0 / 188 / 0 | 137 / 51 / 0 | 146 / 42 / 0 | 125 / 63 / 0 | 115 / 73 / 0 | 1.0008 |
| New, probe on | 10 / 14 / 0 | 24 / 0 / 0 | 18 / 4 / 2 | 24 / 0 / 0 | 18 / 4 / 2 | 0.9627 |
| New, probe off | 0 / 40 / 0 | 40 / 0 / 0 | 36 / 0 / 4 | 40 / 0 / 0 | 36 / 0 / 4 | 1.0039 |
| All inputs | 13 / 267 / 0 | 229 / 51 / 0 | 204 / 70 / 6 | 217 / 63 / 0 | 173 / 101 / 6 | 0.9982 |

## Inputs reserved for the guard

The last 64 layouts vary the frequency of first differences in bytes 16 through 23. Each row includes two starts and four widths. Starts 25 and 32 put Metal Lang at either endpoint of the allowed range. Starts 24 and 33 sit just outside it. When all differences occur in the third word the sample keeps the probe off at every start.

| Differences in third word | Starts | Probe cases | Prior Slop | Median vs prior |
| --- | --- | ---: | ---: | ---: |
| None | 24 and 33 | 0 | 0 / 8 / 0 | 1.0028 |
| None | 25 and 32 | 8 | 4 / 4 / 0 | 0.8515 |
| One third | 24 and 33 | 0 | 0 / 8 / 0 | 1.0070 |
| One third | 25 and 32 | 8 | 4 / 4 / 0 | 0.9180 |
| Two thirds | 24 and 33 | 0 | 0 / 8 / 0 | 1.0021 |
| Two thirds | 25 and 32 | 8 | 2 / 6 / 0 | 0.9895 |
| All | 24 and 33 | 0 | 0 / 8 / 0 | 0.9981 |
| All | 25 and 32 | 0 | 0 / 8 / 0 | 1.0057 |

On the 153-byte records at start 25 with no differences in the third word, the two ratios were 0.683 and 0.682 against prior Metal Lang. Ten of the 32 new short inputs improved. Four of the six losses to Clang occurred when the guard disabled the probe because every mismatch came in the third word. The other two were 283-byte records with two thirds in the third word. All 32 new long cases beat the three external programs. None resolved against prior Metal Lang.

## Launch through exit

These intervals use the same runs. The process clock includes input, startup, output and teardown. The shorter clock includes the start handshake and the comparison loop.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Packed and alternating | 0 / 24 / 0 | 24 / 0 / 0 | 24 / 0 / 0 | 24 / 0 / 0 | 24 / 0 / 0 | 0.9996 |
| Around 1,024 | 0 / 48 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 1.0002 |
| Around 2,048 | 0 / 48 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 0.9995 |
| Earlier strides | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 0.9998 |
| All 64 starts | 0 / 64 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 1.0004 |
| New short records | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 0.9996 |
| New long records | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 0.9999 |
| Earlier, probe on | 0 / 28 / 0 | 28 / 0 / 0 | 28 / 0 / 0 | 28 / 0 / 0 | 28 / 0 / 0 | 0.9999 |
| Earlier, probe off | 0 / 188 / 0 | 188 / 0 / 0 | 188 / 0 / 0 | 188 / 0 / 0 | 188 / 0 / 0 | 1.0000 |
| New, probe on | 0 / 24 / 0 | 24 / 0 / 0 | 24 / 0 / 0 | 24 / 0 / 0 | 24 / 0 / 0 | 0.9994 |
| New, probe off | 0 / 40 / 0 | 40 / 0 / 0 | 40 / 0 / 0 | 40 / 0 / 0 | 40 / 0 / 0 | 1.0000 |
| All inputs | 0 / 280 / 0 | 280 / 0 / 0 | 280 / 0 / 0 | 280 / 0 / 0 | 280 / 0 / 0 | 0.9999 |

Both Metal Lang builds already performed the input work with [page-aligned storage](input_results.md). The process median ratio of 0.9999 gives no evidence that this patch improved the whole task. The five executable files measured 14,410 bytes for Metal Lang, 14,346 for prior Metal Lang, 16,712 for GCC C, 16,736 for Clang C and 526,920 for Rust. File sizes include different runtime and linking choices.

## All slower results

| Clock | Study | Input | Reference | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | ---: | ---: |
| Markers | short | 153-late3-25 | Clang C | 1.0692 [1.0182, 1.1245] | 1.0545 [1.0168, 1.0968] |
| Markers | short | 153-late3-32 | Clang C | 1.0675 [1.0185, 1.1151] | 1.0681 [1.0329, 1.1071] |
| Markers | short | 283-late2-25 | Clang C | 1.1181 [1.0625, 1.1827] | 1.0660 [1.0239, 1.1077] |
| Markers | short | 283-late2-32 | Clang C | 1.1172 [1.0595, 1.1803] | 1.0680 [1.0088, 1.1323] |
| Markers | short | 283-late3-25 | Clang C | 1.1710 [1.1020, 1.2410] | 1.1247 [1.0727, 1.1802] |
| Markers | short | 283-late3-32 | Clang C | 1.1417 [1.0829, 1.2012] | 1.1151 [1.0701, 1.1591] |

## Correctness and instruction coverage

[Instruction traces](history/split_hints/traces.json) covered 446,987 pairs of second hints per executable on all 280 packets. Metal Lang used the extra two loads on 95,871 visits across 52 inputs. It selected byte zero 63,821 times and byte 23 on the remaining 32,050 probes. For each active visit this costs two additional 16-byte loads. The last 16 comparisons never used those loads. Both executables returned the expected bytes and markers on every packet.

The [trace checker](split_trace.py) verifies the executable hashes and instruction bytes, then checks the cursor, operands, displacement and loop bound at the second hint on every visit. It compares the lane choices with the packet bytes. This checks addresses. QEMU cannot show whether a native prefetch filled a cache line, saved a miss or reduced energy use.

The [Lean model](../../proofs/ByteOrder.lean) bounds both reads, the possible displacements and the hint addresses, characterizes the alignment guard and proves the mask test. It assumes the instruction semantics. The [alias test](../../tests/optimized.py) changes a future comparison after its probe. An additional QEMU check on that test showed both inputs at offset 41 in a line and 272 visits to the second hint. Only record 59 requested byte 23. Record 63 then overwrote the first byte of record 64. The final comparison must observe the write, including on the baseline CPU without AVX. The [overlapping window check](hint_trace.py) also ran all five programs on 480 additional inputs with 158,640 answers per executable.

## Compilation and resident memory

The [separate cost run](split_costs.py) rebuilt the same source with each compiler. Each schedule ran both orders once to warm up, then ran 240 paired blocks with balanced order. The clock covers launching the compiler through exit. Every output matched the pinned executable hash. These two schedules were separate from the runtime study.

| Compiler times | Schedule 1 | Schedule 2 | Result |
| --- | ---: | ---: | --- |
| Slop / prior Slop | 0.9951 [0.9879, 1.0024] | 0.9960 [0.9767, 1.0190] | open |

Both intervals include parity. The two median build times for Metal Lang were 1.331 ms and 1.310 ms. The prior compiler took 1.330 ms and 1.314 ms. Both cost schedules reported CPU pressure and rising throttle counters.

The [memory snapshots](history/split_hints/costs.xz) cover 14,000 additional runs of the five programs. The first table gives medians in KiB across inputs and schedules after taking five samples per program and input in each schedule. RSS counts resident pages. PSS apportions shared pages. Private includes private clean and dirty pages.

| Program | Ready RSS | Done RSS | Ready PSS | Done PSS | Ready private | Done private |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Slop | 3,936 | 3,940 | 3,936 | 3,940 | 3,936 | 3,940 |
| Prior Slop | 3,936 | 3,940 | 3,936 | 3,940 | 3,936 | 3,940 |
| GCC C | 5,556 | 5,560 | 4,012 | 4,016 | 4,008 | 4,012 |
| Clang C | 5,552 | 5,556 | 4,008 | 4,012 | 4,004 | 4,008 |
| Rust | 6,268 | 6,268 | 4,377 | 4,377 | 4,372 | 4,372 |

Counts below are **lower / equal / higher / mixed** for Metal Lang. Lower or higher requires agreement between the two schedules. Equal requires exact equality of the per-input medians in both.

| Marker | Reference | RSS | PSS | Private |
| --- | --- | ---: | ---: | ---: |
| Ready | Prior Slop | 12 / 86 / 12 / 170 | 12 / 86 / 12 / 170 | 12 / 86 / 12 / 170 |
| Ready | GCC C | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 |
| Ready | Clang C | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 |
| Ready | Rust | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 |
| Done | Prior Slop | 12 / 86 / 12 / 170 | 12 / 86 / 12 / 170 | 12 / 86 / 12 / 170 |
| Done | GCC C | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 |
| Done | Clang C | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 |
| Done | Rust | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 | 280 / 0 / 0 / 0 |

Metal Lang used fewer resident, proportional and private KiB than all three external programs on every input in both schedules. The overall medians matched prior Metal Lang. Per input, 12 resident medians were higher in both schedules and 12 were lower in both. Per-schedule differences ranged from 4 KiB less to 8 KiB more. The two snapshots do not bound peak memory.

## Measurement limits

The [pinned plan](split_hints.md) fixes seven groups and two randomized schedules per group. In each schedule five warmup blocks precede 240 measured blocks. Each of the 120 orders appears twice after warmup. All 686,000 launches including warmups checked the status and complete reply. The [estimator](two_fields.py) uses paired log ratios with simultaneous 95% intervals within each group, schedule and clock. It takes the envelope across resampling individual blocks and groups of six. Both order medians and both schedules' intervals must clear parity for a decision. This does not give a single simultaneous guarantee over all seven groups or both clocks.

The [observer summaries](history/split_hints/hosts.json) show AC power and the performance profile. Programs ran on CPU 10 and the observer on CPU 6. All 14 schedules reported CPU pressure and rising throttle counters. Eight also flagged I/O pressure and three flagged memory pressure. Median system CPU utilization ranged from 7.9% to 21.5%. Compilation and testing continued on the shared host. Process and GPU visibility was partial. The one-second sampling interval misses short-lived jobs. Energy counters and wall power were unavailable. The intervals cannot account for all changes in host load.

The first 216 inputs repeat earlier work. Pilots informed the design. The final 64 inputs were timed after [the protocol commit](https://github.com/ParkerrDev/metal-lang/commit/0b1271d5ef5f937bf00a9038a2775af2479ec4ef). All groups ran on the same exploration machine. Independent evaluation, other CPUs, peak memory, broader compilation workloads and energy remain open. Earlier untimed or losing cases outside these groups keep their earlier status.

## Reproduction

Replay the [saved observations](history/split_hints/receipts.json) and regenerate the tables from the repository root with Python and NumPy.

```sh
export OPENBLAS_NUM_THREADS=1
python3 -B -m evaluation.micro.lookahead_replay --split-hints
python3 -B -m evaluation.micro.split_costs
python3 -B -m evaluation.micro.split_tables
python3 -B -m unittest evaluation.micro.test_split_hints evaluation.micro.test_split_results
```

For a fresh measurement use Linux x86-64, the [recorded compilers and libc](history/split_hints/early.json) and QEMU user mode with instruction logging. Choose an available logical CPU in `CPU` and leave a second CPU for observation. The [runner](split_hints.py) checks each executable before measurement. The archive retains the original `Kern` data key for Metal Lang and `Prior` for the preceding build.

```sh
set -eu
repo=$PWD
mkdir -p build
d=$(mktemp -d "$PWD/build/split.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 0b1271d | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/split_hints.patch
make -j1 -C "$d/prior" slop slop-cross
make -j1 -C "$d/current" slop slop-cross
cd "$d/current"
out="$PWD/build/run"
for group in early near far stride sweep short long
do
    python3 -B -m evaluation.micro.split_hints "$out" "$group" --prior "$d/prior/slop-cross" --collect "$CPU"
done
cd "$repo"
python3 -B -m evaluation.micro.lookahead_replay --split-hints --export "$out" "$out/export"
python3 -B -m evaluation.micro.split_costs --collect "$d/costs" "$out/early/prepared" "$d/prior/slop-cross" "$d/current/slop-cross" --cpu "$CPU"
python3 -B -m evaluation.micro.split_trace "$out/early/prepared"
python3 -B -m evaluation.micro.hint_trace --overlap "$out/early/prepared"
```
