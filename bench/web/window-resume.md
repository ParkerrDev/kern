# Resuming a SIMD scan after a valid reading

When one valid reading interrupted every 508 invalid ones, Metal Lang's new SIMD loop took 84.4% to 85.9% less time on i32 and 57.6% to 67.4% less on i64 in Node than the version at d6efb84. On that input, Gaps, it led the previous four competitors at both widths in Node and Chromium. Adding the same algorithm in C left the i32 comparisons uncertain. Metal Lang still led on i64 in both engines.

Across 23 inputs, two widths and four engines, Metal Lang led the field of five competitors in 53 cases, tied in three and lost in five. The other 123 were uncertain. Four losses came from Salt, one of the two inputs held out of tuning. In Node on i32 Salt, Metal Lang took 2.843 to 3.105 ms in the peer group and Zig took 1.365 to 1.485 ms. Zig also won i64 Salt in Node and both widths in Chromium. On i64 Short in WebKit, a C version beat Metal Lang in each schedule. Which C version won depended on the order and memory layout.

Against d6efb84, Metal Lang led 33 times, tied three times and lost twice, with 146 uncertain results. Both regressions were on i32 in Node. Short took 2.7% to 3.3% longer and Switch took 2.8% to 5.9% longer. Short never entered the vector scan, so the path counts alone cannot explain that regression. On the other held-out pattern, Patches, Metal Lang led all five peers on both widths in Node and on i64 in Chromium.

## Why the previous loop fell behind

In [the first SIMD comparison](window-order.md), every confirmed loss came from Gaps. One reading in 509 is valid. Each other reading has one set bit above bit 15. Of the 2,097,155 readings, only 4,121 can change the sum or the 64 saved values.

Zig's [batch loop](carry.zig.in) calls the [checked update](events.zig) on every row. In its i64 Wasm assembly, `i64.gt_u` and `br_if` skip the update for any value above 65,535. The [V8 listing](history/window-resume/code.json.gz) has four copies of the unsigned compare and `ja` in the optimized loop. Most rows take the same branch.

