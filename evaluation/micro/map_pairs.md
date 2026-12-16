# Two-slot map lookups and high-word loads on x86-64

Metal Lang recovered the [previous regression](map_scalar.md) on groups of 33 colliding keys. Across six schedules it used **11.0% to 11.8% less prepared time** and **9.3% to 10.4% less time from launch through exit** than `b4651d2`. Against the version before the regression, it used 7.7% to 8.3% less prepared time and 6.5% to 7.3% less process time.

On the 37 map inputs, Metal Lang finished earlier than Clang, GCC and Rust from launch through exit on every input. Clang still won two prepared comparisons. Both Metal Lang programs grew by 40 bytes. These are local measurements on one laptop.

## What changed in the executable

The [Metal Lang task](kernels.kn) inserts the rows in order, looks up two keys per row and returns each hit flag and value. The [C source](kernels.c) keeps a presence byte, key and value in a 12-byte slot. In Clang's process image the load at 0x1e22 fetches both queries. The first loop compares at 0x1e40, advances at 0x1e45, masks at 0x1e48 and checks presence at 0x1e53. Clang writes the result at 0x1e63 and 0x1e6a and shifts out the second query at 0x1e6f. [Rust](../../bench/rust/src/bin/micro.rs) uses optional pairs and limits the search by table length. Metal Lang stores eight bytes per slot, tracks key zero separately and uses a high word to distinguish a miss from every possible 32-bit value. See the [source and image hashes](history/map_pairs/programs.json) for the exact builds.

Metal Lang already splits the circular search at the end of the table, avoiding a mask on every step. The [previous loop](map_scalar.md) compared the next index with the end at 0xdc4 and could branch back after each mismatch. In the [new loop](../../native/task/runtime.s), a nonzero mismatch computes a second index at 0xdc2 and checks it at 0xdc6 *before* reading the slot. After two nonzero mismatches the loop advances at 0xdda. A zero in either position still requires checking the tag. If that slot holds key zero, the search advances one step from there. The code keeps the old path for an undisplaced table and the direct tag lookup for a zero query.

A second change applies to ordinary expressions. When the complete right operand reads a saved 64-bit value and shifts it right by 32, the [x86-64 compiler](../../src/task_expr.s) reads just the high word and extends it according to the shift. The previous process loaded eight bytes at 0xeae and shifted at 0xeb5. The new one uses `movsxd rcx,[rbp-0x24]` at 0xede and keeps the consuming arithmetic's overflow branch at 0xee8. A logical shift uses `mov ecx` to clear the upper bits. An adjusted displacement outside signed 32-bit range keeps the old sequence.

The [Lean model](../../proofs/DirectMap.lean) covers probe order, the bound on the second index, both extensions and the adjusted frame address. It does not verify the executable. A pilot failed a range test when a numeric assembly label captured the branch for an oversized key. The final code uses a unique label per expansion and a named error target. [Guarded tables](../../tests/maps.c) check the wide-key error, individual reads and whole batches against expected answers as chains grow. [Expression tests](../../tests/direct_map.py) cover shifts by 31, 32 and 33, extreme values and checked arithmetic.

## How to read the comparison

The [collector](map_pairs.py) builds the following five compilers with the same task source. `Prior` uses `b4651d2`. `Pair` adds just the runtime change to Prior and `High` adds just the compiler change. `Metal Lang` combines both. `Earlier` uses `4ededf6`, before the [previous study](map_scalar.md) found a slowdown at 33 colliding keys. `Check` is a byte-identical copy of Metal Lang. The three peers, both baselines and both batch images match the previous study. The measured Metal Lang programs use `--io --no-solver --target x86_64 --opt`. GCC 16.2.1 and Clang 23.1.5 use C17 and `-O3`. Rust 1.99.0 uses the locked release build. Representation, allocation, initialization and code placement can all affect these comparisons.

Each cell counts **lower / unresolved / higher** values for the combined Metal Lang build against the named program. The last three columns cover whole processes. The [report test](test_map_pairs.py) checks these totals against the [table](history/map_pairs/comparisons.csv) and [memory readings](history/map_pairs/resources.json).

| Inputs | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Prior | 10 / 27 / 0 | 9 / 28 / 0 | 13 / 1 / 23 | 0 / 37 / 0 | 0 / 37 / 0 |
| Map | Earlier | 35 / 2 / 0 | 33 / 4 / 0 | 36 / 1 / 0 | 0 / 37 / 0 | 0 / 37 / 0 |
| Map | Pair | 0 / 37 / 0 | 0 / 37 / 0 | 36 / 1 / 0 | 0 / 37 / 0 | 0 / 37 / 0 |
| Map | High | 12 / 25 / 0 | 9 / 28 / 0 | 0 / 1 / 36 | 0 / 37 / 0 | 0 / 37 / 0 |
| Map | Clang | 33 / 2 / 2 | 37 / 0 / 0 | 3 / 1 / 33 | 0 / 37 / 0 | 37 / 0 / 0 |
| Map | GCC | 36 / 1 / 0 | 37 / 0 / 0 | 7 / 1 / 29 | 0 / 37 / 0 | 37 / 0 / 0 |
| Map | Rust | 37 / 0 / 0 | 37 / 0 / 0 | 20 / 1 / 16 | 7 / 30 / 0 | 37 / 0 / 0 |
| Other | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Pair | 0 / 14 / 0 | 0 / 14 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | High | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Clang | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Rust | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

