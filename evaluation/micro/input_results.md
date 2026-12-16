# Reading large inputs on a page boundary

**Metal Lang finished sooner than prior Metal Lang on 21 of 56 inputs. The other 35 remain unresolved.** The whole-process clock favored Metal Lang over GCC C, Clang C and Rust on all 56. The clock between markers recorded 47 joint wins, eight unresolved cases and one Clang win. Those counts apply to this host and the five pinned programs.

The [protocol](input_pages.md) fixed the 40 new inputs before timing them. The other 16 are all the earlier between-marker improvements and losses in the [lookahead experiment](lookahead_results.md). They are selected controls. They cannot estimate how often a new program will improve.

## Where the time changed

The first clock runs from launch through exit, including file input, operand setup, handshakes and output. Each cell counts **faster / unresolved / slower** for Metal Lang. Joint requires a win against all three external builds. The last column is the median Metal Lang time divided by prior Metal Lang time across inputs and schedules. The last two rows summarize separate groups.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 256 bytes | 0 / 8 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 1.0006 |
| 4,096 bytes | 0 / 8 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 1.0035 |
| 65,536 bytes | 0 / 8 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.9904 |
| 262,144 bytes | 1 / 7 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.9771 |
| 1,048,576 bytes | 4 / 4 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.9607 |
| Earlier decisions | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 0.9540 |
| Eight operations | 5 / 35 / 0 | 40 / 0 / 0 | 40 / 0 / 0 | 40 / 0 / 0 | 40 / 0 / 0 | 0.9866 |

The five clear improvements among the new inputs span five operations. Each entry shows a schedule's geometric mean ratio and simultaneous 95% interval. At 1 MiB per operand the improvements include checking a signed sum and parsing decimal records. The marker measurements below give no evidence that either arithmetic loop became faster.

| Operation | Bytes per operand | Schedule 1 | Schedule 2 |
| --- | ---: | ---: | ---: |
| byte_compare | 262,144 | 0.9613 [0.9356, 0.9864] | 0.9722 [0.9479, 0.9969] |
| byte_scan | 1,048,576 | 0.9587 [0.9382, 0.9788] | 0.9512 [0.9293, 0.9743] |
| checked_add_loop | 1,048,576 | 0.9500 [0.9273, 0.9717] | 0.9535 [0.9333, 0.9760] |
| integer_parse | 1,048,576 | 0.9801 [0.9623, 0.9982] | 0.9785 [0.9600, 0.9962] |
| modular_add_loop | 1,048,576 | 0.9540 [0.9350, 0.9731] | 0.9597 [0.9400, 0.9796] |

The second clock begins after the read and the two setup copies. It includes the start handshake and ends at the done marker. No change against prior Metal Lang cleared the decision rule on this clock.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Earlier decisions | 0 / 16 / 0 | 16 / 0 / 0 | 13 / 2 / 1 | 16 / 0 / 0 | 13 / 2 / 1 | 0.9894 |
| Eight operations | 0 / 40 / 0 | 39 / 1 / 0 | 39 / 1 / 0 | 35 / 5 / 0 | 34 / 6 / 0 | 0.9999 |

The following table lists every loss on either clock. At offset 29 the first 16 bytes fit in one line in the Metal Lang program. The third word crosses into a second line. Clang calls the host `memcmp` with both 32-byte prefixes inside a single line. Moving the input leaves these operand addresses unchanged. The two earlier Clang wins at stride 1,088 remain unresolved here.

| Clock | Study | Input | Reference | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | ---: | ---: |
| Markers | records | 211-packed-29 | Clang C | 1.0830 [1.0252, 1.1427] | 1.0625 [1.0188, 1.1085] |

## Machine code and input location

The [layout check](input_layout.py) compares both 14,346-byte executable images. Adding 4,080 to 29 little-endian fields accounts for every difference before the final CRC. Five fields address the packet. The others address later globals, private dispatch storage and the total mapping size. Metal Lang requests 9,441,433 bytes instead of 9,437,353, one extra virtual page after rounding. The compare loop bytes match exactly.

The [read adapter](../../native/task/io-x86_64.s) validates the slice, adds the requested offset and passes that address to the kernel. The [C implementations](kernels.c) read into static packet storage. [Rust](../../bench/rust/src/bin/micro.rs) reserves a vector and uses the standard input reader. A separate [QEMU trace](history/input_pages/layout.json) on the 2,096,746-byte request for the remaining loss recorded the first destination addresses modulo 4,096. Every program returned the same bytes.

| Program | First destination offset | First requested bytes | First returned bytes |
| --- | ---: | ---: | ---: |
| Slop | 0 | 2,097,201 | 2,096,746 |
| Prior Slop | 16 | 2,097,201 | 2,096,746 |
| GCC C | 160 | 2,097,201 | 2,096,746 |
| Clang C | 112 | 2,097,201 | 2,096,746 |
| Rust | 16 | 8,192 | 8,192 |

At offset zero a full page from the start of the file fits in one destination page. The trace establishes the guest addresses. It gives no native fault count or causal breakdown of the elapsed time. The measurements use anonymous memory files. Disk and pipe behavior remain open.

## Cost of finding the buffer

The optimized x86-64 compiler considers one ordinary byte buffer of at least 65,536 bytes in a direct read whose descriptor occupies one token. It moves that buffer and all later globals together. This preserves their order, the earlier offsets and eight-byte alignment. It skips padding if the sum reaches the 512 MiB limit, leaving room for optional dispatch storage. It skips streams, network tasks, WebAssembly, AArch64 and unoptimized tasks. [Boundary tests](../../tests/slices.py) execute reads at both ends of the size range, including the final byte of a full allocation.