Metal Lang at [d6efb84](https://github.com/ParkerrDev/metal-lang/commit/d6efb84a0da98fd3b20dfea3317ae9e1dbfb1617) could skip a block of 64 bytes when all its readings failed. One possible match sent the remaining rows in the span through individual checks. A long span could cover 2,048 rows. On i32 Gaps the loop processed 1,843,388 rows individually and skipped just 253,760 using vectors.

## What changed

The [compiler](../../src/wasm_batch.s) still starts the scan only after the ordinary group tests repeatedly fail to classify a group. It now remembers where it started and reads 32 bytes at a time up to the end of the complete groups. A scan can pass the old stopping point.

- On i32 the unsigned minimum of each pair of lanes must exceed a mask covering every accepted value. For this [rolling sum](../../docs/web/rolling.kn) the mask is 65,535.
- On i64 each comparison marks lanes whose high bits are all zero. Metal Lang combines the two masks with OR. A set bit means at least one reading needs the original check.
- If no reading can pass, two vector stores write the rejection value. The sum, cursor and history stay unchanged. Otherwise the entire block remains unread by the update loop.
- If the scan skipped any blocks, Metal Lang checks at most 32 bytes individually before trying the group tests again. If it skipped none, Metal Lang keeps the original span. Both choices stop at or before the last complete group. The scalar method handles the final one to three readings.

On i32 Gaps the new version checks 49,476 rows individually. All 4,121 scans skip at least one block. On i64 the individual count falls from 1,839,316 to 32,988. On Salt, valid readings arrive at irregular intervals. Of 8,074 i32 scans, 991 make no progress. The original fallback still runs often enough that 1,619,624 rows take the individual path.

The [path counts](history/window-resume/trace.json) come from [separately instrumented Wasm](window_resume_trace.py). An [independent Python model](test_window_resume.py) checks both widths on Gaps and all five new inputs. [Lean](../../proofs/WasmChunks.lean) checks both rejection implications, the clamp and access bounds under the mask and memory assumptions. [Execution tests](../../tests/wasm.mjs) cover the emitted code, split buffers, exact ends, partial blocks, every lane and the state after repeated calls. The optimization requires both `--opt` and `--simd`. The default and scalar optimized rolling modules are byte-identical to their previous versions.

## Choosing a block size

The five experiments used Node and WebKit, both widths and both orders. The first two used eight inputs and the last three used twelve. Each used four instances. The times below are forward Node medians in milliseconds unless marked otherwise. These experiments do not count toward the score.

| Experiment | Change | Observation |
| --- | --- | --- |
| [Retry](window_resume.py) | Check 64, 128 or 256 bytes individually after a possible match. | On i32, One cut Gaps from 3.233 to 0.626 but increased Scattered from 2.555 to 3.813. |
| [Fold](window_fold.py) | Combine lane tests. Use the lane mask or look ahead 32 bytes before shortening the span. | On i32, Mask took 0.513 on Gaps and 2.592 on Scattered. Prior took 3.283 and 2.615. |
| [Follow](window_follow.py) | Inspect just the next 16 bytes. | On i64 Couple, Mask took 3.402 and Next took 2.046. On Steps all three alternatives took longer than Prior. |
| [Stride](window_stride.py) | Look farther ahead or shorten the span only after a successful skip. Let Through pass the planned end. | On i32, Through cut Gaps from 3.270 to 0.523 and Steps from 3.241 to 0.572. |
| [Blocks](window_blocks.py) | Compare 32, 64 and 128 bytes after removing a redundant clamp. | On Dense, Half took 1.094 on i32 and 1.487 on i64. Line took 1.281 and 1.727. Double took 3.542 and 1.813. |

We selected Half for its results on closely spaced valid readings. Line was faster on i32 Gaps at 0.477 versus 0.495. In reverse order on i64 Irregular, Half took 3.725 against 3.073 for Prior. The compiler output decodes to the same Wasm as Half at both widths. The i64 binaries match exactly. On i32 the WABT rebuild places a custom section differently.

The first Blocks draft removed a stack operand but left its `drop`. WABT rejected it before timing. To reproduce that failure after building below, insert `drop` immediately before `local.get 1 local.set 16` in a copy of `i32/Half.source.wat` and run `wat2wasm` on the copy. The stack is empty at that instruction.

## What the engines compiled

[C resume](window_resume.c.in) applies the same 32-byte rule to the [C span loop](window_span.c.in), using Clang SIMD intrinsics. On i32, Clang emits a minimum followed by an unsigned comparison with 65,536. On i64 it extracts the individual lanes, compares them and reconstructs the mask. V8 emits four `vpextrq` instructions before the first `vptest` in that test. Metal Lang keeps the i64 comparisons in vector registers with two `vpcmpeqq` instructions, `vpor` and `vptest`. On i32, V8 lowers Metal Lang's minimum and inclusive comparison to two `vpminud` instructions, `vpcmpeqd` and `vptest`.

The i32 module shrank by 70 bytes and the i64 module by 49. The optimized V8 batch grew by 320 and 332 instruction bytes respectively. The [WebKit listings](history/window-resume/webkit.json.gz) were captured separately for one module at a time, with zero or eight extra live memories. These captures cannot identify the exact code used by each instance during timing.

## How to compare the runs

The [driver](window_resume_runs.py) reuses the [previous 18 inputs](window-order.md). The five new patterns use the same single high bit generator as Gaps and change which positions carry valid readings.

| Input | Valid positions |
| --- | --- |
| Couple | First two of every 509 |
| Dense | First of every 61 |
| Steps | First eight of every 256 |
| Patches, held out | Runs of 1 to 16 with starts 257 to 1,280 rows apart |
| Salt, held out | Top six bits of the seeded random word are zero |

Each sample times one prepared in-place batch. Reset, copying, startup, allocation and verification are outside the timer. Every call, including two warmups per instance, checks every output, a 16-byte guard and all 64 saved readings. The last three readings exercise the scalar tail. There are 7,360 scored rounds with 38,272 timed calls and 1,664 diagnostic rounds with 6,656 timed calls.

Each group uses a fresh runtime. Metal Lang B is a second copy of the candidate.

- The compiler group contains Metal Lang, Prior, C resume and Metal Lang B. Prior is the SDK SIMD loop from d6efb84. These four programs create seven memories.
- The peer group contains Metal Lang, C, Zig, C recent, C lanes and Metal Lang B. These six programs create eight memories. The four competitors match the binaries in the previous study.

Each group runs with zero or eight extra one-page memories kept live. The reserved runs reverse the order of widths and groups. Reversing creation order also reverses engines, inputs and timing rounds. Balanced rotations put each instance in every timing position once. A median uses four or six samples per instance.

For each peer, subtract the Metal Lang median in its own group from that peer's median. The all-five comparison takes the smallest of these five margins in each schedule. This avoids directly comparing times from different processes. The gap is the larger of the two absolute differences between Metal Lang and Metal Lang B medians. A lead or loss must exceed that gap in the same direction in all four schedules. Four exact ties count as a tie. Any zero-duration sample in either group, insufficient separation or disagreement gives an uncertain result. The scored runs include 793 zero-duration samples. This rule describes these observations and gives no confidence interval.

The runs used logical CPU 27 at low priority on one x86-64 host. The observer reported CPU pressure and increased throttle counters in all eight scored runs and I/O pressure in seven. Some counters were unavailable. There was no isolated-host acceptance run. This comparison covers only these five programs on the listed engine versions. It does not measure transfer, compilation, JavaScript copying, workers, other architectures or energy use.

## Reproduce the comparison

The [manifest](history/window-resume/SHA256SUMS) covers the [builds and versions](history/window-resume/builds.json), code listings, timing records and traces. The compiler used for timing was d6efb84 with this commit's `src/wasm_batch.s`. The integrated build includes the intervening changes on master. Both builds emitted the same timed binaries. The two rolling SIMD files in the [Metal Lang SDK](../../docs/downloads/metallang-web.zip) match those binaries.

| Artifact | SHA-256 |
| --- | --- |
| Compiler at d6efb84, stripped of debug information | `9a7c6df49eb42a027e6fa4a5cbaff99ef9156549c8398f190573cebb7d06d47d` |
| Timed compiler, stripped of debug information | `260ccb82bbf20fc991a355181f27a750f0ccb0585303ee8d65a6377f29822057` |
| Integrated compiler, stripped of debug information | `912413d0e403e72852ba43a06d7f902cfaf63a4d70b2b92557560824b6eb08d3` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `2f079078e62ef2ad6961f119b3519cbc24be4de563d8613c2abb823943e89921` |

Replay the tables with Python. To rebuild from this revision, use the tool versions in the manifest and the [web benchmark setup](README.md), including Playwright WebKit. Run the commands from the repository root.

On independent replay, 26 of the 28 normalized WebKit listings matched exactly. Both differences came from Prior. In the open i32 run WebKit repeated the [previously observed exchange of TEST operands](window-order.md#replay-differences) at offset 0x47c. In the reserved i64 run at 0x51a, `test %r10d, %r11d` became `test %r11d, %r10d`. Neither instruction writes its operands and either order sets the same flags. The second exchange initially failed replay. The [comparison](window_order_report.py) accepts only the two observed exchanges in those listings. The [tests](test_window_resume.py) reconstruct the alternate digests and reject changes to the offset, registers or opcode. The archived listings still contain the first captures.

```sh
python3 bench/web/window_resume_report.py
python3 bench/web/test_window_resume.py
make -j1 slop
root=build/web-bench/window-resume
mkdir -p "$root/base" "$root/timed"
for name in base timed; do
  git archive d6efb84 Makefile src native | tar -x -C "$root/$name"
done
cp src/wasm_batch.s "$root/timed/src/"
for name in base timed; do
  make -j1 -C "$root/$name" slop
  objcopy --strip-debug "$root/$name/slop" "$root/$name/stripped"
done
objcopy --strip-debug slop "$root/current"
./slop --help >"$root/help" 2>&1 || test $? = 1
sha256sum "$root/base/stripped" "$root/timed/stripped" "$root/current" "$root/help" docs/downloads/slop-web.zip
python3 bench/web/window_resume_code.py --previous "$root/base/slop" --webkit
python3 bench/web/window_resume_report.py --rebuilt --webkit
```

For fresh timings, start with empty trial directories and leave a separate core available for observation. After rebuilding above, use a new destination for the results.

```sh
cpu=27
for experiment in resume fold follow stride blocks; do
  python3 "bench/web/window_${experiment}.py" --cpu "$cpu"
done
python3 bench/web/window_resume_runs.py --cpu "$cpu"
python3 bench/web/window_resume_report.py --archive --input "$root/fresh" --rebuilt --webkit
```

<!-- window resume results -->

## Results

| Patterns | Comparator | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| Prior eighteen | d6efb84 | 7 | 3 | 132 | 2 |
| Prior eighteen | C resume | 55 | 0 | 89 | 0 |
| Prior eighteen | Previous four | 49 | 1 | 93 | 1 |
| Prior eighteen | All five | 42 | 3 | 98 | 1 |
| Held out | d6efb84 | 9 | 0 | 7 | 0 |
| Held out | C resume | 6 | 0 | 10 | 0 |
| Held out | Previous four | 4 | 0 | 8 | 4 |
| Held out | All five | 3 | 0 | 9 | 4 |
| All | d6efb84 | 33 | 3 | 146 | 2 |
| All | C resume | 72 | 0 | 112 | 0 |
| All | Previous four | 64 | 1 | 114 | 5 |
| All | All five | 53 | 3 | 123 | 5 |

The right column lists each program with the smallest margin against Slop in one or more schedules. A negative margin favors the peer. Rounded values can hide small differences.

| Width | Engine | Input | d6efb84 | C resume | Previous four | All five | Smallest margins |
| --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | node | valid | uncertain | lead | lead | lead | C lanes, C resume |
| i32 | node | edges | uncertain | lead | lead | lead | C lanes, C resume |
| i32 | node | scattered | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i32 | node | burst | uncertain | lead | lead | lead | C lanes, C resume |
| i32 | node | invalid | uncertain | uncertain | uncertain | uncertain | C lanes, C resume |
| i32 | node | pulse | uncertain | lead | lead | lead | C lanes, C resume |
| i32 | node | sparse | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i32 | node | above | uncertain | uncertain | uncertain | uncertain | C lanes, C resume |
| i32 | node | intervals | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i32 | node | short | loss | lead | lead | lead | C |
| i32 | node | irregular | uncertain | lead | lead | lead | Zig |
| i32 | node | islands | uncertain | lead | lead | lead | C lanes, C resume |
| i32 | node | switch | loss | lead | lead | lead | C recent, C resume |
| i32 | node | bands | uncertain | lead | lead | lead | C resume |
| i32 | node | drift | uncertain | lead | lead | lead | C resume |
| i32 | node | mixedHigh | lead | uncertain | lead | uncertain | C resume |
| i32 | node | rotate | lead | uncertain | lead | uncertain | C lanes, C resume |
| i32 | node | gaps | lead | uncertain | lead | uncertain | C resume |
| i32 | node | couple | lead | uncertain | lead | uncertain | C resume |
| i32 | node | dense | lead | lead | lead | lead | Zig, C resume |
| i32 | node | steps | lead | lead | lead | lead | C resume |
| i32 | node | patches | lead | lead | lead | lead | C resume |
| i32 | node | salt | lead | uncertain | loss | loss | Zig |
| i32 | chromium | valid | uncertain | lead | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | chromium | edges | uncertain | lead | uncertain | uncertain | C recent, C lanes |
| i32 | chromium | scattered | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i32 | chromium | burst | uncertain | lead | uncertain | uncertain | C recent, C resume |
| i32 | chromium | invalid | uncertain | uncertain | uncertain | uncertain | C resume |
| i32 | chromium | pulse | uncertain | lead | lead | lead | C recent, C lanes |
| i32 | chromium | sparse | uncertain | lead | lead | lead | Zig, C recent, C lanes |
| i32 | chromium | above | uncertain | uncertain | uncertain | uncertain | C recent, C resume |
| i32 | chromium | intervals | uncertain | lead | uncertain | uncertain | C recent, C lanes |
| i32 | chromium | short | uncertain | lead | uncertain | uncertain | C, Zig, C lanes |
| i32 | chromium | irregular | uncertain | lead | uncertain | uncertain | Zig |
| i32 | chromium | islands | uncertain | lead | uncertain | uncertain | C recent, C lanes |
| i32 | chromium | switch | uncertain | lead | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | chromium | bands | uncertain | lead | lead | lead | C recent |
| i32 | chromium | drift | uncertain | lead | lead | lead | C recent |
| i32 | chromium | mixedHigh | uncertain | uncertain | uncertain | uncertain | C resume |
| i32 | chromium | rotate | uncertain | uncertain | lead | uncertain | C resume |
| i32 | chromium | gaps | lead | uncertain | lead | uncertain | C resume |
| i32 | chromium | couple | lead | uncertain | lead | uncertain | C resume |
| i32 | chromium | dense | lead | lead | lead | lead | Zig, C resume |
| i32 | chromium | steps | lead | uncertain | lead | uncertain | C resume |
| i32 | chromium | patches | lead | uncertain | lead | uncertain | C resume |
| i32 | chromium | salt | lead | lead | loss | loss | Zig |
| i32 | firefox | valid | uncertain | uncertain | uncertain | uncertain | C lanes, C resume |
| i32 | firefox | edges | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | firefox | scattered | uncertain | uncertain | uncertain | tie | C recent, C lanes, C resume |
| i32 | firefox | burst | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | firefox | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | firefox | pulse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | firefox | sparse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | firefox | above | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume |
| i32 | firefox | intervals | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume |
| i32 | firefox | short | uncertain | uncertain | uncertain | uncertain | Zig, C lanes, C resume |
| i32 | firefox | irregular | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume |
| i32 | firefox | islands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | firefox | switch | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | firefox | bands | uncertain | uncertain | uncertain | tie | C recent, C lanes, C resume |
| i32 | firefox | drift | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | firefox | mixedHigh | uncertain | uncertain | uncertain | uncertain | C lanes, C resume |
| i32 | firefox | rotate | uncertain | uncertain | uncertain | uncertain | C lanes, C resume |
| i32 | firefox | gaps | uncertain | uncertain | uncertain | uncertain | C resume |
| i32 | firefox | couple | uncertain | uncertain | uncertain | uncertain | C resume |
| i32 | firefox | dense | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume |
| i32 | firefox | steps | uncertain | uncertain | uncertain | uncertain | C resume |
| i32 | firefox | patches | uncertain | uncertain | uncertain | uncertain | Zig, C resume |
| i32 | firefox | salt | uncertain | uncertain | uncertain | uncertain | C, Zig |
| i32 | webkit | valid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | edges | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | scattered | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | burst | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | pulse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | sparse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | above | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | intervals | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | short | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume |
| i32 | webkit | irregular | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume |
| i32 | webkit | islands | uncertain | uncertain | uncertain | uncertain | C recent, C resume |
| i32 | webkit | switch | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume |
| i32 | webkit | bands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | drift | tie | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | mixedHigh | uncertain | uncertain | uncertain | uncertain | C lanes, C resume |
| i32 | webkit | rotate | uncertain | uncertain | uncertain | uncertain | C lanes, C resume |
| i32 | webkit | gaps | uncertain | uncertain | uncertain | uncertain | C resume |
| i32 | webkit | couple | uncertain | uncertain | uncertain | uncertain | C, C resume |
| i32 | webkit | dense | lead | uncertain | uncertain | uncertain | C, C resume |
| i32 | webkit | steps | uncertain | uncertain | uncertain | uncertain | C resume |
| i32 | webkit | patches | uncertain | uncertain | uncertain | uncertain | C resume |
| i32 | webkit | salt | uncertain | uncertain | uncertain | uncertain | C, Zig |
| i64 | node | valid | uncertain | lead | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | node | edges | uncertain | lead | lead | lead | C recent, C resume |
| i64 | node | scattered | uncertain | lead | lead | lead | C recent, C resume |
| i64 | node | burst | uncertain | lead | lead | lead | C lanes, C resume |
| i64 | node | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | node | pulse | uncertain | uncertain | lead | uncertain | C recent, C resume |
| i64 | node | sparse | uncertain | lead | lead | lead | C recent, C resume |
| i64 | node | above | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | node | intervals | uncertain | lead | lead | lead | C recent |
| i64 | node | short | uncertain | lead | lead | lead | Zig, C recent, C resume |
| i64 | node | irregular | uncertain | lead | uncertain | uncertain | Zig |
| i64 | node | islands | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i64 | node | switch | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i64 | node | bands | uncertain | lead | lead | lead | C recent, C resume |
| i64 | node | drift | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i64 | node | mixedHigh | uncertain | lead | lead | lead | C lanes |
| i64 | node | rotate | uncertain | lead | lead | lead | C lanes |
| i64 | node | gaps | lead | lead | lead | lead | Zig |
| i64 | node | couple | lead | lead | lead | lead | Zig |
| i64 | node | dense | lead | lead | uncertain | uncertain | Zig |
| i64 | node | steps | lead | lead | lead | lead | Zig |
| i64 | node | patches | lead | lead | lead | lead | Zig |
| i64 | node | salt | lead | lead | loss | loss | Zig |
| i64 | chromium | valid | uncertain | lead | lead | lead | C lanes, C resume |
| i64 | chromium | edges | uncertain | lead | lead | lead | C resume |
| i64 | chromium | scattered | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i64 | chromium | burst | uncertain | lead | lead | lead | C lanes, C resume |
| i64 | chromium | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | chromium | pulse | uncertain | lead | lead | lead | C lanes, C resume |
| i64 | chromium | sparse | uncertain | lead | lead | lead | Zig, C lanes |
| i64 | chromium | above | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | chromium | intervals | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | chromium | short | uncertain | lead | lead | lead | Zig |
| i64 | chromium | irregular | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | islands | uncertain | lead | lead | lead | C resume |
| i64 | chromium | switch | uncertain | uncertain | lead | uncertain | C recent, C lanes, C resume |
| i64 | chromium | bands | uncertain | lead | lead | lead | C recent, C lanes |
| i64 | chromium | drift | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i64 | chromium | mixedHigh | uncertain | lead | uncertain | uncertain | C lanes |
| i64 | chromium | rotate | uncertain | lead | uncertain | uncertain | C lanes |
| i64 | chromium | gaps | lead | lead | lead | lead | Zig |
| i64 | chromium | couple | lead | lead | lead | lead | Zig |
| i64 | chromium | dense | lead | lead | uncertain | uncertain | Zig |
| i64 | chromium | steps | lead | lead | lead | lead | Zig |
| i64 | chromium | patches | lead | lead | lead | lead | C, Zig |
| i64 | chromium | salt | lead | lead | loss | loss | Zig |
| i64 | firefox | valid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | edges | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | scattered | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | burst | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | pulse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | sparse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | firefox | above | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | intervals | uncertain | uncertain | uncertain | uncertain | C lanes, C resume |
| i64 | firefox | short | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | irregular | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume |
| i64 | firefox | islands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | switch | tie | uncertain | uncertain | tie | C recent, C lanes, C resume |
| i64 | firefox | bands | uncertain | uncertain | tie | uncertain | C recent, C lanes, C resume |
| i64 | firefox | drift | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | mixedHigh | uncertain | uncertain | uncertain | uncertain | C lanes |
| i64 | firefox | rotate | uncertain | uncertain | uncertain | uncertain | Zig, C lanes, C resume |
| i64 | firefox | gaps | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume |
| i64 | firefox | couple | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume |
| i64 | firefox | dense | lead | lead | lead | lead | C, Zig, C resume |
| i64 | firefox | steps | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume |
| i64 | firefox | patches | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume |
| i64 | firefox | salt | uncertain | uncertain | uncertain | uncertain | C, Zig |
| i64 | webkit | valid | tie | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | edges | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | scattered | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | burst | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | invalid | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume |
| i64 | webkit | pulse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | sparse | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume |
| i64 | webkit | above | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | intervals | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume |
| i64 | webkit | short | uncertain | uncertain | loss | loss | C lanes, C resume |
| i64 | webkit | irregular | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes |
| i64 | webkit | islands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | switch | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | bands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | drift | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | mixedHigh | uncertain | uncertain | uncertain | uncertain | C, Zig, C lanes, C resume |
| i64 | webkit | rotate | uncertain | uncertain | uncertain | uncertain | Zig, C lanes, C resume |
| i64 | webkit | gaps | lead | uncertain | uncertain | uncertain | C, Zig, C resume |
| i64 | webkit | couple | lead | uncertain | uncertain | uncertain | C, Zig, C resume |
| i64 | webkit | dense | lead | lead | uncertain | uncertain | C, Zig, C resume |
| i64 | webkit | steps | lead | uncertain | uncertain | uncertain | C, Zig, C resume |
| i64 | webkit | patches | lead | uncertain | uncertain | uncertain | C, Zig, C resume |
| i64 | webkit | salt | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume |

## Which rows ran individually

Scans count entries into the rejection loop. A scan makes progress if it skips at least one complete block. Individual counts exclude accepted groups, rejections by the scalar AND test and the three final rows. Prior is d6efb84.

| Width | Input | Build | Scans | With progress | Rows skipped | Individual rows |
| --- | --- | --- | --- | --- | --- | --- |
| i32 | valid | Prior | 0 | 0 | 0 | 0 |
| i32 | valid | Slop | 0 | 0 | 0 | 0 |
| i32 | edges | Prior | 0 | 0 | 0 | 248,640 |
| i32 | edges | Slop | 0 | 0 | 0 | 248,640 |
| i32 | scattered | Prior | 1,025 | 0 | 0 | 2,092,700 |
| i32 | scattered | Slop | 1,025 | 0 | 0 | 2,092,700 |
| i32 | burst | Prior | 0 | 0 | 0 | 0 |
| i32 | burst | Slop | 0 | 0 | 0 | 0 |
| i32 | invalid | Prior | 0 | 0 | 0 | 0 |
| i32 | invalid | Slop | 0 | 0 | 0 | 0 |
| i32 | pulse | Prior | 0 | 0 | 0 | 16,384 |
| i32 | pulse | Slop | 0 | 0 | 0 | 16,384 |
| i32 | sparse | Prior | 1,025 | 0 | 0 | 2,026,248 |
| i32 | sparse | Slop | 1,025 | 0 | 0 | 2,026,248 |
| i32 | above | Prior | 0 | 0 | 0 | 0 |
| i32 | above | Slop | 0 | 0 | 0 | 0 |
| i32 | intervals | Prior | 0 | 0 | 0 | 340,080 |
| i32 | intervals | Slop | 0 | 0 | 0 | 340,080 |
| i32 | short | Prior | 0 | 0 | 0 | 599,184 |
| i32 | short | Slop | 0 | 0 | 0 | 599,184 |
| i32 | irregular | Prior | 1,024 | 0 | 0 | 1,884,448 |
| i32 | irregular | Slop | 1,024 | 0 | 0 | 1,884,448 |
| i32 | islands | Prior | 512 | 0 | 0 | 131,072 |
| i32 | islands | Slop | 512 | 0 | 0 | 131,072 |
| i32 | switch | Prior | 256 | 0 | 0 | 392,820 |
| i32 | switch | Slop | 256 | 0 | 0 | 392,820 |
| i32 | bands | Prior | 512 | 0 | 0 | 520,596 |
| i32 | bands | Slop | 512 | 0 | 0 | 520,596 |
| i32 | drift | Prior | 1,014 | 0 | 0 | 1,430,284 |
| i32 | drift | Slop | 1,014 | 0 | 0 | 1,430,284 |
| i32 | mixedHigh | Prior | 1,025 | 1,025 | 2,080,752 | 16,400 |
| i32 | mixedHigh | Slop | 1 | 1 | 2,097,136 | 16 |
| i32 | rotate | Prior | 1,025 | 1,025 | 2,080,752 | 16,396 |
| i32 | rotate | Slop | 1 | 1 | 2,097,136 | 16 |
| i32 | gaps | Prior | 1,025 | 993 | 253,760 | 1,843,388 |
| i32 | gaps | Slop | 4,121 | 4,121 | 2,047,656 | 49,476 |
| i32 | couple | Prior | 1,025 | 991 | 252,768 | 1,844,380 |
| i32 | couple | Slop | 4,121 | 4,121 | 2,047,656 | 49,476 |
| i32 | dense | Prior | 1,025 | 757 | 23,392 | 2,073,756 |
| i32 | dense | Slop | 34,380 | 34,380 | 1,684,336 | 412,652 |
| i32 | steps | Prior | 1,025 | 1,025 | 246,000 | 1,842,948 |
| i32 | steps | Slop | 8,192 | 8,192 | 1,966,064 | 98,312 |
| i32 | patches | Prior | 1,025 | 1,004 | 429,152 | 1,667,928 |
| i32 | patches | Slop | 2,732 | 2,732 | 2,054,608 | 32,784 |
| i32 | salt | Prior | 1,025 | 786 | 58,960 | 2,038,192 |
| i32 | salt | Slop | 8,074 | 7,083 | 477,504 | 1,619,624 |
| i64 | valid | Prior | 0 | 0 | 0 | 0 |
| i64 | valid | Slop | 0 | 0 | 0 | 0 |
| i64 | edges | Prior | 0 | 0 | 0 | 248,640 |
| i64 | edges | Slop | 0 | 0 | 0 | 248,640 |
| i64 | scattered | Prior | 1,025 | 0 | 0 | 2,092,700 |
| i64 | scattered | Slop | 1,025 | 0 | 0 | 2,092,700 |
| i64 | burst | Prior | 0 | 0 | 0 | 0 |
| i64 | burst | Slop | 0 | 0 | 0 | 0 |
| i64 | invalid | Prior | 0 | 0 | 0 | 0 |
| i64 | invalid | Slop | 0 | 0 | 0 | 0 |
| i64 | pulse | Prior | 0 | 0 | 0 | 16,384 |
| i64 | pulse | Slop | 0 | 0 | 0 | 16,384 |
| i64 | sparse | Prior | 1,025 | 0 | 0 | 2,026,248 |
| i64 | sparse | Slop | 1,025 | 0 | 0 | 2,026,248 |
| i64 | above | Prior | 0 | 0 | 0 | 0 |
| i64 | above | Slop | 0 | 0 | 0 | 0 |
| i64 | intervals | Prior | 0 | 0 | 0 | 340,080 |
| i64 | intervals | Slop | 0 | 0 | 0 | 340,080 |
| i64 | short | Prior | 0 | 0 | 0 | 599,184 |
| i64 | short | Slop | 0 | 0 | 0 | 599,184 |
| i64 | irregular | Prior | 1,024 | 0 | 0 | 1,884,448 |
| i64 | irregular | Slop | 1,024 | 0 | 0 | 1,884,448 |
| i64 | islands | Prior | 512 | 0 | 0 | 131,072 |
| i64 | islands | Slop | 512 | 0 | 0 | 131,072 |
| i64 | switch | Prior | 256 | 0 | 0 | 392,820 |
| i64 | switch | Slop | 256 | 0 | 0 | 392,820 |
| i64 | bands | Prior | 512 | 0 | 0 | 520,596 |
| i64 | bands | Slop | 512 | 0 | 0 | 520,596 |
| i64 | drift | Prior | 1,014 | 0 | 0 | 1,430,284 |
| i64 | drift | Slop | 1,014 | 0 | 0 | 1,430,284 |
| i64 | mixedHigh | Prior | 1,025 | 1,025 | 2,088,944 | 8,208 |
| i64 | mixedHigh | Slop | 1 | 1 | 2,097,136 | 16 |
| i64 | rotate | Prior | 1,025 | 1,025 | 2,088,936 | 8,212 |
| i64 | rotate | Slop | 1 | 1 | 2,097,136 | 16 |
| i64 | gaps | Prior | 1,025 | 1,009 | 257,832 | 1,839,316 |
| i64 | gaps | Slop | 4,121 | 4,121 | 2,064,152 | 32,988 |
| i64 | couple | Prior | 1,025 | 1,007 | 256,824 | 1,840,324 |
| i64 | couple | Slop | 4,121 | 4,121 | 2,064,152 | 32,988 |
| i64 | dense | Prior | 1,025 | 890 | 27,280 | 2,069,868 |
| i64 | dense | Slop | 34,380 | 34,380 | 1,821,876 | 275,140 |
| i64 | steps | Prior | 1,025 | 1,025 | 246,000 | 1,842,948 |
| i64 | steps | Slop | 8,192 | 8,192 | 1,998,808 | 65,544 |
| i64 | patches | Prior | 1,025 | 1,012 | 433,288 | 1,663,792 |
| i64 | patches | Slop | 2,732 | 2,732 | 2,061,832 | 21,856 |
| i64 | salt | Prior | 1,025 | 914 | 62,840 | 2,034,312 |
| i64 | salt | Slop | 13,243 | 12,378 | 814,564 | 1,282,552 |

## Generated code

Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the batch function. The last column compares the two normalized WebKit listings.

| Width | Program | Wasm bytes | V8 bytes | Open lines | Reserved lines | WebKit code |
| --- | --- | --- | --- | --- | --- | --- |
| i32 | Prior | 1793 | 2388 | 580 | 669 | different |
| i32 | C | 458 | 516 | 59 | 115 | different |
| i32 | Zig | 470 | 500 | 57 | 130 | different |
| i32 | C recent | 1496 | 2124 | 330 | 669 | different |
| i32 | C lanes | 1760 | 2572 | 382 | 786 | different |
| i32 | C resume | 1700 | 2836 | 372 | 714 | different |
| i32 | Slop | 1723 | 2708 | 519 | 617 | different |
| i64 | Prior | 1712 | 2388 | 585 | 683 | different |
| i64 | C | 462 | 516 | 59 | 114 | different |
| i64 | Zig | 474 | 504 | 57 | 130 | different |
| i64 | C recent | 1503 | 2268 | 309 | 687 | different |
| i64 | C lanes | 1770 | 2780 | 401 | 786 | different |
| i64 | C resume | 1759 | 3176 | 382 | 735 | different |
| i64 | Slop | 1663 | 2720 | 529 | 645 | different |

## Run records

Elapsed time includes startup, preparation and all checks. Timed seconds count recorded calls only. The [observer times](history/window-resume/elapsed.json) are relative to each run.

| Run | Rounds | Calls | Zeros | Elapsed s | Timed s | Host samples | Warnings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [i32-retry.json](history/window-resume/i32-retry.json) | 128 | 512 | 10 | 14.556 | 1.169 | 17 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-fold.json](history/window-resume/i32-fold.json) | 128 | 512 | 21 | 14.723 | 1.136 | 17 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-follow.json](history/window-resume/i32-follow.json) | 192 | 768 | 29 | 21.828 | 1.608 | 24 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-stride.json](history/window-resume/i32-stride.json) | 192 | 768 | 44 | 21.315 | 1.455 | 24 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-blocks.json](history/window-resume/i32-blocks.json) | 192 | 768 | 41 | 21.127 | 1.485 | 24 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-compiler-open.json](history/window-resume/i32-compiler-open.json) | 736 | 2944 | 186 | 79.200 | 5.533 | 82 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-peers-open.json](history/window-resume/i32-peers-open.json) | 1104 | 6624 | 200 | 114.679 | 15.729 | 117 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-compiler-reserved.json](history/window-resume/i32-compiler-reserved.json) | 736 | 2944 | 177 | 92.056 | 5.733 | 95 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-peers-reserved.json](history/window-resume/i32-peers-reserved.json) | 1104 | 6624 | 191 | 109.907 | 16.437 | 112 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-retry.json](history/window-resume/i64-retry.json) | 128 | 512 | 0 | 26.082 | 1.386 | 29 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-fold.json](history/window-resume/i64-fold.json) | 128 | 512 | 0 | 25.007 | 1.244 | 28 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-follow.json](history/window-resume/i64-follow.json) | 192 | 768 | 0 | 36.216 | 1.946 | 39 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-stride.json](history/window-resume/i64-stride.json) | 192 | 768 | 0 | 34.437 | 1.712 | 37 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-blocks.json](history/window-resume/i64-blocks.json) | 192 | 768 | 0 | 36.360 | 1.763 | 39 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-compiler-open.json](history/window-resume/i64-compiler-open.json) | 736 | 2944 | 1 | 126.980 | 6.924 | 129 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-peers-open.json](history/window-resume/i64-peers-open.json) | 1104 | 6624 | 13 | 175.581 | 16.746 | 178 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-compiler-reserved.json](history/window-resume/i64-compiler-reserved.json) | 736 | 2944 | 14 | 115.914 | 6.646 | 118 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-peers-reserved.json](history/window-resume/i64-peers-reserved.json) | 1104 | 6624 | 11 | 171.485 | 17.468 | 174 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Medians in milliseconds

The first four times come from the compiler group and the next six come from the peer group. Slop B is the duplicate in that group. Gap is the larger difference between paired copies. Zero marks a zero-duration sample in either group.

### i32 on Node v26.14.0