The wins over Prior in both modes were groups of 30, 31, 32, 33, 34, 63, 64 and 65 plus wraparound. Groups of 15 improved only in prepared time. The comparison with Pair alone never resolved on time. Against High alone, the combination saved time in both modes on the same nine inputs. These comparisons support the two-slot loop for longer chains. They do not isolate branch behavior from instruction placement.

Each ratio below divides Metal Lang's time by its peer's time. The bracketed range spans the lowest lower bound to the highest upper bound across schedules. It is not a pooled interval.

| Input | Compared with | Prepared ratios | Interval endpoints |
| --- | --- | ---: | ---: |
| 2 keys per group | Prior | 0.995 to 1.000 | [0.978, 1.022] |
| 32 keys per group | Prior | 0.909 to 0.912 | [0.890, 0.929] |
| 33 keys per group | Prior | 0.882 to 0.890 | [0.865, 0.906] |
| 34 keys per group | Prior | 0.878 to 0.892 | [0.863, 0.922] |
| 33 keys per group | Earlier | 0.917 to 0.923 | [0.890, 0.947] |
| 33 keys per group | Clang | 0.797 to 0.804 | [0.779, 0.817] |
| Zero queries and values, one key | Clang | 1.365 to 1.377 | [1.326, 1.410] |
| Zero queries and values, 32 keys | Clang | 1.439 to 1.461 | [1.406, 1.500] |

On `zero1` and `zero32` every query uses the direct zero-key path. Pairing displaced probes cannot help that path. Metal Lang still loads the two queries separately, saves their results at 0xe08 and 0xebb and checks the reply writes individually. Clang keeps the packed queries in a register and writes each result directly. Metal Lang retired 6.70 and 6.57 million user instructions against about 3.39 million for Clang on both. Prepared results stayed unresolved against Clang on groups of two and three and against GCC on `zero32`.

## Program size and integration

The two-slot loop adds 48 bytes to each optimized Metal Lang program. Direct high-word reads save eight. The process image grew from 12,374 to 12,414 bytes and the prepared image from 12,673 to 12,713. Both remain 32 bytes smaller than Earlier. Text in the measured cross compiler grew from 300,592 to 300,727 bytes.

After integration with `977f935`, the native and cross compilers reproduced the timed Metal Lang executables and unchanged batch executables byte for byte. The unoptimized x86-64 scalar images grew by 28 bytes. Both AArch64 profiles stayed byte-identical. The integrated compilers have 264,427 and 305,253 bytes of text respectively. Their build costs were not measured. The [native checks](test_map_pairs.py) matched all 51 complete process replies in both profiles on x86-64 and in AArch64 emulation. They do not measure AArch64 speed.

## Schedule and uncertainty

Each mode has the previous 31 map inputs, six new ones and 14 inputs from seven other operations. Short exploratory runs informed the changes and contribute no estimates. The regression at 33 was already known. Groups of 6, 30, 32, 34, 63 and 65 were absent from the pilots. These new 1 MiB bodies contain 65,536 rows with shuffled insertions, one hit and one miss per row in random order. A miss shares a home with a stored key. A dictionary calculation must agree with the oracle. Every launch checks the complete reply, exit status and empty diagnostics.

Prepared time includes synchronization, insertion, queries and reply construction. Process time covers launch through exit including I/O. The [samples](history/map_pairs/samples.xz) retain 459,000 launches, including 18,360 warmups. Each group has two seeded schedules. Executable names have equal lengths and the second schedule reverses their assignments. Five warmup blocks precede 120 measured blocks per input and mode. Each five-program order occurs once and each three-program order occurs 20 times. The runner's historical `Kern` label denotes Metal Lang.

| Group | Other programs measured alongside Slop |
| --- | --- |
| parts | Prior, Check, Pair, High |
| peers | Earlier, Clang, GCC, Rust |
| bases | Prior, Earlier |
| repeat | Prior, Check, Pair, High |

During the second parts schedule (seed 10685257), a local Lean check briefly shared the timing CPU. Host samples saw the checker for about 21 CPU seconds in total. They cannot assign its exact CPU time to that core. We kept the affected schedule and added two new schedules for the same comparisons. Requiring agreement across both original and repeat schedules makes a difference confined to the affected run inconclusive.