The [first patch](history/input_pages.patch) called the lexer for every token up to the read. That compiler produced the timed executable. The [shorter scan](history/input_seek.patch) checks source bytes for candidate reads and uses the same lexer for comments, strings and the call. Both builds produced the same executable on every rebuild of this task.

This follow-up compares the prior compiler (Prior), the full token scan (Full) and the integrated scan (Seek). Time includes launching the compiler, writing the executable and waiting for exit. Each schedule runs all six orders once for warmup and 40 times for measurement. The same interval and order rules apply across three compiler comparisons. The integrated scan reduced the cost of the full scan. Its first schedule still took longer than prior Metal Lang. The second schedule did not establish a difference.

| Compilers | Schedule 1 | Schedule 2 | Decision |
| --- | ---: | ---: | --- |
| Seek/Prior | 1.0270 [1.0038, 1.0508] | 1.0029 [0.9840, 1.0211] | unresolved |
| Full/Prior | 1.0979 [1.0715, 1.1261] | 1.0797 [1.0556, 1.1046] | slower |
| Seek/Full | 0.9355 [0.9116, 0.9606] | 0.9289 [0.9099, 0.9467] | faster |

## Memory at each marker

These are separate untimed runs. The table gives medians in KiB across the 56 inputs and both schedules after taking five samples per input and schedule. RSS is resident memory. PSS apportions shared pages. Private counts private clean and dirty pages. The two snapshots cannot bound peak usage.

| Program | Ready RSS | Done RSS | Ready PSS | Done PSS | Ready private | Done private |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Slop | 552 | 748 | 552 | 748 | 552 | 748 |
| Prior Slop | 552 | 748 | 552 | 748 | 552 | 748 |
| GCC C | 2,172 | 2,370 | 628 | 826 | 624 | 822 |
| Clang C | 2,168 | 2,366 | 624 | 822 | 620 | 818 |
| Rust | 2,888 | 3,026 | 993 | 1,138.5 | 988 | 1,134 |

Each cell counts **lower / same / higher / mixed** sample medians in both schedules. Mixed includes a difference in just one schedule. These counts are descriptive.

| Marker | Reference | RSS | PSS | Private |
| --- | --- | ---: | ---: | ---: |
| Ready | Prior Slop | 2 / 20 / 5 / 29 | 2 / 20 / 5 / 29 | 2 / 20 / 5 / 29 |
| Ready | GCC C | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 |
| Ready | Clang C | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 |
| Ready | Rust | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 |
| Done | Prior Slop | 2 / 21 / 6 / 27 | 2 / 21 / 6 / 27 | 2 / 21 / 6 / 27 |
| Done | GCC C | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 |
| Done | Clang C | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 | 56 / 0 / 0 / 0 |
| Done | Rust | 56 / 0 / 0 / 0 | 55 / 0 / 1 / 0 | 55 / 0 / 1 / 0 |

Metal Lang used one more resident page than prior Metal Lang in both schedules on five inputs at ready and six at done. The six were the 437-byte records at stride 1,024 and starts 5 and 27, the 1 MiB checked sum, the 64 KiB hash lookup, the 256 KiB modular sum and the 4 KiB sort. The sort differed only at done. At done the 1 MiB hash lookup used more proportional and private memory than Rust.

## Measurement limits and replay

The [timing archive](history/input_pages/receipts.json) covers 137,200 launches including warmups. All statuses and replies were checked. The [host observations](history/input_pages/hosts.json) show AC power and the performance profile. Programs ran on CPU 10 and the observer on CPU 6. All four schedules reported CPU pressure and increased throttle counters. The first operations schedule also reported I/O pressure. Median host CPU utilization ranged from 5.5% to 10.8%. The observer lacked wall power and energy counters, had partial GPU and process access and could miss short-lived processes. Local results do not count as independent evaluation.

Run these commands from the repository root with Python and NumPy. Replaying uses the saved observations and regenerates the expected replies.

```sh
python3 -m evaluation.micro.lookahead_replay --input-pages
python3 -m evaluation.micro.input_costs
python3 -m evaluation.micro.input_tables
python3 -m unittest evaluation.micro.test_input_pages evaluation.micro.test_input_results
```

To rebuild the three compilers, use separate copies of `bd17bd7`. Leave Prior unchanged. Apply the first patch with `patch -p0` for Full. Apply both patches in order for Seek. Build each with `make -j1 metallang-cross`. The original compiler hashes include absolute debug paths. The [cost runner](input_costs.py) checks copies with debug information removed and times the original binaries. The [fresh runner](input_retime.py) records the local compiler hashes and requires byte-identical benchmark executables.

With the integrated compiler built in the current checkout, set `PRIOR`, `FULL` and `SEEK` to the rebuilt compiler paths. Choose a new output directory per run. Substitute an available CPU if needed. A fresh run can differ from the published timings.

```sh
python3 -m evaluation.micro.input_retime build/new-input --prior "$PRIOR" --cpu 10
python3 -m evaluation.micro.input_layout build/new-input/prepared
python3 -m evaluation.micro.input_costs --collect build/new-costs build/new-input/prepared "$PRIOR" "$FULL" "$SEEK" --cpu 10
```
