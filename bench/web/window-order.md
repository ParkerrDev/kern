# Checking rolling sums with SIMD

On Rotate, an input held out of tuning, the SIMD rolling sum took 79.6% to 81.8% less time than scalar `--opt` on i32 in Node and 49.8% to 52.4% less on i64. Rotate contains only invalid readings. When one valid reading arrived every 509 rows, Metal Lang took 3.287 to 3.403 ms on i32 in the Node peer runs. Zig took 1.161 to 1.239 ms.

Against the fastest of four peers, SIMD Metal Lang led in 41 of 144 cases, tied in three and lost in seven. The other 93 were uncertain. Every loss was on the second held-out input, Gaps. Against scalar Metal Lang there were 14 leads, two ties and 128 uncertain results. Differences from the new SIMD C version on Rotate were inconclusive in both Node and Chromium. The new option costs 166 bytes at either width and is off by default.

## Why change the memory order

[Short](transitions.md) repeats 11 invalid readings and 10 valid ones. In the [previous study](window-spans.md), Metal Lang took 4 ms on i64 Short in WebKit. At least one C version took 2 to 3 ms. Duplicate copies of the same program sometimes differed by 1 ms.

We ran a [smaller group](window_order.py) with the same programs in the same order, first on their own, then twice with eight one-page Wasm memories already allocated, then on their own again. All four runs also tested the reverse order. On Short, C recent took 2 to 2.5 ms without the extra allocations and 4 ms with them. Metal Lang took 3 ms without and 3 to 4 ms with them. A comparison based on one creation order could miss that difference.

We captured WebKit's optimizing compiler output separately with one module at a time. The normalized i64 batch for C recent grew from 309 to 687 disassembly lines. In the first listing, the load from address 0x4000 uses the memory base directly. With eight live memories, WebKit first compares the ending address 0x4007 with a limit in r15 and branches if it is out of bounds. The SIMD Metal Lang loop grew from 585 to 683 lines. These captures show that the generated code depends on allocation conditions. They cannot identify the exact code or timing cost of each live instance in the multi-program measurements.

## Which readings can Metal Lang skip

The [rolling sum](../../docs/web/rolling.kn) accepts 0 through 65,535. Invalid readings return −1 without changing the sum, the insertion position or any of the 64 stored readings. With `--opt`, a bitwise AND larger than 65,535 proves every reading in the group is invalid. In a group containing both 65,536 and −2,147,483,648 the AND can be zero, even if every reading is invalid.

With `--opt --simd`, the [compiler](../../src/wasm_batch.s) checks for a rejected prefix once it has chosen a long span for individual checks. It first limits the span to complete groups in the checked buffer. On each 64-byte step it masks off the low bits and tests all the lanes of four vectors. Only if every lane has a high bit set does it write four vectors of the original rejection value. One inconclusive lane sends the entire block and the rest of the span through the existing individual checks. The last one to three readings still use the scalar method.

For a general unsigned guard, Metal Lang rounds the largest accepted value up to a mask of low ones. With a maximum of 1,000 the mask is 1,023. A value of 1,001 needs the original check, while 1,024 can be rejected immediately. [Lean](../../proofs/WasmChunks.lean) checks the rejection implication for both widths, including sign extension from i32, and the 64-byte access bounds. These lemmas assume a suitable mask and the checked region. [Node tests](../../tests/wasm.mjs) also exercise the emitted code, split buffers, signed constants, partial blocks, stale cells, trap behavior and a valid reading in each lane.

## What the probes changed

These six experiments used Node and WebKit with four instances per group. The numbers below are forward Node medians in milliseconds except where indicated. They explain the selection and do not count toward the final results.

| Experiment | Change | Observation |
| --- | --- | --- |
| [Reuse](window_reuse.py) | Swap public and private memory indices, or reuse four saved inputs | Swapping increased i32 Short from 2.013 to 2.194. Split took 2.013. |
| [Vectors](window_vectors.py) | Vector stores and wider AND tests | Stores reduced i32 Intervals from 1.607 to 1.559. Block took 1.905. |
| [Lanes](window_lanes.py) | Classify with vectors on the common path | Exact reduced i32 MixedHigh from 2.516 to 0.469 but increased Valid from 1.446 to 1.637. |
| [Late](window_late.py) | Keep the scalar upper bound and delay the lane test | Reload took 0.465 on i32 MixedHigh and increased Short from 2.029 to 2.205. |
| [Prefix](window_prefix.py) | Check 32, 64 or 128 bytes before each individual loop | Long increased i64 Short from 2.054 to 2.147. |
| [Deep](window_deep.py) | Test only after the earlier retries fail | More took 0.504 against 2.499 on i32 MixedHigh and 1.391 against 2.558 on i64. In reverse order it increased i64 Intervals from 1.871 to 2.073. |

The compiler emits the instructions of More. The i64 files match byte for byte. WABT placed the i32 custom section differently when rebuilding the probe. The decoded Wasm and optimized batch listings match at each width. The initial Split draft had an unmatched block end and failed Wasm assembly before timing.

## What the competing code does

The [C](carry.c.in) and [Zig](carry.zig.in) loops call the same checked update for each input. In WebKit's optimized i64 C loop an indexed load from the first memory is followed by one unsigned comparison with 65,535. The successful path updates the cursor modulo 64. Metal Lang keeps private state separate from the public batch buffer. The [inspection script](window_order_code.py) checks that every vector access uses memory 1. The WebKit code includes explicit bounds checks for that buffer.

C recent uses the [same span decisions](window_span.c.in) as scalar Metal Lang. For C lanes we added the [same 64-byte test](window_lanes.c.in) using Clang's SIMD intrinsics and a constant-size memset. In the Wasm disassembly Clang tests offset 48 first and can leave after a single inconclusive vector. It emits eight 64-bit stores for the 64-byte fill. Metal Lang combines all four test results and emits four vector stores. In the optimized i64 V8 loop each masked value goes through `vpcmpeqq` and `vptest`. The source-level comparison includes these code generation differences.

Zig beat Metal Lang in seven of the eight Gaps cases. Its loop uses a simple branch. Its [update](events.zig) compiles to an unsigned greater-than comparison and `br_if` around the window update. In the i64 V8 listing the loop has four copies of the comparison followed by `ja`. On Gaps, 2,093,034 rows take the rejection branch. Metal Lang and C lanes both stop scanning the rejected prefix on a valid reading, then check individual rows for the rest of the span. This work persists even when almost every following reading is invalid.

## How to read the results

The [driver](window_order_runs.py) extends the [fifteen existing patterns](window-spans.md) with three more. MixedHigh alternates pairs of −2,147,483,648 and 65,536. Rotate sets one bit numbered 16 through 30 using the seeded generator. Gaps uses Rotate except at indices divisible by 509, where the low 16 bits give a valid reading. Rotate and Gaps were held out of all six selection experiments. Gaps accepts 4,121 of 2,097,155 rows.

Each sample times one prepared in-place batch on signed i32 or i64 words. Reset, input copy, allocation, checks and startup are outside the timer. The driver checks every output word, a 16-byte guard and all 64 history entries after every call, including two warmups per instance. The final three rows test the scalar tail. There are 5,760 scored rounds with 29,952 timed calls and 2,208 diagnostic rounds with 9,984 timed calls.

Each comparison uses a fresh runtime and two separate groups.

- The compiler group has two copies each of scalar Metal Lang and SIMD Metal Lang.
- The peer group has two copies of SIMD Metal Lang plus C, Zig, C recent and C lanes. The fastest peer is the minimum median of these four programs in that schedule. This smaller comparison does not cover all languages in the earlier work.

Both groups create eight Wasm memories. Each runs with zero and eight additional live memories. The reserved runs reverse the order of widths and groups. For each layout, reversing creation order also reverses the order of engines, patterns and timing rounds. Balanced rotations give every instance each timing position once. Medians use four or six samples per instance. Compare programs within the same group.

For each layout and order, take the largest absolute difference between duplicate medians across the two groups. The 29,952 scored calls include 444 zero-duration samples. A lead or loss requires the same direction beyond that gap in all four schedules. An exact tie in each of the four schedules gives a tie overall. Any zero-duration sample in either group, disagreement or insufficient separation gives an uncertain result. The rule is descriptive. It does not estimate a confidence interval. The runs used logical CPU 27 at low priority with other activity possible. Host observations include CPU pressure, throttling and incomplete counters. No isolated-host acceptance test ran. Transfer, compilation, JavaScript copies, workers, other hardware and energy use are unmeasured.

## Replay differences

The first browser byte comparison requested `push, reset, recent` while the SDK exports `push, recent, reset`. Using the SDK order reproduced all four binaries. The first independent WebKit replay also changed a single register-only instruction at offset 0x47c of i32 Vector with no reservations. The archived `test %r13d, %edx` became `test %edx, %r13d`. Both set flags from the same AND without writing either register. The [replay check](window_order_report.py) permits that exact exchange. It retains the original listing and rejects a different register, mnemonic or location. The alternate normalized listing has SHA-256 `633a19c895bfb6871c258722588eeb21ae93e5a227809d835cac85e0d855c278`.

## Reproduce