| Input | Layout | Order | Slop | Prior | C resume | Slop B | Slop | C | Zig | C recent | C lanes | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.526 | 1.448 | 1.685 | 1.445 | 1.416 | 2.257 | 2.191 | 1.698 | 1.583 | 1.427 | 0.081 |  |
| valid | open | reverse | 1.618 | 1.649 | 1.835 | 1.620 | 1.550 | 2.464 | 2.368 | 1.867 | 1.728 | 1.549 | 0.002 |  |
| valid | reserved | forward | 1.465 | 1.445 | 1.650 | 1.464 | 1.422 | 2.261 | 2.163 | 1.714 | 1.585 | 1.420 | 0.001 |  |
| valid | reserved | reverse | 1.399 | 1.448 | 1.577 | 1.410 | 1.429 | 2.436 | 2.219 | 1.722 | 1.639 | 1.447 | 0.018 |  |
| edges | open | forward | 1.717 | 1.858 | 2.101 | 1.768 | 1.749 | 2.369 | 2.344 | 2.070 | 1.987 | 1.739 | 0.050 |  |
| edges | open | reverse | 2.147 | 2.045 | 2.331 | 2.085 | 1.892 | 2.663 | 2.489 | 2.227 | 2.133 | 1.892 | 0.062 |  |
| edges | reserved | forward | 1.764 | 1.756 | 1.971 | 1.772 | 1.724 | 2.406 | 2.297 | 2.035 | 1.984 | 1.727 | 0.008 |  |
| edges | reserved | reverse | 1.718 | 1.723 | 1.925 | 1.703 | 1.743 | 2.412 | 2.321 | 2.058 | 1.975 | 1.733 | 0.015 |  |
| scattered | open | forward | 2.619 | 2.901 | 3.025 | 2.634 | 2.911 | 6.801 | 6.456 | 3.368 | 3.357 | 2.903 | 0.015 |  |
| scattered | open | reverse | 2.833 | 2.723 | 3.334 | 2.817 | 2.785 | 6.449 | 6.294 | 3.239 | 3.209 | 2.784 | 0.015 |  |
| scattered | reserved | forward | 2.556 | 2.565 | 2.917 | 2.548 | 2.560 | 5.846 | 5.708 | 2.918 | 2.944 | 2.554 | 0.008 |  |
| scattered | reserved | reverse | 2.516 | 2.524 | 2.927 | 2.515 | 2.546 | 5.817 | 5.775 | 2.997 | 2.949 | 2.575 | 0.029 |  |
| burst | open | forward | 1.542 | 1.542 | 1.727 | 1.544 | 1.550 | 2.527 | 2.409 | 1.874 | 1.701 | 1.539 | 0.010 |  |
| burst | open | reverse | 1.576 | 1.582 | 1.759 | 1.559 | 1.550 | 2.466 | 2.377 | 1.883 | 1.735 | 1.559 | 0.017 |  |
| burst | reserved | forward | 1.440 | 1.479 | 1.614 | 1.423 | 1.422 | 2.380 | 2.193 | 1.704 | 1.594 | 1.421 | 0.018 |  |
| burst | reserved | reverse | 1.404 | 1.398 | 1.564 | 1.404 | 1.428 | 2.407 | 2.173 | 1.723 | 1.614 | 1.455 | 0.027 |  |
| invalid | open | forward | 0.457 | 0.466 | 0.483 | 0.465 | 0.483 | 1.468 | 1.283 | 0.512 | 0.495 | 0.487 | 0.008 |  |
| invalid | open | reverse | 0.522 | 0.518 | 0.548 | 0.524 | 0.468 | 1.375 | 1.228 | 0.492 | 0.485 | 0.477 | 0.009 |  |
| invalid | reserved | forward | 0.466 | 0.463 | 0.452 | 0.437 | 0.448 | 1.263 | 1.143 | 0.495 | 0.501 | 0.476 | 0.030 |  |
| invalid | reserved | reverse | 0.433 | 0.441 | 0.460 | 0.421 | 0.476 | 1.318 | 1.337 | 0.496 | 0.483 | 0.468 | 0.013 |  |
| pulse | open | forward | 1.599 | 1.681 | 1.812 | 1.627 | 1.565 | 2.413 | 2.383 | 1.859 | 1.730 | 1.544 | 0.029 |  |
| pulse | open | reverse | 1.470 | 1.464 | 1.619 | 1.445 | 1.645 | 2.505 | 2.553 | 1.946 | 1.819 | 1.605 | 0.041 |  |
| pulse | reserved | forward | 1.449 | 1.517 | 1.648 | 1.468 | 1.443 | 2.345 | 2.205 | 1.732 | 1.604 | 1.455 | 0.020 |  |
| pulse | reserved | reverse | 1.417 | 1.424 | 1.611 | 1.419 | 1.468 | 2.270 | 2.203 | 1.746 | 1.613 | 1.468 | 0.002 |  |
| sparse | open | forward | 2.772 | 2.813 | 3.186 | 2.745 | 2.669 | 3.405 | 3.249 | 3.099 | 3.059 | 2.692 | 0.027 |  |
| sparse | open | reverse | 2.662 | 2.589 | 3.035 | 2.685 | 2.788 | 3.607 | 3.341 | 3.197 | 3.201 | 2.789 | 0.023 |  |
| sparse | reserved | forward | 2.595 | 2.568 | 3.053 | 2.609 | 2.505 | 3.192 | 3.060 | 2.916 | 2.918 | 2.497 | 0.014 |  |
| sparse | reserved | reverse | 2.496 | 2.504 | 2.871 | 2.508 | 2.547 | 3.229 | 3.073 | 2.920 | 2.938 | 2.509 | 0.037 |  |
| above | open | forward | 0.460 | 0.471 | 0.460 | 0.441 | 0.455 | 1.318 | 1.178 | 0.477 | 0.474 | 0.458 | 0.019 |  |
| above | open | reverse | 0.478 | 0.473 | 0.489 | 0.499 | 0.481 | 1.373 | 1.237 | 0.485 | 0.473 | 0.477 | 0.021 |  |
| above | reserved | forward | 0.449 | 0.452 | 0.463 | 0.442 | 0.475 | 1.263 | 1.142 | 0.506 | 0.494 | 0.477 | 0.007 |  |
| above | reserved | reverse | 0.433 | 0.424 | 0.447 | 0.448 | 0.443 | 1.257 | 1.151 | 0.479 | 0.465 | 0.471 | 0.028 |  |
| intervals | open | forward | 1.787 | 1.702 | 1.950 | 1.799 | 1.792 | 2.346 | 2.375 | 2.004 | 2.125 | 1.743 | 0.050 |  |
| intervals | open | reverse | 1.679 | 1.686 | 1.899 | 1.729 | 1.781 | 2.404 | 2.388 | 1.987 | 1.984 | 1.768 | 0.051 |  |
| intervals | reserved | forward | 1.660 | 1.570 | 1.839 | 1.660 | 1.607 | 2.194 | 2.179 | 1.772 | 1.800 | 1.609 | 0.001 |  |
| intervals | reserved | reverse | 1.619 | 1.562 | 1.789 | 1.640 | 1.621 | 2.183 | 2.202 | 1.807 | 1.792 | 1.661 | 0.039 |  |
| short | open | forward | 2.142 | 2.084 | 2.448 | 2.142 | 2.131 | 2.369 | 2.454 | 2.496 | 2.574 | 2.169 | 0.038 |  |
| short | open | reverse | 2.070 | 2.004 | 2.312 | 2.052 | 2.203 | 2.438 | 2.449 | 2.509 | 2.505 | 2.195 | 0.019 |  |
| short | reserved | forward | 2.010 | 1.947 | 2.296 | 2.032 | 2.004 | 2.211 | 2.247 | 2.336 | 2.331 | 2.000 | 0.022 |  |
| short | reserved | reverse | 2.032 | 1.978 | 2.328 | 2.011 | 1.991 | 2.222 | 2.257 | 2.366 | 2.302 | 2.030 | 0.040 |  |
| irregular | open | forward | 3.027 | 3.014 | 3.289 | 3.015 | 3.016 | 3.180 | 3.114 | 3.197 | 3.218 | 2.988 | 0.028 |  |
| irregular | open | reverse | 3.308 | 3.305 | 3.493 | 3.278 | 3.110 | 3.335 | 3.240 | 3.403 | 3.386 | 3.108 | 0.030 |  |
| irregular | reserved | forward | 2.859 | 2.912 | 3.165 | 2.860 | 2.828 | 3.093 | 2.951 | 3.086 | 3.115 | 2.824 | 0.004 |  |
| irregular | reserved | reverse | 2.865 | 2.846 | 3.116 | 2.826 | 2.856 | 3.050 | 2.949 | 3.120 | 3.106 | 2.843 | 0.039 |  |
| islands | open | forward | 1.572 | 1.561 | 1.779 | 1.578 | 1.614 | 2.466 | 2.330 | 1.911 | 1.819 | 1.575 | 0.039 |  |
| islands | open | reverse | 1.715 | 1.756 | 1.899 | 1.669 | 1.642 | 2.583 | 2.418 | 1.965 | 1.845 | 1.639 | 0.046 |  |
| islands | reserved | forward | 1.524 | 1.531 | 1.724 | 1.521 | 1.489 | 2.354 | 2.171 | 1.795 | 1.674 | 1.500 | 0.011 |  |
| islands | reserved | reverse | 1.488 | 1.489 | 1.685 | 1.497 | 1.507 | 2.251 | 2.245 | 1.786 | 1.695 | 1.531 | 0.024 |  |
| switch | open | forward | 1.739 | 1.691 | 1.962 | 1.748 | 1.700 | 2.351 | 2.311 | 1.881 | 1.959 | 1.737 | 0.036 |  |
| switch | open | reverse | 1.998 | 1.886 | 2.291 | 1.964 | 1.831 | 2.533 | 2.512 | 2.037 | 2.118 | 1.804 | 0.034 |  |
| switch | reserved | forward | 1.677 | 1.615 | 1.892 | 1.652 | 1.647 | 2.271 | 2.255 | 1.876 | 1.902 | 1.662 | 0.025 |  |
| switch | reserved | reverse | 1.654 | 1.593 | 1.870 | 1.623 | 1.652 | 2.265 | 2.262 | 1.855 | 1.886 | 1.661 | 0.031 |  |
| bands | open | forward | 1.724 | 1.728 | 1.938 | 1.732 | 2.128 | 3.797 | 3.627 | 2.735 | 2.609 | 2.144 | 0.015 |  |
| bands | open | reverse | 1.883 | 1.889 | 2.199 | 1.995 | 1.872 | 3.357 | 3.093 | 2.324 | 2.386 | 1.875 | 0.111 |  |
| bands | reserved | forward | 1.779 | 1.805 | 1.992 | 1.772 | 1.735 | 3.036 | 2.846 | 2.110 | 2.103 | 1.730 | 0.006 |  |
| bands | reserved | reverse | 1.699 | 1.707 | 1.944 | 1.707 | 1.732 | 3.035 | 2.830 | 2.156 | 2.126 | 1.726 | 0.008 |  |
| drift | open | forward | 2.298 | 2.324 | 2.602 | 2.262 | 2.710 | 4.983 | 4.858 | 3.288 | 3.181 | 2.775 | 0.065 |  |
| drift | open | reverse | 2.609 | 2.620 | 2.929 | 2.623 | 2.403 | 4.457 | 4.280 | 2.834 | 2.825 | 2.401 | 0.013 |  |
| drift | reserved | forward | 2.203 | 2.240 | 2.570 | 2.183 | 2.201 | 4.073 | 3.918 | 2.599 | 2.577 | 2.187 | 0.020 |  |
| drift | reserved | reverse | 2.212 | 2.189 | 2.540 | 2.198 | 2.197 | 4.027 | 3.924 | 2.577 | 2.604 | 2.213 | 0.016 |  |
| mixedHigh | open | forward | 0.440 | 0.526 | 0.485 | 0.432 | 0.547 | 1.569 | 1.423 | 3.574 | 0.686 | 0.591 | 0.044 |  |
| mixedHigh | open | reverse | 0.614 | 0.650 | 0.608 | 0.591 | 0.437 | 1.366 | 1.236 | 3.162 | 0.563 | 0.428 | 0.023 |  |
| mixedHigh | reserved | forward | 0.373 | 0.479 | 0.442 | 0.423 | 0.448 | 1.259 | 1.135 | 2.903 | 0.554 | 0.448 | 0.050 |  |
| mixedHigh | reserved | reverse | 0.428 | 0.519 | 0.449 | 0.428 | 0.456 | 1.255 | 1.142 | 2.906 | 0.563 | 0.445 | 0.010 |  |
| rotate | open | forward | 0.559 | 0.606 | 0.566 | 0.575 | 0.410 | 1.276 | 1.150 | 3.122 | 0.534 | 0.399 | 0.016 |  |
| rotate | open | reverse | 0.576 | 0.870 | 0.753 | 0.561 | 0.431 | 1.373 | 1.233 | 3.163 | 0.586 | 0.437 | 0.015 |  |
| rotate | reserved | forward | 0.416 | 0.620 | 0.494 | 0.453 | 0.448 | 1.258 | 1.160 | 2.894 | 0.553 | 0.444 | 0.037 |  |
| rotate | reserved | reverse | 0.446 | 0.514 | 0.457 | 0.432 | 0.405 | 1.271 | 1.137 | 2.887 | 0.518 | 0.410 | 0.014 |  |
| gaps | open | forward | 0.470 | 3.324 | 0.510 | 0.502 | 0.462 | 1.309 | 1.176 | 3.641 | 3.325 | 0.470 | 0.032 |  |
| gaps | open | reverse | 0.496 | 3.494 | 0.639 | 0.523 | 0.518 | 1.439 | 1.281 | 3.995 | 3.608 | 0.510 | 0.027 |  |
| gaps | reserved | forward | 0.551 | 3.527 | 0.568 | 0.614 | 0.483 | 1.288 | 1.177 | 3.639 | 3.279 | 0.500 | 0.063 |  |
| gaps | reserved | reverse | 0.502 | 3.259 | 0.520 | 0.476 | 0.476 | 1.271 | 1.173 | 3.650 | 3.332 | 0.476 | 0.026 |  |
| couple | open | forward | 0.453 | 3.303 | 0.533 | 0.458 | 0.466 | 1.276 | 1.155 | 3.616 | 3.280 | 0.461 | 0.005 |  |
| couple | open | reverse | 0.670 | 3.575 | 0.794 | 0.790 | 0.515 | 1.406 | 1.273 | 3.989 | 3.590 | 0.500 | 0.120 |  |
| couple | reserved | forward | 0.468 | 3.809 | 0.604 | 0.450 | 0.504 | 1.297 | 1.170 | 3.670 | 3.276 | 0.493 | 0.018 |  |
| couple | reserved | reverse | 0.509 | 3.252 | 0.532 | 0.481 | 0.495 | 1.311 | 1.207 | 3.737 | 3.354 | 0.483 | 0.028 |  |
| dense | open | forward | 1.068 | 3.325 | 1.212 | 1.074 | 1.066 | 1.265 | 1.207 | 3.396 | 3.383 | 1.074 | 0.008 |  |
| dense | open | reverse | 1.293 | 3.947 | 1.403 | 1.277 | 1.177 | 1.409 | 1.335 | 3.774 | 3.830 | 1.176 | 0.017 |  |
| dense | reserved | forward | 1.110 | 3.695 | 1.427 | 1.124 | 1.071 | 1.301 | 1.228 | 3.470 | 3.455 | 1.079 | 0.015 |  |
| dense | reserved | reverse | 1.071 | 3.348 | 1.199 | 1.074 | 1.084 | 1.284 | 1.233 | 3.460 | 3.434 | 1.100 | 0.016 |  |
| steps | open | forward | 0.521 | 3.232 | 0.588 | 0.520 | 0.522 | 1.357 | 1.250 | 3.642 | 3.288 | 0.519 | 0.002 |  |
| steps | open | reverse | 0.616 | 3.389 | 0.691 | 0.602 | 0.581 | 1.490 | 1.361 | 4.026 | 3.561 | 0.581 | 0.014 |  |
| steps | reserved | forward | 0.566 | 3.204 | 0.708 | 0.623 | 0.532 | 1.370 | 1.243 | 3.618 | 3.261 | 0.567 | 0.058 |  |
| steps | reserved | reverse | 0.570 | 3.219 | 0.607 | 0.548 | 0.550 | 1.357 | 1.254 | 3.611 | 3.239 | 0.562 | 0.022 |  |
| patches | open | forward | 0.461 | 3.003 | 0.530 | 0.461 | 0.448 | 1.298 | 1.181 | 3.614 | 2.986 | 0.485 | 0.037 |  |
| patches | open | reverse | 0.522 | 3.182 | 0.558 | 0.498 | 0.524 | 1.440 | 1.292 | 3.988 | 3.309 | 0.524 | 0.024 |  |
| patches | reserved | forward | 0.533 | 3.054 | 0.571 | 0.547 | 0.511 | 1.335 | 1.196 | 3.638 | 3.034 | 0.515 | 0.015 |  |
| patches | reserved | reverse | 0.493 | 3.014 | 0.553 | 0.512 | 0.495 | 1.347 | 1.208 | 3.684 | 3.032 | 0.511 | 0.019 |  |
| salt | open | forward | 2.927 | 3.392 | 2.917 | 2.882 | 2.862 | 1.489 | 1.408 | 3.553 | 3.476 | 2.911 | 0.048 |  |
| salt | open | reverse | 3.031 | 3.596 | 3.112 | 3.006 | 3.105 | 1.636 | 1.485 | 3.870 | 3.742 | 3.122 | 0.025 |  |
| salt | reserved | forward | 2.881 | 3.431 | 3.077 | 2.884 | 2.843 | 1.499 | 1.372 | 3.507 | 3.421 | 2.833 | 0.010 |  |
| salt | reserved | reverse | 2.865 | 3.405 | 2.910 | 2.864 | 2.851 | 1.496 | 1.365 | 3.533 | 3.430 | 2.834 | 0.017 |  |

### i32 on Chromium 159.0.8154.58