The [estimator](two_fields.py) reports geometric means of paired ratios. For each schedule separately it computes simultaneous 95% intervals over 408 comparisons (204 in bases), resampling single blocks and groups of six and taking the outer endpoints. Each interval and both order-specific medians must agree on direction. The [decision rule](map_pair_results.py) requires agreement across every group containing the peer, including six schedules for Prior and four for Earlier. A separated identical copy in either parts or repeat vetoes that input and mode. There is no joint adjustment across groups, pilots or revisions. The 1,428 rows represent 816 distinct comparisons including controls.

## Instructions, memory and measurement limits

Two separate captures each covered 1,836 complete program runs and 48 builds, with four readings in alternating order per program and case. The instruction capture used Linux perf with one nonmultiplexed user instruction counter. For instructions and minor faults, a direction requires disjoint ranges and overlapping ranges for Metal Lang and Check. The latter condition left instruction counts open on groups of 30. These are descriptive comparisons.

On groups of 33, Metal Lang retired 41,196,230 to 41,196,234 instructions against 39,674,687 to 39,674,691 for Prior despite finishing sooner. The high-word change saved about 131,076 instructions against Pair on this input. Metal Lang retired more instructions than Prior on 23 map cases and all 14 other inputs. Building the process image took 369,328 instructions against 369,302 to 369,303 for Prior. The prepared build took 394,916 against 394,890 to 394,891. Neither establishes a compile-time improvement.

**Do not use the timing samples' `maxrss_kib` for program memory.** Every map launch in schedule 10685257 reported 185,176 KiB and every map launch in 12474131 reported 9,723,532 KiB across five different programs. In a separate test the same zero-touch executable launched directly from Python reported 152,536 to 152,776 KiB. After the parent touched another 128 MiB it reported 283,816 KiB, even after release. Launching through the [small native parent](../observe/meter.c) kept the same control between 1,552 and 1,748 KiB throughout.

The [memory runner](map_resources.py) uses the native parent and Linux `wait4`. It checks controls touching 0, 1, 4 and 16 MiB before and after measurement. The highest zero reading and the largest absolute difference from the touched size were both 1,752 KiB. Peak resident size must clear that floor in every reading and separate by more than twice that difference, with overlapping duplicate ranges. This is a diagnostic threshold, not a confidence bound.

Against Rust, seven map inputs cleared the threshold in Metal Lang's favor (`chain`, `hot`, `one`, `small`, `unaligned`, `zero1`, `zero32`). On groups of 33 the measured peaks were 3,600 KiB for Metal Lang and Prior, 5,872 to 5,944 for Clang, 5,876 for GCC and 6,368 to 6,468 for Rust. All those peak comparisons stayed open. Metal Lang incurred 988 to 990 minor faults on that input against 1,520 to 1,522 for Clang. No major faults appeared in the 1,884 program and build readings. The build peaks fell below the control floor.

The eight timing captures recorded 1,097 host samples on an Intel Core i9-14900HX on AC power with the performance profile. Timing ran at low priority on logical CPU 10, with verification on CPU 6 during part of collection. Median system CPU utilization by schedule ranged from 11.7% to 24.9% and RAM use from 35.6% to 40.3%. All eight saw CPU pressure and rising throttle counters. Seven saw I/O pressure over 5%. Visibility into GPUs and processes was partial and short-lived processes could escape sampling. Energy counters were unavailable and there was no wall meter. The archive contains numeric summaries and trace hashes. Other machines, other implementations, energy, independent evaluation and acceptance remain open.

## Reproduction

From the revision introducing this study, use Python with NumPy to replay the schedules and check the archive, counter records and table. The native output checks also use QEMU user emulation for AArch64.

```sh
export OPENBLAS_NUM_THREADS=1
python3 -m evaluation.micro.map_pair_results
python3 -m evaluation.micro.map_resources
python3 -m unittest evaluation.micro.test_map_pairs
make -j1 metallang-cross
python3 -m evaluation.micro.test_map_pairs
```

For a new capture, use Linux x86-64 with 4 KiB pages, the recorded toolchains, an offline Cargo cache and permission to count user instructions with perf. Choose new absolute disk paths for `prior`, `earlier`, `work` and `out`. Set `cpu` to an available logical CPU and leave another available for observation. The last command checks the rebuilt images against the published archive. It omits debug records from the compiler comparison because the assembler records the build directory. It compares program files in full. The archive retains unmodified compiler hashes.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
mkdir "$prior" "$earlier"
git archive b4651d2 src native Makefile | tar -xf - -C "$prior"
git archive 4ededf6 src native Makefile | tar -xf - -C "$earlier"
python3 -m evaluation.micro.map_pairs "$work" --prior "$prior" --earlier "$earlier" --collect "$cpu"
python3 -m evaluation.micro.map_pair_results --work "$work" --archive "$out" --collect "$cpu"
python3 -m evaluation.micro.map_resources --work "$work" --archive "$out" --collect "$cpu"
python3 -m evaluation.micro.map_pair_results --verify-build "$work"
```