Use the commit introducing this report. The [archive](history/window-order/SHA256SUMS) includes [module hashes and versions](history/window-order/builds.json), [normalized V8 listings](history/window-order/code.json.gz), [normalized WebKit listings](history/window-order/webkit.json.gz), observer times and the complete sample files linked below. The compiler used for timing was built from [fdaab02](https://github.com/ParkerrDev/metal-lang/commit/fdaab0276b2a0fd24ee1d77350164a6297dab691) with this commit's two Wasm assembly files. The four optimized rolling libraries in the Metal Lang SDK match their timed modules.

| Artifact | SHA-256 |
| --- | --- |
| Scalar compiler at 261e0cf, stripped | `46b9840da90e20e4ed37223c9f38c0b2a63589826a697ef9900baa6b9244cce4` |
| Timed compiler, stripped | `9a7c6df49eb42a027e6fa4a5cbaff99ef9156549c8398f190573cebb7d06d47d` |
| Integrated compiler, stripped | `9a7c6df49eb42a027e6fa4a5cbaff99ef9156549c8398f190573cebb7d06d47d` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `d8f8f623b1e67b13c3aca66dad7d80bd68fb51999ac68b74f3d850b0f84acea3` |

Replay the tables and [independent checks](test_window_order.py) with Python. To rebuild, use the versions in the manifest, including the wasm32 Rust target and Playwright WebKit, with the [web benchmark tools](README.md) on the path.

```sh
python3 bench/web/window_order_report.py
python3 bench/web/test_window_order.py
make -j1 slop
root=build/web-bench/window-order
mkdir -p "$root/base" "$root/timed"
git archive 261e0cf Makefile src native | tar -x -C "$root/base"
git archive fdaab02 Makefile src native | tar -x -C "$root/timed"
cp src/wasm_batch.s src/wasm_stream.s "$root/timed/src/"
for name in base timed; do
  make -j1 -C "$root/$name" slop
  objcopy --strip-debug "$root/$name/slop" "$root/$name/stripped"
done
objcopy --strip-debug slop "$root/current"
./slop --help >"$root/help" 2>&1 || test $? = 1
sha256sum "$root/base/stripped" "$root/timed/stripped" "$root/current" "$root/help" docs/downloads/slop-web.zip
python3 bench/web/window_order_code.py --baseline "$root/base/slop" --webkit
python3 bench/web/window_order_report.py --rebuilt --webkit
```

To take fresh measurements, start with empty trial directories and leave a separate core available for observation. After the rebuild above, run the following commands from the repository root. Keep new results separate from the archive.

```sh
cpu=27
for experiment in order reuse vectors lanes late prefix deep; do
  python3 "bench/web/window_${experiment}.py" --cpu "$cpu"
done
python3 bench/web/window_order_runs.py --cpu "$cpu"
python3 bench/web/window_order_report.py --archive --input "$root/fresh" --rebuilt --webkit
```

<!-- window order results -->

## Results

| Patterns | Comparator | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| Prior fifteen | Scalar | 2 | 2 | 116 | 0 |
| Prior fifteen | C lanes | 44 | 3 | 73 | 0 |
| Prior fifteen | Fastest peer | 41 | 3 | 76 | 0 |
| Two held out | Scalar | 8 | 0 | 8 | 0 |
| Two held out | C lanes | 0 | 0 | 16 | 0 |
| Two held out | Fastest peer | 0 | 0 | 9 | 7 |
| All | Scalar | 14 | 2 | 128 | 0 |
| All | C lanes | 44 | 3 | 97 | 0 |
| All | Fastest peer | 41 | 3 | 93 | 7 |

The fastest peer can change by schedule. The right column lists every peer that reached the lowest median in at least one of the four schedules, including ties.

| Width | Engine | Input | Scalar | C lanes | Fastest peer | Fastest names |
| --- | --- | --- | --- | --- | --- | --- |
| i32 | node | valid | uncertain | lead | lead | C lanes |
| i32 | node | edges | uncertain | lead | lead | C lanes |
| i32 | node | scattered | uncertain | lead | lead | C recent, C lanes |
| i32 | node | burst | uncertain | lead | lead | C lanes |
| i32 | node | invalid | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | node | pulse | uncertain | lead | lead | C lanes |
| i32 | node | sparse | uncertain | lead | lead | C recent, C lanes |
| i32 | node | above | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | node | intervals | lead | lead | lead | C recent, C lanes |
| i32 | node | short | uncertain | lead | lead | C, Zig |
| i32 | node | irregular | uncertain | lead | lead | Zig |
| i32 | node | islands | uncertain | lead | lead | C lanes |
| i32 | node | switch | lead | lead | lead | C recent |
| i32 | node | bands | uncertain | lead | lead | C recent, C lanes |
| i32 | node | drift | uncertain | lead | lead | C lanes |
| i32 | node | mixedHigh | lead | uncertain | uncertain | C lanes |
| i32 | node | rotate | lead | uncertain | uncertain | C lanes |
| i32 | node | gaps | lead | uncertain | loss | Zig |
| i32 | chromium | valid | uncertain | lead | lead | C recent, C lanes |
| i32 | chromium | edges | uncertain | lead | lead | C recent, C lanes |
| i32 | chromium | scattered | uncertain | lead | lead | C recent, C lanes |
| i32 | chromium | burst | uncertain | lead | lead | C recent, C lanes |
| i32 | chromium | invalid | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | chromium | pulse | uncertain | lead | lead | C recent, C lanes |
| i32 | chromium | sparse | uncertain | lead | lead | C recent, C lanes |
| i32 | chromium | above | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | chromium | intervals | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | chromium | short | uncertain | uncertain | uncertain | C, Zig |
| i32 | chromium | irregular | uncertain | lead | uncertain | C, Zig |
| i32 | chromium | islands | uncertain | lead | lead | C recent, C lanes |
| i32 | chromium | switch | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | chromium | bands | uncertain | lead | lead | C recent |
| i32 | chromium | drift | uncertain | lead | lead | C recent |
| i32 | chromium | mixedHigh | lead | uncertain | uncertain | C lanes |
| i32 | chromium | rotate | lead | uncertain | uncertain | C lanes |
| i32 | chromium | gaps | lead | uncertain | loss | Zig |
| i32 | firefox | valid | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | edges | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | scattered | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | burst | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | invalid | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | pulse | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | sparse | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | above | uncertain | uncertain | uncertain | Zig, C recent, C lanes |
| i32 | firefox | intervals | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes |
| i32 | firefox | short | uncertain | uncertain | uncertain | C, C recent, C lanes |
| i32 | firefox | irregular | uncertain | uncertain | uncertain | C, Zig, C recent |
| i32 | firefox | islands | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | switch | uncertain | uncertain | uncertain | Zig, C recent, C lanes |
| i32 | firefox | bands | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | drift | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | firefox | mixedHigh | uncertain | uncertain | uncertain | C, Zig, C lanes |
| i32 | firefox | rotate | uncertain | uncertain | uncertain | C lanes |
| i32 | firefox | gaps | uncertain | uncertain | uncertain | C, Zig |
| i32 | webkit | valid | tie | tie | uncertain | C recent, C lanes |
| i32 | webkit | edges | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | webkit | scattered | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | webkit | burst | uncertain | uncertain | uncertain | C recent |
| i32 | webkit | invalid | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | webkit | pulse | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | webkit | sparse | uncertain | uncertain | uncertain | Zig, C recent, C lanes |
| i32 | webkit | above | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | webkit | intervals | uncertain | uncertain | uncertain | Zig, C recent, C lanes |
| i32 | webkit | short | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes |
| i32 | webkit | irregular | uncertain | uncertain | uncertain | Zig, C recent, C lanes |
| i32 | webkit | islands | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | webkit | switch | uncertain | uncertain | tie | C recent, C lanes |
| i32 | webkit | bands | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | webkit | drift | uncertain | uncertain | uncertain | C recent, C lanes |
| i32 | webkit | mixedHigh | uncertain | uncertain | uncertain | C lanes |
| i32 | webkit | rotate | uncertain | uncertain | uncertain | C lanes |
| i32 | webkit | gaps | uncertain | uncertain | loss | C, Zig |
| i64 | node | valid | uncertain | lead | lead | C recent, C lanes |
| i64 | node | edges | uncertain | lead | lead | C recent, C lanes |
| i64 | node | scattered | uncertain | lead | lead | C recent, C lanes |
| i64 | node | burst | uncertain | lead | lead | C recent, C lanes |
| i64 | node | invalid | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | node | pulse | uncertain | lead | lead | C recent |
| i64 | node | sparse | uncertain | lead | lead | C recent |
| i64 | node | above | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | node | intervals | uncertain | lead | lead | C recent, C lanes |
| i64 | node | short | uncertain | lead | lead | C, Zig |
| i64 | node | irregular | uncertain | lead | uncertain | C, Zig |
| i64 | node | islands | uncertain | lead | lead | C recent, C lanes |
| i64 | node | switch | uncertain | lead | lead | C recent, C lanes |
| i64 | node | bands | uncertain | lead | lead | C recent, C lanes |
| i64 | node | drift | uncertain | lead | lead | C recent, C lanes |
| i64 | node | mixedHigh | lead | uncertain | uncertain | C lanes |
| i64 | node | rotate | lead | uncertain | uncertain | C lanes |
| i64 | node | gaps | lead | uncertain | loss | Zig |
| i64 | chromium | valid | uncertain | uncertain | uncertain | C lanes |
| i64 | chromium | edges | uncertain | uncertain | uncertain | C lanes |
| i64 | chromium | scattered | uncertain | lead | lead | C recent, C lanes |
| i64 | chromium | burst | uncertain | lead | lead | C lanes |
| i64 | chromium | invalid | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | chromium | pulse | uncertain | lead | lead | C lanes |
| i64 | chromium | sparse | uncertain | lead | lead | Zig, C recent, C lanes |
| i64 | chromium | above | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | chromium | intervals | uncertain | lead | uncertain | C recent, C lanes |
| i64 | chromium | short | uncertain | uncertain | uncertain | C, Zig |
| i64 | chromium | irregular | uncertain | uncertain | uncertain | Zig |
| i64 | chromium | islands | uncertain | lead | lead | C lanes |
| i64 | chromium | switch | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | chromium | bands | uncertain | lead | lead | C recent, C lanes |
| i64 | chromium | drift | uncertain | lead | lead | C recent, C lanes |
| i64 | chromium | mixedHigh | lead | uncertain | uncertain | C lanes |
| i64 | chromium | rotate | lead | uncertain | uncertain | C lanes |
| i64 | chromium | gaps | lead | uncertain | loss | Zig |
| i64 | firefox | valid | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | edges | uncertain | tie | tie | C recent, C lanes |
| i64 | firefox | scattered | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | burst | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | invalid | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | pulse | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | sparse | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | above | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | intervals | uncertain | uncertain | uncertain | Zig, C recent, C lanes |
| i64 | firefox | short | uncertain | tie | tie | Zig, C recent, C lanes |
| i64 | firefox | irregular | uncertain | uncertain | uncertain | Zig, C recent, C lanes |
| i64 | firefox | islands | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | switch | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | bands | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | drift | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | mixedHigh | uncertain | uncertain | uncertain | C lanes |
| i64 | firefox | rotate | uncertain | uncertain | uncertain | C lanes |
| i64 | firefox | gaps | uncertain | uncertain | loss | C, Zig |
| i64 | webkit | valid | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | webkit | edges | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | webkit | scattered | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | webkit | burst | tie | uncertain | uncertain | C recent, C lanes |
| i64 | webkit | invalid | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes |
| i64 | webkit | pulse | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | webkit | sparse | uncertain | uncertain | uncertain | C, C recent, C lanes |
| i64 | webkit | above | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes |
| i64 | webkit | intervals | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes |
| i64 | webkit | short | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes |
| i64 | webkit | irregular | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes |
| i64 | webkit | islands | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | webkit | switch | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | webkit | bands | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | webkit | drift | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | webkit | mixedHigh | uncertain | uncertain | uncertain | C, Zig, C lanes |
| i64 | webkit | rotate | uncertain | uncertain | uncertain | C, C lanes |
| i64 | webkit | gaps | uncertain | uncertain | loss | C, Zig |

## Allocation check

WebKit medians in milliseconds on i64 Short. Held memories stay live through the last check.

| Run | Held | Order | Slop | C | Zig | C recent | Slop B | C recent B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| early | 0 | forward | 3 | 3 | 3.5 | 2 | 3 | 2.5 |
| early | 0 | reverse | 3 | 3 | 3 | 2.5 | 3.5 | 2 |
| held | 8 | forward | 4 | 4 | 4 | 4 | 4 | 4 |
| held | 8 | reverse | 4 | 4 | 4 | 4 | 4 | 4 |
| again | 8 | forward | 4 | 4 | 3.5 | 4 | 4 | 4 |
| again | 8 | reverse | 3 | 4 | 4 | 4 | 4 | 4 |
| last | 0 | forward | 3 | 2.5 | 3 | 2 | 3.5 | 3 |
| last | 0 | reverse | 3 | 3 | 3 | 2 | 3 | 2 |

## Compiled loops

Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the batch function. The final column compares normalized WebKit listings for zero and eight reservations.

| Width | Program | Wasm bytes | V8 bytes | Open lines | Reserved lines | WebKit code |
| --- | --- | --- | --- | --- | --- | --- |
| i32 | Slop | 1627 | 2128 | 481 | 570 | different |
| i32 | C | 458 | 516 | 59 | 115 | different |
| i32 | Zig | 470 | 500 | 57 | 130 | different |
| i32 | C recent | 1496 | 2124 | 330 | 669 | different |
| i32 | C lanes | 1760 | 2572 | 382 | 786 | different |
| i32 | Vector | 1793 | 2388 | 580 | 669 | different |
| i64 | Slop | 1546 | 2064 | 456 | 579 | different |
| i64 | C | 462 | 516 | 59 | 114 | different |
| i64 | Zig | 474 | 504 | 57 | 130 | different |
| i64 | C recent | 1503 | 2268 | 309 | 687 | different |
| i64 | C lanes | 1770 | 2780 | 401 | 786 | different |
| i64 | Vector | 1712 | 2388 | 585 | 683 | different |

## Run records

Elapsed seconds include browser startup, input generation and checks. Timed seconds sum only the recorded calls. The [observer times](history/window-order/elapsed.json) are relative to each run.

| Run | Rounds | Calls | Zeros | Elapsed s | Timed s | Host samples | Warnings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [i32-reuse.json](history/window-order/i32-reuse.json) | 80 | 320 | 0 | 8.770 | 0.823 | 11 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-vectors.json](history/window-order/i32-vectors.json) | 112 | 448 | 25 | 11.533 | 0.855 | 14 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-lanes.json](history/window-order/i32-lanes.json) | 144 | 576 | 19 | 16.256 | 1.269 | 19 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-late.json](history/window-order/i32-late.json) | 160 | 640 | 23 | 16.523 | 1.334 | 19 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-prefix.json](history/window-order/i32-prefix.json) | 160 | 640 | 14 | 16.320 | 1.326 | 19 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-deep.json](history/window-order/i32-deep.json) | 160 | 640 | 12 | 16.816 | 1.344 | 19 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-compiler-open.json](history/window-order/i32-compiler-open.json) | 576 | 2304 | 66 | 65.251 | 5.050 | 68 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-peers-open.json](history/window-order/i32-peers-open.json) | 864 | 5184 | 151 | 85.479 | 11.820 | 88 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-compiler-reserved.json](history/window-order/i32-compiler-reserved.json) | 576 | 2304 | 72 | 71.932 | 5.065 | 74 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-peers-reserved.json](history/window-order/i32-peers-reserved.json) | 864 | 5184 | 129 | 85.932 | 13.106 | 88 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-early.json](history/window-order/i64-early.json) | 144 | 864 | 0 | 33.245 | 2.910 | 36 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-held.json](history/window-order/i64-held.json) | 144 | 864 | 0 | 33.070 | 3.180 | 36 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-again.json](history/window-order/i64-again.json) | 144 | 864 | 0 | 31.695 | 3.003 | 34 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-last.json](history/window-order/i64-last.json) | 144 | 864 | 0 | 31.137 | 2.755 | 34 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-reuse.json](history/window-order/i64-reuse.json) | 80 | 320 | 0 | 15.193 | 0.827 | 18 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-vectors.json](history/window-order/i64-vectors.json) | 112 | 448 | 0 | 28.347 | 1.013 | 31 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-lanes.json](history/window-order/i64-lanes.json) | 144 | 576 | 0 | 28.217 | 1.475 | 31 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-late.json](history/window-order/i64-late.json) | 160 | 640 | 0 | 27.598 | 1.473 | 30 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-prefix.json](history/window-order/i64-prefix.json) | 160 | 640 | 0 | 29.604 | 1.520 | 32 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-deep.json](history/window-order/i64-deep.json) | 160 | 640 | 0 | 28.789 | 1.458 | 31 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-compiler-open.json](history/window-order/i64-compiler-open.json) | 576 | 2304 | 5 | 92.457 | 5.129 | 95 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-peers-open.json](history/window-order/i64-peers-open.json) | 864 | 5184 | 5 | 181.654 | 12.634 | 184 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-compiler-reserved.json](history/window-order/i64-compiler-reserved.json) | 576 | 2304 | 5 | 94.294 | 5.541 | 97 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-peers-reserved.json](history/window-order/i64-peers-reserved.json) | 864 | 5184 | 11 | 187.697 | 14.475 | 190 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Medians in milliseconds

Each row shows both runs. Vector and Slop are SIMD and scalar Slop. Peer run and Peer copy are the two SIMD instances in the comparison with C and Zig. Gap is the largest difference between paired copies. Zero flags a zero-duration sample in either run. Decisions use full precision.

### i32 on Node v26.14.0