| Input | Layout | Order | Slop | Prior | C resume | Slop B | Slop | C | Zig | C recent | C lanes | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.450 | 1.500 | 1.800 | 1.550 | 1.550 | 2.450 | 2.400 | 1.900 | 1.950 | 1.650 | 0.100 |  |
| valid | open | reverse | 1.600 | 1.700 | 1.900 | 1.600 | 1.650 | 2.450 | 2.450 | 1.900 | 1.900 | 1.600 | 0.050 |  |
| valid | reserved | forward | 1.400 | 1.550 | 1.750 | 1.550 | 1.450 | 2.350 | 2.200 | 1.800 | 1.800 | 1.800 | 0.350 |  |
| valid | reserved | reverse | 1.500 | 1.500 | 1.800 | 1.450 | 1.450 | 2.250 | 2.150 | 1.700 | 1.700 | 1.500 | 0.050 |  |
| edges | open | forward | 1.950 | 1.950 | 2.200 | 1.950 | 1.850 | 2.550 | 2.450 | 2.100 | 2.100 | 1.850 | 0.000 |  |
| edges | open | reverse | 2.000 | 1.900 | 2.350 | 1.950 | 1.950 | 2.600 | 2.500 | 2.200 | 2.200 | 2.000 | 0.050 |  |
| edges | reserved | forward | 1.800 | 1.850 | 2.200 | 1.800 | 1.800 | 2.550 | 2.400 | 2.100 | 2.150 | 2.100 | 0.300 |  |
| edges | reserved | reverse | 1.900 | 1.800 | 2.100 | 1.850 | 1.800 | 2.400 | 2.300 | 2.050 | 2.000 | 1.800 | 0.050 |  |
| scattered | open | forward | 2.600 | 2.650 | 3.100 | 2.600 | 2.500 | 5.800 | 5.700 | 2.950 | 3.000 | 2.550 | 0.050 |  |
| scattered | open | reverse | 2.850 | 2.900 | 3.650 | 2.800 | 3.000 | 6.400 | 6.300 | 3.350 | 3.250 | 2.850 | 0.150 |  |
| scattered | reserved | forward | 2.600 | 2.600 | 3.050 | 2.600 | 2.650 | 5.800 | 5.800 | 3.000 | 2.950 | 2.700 | 0.050 |  |
| scattered | reserved | reverse | 2.600 | 2.600 | 3.050 | 2.550 | 2.500 | 5.900 | 5.850 | 3.000 | 3.000 | 2.700 | 0.200 |  |
| burst | open | forward | 1.600 | 1.550 | 1.800 | 1.700 | 1.600 | 2.450 | 2.400 | 1.850 | 1.900 | 1.600 | 0.100 |  |
| burst | open | reverse | 1.700 | 1.600 | 2.150 | 1.700 | 1.650 | 2.450 | 2.400 | 1.900 | 2.000 | 1.600 | 0.050 |  |
| burst | reserved | forward | 1.550 | 1.650 | 2.100 | 1.700 | 1.550 | 2.350 | 2.300 | 1.750 | 1.850 | 1.800 | 0.250 |  |
| burst | reserved | reverse | 1.500 | 1.450 | 1.800 | 1.500 | 1.550 | 2.450 | 2.250 | 1.750 | 1.850 | 1.550 | 0.000 |  |
| invalid | open | forward | 0.800 | 0.800 | 0.700 | 0.850 | 0.500 | 1.300 | 1.250 | 0.500 | 0.550 | 0.550 | 0.050 |  |
| invalid | open | reverse | 0.550 | 0.500 | 0.500 | 0.500 | 0.450 | 1.400 | 1.300 | 0.500 | 0.500 | 0.450 | 0.050 |  |
| invalid | reserved | forward | 0.450 | 0.550 | 0.450 | 0.500 | 0.450 | 1.300 | 1.200 | 0.500 | 0.500 | 0.500 | 0.050 |  |
| invalid | reserved | reverse | 0.500 | 0.500 | 0.400 | 0.400 | 0.450 | 1.250 | 1.150 | 0.500 | 0.500 | 0.500 | 0.100 |  |
| pulse | open | forward | 1.500 | 1.550 | 2.050 | 1.650 | 1.550 | 2.200 | 2.200 | 1.800 | 1.750 | 1.550 | 0.150 |  |
| pulse | open | reverse | 1.750 | 1.750 | 2.150 | 1.750 | 1.650 | 2.550 | 2.400 | 1.850 | 1.900 | 1.600 | 0.050 |  |
| pulse | reserved | forward | 1.500 | 1.550 | 1.800 | 1.500 | 1.550 | 2.400 | 2.200 | 1.800 | 1.800 | 1.750 | 0.200 |  |
| pulse | reserved | reverse | 1.500 | 1.500 | 1.800 | 1.500 | 1.500 | 2.300 | 2.200 | 1.750 | 1.750 | 1.500 | 0.000 |  |
| sparse | open | forward | 2.600 | 2.650 | 3.100 | 2.600 | 2.550 | 3.200 | 3.100 | 2.900 | 3.000 | 2.550 | 0.000 |  |
| sparse | open | reverse | 2.550 | 2.500 | 3.000 | 2.500 | 2.850 | 3.550 | 3.400 | 3.250 | 3.200 | 2.800 | 0.050 |  |
| sparse | reserved | forward | 2.550 | 2.600 | 3.150 | 2.600 | 2.500 | 3.300 | 3.050 | 2.900 | 2.950 | 2.600 | 0.100 |  |
| sparse | reserved | reverse | 2.600 | 2.600 | 3.100 | 2.550 | 2.600 | 3.300 | 3.000 | 3.000 | 3.000 | 2.600 | 0.050 |  |
| above | open | forward | 0.500 | 0.400 | 0.450 | 0.450 | 0.450 | 1.350 | 1.250 | 0.450 | 0.450 | 0.450 | 0.050 |  |
| above | open | reverse | 0.600 | 0.550 | 0.550 | 0.500 | 0.500 | 1.350 | 1.250 | 0.500 | 0.500 | 0.450 | 0.100 |  |
| above | reserved | forward | 0.400 | 0.500 | 0.550 | 0.500 | 0.400 | 1.250 | 1.150 | 0.450 | 0.500 | 0.500 | 0.100 |  |
| above | reserved | reverse | 0.500 | 0.500 | 0.400 | 0.550 | 0.500 | 1.200 | 1.200 | 0.450 | 0.500 | 0.500 | 0.050 |  |
| intervals | open | forward | 1.500 | 1.550 | 1.950 | 1.500 | 1.750 | 2.400 | 2.450 | 2.100 | 2.100 | 1.750 | 0.000 |  |
| intervals | open | reverse | 1.750 | 1.650 | 2.200 | 1.750 | 1.800 | 2.450 | 2.400 | 2.150 | 2.100 | 1.750 | 0.050 |  |
| intervals | reserved | forward | 1.600 | 1.600 | 1.950 | 1.650 | 1.600 | 2.200 | 2.150 | 1.900 | 1.800 | 1.850 | 0.250 |  |
| intervals | reserved | reverse | 1.650 | 1.600 | 2.000 | 1.600 | 1.600 | 2.200 | 2.200 | 1.850 | 1.850 | 1.550 | 0.050 |  |
| short | open | forward | 2.100 | 2.150 | 2.500 | 2.200 | 2.300 | 2.400 | 2.450 | 2.600 | 2.600 | 2.200 | 0.100 |  |
| short | open | reverse | 2.100 | 2.050 | 2.450 | 2.100 | 2.300 | 2.500 | 2.500 | 2.600 | 2.500 | 2.200 | 0.100 |  |
| short | reserved | forward | 2.100 | 2.100 | 2.500 | 2.100 | 2.100 | 2.200 | 2.250 | 2.400 | 2.350 | 2.350 | 0.250 |  |
| short | reserved | reverse | 2.000 | 2.000 | 2.500 | 2.100 | 2.000 | 2.200 | 2.300 | 2.450 | 2.300 | 2.000 | 0.100 |  |
| irregular | open | forward | 3.150 | 3.150 | 3.350 | 3.250 | 3.050 | 3.250 | 3.200 | 3.300 | 3.450 | 3.100 | 0.100 |  |
| irregular | open | reverse | 2.850 | 2.800 | 3.100 | 2.900 | 3.200 | 3.400 | 3.300 | 3.400 | 3.550 | 3.150 | 0.050 |  |
| irregular | reserved | forward | 3.000 | 2.900 | 3.150 | 2.950 | 3.100 | 3.350 | 3.200 | 3.400 | 3.550 | 3.100 | 0.050 |  |
| irregular | reserved | reverse | 2.900 | 2.900 | 3.150 | 2.950 | 2.850 | 3.000 | 2.900 | 3.100 | 3.100 | 2.800 | 0.050 |  |
| islands | open | forward | 1.550 | 1.700 | 1.950 | 1.500 | 1.650 | 2.450 | 2.350 | 1.900 | 1.950 | 1.700 | 0.050 |  |
| islands | open | reverse | 1.550 | 1.550 | 1.950 | 1.550 | 1.700 | 2.500 | 2.450 | 2.000 | 2.050 | 1.700 | 0.000 |  |
| islands | reserved | forward | 1.550 | 1.550 | 2.000 | 1.600 | 1.900 | 2.950 | 2.750 | 2.250 | 2.250 | 2.300 | 0.400 |  |
| islands | reserved | reverse | 1.500 | 1.500 | 1.850 | 1.600 | 1.500 | 2.400 | 2.200 | 1.750 | 1.850 | 1.600 | 0.100 |  |
| switch | open | forward | 1.750 | 1.800 | 2.150 | 1.800 | 1.800 | 2.400 | 2.500 | 2.050 | 2.050 | 1.750 | 0.050 |  |
| switch | open | reverse | 1.700 | 1.600 | 2.100 | 1.700 | 1.900 | 2.600 | 2.600 | 2.200 | 2.200 | 1.900 | 0.000 |  |
| switch | reserved | forward | 1.650 | 1.650 | 2.050 | 1.600 | 1.750 | 2.300 | 2.650 | 2.050 | 1.900 | 1.950 | 0.200 |  |
| switch | reserved | reverse | 1.700 | 1.550 | 2.000 | 1.650 | 1.600 | 2.250 | 2.300 | 1.950 | 1.950 | 1.600 | 0.050 |  |
| bands | open | forward | 1.800 | 1.800 | 2.300 | 1.900 | 1.850 | 3.150 | 3.000 | 2.200 | 2.350 | 1.900 | 0.100 |  |
| bands | open | reverse | 1.750 | 1.800 | 2.200 | 1.700 | 1.950 | 3.400 | 3.300 | 2.300 | 2.400 | 2.000 | 0.050 |  |
| bands | reserved | forward | 1.700 | 1.800 | 2.200 | 1.800 | 1.800 | 3.050 | 3.150 | 2.150 | 2.400 | 1.950 | 0.150 |  |
| bands | reserved | reverse | 1.800 | 1.700 | 2.150 | 1.800 | 1.850 | 3.000 | 2.900 | 2.150 | 2.300 | 1.800 | 0.050 |  |
| drift | open | forward | 2.350 | 2.400 | 2.900 | 2.400 | 2.300 | 4.200 | 4.200 | 2.700 | 2.800 | 2.300 | 0.050 |  |
| drift | open | reverse | 2.200 | 2.250 | 2.600 | 2.200 | 2.500 | 4.500 | 4.450 | 2.900 | 2.950 | 2.400 | 0.100 |  |
| drift | reserved | forward | 2.300 | 2.300 | 2.700 | 2.200 | 2.300 | 4.150 | 4.050 | 2.600 | 2.700 | 2.300 | 0.100 |  |
| drift | reserved | reverse | 2.250 | 2.300 | 2.700 | 2.200 | 2.250 | 4.200 | 3.950 | 2.650 | 2.700 | 2.300 | 0.050 |  |
| mixedHigh | open | forward | 0.400 | 0.550 | 0.450 | 0.500 | 0.400 | 1.300 | 1.200 | 3.000 | 0.500 | 0.450 | 0.100 |  |
| mixedHigh | open | reverse | 0.450 | 0.500 | 0.400 | 0.400 | 0.450 | 1.400 | 1.200 | 3.200 | 0.600 | 0.400 | 0.050 |  |
| mixedHigh | reserved | forward | 0.450 | 0.500 | 0.450 | 0.400 | 0.400 | 1.300 | 1.100 | 2.900 | 0.600 | 0.400 | 0.050 |  |
| mixedHigh | reserved | reverse | 0.450 | 0.550 | 0.450 | 0.400 | 0.400 | 1.300 | 1.200 | 2.950 | 0.600 | 0.450 | 0.050 |  |
| rotate | open | forward | 0.350 | 0.550 | 0.450 | 0.450 | 0.350 | 1.350 | 1.200 | 3.000 | 0.550 | 0.400 | 0.100 |  |
| rotate | open | reverse | 0.500 | 0.550 | 0.500 | 0.400 | 0.450 | 1.350 | 1.250 | 3.200 | 0.600 | 0.450 | 0.100 |  |
| rotate | reserved | forward | 0.500 | 0.500 | 0.450 | 0.450 | 0.400 | 1.300 | 1.150 | 2.900 | 0.500 | 0.450 | 0.050 |  |
| rotate | reserved | reverse | 0.500 | 0.450 | 0.500 | 0.400 | 0.400 | 1.250 | 1.200 | 2.950 | 0.550 | 0.500 | 0.100 |  |
| gaps | open | forward | 0.450 | 3.450 | 0.550 | 0.550 | 0.500 | 1.300 | 1.250 | 3.700 | 3.350 | 0.600 | 0.100 |  |
| gaps | open | reverse | 0.500 | 3.350 | 0.500 | 0.500 | 0.600 | 1.500 | 1.250 | 3.850 | 3.500 | 0.500 | 0.100 |  |
| gaps | reserved | forward | 0.450 | 3.400 | 0.500 | 0.500 | 0.500 | 1.300 | 1.200 | 3.650 | 3.300 | 0.500 | 0.050 |  |
| gaps | reserved | reverse | 0.500 | 3.300 | 0.600 | 0.550 | 0.500 | 1.300 | 1.200 | 3.700 | 3.300 | 0.500 | 0.050 |  |
| couple | open | forward | 0.500 | 3.450 | 0.500 | 0.600 | 0.500 | 1.450 | 1.250 | 4.200 | 3.400 | 0.500 | 0.100 |  |
| couple | open | reverse | 0.500 | 3.300 | 0.500 | 0.550 | 0.550 | 1.400 | 1.300 | 4.000 | 3.600 | 0.600 | 0.050 |  |
| couple | reserved | forward | 0.450 | 3.350 | 0.650 | 0.550 | 0.500 | 1.300 | 1.200 | 3.650 | 3.300 | 0.500 | 0.100 |  |
| couple | reserved | reverse | 0.450 | 3.300 | 0.500 | 0.500 | 0.500 | 1.350 | 1.150 | 3.700 | 3.300 | 0.500 | 0.050 |  |
| dense | open | forward | 1.150 | 3.600 | 1.350 | 1.100 | 1.200 | 1.400 | 1.300 | 3.850 | 3.800 | 1.150 | 0.050 |  |
| dense | open | reverse | 1.150 | 3.450 | 1.250 | 1.100 | 1.250 | 1.450 | 1.350 | 3.950 | 3.750 | 1.200 | 0.050 |  |
| dense | reserved | forward | 1.100 | 3.400 | 1.200 | 1.100 | 1.100 | 1.300 | 1.250 | 3.500 | 3.400 | 1.100 | 0.000 |  |
| dense | reserved | reverse | 1.100 | 3.400 | 1.200 | 1.100 | 1.100 | 1.350 | 1.300 | 3.500 | 3.450 | 1.100 | 0.000 |  |
| steps | open | forward | 0.550 | 3.450 | 0.650 | 0.600 | 0.700 | 1.500 | 1.300 | 3.950 | 3.700 | 0.800 | 0.100 |  |
| steps | open | reverse | 0.600 | 3.200 | 0.650 | 0.550 | 0.700 | 1.550 | 1.400 | 4.000 | 3.600 | 0.600 | 0.100 |  |
| steps | reserved | forward | 0.600 | 3.250 | 0.600 | 0.600 | 0.600 | 1.400 | 1.250 | 3.650 | 3.300 | 0.600 | 0.000 |  |
| steps | reserved | reverse | 0.600 | 3.300 | 0.600 | 0.650 | 0.700 | 1.400 | 1.300 | 3.700 | 3.300 | 0.650 | 0.050 |  |
| patches | open | forward | 0.650 | 3.250 | 0.550 | 0.500 | 0.500 | 1.400 | 1.350 | 3.700 | 3.150 | 0.500 | 0.150 |  |
| patches | open | reverse | 0.550 | 3.200 | 0.550 | 0.500 | 0.500 | 1.500 | 1.350 | 3.900 | 3.300 | 0.500 | 0.050 |  |
| patches | reserved | forward | 0.500 | 3.000 | 0.550 | 0.500 | 0.500 | 1.350 | 1.200 | 3.750 | 3.050 | 0.500 | 0.000 |  |
| patches | reserved | reverse | 0.500 | 3.100 | 0.550 | 0.500 | 0.600 | 1.400 | 1.200 | 3.750 | 3.000 | 0.500 | 0.100 |  |
| salt | open | forward | 2.900 | 3.350 | 2.950 | 2.900 | 3.350 | 1.900 | 1.700 | 4.450 | 4.450 | 3.400 | 0.050 |  |
| salt | open | reverse | 2.850 | 3.350 | 2.950 | 2.800 | 3.100 | 1.600 | 1.400 | 3.700 | 3.600 | 3.100 | 0.050 |  |
| salt | reserved | forward | 2.900 | 3.350 | 3.000 | 2.850 | 2.800 | 1.500 | 1.350 | 3.500 | 3.500 | 2.900 | 0.100 |  |
| salt | reserved | reverse | 2.800 | 3.350 | 2.900 | 2.850 | 2.850 | 1.500 | 1.400 | 3.500 | 3.500 | 2.900 | 0.050 |  |

### i32 on Firefox 162.0