| Input | Layout | Order | Vector | Slop | Vector B | Slop B | Peer run | C | Zig | C recent | C lanes | Peer copy | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.501 | 1.491 | 1.499 | 1.486 | 1.485 | 2.371 | 2.224 | 1.751 | 1.658 | 1.473 | 0.012 |  |
| valid | open | reverse | 1.429 | 1.460 | 1.466 | 1.470 | 1.433 | 2.278 | 2.160 | 1.690 | 1.568 | 1.431 | 0.037 |  |
| valid | reserved | forward | 1.413 | 1.458 | 1.436 | 1.417 | 1.420 | 2.423 | 2.155 | 1.712 | 1.616 | 1.426 | 0.041 |  |
| valid | reserved | reverse | 1.406 | 1.413 | 1.416 | 1.400 | 1.414 | 2.384 | 2.182 | 1.707 | 1.572 | 1.426 | 0.013 |  |
| edges | open | forward | 1.845 | 1.865 | 1.811 | 1.813 | 1.839 | 2.491 | 2.332 | 2.153 | 2.072 | 1.865 | 0.052 |  |
| edges | open | reverse | 1.894 | 1.900 | 1.862 | 1.887 | 1.733 | 2.407 | 2.287 | 2.044 | 1.963 | 1.764 | 0.032 |  |
| edges | reserved | forward | 1.714 | 1.746 | 1.722 | 1.739 | 1.734 | 2.430 | 2.293 | 2.065 | 1.965 | 1.735 | 0.008 |  |
| edges | reserved | reverse | 1.727 | 1.724 | 1.735 | 1.729 | 1.749 | 2.418 | 2.310 | 2.057 | 1.957 | 1.736 | 0.013 |  |
| scattered | open | forward | 2.704 | 2.658 | 2.692 | 2.703 | 2.918 | 6.333 | 6.264 | 3.101 | 3.152 | 2.941 | 0.045 |  |
| scattered | open | reverse | 2.780 | 2.778 | 2.748 | 2.780 | 2.607 | 5.844 | 5.839 | 2.922 | 2.967 | 2.591 | 0.032 |  |
| scattered | reserved | forward | 2.542 | 2.552 | 2.547 | 2.532 | 2.545 | 5.755 | 5.714 | 2.935 | 2.930 | 2.548 | 0.020 |  |
| scattered | reserved | reverse | 2.578 | 2.537 | 2.529 | 2.603 | 2.559 | 5.774 | 5.782 | 2.971 | 2.931 | 2.545 | 0.066 |  |
| burst | open | forward | 1.496 | 1.495 | 1.503 | 1.484 | 1.494 | 2.411 | 2.275 | 1.771 | 1.664 | 1.472 | 0.021 |  |
| burst | open | reverse | 1.597 | 1.584 | 1.587 | 1.598 | 1.452 | 2.340 | 2.212 | 1.712 | 1.609 | 1.439 | 0.015 |  |
| burst | reserved | forward | 1.410 | 1.444 | 1.429 | 1.420 | 1.418 | 2.379 | 2.183 | 1.708 | 1.613 | 1.424 | 0.024 |  |
| burst | reserved | reverse | 1.445 | 1.491 | 1.466 | 1.420 | 1.418 | 2.298 | 2.212 | 1.703 | 1.602 | 1.425 | 0.071 |  |
| invalid | open | forward | 0.443 | 0.481 | 0.471 | 0.467 | 0.451 | 1.295 | 1.163 | 0.477 | 0.465 | 0.459 | 0.028 |  |
| invalid | open | reverse | 0.504 | 0.546 | 0.456 | 0.504 | 0.446 | 1.275 | 1.150 | 0.479 | 0.463 | 0.447 | 0.048 |  |
| invalid | reserved | forward | 0.438 | 0.466 | 0.426 | 0.435 | 0.453 | 1.251 | 1.141 | 0.457 | 0.476 | 0.447 | 0.030 |  |
| invalid | reserved | reverse | 0.472 | 0.455 | 0.445 | 0.454 | 0.432 | 1.261 | 1.139 | 0.489 | 0.472 | 0.426 | 0.027 |  |
| pulse | open | forward | 1.511 | 1.507 | 1.518 | 1.505 | 1.483 | 2.458 | 2.231 | 1.795 | 1.705 | 1.496 | 0.012 |  |
| pulse | open | reverse | 1.524 | 1.509 | 1.486 | 1.461 | 1.450 | 2.389 | 2.255 | 1.765 | 1.631 | 1.468 | 0.048 |  |
| pulse | reserved | forward | 1.424 | 1.423 | 1.420 | 1.420 | 1.437 | 2.396 | 2.180 | 1.729 | 1.608 | 1.440 | 0.003 |  |
| pulse | reserved | reverse | 1.446 | 1.449 | 1.426 | 1.428 | 1.441 | 2.378 | 2.202 | 1.740 | 1.624 | 1.446 | 0.021 |  |
| sparse | open | forward | 2.645 | 2.629 | 2.656 | 2.659 | 2.617 | 3.375 | 3.242 | 3.087 | 3.071 | 2.616 | 0.030 |  |
| sparse | open | reverse | 2.753 | 2.745 | 2.749 | 2.747 | 2.543 | 3.305 | 3.093 | 2.937 | 2.989 | 2.542 | 0.003 |  |
| sparse | reserved | forward | 2.502 | 2.534 | 2.521 | 2.485 | 2.509 | 3.225 | 3.061 | 2.918 | 2.925 | 2.498 | 0.049 |  |
| sparse | reserved | reverse | 2.493 | 2.479 | 2.525 | 2.483 | 2.535 | 3.203 | 3.055 | 2.939 | 2.928 | 2.517 | 0.032 |  |
| above | open | forward | 0.445 | 0.476 | 0.463 | 0.477 | 0.438 | 1.288 | 1.169 | 0.454 | 0.460 | 0.467 | 0.029 |  |
| above | open | reverse | 0.450 | 0.458 | 0.461 | 0.434 | 0.447 | 1.264 | 1.157 | 0.472 | 0.459 | 0.447 | 0.024 |  |
| above | reserved | forward | 0.429 | 0.457 | 0.462 | 0.448 | 0.440 | 1.253 | 1.154 | 0.458 | 0.462 | 0.469 | 0.033 |  |
| above | reserved | reverse | 0.461 | 0.455 | 0.443 | 0.447 | 0.476 | 1.296 | 1.148 | 0.467 | 0.467 | 0.469 | 0.019 |  |
| intervals | open | forward | 1.647 | 1.701 | 1.637 | 1.705 | 1.638 | 2.295 | 2.288 | 1.835 | 1.935 | 1.651 | 0.013 |  |
| intervals | open | reverse | 1.652 | 1.714 | 1.671 | 1.750 | 1.571 | 2.190 | 2.210 | 1.807 | 1.816 | 1.565 | 0.036 |  |
| intervals | reserved | forward | 1.540 | 1.613 | 1.551 | 1.588 | 1.571 | 2.177 | 2.207 | 1.833 | 1.831 | 1.585 | 0.025 |  |
| intervals | reserved | reverse | 1.548 | 1.599 | 1.537 | 1.607 | 1.560 | 2.168 | 2.195 | 1.790 | 1.850 | 1.553 | 0.011 |  |
| short | open | forward | 2.068 | 2.082 | 2.069 | 2.129 | 2.075 | 2.366 | 2.388 | 2.470 | 2.447 | 2.074 | 0.047 |  |
| short | open | reverse | 2.140 | 2.162 | 2.087 | 2.176 | 1.985 | 2.255 | 2.247 | 2.299 | 2.327 | 1.964 | 0.052 |  |
| short | reserved | forward | 1.971 | 2.017 | 1.973 | 2.048 | 1.954 | 2.235 | 2.234 | 2.307 | 2.329 | 1.979 | 0.031 |  |
| short | reserved | reverse | 1.947 | 2.030 | 1.955 | 2.021 | 1.970 | 2.213 | 2.242 | 2.282 | 2.327 | 1.993 | 0.023 |  |
| irregular | open | forward | 3.011 | 2.976 | 2.986 | 2.962 | 3.005 | 3.206 | 3.101 | 3.304 | 3.297 | 3.035 | 0.031 |  |
| irregular | open | reverse | 3.016 | 3.038 | 3.020 | 3.016 | 2.862 | 3.060 | 2.964 | 3.114 | 3.131 | 2.845 | 0.022 |  |
| irregular | reserved | forward | 2.816 | 2.818 | 2.821 | 2.850 | 2.832 | 3.063 | 2.964 | 3.078 | 3.099 | 2.833 | 0.032 |  |
| irregular | reserved | reverse | 2.903 | 2.895 | 2.899 | 2.824 | 2.845 | 3.044 | 2.939 | 3.105 | 3.126 | 2.872 | 0.071 |  |
| islands | open | forward | 1.582 | 1.589 | 1.566 | 1.589 | 1.530 | 2.428 | 2.250 | 1.855 | 1.733 | 1.548 | 0.018 |  |
| islands | open | reverse | 1.631 | 1.611 | 1.636 | 1.590 | 1.533 | 2.407 | 2.199 | 1.805 | 1.704 | 1.511 | 0.022 |  |
| islands | reserved | forward | 1.482 | 1.478 | 1.475 | 1.482 | 1.507 | 2.358 | 2.171 | 1.801 | 1.666 | 1.504 | 0.006 |  |
| islands | reserved | reverse | 1.514 | 1.528 | 1.524 | 1.490 | 1.506 | 2.363 | 2.164 | 1.790 | 1.681 | 1.494 | 0.038 |  |
| switch | open | forward | 1.702 | 1.768 | 1.706 | 1.739 | 1.840 | 2.609 | 2.679 | 2.141 | 2.191 | 1.861 | 0.029 |  |
| switch | open | reverse | 1.680 | 1.760 | 1.670 | 1.748 | 1.629 | 2.304 | 2.279 | 1.873 | 1.901 | 1.606 | 0.023 |  |
| switch | reserved | forward | 1.611 | 1.652 | 1.600 | 1.623 | 1.595 | 2.254 | 2.274 | 1.895 | 1.902 | 1.590 | 0.029 |  |
| switch | reserved | reverse | 1.647 | 1.693 | 1.618 | 1.678 | 1.598 | 2.256 | 2.281 | 1.875 | 1.925 | 1.614 | 0.029 |  |
| bands | open | forward | 1.876 | 1.980 | 1.983 | 1.943 | 1.828 | 3.480 | 3.138 | 2.443 | 2.390 | 1.940 | 0.111 |  |
| bands | open | reverse | 1.772 | 1.704 | 1.803 | 1.873 | 1.725 | 3.027 | 2.848 | 2.115 | 2.205 | 1.716 | 0.169 |  |
| bands | reserved | forward | 1.728 | 1.714 | 1.716 | 1.720 | 1.711 | 3.029 | 2.832 | 2.117 | 2.124 | 1.704 | 0.012 |  |
| bands | reserved | reverse | 1.733 | 1.781 | 1.780 | 1.710 | 1.711 | 2.995 | 2.828 | 2.159 | 2.150 | 1.725 | 0.070 |  |
| drift | open | forward | 2.331 | 2.333 | 2.340 | 2.332 | 2.224 | 4.227 | 3.981 | 2.616 | 2.610 | 2.225 | 0.008 |  |
| drift | open | reverse | 2.189 | 2.201 | 2.241 | 2.226 | 2.250 | 4.094 | 3.953 | 2.649 | 2.623 | 2.252 | 0.052 |  |
| drift | reserved | forward | 2.189 | 2.215 | 2.193 | 2.180 | 2.188 | 4.083 | 3.895 | 2.609 | 2.593 | 2.242 | 0.054 |  |
| drift | reserved | reverse | 2.222 | 2.247 | 2.203 | 2.231 | 2.204 | 4.131 | 3.971 | 2.593 | 2.550 | 2.231 | 0.027 |  |
| mixedHigh | open | forward | 0.508 | 2.643 | 0.503 | 2.808 | 0.485 | 1.296 | 1.171 | 2.996 | 0.531 | 0.478 | 0.165 |  |
| mixedHigh | open | reverse | 0.615 | 2.607 | 0.496 | 2.484 | 0.502 | 1.273 | 1.140 | 2.905 | 0.550 | 0.509 | 0.123 |  |
| mixedHigh | reserved | forward | 0.470 | 2.456 | 0.476 | 2.511 | 0.510 | 1.267 | 1.128 | 2.903 | 0.548 | 0.514 | 0.055 |  |
| mixedHigh | reserved | reverse | 0.575 | 2.905 | 0.583 | 2.861 | 0.538 | 1.276 | 1.140 | 2.908 | 0.568 | 0.515 | 0.043 |  |
| rotate | open | forward | 0.476 | 2.618 | 0.482 | 2.624 | 0.548 | 1.335 | 1.234 | 3.038 | 0.552 | 0.535 | 0.013 |  |
| rotate | open | reverse | 0.528 | 2.643 | 0.525 | 2.584 | 0.495 | 1.270 | 1.148 | 2.956 | 0.566 | 0.487 | 0.058 |  |
| rotate | reserved | forward | 0.462 | 2.473 | 0.497 | 2.529 | 0.478 | 1.256 | 1.138 | 2.900 | 0.512 | 0.481 | 0.056 |  |
| rotate | reserved | reverse | 0.514 | 2.514 | 0.547 | 2.532 | 0.490 | 1.258 | 1.132 | 2.923 | 0.560 | 0.503 | 0.033 |  |
| gaps | open | forward | 3.465 | 3.885 | 3.522 | 3.889 | 3.403 | 1.394 | 1.239 | 3.974 | 3.457 | 3.471 | 0.068 |  |
| gaps | open | reverse | 3.448 | 3.830 | 3.437 | 3.799 | 3.320 | 1.282 | 1.174 | 3.680 | 3.314 | 3.286 | 0.034 |  |
| gaps | reserved | forward | 3.272 | 3.704 | 3.298 | 3.629 | 3.304 | 1.308 | 1.161 | 3.638 | 3.290 | 3.264 | 0.076 |  |
| gaps | reserved | reverse | 3.320 | 3.667 | 3.374 | 3.705 | 3.287 | 1.282 | 1.179 | 3.656 | 3.298 | 3.254 | 0.054 |  |

### i32 on Chromium 159.0.8154.58

| Input | Layout | Order | Vector | Slop | Vector B | Slop B | Peer run | C | Zig | C recent | C lanes | Peer copy | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.600 | 1.550 | 1.550 | 1.600 | 1.500 | 2.350 | 2.350 | 1.900 | 1.850 | 1.500 | 0.050 |  |
| valid | open | reverse | 1.550 | 1.600 | 1.500 | 1.500 | 1.450 | 2.250 | 2.200 | 1.750 | 1.750 | 1.500 | 0.100 |  |
| valid | reserved | forward | 1.600 | 1.650 | 1.500 | 1.550 | 1.500 | 2.300 | 2.150 | 1.800 | 1.800 | 1.450 | 0.100 |  |
| valid | reserved | reverse | 1.500 | 1.550 | 1.600 | 1.500 | 1.450 | 2.300 | 2.200 | 1.700 | 1.800 | 1.400 | 0.100 |  |
| edges | open | forward | 1.900 | 1.900 | 1.900 | 1.900 | 1.800 | 2.450 | 2.400 | 2.100 | 2.100 | 1.850 | 0.050 |  |
| edges | open | reverse | 1.900 | 1.850 | 1.900 | 2.000 | 1.750 | 2.400 | 2.300 | 2.100 | 2.050 | 1.750 | 0.150 |  |
| edges | reserved | forward | 1.950 | 1.800 | 1.850 | 1.800 | 1.900 | 2.400 | 2.300 | 2.100 | 2.150 | 1.850 | 0.100 |  |
| edges | reserved | reverse | 1.800 | 1.800 | 1.800 | 2.000 | 1.800 | 2.400 | 2.300 | 2.050 | 2.000 | 1.800 | 0.200 |  |
| scattered | open | forward | 2.700 | 2.750 | 2.700 | 2.750 | 2.700 | 6.150 | 6.000 | 3.000 | 3.100 | 2.700 | 0.000 |  |
| scattered | open | reverse | 2.800 | 2.750 | 2.700 | 2.850 | 2.600 | 5.800 | 5.700 | 3.000 | 2.950 | 2.600 | 0.100 |  |
| scattered | reserved | forward | 2.650 | 2.800 | 2.600 | 2.800 | 2.550 | 5.850 | 5.750 | 3.000 | 2.950 | 2.600 | 0.050 |  |
| scattered | reserved | reverse | 2.750 | 2.550 | 2.650 | 2.700 | 2.500 | 5.900 | 5.800 | 3.000 | 3.000 | 2.600 | 0.150 |  |
| burst | open | forward | 1.600 | 1.550 | 1.550 | 1.500 | 1.550 | 2.400 | 2.300 | 1.800 | 1.800 | 1.500 | 0.050 |  |
| burst | open | reverse | 1.600 | 1.550 | 1.600 | 1.500 | 1.500 | 2.300 | 2.200 | 1.700 | 1.700 | 1.400 | 0.100 |  |
| burst | reserved | forward | 1.500 | 1.500 | 1.500 | 1.500 | 1.550 | 2.400 | 2.250 | 1.800 | 1.850 | 1.500 | 0.050 |  |
| burst | reserved | reverse | 1.550 | 1.500 | 1.500 | 1.450 | 1.500 | 2.300 | 2.200 | 1.700 | 1.800 | 1.500 | 0.050 |  |
| invalid | open | forward | 0.450 | 0.500 | 0.450 | 0.500 | 0.400 | 1.250 | 1.200 | 0.450 | 0.500 | 0.500 | 0.100 |  |
| invalid | open | reverse | 0.500 | 0.450 | 0.450 | 0.500 | 0.500 | 1.300 | 1.200 | 0.500 | 0.400 | 0.450 | 0.050 |  |
| invalid | reserved | forward | 0.450 | 0.500 | 0.450 | 0.450 | 0.450 | 1.300 | 1.250 | 0.500 | 0.450 | 0.500 | 0.050 |  |
| invalid | reserved | reverse | 0.450 | 0.500 | 0.400 | 0.500 | 0.400 | 1.250 | 1.150 | 0.500 | 0.500 | 0.500 | 0.100 |  |
| pulse | open | forward | 1.600 | 1.750 | 1.650 | 1.600 | 1.600 | 2.400 | 2.400 | 1.850 | 1.850 | 1.550 | 0.150 |  |
| pulse | open | reverse | 1.600 | 1.600 | 1.650 | 1.700 | 1.500 | 2.300 | 2.250 | 1.700 | 1.850 | 1.500 | 0.100 |  |
| pulse | reserved | forward | 1.600 | 1.500 | 1.550 | 1.500 | 1.500 | 2.250 | 2.200 | 1.700 | 1.800 | 1.500 | 0.050 |  |
| pulse | reserved | reverse | 1.450 | 1.550 | 1.550 | 1.600 | 1.500 | 2.300 | 2.250 | 1.700 | 1.800 | 1.550 | 0.100 |  |
| sparse | open | forward | 2.800 | 2.800 | 2.750 | 2.800 | 2.650 | 3.400 | 3.250 | 3.100 | 3.200 | 2.700 | 0.050 |  |
| sparse | open | reverse | 2.750 | 2.750 | 2.650 | 2.750 | 2.500 | 3.300 | 3.050 | 2.900 | 3.100 | 2.600 | 0.100 |  |
| sparse | reserved | forward | 2.600 | 2.600 | 2.700 | 2.800 | 2.550 | 3.300 | 3.100 | 3.000 | 3.000 | 2.600 | 0.200 |  |
| sparse | reserved | reverse | 2.600 | 2.550 | 2.600 | 2.500 | 2.500 | 3.250 | 3.100 | 3.000 | 2.900 | 2.600 | 0.100 |  |
| above | open | forward | 0.400 | 0.450 | 0.400 | 0.500 | 0.500 | 1.400 | 1.200 | 0.500 | 0.500 | 0.500 | 0.050 |  |
| above | open | reverse | 0.500 | 0.500 | 0.450 | 0.450 | 0.500 | 1.300 | 1.200 | 0.450 | 0.500 | 0.400 | 0.100 |  |
| above | reserved | forward | 0.400 | 0.400 | 0.400 | 0.450 | 0.450 | 1.300 | 1.200 | 0.500 | 0.400 | 0.500 | 0.050 |  |
| above | reserved | reverse | 0.500 | 0.500 | 0.400 | 0.400 | 0.500 | 1.300 | 1.200 | 0.400 | 0.450 | 0.400 | 0.100 |  |
| intervals | open | forward | 1.700 | 1.700 | 1.600 | 1.700 | 1.700 | 2.400 | 2.300 | 2.000 | 2.000 | 1.700 | 0.100 |  |
| intervals | open | reverse | 1.650 | 1.700 | 1.700 | 1.700 | 1.700 | 2.250 | 2.300 | 1.900 | 1.900 | 1.600 | 0.100 |  |
| intervals | reserved | forward | 1.700 | 1.600 | 1.700 | 1.650 | 1.750 | 2.200 | 2.200 | 1.900 | 1.900 | 1.600 | 0.150 |  |
| intervals | reserved | reverse | 1.600 | 1.650 | 1.600 | 1.850 | 1.800 | 2.250 | 2.200 | 1.900 | 2.000 | 1.850 | 0.200 |  |
| short | open | forward | 2.100 | 2.150 | 2.100 | 2.150 | 2.150 | 2.500 | 2.550 | 2.650 | 2.600 | 2.250 | 0.100 |  |
| short | open | reverse | 2.100 | 2.250 | 2.150 | 2.200 | 2.000 | 2.300 | 2.300 | 2.400 | 2.400 | 2.000 | 0.050 |  |
| short | reserved | forward | 2.350 | 2.100 | 2.150 | 2.100 | 2.250 | 2.250 | 2.250 | 2.350 | 2.300 | 1.950 | 0.300 |  |
| short | reserved | reverse | 2.050 | 2.100 | 2.100 | 2.350 | 2.050 | 2.300 | 2.300 | 2.400 | 2.400 | 2.350 | 0.300 |  |
| irregular | open | forward | 3.100 | 3.050 | 3.100 | 3.100 | 3.050 | 3.100 | 3.150 | 3.250 | 3.350 | 3.100 | 0.050 |  |
| irregular | open | reverse | 3.050 | 3.000 | 3.000 | 3.100 | 2.900 | 3.100 | 3.050 | 3.100 | 3.200 | 2.900 | 0.100 |  |
| irregular | reserved | forward | 2.950 | 2.900 | 2.850 | 2.850 | 2.900 | 3.000 | 3.000 | 3.150 | 3.150 | 2.800 | 0.100 |  |
| irregular | reserved | reverse | 2.850 | 2.900 | 2.950 | 3.000 | 2.900 | 3.000 | 3.000 | 3.100 | 3.200 | 2.900 | 0.100 |  |
| islands | open | forward | 1.700 | 1.650 | 1.600 | 1.750 | 1.600 | 2.400 | 2.350 | 1.900 | 1.900 | 1.600 | 0.100 |  |
| islands | open | reverse | 1.600 | 1.650 | 1.650 | 1.600 | 1.600 | 2.300 | 2.300 | 1.800 | 1.900 | 1.600 | 0.050 |  |
| islands | reserved | forward | 1.600 | 1.550 | 1.550 | 1.550 | 1.600 | 2.150 | 2.200 | 1.850 | 1.800 | 1.600 | 0.050 |  |
| islands | reserved | reverse | 1.600 | 1.600 | 1.550 | 1.600 | 1.500 | 2.250 | 2.250 | 1.750 | 1.900 | 1.550 | 0.050 |  |
| switch | open | forward | 1.800 | 1.850 | 1.900 | 1.800 | 1.700 | 2.450 | 2.400 | 1.950 | 2.000 | 1.600 | 0.100 |  |
| switch | open | reverse | 1.800 | 1.850 | 1.900 | 1.700 | 1.700 | 2.300 | 2.300 | 2.000 | 1.900 | 1.700 | 0.150 |  |
| switch | reserved | forward | 1.750 | 1.700 | 1.600 | 1.700 | 1.800 | 2.300 | 2.250 | 1.900 | 1.900 | 1.600 | 0.200 |  |
| switch | reserved | reverse | 1.700 | 1.650 | 1.700 | 1.700 | 1.650 | 2.300 | 2.300 | 1.900 | 1.900 | 1.750 | 0.100 |  |
| bands | open | forward | 1.950 | 1.900 | 1.900 | 1.900 | 1.800 | 3.100 | 2.900 | 2.100 | 2.250 | 1.800 | 0.050 |  |
| bands | open | reverse | 1.900 | 1.900 | 1.800 | 1.900 | 1.800 | 3.100 | 2.900 | 2.000 | 2.200 | 1.750 | 0.100 |  |
| bands | reserved | forward | 1.800 | 1.750 | 1.800 | 1.750 | 1.800 | 3.000 | 2.800 | 2.100 | 2.250 | 1.800 | 0.000 |  |
| bands | reserved | reverse | 1.850 | 1.850 | 1.900 | 1.850 | 1.700 | 3.050 | 2.800 | 2.050 | 2.300 | 1.700 | 0.050 |  |
| drift | open | forward | 2.400 | 2.500 | 2.400 | 2.500 | 2.200 | 4.300 | 4.200 | 2.700 | 2.750 | 2.200 | 0.000 |  |
| drift | open | reverse | 2.600 | 2.550 | 2.600 | 2.600 | 2.200 | 4.150 | 4.000 | 2.650 | 2.700 | 2.300 | 0.100 |  |
| drift | reserved | forward | 2.250 | 2.200 | 2.250 | 2.250 | 2.250 | 4.050 | 3.950 | 2.600 | 2.650 | 2.250 | 0.050 |  |
| drift | reserved | reverse | 2.400 | 2.300 | 2.300 | 2.350 | 2.200 | 4.050 | 3.950 | 2.500 | 2.700 | 2.300 | 0.100 |  |
| mixedHigh | open | forward | 0.400 | 2.750 | 0.500 | 2.800 | 0.500 | 1.300 | 1.300 | 2.950 | 0.550 | 0.500 | 0.100 |  |
| mixedHigh | open | reverse | 0.550 | 2.900 | 0.600 | 3.050 | 0.500 | 1.300 | 1.200 | 2.950 | 0.600 | 0.500 | 0.150 |  |
| mixedHigh | reserved | forward | 0.450 | 2.550 | 0.500 | 2.550 | 0.500 | 1.300 | 1.100 | 2.900 | 0.600 | 0.500 | 0.050 |  |
| mixedHigh | reserved | reverse | 0.550 | 2.500 | 0.600 | 2.500 | 0.500 | 1.300 | 1.150 | 2.950 | 0.600 | 0.400 | 0.100 |  |
| rotate | open | forward | 0.500 | 2.850 | 0.500 | 2.800 | 0.500 | 1.300 | 1.200 | 3.100 | 0.600 | 0.500 | 0.050 |  |
| rotate | open | reverse | 0.550 | 2.750 | 0.500 | 2.800 | 0.500 | 1.300 | 1.200 | 2.900 | 0.550 | 0.600 | 0.100 |  |
| rotate | reserved | forward | 0.450 | 2.500 | 0.600 | 3.500 | 0.500 | 1.300 | 1.200 | 2.850 | 0.500 | 0.500 | 1.000 |  |
| rotate | reserved | reverse | 0.500 | 2.500 | 0.450 | 2.500 | 0.500 | 1.300 | 1.100 | 2.900 | 0.500 | 0.500 | 0.050 |  |
| gaps | open | forward | 3.900 | 4.350 | 3.900 | 4.350 | 3.350 | 1.300 | 1.200 | 3.800 | 3.400 | 3.300 | 0.050 |  |
| gaps | open | reverse | 3.450 | 3.850 | 3.500 | 3.900 | 3.300 | 1.300 | 1.200 | 3.650 | 3.250 | 3.300 | 0.050 |  |
| gaps | reserved | forward | 3.300 | 3.700 | 3.350 | 3.650 | 3.300 | 1.300 | 1.150 | 3.700 | 3.300 | 3.300 | 0.050 |  |
| gaps | reserved | reverse | 3.300 | 3.800 | 3.350 | 3.700 | 3.300 | 1.350 | 1.200 | 3.650 | 3.250 | 3.250 | 0.100 |  |

### i32 on Firefox 162.0