| Input | Layout | Order | Slop | Prior | C resume | Slop B | Slop | C | Zig | C recent | C lanes | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 7.500 | 7.000 | 3.500 | 4.000 | 4.000 | 1.000 |  |
| valid | open | reverse | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 3.500 | 3.000 | 2.000 | 1.000 | 1.500 | 0.500 |  |
| valid | reserved | forward | 2.500 | 2.500 | 4.000 | 4.500 | 2.500 | 6.000 | 7.000 | 2.500 | 1.500 | 2.000 | 2.000 |  |
| valid | reserved | reverse | 2.000 | 2.000 | 1.500 | 2.000 | 1.500 | 3.000 | 3.500 | 2.000 | 1.500 | 1.000 | 0.500 | yes |
| edges | open | forward | 1.500 | 1.000 | 2.000 | 1.500 | 2.000 | 4.000 | 4.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| edges | open | reverse | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| edges | reserved | forward | 2.000 | 3.000 | 3.500 | 1.500 | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| edges | reserved | reverse | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| scattered | open | forward | 3.000 | 2.500 | 3.500 | 3.000 | 3.000 | 6.500 | 6.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| scattered | open | reverse | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 6.000 | 6.500 | 3.500 | 4.000 | 2.500 | 0.500 |  |
| scattered | reserved | forward | 2.500 | 3.000 | 4.000 | 3.000 | 3.000 | 6.000 | 6.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| scattered | reserved | reverse | 2.500 | 3.000 | 3.000 | 2.500 | 3.000 | 6.000 | 7.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| burst | open | forward | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.000 |  |
| burst | open | reverse | 1.500 | 1.000 | 2.000 | 1.000 | 1.000 | 3.500 | 3.500 | 1.500 | 2.000 | 1.000 | 0.500 | yes |
| burst | reserved | forward | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 3.500 | 3.000 | 1.500 | 2.000 | 1.000 | 0.500 | yes |
| burst | reserved | reverse | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 0.000 |  |
| invalid | open | forward | 0.500 | 1.000 | 1.000 | 0.000 | 0.500 | 2.000 | 2.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| invalid | open | reverse | 1.000 | 1.000 | 0.500 | 0.500 | 0.500 | 1.500 | 2.000 | 1.000 | 0.000 | 0.000 | 0.500 | yes |
| invalid | reserved | forward | 0.500 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| invalid | reserved | reverse | 1.000 | 0.000 | 0.500 | 1.000 | 0.000 | 2.000 | 1.500 | 0.000 | 1.000 | 0.000 | 0.000 | yes |
| pulse | open | forward | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| pulse | open | reverse | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| pulse | reserved | forward | 1.000 | 1.000 | 2.000 | 1.000 | 2.000 | 3.000 | 3.000 | 1.500 | 1.000 | 1.500 | 0.500 | yes |
| pulse | reserved | reverse | 1.500 | 1.500 | 1.500 | 2.000 | 1.000 | 3.000 | 3.000 | 2.000 | 1.000 | 2.000 | 1.000 |  |
| sparse | open | forward | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 5.000 | 4.000 | 3.000 | 3.500 | 3.500 | 1.000 |  |
| sparse | open | reverse | 2.000 | 2.500 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.500 | 2.500 | 1.000 |  |
| sparse | reserved | forward | 2.500 | 3.000 | 3.000 | 3.000 | 2.500 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| sparse | reserved | reverse | 2.500 | 2.000 | 2.500 | 2.500 | 2.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 1.000 |  |
| above | open | forward | 1.000 | 0.500 | 1.000 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| above | open | reverse | 0.000 | 0.500 | 0.500 | 0.000 | 0.000 | 2.000 | 2.000 | 0.500 | 1.000 | 0.500 | 0.500 | yes |
| above | reserved | forward | 1.000 | 0.500 | 1.000 | 0.000 | 1.000 | 2.000 | 1.500 | 1.000 | 0.500 | 0.000 | 1.000 | yes |
| above | reserved | reverse | 1.000 | 0.500 | 0.000 | 0.500 | 0.500 | 1.500 | 2.000 | 0.500 | 0.000 | 0.000 | 0.500 | yes |
| intervals | open | forward | 1.000 | 2.000 | 1.500 | 1.500 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 1.000 | 1.000 | yes |
| intervals | open | reverse | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| intervals | reserved | forward | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| intervals | reserved | reverse | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| short | open | forward | 2.000 | 2.000 | 2.000 | 1.500 | 2.500 | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 0.500 |  |
| short | open | reverse | 2.000 | 3.000 | 2.500 | 2.500 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 0.500 |  |
| short | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| short | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.500 | 2.500 | 3.000 | 2.000 | 0.500 |  |
| irregular | open | forward | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 2.500 | 0.500 |  |
| irregular | open | reverse | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| irregular | reserved | forward | 2.500 | 3.000 | 3.500 | 3.500 | 3.000 | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 1.000 |  |
| irregular | reserved | reverse | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| islands | open | forward | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 | yes |
| islands | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| islands | reserved | forward | 2.000 | 1.000 | 2.000 | 2.000 | 1.000 | 3.000 | 3.000 | 1.000 | 2.000 | 1.000 | 0.000 | yes |
| islands | reserved | reverse | 2.000 | 2.000 | 1.500 | 1.000 | 1.500 | 3.000 | 3.000 | 1.500 | 1.500 | 1.500 | 1.000 | yes |
| switch | open | forward | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | open | reverse | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| switch | reserved | forward | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 1.500 | 1.000 | yes |
| switch | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 3.000 | 2.500 | 2.500 | 2.000 | 2.000 | 1.000 |  |
| bands | open | forward | 1.000 | 2.000 | 2.000 | 1.500 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| bands | open | reverse | 2.000 | 1.000 | 2.000 | 1.500 | 2.000 | 5.000 | 5.000 | 2.500 | 2.000 | 2.000 | 0.500 |  |
| bands | reserved | forward | 1.500 | 1.500 | 2.000 | 1.500 | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| bands | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 3.500 | 3.000 | 2.500 | 2.000 | 1.500 | 0.500 |  |
| drift | open | forward | 2.500 | 2.500 | 3.000 | 2.000 | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| drift | open | reverse | 3.000 | 2.000 | 3.000 | 3.000 | 2.500 | 5.000 | 5.500 | 4.000 | 3.000 | 2.500 | 0.000 |  |
| drift | reserved | forward | 2.500 | 2.000 | 2.000 | 2.500 | 2.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| drift | reserved | reverse | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 2.500 | 1.000 |  |
| mixedHigh | open | forward | 0.000 | 0.500 | 0.000 | 0.500 | 1.000 | 2.000 | 2.000 | 3.000 | 0.500 | 0.000 | 1.000 | yes |
| mixedHigh | open | reverse | 0.500 | 0.500 | 1.000 | 0.000 | 0.000 | 2.000 | 2.000 | 3.000 | 1.000 | 0.500 | 0.500 | yes |
| mixedHigh | reserved | forward | 0.500 | 0.000 | 0.000 | 0.000 | 0.500 | 1.500 | 1.000 | 3.000 | 1.000 | 0.500 | 0.500 | yes |
| mixedHigh | reserved | reverse | 0.000 | 1.000 | 0.500 | 0.500 | 0.500 | 2.000 | 2.000 | 4.000 | 1.000 | 0.000 | 0.500 | yes |
| rotate | open | forward | 0.000 | 0.000 | 0.000 | 0.500 | 0.000 | 2.000 | 1.000 | 3.000 | 1.000 | 0.000 | 0.500 | yes |
| rotate | open | reverse | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | 2.000 | 2.000 | 3.000 | 0.000 | 0.000 | 1.000 | yes |
| rotate | reserved | forward | 0.500 | 0.500 | 0.500 | 0.000 | 0.000 | 2.000 | 2.000 | 3.000 | 0.500 | 0.500 | 0.500 | yes |
| rotate | reserved | reverse | 0.500 | 0.500 | 0.000 | 0.500 | 0.500 | 2.000 | 2.000 | 3.500 | 0.500 | 1.000 | 0.500 | yes |
| gaps | open | forward | 1.000 | 4.000 | 0.000 | 1.000 | 0.000 | 2.000 | 2.000 | 4.500 | 4.000 | 0.500 | 0.500 | yes |
| gaps | open | reverse | 0.000 | 4.000 | 0.000 | 0.500 | 0.500 | 2.000 | 2.000 | 5.000 | 4.000 | 0.000 | 0.500 | yes |
| gaps | reserved | forward | 0.500 | 4.000 | 0.500 | 1.000 | 0.500 | 2.000 | 2.000 | 4.000 | 3.500 | 1.000 | 0.500 | yes |
| gaps | reserved | reverse | 0.500 | 4.000 | 0.000 | 0.000 | 1.000 | 2.000 | 1.500 | 5.000 | 4.000 | 0.500 | 0.500 | yes |
| couple | open | forward | 0.500 | 3.500 | 0.000 | 0.500 | 1.000 | 2.000 | 2.000 | 4.500 | 4.000 | 0.500 | 0.500 | yes |
| couple | open | reverse | 0.000 | 3.500 | 0.000 | 0.500 | 1.000 | 2.000 | 2.000 | 5.000 | 4.000 | 1.000 | 0.500 | yes |
| couple | reserved | forward | 0.500 | 3.000 | 0.500 | 1.000 | 0.000 | 2.000 | 2.000 | 4.000 | 4.000 | 0.000 | 0.500 | yes |
| couple | reserved | reverse | 0.500 | 3.500 | 1.000 | 1.000 | 0.500 | 2.000 | 1.500 | 4.000 | 4.000 | 0.000 | 0.500 | yes |
| dense | open | forward | 1.000 | 4.000 | 2.000 | 1.000 | 1.500 | 3.000 | 2.000 | 4.500 | 4.000 | 1.000 | 0.500 | yes |
| dense | open | reverse | 1.000 | 3.500 | 1.500 | 1.000 | 1.500 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.500 |  |
| dense | reserved | forward | 1.000 | 3.500 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.000 | yes |
| dense | reserved | reverse | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.000 |  |
| steps | open | forward | 1.000 | 4.500 | 1.000 | 1.000 | 1.000 | 1.500 | 2.000 | 5.000 | 4.000 | 1.000 | 0.000 | yes |
| steps | open | reverse | 0.500 | 4.000 | 0.500 | 0.500 | 1.000 | 2.000 | 2.000 | 4.500 | 4.000 | 0.500 | 0.500 | yes |
| steps | reserved | forward | 0.500 | 4.000 | 0.500 | 0.000 | 0.500 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.500 | yes |
| steps | reserved | reverse | 1.000 | 4.000 | 1.000 | 0.500 | 0.000 | 2.000 | 1.500 | 4.000 | 4.000 | 0.000 | 0.500 | yes |
| patches | open | forward | 0.500 | 3.500 | 1.000 | 0.000 | 1.000 | 2.000 | 2.000 | 4.500 | 3.500 | 1.000 | 0.500 | yes |
| patches | open | reverse | 1.000 | 3.000 | 0.500 | 1.000 | 0.500 | 2.000 | 2.000 | 5.000 | 3.500 | 0.000 | 0.500 | yes |
| patches | reserved | forward | 0.500 | 4.000 | 1.000 | 0.500 | 1.000 | 2.000 | 1.500 | 4.000 | 3.500 | 1.000 | 0.000 | yes |
| patches | reserved | reverse | 1.000 | 3.500 | 0.500 | 0.000 | 0.500 | 2.000 | 2.000 | 4.000 | 4.000 | 0.000 | 1.000 | yes |
| salt | open | forward | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 4.500 | 4.000 | 4.000 | 1.000 |  |
| salt | open | reverse | 6.000 | 7.500 | 6.500 | 7.500 | 6.000 | 3.000 | 4.000 | 11.000 | 10.000 | 8.500 | 2.500 |  |
| salt | reserved | forward | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| salt | reserved | reverse | 5.500 | 5.500 | 7.500 | 6.500 | 6.000 | 4.500 | 4.000 | 9.000 | 8.500 | 6.500 | 1.000 |  |

### i32 on WebKit 27.2

| Input | Layout | Order | Slop | Prior | C resume | Slop B | Slop | C | Zig | C recent | C lanes | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 1.500 | 1.500 | 2.000 | 1.000 |  |
| valid | open | reverse | 2.500 | 2.500 | 2.000 | 2.500 | 3.000 | 3.000 | 4.000 | 1.500 | 1.500 | 2.000 | 1.000 |  |
| valid | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| valid | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.500 | 4.000 | 3.000 | 0.000 |  |
| edges | open | forward | 2.500 | 2.000 | 2.000 | 3.000 | 2.500 | 3.000 | 4.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| edges | open | reverse | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| edges | reserved | forward | 3.500 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| edges | reserved | reverse | 3.000 | 3.500 | 4.000 | 3.500 | 3.000 | 5.000 | 5.000 | 3.000 | 4.000 | 3.500 | 0.500 |  |
| scattered | open | forward | 3.000 | 4.000 | 3.000 | 3.500 | 4.000 | 6.000 | 7.500 | 3.000 | 3.000 | 4.000 | 0.500 |  |
| scattered | open | reverse | 3.500 | 3.500 | 3.000 | 4.000 | 3.000 | 7.000 | 7.000 | 3.000 | 3.000 | 3.500 | 0.500 |  |
| scattered | reserved | forward | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 8.000 | 7.500 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| scattered | reserved | reverse | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 8.000 | 7.000 | 5.000 | 4.500 | 4.000 | 0.000 |  |
| burst | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 4.000 | 1.500 | 1.000 | 2.000 | 0.500 |  |
| burst | open | reverse | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.500 | 3.000 | 1.000 | 1.500 | 2.000 | 0.000 |  |
| burst | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 3.000 | 2.500 | 3.500 | 3.000 | 3.000 | 4.500 | 5.000 | 3.500 | 4.000 | 3.000 | 0.000 |  |
| invalid | open | forward | 1.000 | 1.000 | 0.500 | 1.000 | 0.500 | 2.000 | 2.000 | 0.000 | 0.000 | 1.000 | 0.500 | yes |
| invalid | open | reverse | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 2.000 | 2.500 | 1.000 | 0.500 | 1.000 | 0.000 | yes |
| invalid | reserved | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| invalid | reserved | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.500 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| pulse | open | forward | 3.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 3.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| pulse | open | reverse | 3.000 | 2.000 | 1.000 | 2.500 | 3.000 | 3.500 | 3.500 | 1.500 | 1.000 | 2.500 | 0.500 |  |
| pulse | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 4.500 | 3.000 | 4.000 | 3.000 | 0.000 |  |
| pulse | reserved | reverse | 3.000 | 3.000 | 3.500 | 3.000 | 4.000 | 6.000 | 6.000 | 4.000 | 4.000 | 4.000 | 0.000 |  |
| sparse | open | forward | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| sparse | open | reverse | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| sparse | reserved | forward | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 6.000 | 5.500 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| sparse | reserved | reverse | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 6.000 | 6.000 | 5.500 | 5.000 | 4.000 | 1.000 |  |
| above | open | forward | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 2.000 | 2.000 | 0.500 | 0.500 | 1.000 | 0.500 | yes |
| above | open | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.500 | 2.500 | 1.000 | 0.000 | 1.000 | 0.000 | yes |
| above | reserved | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| above | reserved | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| intervals | open | forward | 3.000 | 2.000 | 1.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| intervals | open | reverse | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| intervals | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| intervals | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.500 | 4.000 | 4.000 | 3.500 | 3.000 | 1.000 |  |
| short | open | forward | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.500 | 0.500 |  |
| short | open | reverse | 3.500 | 4.000 | 2.500 | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 0.000 |  |
| short | reserved | forward | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 0.000 |  |
| short | reserved | reverse | 3.500 | 3.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 0.000 |  |
| irregular | open | forward | 3.500 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 3.500 | 4.000 | 0.500 |  |
| irregular | open | reverse | 3.500 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 4.000 | 0.500 |  |
| irregular | reserved | forward | 4.500 | 4.500 | 4.500 | 4.000 | 4.000 | 4.000 | 4.500 | 5.000 | 4.500 | 4.000 | 0.500 |  |
| irregular | reserved | reverse | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.500 | 5.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| islands | open | forward | 2.500 | 2.000 | 1.500 | 2.500 | 3.000 | 4.000 | 3.000 | 1.500 | 2.000 | 2.500 | 0.500 |  |
| islands | open | reverse | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 1.500 | 2.000 | 3.000 | 0.000 |  |
| islands | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.500 | 4.000 | 3.500 | 0.500 |  |
| islands | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 1.000 |  |
| switch | open | forward | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| switch | open | reverse | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| switch | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| switch | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| bands | open | forward | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| bands | open | reverse | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| bands | reserved | forward | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| bands | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 6.000 | 6.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| drift | open | forward | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 5.000 | 5.000 | 2.500 | 2.000 | 3.000 | 0.000 |  |
| drift | open | reverse | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 5.000 | 5.000 | 2.000 | 2.500 | 3.000 | 0.500 |  |
| drift | reserved | forward | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 6.000 | 6.000 | 4.000 | 4.000 | 4.000 | 0.000 |  |
| drift | reserved | reverse | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 7.000 | 7.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| mixedHigh | open | forward | 0.500 | 0.500 | 0.500 | 0.500 | 0.000 | 2.500 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | yes |
| mixedHigh | open | reverse | 0.000 | 1.000 | 0.000 | 1.000 | 0.500 | 2.000 | 2.000 | 3.000 | 0.000 | 1.000 | 1.000 | yes |
| mixedHigh | reserved | forward | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 | 2.000 | 3.000 | 5.000 | 1.000 | 0.500 | 0.500 | yes |
| mixedHigh | reserved | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 3.000 | 5.000 | 1.000 | 0.000 | 1.000 | yes |
| rotate | open | forward | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 2.000 | 2.500 | 3.000 | 1.000 | 1.000 | 0.000 | yes |
| rotate | open | reverse | 0.500 | 0.500 | 0.500 | 0.500 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 0.500 | 0.500 | yes |
| rotate | reserved | forward | 0.500 | 1.000 | 1.000 | 0.500 | 0.000 | 2.000 | 3.000 | 5.000 | 1.000 | 0.000 | 0.000 | yes |
| rotate | reserved | reverse | 0.500 | 0.000 | 1.000 | 0.000 | 0.500 | 2.000 | 3.000 | 5.500 | 1.000 | 0.500 | 0.500 | yes |
| gaps | open | forward | 1.000 | 4.000 | 0.500 | 1.000 | 1.000 | 2.000 | 3.000 | 4.000 | 3.500 | 1.000 | 0.000 | yes |
| gaps | open | reverse | 1.000 | 4.000 | 0.500 | 0.000 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | yes |
| gaps | reserved | forward | 1.000 | 3.500 | 0.500 | 0.500 | 1.000 | 2.500 | 3.000 | 5.000 | 4.500 | 1.000 | 0.500 | yes |
| gaps | reserved | reverse | 1.000 | 4.000 | 1.000 | 1.000 | 1.000 | 3.000 | 3.000 | 5.000 | 5.000 | 1.000 | 0.000 | yes |
| couple | open | forward | 1.000 | 3.500 | 1.000 | 0.500 | 1.000 | 3.000 | 2.500 | 4.000 | 3.000 | 1.000 | 0.500 | yes |
| couple | open | reverse | 0.500 | 3.500 | 0.000 | 1.000 | 0.500 | 2.000 | 2.000 | 4.000 | 3.000 | 0.000 | 0.500 | yes |
| couple | reserved | forward | 1.000 | 4.000 | 1.000 | 1.000 | 1.000 | 2.000 | 3.000 | 5.000 | 4.000 | 1.000 | 0.000 | yes |
| couple | reserved | reverse | 0.000 | 4.000 | 1.000 | 0.500 | 1.000 | 2.000 | 3.000 | 5.000 | 5.000 | 1.000 | 0.500 | yes |
| dense | open | forward | 1.000 | 4.000 | 1.000 | 1.500 | 1.500 | 2.500 | 3.000 | 4.000 | 3.500 | 1.500 | 0.500 |  |
| dense | open | reverse | 2.000 | 4.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 1.500 | 0.500 |  |
| dense | reserved | forward | 2.000 | 4.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 5.000 | 4.500 | 2.000 | 0.500 |  |
| dense | reserved | reverse | 2.000 | 4.000 | 2.000 | 1.500 | 2.000 | 3.000 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 |  |
| steps | open | forward | 1.000 | 4.000 | 0.500 | 1.000 | 1.000 | 2.000 | 2.000 | 4.000 | 3.500 | 1.000 | 0.000 | yes |
| steps | open | reverse | 1.000 | 3.500 | 0.500 | 1.000 | 1.000 | 2.500 | 2.500 | 4.000 | 3.500 | 1.000 | 0.000 | yes |
| steps | reserved | forward | 1.000 | 4.000 | 1.000 | 1.000 | 1.000 | 2.000 | 3.000 | 5.000 | 4.000 | 1.000 | 0.000 | yes |
| steps | reserved | reverse | 1.000 | 4.000 | 1.000 | 1.000 | 0.500 | 2.500 | 3.000 | 5.000 | 4.000 | 1.000 | 0.500 | yes |
| patches | open | forward | 0.500 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 2.000 | 4.000 | 3.000 | 1.000 | 0.500 | yes |
| patches | open | reverse | 0.500 | 4.000 | 0.500 | 1.000 | 1.000 | 2.000 | 2.000 | 4.000 | 3.000 | 1.000 | 0.500 | yes |
| patches | reserved | forward | 0.000 | 3.500 | 0.500 | 1.000 | 0.500 | 2.000 | 3.000 | 4.500 | 4.000 | 1.000 | 1.000 | yes |
| patches | reserved | reverse | 1.000 | 3.500 | 1.000 | 1.000 | 1.000 | 2.000 | 3.000 | 5.000 | 4.000 | 1.000 | 0.000 | yes |
| salt | open | forward | 3.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 2.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| salt | open | reverse | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.500 | 4.000 | 3.500 | 3.000 | 0.500 |  |
| salt | reserved | forward | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 2.000 | 3.000 | 5.000 | 5.000 | 3.000 | 0.500 |  |
| salt | reserved | reverse | 3.500 | 4.000 | 4.000 | 3.500 | 3.000 | 2.500 | 3.000 | 5.000 | 5.000 | 3.000 | 0.000 |  |