| Input | Layout | Order | Vector | Slop | Vector B | Slop B | Peer run | C | Zig | C recent | C lanes | Peer copy | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 3.500 | 4.000 | 4.000 | 4.000 | 2.000 | 3.500 | 4.000 | 3.000 | 3.000 | 2.500 | 0.500 |  |
| valid | open | reverse | 1.000 | 2.000 | 1.500 | 2.000 | 1.000 | 3.000 | 3.500 | 1.500 | 2.000 | 1.000 | 0.500 | yes |
| valid | reserved | forward | 2.500 | 2.500 | 4.000 | 2.500 | 2.500 | 7.000 | 8.000 | 3.000 | 1.500 | 3.000 | 1.500 |  |
| valid | reserved | reverse | 1.500 | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.500 | 1.000 | 1.000 |  |
| edges | open | forward | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| edges | open | reverse | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 3.000 | 3.000 | 1.000 | 2.000 | 2.000 | 0.500 |  |
| edges | reserved | forward | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 | 3.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| edges | reserved | reverse | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| scattered | open | forward | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 7.000 | 6.000 | 3.500 | 4.000 | 3.000 | 1.000 |  |
| scattered | open | reverse | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 5.500 | 6.500 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| scattered | reserved | forward | 2.000 | 2.500 | 2.500 | 2.000 | 2.500 | 6.500 | 7.000 | 3.000 | 3.500 | 3.000 | 0.500 |  |
| scattered | reserved | reverse | 3.000 | 3.500 | 2.500 | 2.000 | 3.000 | 6.500 | 6.500 | 3.000 | 3.000 | 3.000 | 1.500 |  |
| burst | open | forward | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 3.500 | 3.000 | 1.500 | 2.000 | 1.000 | 0.500 | yes |
| burst | open | reverse | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 3.000 | 3.000 | 1.500 | 2.000 | 1.500 | 0.500 |  |
| burst | reserved | forward | 1.500 | 2.000 | 1.500 | 1.500 | 1.500 | 3.000 | 3.000 | 1.500 | 1.500 | 1.000 | 0.500 | yes |
| burst | reserved | reverse | 1.500 | 2.000 | 0.500 | 1.000 | 1.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 1.000 | yes |
| invalid | open | forward | 0.000 | 0.000 | 1.000 | 0.500 | 1.000 | 2.000 | 2.000 | 0.000 | 0.500 | 0.000 | 1.000 | yes |
| invalid | open | reverse | 1.000 | 0.500 | 0.500 | 0.500 | 0.500 | 2.000 | 2.000 | 0.000 | 0.500 | 1.000 | 0.500 | yes |
| invalid | reserved | forward | 0.000 | 1.000 | 0.500 | 0.500 | 0.000 | 2.000 | 2.000 | 0.000 | 0.000 | 0.500 | 0.500 | yes |
| invalid | reserved | reverse | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.500 | 2.000 | 0.000 | 0.000 | 1.000 | 0.500 | yes |
| pulse | open | forward | 1.000 | 1.500 | 1.500 | 1.000 | 1.500 | 4.000 | 3.000 | 1.500 | 2.000 | 1.000 | 0.500 |  |
| pulse | open | reverse | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 3.000 | 3.000 | 1.000 | 2.000 | 1.000 | 1.000 | yes |
| pulse | reserved | forward | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 3.000 | 4.000 | 2.000 | 1.000 | 1.500 | 1.000 | yes |
| pulse | reserved | reverse | 1.500 | 1.500 | 2.000 | 1.000 | 1.000 | 3.000 | 3.000 | 1.500 | 2.000 | 1.500 | 0.500 | yes |
| sparse | open | forward | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 1.000 |  |
| sparse | open | reverse | 2.000 | 3.000 | 2.500 | 3.000 | 2.000 | 4.000 | 4.000 | 3.000 | 3.500 | 2.500 | 0.500 |  |
| sparse | reserved | forward | 3.000 | 2.500 | 3.000 | 3.000 | 2.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| sparse | reserved | reverse | 3.000 | 3.000 | 2.500 | 2.500 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.500 |  |
| above | open | forward | 0.500 | 0.500 | 1.000 | 0.000 | 0.500 | 2.000 | 2.000 | 0.500 | 1.000 | 0.000 | 0.500 | yes |
| above | open | reverse | 1.000 | 0.000 | 1.000 | 1.000 | 0.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| above | reserved | forward | 0.500 | 0.000 | 0.500 | 0.000 | 0.000 | 2.000 | 2.000 | 1.000 | 0.500 | 0.500 | 0.500 | yes |
| above | reserved | reverse | 0.000 | 0.000 | 0.000 | 0.500 | 1.000 | 2.000 | 2.000 | 0.500 | 1.000 | 1.000 | 0.500 | yes |
| intervals | open | forward | 1.500 | 2.000 | 1.500 | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| intervals | open | reverse | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| intervals | reserved | forward | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| intervals | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.500 | 1.000 | 1.000 |  |
| short | open | forward | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 2.500 | 2.000 | 0.500 |  |
| short | open | reverse | 2.500 | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 2.500 | 2.000 | 0.500 |  |
| short | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| short | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 0.000 |  |
| irregular | open | forward | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 1.000 |  |
| irregular | open | reverse | 3.500 | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| irregular | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| irregular | reserved | reverse | 3.500 | 3.000 | 4.000 | 3.500 | 3.000 | 4.000 | 3.500 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| islands | open | forward | 1.500 | 2.000 | 1.000 | 1.500 | 2.000 | 3.500 | 3.000 | 1.500 | 2.000 | 1.000 | 1.000 |  |
| islands | open | reverse | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 5.000 | 6.500 | 3.500 | 4.000 | 2.000 | 1.000 |  |
| islands | reserved | forward | 1.000 | 1.500 | 1.000 | 2.000 | 1.500 | 3.000 | 3.500 | 1.500 | 2.000 | 1.000 | 0.500 | yes |
| islands | reserved | reverse | 2.000 | 1.500 | 2.000 | 1.500 | 2.000 | 3.500 | 3.000 | 2.000 | 1.000 | 1.500 | 0.500 | yes |
| switch | open | forward | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | open | reverse | 2.000 | 1.500 | 1.500 | 1.500 | 2.000 | 2.500 | 2.000 | 2.500 | 2.000 | 2.000 | 0.500 |  |
| switch | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 2.000 | 2.000 | 0.000 |  |
| switch | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.000 | 2.500 | 2.000 | 2.000 | 0.500 | yes |
| bands | open | forward | 2.500 | 2.000 | 2.000 | 2.000 | 1.500 | 4.000 | 4.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| bands | open | reverse | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| bands | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| bands | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| drift | open | forward | 3.000 | 3.000 | 2.500 | 3.500 | 2.500 | 5.000 | 4.500 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| drift | open | reverse | 2.500 | 2.000 | 3.000 | 2.500 | 2.000 | 5.000 | 4.500 | 3.000 | 2.000 | 2.500 | 0.500 |  |
| drift | reserved | forward | 2.500 | 2.000 | 2.500 | 2.500 | 2.000 | 5.000 | 4.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| drift | reserved | reverse | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 4.500 | 5.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| mixedHigh | open | forward | 0.500 | 3.000 | 1.000 | 2.000 | 0.000 | 2.000 | 1.000 | 3.000 | 1.000 | 0.000 | 1.000 | yes |
| mixedHigh | open | reverse | 0.000 | 3.000 | 0.500 | 2.000 | 0.500 | 2.000 | 1.500 | 3.000 | 1.000 | 0.000 | 1.000 | yes |
| mixedHigh | reserved | forward | 0.500 | 2.000 | 0.500 | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 | 0.000 | 0.000 | 1.000 | yes |
| mixedHigh | reserved | reverse | 1.000 | 2.000 | 0.000 | 2.500 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 0.000 | 1.000 | yes |
| rotate | open | forward | 0.000 | 2.500 | 0.000 | 3.500 | 0.500 | 2.000 | 2.000 | 3.500 | 1.000 | 1.000 | 1.000 | yes |
| rotate | open | reverse | 0.500 | 3.000 | 1.000 | 2.500 | 0.500 | 2.000 | 2.000 | 4.000 | 0.000 | 1.000 | 0.500 | yes |
| rotate | reserved | forward | 0.500 | 2.500 | 0.500 | 2.000 | 0.000 | 2.000 | 2.000 | 3.000 | 0.000 | 1.000 | 1.000 | yes |
| rotate | reserved | reverse | 0.000 | 2.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.500 | 3.000 | 0.000 | 1.000 | 1.000 | yes |
| gaps | open | forward | 4.000 | 5.000 | 4.500 | 4.500 | 4.000 | 2.000 | 1.500 | 4.000 | 3.500 | 3.500 | 0.500 |  |
| gaps | open | reverse | 9.000 | 9.500 | 12.500 | 8.500 | 4.000 | 1.500 | 1.500 | 4.000 | 3.500 | 4.000 | 3.500 |  |
| gaps | reserved | forward | 3.000 | 4.000 | 3.500 | 4.000 | 4.000 | 2.000 | 2.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| gaps | reserved | reverse | 8.000 | 7.000 | 7.500 | 9.500 | 6.500 | 3.000 | 3.500 | 8.000 | 8.000 | 8.000 | 2.500 |  |

### i32 on WebKit 27.2

| Input | Layout | Order | Vector | Slop | Vector B | Slop B | Peer run | C | Zig | C recent | C lanes | Peer copy | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.000 | 1.500 | 2.000 | 2.000 | 0.500 |  |
| valid | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.500 | 1.000 | 2.000 | 2.000 | 0.000 |  |
| valid | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| valid | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| edges | open | forward | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| edges | open | reverse | 3.000 | 2.500 | 2.500 | 3.000 | 2.500 | 4.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| edges | reserved | forward | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| edges | reserved | reverse | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 4.000 | 3.000 | 0.500 |  |
| scattered | open | forward | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 6.500 | 7.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| scattered | open | reverse | 3.500 | 4.000 | 4.000 | 3.000 | 3.500 | 6.000 | 7.000 | 3.000 | 3.000 | 4.000 | 1.000 |  |
| scattered | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 8.000 | 8.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| scattered | reserved | reverse | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 8.000 | 8.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| burst | open | forward | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 1.000 | 1.500 | 2.000 | 0.500 |  |
| burst | open | reverse | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.500 | 2.000 | 1.000 |  |
| burst | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 4.000 | 3.000 | 0.000 |  |
| invalid | open | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 0.500 | 1.000 | 1.000 | 0.000 | yes |
| invalid | open | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| invalid | reserved | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 0.500 | 1.000 | 0.000 | yes |
| invalid | reserved | reverse | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| pulse | open | forward | 3.000 | 2.000 | 2.500 | 3.000 | 2.000 | 3.000 | 3.000 | 1.500 | 1.500 | 2.000 | 1.000 |  |
| pulse | open | reverse | 2.000 | 2.500 | 2.000 | 2.500 | 2.000 | 3.000 | 3.000 | 1.500 | 1.500 | 2.000 | 0.000 |  |
| pulse | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| pulse | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.500 | 3.500 | 3.000 | 0.000 |  |
| sparse | open | forward | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| sparse | open | reverse | 3.500 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 0.500 |  |
| sparse | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| sparse | reserved | reverse | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 6.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| above | open | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| above | open | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 0.000 | 0.000 | 1.000 | 0.000 | yes |
| above | reserved | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| above | reserved | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| intervals | open | forward | 3.000 | 2.500 | 3.000 | 2.500 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| intervals | open | reverse | 2.500 | 3.000 | 3.000 | 2.500 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| intervals | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| intervals | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| short | open | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| short | open | reverse | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| short | reserved | forward | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| short | reserved | reverse | 3.500 | 4.000 | 4.000 | 3.500 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| irregular | open | forward | 3.500 | 4.000 | 4.000 | 3.500 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 0.500 |  |
| irregular | open | reverse | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 0.000 |  |
| irregular | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.500 | 5.000 | 4.000 | 0.000 |  |
| irregular | reserved | reverse | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 5.000 | 4.500 | 5.000 | 5.000 | 4.000 | 0.500 |  |
| islands | open | forward | 2.000 | 2.000 | 2.500 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | open | reverse | 2.500 | 2.000 | 2.500 | 2.500 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| islands | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.500 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| switch | open | forward | 2.500 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| switch | open | reverse | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| switch | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| bands | open | forward | 3.000 | 2.500 | 3.000 | 2.500 | 2.500 | 4.000 | 4.000 | 2.000 | 2.000 | 2.500 | 0.000 |  |
| bands | open | reverse | 2.500 | 3.000 | 2.000 | 2.500 | 3.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| bands | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.500 | 3.000 | 3.000 | 1.000 |  |
| bands | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 6.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| drift | open | forward | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 2.500 | 2.500 | 3.000 | 0.500 |  |
| drift | open | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.500 | 5.000 | 2.500 | 2.500 | 3.000 | 0.000 |  |
| drift | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 6.000 | 6.000 | 4.000 | 4.000 | 4.000 | 0.500 |  |
| drift | reserved | reverse | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 6.000 | 6.000 | 4.000 | 4.000 | 4.000 | 0.500 |  |
| mixedHigh | open | forward | 0.500 | 4.000 | 1.000 | 3.500 | 0.500 | 2.000 | 2.000 | 3.000 | 0.500 | 0.500 | 0.500 | yes |
| mixedHigh | open | reverse | 1.000 | 4.000 | 1.000 | 3.500 | 0.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | yes |
| mixedHigh | reserved | forward | 1.000 | 4.000 | 0.500 | 4.000 | 1.000 | 2.000 | 3.000 | 5.000 | 0.000 | 1.000 | 0.500 | yes |
| mixedHigh | reserved | reverse | 0.500 | 4.000 | 0.500 | 4.000 | 0.500 | 2.000 | 3.000 | 5.000 | 1.000 | 0.500 | 0.000 | yes |
| rotate | open | forward | 1.000 | 3.000 | 1.000 | 3.500 | 1.000 | 2.000 | 2.000 | 3.000 | 0.500 | 1.000 | 0.500 | yes |
| rotate | open | reverse | 1.000 | 3.000 | 0.000 | 3.500 | 1.000 | 2.000 | 2.000 | 3.000 | 0.500 | 0.500 | 1.000 | yes |
| rotate | reserved | forward | 0.500 | 4.000 | 1.000 | 4.000 | 1.000 | 2.500 | 3.000 | 5.000 | 1.000 | 0.500 | 0.500 | yes |
| rotate | reserved | reverse | 1.000 | 4.000 | 0.500 | 4.000 | 1.000 | 2.000 | 3.000 | 4.500 | 1.000 | 1.000 | 0.500 | yes |
| gaps | open | forward | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 4.000 | 3.000 | 3.500 | 1.000 |  |
| gaps | open | reverse | 4.000 | 5.000 | 4.000 | 4.500 | 4.000 | 2.000 | 2.000 | 4.000 | 3.000 | 3.500 | 0.500 |  |
| gaps | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 3.000 | 4.500 | 4.000 | 3.500 | 0.500 |  |
| gaps | reserved | reverse | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 2.000 | 3.000 | 4.000 | 4.000 | 4.000 | 0.500 |  |

### i64 on Node v26.14.0

| Input | Layout | Order | Vector | Slop | Vector B | Slop B | Peer run | C | Zig | C recent | C lanes | Peer copy | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.574 | 1.589 | 1.553 | 1.541 | 1.613 | 2.339 | 2.310 | 1.917 | 1.926 | 1.539 | 0.074 |  |
| valid | open | reverse | 1.567 | 1.565 | 1.578 | 1.539 | 1.657 | 2.410 | 2.405 | 1.980 | 1.956 | 1.642 | 0.026 |  |
| valid | reserved | forward | 1.608 | 1.605 | 1.598 | 1.592 | 1.588 | 2.413 | 2.349 | 1.926 | 1.944 | 1.569 | 0.020 |  |
| valid | reserved | reverse | 1.614 | 1.559 | 1.562 | 1.563 | 1.588 | 2.367 | 2.314 | 1.864 | 1.883 | 1.565 | 0.053 |  |
| edges | open | forward | 1.857 | 1.886 | 1.901 | 1.871 | 1.868 | 2.530 | 2.419 | 2.185 | 2.216 | 1.846 | 0.044 |  |
| edges | open | reverse | 1.935 | 1.957 | 1.924 | 1.983 | 1.815 | 2.536 | 2.364 | 2.184 | 2.163 | 1.879 | 0.064 |  |
| edges | reserved | forward | 1.839 | 1.870 | 1.913 | 1.936 | 1.958 | 2.515 | 2.468 | 2.250 | 2.238 | 1.874 | 0.084 |  |
| edges | reserved | reverse | 2.003 | 2.015 | 1.933 | 1.896 | 1.802 | 2.503 | 2.353 | 2.173 | 2.165 | 1.814 | 0.119 |  |
| scattered | open | forward | 2.529 | 2.559 | 2.538 | 2.547 | 2.568 | 5.668 | 5.646 | 2.983 | 2.998 | 2.540 | 0.029 |  |
| scattered | open | reverse | 2.611 | 2.606 | 2.534 | 2.610 | 2.495 | 5.514 | 5.639 | 2.962 | 3.010 | 2.507 | 0.078 |  |
| scattered | reserved | forward | 2.540 | 2.543 | 2.533 | 2.524 | 2.540 | 5.589 | 5.780 | 3.024 | 2.990 | 2.571 | 0.032 |  |
| scattered | reserved | reverse | 2.532 | 2.514 | 2.559 | 2.575 | 2.641 | 5.896 | 5.859 | 3.071 | 3.039 | 2.613 | 0.060 |  |
| burst | open | forward | 1.614 | 1.587 | 1.563 | 1.593 | 1.599 | 2.357 | 2.327 | 1.884 | 1.868 | 1.590 | 0.051 |  |
| burst | open | reverse | 1.780 | 1.682 | 1.653 | 1.701 | 1.573 | 2.461 | 2.333 | 1.932 | 1.889 | 1.629 | 0.127 |  |
| burst | reserved | forward | 1.553 | 1.580 | 1.560 | 1.591 | 1.599 | 2.419 | 2.313 | 1.896 | 1.886 | 1.592 | 0.011 |  |
| burst | reserved | reverse | 1.566 | 1.543 | 1.560 | 1.559 | 1.713 | 2.538 | 2.458 | 1.989 | 2.061 | 1.845 | 0.132 |  |
| invalid | open | forward | 1.123 | 1.171 | 1.179 | 1.204 | 1.123 | 1.572 | 1.454 | 1.123 | 1.178 | 1.209 | 0.085 |  |
| invalid | open | reverse | 1.168 | 1.217 | 1.184 | 1.216 | 1.060 | 1.470 | 1.395 | 1.095 | 1.055 | 1.068 | 0.016 |  |
| invalid | reserved | forward | 1.252 | 1.174 | 1.275 | 1.172 | 1.083 | 1.502 | 1.482 | 1.115 | 1.147 | 1.076 | 0.023 |  |
| invalid | reserved | reverse | 1.128 | 1.040 | 1.085 | 1.231 | 1.082 | 1.505 | 1.411 | 1.067 | 1.121 | 1.063 | 0.191 |  |
| pulse | open | forward | 1.654 | 1.689 | 1.720 | 1.620 | 1.583 | 2.405 | 2.284 | 1.919 | 1.940 | 1.569 | 0.069 |  |
| pulse | open | reverse | 1.649 | 1.727 | 1.694 | 1.706 | 1.682 | 2.481 | 2.432 | 1.952 | 2.029 | 1.711 | 0.044 |  |
| pulse | reserved | forward | 1.650 | 1.606 | 1.542 | 1.592 | 1.636 | 2.351 | 2.322 | 1.952 | 1.956 | 1.675 | 0.108 |  |
| pulse | reserved | reverse | 1.553 | 1.583 | 1.639 | 1.550 | 1.562 | 2.361 | 2.324 | 1.894 | 1.934 | 1.579 | 0.086 |  |
| sparse | open | forward | 2.510 | 2.533 | 2.504 | 2.541 | 2.527 | 3.118 | 3.141 | 3.014 | 3.034 | 2.527 | 0.008 |  |
| sparse | open | reverse | 2.555 | 2.579 | 2.571 | 2.605 | 2.484 | 3.078 | 3.135 | 2.990 | 2.995 | 2.488 | 0.027 |  |
| sparse | reserved | forward | 2.535 | 2.568 | 2.561 | 2.666 | 2.513 | 3.190 | 3.196 | 3.070 | 3.125 | 2.584 | 0.098 |  |
| sparse | reserved | reverse | 2.465 | 2.545 | 2.477 | 2.490 | 2.539 | 3.188 | 3.210 | 3.020 | 3.023 | 2.536 | 0.054 |  |
| above | open | forward | 1.077 | 1.129 | 1.229 | 1.155 | 1.032 | 1.481 | 1.388 | 1.080 | 1.076 | 1.095 | 0.153 |  |
| above | open | reverse | 1.251 | 1.257 | 1.179 | 1.308 | 1.038 | 1.486 | 1.421 | 1.083 | 1.053 | 1.050 | 0.071 |  |
| above | reserved | forward | 1.078 | 1.218 | 1.242 | 1.157 | 1.076 | 1.595 | 1.433 | 1.107 | 1.103 | 1.141 | 0.164 |  |
| above | reserved | reverse | 1.065 | 1.081 | 1.046 | 1.049 | 1.159 | 1.526 | 1.472 | 1.167 | 1.195 | 1.093 | 0.066 |  |
| intervals | open | forward | 1.780 | 1.770 | 1.859 | 1.793 | 1.753 | 2.253 | 2.130 | 1.885 | 1.893 | 1.801 | 0.079 |  |
| intervals | open | reverse | 1.727 | 1.757 | 1.756 | 1.709 | 1.725 | 2.261 | 2.128 | 1.883 | 1.915 | 1.778 | 0.053 |  |
| intervals | reserved | forward | 1.753 | 1.738 | 1.771 | 1.852 | 1.835 | 2.467 | 2.399 | 2.287 | 2.163 | 1.810 | 0.114 |  |
| intervals | reserved | reverse | 1.795 | 1.719 | 1.743 | 1.743 | 1.758 | 2.259 | 2.171 | 1.910 | 1.972 | 1.793 | 0.052 |  |
| short | open | forward | 2.048 | 2.035 | 2.036 | 2.005 | 1.984 | 2.324 | 2.215 | 2.293 | 2.306 | 1.980 | 0.030 |  |
| short | open | reverse | 2.009 | 2.022 | 1.995 | 2.054 | 1.992 | 2.381 | 2.195 | 2.272 | 2.305 | 1.963 | 0.032 |  |
| short | reserved | forward | 2.057 | 2.153 | 2.024 | 2.239 | 2.267 | 2.473 | 2.773 | 2.494 | 2.527 | 2.156 | 0.110 |  |
| short | reserved | reverse | 1.940 | 1.972 | 1.972 | 1.958 | 2.125 | 2.421 | 2.339 | 2.550 | 2.450 | 2.125 | 0.032 |  |
| irregular | open | forward | 2.911 | 2.969 | 2.937 | 2.945 | 2.862 | 3.082 | 2.988 | 3.145 | 3.141 | 2.883 | 0.026 |  |
| irregular | open | reverse | 2.841 | 2.900 | 2.870 | 2.896 | 2.899 | 3.058 | 2.941 | 3.129 | 3.166 | 2.855 | 0.044 |  |
| irregular | reserved | forward | 2.876 | 2.897 | 2.934 | 2.922 | 2.951 | 3.195 | 3.042 | 3.301 | 3.232 | 2.948 | 0.058 |  |
| irregular | reserved | reverse | 2.896 | 2.937 | 2.856 | 2.914 | 3.169 | 3.263 | 3.400 | 3.440 | 3.540 | 3.095 | 0.073 |  |
| islands | open | forward | 1.687 | 1.651 | 1.654 | 1.639 | 1.660 | 2.339 | 2.319 | 2.028 | 1.960 | 1.677 | 0.033 |  |
| islands | open | reverse | 1.700 | 1.730 | 1.680 | 1.684 | 1.600 | 2.340 | 2.286 | 1.961 | 1.975 | 1.676 | 0.076 |  |
| islands | reserved | forward | 1.679 | 1.647 | 1.684 | 1.737 | 1.802 | 2.485 | 2.444 | 2.037 | 2.061 | 1.782 | 0.091 |  |
| islands | reserved | reverse | 1.671 | 1.600 | 1.577 | 1.640 | 1.717 | 2.395 | 2.369 | 2.018 | 1.985 | 1.704 | 0.094 |  |
| switch | open | forward | 1.825 | 1.822 | 1.804 | 1.820 | 1.780 | 2.336 | 2.244 | 1.948 | 1.989 | 1.793 | 0.020 |  |
| switch | open | reverse | 1.881 | 1.835 | 1.865 | 1.859 | 1.785 | 2.365 | 2.279 | 1.975 | 1.964 | 1.803 | 0.024 |  |
| switch | reserved | forward | 1.960 | 1.900 | 1.996 | 1.803 | 1.913 | 2.448 | 2.301 | 2.090 | 2.081 | 1.950 | 0.097 |  |
| switch | reserved | reverse | 1.803 | 1.826 | 1.868 | 1.801 | 1.851 | 2.388 | 2.304 | 2.012 | 2.063 | 1.815 | 0.065 |  |
| bands | open | forward | 1.812 | 1.818 | 1.873 | 1.860 | 1.794 | 2.918 | 2.951 | 2.258 | 2.237 | 1.798 | 0.061 |  |
| bands | open | reverse | 1.914 | 1.851 | 1.842 | 1.846 | 1.828 | 2.965 | 2.968 | 2.276 | 2.224 | 1.819 | 0.072 |  |
| bands | reserved | forward | 2.120 | 1.940 | 1.991 | 2.071 | 1.967 | 3.123 | 3.094 | 2.362 | 2.310 | 1.996 | 0.131 |  |
| bands | reserved | reverse | 1.772 | 1.779 | 1.843 | 1.779 | 1.876 | 2.966 | 2.991 | 2.268 | 2.294 | 1.858 | 0.071 |  |
| drift | open | forward | 2.263 | 2.250 | 2.249 | 2.305 | 2.215 | 3.972 | 3.971 | 2.717 | 2.674 | 2.242 | 0.055 |  |
| drift | open | reverse | 2.296 | 2.251 | 2.263 | 2.238 | 2.237 | 3.909 | 3.972 | 2.691 | 2.704 | 2.239 | 0.033 |  |
| drift | reserved | forward | 2.372 | 2.309 | 2.456 | 2.308 | 2.439 | 4.094 | 4.089 | 2.722 | 2.910 | 2.289 | 0.150 |  |
| drift | reserved | reverse | 2.412 | 2.399 | 2.332 | 2.315 | 2.329 | 4.023 | 4.033 | 2.800 | 2.771 | 2.393 | 0.084 |  |
| mixedHigh | open | forward | 1.365 | 2.476 | 1.431 | 2.440 | 1.169 | 1.542 | 1.387 | 3.013 | 1.231 | 1.171 | 0.066 |  |
| mixedHigh | open | reverse | 1.117 | 2.459 | 1.186 | 2.453 | 1.226 | 1.515 | 1.469 | 2.957 | 1.220 | 1.162 | 0.069 |  |
| mixedHigh | reserved | forward | 1.288 | 2.599 | 1.205 | 2.620 | 1.396 | 1.573 | 1.520 | 3.125 | 1.411 | 1.281 | 0.115 |  |
| mixedHigh | reserved | reverse | 1.185 | 2.501 | 1.111 | 2.461 | 1.464 | 1.648 | 1.645 | 3.364 | 1.466 | 1.433 | 0.073 |  |
| rotate | open | forward | 1.299 | 2.652 | 1.402 | 2.633 | 1.147 | 1.495 | 1.366 | 2.961 | 1.190 | 1.142 | 0.103 |  |
| rotate | open | reverse | 1.190 | 2.487 | 1.182 | 2.447 | 1.159 | 1.481 | 1.383 | 2.928 | 1.187 | 1.133 | 0.040 |  |
| rotate | reserved | forward | 1.255 | 2.500 | 1.191 | 2.583 | 1.255 | 1.539 | 1.480 | 3.021 | 1.366 | 1.339 | 0.084 |  |
| rotate | reserved | reverse | 1.155 | 2.426 | 1.180 | 2.423 | 1.211 | 1.527 | 1.424 | 3.063 | 1.273 | 1.181 | 0.030 |  |
| gaps | open | forward | 3.401 | 3.694 | 3.416 | 3.674 | 3.380 | 1.526 | 1.471 | 3.662 | 3.380 | 3.399 | 0.021 |  |
| gaps | open | reverse | 3.411 | 3.684 | 3.437 | 3.678 | 3.376 | 1.496 | 1.416 | 3.701 | 3.388 | 3.401 | 0.026 |  |
| gaps | reserved | forward | 3.401 | 3.686 | 3.379 | 3.809 | 3.409 | 1.649 | 1.456 | 3.693 | 3.472 | 3.479 | 0.124 |  |
| gaps | reserved | reverse | 3.366 | 3.732 | 3.416 | 3.709 | 3.483 | 1.635 | 1.537 | 3.825 | 3.528 | 3.645 | 0.162 |  |