### i64 on Node v26.14.0

| Input | Layout | Order | Slop | Prior | C resume | Slop B | Slop | C | Zig | C recent | C lanes | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.753 | 1.763 | 2.116 | 1.775 | 1.678 | 2.512 | 2.466 | 1.965 | 2.060 | 1.643 | 0.034 |  |
| valid | open | reverse | 1.682 | 1.776 | 1.968 | 1.704 | 1.748 | 2.514 | 2.470 | 2.030 | 1.941 | 1.771 | 0.023 |  |
| valid | reserved | forward | 1.528 | 1.571 | 1.862 | 1.628 | 1.947 | 2.488 | 2.421 | 1.983 | 2.030 | 1.665 | 0.282 |  |
| valid | reserved | reverse | 1.600 | 1.588 | 1.841 | 1.564 | 1.589 | 2.364 | 2.345 | 1.876 | 1.872 | 1.566 | 0.036 |  |
| edges | open | forward | 1.972 | 1.999 | 2.393 | 1.968 | 1.921 | 2.605 | 2.479 | 2.266 | 2.298 | 1.951 | 0.030 |  |
| edges | open | reverse | 1.933 | 1.917 | 2.228 | 1.925 | 1.905 | 2.546 | 2.379 | 2.203 | 2.258 | 1.927 | 0.022 |  |
| edges | reserved | forward | 1.812 | 1.835 | 2.180 | 1.812 | 1.934 | 2.708 | 2.539 | 2.440 | 2.347 | 2.025 | 0.091 |  |
| edges | reserved | reverse | 1.871 | 1.847 | 2.182 | 1.900 | 1.825 | 2.483 | 2.347 | 2.188 | 2.192 | 1.815 | 0.029 |  |
| scattered | open | forward | 2.768 | 2.743 | 3.217 | 2.746 | 2.641 | 5.865 | 5.961 | 3.097 | 3.140 | 2.669 | 0.028 |  |
| scattered | open | reverse | 2.673 | 2.605 | 3.098 | 2.672 | 2.538 | 5.649 | 5.627 | 2.953 | 3.008 | 2.517 | 0.021 |  |
| scattered | reserved | forward | 2.505 | 2.522 | 2.934 | 2.573 | 2.635 | 5.803 | 5.712 | 3.058 | 3.064 | 2.698 | 0.069 |  |
| scattered | reserved | reverse | 2.643 | 2.623 | 3.029 | 2.677 | 2.506 | 5.622 | 5.640 | 2.989 | 2.971 | 2.504 | 0.034 |  |
| burst | open | forward | 1.669 | 1.693 | 2.049 | 1.683 | 1.667 | 2.492 | 2.499 | 2.014 | 2.005 | 1.672 | 0.014 |  |
| burst | open | reverse | 1.851 | 1.794 | 2.107 | 1.747 | 1.536 | 2.324 | 2.295 | 1.894 | 1.855 | 1.545 | 0.104 |  |
| burst | reserved | forward | 1.554 | 1.549 | 1.866 | 1.560 | 1.601 | 2.348 | 2.351 | 1.900 | 1.859 | 1.567 | 0.035 |  |
| burst | reserved | reverse | 1.532 | 1.549 | 1.854 | 1.537 | 1.599 | 2.405 | 2.345 | 1.920 | 1.909 | 1.595 | 0.005 |  |
| invalid | open | forward | 1.265 | 1.193 | 1.360 | 1.186 | 1.129 | 1.602 | 1.474 | 1.080 | 1.076 | 1.047 | 0.082 |  |
| invalid | open | reverse | 1.243 | 1.279 | 1.357 | 1.323 | 1.147 | 1.509 | 1.436 | 1.083 | 1.114 | 1.107 | 0.080 |  |
| invalid | reserved | forward | 1.113 | 1.104 | 1.134 | 1.085 | 1.124 | 1.570 | 1.428 | 1.108 | 1.093 | 1.102 | 0.028 |  |
| invalid | reserved | reverse | 1.088 | 1.046 | 1.145 | 1.058 | 1.090 | 1.494 | 1.421 | 1.061 | 1.058 | 1.050 | 0.039 |  |
| pulse | open | forward | 1.713 | 1.728 | 2.076 | 1.720 | 1.763 | 2.545 | 2.492 | 2.041 | 2.076 | 1.707 | 0.056 |  |
| pulse | open | reverse | 1.857 | 1.897 | 2.142 | 1.838 | 1.561 | 2.399 | 2.353 | 1.897 | 1.880 | 1.601 | 0.040 |  |
| pulse | reserved | forward | 1.549 | 1.575 | 1.870 | 1.556 | 1.576 | 2.364 | 2.344 | 1.866 | 1.910 | 1.580 | 0.007 |  |
| pulse | reserved | reverse | 1.841 | 1.589 | 1.880 | 1.590 | 1.575 | 2.357 | 2.319 | 1.912 | 1.885 | 1.560 | 0.251 |  |
| sparse | open | forward | 2.717 | 2.698 | 3.251 | 2.735 | 2.769 | 3.347 | 3.447 | 3.193 | 3.209 | 2.854 | 0.085 |  |
| sparse | open | reverse | 2.783 | 2.764 | 3.220 | 2.736 | 2.545 | 3.128 | 3.158 | 3.033 | 3.005 | 2.493 | 0.052 |  |
| sparse | reserved | forward | 2.483 | 2.536 | 2.929 | 2.490 | 2.520 | 3.131 | 3.096 | 3.040 | 3.032 | 2.548 | 0.029 |  |
| sparse | reserved | reverse | 2.678 | 2.477 | 2.951 | 2.501 | 2.491 | 3.100 | 3.109 | 2.987 | 3.029 | 2.478 | 0.176 |  |
| above | open | forward | 1.217 | 1.239 | 1.211 | 1.306 | 1.071 | 1.614 | 1.442 | 1.176 | 1.119 | 1.080 | 0.089 |  |
| above | open | reverse | 1.406 | 1.485 | 1.491 | 1.457 | 1.138 | 1.527 | 1.444 | 1.108 | 1.113 | 1.099 | 0.051 |  |
| above | reserved | forward | 1.064 | 1.077 | 1.055 | 1.129 | 1.056 | 1.487 | 1.393 | 1.086 | 1.171 | 1.107 | 0.065 |  |
| above | reserved | reverse | 1.035 | 1.076 | 1.064 | 1.106 | 1.107 | 1.485 | 1.395 | 1.100 | 1.055 | 1.047 | 0.070 |  |
| intervals | open | forward | 1.919 | 1.903 | 2.058 | 1.926 | 1.852 | 2.371 | 2.290 | 1.960 | 2.017 | 1.865 | 0.013 |  |
| intervals | open | reverse | 1.969 | 2.000 | 2.126 | 1.937 | 1.768 | 2.290 | 2.161 | 1.902 | 1.945 | 1.791 | 0.032 |  |
| intervals | reserved | forward | 1.746 | 1.745 | 1.866 | 1.740 | 1.784 | 2.318 | 2.160 | 1.891 | 1.999 | 1.803 | 0.019 |  |
| intervals | reserved | reverse | 1.742 | 1.736 | 1.905 | 1.741 | 1.766 | 2.243 | 2.153 | 1.888 | 1.952 | 1.758 | 0.008 |  |
| short | open | forward | 2.259 | 2.230 | 2.524 | 2.231 | 2.133 | 2.524 | 2.359 | 2.355 | 2.485 | 2.155 | 0.028 |  |
| short | open | reverse | 2.256 | 2.285 | 2.514 | 2.262 | 2.045 | 2.391 | 2.287 | 2.319 | 2.334 | 2.059 | 0.014 |  |
| short | reserved | forward | 1.979 | 1.959 | 2.249 | 2.057 | 2.033 | 2.382 | 2.364 | 2.295 | 2.329 | 2.020 | 0.079 |  |
| short | reserved | reverse | 2.032 | 2.071 | 2.269 | 2.043 | 1.995 | 2.321 | 2.234 | 2.249 | 2.313 | 2.007 | 0.012 |  |
| irregular | open | forward | 3.182 | 3.125 | 3.412 | 3.191 | 3.080 | 3.210 | 3.113 | 3.322 | 3.362 | 3.069 | 0.011 |  |
| irregular | open | reverse | 3.103 | 3.168 | 3.480 | 3.173 | 2.883 | 3.002 | 2.931 | 3.120 | 3.186 | 2.888 | 0.070 |  |
| irregular | reserved | forward | 2.895 | 2.877 | 3.136 | 2.886 | 2.901 | 3.015 | 2.979 | 3.184 | 3.154 | 2.943 | 0.042 |  |
| irregular | reserved | reverse | 2.849 | 2.887 | 3.092 | 2.912 | 2.905 | 3.031 | 2.945 | 3.134 | 3.139 | 2.908 | 0.063 |  |
| islands | open | forward | 1.826 | 1.801 | 2.198 | 1.844 | 1.730 | 2.475 | 2.427 | 2.052 | 2.050 | 1.671 | 0.059 |  |
| islands | open | reverse | 1.896 | 1.797 | 2.163 | 1.913 | 1.600 | 2.358 | 2.349 | 1.923 | 1.926 | 1.641 | 0.041 |  |
| islands | reserved | forward | 1.619 | 1.609 | 1.941 | 1.615 | 1.661 | 2.411 | 2.327 | 1.935 | 1.956 | 1.651 | 0.010 |  |
| islands | reserved | reverse | 1.703 | 1.611 | 1.935 | 1.604 | 1.613 | 2.369 | 2.376 | 1.933 | 1.948 | 1.587 | 0.099 |  |
| switch | open | forward | 2.018 | 2.039 | 2.234 | 2.063 | 2.090 | 2.658 | 2.514 | 2.225 | 2.266 | 2.140 | 0.050 |  |
| switch | open | reverse | 2.105 | 2.045 | 2.216 | 2.171 | 1.788 | 2.333 | 2.239 | 1.970 | 1.990 | 1.817 | 0.065 |  |
| switch | reserved | forward | 1.792 | 1.784 | 1.980 | 1.821 | 1.886 | 2.381 | 2.270 | 1.982 | 1.978 | 1.808 | 0.078 |  |
| switch | reserved | reverse | 1.864 | 1.915 | 2.079 | 1.886 | 1.824 | 2.347 | 2.247 | 1.968 | 2.024 | 1.845 | 0.022 |  |
| bands | open | forward | 2.028 | 2.124 | 2.468 | 2.079 | 2.035 | 3.243 | 3.228 | 2.496 | 2.508 | 2.039 | 0.051 |  |
| bands | open | reverse | 2.092 | 2.080 | 2.799 | 2.159 | 1.820 | 3.000 | 2.969 | 2.270 | 2.273 | 1.889 | 0.069 |  |
| bands | reserved | forward | 1.778 | 1.866 | 2.231 | 1.882 | 1.796 | 2.935 | 2.920 | 2.214 | 2.216 | 1.806 | 0.104 |  |
| bands | reserved | reverse | 1.829 | 1.818 | 2.275 | 1.835 | 1.823 | 2.930 | 2.924 | 2.250 | 2.272 | 1.823 | 0.006 |  |
| drift | open | forward | 2.528 | 2.654 | 2.974 | 2.556 | 2.482 | 4.312 | 4.311 | 2.926 | 2.925 | 2.477 | 0.027 |  |
| drift | open | reverse | 2.678 | 2.644 | 3.019 | 2.592 | 2.254 | 3.971 | 3.954 | 2.677 | 2.698 | 2.234 | 0.086 |  |
| drift | reserved | forward | 2.274 | 2.271 | 2.759 | 2.293 | 2.216 | 3.938 | 3.911 | 2.694 | 2.687 | 2.246 | 0.031 |  |
| drift | reserved | reverse | 2.237 | 2.215 | 2.680 | 2.199 | 2.261 | 3.988 | 3.985 | 2.694 | 2.737 | 2.259 | 0.038 |  |
| mixedHigh | open | forward | 1.325 | 1.389 | 2.082 | 1.393 | 1.284 | 1.733 | 1.666 | 3.282 | 1.436 | 1.271 | 0.068 |  |
| mixedHigh | open | reverse | 1.329 | 1.289 | 1.956 | 1.186 | 1.223 | 1.763 | 1.622 | 3.046 | 1.518 | 1.294 | 0.143 |  |
| mixedHigh | reserved | forward | 1.068 | 1.200 | 1.910 | 1.139 | 1.061 | 1.474 | 1.368 | 2.953 | 1.191 | 1.063 | 0.072 |  |
| mixedHigh | reserved | reverse | 1.094 | 1.120 | 1.858 | 1.084 | 1.082 | 1.476 | 1.426 | 2.989 | 1.225 | 1.076 | 0.010 |  |
| rotate | open | forward | 1.380 | 1.377 | 2.188 | 1.389 | 1.254 | 1.671 | 1.491 | 3.104 | 1.362 | 1.180 | 0.074 |  |
| rotate | open | reverse | 1.224 | 1.187 | 1.948 | 1.184 | 1.089 | 1.492 | 1.395 | 2.942 | 1.199 | 1.086 | 0.041 |  |
| rotate | reserved | forward | 1.054 | 1.180 | 1.855 | 1.119 | 1.113 | 1.512 | 1.376 | 2.951 | 1.205 | 1.061 | 0.065 |  |
| rotate | reserved | reverse | 1.221 | 1.125 | 1.880 | 1.111 | 1.109 | 1.531 | 1.367 | 2.936 | 1.224 | 1.048 | 0.110 |  |
| gaps | open | forward | 1.339 | 3.690 | 2.241 | 1.354 | 1.155 | 1.583 | 1.491 | 3.884 | 3.623 | 1.252 | 0.097 |  |
| gaps | open | reverse | 1.687 | 3.975 | 2.566 | 1.512 | 1.094 | 1.527 | 1.432 | 3.679 | 3.389 | 1.096 | 0.175 |  |
| gaps | reserved | forward | 1.117 | 3.430 | 2.089 | 1.205 | 1.109 | 1.507 | 1.432 | 3.667 | 3.411 | 1.099 | 0.088 |  |
| gaps | reserved | reverse | 1.101 | 3.373 | 2.012 | 1.100 | 1.132 | 1.545 | 1.434 | 3.711 | 3.418 | 1.133 | 0.001 |  |
| couple | open | forward | 1.552 | 3.782 | 2.269 | 1.367 | 1.094 | 1.565 | 1.432 | 3.858 | 3.553 | 1.109 | 0.185 |  |
| couple | open | reverse | 1.704 | 3.818 | 2.355 | 1.431 | 1.189 | 1.585 | 1.523 | 3.722 | 3.522 | 1.176 | 0.273 |  |
| couple | reserved | forward | 1.069 | 3.418 | 1.906 | 1.080 | 1.139 | 1.572 | 1.517 | 3.666 | 3.430 | 1.104 | 0.034 |  |
| couple | reserved | reverse | 1.162 | 3.421 | 2.008 | 1.106 | 1.106 | 1.505 | 1.427 | 3.690 | 3.387 | 1.126 | 0.056 |  |
| dense | open | forward | 1.539 | 3.753 | 2.613 | 1.620 | 1.535 | 1.634 | 1.587 | 3.801 | 3.723 | 1.551 | 0.081 |  |
| dense | open | reverse | 1.726 | 3.820 | 2.535 | 1.574 | 1.396 | 1.511 | 1.467 | 3.469 | 3.478 | 1.409 | 0.152 |  |
| dense | reserved | forward | 1.409 | 3.449 | 2.364 | 1.381 | 1.417 | 1.587 | 1.428 | 3.525 | 3.481 | 1.422 | 0.028 |  |
| dense | reserved | reverse | 1.375 | 3.416 | 2.322 | 1.416 | 1.365 | 1.524 | 1.396 | 3.485 | 3.441 | 1.390 | 0.041 |  |
| steps | open | forward | 1.402 | 3.662 | 2.205 | 1.363 | 1.289 | 1.742 | 1.655 | 3.997 | 3.703 | 1.262 | 0.039 |  |
| steps | open | reverse | 1.359 | 3.655 | 2.164 | 1.328 | 1.167 | 1.645 | 1.512 | 3.679 | 3.380 | 1.242 | 0.075 |  |
| steps | reserved | forward | 1.158 | 3.334 | 1.984 | 1.161 | 1.275 | 1.670 | 1.540 | 3.696 | 3.469 | 1.207 | 0.068 |  |
| steps | reserved | reverse | 1.235 | 3.339 | 2.044 | 1.232 | 1.179 | 1.595 | 1.509 | 3.655 | 3.364 | 1.147 | 0.032 |  |
| patches | open | forward | 1.453 | 3.500 | 2.146 | 1.358 | 1.218 | 1.649 | 1.551 | 3.905 | 3.402 | 1.237 | 0.095 |  |
| patches | open | reverse | 1.374 | 3.430 | 2.191 | 1.365 | 1.105 | 1.567 | 1.420 | 3.670 | 3.207 | 1.125 | 0.020 |  |
| patches | reserved | forward | 1.095 | 3.158 | 1.954 | 1.107 | 1.138 | 1.605 | 1.453 | 3.718 | 3.231 | 1.076 | 0.062 |  |
| patches | reserved | reverse | 1.192 | 3.222 | 1.992 | 1.124 | 1.110 | 1.554 | 1.436 | 3.693 | 3.243 | 1.103 | 0.067 |  |
| salt | open | forward | 3.004 | 3.754 | 3.455 | 2.929 | 2.871 | 1.850 | 1.780 | 3.866 | 3.784 | 2.934 | 0.075 |  |
| salt | open | reverse | 2.992 | 3.764 | 3.486 | 3.037 | 2.642 | 1.674 | 1.621 | 3.539 | 3.471 | 2.661 | 0.045 |  |
| salt | reserved | forward | 2.687 | 3.430 | 3.203 | 2.681 | 2.774 | 1.771 | 1.722 | 3.629 | 3.603 | 2.722 | 0.051 |  |
| salt | reserved | reverse | 2.730 | 3.512 | 3.223 | 2.709 | 2.672 | 1.675 | 1.610 | 3.533 | 3.470 | 2.647 | 0.025 |  |