### i64 on Chromium 159.0.8154.58

| Input | Layout | Order | Vector | Slop | Vector B | Slop B | Peer run | C | Zig | C recent | C lanes | Peer copy | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.600 | 1.550 | 1.500 | 1.600 | 1.600 | 2.400 | 2.400 | 2.100 | 2.000 | 1.700 | 0.100 |  |
| valid | open | reverse | 1.550 | 1.600 | 1.600 | 1.600 | 1.550 | 2.350 | 2.400 | 2.000 | 1.900 | 1.600 | 0.050 |  |
| valid | reserved | forward | 1.650 | 1.650 | 1.600 | 1.650 | 1.700 | 2.400 | 2.300 | 2.000 | 1.850 | 1.600 | 0.100 |  |
| valid | reserved | reverse | 2.050 | 1.700 | 1.850 | 2.050 | 1.750 | 2.450 | 2.400 | 2.000 | 1.950 | 1.700 | 0.350 |  |
| edges | open | forward | 1.800 | 2.050 | 2.050 | 1.850 | 1.800 | 2.500 | 2.400 | 2.300 | 2.200 | 1.900 | 0.250 |  |
| edges | open | reverse | 1.850 | 1.950 | 1.900 | 1.850 | 1.900 | 2.450 | 2.350 | 2.300 | 2.200 | 1.800 | 0.100 |  |
| edges | reserved | forward | 2.050 | 2.050 | 2.000 | 2.050 | 2.000 | 2.550 | 2.350 | 2.350 | 2.200 | 1.800 | 0.200 |  |
| edges | reserved | reverse | 1.900 | 1.800 | 1.900 | 2.050 | 1.900 | 2.550 | 2.400 | 2.350 | 2.250 | 2.000 | 0.250 |  |
| scattered | open | forward | 2.550 | 2.500 | 2.600 | 2.450 | 2.550 | 5.600 | 5.650 | 3.050 | 3.100 | 2.550 | 0.050 |  |
| scattered | open | reverse | 2.700 | 2.550 | 2.650 | 2.500 | 2.600 | 5.650 | 5.750 | 3.000 | 3.050 | 2.500 | 0.100 |  |
| scattered | reserved | forward | 2.650 | 2.650 | 2.600 | 2.750 | 2.600 | 5.600 | 5.700 | 3.050 | 3.000 | 2.500 | 0.100 |  |
| scattered | reserved | reverse | 2.550 | 2.600 | 2.500 | 2.500 | 2.550 | 5.800 | 5.650 | 3.100 | 3.100 | 2.600 | 0.100 |  |
| burst | open | forward | 1.600 | 1.600 | 1.600 | 1.550 | 1.600 | 2.400 | 2.300 | 2.000 | 1.950 | 1.550 | 0.050 |  |
| burst | open | reverse | 1.700 | 1.650 | 1.600 | 1.600 | 1.600 | 2.400 | 2.350 | 2.000 | 1.900 | 1.600 | 0.100 |  |
| burst | reserved | forward | 1.800 | 1.700 | 1.750 | 1.600 | 1.750 | 2.400 | 2.300 | 2.050 | 1.900 | 1.600 | 0.150 |  |
| burst | reserved | reverse | 1.500 | 1.550 | 1.600 | 1.750 | 1.600 | 2.400 | 2.350 | 2.100 | 1.900 | 1.750 | 0.200 |  |
| invalid | open | forward | 1.200 | 1.100 | 1.200 | 1.200 | 1.150 | 1.500 | 1.500 | 1.150 | 1.150 | 1.100 | 0.100 |  |
| invalid | open | reverse | 1.200 | 1.450 | 1.200 | 1.200 | 1.050 | 1.550 | 1.400 | 1.100 | 1.200 | 1.100 | 0.250 |  |
| invalid | reserved | forward | 1.050 | 1.000 | 1.050 | 1.000 | 1.150 | 1.500 | 1.500 | 1.150 | 1.200 | 1.150 | 0.000 |  |
| invalid | reserved | reverse | 1.150 | 1.000 | 1.100 | 1.150 | 1.200 | 1.500 | 1.500 | 1.150 | 1.050 | 1.150 | 0.150 |  |
| pulse | open | forward | 1.650 | 1.650 | 1.600 | 1.650 | 1.600 | 2.350 | 2.300 | 2.000 | 1.900 | 1.550 | 0.050 |  |
| pulse | open | reverse | 1.650 | 1.600 | 1.600 | 1.600 | 1.600 | 2.400 | 2.350 | 2.050 | 1.900 | 1.600 | 0.050 |  |
| pulse | reserved | forward | 1.650 | 1.550 | 1.550 | 1.600 | 1.700 | 2.400 | 2.400 | 2.050 | 2.000 | 1.600 | 0.100 |  |
| pulse | reserved | reverse | 1.550 | 1.650 | 1.550 | 1.650 | 1.700 | 2.500 | 2.450 | 2.050 | 1.950 | 1.800 | 0.100 |  |
| sparse | open | forward | 2.600 | 2.500 | 2.500 | 2.550 | 2.450 | 3.100 | 3.150 | 3.150 | 3.100 | 2.500 | 0.100 |  |
| sparse | open | reverse | 2.550 | 2.500 | 2.500 | 2.500 | 2.500 | 3.100 | 3.100 | 3.100 | 3.050 | 2.500 | 0.050 |  |
| sparse | reserved | forward | 2.450 | 2.450 | 2.450 | 2.500 | 2.600 | 3.150 | 3.150 | 3.100 | 3.100 | 2.550 | 0.050 |  |
| sparse | reserved | reverse | 2.600 | 2.550 | 2.600 | 2.500 | 2.600 | 3.250 | 3.100 | 3.150 | 3.450 | 2.850 | 0.250 |  |
| above | open | forward | 1.050 | 1.150 | 1.100 | 1.100 | 1.100 | 1.500 | 1.400 | 1.150 | 1.200 | 1.100 | 0.050 |  |
| above | open | reverse | 1.250 | 1.150 | 1.250 | 1.300 | 1.100 | 1.550 | 1.400 | 1.150 | 1.150 | 1.100 | 0.150 |  |
| above | reserved | forward | 1.000 | 1.050 | 1.100 | 1.050 | 1.100 | 1.600 | 1.500 | 1.200 | 1.150 | 1.300 | 0.200 |  |
| above | reserved | reverse | 1.200 | 1.200 | 1.150 | 1.050 | 1.150 | 1.500 | 1.400 | 1.200 | 1.200 | 1.100 | 0.150 |  |
| intervals | open | forward | 1.800 | 1.800 | 1.800 | 1.850 | 1.850 | 2.400 | 2.200 | 2.000 | 1.950 | 1.750 | 0.100 |  |
| intervals | open | reverse | 1.900 | 2.000 | 1.900 | 2.100 | 1.700 | 2.300 | 2.150 | 2.100 | 1.950 | 1.700 | 0.100 |  |
| intervals | reserved | forward | 1.800 | 1.700 | 1.700 | 1.750 | 1.950 | 2.500 | 2.200 | 2.050 | 2.100 | 1.850 | 0.100 |  |
| intervals | reserved | reverse | 1.900 | 1.800 | 1.850 | 1.900 | 1.800 | 2.300 | 2.200 | 2.100 | 2.000 | 1.900 | 0.100 |  |
| short | open | forward | 2.000 | 2.000 | 2.050 | 2.050 | 2.000 | 2.350 | 2.300 | 2.400 | 2.400 | 2.000 | 0.050 |  |
| short | open | reverse | 2.100 | 2.000 | 2.000 | 2.000 | 2.000 | 2.300 | 2.200 | 2.400 | 2.300 | 2.000 | 0.100 |  |
| short | reserved | forward | 2.550 | 2.250 | 2.200 | 2.150 | 2.300 | 2.350 | 2.300 | 2.500 | 2.400 | 2.100 | 0.350 |  |
| short | reserved | reverse | 2.000 | 2.000 | 2.050 | 2.300 | 2.200 | 2.450 | 2.500 | 2.700 | 2.750 | 2.550 | 0.350 |  |
| irregular | open | forward | 2.900 | 2.900 | 3.000 | 2.900 | 2.900 | 3.050 | 3.000 | 3.200 | 3.200 | 2.900 | 0.100 |  |
| irregular | open | reverse | 3.000 | 2.950 | 3.000 | 3.000 | 2.900 | 3.050 | 3.000 | 3.200 | 3.200 | 2.950 | 0.050 |  |
| irregular | reserved | forward | 2.950 | 2.950 | 2.900 | 3.000 | 3.200 | 3.200 | 3.100 | 3.300 | 3.350 | 3.050 | 0.150 |  |
| irregular | reserved | reverse | 3.000 | 2.900 | 2.950 | 2.950 | 3.550 | 3.650 | 3.600 | 3.900 | 3.900 | 3.450 | 0.100 |  |
| islands | open | forward | 1.600 | 1.650 | 1.650 | 1.650 | 1.650 | 2.350 | 2.350 | 2.000 | 1.950 | 1.600 | 0.050 |  |
| islands | open | reverse | 1.650 | 1.650 | 1.600 | 1.650 | 1.650 | 2.400 | 2.350 | 2.100 | 2.000 | 1.650 | 0.050 |  |
| islands | reserved | forward | 1.800 | 1.850 | 1.650 | 1.750 | 1.750 | 2.550 | 2.500 | 2.200 | 2.050 | 1.700 | 0.150 |  |
| islands | reserved | reverse | 1.700 | 1.600 | 1.600 | 1.700 | 1.950 | 2.550 | 2.450 | 2.150 | 2.100 | 1.950 | 0.100 |  |
| switch | open | forward | 1.800 | 1.900 | 1.800 | 1.950 | 1.800 | 2.300 | 2.300 | 2.000 | 2.000 | 1.800 | 0.050 |  |
| switch | open | reverse | 1.800 | 1.800 | 1.700 | 1.850 | 1.800 | 2.400 | 2.300 | 2.100 | 2.000 | 1.800 | 0.100 |  |
| switch | reserved | forward | 1.950 | 1.800 | 1.800 | 1.800 | 2.000 | 2.400 | 2.350 | 2.100 | 2.100 | 1.800 | 0.200 |  |
| switch | reserved | reverse | 1.900 | 1.800 | 1.800 | 1.900 | 1.750 | 2.450 | 2.250 | 2.100 | 2.000 | 1.950 | 0.200 |  |
| bands | open | forward | 1.750 | 1.800 | 1.700 | 1.850 | 1.800 | 3.000 | 2.950 | 2.300 | 2.200 | 1.850 | 0.050 |  |
| bands | open | reverse | 1.800 | 1.900 | 1.850 | 1.900 | 1.850 | 3.000 | 3.000 | 2.300 | 2.300 | 1.900 | 0.050 |  |
| bands | reserved | forward | 1.900 | 1.800 | 1.850 | 1.800 | 1.900 | 3.000 | 3.000 | 2.250 | 2.250 | 1.850 | 0.050 |  |
| bands | reserved | reverse | 1.900 | 1.900 | 1.900 | 1.950 | 1.800 | 2.950 | 2.950 | 2.350 | 2.200 | 2.000 | 0.200 |  |
| drift | open | forward | 2.200 | 2.250 | 2.200 | 2.200 | 2.250 | 3.900 | 3.950 | 2.700 | 2.750 | 2.200 | 0.050 |  |
| drift | open | reverse | 2.200 | 2.250 | 2.250 | 2.250 | 2.300 | 4.000 | 4.000 | 2.800 | 2.750 | 2.200 | 0.100 |  |
| drift | reserved | forward | 2.250 | 2.300 | 2.250 | 2.300 | 2.300 | 4.000 | 3.950 | 2.700 | 2.700 | 2.400 | 0.100 |  |
| drift | reserved | reverse | 2.500 | 2.300 | 2.300 | 2.450 | 2.400 | 4.300 | 4.200 | 2.900 | 2.950 | 2.400 | 0.200 |  |
| mixedHigh | open | forward | 1.200 | 2.400 | 1.200 | 2.500 | 1.150 | 1.500 | 1.400 | 3.000 | 1.150 | 1.150 | 0.100 |  |
| mixedHigh | open | reverse | 1.100 | 2.500 | 1.200 | 2.400 | 1.200 | 1.500 | 1.400 | 3.100 | 1.300 | 1.150 | 0.100 |  |
| mixedHigh | reserved | forward | 1.350 | 2.500 | 1.250 | 2.450 | 1.150 | 1.500 | 1.450 | 3.050 | 1.300 | 1.250 | 0.100 |  |
| mixedHigh | reserved | reverse | 1.300 | 2.400 | 1.250 | 2.450 | 1.200 | 1.600 | 1.500 | 3.200 | 1.300 | 1.200 | 0.050 |  |
| rotate | open | forward | 1.450 | 2.500 | 1.550 | 2.700 | 1.100 | 1.550 | 1.400 | 3.000 | 1.250 | 1.200 | 0.200 |  |
| rotate | open | reverse | 1.250 | 2.400 | 1.300 | 2.450 | 1.200 | 1.500 | 1.500 | 3.000 | 1.200 | 1.250 | 0.050 |  |
| rotate | reserved | forward | 1.350 | 2.550 | 1.600 | 2.600 | 1.150 | 1.400 | 1.400 | 3.000 | 1.200 | 1.200 | 0.250 |  |
| rotate | reserved | reverse | 1.200 | 2.500 | 1.250 | 2.400 | 1.300 | 1.650 | 1.400 | 3.250 | 1.350 | 1.300 | 0.100 |  |
| gaps | open | forward | 3.300 | 3.650 | 3.400 | 3.650 | 3.400 | 1.500 | 1.450 | 3.750 | 3.400 | 3.400 | 0.100 |  |
| gaps | open | reverse | 3.400 | 3.700 | 3.500 | 3.700 | 3.400 | 1.650 | 1.500 | 3.700 | 3.550 | 3.500 | 0.100 |  |
| gaps | reserved | forward | 3.550 | 3.750 | 3.500 | 3.700 | 3.350 | 1.550 | 1.400 | 3.700 | 3.350 | 3.400 | 0.050 |  |
| gaps | reserved | reverse | 3.450 | 3.750 | 3.500 | 3.700 | 4.100 | 1.800 | 1.800 | 4.500 | 4.050 | 4.100 | 0.050 |  |

### i64 on Firefox 162.0

| Input | Layout | Order | Vector | Slop | Vector B | Slop B | Peer run | C | Zig | C recent | C lanes | Peer copy | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 3.000 | 3.500 | 4.000 | 3.000 | 1.500 | 4.500 | 4.500 | 2.500 | 1.500 | 2.000 | 1.000 |  |
| valid | open | reverse | 1.500 | 1.000 | 2.000 | 1.000 | 1.500 | 3.000 | 3.000 | 2.000 | 1.500 | 2.000 | 0.500 |  |
| valid | reserved | forward | 3.500 | 5.000 | 6.500 | 5.000 | 2.000 | 4.500 | 4.500 | 3.000 | 3.000 | 1.500 | 3.000 |  |
| valid | reserved | reverse | 2.000 | 3.000 | 1.000 | 2.000 | 1.500 | 3.500 | 3.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| edges | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| edges | open | reverse | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| edges | reserved | forward | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| edges | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| scattered | open | forward | 3.000 | 2.500 | 2.500 | 3.000 | 2.500 | 6.000 | 6.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| scattered | open | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 7.000 | 6.500 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| scattered | reserved | forward | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 6.500 | 7.000 | 4.000 | 3.000 | 2.000 | 1.000 |  |
| scattered | reserved | reverse | 3.000 | 2.500 | 3.000 | 2.000 | 2.000 | 7.000 | 7.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| burst | open | forward | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| burst | open | reverse | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 | 1.000 | 1.000 |  |
| burst | reserved | forward | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| burst | reserved | reverse | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.500 | 2.000 | 2.000 | 0.500 |  |
| invalid | open | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.500 | 1.000 | 0.000 | yes |
| invalid | open | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| invalid | reserved | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| invalid | reserved | reverse | 1.000 | 1.500 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 0.500 | yes |
| pulse | open | forward | 1.500 | 2.000 | 1.500 | 1.500 | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| pulse | open | reverse | 2.000 | 1.000 | 1.500 | 2.000 | 1.000 | 3.000 | 4.000 | 1.500 | 2.000 | 1.500 | 1.000 | yes |
| pulse | reserved | forward | 1.000 | 2.000 | 1.500 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| pulse | reserved | reverse | 2.000 | 1.000 | 2.000 | 1.000 | 1.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| sparse | open | forward | 2.500 | 3.000 | 3.000 | 3.000 | 2.500 | 4.000 | 4.500 | 3.500 | 3.000 | 3.000 | 0.500 |  |
| sparse | open | reverse | 2.500 | 2.500 | 3.000 | 3.000 | 2.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 1.000 |  |
| sparse | reserved | forward | 2.500 | 2.000 | 3.000 | 3.500 | 2.000 | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 1.500 |  |
| sparse | reserved | reverse | 2.000 | 2.500 | 2.500 | 2.500 | 2.000 | 5.000 | 4.000 | 3.000 | 4.000 | 2.500 | 0.500 |  |
| above | open | forward | 2.000 | 1.500 | 2.000 | 3.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 1.500 | yes |
| above | open | reverse | 1.500 | 0.500 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| above | reserved | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.500 | 0.500 | yes |
| above | reserved | reverse | 1.500 | 1.500 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 1.000 | 0.500 | yes |
| intervals | open | forward | 2.000 | 1.500 | 2.000 | 2.500 | 2.000 | 5.500 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| intervals | open | reverse | 1.000 | 2.000 | 2.000 | 1.500 | 1.500 | 6.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| intervals | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 6.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| intervals | reserved | reverse | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 6.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| short | open | forward | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 8.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| short | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 8.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| short | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 8.500 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| short | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 8.500 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| irregular | open | forward | 3.500 | 2.500 | 3.500 | 3.000 | 3.000 | 5.000 | 3.000 | 3.500 | 3.000 | 3.000 | 0.500 |  |
| irregular | open | reverse | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| irregular | reserved | forward | 3.000 | 2.500 | 2.500 | 3.500 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| irregular | reserved | reverse | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 0.500 |  |
| islands | open | forward | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | reserved | forward | 2.000 | 1.500 | 2.000 | 1.500 | 2.000 | 3.000 | 3.500 | 2.000 | 1.500 | 1.500 | 0.500 |  |
| islands | reserved | reverse | 1.500 | 1.500 | 2.000 | 2.000 | 1.500 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | open | forward | 2.000 | 1.000 | 2.000 | 1.500 | 2.500 | 6.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | open | reverse | 1.500 | 1.000 | 1.500 | 1.500 | 2.000 | 5.500 | 2.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | reserved | forward | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 6.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 6.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| bands | open | forward | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 4.500 | 2.500 | 2.000 | 2.000 | 0.500 |  |
| bands | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.500 | 2.500 | 2.000 | 0.000 |  |
| bands | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| bands | reserved | reverse | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 0.500 |  |
| drift | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 5.000 | 4.500 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| drift | open | reverse | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 4.000 | 5.000 | 3.000 | 2.500 | 2.000 | 0.500 |  |
| drift | reserved | forward | 2.000 | 3.000 | 2.500 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 2.500 | 2.500 | 0.500 |  |
| drift | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 5.000 | 5.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| mixedHigh | open | forward | 1.000 | 2.500 | 1.000 | 3.000 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.500 | yes |
| mixedHigh | open | reverse | 1.000 | 2.500 | 1.000 | 2.500 | 1.000 | 2.000 | 2.000 | 4.000 | 1.000 | 1.000 | 0.000 | yes |
| mixedHigh | reserved | forward | 1.500 | 3.000 | 1.000 | 3.000 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.500 |  |
| mixedHigh | reserved | reverse | 1.000 | 2.500 | 1.000 | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.500 | yes |
| rotate | open | forward | 1.000 | 2.000 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 4.000 | 1.000 | 1.000 | 0.500 |  |
| rotate | open | reverse | 1.000 | 2.000 | 1.500 | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.500 |  |
| rotate | reserved | forward | 1.000 | 3.000 | 2.000 | 3.000 | 1.000 | 2.000 | 2.000 | 4.000 | 1.000 | 1.000 | 1.000 | yes |
| rotate | reserved | reverse | 1.500 | 2.000 | 1.000 | 3.000 | 1.500 | 2.000 | 2.000 | 3.500 | 1.000 | 1.000 | 1.000 | yes |
| gaps | open | forward | 4.000 | 4.500 | 4.000 | 4.500 | 3.500 | 2.000 | 2.000 | 4.000 | 3.000 | 3.500 | 0.000 |  |
| gaps | open | reverse | 7.000 | 7.000 | 8.500 | 8.000 | 4.000 | 3.000 | 2.000 | 4.000 | 5.000 | 4.000 | 1.500 |  |
| gaps | reserved | forward | 4.000 | 4.000 | 4.500 | 4.500 | 4.000 | 2.000 | 2.000 | 5.000 | 4.000 | 4.000 | 0.500 |  |
| gaps | reserved | reverse | 4.500 | 5.500 | 6.000 | 7.000 | 7.000 | 4.000 | 3.000 | 8.000 | 7.500 | 9.000 | 2.000 |  |

### i64 on WebKit 27.2

| Input | Layout | Order | Vector | Slop | Vector B | Slop B | Peer run | C | Zig | C recent | C lanes | Peer copy | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| valid | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| valid | reserved | forward | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| valid | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| edges | open | forward | 2.500 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| edges | open | reverse | 2.500 | 2.000 | 2.500 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.000 |  |
| edges | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| edges | reserved | reverse | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 1.000 |  |
| scattered | open | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 6.000 | 6.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| scattered | open | reverse | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 6.000 | 6.000 | 3.000 | 3.000 | 3.500 | 1.000 |  |
| scattered | reserved | forward | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 8.000 | 8.000 | 5.000 | 5.000 | 4.000 | 0.500 |  |
| scattered | reserved | reverse | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 8.000 | 8.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| burst | open | forward | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.500 | 1.000 | 2.000 | 2.000 | 0.500 |  |
| burst | open | reverse | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| burst | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| invalid | open | forward | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 0.500 |  |
| invalid | open | reverse | 1.000 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 |  |
| invalid | reserved | forward | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| invalid | reserved | reverse | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| pulse | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 2.000 | 1.500 | 2.000 | 0.000 |  |
| pulse | open | reverse | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| pulse | reserved | forward | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.000 | 3.000 | 1.000 |  |
| pulse | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| sparse | open | forward | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| sparse | open | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 0.000 |  |
| sparse | reserved | forward | 4.000 | 4.500 | 4.000 | 4.000 | 4.000 | 5.000 | 6.000 | 5.000 | 5.000 | 4.000 | 0.500 |  |
| sparse | reserved | reverse | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.500 | 6.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| above | open | forward | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 |  |
| above | open | reverse | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 0.500 |  |
| above | reserved | forward | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| above | reserved | reverse | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| intervals | open | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| intervals | open | reverse | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| intervals | reserved | forward | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| intervals | reserved | reverse | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 0.500 |  |
| short | open | forward | 3.000 | 4.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| short | open | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| short | reserved | forward | 4.000 | 4.000 | 3.500 | 3.500 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 0.500 |  |
| short | reserved | reverse | 4.000 | 3.500 | 3.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 1.000 |  |
| irregular | open | forward | 3.500 | 3.000 | 3.500 | 3.500 | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| irregular | open | reverse | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| irregular | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| irregular | reserved | reverse | 4.500 | 4.000 | 4.500 | 4.000 | 4.000 | 4.000 | 4.500 | 4.500 | 5.000 | 4.000 | 0.000 |  |
| islands | open | forward | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| islands | reserved | forward | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.000 | 3.000 | 0.500 |  |
| islands | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| switch | open | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| switch | open | reverse | 3.000 | 2.500 | 3.000 | 3.000 | 2.500 | 2.500 | 4.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| switch | reserved | forward | 3.500 | 3.500 | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.500 |  |
| switch | reserved | reverse | 3.500 | 3.500 | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 0.500 |  |
| bands | open | forward | 2.500 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| bands | open | reverse | 3.000 | 3.000 | 2.000 | 3.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.500 | 1.000 |  |
| bands | reserved | forward | 3.000 | 4.000 | 3.000 | 3.500 | 4.000 | 6.000 | 5.500 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| bands | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 6.000 | 5.500 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| drift | open | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| drift | open | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.500 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| drift | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 6.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| drift | reserved | reverse | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 6.500 | 6.000 | 4.500 | 4.500 | 4.000 | 1.000 |  |
| mixedHigh | open | forward | 2.000 | 3.000 | 1.500 | 4.000 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 |  |
| mixedHigh | open | reverse | 2.000 | 3.500 | 1.500 | 3.500 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.500 |  |
| mixedHigh | reserved | forward | 1.000 | 4.000 | 2.000 | 4.000 | 1.000 | 2.000 | 2.000 | 5.000 | 1.500 | 1.000 | 1.000 |  |
| mixedHigh | reserved | reverse | 1.500 | 4.000 | 2.000 | 4.000 | 1.000 | 2.000 | 2.000 | 5.000 | 2.000 | 1.000 | 0.500 |  |
| rotate | open | forward | 1.500 | 3.000 | 1.000 | 3.500 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 2.000 | 1.000 |  |
| rotate | open | reverse | 2.000 | 3.000 | 1.000 | 3.000 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 |  |
| rotate | reserved | forward | 2.000 | 4.000 | 2.000 | 4.000 | 1.500 | 2.000 | 2.500 | 5.000 | 2.000 | 1.000 | 0.500 |  |
| rotate | reserved | reverse | 2.000 | 4.000 | 2.000 | 4.000 | 2.000 | 2.500 | 2.500 | 5.000 | 2.000 | 2.000 | 0.000 |  |
| gaps | open | forward | 3.500 | 4.000 | 3.500 | 3.500 | 3.000 | 2.000 | 2.000 | 4.000 | 3.000 | 3.500 | 0.500 |  |
| gaps | open | reverse | 3.500 | 3.500 | 3.500 | 4.000 | 4.000 | 2.000 | 2.500 | 4.000 | 3.000 | 3.500 | 0.500 |  |
| gaps | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.500 | 2.500 | 5.000 | 4.000 | 3.000 | 1.000 |  |
| gaps | reserved | reverse | 4.000 | 4.500 | 3.500 | 4.000 | 4.000 | 3.000 | 2.500 | 5.000 | 5.000 | 4.000 | 0.500 |  |