### i64 on Chromium 159.0.8154.58

| Input | Layout | Order | Slop | Prior | C resume | Slop B | Slop | C | Zig | C recent | C lanes | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.800 | 1.750 | 2.100 | 1.800 | 1.950 | 2.650 | 2.600 | 2.150 | 2.150 | 1.800 | 0.150 |  |
| valid | open | reverse | 1.800 | 1.650 | 2.000 | 1.800 | 1.600 | 2.400 | 2.400 | 2.050 | 1.900 | 1.650 | 0.050 |  |
| valid | reserved | forward | 1.600 | 1.500 | 1.900 | 1.600 | 1.550 | 2.400 | 2.300 | 2.000 | 1.900 | 1.600 | 0.050 |  |
| valid | reserved | reverse | 1.550 | 1.700 | 2.000 | 1.650 | 1.600 | 2.300 | 2.300 | 2.050 | 1.900 | 1.600 | 0.100 |  |
| edges | open | forward | 2.000 | 2.050 | 2.350 | 1.950 | 1.900 | 2.700 | 2.500 | 2.400 | 2.300 | 1.900 | 0.050 |  |
| edges | open | reverse | 2.100 | 2.050 | 2.450 | 2.300 | 1.850 | 2.550 | 2.300 | 2.350 | 2.250 | 1.900 | 0.200 |  |
| edges | reserved | forward | 1.850 | 1.800 | 2.200 | 1.800 | 1.800 | 2.450 | 2.400 | 2.300 | 2.250 | 1.850 | 0.050 |  |
| edges | reserved | reverse | 1.900 | 1.850 | 2.200 | 1.900 | 1.900 | 2.500 | 2.450 | 2.350 | 2.300 | 1.900 | 0.000 |  |
| scattered | open | forward | 2.700 | 2.650 | 3.200 | 2.700 | 2.850 | 6.100 | 6.150 | 3.400 | 3.400 | 2.750 | 0.100 |  |
| scattered | open | reverse | 3.100 | 3.000 | 3.700 | 3.150 | 2.500 | 5.600 | 5.650 | 3.100 | 3.100 | 2.500 | 0.050 |  |
| scattered | reserved | forward | 2.500 | 2.550 | 3.100 | 2.600 | 2.550 | 5.700 | 5.800 | 3.050 | 3.100 | 2.500 | 0.100 |  |
| scattered | reserved | reverse | 2.600 | 2.500 | 3.100 | 2.600 | 2.600 | 5.750 | 5.700 | 3.100 | 3.050 | 2.650 | 0.050 |  |
| burst | open | forward | 1.700 | 1.750 | 2.100 | 1.750 | 1.700 | 2.600 | 2.450 | 2.100 | 2.000 | 1.700 | 0.050 |  |
| burst | open | reverse | 1.800 | 1.900 | 2.100 | 1.800 | 1.600 | 2.400 | 2.300 | 2.000 | 1.850 | 1.600 | 0.000 |  |
| burst | reserved | forward | 1.550 | 1.550 | 1.900 | 1.550 | 1.550 | 2.300 | 2.300 | 2.000 | 1.900 | 1.700 | 0.150 |  |
| burst | reserved | reverse | 1.550 | 1.500 | 1.850 | 1.500 | 1.650 | 2.400 | 2.350 | 2.000 | 1.900 | 1.550 | 0.100 |  |
| invalid | open | forward | 1.150 | 1.250 | 1.150 | 1.200 | 1.200 | 1.800 | 1.550 | 1.200 | 1.200 | 1.250 | 0.050 |  |
| invalid | open | reverse | 1.350 | 1.300 | 1.350 | 1.200 | 1.150 | 1.600 | 1.450 | 1.200 | 1.300 | 1.100 | 0.150 |  |
| invalid | reserved | forward | 1.000 | 1.050 | 1.100 | 1.100 | 1.050 | 1.550 | 1.400 | 1.000 | 1.150 | 1.050 | 0.100 |  |
| invalid | reserved | reverse | 1.100 | 1.100 | 1.100 | 1.100 | 1.100 | 1.500 | 1.350 | 1.050 | 1.100 | 1.050 | 0.050 |  |
| pulse | open | forward | 1.800 | 1.800 | 2.100 | 1.800 | 1.700 | 2.550 | 2.550 | 2.100 | 2.100 | 1.800 | 0.100 |  |
| pulse | open | reverse | 1.750 | 1.850 | 2.050 | 1.750 | 1.700 | 2.400 | 2.400 | 2.100 | 1.950 | 1.650 | 0.050 |  |
| pulse | reserved | forward | 1.600 | 1.650 | 1.850 | 1.600 | 1.550 | 2.350 | 2.400 | 2.000 | 1.900 | 1.600 | 0.050 |  |
| pulse | reserved | reverse | 1.600 | 1.600 | 1.850 | 1.600 | 1.600 | 2.350 | 2.400 | 2.000 | 1.950 | 1.650 | 0.050 |  |
| sparse | open | forward | 2.750 | 2.800 | 3.450 | 2.700 | 2.700 | 3.400 | 3.450 | 3.400 | 3.350 | 2.700 | 0.050 |  |
| sparse | open | reverse | 2.750 | 2.800 | 3.400 | 2.800 | 2.550 | 3.150 | 3.150 | 3.150 | 3.100 | 2.450 | 0.100 |  |
| sparse | reserved | forward | 2.500 | 2.500 | 3.150 | 2.500 | 2.500 | 3.150 | 3.100 | 3.100 | 3.000 | 2.500 | 0.000 |  |
| sparse | reserved | reverse | 2.500 | 2.500 | 3.100 | 2.500 | 2.600 | 3.200 | 3.100 | 3.100 | 3.100 | 2.500 | 0.100 |  |
| above | open | forward | 1.250 | 1.200 | 1.600 | 1.300 | 1.350 | 1.700 | 1.700 | 1.400 | 1.350 | 1.300 | 0.050 |  |
| above | open | reverse | 1.500 | 1.350 | 1.600 | 1.700 | 1.100 | 1.600 | 1.450 | 1.100 | 1.200 | 1.150 | 0.200 |  |
| above | reserved | forward | 1.050 | 1.100 | 1.100 | 1.050 | 1.050 | 1.500 | 1.400 | 1.100 | 1.200 | 1.100 | 0.050 |  |
| above | reserved | reverse | 1.100 | 1.050 | 1.100 | 1.050 | 1.050 | 1.600 | 1.450 | 1.000 | 1.250 | 1.100 | 0.050 |  |
| intervals | open | forward | 1.850 | 1.850 | 2.150 | 1.900 | 2.000 | 2.500 | 2.400 | 2.250 | 2.200 | 1.950 | 0.050 |  |
| intervals | open | reverse | 2.200 | 2.350 | 2.350 | 1.950 | 1.800 | 2.300 | 2.200 | 2.050 | 2.000 | 1.700 | 0.250 |  |
| intervals | reserved | forward | 1.700 | 1.800 | 1.950 | 1.750 | 1.850 | 2.250 | 2.200 | 2.000 | 2.000 | 1.800 | 0.050 |  |
| intervals | reserved | reverse | 1.700 | 1.750 | 1.950 | 1.700 | 1.750 | 2.300 | 2.100 | 2.000 | 1.950 | 1.750 | 0.000 |  |
| short | open | forward | 2.150 | 2.200 | 2.550 | 2.150 | 2.250 | 2.800 | 2.650 | 2.750 | 2.800 | 2.450 | 0.200 |  |
| short | open | reverse | 2.200 | 2.250 | 2.600 | 2.200 | 2.000 | 2.400 | 2.200 | 2.400 | 2.500 | 2.000 | 0.000 |  |
| short | reserved | forward | 2.100 | 2.100 | 2.400 | 2.150 | 2.100 | 2.600 | 2.350 | 2.800 | 2.500 | 2.300 | 0.200 |  |
| short | reserved | reverse | 2.000 | 2.150 | 2.300 | 1.950 | 2.000 | 2.400 | 2.300 | 2.400 | 2.400 | 2.050 | 0.050 |  |
| irregular | open | forward | 3.150 | 3.250 | 3.550 | 3.150 | 3.200 | 3.400 | 3.300 | 3.600 | 3.550 | 3.250 | 0.050 |  |
| irregular | open | reverse | 3.200 | 3.100 | 3.600 | 3.100 | 2.900 | 3.100 | 3.050 | 3.250 | 3.250 | 2.900 | 0.100 |  |
| irregular | reserved | forward | 2.900 | 2.900 | 3.250 | 2.850 | 2.900 | 3.000 | 3.050 | 3.250 | 3.250 | 2.950 | 0.050 |  |
| irregular | reserved | reverse | 2.850 | 2.950 | 3.300 | 3.000 | 2.900 | 3.000 | 2.950 | 3.200 | 3.200 | 2.900 | 0.150 |  |
| islands | open | forward | 1.900 | 1.850 | 2.200 | 1.750 | 1.750 | 2.500 | 2.400 | 2.150 | 2.100 | 1.750 | 0.150 |  |
| islands | open | reverse | 2.050 | 1.800 | 2.200 | 1.900 | 1.600 | 2.400 | 2.300 | 2.050 | 1.900 | 1.600 | 0.150 |  |
| islands | reserved | forward | 1.600 | 1.600 | 1.950 | 1.650 | 1.600 | 2.350 | 2.300 | 2.100 | 2.050 | 1.700 | 0.100 |  |
| islands | reserved | reverse | 1.700 | 1.600 | 2.050 | 1.700 | 1.800 | 2.500 | 2.550 | 2.250 | 2.150 | 1.750 | 0.050 |  |
| switch | open | forward | 1.950 | 1.900 | 2.150 | 2.000 | 2.050 | 2.600 | 2.450 | 2.300 | 2.200 | 2.000 | 0.050 |  |
| switch | open | reverse | 2.000 | 2.000 | 2.100 | 1.900 | 1.850 | 2.300 | 2.300 | 2.100 | 2.100 | 1.900 | 0.100 |  |
| switch | reserved | forward | 1.750 | 1.850 | 2.050 | 1.900 | 1.900 | 2.350 | 2.300 | 2.100 | 2.100 | 1.800 | 0.150 |  |
| switch | reserved | reverse | 1.800 | 1.800 | 2.100 | 1.800 | 1.750 | 2.300 | 2.300 | 2.150 | 2.050 | 1.800 | 0.050 |  |
| bands | open | forward | 2.000 | 2.050 | 2.450 | 2.050 | 2.050 | 3.300 | 3.250 | 2.550 | 2.300 | 2.050 | 0.050 |  |
| bands | open | reverse | 2.150 | 2.300 | 2.600 | 2.100 | 1.850 | 3.050 | 2.950 | 2.300 | 2.200 | 1.800 | 0.050 |  |
| bands | reserved | forward | 1.750 | 1.850 | 2.200 | 1.750 | 2.000 | 3.100 | 3.100 | 2.350 | 2.400 | 1.950 | 0.050 |  |
| bands | reserved | reverse | 1.850 | 1.900 | 2.300 | 1.800 | 1.900 | 2.950 | 2.950 | 2.300 | 2.300 | 1.850 | 0.050 |  |
| drift | open | forward | 2.600 | 2.550 | 3.050 | 2.500 | 2.500 | 4.400 | 4.550 | 3.000 | 3.150 | 2.500 | 0.100 |  |
| drift | open | reverse | 2.750 | 2.800 | 3.000 | 2.550 | 2.200 | 4.000 | 4.050 | 2.800 | 2.700 | 2.200 | 0.200 |  |
| drift | reserved | forward | 2.200 | 2.200 | 2.700 | 2.300 | 2.450 | 4.300 | 4.350 | 3.000 | 2.900 | 2.400 | 0.100 |  |
| drift | reserved | reverse | 2.250 | 2.250 | 2.700 | 2.200 | 2.300 | 4.000 | 3.900 | 2.700 | 2.800 | 2.250 | 0.050 |  |
| mixedHigh | open | forward | 1.400 | 1.400 | 2.000 | 1.250 | 1.300 | 1.650 | 1.550 | 3.300 | 1.300 | 1.250 | 0.150 |  |
| mixedHigh | open | reverse | 1.400 | 1.400 | 2.000 | 1.500 | 1.100 | 1.550 | 1.500 | 3.050 | 1.350 | 1.150 | 0.100 |  |
| mixedHigh | reserved | forward | 1.150 | 1.250 | 1.800 | 1.100 | 1.200 | 1.700 | 1.600 | 3.100 | 1.300 | 1.200 | 0.050 |  |
| mixedHigh | reserved | reverse | 1.100 | 1.100 | 1.800 | 1.050 | 1.100 | 1.500 | 1.400 | 3.050 | 1.200 | 1.100 | 0.050 |  |
| rotate | open | forward | 1.400 | 1.400 | 1.950 | 1.250 | 1.400 | 1.850 | 1.650 | 3.500 | 1.550 | 1.350 | 0.150 |  |
| rotate | open | reverse | 1.400 | 1.450 | 2.150 | 1.300 | 1.150 | 1.600 | 1.550 | 3.150 | 1.250 | 1.200 | 0.100 |  |
| rotate | reserved | forward | 1.100 | 1.100 | 1.800 | 1.100 | 1.000 | 1.550 | 1.450 | 3.000 | 1.200 | 1.000 | 0.000 |  |
| rotate | reserved | reverse | 1.100 | 1.100 | 1.850 | 1.100 | 1.050 | 1.500 | 1.500 | 3.000 | 1.200 | 1.100 | 0.050 |  |
| gaps | open | forward | 1.300 | 3.650 | 2.050 | 1.450 | 1.200 | 1.700 | 1.600 | 4.000 | 3.700 | 1.250 | 0.150 |  |
| gaps | open | reverse | 1.350 | 4.100 | 2.200 | 1.300 | 1.100 | 1.600 | 1.500 | 3.700 | 3.450 | 1.250 | 0.150 |  |
| gaps | reserved | forward | 1.150 | 3.450 | 1.850 | 1.150 | 1.050 | 1.600 | 1.450 | 3.750 | 3.400 | 1.150 | 0.100 |  |
| gaps | reserved | reverse | 1.200 | 3.300 | 1.850 | 1.150 | 1.100 | 1.600 | 1.550 | 3.700 | 3.400 | 1.100 | 0.050 |  |
| couple | open | forward | 1.200 | 3.550 | 2.050 | 1.250 | 1.450 | 1.800 | 1.700 | 4.150 | 3.800 | 1.450 | 0.050 |  |
| couple | open | reverse | 1.250 | 3.700 | 2.100 | 1.300 | 1.200 | 1.500 | 1.450 | 3.700 | 3.400 | 1.200 | 0.050 |  |
| couple | reserved | forward | 1.200 | 3.450 | 1.850 | 1.350 | 1.300 | 1.700 | 1.650 | 3.800 | 3.500 | 1.250 | 0.150 |  |
| couple | reserved | reverse | 1.100 | 3.400 | 1.850 | 1.100 | 1.250 | 1.550 | 1.500 | 3.700 | 3.400 | 1.200 | 0.050 |  |
| dense | open | forward | 1.800 | 3.850 | 2.500 | 1.700 | 1.650 | 1.800 | 1.700 | 4.000 | 3.800 | 1.700 | 0.100 |  |
| dense | open | reverse | 1.550 | 3.950 | 2.550 | 1.600 | 1.400 | 1.550 | 1.400 | 3.450 | 3.500 | 1.350 | 0.050 |  |
| dense | reserved | forward | 1.350 | 3.400 | 2.200 | 1.350 | 1.350 | 1.600 | 1.500 | 3.650 | 3.500 | 1.400 | 0.050 |  |
| dense | reserved | reverse | 1.300 | 3.400 | 2.200 | 1.400 | 1.450 | 1.550 | 1.500 | 3.500 | 3.450 | 1.350 | 0.100 |  |
| steps | open | forward | 1.300 | 3.650 | 2.000 | 1.400 | 1.350 | 1.800 | 1.650 | 4.100 | 3.700 | 1.400 | 0.100 |  |
| steps | open | reverse | 1.550 | 3.850 | 2.350 | 1.600 | 1.100 | 1.600 | 1.500 | 3.750 | 3.500 | 1.200 | 0.100 |  |
| steps | reserved | forward | 1.200 | 3.450 | 2.100 | 1.250 | 1.150 | 1.550 | 1.500 | 3.700 | 3.350 | 1.200 | 0.050 |  |
| steps | reserved | reverse | 1.200 | 3.400 | 1.850 | 1.200 | 1.200 | 1.600 | 1.500 | 3.600 | 3.350 | 1.200 | 0.000 |  |
| patches | open | forward | 1.250 | 3.600 | 2.150 | 1.300 | 1.300 | 1.700 | 1.800 | 4.000 | 3.600 | 1.450 | 0.150 |  |
| patches | open | reverse | 1.350 | 3.500 | 2.100 | 1.300 | 1.200 | 1.700 | 1.500 | 3.650 | 3.200 | 1.200 | 0.050 |  |
| patches | reserved | forward | 1.100 | 3.250 | 1.850 | 1.150 | 1.200 | 1.550 | 1.400 | 3.700 | 3.200 | 1.100 | 0.100 |  |
| patches | reserved | reverse | 1.100 | 3.150 | 1.850 | 1.100 | 1.150 | 1.600 | 1.500 | 3.700 | 3.200 | 1.100 | 0.050 |  |
| salt | open | forward | 3.000 | 3.750 | 3.400 | 3.000 | 3.000 | 1.900 | 1.750 | 3.900 | 3.900 | 2.950 | 0.050 |  |
| salt | open | reverse | 2.950 | 5.050 | 3.450 | 3.000 | 2.700 | 1.700 | 1.650 | 3.600 | 3.450 | 2.700 | 0.050 |  |
| salt | reserved | forward | 2.750 | 3.450 | 3.100 | 2.650 | 2.700 | 1.750 | 1.650 | 3.700 | 3.600 | 2.700 | 0.100 |  |
| salt | reserved | reverse | 2.700 | 3.400 | 3.150 | 2.600 | 2.650 | 1.700 | 1.600 | 3.600 | 3.500 | 2.650 | 0.100 |  |

### i64 on Firefox 162.0

| Input | Layout | Order | Slop | Prior | C resume | Slop B | Slop | C | Zig | C recent | C lanes | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 6.000 | 9.500 | 5.000 | 4.000 | 2.000 | 5.500 | 5.000 | 3.500 | 2.000 | 1.500 | 2.000 |  |
| valid | open | reverse | 1.500 | 1.500 | 2.000 | 1.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.500 | 0.500 | yes |
| valid | reserved | forward | 3.500 | 3.500 | 4.000 | 3.000 | 2.000 | 4.500 | 5.000 | 3.000 | 1.500 | 1.500 | 0.500 |  |
| valid | reserved | reverse | 1.500 | 1.500 | 2.000 | 1.000 | 1.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| edges | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 1.500 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| edges | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| edges | reserved | forward | 2.500 | 2.000 | 2.500 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| edges | reserved | reverse | 2.000 | 2.000 | 2.500 | 1.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| scattered | open | forward | 3.000 | 2.500 | 3.000 | 3.000 | 2.500 | 6.500 | 7.000 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| scattered | open | reverse | 3.000 | 3.500 | 4.500 | 3.000 | 2.000 | 6.000 | 7.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| scattered | reserved | forward | 2.500 | 3.000 | 4.000 | 3.000 | 3.000 | 6.500 | 6.500 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| scattered | reserved | reverse | 2.000 | 3.000 | 4.000 | 3.000 | 2.500 | 6.000 | 7.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| burst | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| burst | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| burst | reserved | forward | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 3.000 | 3.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| burst | reserved | reverse | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 2.000 | 1.500 | 1.000 | 1.000 |  |
| invalid | open | forward | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.500 | 0.500 | yes |
| invalid | open | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| invalid | reserved | forward | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| invalid | reserved | reverse | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 |  |
| pulse | open | forward | 1.500 | 2.000 | 2.000 | 1.500 | 1.500 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| pulse | open | reverse | 1.500 | 1.500 | 2.000 | 1.500 | 2.000 | 3.000 | 3.500 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| pulse | reserved | forward | 1.000 | 2.000 | 1.500 | 2.000 | 2.000 | 4.000 | 3.000 | 2.500 | 2.000 | 2.000 | 1.000 |  |
| pulse | reserved | reverse | 2.500 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| sparse | open | forward | 2.500 | 3.000 | 3.500 | 3.000 | 3.000 | 4.500 | 4.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| sparse | open | reverse | 2.500 | 3.000 | 3.500 | 3.000 | 2.500 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| sparse | reserved | forward | 2.500 | 2.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 4.000 | 2.500 | 0.500 |  |
| sparse | reserved | reverse | 2.500 | 3.000 | 3.500 | 2.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| above | open | forward | 1.500 | 2.000 | 1.500 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| above | open | reverse | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.000 | 0.000 | yes |
| above | reserved | forward | 1.000 | 1.500 | 2.000 | 1.000 | 1.500 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| above | reserved | reverse | 1.000 | 1.000 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 0.500 | yes |
| intervals | open | forward | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 7.000 | 3.000 | 3.000 | 2.500 | 2.000 | 0.000 |  |
| intervals | open | reverse | 2.000 | 2.500 | 2.000 | 2.000 | 1.000 | 6.000 | 2.500 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| intervals | reserved | forward | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 6.500 | 3.000 | 2.000 | 2.500 | 2.000 | 0.000 |  |
| intervals | reserved | reverse | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 5.500 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| short | open | forward | 2.500 | 2.000 | 3.000 | 2.000 | 3.000 | 9.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| short | open | reverse | 2.000 | 2.000 | 2.500 | 2.500 | 2.500 | 8.500 | 3.000 | 3.000 | 2.000 | 2.000 | 0.500 |  |
| short | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 7.500 | 3.000 | 2.000 | 2.500 | 2.000 | 0.000 |  |
| short | reserved | reverse | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 8.000 | 2.500 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| irregular | open | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 6.000 | 4.000 | 3.500 | 3.500 | 3.500 | 0.500 |  |
| irregular | open | reverse | 4.000 | 3.000 | 4.000 | 3.500 | 3.000 | 5.000 | 3.000 | 3.500 | 3.000 | 2.500 | 0.500 |  |
| irregular | reserved | forward | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 5.000 | 4.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| irregular | reserved | reverse | 2.500 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.500 |  |
| islands | open | forward | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 4.000 | 2.000 | 1.500 | 2.000 | 0.500 |  |
| islands | open | reverse | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 3.500 | 3.000 | 2.000 | 1.500 | 2.000 | 0.500 |  |
| islands | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.500 | 1.500 | 2.000 | 2.000 | 0.000 | yes |
| islands | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| switch | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 6.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| switch | open | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 6.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| switch | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 5.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 5.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| bands | open | forward | 3.000 | 2.000 | 3.000 | 2.500 | 2.000 | 4.000 | 4.000 | 2.000 | 2.500 | 2.000 | 0.500 |  |
| bands | open | reverse | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| bands | reserved | forward | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 0.000 |  |
| bands | reserved | reverse | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.500 | 3.500 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| drift | open | forward | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| drift | open | reverse | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 1.000 |  |
| drift | reserved | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 5.000 | 4.500 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| drift | reserved | reverse | 3.000 | 2.000 | 3.000 | 2.500 | 2.000 | 4.500 | 5.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| mixedHigh | open | forward | 1.500 | 1.500 | 2.500 | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 2.000 | 1.000 | yes |
| mixedHigh | open | reverse | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 3.500 | 1.000 | 1.000 | 0.000 | yes |
| mixedHigh | reserved | forward | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 4.000 | 1.000 | 1.000 | 0.500 | yes |
| mixedHigh | reserved | reverse | 1.500 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 3.500 | 1.000 | 1.000 | 0.500 | yes |
| rotate | open | forward | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 4.000 | 1.000 | 1.000 | 0.500 | yes |
| rotate | open | reverse | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 3.500 | 1.000 | 1.000 | 0.500 |  |
| rotate | reserved | forward | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 | 3.000 | 1.000 | 1.000 | 0.000 | yes |
| rotate | reserved | reverse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.000 | yes |
| gaps | open | forward | 1.000 | 4.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 5.000 | 4.000 | 1.000 | 0.500 | yes |
| gaps | open | reverse | 2.000 | 4.000 | 3.000 | 2.000 | 1.000 | 2.000 | 2.000 | 4.000 | 3.500 | 1.500 | 0.500 |  |
| gaps | reserved | forward | 1.000 | 4.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.000 | yes |
| gaps | reserved | reverse | 1.500 | 3.500 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.000 | yes |
| couple | open | forward | 1.000 | 4.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 4.500 | 4.000 | 1.000 | 0.500 |  |
| couple | open | reverse | 1.000 | 4.000 | 2.500 | 1.500 | 1.000 | 2.000 | 2.000 | 5.000 | 4.000 | 1.000 | 0.500 |  |
| couple | reserved | forward | 1.000 | 4.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 | 4.000 | 4.000 | 1.000 | 0.000 | yes |
| couple | reserved | reverse | 1.000 | 3.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.500 | 0.500 |  |
| dense | open | forward | 2.000 | 4.000 | 2.500 | 2.000 | 1.500 | 2.000 | 2.500 | 4.000 | 5.000 | 1.500 | 0.000 |  |
| dense | open | reverse | 2.000 | 4.000 | 3.000 | 2.000 | 1.000 | 2.000 | 2.000 | 4.000 | 4.500 | 1.000 | 0.000 |  |
| dense | reserved | forward | 1.500 | 3.000 | 2.500 | 1.500 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.000 |  |
| dense | reserved | reverse | 1.500 | 4.000 | 2.500 | 1.500 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.000 |  |
| steps | open | forward | 1.000 | 4.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 5.000 | 4.500 | 1.000 | 0.000 | yes |
| steps | open | reverse | 1.500 | 4.500 | 2.000 | 1.000 | 1.000 | 2.500 | 2.000 | 4.000 | 4.000 | 1.000 | 0.500 |  |
| steps | reserved | forward | 1.500 | 4.000 | 2.000 | 1.000 | 1.000 | 2.500 | 2.000 | 5.000 | 4.000 | 1.500 | 0.500 | yes |
| steps | reserved | reverse | 1.500 | 4.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.500 | yes |
| patches | open | forward | 1.500 | 4.000 | 2.500 | 2.000 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.500 |  |
| patches | open | reverse | 1.500 | 4.000 | 2.500 | 1.000 | 1.000 | 2.000 | 2.000 | 4.500 | 4.000 | 1.000 | 0.500 |  |
| patches | reserved | forward | 1.000 | 4.000 | 2.500 | 1.500 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.500 | 0.500 |  |
| patches | reserved | reverse | 1.000 | 3.500 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 4.500 | 3.500 | 1.000 | 0.000 | yes |
| salt | open | forward | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 2.500 | 2.000 | 5.000 | 4.500 | 4.000 | 0.500 |  |
| salt | open | reverse | 7.000 | 10.000 | 10.000 | 5.000 | 3.500 | 5.500 | 6.000 | 7.000 | 7.000 | 4.500 | 2.000 |  |
| salt | reserved | forward | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 2.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| salt | reserved | reverse | 4.000 | 6.000 | 5.000 | 6.000 | 4.000 | 3.000 | 3.500 | 6.500 | 5.000 | 4.000 | 2.000 |  |

### i64 on WebKit 27.2

| Input | Layout | Order | Slop | Prior | C resume | Slop B | Slop | C | Zig | C recent | C lanes | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| valid | open | reverse | 2.500 | 2.500 | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| valid | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| valid | reserved | reverse | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| edges | open | forward | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 4.000 | 4.000 | 2.000 | 2.500 | 3.000 | 0.000 |  |
| edges | open | reverse | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| edges | reserved | forward | 4.000 | 3.000 | 4.000 | 3.500 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| edges | reserved | reverse | 3.500 | 3.500 | 4.000 | 3.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| scattered | open | forward | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 7.000 | 3.500 | 3.000 | 4.000 | 0.000 |  |
| scattered | open | reverse | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 6.000 | 7.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| scattered | reserved | forward | 4.000 | 4.500 | 5.000 | 5.000 | 4.000 | 8.000 | 8.000 | 5.000 | 5.000 | 4.000 | 1.000 |  |
| scattered | reserved | reverse | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 8.000 | 8.000 | 5.000 | 4.500 | 4.000 | 0.000 |  |
| burst | open | forward | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 | 3.500 | 3.500 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| burst | open | reverse | 2.500 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| burst | reserved | forward | 3.000 | 3.000 | 4.500 | 3.000 | 3.000 | 4.500 | 5.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| invalid | open | forward | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.500 | 1.500 | 1.000 | 2.000 | 0.000 |  |
| invalid | open | reverse | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 0.000 |  |
| invalid | reserved | forward | 1.500 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| invalid | reserved | reverse | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| pulse | open | forward | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.500 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| pulse | open | reverse | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| pulse | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| pulse | reserved | reverse | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| sparse | open | forward | 3.000 | 3.500 | 3.000 | 3.500 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 0.500 |  |
| sparse | open | reverse | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.500 | 4.000 | 3.000 | 4.000 | 4.000 | 1.000 |  |
| sparse | reserved | forward | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 6.000 | 6.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| sparse | reserved | reverse | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| above | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 0.000 |  |
| above | open | reverse | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 2.000 | 0.000 |  |
| above | reserved | forward | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| above | reserved | reverse | 2.000 | 1.000 | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 1.000 | 2.000 | 2.000 | 0.500 |  |
| intervals | open | forward | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| intervals | open | reverse | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| intervals | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| intervals | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| short | open | forward | 3.500 | 3.500 | 2.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 0.500 |  |
| short | open | reverse | 3.000 | 4.000 | 2.000 | 4.000 | 3.500 | 3.000 | 3.000 | 2.500 | 2.000 | 3.500 | 1.000 |  |
| short | reserved | forward | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 0.000 |  |
| short | reserved | reverse | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 0.000 |  |
| irregular | open | forward | 3.500 | 4.000 | 3.500 | 4.000 | 3.500 | 3.500 | 4.000 | 3.000 | 3.000 | 4.000 | 0.500 |  |
| irregular | open | reverse | 3.000 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 1.000 |  |
| irregular | reserved | forward | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 4.500 | 4.000 | 0.000 |  |
| irregular | reserved | reverse | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.500 | 5.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| islands | open | forward | 2.500 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| islands | open | reverse | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| islands | reserved | forward | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| islands | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| switch | open | forward | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| switch | open | reverse | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| switch | reserved | forward | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| switch | reserved | reverse | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| bands | open | forward | 3.000 | 3.000 | 2.000 | 3.000 | 2.500 | 4.000 | 3.500 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| bands | open | reverse | 2.500 | 3.000 | 2.000 | 2.500 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| bands | reserved | forward | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 5.500 | 5.500 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| bands | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 5.000 | 5.500 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| drift | open | forward | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 2.500 | 3.000 | 0.000 |  |
| drift | open | reverse | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 2.500 | 3.000 | 0.000 |  |
| drift | reserved | forward | 4.000 | 4.000 | 4.500 | 3.000 | 4.000 | 6.000 | 6.000 | 5.000 | 4.000 | 4.000 | 1.000 |  |
| drift | reserved | reverse | 4.000 | 3.000 | 5.000 | 3.500 | 3.500 | 6.000 | 6.000 | 4.000 | 4.500 | 4.000 | 0.500 |  |
| mixedHigh | open | forward | 2.000 | 1.500 | 2.000 | 2.000 | 1.000 | 2.000 | 3.000 | 3.000 | 1.500 | 1.500 | 0.500 |  |
| mixedHigh | open | reverse | 2.000 | 2.000 | 2.500 | 1.500 | 1.500 | 2.000 | 2.500 | 3.000 | 1.000 | 1.500 | 0.500 |  |
| mixedHigh | reserved | forward | 1.000 | 1.500 | 2.000 | 1.500 | 1.500 | 2.500 | 2.000 | 5.000 | 1.500 | 1.000 | 0.500 |  |
| mixedHigh | reserved | reverse | 1.000 | 1.500 | 3.000 | 1.000 | 1.500 | 2.000 | 2.000 | 5.000 | 2.000 | 2.000 | 0.500 |  |
| rotate | open | forward | 2.000 | 1.500 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 2.000 | 1.000 |  |
| rotate | open | reverse | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 |  |
| rotate | reserved | forward | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 2.000 | 3.000 | 5.000 | 1.000 | 1.000 | 0.500 |  |
| rotate | reserved | reverse | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.500 | 2.000 | 5.000 | 2.000 | 1.500 | 1.000 |  |
| gaps | open | forward | 1.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.500 | 1.000 | 1.000 |  |
| gaps | open | reverse | 1.500 | 4.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.500 |  |
| gaps | reserved | forward | 1.500 | 4.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 5.000 | 4.000 | 2.000 | 0.000 |  |
| gaps | reserved | reverse | 1.500 | 4.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.500 | 5.000 | 4.000 | 1.500 | 0.000 |  |
| couple | open | forward | 2.000 | 3.500 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 1.000 |  |
| couple | open | reverse | 2.000 | 4.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.000 |  |
| couple | reserved | forward | 1.500 | 4.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.500 | 5.000 | 4.000 | 1.000 | 1.000 |  |
| couple | reserved | reverse | 1.000 | 4.000 | 3.000 | 1.500 | 1.000 | 2.500 | 2.500 | 5.000 | 4.000 | 2.000 | 1.000 |  |
| dense | open | forward | 2.000 | 4.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 3.500 | 2.000 | 0.000 |  |
| dense | open | reverse | 2.000 | 4.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 4.000 | 3.500 | 2.000 | 0.000 |  |
| dense | reserved | forward | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 4.000 | 2.000 | 0.000 |  |
| dense | reserved | reverse | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 5.000 | 4.500 | 2.000 | 0.000 |  |
| steps | open | forward | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 4.000 | 1.000 | 1.000 |  |
| steps | open | reverse | 1.500 | 4.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 4.000 | 3.000 | 1.500 | 0.500 |  |
| steps | reserved | forward | 2.000 | 4.000 | 3.000 | 1.000 | 2.000 | 3.000 | 2.000 | 5.000 | 4.000 | 1.500 | 1.000 |  |
| steps | reserved | reverse | 2.000 | 3.500 | 2.000 | 1.500 | 1.500 | 2.000 | 3.000 | 5.000 | 4.000 | 1.000 | 0.500 |  |
| patches | open | forward | 2.000 | 3.500 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 4.000 | 4.000 | 2.000 | 0.500 |  |
| patches | open | reverse | 1.500 | 4.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 4.000 | 3.500 | 2.000 | 0.500 |  |
| patches | reserved | forward | 1.000 | 3.500 | 2.500 | 1.500 | 1.500 | 2.000 | 2.000 | 5.000 | 4.000 | 2.000 | 0.500 |  |
| patches | reserved | reverse | 1.000 | 3.500 | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 | 5.000 | 4.000 | 1.000 | 1.000 |  |
| salt | open | forward | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| salt | open | reverse | 3.500 | 5.000 | 4.000 | 3.500 | 3.000 | 2.000 | 3.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| salt | reserved | forward | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 4.500 | 3.000 | 0.500 |  |
| salt | reserved | reverse | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.500 | 5.000 | 4.500 | 3.000 | 0.500 |  |
