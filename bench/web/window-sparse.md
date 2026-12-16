# Updating one valid reading in a SIMD block

On Salt, where about one reading in 64 is valid, Metal Lang took 70.7% to 73.0% less time on i32 and 42.7% to 50.1% less on i64 in Node than at 4cceb52. In the previous study Zig won all four Salt cases in Node and Chromium. Metal Lang now leads all six peers on Salt at both widths in Node and on i32 in Chromium. The i64 Chromium result is [uncertain after checking timestamp precision](#precision-check).

Across 26 inputs, two widths and four engines, Metal Lang led the field in 65 cases, tied in five and lost in three. The other 135 were uncertain. Compared with the previous Metal Lang compiler, there were 22 leads, four ties, 182 uncertain cases and no confirmed losses. Most comparisons with the previous version remain unresolved.

All three losses came on Spray, a new input held out of tuning with about one valid reading in 16. Zig won both widths in Node and i32 in Chromium. In the i64 Node group Metal Lang took 2.512 to 2.629 ms and Zig took 2.279 to 2.376 ms. Zig's margin in the same schedule ranged from 0.196 to 0.285 ms. On the two other new inputs, Rare and Twins, Metal Lang led all six peers at both widths in Node and Chromium.

## What changed on Salt

In the [previous study](window-resume.md), Zig beat Metal Lang on Salt in Node and Chromium at both widths. Salt contains 32,688 valid readings among 2,097,155. Each invalid reading has one high bit set. The [rolling sum](../../docs/web/rolling.kn) accepts 0 to 65,535. Invalid readings return −1 and leave the cursor, total and all 64 saved readings unchanged.

Zig's [loop](carry.zig.in) calls [push](events.zig) on every row. In the generated i32 assembly, `i32.le_u` followed by `br_if` jumps to the update for values at most 65,535. The same test appears at offsets 0x167 and 0x168 of the Wasm disassembly. In [V8's optimized code](history/window-sparse/code.json.gz), `cmpl` followed by `jna` jumps to the update. The other path writes −1 without loading a private cell.

The Metal Lang loop at [4cceb52](https://github.com/ParkerrDev/metal-lang/commit/4cceb52b966c9c0e7d43db27cd9ef6dc4596e088) could skip a run of fully rejected 32-byte blocks. If the first block had a possible match, Metal Lang could check up to 2,048 readings individually. The individual loop loads and stores a private cell even when the guard fails. On i32 Salt this happened on a path that handled 1,619,624 readings.

The [new compiler](../../src/wasm_batch.s) keeps the short inner loop that fills blocks with −1 when every lane fails. If the combined test finds a match, an outer loop checks both vectors separately. Each vector produces a mask with one bit per valid reading. Metal Lang shifts the second mask above the first and combines them.

- With one set bit, the number of trailing zeros identifies the valid reading. Metal Lang saves that reading before filling the output with rejection values, updates the window once and replaces the output at that position. The scan then continues.
- With two set bits, Metal Lang checks the block in order and tries the group tests again. No store to that block occurs before the individual loop.
- With more set bits, Metal Lang uses the previous fallback. A scan that made progress gets a short retry. Otherwise the proposed individual span stays in effect.

The direct update requires an exact mask. A bound of 1,000 rounds up to 1,023 for the rejection test. A reading of 1,001 can pass that test and still be invalid. Metal Lang keeps the previous individual checks for these bounds. The new loop requires `--opt --simd`. The default and scalar optimized rolling modules are unchanged.

## How often the new path ran

The [instrumented copies](window_sparse_trace.py) ran separately from the timed modules. On i32 Salt, the new loop handled 29,199 single readings directly. Individual work dropped to 21,476 rows. On i64 Salt, it handled 31,107 directly and cut individual work from 1,282,552 to 8,968 rows. On Gaps, both widths entered the scan just once and processed 4,120 of 4,121 valid readings on the new path.

Spray has 131,095 valid readings. Its i32 run made 16,995 short retries for blocks with two valid readings. The individual loop still handled 431,552 readings. The i64 run handled 98,112 individually. A block contains eight i32 readings or four i64 readings, so two valid readings land in the same block more often on i32. These [counts](history/window-sparse/trace.json) describe the paths taken. They cannot tell how much time each path cost.

[Lean](../../proofs/WasmChunks.lean) checks the comparison rules, lane selection, access bounds and the result of filling the output and then replacing one position. The last proof assumes one saved input and an update function that returns the new value and state. It covers every output and the final state of an ordered loop, including the all-rejected case. It does not verify the assembly emitter. [Node tests](../../tests/wasm.mjs) execute that code with each lane selected, one to three hits, different rejection values, exact and rounded masks, separate and in-place buffers and repeated calls. An [independent Python model](test_window_sparse.py) checks output hashes, rejected counts and execution paths on nine patterns.

## Selecting the loop

Three experiments used Node and WebKit in both orders, ten inputs and both widths. Each group had four instances. The observations here are forward Node medians in milliseconds. The final comparisons exclude these experiments.

| Experiment | Choice | Observation |
| --- | --- | --- |
| [Retry](window_retry.py) | Always retry after 32 bytes, retry on a single combined mask bit, or check the next block. | Always cut i32 Salt from 3.178 to 1.304 but raised Scattered from 2.752 to 4.880. Single and Next took 1.531 and 1.771 on Salt. |
| [Hit](window_hit.py) | Direct computes both lane masks immediately. Later waits for a possible match. Brief only shortens a retry. | On i32 Salt, Direct took 1.090 and Later took 1.018. On Rotate, Later took 0.953 against 0.468 for Prior. Brief took 0.523. |
| [Nested loops](window_nest.py) | Outer gives rejected blocks a separate loop. Early extracts both masks on every iteration. Wide checks 64 bytes. | On i32 Salt the three versions took 1.038, 0.958 and 0.986. On i64 Dense, Outer took 1.279, Early 1.601 and Wide 1.681. |

We selected Outer to keep the short skip loop on long rejected stretches and avoid the i64 Dense cost of the other two variants. Early was faster on Salt in both Node orders at both widths. The emitted Wasm decodes to the same instructions as Outer. The i64 binaries match exactly. WABT places the i32 custom section differently.

## Machine code and size

The [matching C loop](window_sparse.c.in) adds the same test to the [C span logic](window_span.c.in). It uses the two vector masks, population count and trailing-zero count. Clang extracts four scalar lanes on i64 while Metal Lang keeps the comparisons in vector registers. In the optimized x86-64 V8 listings, both programs use `vmovmskps` on i32 and `vmovmskpd` on i64. Both use `popcntl` and `tzcntl`. Metal Lang's Wasm repeats `i32.popcnt` for the two-hit decision. V8 emits one count.

The two Metal Lang modules grew by 170 bytes on i32 and 182 on i64. The optimized V8 batch grew from 2,708 to 3,100 instruction bytes on i32 and from 2,720 to 3,004 on i64. The [WebKit listings](history/window-sparse/webkit.json.gz) come from separate captures of one module at a time, with zero or eight extra live memories. These captures cannot identify the exact code of every instance during timing.

## How to compare the results

The [driver](window_sparse_runs.py) keeps all 23 previous patterns and adds three inputs held out of the experiments. Each uses the same seed and source of high-bit values as Salt. A valid position takes the low 16 bits of the random word.

| Input | Valid positions | Valid count |
| --- | --- | --- |
| Spray | Top four bits are zero | 131,095 |
| Rare | Top eight bits are zero | 8,148 |
| Twins | Two consecutive positions with starts 3 to 258 rows apart | 32,222 |

A sample times one prepared in-place batch. Startup, allocation, reset, copying and checks stay outside the timer. The driver checks every output, a 16-byte guard and all 64 saved values after every call, including two warmups per instance. The last three rows exercise the scalar tail. The scored runs contain 9,984 rounds and 59,904 calls. The diagnostic runs contain 960 rounds and 3,840 calls.

Two groups run in separate runtimes with six instances and nine Wasm memories each. Metal Lang B is a second copy of Metal Lang. Prior is 4cceb52.

| Group | Programs in forward creation order |
| --- | --- |
| Loops | Metal Lang, Prior, Zig, C recent, C lanes, Metal Lang B |
| Vectors | Metal Lang, Prior, C, C resume, C sparse, Metal Lang B |

Each group runs with zero or eight extra one-page memories. The reserved runs reverse the order of widths and groups. Each layout runs in both directions, reversing creation order, engine order, input order and timing rounds. Six balanced rotations give each instance every timing position once.

Each peer's margin is its median minus Metal Lang's median in the same group. A negative margin favors that peer. The field comparison uses the smallest margin across peers for each schedule. Absolute times from different runtimes are never subtracted. The gap is the larger absolute difference between Metal Lang and Metal Lang B medians across both groups. Leads and losses require the same direction beyond the gap in all four schedules. Exact ties in all four give a tie. For Prior, the verdict must also agree across both groups. Any zero-duration sample in either group, conflicting direction or insufficient separation gives an uncertain result.

The first pass counted a lead on i64 Salt in Chromium. In the reserved forward run the margin was 0.15000000596 ms and the gap was 0.14999999106 ms. They differ by less than 0.015 ns. We added a precision check after seeing this result. Every lead and loss must survive rounding medians and gaps to the nearest half nanosecond. A median of six integer nanosecond durations can fall between two nanoseconds. This check removes decisions that depend on tiny timestamp remainders. It cannot promote an uncertain result to a lead or loss. Both the original decisions that changed and the reported decisions appear below.

1,659 of the 59,904 scored calls recorded zero duration. The gap rule is descriptive and supplies no confidence interval. The runs used logical CPU 27 at low priority on one x86-64 host. The observer detected CPU pressure and an increase in throttle counters in all eight scored runs, I/O pressure in seven and memory pressure in two. Some counters were unavailable. No isolated-host acceptance test ran. These results cover six competitors and the listed engine versions. They exclude transfer, compilation, JavaScript copying, workers, other hardware and energy use.

## Reproduce the comparison

The [manifest](history/window-sparse/SHA256SUMS) covers the [build record](history/window-sparse/builds.json), timing records, path counts and optimized listings. The timed compiler was 4cceb52 with this revision's `src/wasm_batch.s`. The integrated compiler includes intervening master changes. Both emit the same two timed binaries, which also match the [Metal Lang SDK](../../docs/downloads/metallang-web.zip).

| Artifact | SHA-256 |
| --- | --- |
| Compiler at 4cceb52, stripped of debug information | `912413d0e403e72852ba43a06d7f902cfaf63a4d70b2b92557560824b6eb08d3` |
| Timed compiler, stripped of debug information | `5ddd6b80ce4b9c686ff52fb27bf3186d5b13c48e9a578e79f29159bbb814d8a0` |
| Integrated compiler, stripped of debug information | `05b0923884ef1ecf5ee6d06af2f181eb1c5eb9a89f8e45b370c0d6ac69f7a1d1` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `fd1d2296ece6730d382dcc9f6ff8944a8e0054849ea3b6eed7db3a9bd1cf05b8` |

Run the commands from the repository root at this revision. To rebuild, use the versions in the build record and the [web benchmark setup](README.md), including Playwright WebKit and the Rust wasm32 target.

```sh
python3 bench/web/window_sparse_report.py
python3 bench/web/test_window_sparse.py
make -j1 slop
root=build/web-bench/window-sparse
mkdir -p "$root/base" "$root/timed"
for name in base timed; do
  git archive 4cceb52 Makefile src native | tar -x -C "$root/$name"
done
cp src/wasm_batch.s "$root/timed/src/"
for name in base timed; do
  make -j1 -C "$root/$name" slop
  objcopy --strip-debug "$root/$name/slop" "$root/$name/stripped"
done
objcopy --strip-debug slop "$root/current"
./slop --help >"$root/help" 2>&1 || test $? = 1
sha256sum "$root/base/stripped" "$root/timed/stripped" "$root/current" "$root/help" docs/downloads/slop-web.zip
python3 bench/web/window_sparse_code.py --previous "$root/base/slop" --webkit
python3 bench/web/window_sparse_report.py --rebuilt --webkit
```

To take fresh measurements, start with empty trial directories, keep a separate core available for the observer and leave the archived data intact. After the rebuild above, run the following commands.

```sh
cpu=27
for experiment in retry hit nest; do
  python3 "bench/web/window_${experiment}.py" --cpu "$cpu"
done
python3 bench/web/window_sparse_runs.py --cpu "$cpu"
python3 bench/web/window_sparse_report.py --archive --input "$root/fresh" --rebuilt --webkit
```

<!-- window sparse results -->

## Results

| Patterns | Comparator | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| Previous 23 | 4cceb52 | 8 | 4 | 172 | 0 |
| Previous 23 | C sparse | 81 | 1 | 102 | 0 |
| Previous 23 | Previous five | 60 | 4 | 120 | 0 |
| Previous 23 | All six | 57 | 5 | 122 | 0 |
| Held out | 4cceb52 | 14 | 0 | 10 | 0 |
| Held out | C sparse | 11 | 0 | 13 | 0 |
| Held out | Previous five | 8 | 0 | 13 | 3 |
| Held out | All six | 8 | 0 | 13 | 3 |
| All | 4cceb52 | 22 | 4 | 182 | 0 |
| All | C sparse | 92 | 1 | 115 | 0 |
| All | Previous five | 68 | 4 | 133 | 3 |
| All | All six | 65 | 5 | 135 | 3 |

### Precision check

These decisions changed when we required leads and losses to survive rounding the medians and duplicate gap to the nearest half nanosecond. The recorded samples are unchanged.

| Width | Engine | Input | Comparator | Raw rule | Reported |
| --- | --- | --- | --- | --- | --- |
| i64 | chromium | salt | Previous five | lead | uncertain |
| i64 | chromium | salt | All six | lead | uncertain |

### All comparisons

The last column lists each peer whose margin against its local copy of Slop was smallest in at least one schedule. Negative margins favor the peer. Times below are rounded.

| Width | Engine | Input | 4cceb52 | C sparse | Previous five | All six | Smallest margins |
| --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | node | valid | uncertain | lead | uncertain | uncertain | C recent, C resume |
| i32 | node | edges | uncertain | lead | lead | lead | C lanes, C resume |
| i32 | node | scattered | uncertain | lead | lead | lead | C recent, C lanes, C sparse |
| i32 | node | burst | uncertain | lead | lead | lead | C lanes, C resume |
| i32 | node | invalid | uncertain | lead | uncertain | uncertain | C lanes, C resume |
| i32 | node | pulse | uncertain | lead | lead | lead | C lanes, C resume |
| i32 | node | sparse | uncertain | lead | lead | lead | C lanes, C sparse |
| i32 | node | above | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse |
| i32 | node | intervals | uncertain | lead | lead | lead | C recent, C lanes, C sparse |
| i32 | node | short | uncertain | lead | lead | lead | C, Zig |
| i32 | node | irregular | uncertain | lead | lead | lead | Zig |
| i32 | node | islands | uncertain | lead | lead | lead | C resume |
| i32 | node | switch | uncertain | lead | lead | lead | C recent, C sparse |
| i32 | node | bands | uncertain | lead | lead | lead | C resume |
| i32 | node | drift | uncertain | lead | lead | lead | C resume |
| i32 | node | mixedHigh | uncertain | lead | lead | lead | C resume |
| i32 | node | rotate | uncertain | lead | uncertain | uncertain | C resume |
| i32 | node | gaps | uncertain | lead | lead | lead | C resume |
| i32 | node | couple | uncertain | lead | lead | lead | C resume |
| i32 | node | dense | lead | lead | lead | lead | C sparse |
| i32 | node | steps | uncertain | lead | lead | lead | C resume |
| i32 | node | patches | uncertain | lead | lead | lead | C resume |
| i32 | node | salt | lead | lead | lead | lead | C sparse |
| i32 | node | spray | lead | lead | loss | loss | Zig |
| i32 | node | rare | lead | lead | lead | lead | C sparse |
| i32 | node | twins | lead | lead | lead | lead | C sparse |
| i32 | chromium | valid | uncertain | lead | lead | lead | C recent, C lanes, C sparse |
| i32 | chromium | edges | uncertain | lead | lead | lead | C recent, C lanes, C resume, C sparse |
| i32 | chromium | scattered | uncertain | lead | lead | lead | C lanes, C sparse |
| i32 | chromium | burst | uncertain | lead | lead | lead | C recent, C sparse |
| i32 | chromium | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | chromium | pulse | uncertain | lead | lead | lead | C recent, C lanes, C resume, C sparse |
| i32 | chromium | sparse | uncertain | lead | lead | lead | C recent, C lanes, C sparse |
| i32 | chromium | above | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse |
| i32 | chromium | intervals | uncertain | lead | lead | lead | C lanes, C sparse |
| i32 | chromium | short | uncertain | lead | uncertain | uncertain | C, Zig, C lanes |
| i32 | chromium | irregular | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i32 | chromium | islands | uncertain | lead | lead | lead | C recent, C resume, C sparse |
| i32 | chromium | switch | uncertain | lead | lead | lead | C lanes, C sparse |
| i32 | chromium | bands | uncertain | lead | lead | lead | C recent, C sparse |
| i32 | chromium | drift | uncertain | lead | lead | lead | C recent, C lanes, C sparse |
| i32 | chromium | mixedHigh | uncertain | lead | uncertain | uncertain | C resume |
| i32 | chromium | rotate | uncertain | lead | uncertain | uncertain | C resume |
| i32 | chromium | gaps | uncertain | lead | uncertain | uncertain | C resume |
| i32 | chromium | couple | uncertain | lead | uncertain | uncertain | C resume |
| i32 | chromium | dense | lead | lead | lead | lead | C sparse |
| i32 | chromium | steps | uncertain | lead | uncertain | uncertain | C resume |
| i32 | chromium | patches | uncertain | lead | uncertain | uncertain | C resume |
| i32 | chromium | salt | lead | lead | lead | lead | C sparse |
| i32 | chromium | spray | lead | uncertain | loss | loss | Zig |
| i32 | chromium | rare | lead | lead | lead | lead | C sparse |
| i32 | chromium | twins | lead | lead | lead | lead | Zig, C sparse |
| i32 | firefox | valid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | firefox | edges | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | firefox | scattered | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | firefox | burst | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | firefox | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | firefox | pulse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C sparse |
| i32 | firefox | sparse | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse |
| i32 | firefox | above | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | firefox | intervals | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume, C sparse |
| i32 | firefox | short | tie | uncertain | tie | tie | Zig, C recent, C lanes, C resume, C sparse |
| i32 | firefox | irregular | uncertain | uncertain | uncertain | tie | C, Zig, C recent, C lanes, C resume, C sparse |
| i32 | firefox | islands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C sparse |
| i32 | firefox | switch | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume, C sparse |
| i32 | firefox | bands | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | firefox | drift | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | firefox | mixedHigh | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse |
| i32 | firefox | rotate | uncertain | uncertain | uncertain | uncertain | Zig, C lanes, C resume, C sparse |
| i32 | firefox | gaps | uncertain | uncertain | uncertain | uncertain | Zig, C resume, C sparse |
| i32 | firefox | couple | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | firefox | dense | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | firefox | steps | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | firefox | patches | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | firefox | salt | uncertain | uncertain | uncertain | uncertain | C sparse |
| i32 | firefox | spray | lead | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i32 | firefox | rare | uncertain | uncertain | uncertain | uncertain | Zig, C resume, C sparse |
| i32 | firefox | twins | uncertain | uncertain | uncertain | uncertain | Zig, C sparse |
| i32 | webkit | valid | tie | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i32 | webkit | edges | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | scattered | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | burst | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | pulse | uncertain | uncertain | uncertain | uncertain | C recent, C resume, C sparse |
| i32 | webkit | sparse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | above | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | intervals | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | short | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse |
| i32 | webkit | irregular | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume, C sparse |
| i32 | webkit | islands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | switch | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | bands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | drift | tie | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | webkit | mixedHigh | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse |
| i32 | webkit | rotate | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse |
| i32 | webkit | gaps | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | webkit | couple | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | webkit | dense | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | webkit | steps | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | webkit | patches | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | webkit | salt | uncertain | uncertain | uncertain | uncertain | C sparse |
| i32 | webkit | spray | lead | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i32 | webkit | rare | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | webkit | twins | uncertain | uncertain | uncertain | uncertain | C sparse |
| i64 | node | valid | uncertain | lead | lead | lead | C lanes, C resume, C sparse |
| i64 | node | edges | uncertain | uncertain | lead | uncertain | C recent, C resume, C sparse |
| i64 | node | scattered | uncertain | lead | lead | lead | C recent, C lanes, C sparse |
| i64 | node | burst | uncertain | uncertain | lead | uncertain | C recent, C sparse |
| i64 | node | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | node | pulse | uncertain | lead | lead | lead | C recent, C sparse |
| i64 | node | sparse | uncertain | lead | lead | lead | C recent, C resume, C sparse |
| i64 | node | above | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | node | intervals | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | node | short | uncertain | lead | uncertain | uncertain | Zig, C sparse |
| i64 | node | irregular | uncertain | lead | uncertain | uncertain | Zig |
| i64 | node | islands | uncertain | lead | lead | lead | C recent, C resume, C sparse |
| i64 | node | switch | uncertain | lead | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | node | bands | uncertain | lead | lead | lead | C recent, C lanes, C resume |
| i64 | node | drift | uncertain | lead | lead | lead | C recent, C resume, C sparse |
| i64 | node | mixedHigh | uncertain | lead | uncertain | uncertain | C lanes |
| i64 | node | rotate | uncertain | lead | lead | lead | C lanes |
| i64 | node | gaps | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | node | couple | uncertain | lead | lead | lead | C, Zig |
| i64 | node | dense | lead | lead | lead | lead | C, Zig |
| i64 | node | steps | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | node | patches | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | node | salt | lead | lead | lead | lead | Zig |
| i64 | node | spray | lead | lead | loss | loss | Zig |
| i64 | node | rare | lead | lead | lead | lead | C, Zig |
| i64 | node | twins | lead | lead | lead | lead | Zig |
| i64 | chromium | valid | uncertain | lead | lead | lead | C lanes, C resume, C sparse |
| i64 | chromium | edges | uncertain | lead | lead | lead | C lanes, C resume, C sparse |
| i64 | chromium | scattered | uncertain | lead | lead | lead | C recent, C lanes, C resume, C sparse |
| i64 | chromium | burst | uncertain | lead | lead | lead | C lanes, C resume, C sparse |
| i64 | chromium | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | chromium | pulse | uncertain | lead | lead | lead | C lanes, C resume, C sparse |
| i64 | chromium | sparse | uncertain | lead | lead | lead | C recent, C sparse |
| i64 | chromium | above | uncertain | uncertain | uncertain | uncertain | C recent, C resume |
| i64 | chromium | intervals | uncertain | lead | lead | lead | C resume, C sparse |
| i64 | chromium | short | uncertain | lead | lead | lead | Zig, C sparse |
| i64 | chromium | irregular | uncertain | lead | uncertain | uncertain | Zig |
| i64 | chromium | islands | uncertain | lead | lead | lead | C lanes, C resume, C sparse |
| i64 | chromium | switch | uncertain | lead | uncertain | uncertain | C lanes, C resume |
| i64 | chromium | bands | uncertain | lead | lead | lead | C lanes, C resume, C sparse |
| i64 | chromium | drift | uncertain | lead | lead | lead | C recent, C lanes, C resume, C sparse |
| i64 | chromium | mixedHigh | uncertain | lead | uncertain | uncertain | C lanes |
| i64 | chromium | rotate | uncertain | lead | uncertain | uncertain | C lanes |
| i64 | chromium | gaps | uncertain | lead | lead | lead | C, Zig |
| i64 | chromium | couple | uncertain | lead | lead | lead | C, Zig |
| i64 | chromium | dense | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | steps | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | patches | uncertain | lead | lead | lead | C, Zig |
| i64 | chromium | salt | lead | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | spray | lead | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | rare | uncertain | lead | lead | lead | C, Zig |
| i64 | chromium | twins | lead | lead | lead | lead | Zig |
| i64 | firefox | valid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | edges | uncertain | uncertain | tie | tie | C recent, C lanes, C resume, C sparse |
| i64 | firefox | scattered | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | burst | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | invalid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | pulse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | sparse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | above | uncertain | uncertain | uncertain | uncertain | C recent, C resume, C sparse |
| i64 | firefox | intervals | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | short | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse |
| i64 | firefox | irregular | uncertain | uncertain | tie | tie | Zig, C recent, C resume, C sparse |
| i64 | firefox | islands | uncertain | tie | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | switch | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | bands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | firefox | drift | uncertain | uncertain | uncertain | uncertain | C recent, C resume, C sparse |
| i64 | firefox | mixedHigh | uncertain | uncertain | uncertain | uncertain | C, C lanes, C resume, C sparse |
| i64 | firefox | rotate | uncertain | uncertain | uncertain | uncertain | Zig, C lanes, C resume, C sparse |
| i64 | firefox | gaps | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | firefox | couple | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | firefox | dense | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | firefox | steps | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | firefox | patches | uncertain | uncertain | uncertain | uncertain | Zig, C resume |
| i64 | firefox | salt | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | firefox | spray | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | firefox | rare | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | firefox | twins | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | webkit | valid | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | webkit | edges | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | webkit | scattered | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | webkit | burst | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | webkit | invalid | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse |
| i64 | webkit | pulse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | webkit | sparse | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | webkit | above | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse |
| i64 | webkit | intervals | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse |
| i64 | webkit | short | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume, C sparse |
| i64 | webkit | irregular | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | webkit | islands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | webkit | switch | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse |
| i64 | webkit | bands | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | webkit | drift | tie | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | webkit | mixedHigh | uncertain | uncertain | uncertain | uncertain | C, Zig, C lanes, C resume, C sparse |
| i64 | webkit | rotate | uncertain | uncertain | uncertain | uncertain | C lanes, C sparse |
| i64 | webkit | gaps | uncertain | uncertain | lead | uncertain | C, Zig, C resume, C sparse |
| i64 | webkit | couple | uncertain | uncertain | tie | tie | C, Zig, C resume, C sparse |
| i64 | webkit | dense | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | webkit | steps | uncertain | uncertain | uncertain | uncertain | C, C resume, C sparse |
| i64 | webkit | patches | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | webkit | salt | lead | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | webkit | spray | lead | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume, C sparse |
| i64 | webkit | rare | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | webkit | twins | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse |

## Which rows ran individually

An empty block has no valid readings. Single updates count blocks processed directly by the new path. Two hits count short retries chosen by the new bit test. The individual loop excludes classified groups and the final three readings. Prior is 4cceb52.

| Width | Input | Build | Scans | Empty blocks | Single updates | Two hits | Individual rows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | valid | Prior | 0 | 0 | 0 | 0 | 0 |
| i32 | valid | Slop | 0 | 0 | 0 | 0 | 0 |
| i32 | edges | Prior | 0 | 0 | 0 | 0 | 248,640 |
| i32 | edges | Slop | 0 | 0 | 0 | 0 | 248,640 |
| i32 | scattered | Prior | 1,025 | 0 | 0 | 0 | 2,092,700 |
| i32 | scattered | Slop | 1,031 | 0 | 0 | 6 | 2,092,676 |
| i32 | burst | Prior | 0 | 0 | 0 | 0 | 0 |
| i32 | burst | Slop | 0 | 0 | 0 | 0 | 0 |
| i32 | invalid | Prior | 0 | 0 | 0 | 0 | 0 |
| i32 | invalid | Slop | 0 | 0 | 0 | 0 | 0 |
| i32 | pulse | Prior | 0 | 0 | 0 | 0 | 16,384 |
| i32 | pulse | Slop | 0 | 0 | 0 | 0 | 16,384 |
| i32 | sparse | Prior | 1,025 | 0 | 0 | 0 | 2,026,248 |
| i32 | sparse | Slop | 1,025 | 0 | 0 | 0 | 2,026,248 |
| i32 | above | Prior | 0 | 0 | 0 | 0 | 0 |
| i32 | above | Slop | 0 | 0 | 0 | 0 | 0 |
| i32 | intervals | Prior | 0 | 0 | 0 | 0 | 340,080 |
| i32 | intervals | Slop | 0 | 0 | 0 | 0 | 340,080 |
| i32 | short | Prior | 0 | 0 | 0 | 0 | 599,184 |
| i32 | short | Slop | 0 | 0 | 0 | 0 | 599,184 |
| i32 | irregular | Prior | 1,024 | 0 | 0 | 0 | 1,884,448 |
| i32 | irregular | Slop | 1,490 | 269 | 243 | 272 | 1,789,552 |
| i32 | islands | Prior | 512 | 0 | 0 | 0 | 131,072 |
| i32 | islands | Slop | 512 | 0 | 0 | 0 | 131,072 |
| i32 | switch | Prior | 256 | 0 | 0 | 0 | 392,820 |
| i32 | switch | Slop | 257 | 0 | 0 | 1 | 394,312 |
| i32 | bands | Prior | 512 | 0 | 0 | 0 | 520,596 |
| i32 | bands | Slop | 513 | 0 | 0 | 2 | 520,584 |
| i32 | drift | Prior | 1,014 | 0 | 0 | 0 | 1,430,284 |
| i32 | drift | Slop | 1,019 | 0 | 0 | 5 | 1,430,252 |
| i32 | mixedHigh | Prior | 1 | 262,142 | 0 | 0 | 16 |
| i32 | mixedHigh | Slop | 1 | 262,142 | 0 | 0 | 16 |
| i32 | rotate | Prior | 1 | 262,142 | 0 | 0 | 16 |
| i32 | rotate | Slop | 1 | 262,142 | 0 | 0 | 16 |
| i32 | gaps | Prior | 4,121 | 255,957 | 0 | 0 | 49,476 |
| i32 | gaps | Slop | 1 | 258,022 | 4,120 | 0 | 16 |
| i32 | couple | Prior | 4,121 | 255,957 | 0 | 0 | 49,476 |
| i32 | couple | Slop | 3,091 | 255,445 | 2,060 | 3,090 | 37,104 |
| i32 | dense | Prior | 34,380 | 210,542 | 0 | 0 | 412,652 |
| i32 | dense | Slop | 1 | 227,763 | 34,379 | 0 | 16 |
| i32 | steps | Prior | 8,192 | 245,758 | 0 | 0 | 98,312 |
| i32 | steps | Slop | 8,192 | 245,758 | 0 | 0 | 98,312 |
| i32 | patches | Prior | 2,732 | 256,826 | 0 | 0 | 32,784 |
| i32 | patches | Slop | 2,552 | 256,799 | 495 | 510 | 30,672 |
| i32 | salt | Prior | 8,074 | 59,688 | 0 | 0 | 1,619,624 |
| i32 | salt | Slop | 1,646 | 230,260 | 29,199 | 1,596 | 21,476 |
| i32 | spray | Prior | 2,633 | 3,962 | 0 | 0 | 2,065,448 |
| i32 | spray | Slop | 19,478 | 136,168 | 72,026 | 16,995 | 431,552 |
| i32 | rare | Prior | 7,004 | 220,795 | 0 | 0 | 330,764 |
| i32 | rare | Slop | 108 | 253,952 | 7,927 | 107 | 2,120 |
| i32 | twins | Prior | 11,870 | 176,302 | 0 | 0 | 686,716 |
| i32 | twins | Slop | 13,788 | 237,067 | 3,930 | 13,615 | 169,144 |
| i64 | valid | Prior | 0 | 0 | 0 | 0 | 0 |
| i64 | valid | Slop | 0 | 0 | 0 | 0 | 0 |
| i64 | edges | Prior | 0 | 0 | 0 | 0 | 248,640 |
| i64 | edges | Slop | 0 | 0 | 0 | 0 | 248,640 |
| i64 | scattered | Prior | 1,025 | 0 | 0 | 0 | 2,092,700 |
| i64 | scattered | Slop | 1,641 | 0 | 113 | 536 | 2,089,276 |
| i64 | burst | Prior | 0 | 0 | 0 | 0 | 0 |
| i64 | burst | Slop | 0 | 0 | 0 | 0 | 0 |
| i64 | invalid | Prior | 0 | 0 | 0 | 0 | 0 |
| i64 | invalid | Slop | 0 | 0 | 0 | 0 | 0 |
| i64 | pulse | Prior | 0 | 0 | 0 | 0 | 16,384 |
| i64 | pulse | Slop | 0 | 0 | 0 | 0 | 16,384 |
| i64 | sparse | Prior | 1,025 | 0 | 0 | 0 | 2,026,248 |
| i64 | sparse | Slop | 1,132 | 0 | 5 | 102 | 2,018,244 |
| i64 | above | Prior | 0 | 0 | 0 | 0 | 0 |
| i64 | above | Slop | 0 | 0 | 0 | 0 | 0 |
| i64 | intervals | Prior | 0 | 0 | 0 | 0 | 340,080 |
| i64 | intervals | Slop | 0 | 0 | 0 | 0 | 340,080 |
| i64 | short | Prior | 0 | 0 | 0 | 0 | 599,184 |
| i64 | short | Slop | 0 | 0 | 0 | 0 | 599,184 |
| i64 | irregular | Prior | 1,024 | 0 | 0 | 0 | 1,884,448 |
| i64 | irregular | Slop | 2,783 | 1,619 | 1,027 | 1,059 | 1,518,284 |
| i64 | islands | Prior | 512 | 0 | 0 | 0 | 131,072 |
| i64 | islands | Slop | 512 | 0 | 0 | 0 | 131,072 |
| i64 | switch | Prior | 256 | 0 | 0 | 0 | 392,820 |
| i64 | switch | Slop | 415 | 0 | 33 | 134 | 542,100 |
| i64 | bands | Prior | 512 | 0 | 0 | 0 | 520,596 |
| i64 | bands | Slop | 668 | 0 | 47 | 220 | 519,856 |
| i64 | drift | Prior | 1,014 | 0 | 0 | 0 | 1,430,284 |
| i64 | drift | Slop | 1,522 | 0 | 119 | 471 | 1,423,396 |
| i64 | mixedHigh | Prior | 1 | 524,284 | 0 | 0 | 16 |
| i64 | mixedHigh | Slop | 1 | 524,284 | 0 | 0 | 16 |
| i64 | rotate | Prior | 1 | 524,284 | 0 | 0 | 16 |
| i64 | rotate | Slop | 1 | 524,284 | 0 | 0 | 16 |
| i64 | gaps | Prior | 4,121 | 516,038 | 0 | 0 | 32,988 |
| i64 | gaps | Slop | 1 | 520,164 | 4,120 | 0 | 16 |
| i64 | couple | Prior | 4,121 | 516,038 | 0 | 0 | 32,988 |
| i64 | couple | Slop | 3,091 | 516,040 | 2,060 | 3,090 | 24,744 |
| i64 | dense | Prior | 34,380 | 455,469 | 0 | 0 | 275,140 |
| i64 | dense | Slop | 1 | 489,905 | 34,379 | 0 | 16 |
| i64 | steps | Prior | 8,192 | 499,702 | 0 | 0 | 65,544 |
| i64 | steps | Slop | 8,192 | 499,702 | 0 | 0 | 65,544 |
| i64 | patches | Prior | 2,732 | 515,458 | 0 | 0 | 21,856 |
| i64 | patches | Slop | 2,529 | 515,511 | 858 | 838 | 20,272 |
| i64 | salt | Prior | 13,243 | 203,641 | 0 | 0 | 1,282,552 |
| i64 | salt | Slop | 744 | 490,939 | 31,107 | 736 | 8,968 |
| i64 | spray | Prior | 4,544 | 15,554 | 0 | 0 | 2,034,924 |
| i64 | spray | Slop | 11,019 | 394,548 | 105,205 | 10,540 | 98,112 |
| i64 | rare | Prior | 7,490 | 476,972 | 0 | 0 | 189,236 |
| i64 | rare | Slop | 42 | 516,045 | 8,062 | 41 | 724 |
| i64 | twins | Prior | 13,781 | 422,816 | 0 | 0 | 405,856 |
| i64 | twins | Slop | 11,855 | 492,029 | 8,104 | 11,818 | 96,576 |

## Generated code

Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the batch function. The last column compares the two normalized WebKit listings.

| Width | Program | Wasm bytes | V8 bytes | Open lines | Reserved lines | WebKit code |
| --- | --- | --- | --- | --- | --- | --- |
| i32 | Prior | 1723 | 2708 | 519 | 617 | different |
| i32 | C | 458 | 516 | 59 | 115 | different |
| i32 | Zig | 470 | 500 | 57 | 130 | different |
| i32 | C recent | 1496 | 2124 | 330 | 669 | different |
| i32 | C lanes | 1760 | 2572 | 382 | 786 | different |
| i32 | C resume | 1700 | 2836 | 372 | 714 | different |
| i32 | C sparse | 1870 | 2628 | 401 | 806 | different |
| i32 | Slop | 1893 | 3100 | 572 | 704 | different |
| i64 | Prior | 1663 | 2720 | 529 | 645 | different |
| i64 | C | 462 | 516 | 59 | 114 | different |
| i64 | Zig | 474 | 504 | 57 | 130 | different |
| i64 | C recent | 1503 | 2268 | 309 | 687 | different |
| i64 | C lanes | 1770 | 2780 | 401 | 786 | different |
| i64 | C resume | 1759 | 3176 | 382 | 735 | different |
| i64 | C sparse | 1923 | 2840 | 401 | 831 | different |
| i64 | Slop | 1845 | 3004 | 567 | 686 | different |

## Run records

Elapsed seconds include startup, preparation and checks. Timed seconds include only recorded calls. The [observer times](history/window-sparse/elapsed.json) are relative to each run.

| Run | Rounds | Calls | Zeros | Elapsed s | Timed s | Host samples | Warnings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [i32-retry.json](history/window-sparse/i32-retry.json) | 160 | 640 | 26 | 19.504 | 1.275 | 22 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-hit.json](history/window-sparse/i32-hit.json) | 160 | 640 | 27 | 19.266 | 1.203 | 22 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, memory_pressure_over_5pct |
| [i32-nest.json](history/window-sparse/i32-nest.json) | 160 | 640 | 40 | 18.900 | 1.133 | 21 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-loops-open.json](history/window-sparse/i32-loops-open.json) | 1248 | 7488 | 342 | 117.486 | 15.181 | 120 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-vectors-open.json](history/window-sparse/i32-vectors-open.json) | 1248 | 7488 | 496 | 155.268 | 13.097 | 158 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-loops-reserved.json](history/window-sparse/i32-loops-reserved.json) | 1248 | 7488 | 352 | 121.587 | 16.838 | 124 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-vectors-reserved.json](history/window-sparse/i32-vectors-reserved.json) | 1248 | 7488 | 413 | 119.007 | 14.466 | 122 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [i64-retry.json](history/window-sparse/i64-retry.json) | 160 | 640 | 0 | 31.123 | 1.448 | 34 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, memory_pressure_over_5pct |
| [i64-hit.json](history/window-sparse/i64-hit.json) | 160 | 640 | 0 | 31.055 | 1.434 | 34 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [i64-nest.json](history/window-sparse/i64-nest.json) | 160 | 640 | 0 | 31.305 | 1.378 | 34 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-loops-open.json](history/window-sparse/i64-loops-open.json) | 1248 | 7488 | 19 | 192.567 | 17.286 | 195 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-vectors-open.json](history/window-sparse/i64-vectors-open.json) | 1248 | 7488 | 20 | 193.524 | 16.863 | 196 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-loops-reserved.json](history/window-sparse/i64-loops-reserved.json) | 1248 | 7488 | 7 | 203.495 | 19.771 | 206 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-vectors-reserved.json](history/window-sparse/i64-vectors-reserved.json) | 1248 | 7488 | 10 | 284.158 | 19.003 | 287 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |

## Medians in milliseconds

The first six times come from the loops group and the second six come from the vectors group. Slop B is the duplicate in each group. Gap is the larger difference between copies. Zero marks a zero-duration sample in either group.

### i32 on Node v26.14.0

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | Prior | C | C resume | C sparse | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.422 | 1.441 | 2.169 | 1.725 | 1.598 | 1.440 | 1.505 | 1.494 | 2.466 | 1.660 | 1.773 | 1.530 | 0.025 |  |
| valid | open | reverse | 1.488 | 1.496 | 2.320 | 1.815 | 1.729 | 1.526 | 1.416 | 1.424 | 2.294 | 1.601 | 1.716 | 1.442 | 0.038 |  |
| valid | reserved | forward | 1.419 | 1.452 | 2.237 | 1.731 | 1.642 | 1.490 | 1.464 | 1.437 | 2.370 | 1.641 | 1.748 | 1.440 | 0.071 |  |
| valid | reserved | reverse | 1.694 | 1.654 | 2.466 | 1.815 | 1.833 | 1.563 | 1.421 | 1.406 | 2.325 | 1.571 | 1.718 | 1.421 | 0.131 |  |
| edges | open | forward | 1.752 | 1.727 | 2.334 | 2.060 | 1.947 | 1.753 | 1.800 | 1.797 | 2.504 | 2.054 | 2.158 | 1.829 | 0.028 |  |
| edges | open | reverse | 1.746 | 1.772 | 2.314 | 2.085 | 2.019 | 1.786 | 1.731 | 1.743 | 2.379 | 1.932 | 2.034 | 1.722 | 0.040 |  |
| edges | reserved | forward | 1.731 | 1.718 | 2.292 | 2.036 | 1.979 | 1.774 | 1.733 | 1.754 | 2.460 | 1.990 | 2.099 | 1.739 | 0.043 |  |
| edges | reserved | reverse | 1.754 | 1.756 | 2.349 | 2.068 | 1.983 | 1.746 | 1.739 | 1.752 | 2.458 | 1.928 | 2.052 | 1.744 | 0.008 |  |
| scattered | open | forward | 2.553 | 2.537 | 5.756 | 2.933 | 2.953 | 2.584 | 2.725 | 2.695 | 6.155 | 3.124 | 3.111 | 2.679 | 0.046 |  |
| scattered | open | reverse | 2.579 | 2.607 | 5.796 | 3.022 | 2.982 | 2.629 | 2.564 | 2.546 | 5.794 | 2.937 | 2.923 | 2.571 | 0.051 |  |
| scattered | reserved | forward | 2.561 | 2.572 | 5.754 | 2.978 | 2.902 | 2.571 | 2.599 | 2.625 | 5.795 | 2.972 | 2.998 | 2.597 | 0.011 |  |
| scattered | reserved | reverse | 2.561 | 2.560 | 5.773 | 2.918 | 2.970 | 2.569 | 2.541 | 2.515 | 5.766 | 2.903 | 2.909 | 2.545 | 0.008 |  |
| burst | open | forward | 1.435 | 1.442 | 2.190 | 1.716 | 1.608 | 1.428 | 1.509 | 1.490 | 2.513 | 1.647 | 1.810 | 1.491 | 0.019 |  |
| burst | open | reverse | 1.438 | 1.435 | 2.197 | 1.737 | 1.603 | 1.438 | 1.419 | 1.451 | 2.342 | 1.587 | 1.714 | 1.422 | 0.003 |  |
| burst | reserved | forward | 1.429 | 1.426 | 2.197 | 1.713 | 1.665 | 1.431 | 1.427 | 1.436 | 2.362 | 1.612 | 1.735 | 1.434 | 0.008 |  |
| burst | reserved | reverse | 1.474 | 1.473 | 2.257 | 1.772 | 1.639 | 1.469 | 1.426 | 1.436 | 2.404 | 1.626 | 1.706 | 1.415 | 0.011 |  |
| invalid | open | forward | 0.436 | 0.460 | 1.137 | 0.479 | 0.475 | 0.464 | 0.472 | 0.493 | 1.385 | 0.488 | 0.501 | 0.479 | 0.028 |  |
| invalid | open | reverse | 0.452 | 0.453 | 1.149 | 0.482 | 0.478 | 0.460 | 0.456 | 0.469 | 1.267 | 0.470 | 0.479 | 0.472 | 0.016 |  |
| invalid | reserved | forward | 0.452 | 0.449 | 1.132 | 0.475 | 0.461 | 0.458 | 0.468 | 0.490 | 1.316 | 0.515 | 0.483 | 0.473 | 0.006 |  |
| invalid | reserved | reverse | 0.464 | 0.467 | 1.184 | 0.517 | 0.479 | 0.473 | 0.448 | 0.459 | 1.260 | 0.463 | 0.473 | 0.466 | 0.018 |  |
| pulse | open | forward | 1.456 | 1.463 | 2.195 | 1.751 | 1.631 | 1.476 | 1.553 | 1.506 | 2.409 | 1.708 | 1.852 | 1.534 | 0.021 |  |
| pulse | open | reverse | 1.545 | 1.553 | 2.241 | 1.806 | 1.698 | 1.553 | 1.439 | 1.447 | 2.373 | 1.622 | 1.742 | 1.475 | 0.036 |  |
| pulse | reserved | forward | 1.465 | 1.473 | 2.274 | 1.756 | 1.664 | 1.462 | 1.453 | 1.467 | 2.262 | 1.682 | 1.803 | 1.452 | 0.003 |  |
| pulse | reserved | reverse | 1.502 | 1.495 | 2.255 | 1.808 | 1.668 | 1.484 | 1.454 | 1.437 | 2.383 | 1.617 | 1.751 | 1.444 | 0.017 |  |
| sparse | open | forward | 2.560 | 2.562 | 3.095 | 2.989 | 2.982 | 2.514 | 2.694 | 2.656 | 3.437 | 3.191 | 3.187 | 2.686 | 0.047 |  |
| sparse | open | reverse | 2.843 | 2.628 | 3.181 | 3.194 | 2.996 | 2.726 | 2.532 | 2.509 | 3.239 | 2.965 | 2.963 | 2.529 | 0.117 |  |
| sparse | reserved | forward | 2.558 | 2.582 | 3.156 | 3.018 | 2.964 | 2.546 | 2.548 | 2.595 | 3.303 | 2.987 | 2.978 | 2.607 | 0.059 |  |
| sparse | reserved | reverse | 2.608 | 2.609 | 3.176 | 3.052 | 3.093 | 2.612 | 2.526 | 2.503 | 3.373 | 2.949 | 2.939 | 2.545 | 0.019 |  |
| above | open | forward | 0.453 | 0.453 | 1.152 | 0.496 | 0.473 | 0.463 | 0.502 | 0.510 | 1.344 | 0.519 | 0.493 | 0.470 | 0.032 |  |
| above | open | reverse | 0.451 | 0.446 | 1.206 | 0.470 | 0.472 | 0.453 | 0.444 | 0.439 | 1.268 | 0.450 | 0.459 | 0.447 | 0.003 |  |
| above | reserved | forward | 0.450 | 0.448 | 1.164 | 0.486 | 0.466 | 0.463 | 0.488 | 0.467 | 1.278 | 0.486 | 0.497 | 0.487 | 0.013 |  |
| above | reserved | reverse | 0.510 | 0.484 | 1.176 | 0.519 | 0.482 | 0.503 | 0.475 | 0.476 | 1.245 | 0.486 | 0.473 | 0.471 | 0.007 |  |
| intervals | open | forward | 1.612 | 1.642 | 2.185 | 1.817 | 1.832 | 1.635 | 1.742 | 1.729 | 2.375 | 1.954 | 1.838 | 1.815 | 0.073 |  |
| intervals | open | reverse | 1.761 | 1.731 | 2.224 | 1.870 | 1.864 | 1.659 | 1.620 | 1.617 | 2.191 | 1.785 | 1.794 | 1.602 | 0.102 |  |
| intervals | reserved | forward | 1.641 | 1.642 | 2.211 | 1.849 | 1.903 | 1.646 | 1.661 | 1.672 | 2.227 | 1.903 | 1.840 | 1.671 | 0.010 |  |
| intervals | reserved | reverse | 1.656 | 1.624 | 2.223 | 1.795 | 1.842 | 1.620 | 1.616 | 1.597 | 2.183 | 1.804 | 1.785 | 1.624 | 0.035 |  |
| short | open | forward | 2.013 | 2.009 | 2.232 | 2.316 | 2.340 | 2.013 | 2.143 | 2.126 | 2.386 | 2.494 | 2.411 | 2.106 | 0.037 |  |
| short | open | reverse | 2.175 | 2.130 | 2.354 | 2.410 | 2.427 | 2.096 | 2.014 | 2.014 | 2.233 | 2.329 | 2.298 | 2.020 | 0.079 |  |
| short | reserved | forward | 2.050 | 2.053 | 2.279 | 2.326 | 2.394 | 2.049 | 2.071 | 2.045 | 2.294 | 2.375 | 2.313 | 2.060 | 0.011 |  |
| short | reserved | reverse | 2.033 | 2.028 | 2.259 | 2.357 | 2.377 | 2.040 | 2.020 | 2.020 | 2.224 | 2.362 | 2.270 | 2.013 | 0.007 |  |
| irregular | open | forward | 2.837 | 2.842 | 2.965 | 3.098 | 3.136 | 2.853 | 3.070 | 3.031 | 3.291 | 3.364 | 3.357 | 3.102 | 0.032 |  |
| irregular | open | reverse | 2.970 | 2.957 | 3.107 | 3.217 | 3.243 | 2.965 | 2.841 | 2.814 | 3.025 | 3.120 | 3.123 | 2.856 | 0.015 |  |
| irregular | reserved | forward | 2.885 | 2.898 | 2.986 | 3.128 | 3.150 | 2.888 | 2.888 | 2.902 | 3.094 | 3.159 | 3.136 | 2.941 | 0.054 |  |
| irregular | reserved | reverse | 2.863 | 2.863 | 2.944 | 3.138 | 3.172 | 2.862 | 2.853 | 2.836 | 3.035 | 3.125 | 3.130 | 2.849 | 0.003 |  |
| islands | open | forward | 1.502 | 1.514 | 2.193 | 1.813 | 1.688 | 1.506 | 1.602 | 1.597 | 2.464 | 1.785 | 1.914 | 1.604 | 0.004 |  |
| islands | open | reverse | 1.804 | 1.783 | 2.595 | 2.152 | 1.993 | 1.805 | 1.488 | 1.489 | 2.359 | 1.675 | 1.784 | 1.494 | 0.006 |  |
| islands | reserved | forward | 1.523 | 1.515 | 2.200 | 1.916 | 1.700 | 1.546 | 1.534 | 1.532 | 2.389 | 1.708 | 1.822 | 1.527 | 0.023 |  |
| islands | reserved | reverse | 1.545 | 1.538 | 2.276 | 1.819 | 1.727 | 1.534 | 1.520 | 1.516 | 2.374 | 1.679 | 1.796 | 1.520 | 0.011 |  |
| switch | open | forward | 1.640 | 1.698 | 2.280 | 1.847 | 1.884 | 1.633 | 1.759 | 1.727 | 2.419 | 1.995 | 1.986 | 1.765 | 0.007 |  |
| switch | open | reverse | 1.715 | 1.721 | 2.347 | 1.933 | 1.954 | 1.756 | 1.655 | 1.672 | 2.273 | 1.884 | 1.856 | 1.688 | 0.041 |  |
| switch | reserved | forward | 1.649 | 1.648 | 2.248 | 1.853 | 1.885 | 1.652 | 1.657 | 1.687 | 2.339 | 1.950 | 1.904 | 1.679 | 0.022 |  |
| switch | reserved | reverse | 1.654 | 1.681 | 2.251 | 1.877 | 1.887 | 1.651 | 1.667 | 1.679 | 2.289 | 1.898 | 1.876 | 1.676 | 0.009 |  |
| bands | open | forward | 1.716 | 1.737 | 2.806 | 2.143 | 2.131 | 1.711 | 1.804 | 1.827 | 3.167 | 2.009 | 2.260 | 1.802 | 0.005 |  |
| bands | open | reverse | 1.807 | 1.777 | 2.990 | 2.251 | 2.166 | 1.858 | 1.732 | 1.716 | 2.986 | 1.990 | 2.146 | 1.722 | 0.051 |  |
| bands | reserved | forward | 1.734 | 1.707 | 2.856 | 2.130 | 2.085 | 1.713 | 1.752 | 1.747 | 2.996 | 2.001 | 2.173 | 1.767 | 0.021 |  |
| bands | reserved | reverse | 1.734 | 1.726 | 2.838 | 2.110 | 2.104 | 1.735 | 1.731 | 1.715 | 3.049 | 1.910 | 2.152 | 1.717 | 0.014 |  |
| drift | open | forward | 2.196 | 2.203 | 3.899 | 2.602 | 2.634 | 2.211 | 2.282 | 2.285 | 4.307 | 2.649 | 2.724 | 2.281 | 0.015 |  |
| drift | open | reverse | 2.281 | 2.295 | 4.069 | 2.813 | 2.704 | 2.289 | 2.212 | 2.194 | 4.069 | 2.510 | 2.590 | 2.214 | 0.008 |  |
| drift | reserved | forward | 2.200 | 2.204 | 3.920 | 2.607 | 2.571 | 2.193 | 2.256 | 2.247 | 4.180 | 2.532 | 2.684 | 2.240 | 0.016 |  |
| drift | reserved | reverse | 2.189 | 2.199 | 3.929 | 2.658 | 2.601 | 2.185 | 2.182 | 2.204 | 4.107 | 2.514 | 2.623 | 2.193 | 0.011 |  |
| mixedHigh | open | forward | 0.466 | 0.454 | 1.215 | 2.944 | 0.557 | 0.448 | 0.421 | 0.422 | 1.300 | 0.464 | 0.671 | 0.427 | 0.018 |  |
| mixedHigh | open | reverse | 0.431 | 0.422 | 1.175 | 2.998 | 0.571 | 0.426 | 0.427 | 0.436 | 1.252 | 0.465 | 0.652 | 0.436 | 0.009 |  |
| mixedHigh | reserved | forward | 0.436 | 0.421 | 1.141 | 2.896 | 0.555 | 0.439 | 0.430 | 0.422 | 1.292 | 0.469 | 0.658 | 0.441 | 0.011 |  |
| mixedHigh | reserved | reverse | 0.443 | 0.445 | 1.134 | 2.888 | 0.540 | 0.409 | 0.435 | 0.434 | 1.244 | 0.475 | 0.673 | 0.417 | 0.033 |  |
| rotate | open | forward | 0.404 | 0.422 | 1.239 | 3.251 | 0.614 | 0.468 | 0.489 | 0.463 | 1.406 | 0.515 | 0.666 | 0.454 | 0.064 |  |
| rotate | open | reverse | 0.431 | 0.456 | 1.188 | 3.183 | 0.627 | 0.432 | 0.421 | 0.416 | 1.256 | 0.459 | 0.657 | 0.425 | 0.004 |  |
| rotate | reserved | forward | 0.427 | 0.431 | 1.128 | 2.881 | 0.554 | 0.431 | 0.424 | 0.428 | 1.291 | 0.470 | 0.674 | 0.449 | 0.025 |  |
| rotate | reserved | reverse | 0.410 | 0.445 | 1.155 | 2.938 | 0.565 | 0.428 | 0.454 | 0.460 | 1.268 | 0.483 | 0.662 | 0.453 | 0.017 |  |
| gaps | open | forward | 0.404 | 0.449 | 1.158 | 3.665 | 3.265 | 0.408 | 0.441 | 0.521 | 1.463 | 0.591 | 0.784 | 0.462 | 0.022 |  |
| gaps | open | reverse | 0.421 | 0.447 | 1.169 | 3.598 | 3.252 | 0.422 | 0.459 | 0.493 | 1.379 | 0.523 | 0.678 | 0.444 | 0.015 |  |
| gaps | reserved | forward | 0.436 | 0.479 | 1.155 | 3.639 | 3.267 | 0.447 | 0.405 | 0.486 | 1.310 | 0.546 | 0.714 | 0.438 | 0.033 |  |
| gaps | reserved | reverse | 0.536 | 0.525 | 1.280 | 4.142 | 3.912 | 0.498 | 0.453 | 0.505 | 1.273 | 0.541 | 0.697 | 0.438 | 0.038 |  |
| couple | open | forward | 0.444 | 0.463 | 1.165 | 3.674 | 3.290 | 0.454 | 0.544 | 0.560 | 1.434 | 0.604 | 0.837 | 0.529 | 0.014 |  |
| couple | open | reverse | 0.477 | 0.461 | 1.165 | 3.638 | 3.253 | 0.456 | 0.483 | 0.467 | 1.280 | 0.524 | 0.751 | 0.516 | 0.034 |  |
| couple | reserved | forward | 0.486 | 0.489 | 1.162 | 3.635 | 3.285 | 0.483 | 0.463 | 0.503 | 1.381 | 0.543 | 0.771 | 0.531 | 0.068 |  |
| couple | reserved | reverse | 0.521 | 0.521 | 1.221 | 3.998 | 3.637 | 0.501 | 0.478 | 0.487 | 1.291 | 0.540 | 0.770 | 0.466 | 0.020 |  |
| dense | open | forward | 0.489 | 1.075 | 1.224 | 3.455 | 3.483 | 0.502 | 0.547 | 1.232 | 1.483 | 1.340 | 0.785 | 0.552 | 0.013 |  |
| dense | open | reverse | 0.501 | 1.058 | 1.240 | 3.472 | 3.427 | 0.507 | 0.506 | 1.081 | 1.276 | 1.185 | 0.675 | 0.486 | 0.020 |  |
| dense | reserved | forward | 0.498 | 1.080 | 1.230 | 3.440 | 3.407 | 0.508 | 0.478 | 1.098 | 1.321 | 1.209 | 0.679 | 0.481 | 0.010 |  |
| dense | reserved | reverse | 0.533 | 1.117 | 1.267 | 3.569 | 3.535 | 0.538 | 0.525 | 1.082 | 1.286 | 1.193 | 0.685 | 0.513 | 0.012 |  |
| steps | open | forward | 0.543 | 0.536 | 1.251 | 3.614 | 3.261 | 0.542 | 0.582 | 0.568 | 1.524 | 0.654 | 0.892 | 0.607 | 0.025 |  |
| steps | open | reverse | 0.550 | 0.549 | 1.232 | 3.566 | 3.334 | 0.540 | 0.561 | 0.559 | 1.372 | 0.615 | 0.836 | 0.543 | 0.018 |  |
| steps | reserved | forward | 0.558 | 0.560 | 1.238 | 3.590 | 3.262 | 0.556 | 0.549 | 0.555 | 1.429 | 0.660 | 0.846 | 0.547 | 0.002 |  |
| steps | reserved | reverse | 0.582 | 0.592 | 1.361 | 3.921 | 3.466 | 0.573 | 0.555 | 0.551 | 1.370 | 0.609 | 0.824 | 0.549 | 0.009 |  |
| patches | open | forward | 0.469 | 0.476 | 1.186 | 3.643 | 3.019 | 0.480 | 0.514 | 0.525 | 1.348 | 0.565 | 0.778 | 0.520 | 0.011 |  |
| patches | open | reverse | 0.508 | 0.493 | 1.181 | 3.642 | 2.991 | 0.493 | 0.500 | 0.507 | 1.322 | 0.545 | 0.750 | 0.501 | 0.016 |  |
| patches | reserved | forward | 0.516 | 0.527 | 1.203 | 3.630 | 3.068 | 0.519 | 0.475 | 0.488 | 1.310 | 0.537 | 0.732 | 0.478 | 0.003 |  |
| patches | reserved | reverse | 0.561 | 0.559 | 1.320 | 3.952 | 3.293 | 0.559 | 0.516 | 0.523 | 1.303 | 0.536 | 0.762 | 0.532 | 0.016 |  |
| salt | open | forward | 0.793 | 2.872 | 1.376 | 3.529 | 3.460 | 0.797 | 0.898 | 3.068 | 1.592 | 3.217 | 1.107 | 0.853 | 0.045 |  |
| salt | open | reverse | 0.811 | 2.850 | 1.382 | 3.521 | 3.581 | 0.804 | 0.793 | 2.877 | 1.552 | 2.985 | 1.010 | 0.816 | 0.023 |  |
| salt | reserved | forward | 0.802 | 2.826 | 1.356 | 3.482 | 3.405 | 0.800 | 0.777 | 2.793 | 1.474 | 2.867 | 0.990 | 0.786 | 0.008 |  |
| salt | reserved | reverse | 0.910 | 3.373 | 1.634 | 4.043 | 3.999 | 0.926 | 0.819 | 2.848 | 1.495 | 2.909 | 1.008 | 0.821 | 0.017 |  |
| spray | open | forward | 2.336 | 3.097 | 2.065 | 3.311 | 3.284 | 2.346 | 2.399 | 3.206 | 2.238 | 3.355 | 2.500 | 2.391 | 0.009 |  |
| spray | open | reverse | 2.312 | 3.094 | 2.061 | 3.248 | 3.235 | 2.284 | 2.352 | 3.110 | 2.202 | 3.262 | 2.417 | 2.328 | 0.028 |  |
| spray | reserved | forward | 2.308 | 3.132 | 2.079 | 3.233 | 3.301 | 2.352 | 2.292 | 3.055 | 2.184 | 3.226 | 2.421 | 2.299 | 0.045 |  |
| spray | reserved | reverse | 2.656 | 3.408 | 2.327 | 3.990 | 3.905 | 2.624 | 2.337 | 3.067 | 2.185 | 3.270 | 2.431 | 2.335 | 0.032 |  |
| rare | open | forward | 0.484 | 0.949 | 1.173 | 3.644 | 3.234 | 0.501 | 0.491 | 0.969 | 1.361 | 1.045 | 0.758 | 0.501 | 0.017 |  |
| rare | open | reverse | 0.501 | 0.958 | 1.177 | 3.585 | 3.214 | 0.513 | 0.497 | 0.962 | 1.360 | 1.036 | 0.769 | 0.537 | 0.040 |  |
| rare | reserved | forward | 0.500 | 0.969 | 1.194 | 3.602 | 3.243 | 0.528 | 0.470 | 0.926 | 1.294 | 0.986 | 0.700 | 0.461 | 0.028 |  |
| rare | reserved | reverse | 0.555 | 1.130 | 1.318 | 3.785 | 3.483 | 0.598 | 0.530 | 1.018 | 1.346 | 1.038 | 0.743 | 0.537 | 0.043 |  |
| twins | open | forward | 0.809 | 1.501 | 1.248 | 3.522 | 3.447 | 0.815 | 0.838 | 1.546 | 1.414 | 1.620 | 1.093 | 0.832 | 0.006 |  |
| twins | open | reverse | 0.829 | 1.498 | 1.260 | 3.557 | 3.433 | 0.827 | 0.834 | 1.540 | 1.388 | 1.599 | 1.085 | 0.833 | 0.002 |  |
| twins | reserved | forward | 0.826 | 1.514 | 1.270 | 3.623 | 3.474 | 0.834 | 0.791 | 1.504 | 1.362 | 1.588 | 1.075 | 0.792 | 0.008 |  |
| twins | reserved | reverse | 0.997 | 1.826 | 1.391 | 3.982 | 4.401 | 1.013 | 0.826 | 1.516 | 1.383 | 1.596 | 1.087 | 0.818 | 0.017 |  |

### i32 on Chromium 159.0.8154.58

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | Prior | C | C resume | C sparse | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.450 | 1.450 | 2.200 | 1.700 | 1.800 | 1.400 | 1.500 | 1.450 | 2.400 | 1.800 | 1.750 | 1.500 | 0.050 |  |
| valid | open | reverse | 1.500 | 1.450 | 2.200 | 1.700 | 1.750 | 1.400 | 1.500 | 1.500 | 2.250 | 1.800 | 1.850 | 1.450 | 0.100 |  |
| valid | reserved | forward | 1.500 | 1.400 | 2.200 | 1.700 | 1.800 | 1.450 | 1.500 | 1.450 | 2.300 | 1.800 | 1.700 | 1.500 | 0.050 |  |
| valid | reserved | reverse | 1.500 | 1.500 | 2.350 | 1.900 | 1.850 | 1.500 | 1.400 | 1.450 | 2.300 | 1.750 | 1.750 | 1.500 | 0.100 |  |
| edges | open | forward | 1.800 | 1.800 | 2.300 | 2.100 | 2.100 | 1.750 | 1.800 | 1.850 | 2.500 | 2.200 | 2.100 | 1.800 | 0.050 |  |
| edges | open | reverse | 1.800 | 1.700 | 2.300 | 2.000 | 2.100 | 1.800 | 1.850 | 1.800 | 2.400 | 2.150 | 2.100 | 1.750 | 0.100 |  |
| edges | reserved | forward | 1.800 | 1.800 | 2.300 | 2.050 | 2.100 | 1.800 | 1.800 | 1.800 | 2.450 | 2.050 | 2.100 | 1.800 | 0.000 |  |
| edges | reserved | reverse | 1.850 | 1.900 | 2.400 | 2.100 | 2.200 | 1.900 | 1.800 | 1.800 | 2.450 | 2.100 | 2.000 | 1.800 | 0.050 |  |
| scattered | open | forward | 2.600 | 2.600 | 5.800 | 3.000 | 3.000 | 2.700 | 2.700 | 2.650 | 6.000 | 3.150 | 3.050 | 2.700 | 0.100 |  |
| scattered | open | reverse | 2.600 | 2.600 | 5.750 | 2.900 | 2.900 | 2.600 | 2.850 | 2.900 | 6.650 | 3.250 | 3.050 | 2.750 | 0.100 |  |
| scattered | reserved | forward | 2.600 | 2.600 | 5.750 | 3.050 | 2.900 | 2.600 | 2.600 | 2.600 | 5.850 | 3.100 | 2.950 | 2.650 | 0.050 |  |
| scattered | reserved | reverse | 2.700 | 2.750 | 5.950 | 3.100 | 3.100 | 2.750 | 2.600 | 2.600 | 6.000 | 3.100 | 3.050 | 2.650 | 0.050 |  |
| burst | open | forward | 1.500 | 1.450 | 2.150 | 1.700 | 1.800 | 1.500 | 1.500 | 1.500 | 2.500 | 1.850 | 1.800 | 1.500 | 0.000 |  |
| burst | open | reverse | 1.450 | 1.450 | 2.150 | 1.700 | 1.750 | 1.500 | 1.400 | 1.500 | 2.250 | 1.800 | 1.800 | 1.500 | 0.100 |  |
| burst | reserved | forward | 1.500 | 1.500 | 2.100 | 1.700 | 1.800 | 1.500 | 1.450 | 1.500 | 2.250 | 1.800 | 1.800 | 1.500 | 0.050 |  |
| burst | reserved | reverse | 1.500 | 1.500 | 2.250 | 1.800 | 1.800 | 1.550 | 1.500 | 1.500 | 2.250 | 1.800 | 1.750 | 1.500 | 0.050 |  |
| invalid | open | forward | 0.450 | 0.450 | 1.100 | 0.500 | 0.500 | 0.500 | 0.400 | 0.500 | 1.350 | 0.450 | 0.450 | 0.500 | 0.100 |  |
| invalid | open | reverse | 0.400 | 0.400 | 1.200 | 0.500 | 0.500 | 0.500 | 0.450 | 0.500 | 1.300 | 0.500 | 0.500 | 0.450 | 0.100 |  |
| invalid | reserved | forward | 0.500 | 0.450 | 1.200 | 0.400 | 0.500 | 0.500 | 0.400 | 0.450 | 1.200 | 0.450 | 0.450 | 0.400 | 0.000 |  |
| invalid | reserved | reverse | 0.500 | 0.450 | 1.200 | 0.450 | 0.450 | 0.500 | 0.500 | 0.500 | 1.300 | 0.500 | 0.500 | 0.400 | 0.100 |  |
| pulse | open | forward | 1.500 | 1.500 | 2.200 | 1.800 | 1.800 | 1.500 | 1.550 | 1.550 | 2.500 | 1.900 | 1.800 | 1.600 | 0.050 |  |
| pulse | open | reverse | 1.600 | 1.500 | 2.250 | 1.750 | 1.750 | 1.500 | 1.500 | 1.550 | 2.300 | 1.850 | 1.800 | 1.500 | 0.100 |  |
| pulse | reserved | forward | 1.450 | 1.500 | 2.150 | 1.700 | 1.700 | 1.500 | 1.500 | 1.450 | 2.350 | 1.800 | 1.700 | 1.500 | 0.050 |  |
| pulse | reserved | reverse | 1.500 | 1.500 | 2.150 | 1.750 | 1.800 | 1.500 | 1.650 | 1.700 | 2.550 | 1.900 | 1.900 | 1.600 | 0.050 |  |
| sparse | open | forward | 2.550 | 2.550 | 3.100 | 3.000 | 3.000 | 2.600 | 2.700 | 2.700 | 3.500 | 3.200 | 3.100 | 2.700 | 0.050 |  |
| sparse | open | reverse | 2.500 | 2.500 | 3.100 | 2.950 | 2.900 | 2.550 | 2.700 | 2.700 | 3.550 | 3.300 | 3.150 | 2.800 | 0.100 |  |
| sparse | reserved | forward | 2.600 | 2.600 | 3.100 | 3.000 | 3.000 | 2.550 | 2.550 | 2.500 | 3.200 | 3.100 | 2.950 | 2.500 | 0.050 |  |
| sparse | reserved | reverse | 2.600 | 2.600 | 3.100 | 3.000 | 3.000 | 2.650 | 2.550 | 2.650 | 3.400 | 3.150 | 3.050 | 2.600 | 0.050 |  |
| above | open | forward | 0.500 | 0.400 | 1.200 | 0.500 | 0.500 | 0.450 | 0.450 | 0.500 | 1.300 | 0.400 | 0.400 | 0.400 | 0.050 |  |
| above | open | reverse | 0.500 | 0.500 | 1.200 | 0.400 | 0.400 | 0.500 | 0.500 | 0.400 | 1.250 | 0.400 | 0.400 | 0.500 | 0.000 |  |
| above | reserved | forward | 0.450 | 0.500 | 1.150 | 0.500 | 0.450 | 0.500 | 0.450 | 0.450 | 1.300 | 0.500 | 0.500 | 0.400 | 0.050 |  |
| above | reserved | reverse | 0.450 | 0.450 | 1.150 | 0.500 | 0.500 | 0.500 | 0.550 | 0.500 | 1.500 | 0.500 | 0.600 | 0.550 | 0.050 |  |
| intervals | open | forward | 1.600 | 1.600 | 2.200 | 1.900 | 1.850 | 1.600 | 1.600 | 1.600 | 2.250 | 2.050 | 1.900 | 1.600 | 0.000 |  |
| intervals | open | reverse | 1.600 | 1.600 | 2.200 | 1.900 | 1.850 | 1.600 | 1.750 | 1.800 | 2.400 | 2.150 | 2.100 | 1.700 | 0.050 |  |
| intervals | reserved | forward | 1.600 | 1.600 | 2.200 | 1.900 | 1.900 | 1.650 | 1.600 | 1.500 | 2.100 | 1.950 | 1.800 | 1.600 | 0.050 |  |
| intervals | reserved | reverse | 1.600 | 1.700 | 2.200 | 1.900 | 1.900 | 1.650 | 1.600 | 1.600 | 2.200 | 2.050 | 1.800 | 1.600 | 0.050 |  |
| short | open | forward | 2.000 | 2.100 | 2.300 | 2.300 | 2.250 | 2.000 | 2.100 | 2.150 | 2.400 | 2.550 | 2.450 | 2.350 | 0.250 |  |
| short | open | reverse | 1.950 | 2.000 | 2.150 | 2.400 | 2.300 | 2.000 | 2.050 | 2.000 | 2.300 | 2.450 | 2.350 | 2.000 | 0.050 |  |
| short | reserved | forward | 2.000 | 2.100 | 2.300 | 2.400 | 2.400 | 2.050 | 2.100 | 2.050 | 2.200 | 2.400 | 2.350 | 2.000 | 0.100 |  |
| short | reserved | reverse | 2.150 | 2.150 | 2.350 | 2.550 | 2.400 | 2.300 | 2.000 | 2.100 | 2.250 | 2.450 | 2.300 | 2.150 | 0.150 |  |
| irregular | open | forward | 2.900 | 2.900 | 3.100 | 3.100 | 3.200 | 2.900 | 3.000 | 3.050 | 3.200 | 3.350 | 3.200 | 3.050 | 0.050 |  |
| irregular | open | reverse | 2.800 | 2.850 | 2.950 | 3.100 | 3.100 | 2.850 | 2.950 | 3.000 | 3.100 | 3.200 | 3.300 | 2.950 | 0.050 |  |
| irregular | reserved | forward | 2.800 | 2.900 | 3.000 | 3.100 | 3.100 | 2.900 | 2.900 | 2.950 | 3.000 | 3.250 | 3.200 | 3.250 | 0.350 |  |
| irregular | reserved | reverse | 2.900 | 3.000 | 3.100 | 3.150 | 3.200 | 3.050 | 2.900 | 2.900 | 3.100 | 3.200 | 3.150 | 2.900 | 0.150 |  |
| islands | open | forward | 1.500 | 1.500 | 2.200 | 1.900 | 1.800 | 1.550 | 1.700 | 1.600 | 2.400 | 2.050 | 1.900 | 1.650 | 0.050 |  |
| islands | open | reverse | 1.600 | 1.600 | 2.150 | 1.800 | 1.900 | 1.500 | 1.550 | 1.600 | 2.350 | 1.900 | 1.800 | 1.600 | 0.100 |  |
| islands | reserved | forward | 1.600 | 1.600 | 2.150 | 1.900 | 1.900 | 1.550 | 1.500 | 1.600 | 2.300 | 1.800 | 1.800 | 1.500 | 0.050 |  |
| islands | reserved | reverse | 1.600 | 1.600 | 2.200 | 1.900 | 1.900 | 1.600 | 1.600 | 1.550 | 2.350 | 1.850 | 1.850 | 1.550 | 0.050 |  |
| switch | open | forward | 1.600 | 1.600 | 2.300 | 1.900 | 1.800 | 1.600 | 1.700 | 1.700 | 2.400 | 2.050 | 2.000 | 1.600 | 0.100 |  |
| switch | open | reverse | 1.650 | 1.600 | 2.200 | 1.950 | 1.900 | 1.650 | 1.700 | 1.700 | 2.300 | 2.000 | 1.900 | 1.700 | 0.000 |  |
| switch | reserved | forward | 1.600 | 1.600 | 2.300 | 1.950 | 1.900 | 1.600 | 1.700 | 1.600 | 2.300 | 2.000 | 1.900 | 1.600 | 0.100 |  |
| switch | reserved | reverse | 1.700 | 1.700 | 2.350 | 2.000 | 1.900 | 1.700 | 1.550 | 1.700 | 2.300 | 2.000 | 1.900 | 1.700 | 0.150 |  |
| bands | open | forward | 1.700 | 1.700 | 2.800 | 2.000 | 2.200 | 1.800 | 1.800 | 1.800 | 3.100 | 2.200 | 2.100 | 1.900 | 0.100 |  |
| bands | open | reverse | 1.700 | 1.700 | 2.800 | 2.000 | 2.250 | 1.800 | 1.900 | 1.800 | 3.100 | 2.300 | 2.250 | 1.800 | 0.100 |  |
| bands | reserved | forward | 1.800 | 1.800 | 2.900 | 2.100 | 2.250 | 1.800 | 1.800 | 1.800 | 3.050 | 2.100 | 2.050 | 1.700 | 0.100 |  |
| bands | reserved | reverse | 1.750 | 1.800 | 2.850 | 2.050 | 2.250 | 1.800 | 1.800 | 1.800 | 3.100 | 2.200 | 2.150 | 1.800 | 0.050 |  |
| drift | open | forward | 2.200 | 2.250 | 3.900 | 2.500 | 2.700 | 2.300 | 2.300 | 2.300 | 4.250 | 2.800 | 2.600 | 2.300 | 0.100 |  |
| drift | open | reverse | 2.200 | 2.200 | 3.900 | 2.600 | 2.650 | 2.200 | 2.350 | 2.400 | 4.300 | 2.800 | 2.700 | 2.350 | 0.000 |  |
| drift | reserved | forward | 2.200 | 2.300 | 4.050 | 2.650 | 2.650 | 2.300 | 2.200 | 2.250 | 4.250 | 2.700 | 2.650 | 2.250 | 0.100 |  |
| drift | reserved | reverse | 2.300 | 2.200 | 3.950 | 2.600 | 2.700 | 2.300 | 2.300 | 2.200 | 4.000 | 2.700 | 2.600 | 2.250 | 0.050 |  |
| mixedHigh | open | forward | 0.400 | 0.500 | 1.100 | 2.900 | 0.550 | 0.400 | 0.400 | 0.500 | 1.400 | 0.500 | 0.700 | 0.500 | 0.100 |  |
| mixedHigh | open | reverse | 0.450 | 0.450 | 1.100 | 2.900 | 0.550 | 0.450 | 0.500 | 0.500 | 1.500 | 0.450 | 0.750 | 0.400 | 0.100 |  |
| mixedHigh | reserved | forward | 0.400 | 0.500 | 1.200 | 3.000 | 0.550 | 0.400 | 0.400 | 0.450 | 1.250 | 0.450 | 0.700 | 0.400 | 0.000 |  |
| mixedHigh | reserved | reverse | 0.400 | 0.400 | 1.100 | 2.900 | 0.600 | 0.400 | 0.500 | 0.450 | 1.300 | 0.400 | 0.700 | 0.400 | 0.100 |  |
| rotate | open | forward | 0.450 | 0.450 | 1.150 | 2.900 | 0.500 | 0.500 | 0.500 | 0.500 | 1.450 | 0.450 | 0.700 | 0.400 | 0.100 |  |
| rotate | open | reverse | 0.500 | 0.400 | 1.100 | 2.950 | 0.600 | 0.500 | 0.450 | 0.450 | 1.500 | 0.500 | 0.700 | 0.500 | 0.050 |  |
| rotate | reserved | forward | 0.400 | 0.450 | 1.200 | 2.900 | 0.550 | 0.500 | 0.450 | 0.400 | 1.400 | 0.400 | 0.700 | 0.450 | 0.100 |  |
| rotate | reserved | reverse | 0.450 | 0.500 | 1.200 | 3.100 | 0.600 | 0.450 | 0.450 | 0.400 | 1.200 | 0.500 | 0.700 | 0.400 | 0.050 |  |
| gaps | open | forward | 0.450 | 0.500 | 1.200 | 3.600 | 3.350 | 0.500 | 0.400 | 0.500 | 1.350 | 0.500 | 0.800 | 0.500 | 0.100 |  |
| gaps | open | reverse | 0.400 | 0.500 | 1.200 | 3.600 | 3.300 | 0.450 | 0.400 | 0.550 | 1.450 | 0.550 | 0.800 | 0.500 | 0.100 |  |
| gaps | reserved | forward | 0.500 | 0.500 | 1.200 | 3.800 | 3.400 | 0.500 | 0.400 | 0.500 | 1.400 | 0.600 | 0.700 | 0.450 | 0.050 |  |
| gaps | reserved | reverse | 0.400 | 0.500 | 1.200 | 3.700 | 3.400 | 0.400 | 0.500 | 0.500 | 1.300 | 0.550 | 0.700 | 0.500 | 0.000 |  |
| couple | open | forward | 0.500 | 0.450 | 1.200 | 3.600 | 3.300 | 0.500 | 0.500 | 0.500 | 1.300 | 0.550 | 0.800 | 0.500 | 0.000 |  |
| couple | open | reverse | 0.500 | 0.500 | 1.150 | 3.600 | 3.250 | 0.500 | 0.500 | 0.500 | 1.350 | 0.600 | 0.800 | 0.500 | 0.000 |  |
| couple | reserved | forward | 0.500 | 0.600 | 1.200 | 3.700 | 3.350 | 0.500 | 0.450 | 0.550 | 1.400 | 0.500 | 0.800 | 0.500 | 0.050 |  |
| couple | reserved | reverse | 0.500 | 0.550 | 1.300 | 3.700 | 3.400 | 0.500 | 0.500 | 0.500 | 1.300 | 0.550 | 0.800 | 0.500 | 0.000 |  |
| dense | open | forward | 0.550 | 1.050 | 1.200 | 3.500 | 3.400 | 0.550 | 0.500 | 1.150 | 1.400 | 1.200 | 0.700 | 0.600 | 0.100 |  |
| dense | open | reverse | 0.500 | 1.100 | 1.250 | 3.500 | 3.350 | 0.600 | 0.600 | 1.200 | 1.400 | 1.350 | 0.750 | 0.550 | 0.100 |  |
| dense | reserved | forward | 0.600 | 1.100 | 1.300 | 3.550 | 3.450 | 0.600 | 0.550 | 1.100 | 1.400 | 1.300 | 0.700 | 0.550 | 0.000 |  |
| dense | reserved | reverse | 0.600 | 1.100 | 1.200 | 3.650 | 3.500 | 0.550 | 0.550 | 1.100 | 1.250 | 1.200 | 0.700 | 0.500 | 0.050 |  |
| steps | open | forward | 0.500 | 0.600 | 1.200 | 3.600 | 3.250 | 0.500 | 0.600 | 0.600 | 1.500 | 0.600 | 0.800 | 0.600 | 0.000 |  |
| steps | open | reverse | 0.600 | 0.600 | 1.300 | 3.600 | 3.200 | 0.550 | 0.550 | 0.650 | 1.500 | 0.600 | 0.800 | 0.600 | 0.050 |  |
| steps | reserved | forward | 0.500 | 0.600 | 1.200 | 3.650 | 3.250 | 0.500 | 0.600 | 0.600 | 1.500 | 0.600 | 0.800 | 0.550 | 0.050 |  |
| steps | reserved | reverse | 0.600 | 0.600 | 1.300 | 3.700 | 3.300 | 0.600 | 0.600 | 0.600 | 1.300 | 0.600 | 0.800 | 0.600 | 0.000 |  |
| patches | open | forward | 0.500 | 0.500 | 1.200 | 3.650 | 3.100 | 0.500 | 0.550 | 0.500 | 1.400 | 0.600 | 0.800 | 0.550 | 0.000 |  |
| patches | open | reverse | 0.500 | 0.500 | 1.150 | 3.700 | 3.000 | 0.500 | 0.600 | 0.550 | 1.400 | 0.550 | 0.850 | 0.500 | 0.100 |  |
| patches | reserved | forward | 0.500 | 0.550 | 1.250 | 3.750 | 3.000 | 0.600 | 0.500 | 0.550 | 1.450 | 0.550 | 0.800 | 0.550 | 0.100 |  |
| patches | reserved | reverse | 0.500 | 0.500 | 1.200 | 3.750 | 3.100 | 0.600 | 0.550 | 0.550 | 1.300 | 0.600 | 0.800 | 0.550 | 0.100 |  |
| salt | open | forward | 0.850 | 2.850 | 1.400 | 3.500 | 3.400 | 0.800 | 0.800 | 3.000 | 1.500 | 3.050 | 1.000 | 0.850 | 0.050 |  |
| salt | open | reverse | 0.800 | 2.900 | 1.400 | 3.550 | 3.400 | 0.800 | 0.900 | 2.900 | 1.550 | 2.900 | 1.000 | 0.850 | 0.050 |  |
| salt | reserved | forward | 0.800 | 2.850 | 1.400 | 3.550 | 3.400 | 0.800 | 0.850 | 3.050 | 1.600 | 3.150 | 1.100 | 0.850 | 0.000 |  |
| salt | reserved | reverse | 0.800 | 2.850 | 1.300 | 3.500 | 3.600 | 0.800 | 0.900 | 3.100 | 1.650 | 3.200 | 1.100 | 0.850 | 0.050 |  |
| spray | open | forward | 2.400 | 3.150 | 2.100 | 3.300 | 3.350 | 2.300 | 2.400 | 3.200 | 2.300 | 3.400 | 2.600 | 2.500 | 0.100 |  |
| spray | open | reverse | 2.450 | 3.200 | 2.100 | 3.300 | 3.300 | 2.400 | 2.400 | 3.100 | 2.200 | 3.300 | 2.500 | 2.400 | 0.050 |  |
| spray | reserved | forward | 2.350 | 3.150 | 2.100 | 3.300 | 3.300 | 2.350 | 2.500 | 3.300 | 2.300 | 3.500 | 2.600 | 2.600 | 0.100 |  |
| spray | reserved | reverse | 2.350 | 3.100 | 2.100 | 3.300 | 3.300 | 2.300 | 2.550 | 3.350 | 2.400 | 3.500 | 2.600 | 2.600 | 0.050 |  |
| rare | open | forward | 0.500 | 0.950 | 1.200 | 3.650 | 3.200 | 0.500 | 0.500 | 1.000 | 1.400 | 1.000 | 0.700 | 0.500 | 0.000 |  |
| rare | open | reverse | 0.550 | 1.000 | 1.300 | 3.700 | 3.300 | 0.500 | 0.500 | 1.050 | 1.350 | 1.000 | 0.800 | 0.500 | 0.050 |  |
| rare | reserved | forward | 0.550 | 0.950 | 1.300 | 3.650 | 3.300 | 0.500 | 0.500 | 1.000 | 1.450 | 1.000 | 0.800 | 0.550 | 0.050 |  |
| rare | reserved | reverse | 0.500 | 1.050 | 1.200 | 3.600 | 3.300 | 0.550 | 0.600 | 1.100 | 1.450 | 1.100 | 0.850 | 0.550 | 0.050 |  |
| twins | open | forward | 0.800 | 1.500 | 1.300 | 3.500 | 3.500 | 0.750 | 0.900 | 1.700 | 1.500 | 1.700 | 1.150 | 0.850 | 0.050 |  |
| twins | open | reverse | 0.800 | 1.650 | 1.300 | 3.650 | 3.500 | 0.800 | 0.900 | 1.600 | 1.400 | 1.550 | 1.150 | 0.850 | 0.050 |  |
| twins | reserved | forward | 0.850 | 1.600 | 1.250 | 3.600 | 3.500 | 0.850 | 0.800 | 1.550 | 1.400 | 1.700 | 1.200 | 0.900 | 0.100 |  |
| twins | reserved | reverse | 0.900 | 1.550 | 1.300 | 3.650 | 3.500 | 0.800 | 0.900 | 1.700 | 1.500 | 1.700 | 1.200 | 0.850 | 0.100 |  |

### i32 on Firefox 162.0

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | Prior | C | C resume | C sparse | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.500 | 2.500 | 6.500 | 3.500 | 2.500 | 3.000 | 3.000 | 2.000 | 8.000 | 4.000 | 3.000 | 3.000 | 1.500 | yes |
| valid | open | reverse | 1.000 | 1.000 | 3.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 3.000 | 1.000 | 2.000 | 1.000 | 1.000 |  |
| valid | reserved | forward | 3.000 | 3.500 | 7.000 | 3.500 | 2.000 | 3.500 | 3.500 | 2.500 | 6.500 | 4.000 | 4.000 | 2.000 | 1.500 |  |
| valid | reserved | reverse | 1.500 | 1.000 | 2.500 | 1.000 | 1.500 | 1.000 | 1.500 | 1.000 | 3.000 | 1.500 | 2.000 | 2.000 | 0.500 |  |
| edges | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| edges | open | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 3.000 | 2.000 | 2.000 | 1.000 | 0.000 | yes |
| edges | reserved | forward | 1.000 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| edges | reserved | reverse | 1.000 | 2.000 | 3.000 | 2.000 | 1.500 | 1.500 | 2.000 | 1.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| scattered | open | forward | 2.500 | 2.500 | 6.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.500 | 6.000 | 3.000 | 3.500 | 3.000 | 0.500 |  |
| scattered | open | reverse | 2.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.500 | 6.000 | 3.000 | 3.000 | 2.500 | 1.000 |  |
| scattered | reserved | forward | 3.000 | 3.000 | 7.000 | 3.500 | 3.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.500 | 3.000 | 3.000 | 1.000 |  |
| scattered | reserved | reverse | 3.000 | 3.000 | 6.000 | 3.000 | 3.500 | 3.000 | 3.000 | 2.500 | 6.000 | 3.000 | 4.000 | 3.000 | 0.000 |  |
| burst | open | forward | 1.000 | 1.500 | 3.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 | 3.000 | 2.000 | 1.500 | 1.500 | 0.000 | yes |
| burst | open | reverse | 1.000 | 1.500 | 3.000 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 1.000 | 2.000 | 1.500 | 0.500 |  |
| burst | reserved | forward | 2.000 | 1.500 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| burst | reserved | reverse | 1.500 | 1.500 | 3.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 | 1.500 | 2.000 | 1.500 | 0.500 | yes |
| invalid | open | forward | 0.000 | 1.000 | 2.000 | 1.000 | 0.500 | 0.500 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 | 0.000 | 0.500 | yes |
| invalid | open | reverse | 0.500 | 0.000 | 1.000 | 1.000 | 0.500 | 0.000 | 0.000 | 0.000 | 2.000 | 0.000 | 0.000 | 0.000 | 0.500 | yes |
| invalid | reserved | forward | 0.000 | 0.500 | 1.500 | 0.000 | 0.500 | 1.000 | 0.000 | 0.500 | 2.000 | 0.000 | 1.000 | 0.000 | 1.000 | yes |
| invalid | reserved | reverse | 1.000 | 1.000 | 2.000 | 0.500 | 0.000 | 1.000 | 0.000 | 0.500 | 2.000 | 1.000 | 0.000 | 1.000 | 1.000 | yes |
| pulse | open | forward | 1.000 | 1.500 | 3.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.500 | 3.500 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| pulse | open | reverse | 2.000 | 1.000 | 3.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.500 | 3.000 | 2.000 | 2.000 | 1.000 | 1.000 | yes |
| pulse | reserved | forward | 1.500 | 1.000 | 3.000 | 1.500 | 1.500 | 1.500 | 2.000 | 1.500 | 3.000 | 2.000 | 1.000 | 2.000 | 0.000 |  |
| pulse | reserved | reverse | 2.000 | 1.000 | 3.000 | 1.500 | 2.000 | 1.500 | 1.500 | 1.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| sparse | open | forward | 2.000 | 3.000 | 4.000 | 3.000 | 4.000 | 2.000 | 3.000 | 2.500 | 4.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| sparse | open | reverse | 2.000 | 2.500 | 4.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.500 | 3.500 | 3.500 | 3.000 | 0.500 |  |
| sparse | reserved | forward | 3.000 | 2.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| sparse | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 2.500 | 2.500 | 4.000 | 3.500 | 3.500 | 2.500 | 0.000 |  |
| above | open | forward | 0.000 | 1.000 | 2.000 | 0.000 | 0.000 | 0.500 | 0.000 | 1.000 | 2.000 | 1.000 | 0.000 | 0.500 | 0.500 | yes |
| above | open | reverse | 0.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.500 | 0.000 | 1.000 | 2.000 | 0.500 | 1.000 | 0.000 | 0.500 | yes |
| above | reserved | forward | 0.000 | 0.000 | 2.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 | 2.000 | 0.500 | 1.000 | 1.000 | 1.000 | yes |
| above | reserved | reverse | 0.000 | 0.000 | 2.000 | 0.000 | 0.000 | 1.000 | 0.500 | 0.000 | 1.500 | 1.000 | 0.000 | 0.500 | 1.000 | yes |
| intervals | open | forward | 2.000 | 1.500 | 3.000 | 2.000 | 1.500 | 2.000 | 1.500 | 1.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| intervals | open | reverse | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| intervals | reserved | forward | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| intervals | reserved | reverse | 2.000 | 1.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.500 | 2.000 | 0.000 |  |
| short | open | forward | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| short | open | reverse | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.500 | 2.000 | 0.000 |  |
| short | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| short | reserved | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.500 | 2.000 | 2.500 | 2.000 | 0.500 |  |
| irregular | open | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| irregular | open | reverse | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.500 |  |
| irregular | reserved | forward | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| irregular | reserved | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| islands | open | forward | 1.500 | 2.000 | 3.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 1.000 | 1.000 | 1.000 | yes |
| islands | open | reverse | 1.500 | 1.000 | 3.000 | 1.500 | 2.000 | 1.500 | 1.500 | 1.500 | 3.000 | 2.000 | 1.000 | 1.500 | 0.000 |  |
| islands | reserved | forward | 1.000 | 1.500 | 3.500 | 2.000 | 1.500 | 1.500 | 1.000 | 1.500 | 3.000 | 2.000 | 1.500 | 2.000 | 1.000 |  |
| islands | reserved | reverse | 1.500 | 1.500 | 3.000 | 1.500 | 2.000 | 1.000 | 1.500 | 1.500 | 3.500 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| switch | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.500 | 1.500 | 2.000 | 1.500 | 0.500 |  |
| switch | open | reverse | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| switch | reserved | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| switch | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 | 2.000 | 2.000 | 0.000 |  |
| bands | open | forward | 1.500 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.500 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| bands | open | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 4.000 | 2.000 | 1.500 | 1.500 | 0.500 |  |
| bands | reserved | forward | 1.500 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| bands | reserved | reverse | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| drift | open | forward | 2.000 | 2.000 | 5.000 | 3.000 | 2.500 | 2.000 | 3.000 | 2.500 | 5.000 | 2.500 | 3.000 | 2.000 | 1.000 |  |
| drift | open | reverse | 2.000 | 2.000 | 4.500 | 3.000 | 3.000 | 2.500 | 2.000 | 2.500 | 4.000 | 3.000 | 3.000 | 2.500 | 0.500 |  |
| drift | reserved | forward | 2.000 | 2.000 | 5.000 | 2.500 | 2.500 | 2.500 | 2.500 | 2.000 | 5.000 | 3.000 | 3.000 | 2.500 | 0.500 |  |
| drift | reserved | reverse | 2.000 | 2.500 | 5.000 | 3.000 | 3.000 | 2.500 | 2.500 | 2.500 | 5.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| mixedHigh | open | forward | 0.000 | 0.000 | 2.000 | 3.000 | 0.000 | 0.500 | 0.000 | 0.500 | 2.000 | 0.000 | 0.000 | 0.000 | 0.500 | yes |
| mixedHigh | open | reverse | 1.000 | 1.000 | 1.500 | 3.000 | 0.500 | 1.000 | 0.000 | 1.000 | 2.000 | 0.000 | 1.000 | 0.500 | 0.500 | yes |
| mixedHigh | reserved | forward | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.500 | 2.000 | 1.000 | 0.500 | 0.000 | 1.000 | yes |
| mixedHigh | reserved | reverse | 0.500 | 0.000 | 2.000 | 3.000 | 0.000 | 1.000 | 1.000 | 0.000 | 2.000 | 0.500 | 0.000 | 0.000 | 1.000 | yes |
| rotate | open | forward | 0.500 | 0.500 | 1.500 | 3.500 | 1.000 | 1.000 | 0.500 | 0.500 | 2.000 | 0.500 | 0.500 | 1.000 | 0.500 | yes |
| rotate | open | reverse | 0.500 | 1.000 | 1.500 | 3.000 | 0.500 | 1.000 | 1.000 | 1.000 | 2.000 | 0.000 | 1.000 | 1.000 | 0.500 | yes |
| rotate | reserved | forward | 1.000 | 0.500 | 1.000 | 3.000 | 1.000 | 0.500 | 0.500 | 1.000 | 2.000 | 0.500 | 0.500 | 0.500 | 0.500 | yes |
| rotate | reserved | reverse | 0.000 | 0.000 | 2.000 | 3.000 | 0.000 | 0.000 | 0.000 | 0.000 | 2.000 | 0.500 | 0.000 | 0.000 | 0.000 | yes |
| gaps | open | forward | 0.500 | 0.000 | 2.000 | 4.000 | 4.000 | 0.000 | 0.500 | 1.000 | 1.500 | 0.000 | 0.000 | 0.000 | 0.500 | yes |
| gaps | open | reverse | 0.500 | 1.000 | 2.000 | 4.000 | 3.000 | 0.500 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| gaps | reserved | forward | 0.000 | 0.000 | 1.000 | 4.000 | 3.500 | 1.000 | 0.000 | 0.500 | 2.000 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| gaps | reserved | reverse | 0.000 | 0.500 | 2.000 | 4.000 | 4.000 | 0.500 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| couple | open | forward | 0.000 | 0.000 | 2.000 | 4.500 | 4.000 | 0.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| couple | open | reverse | 0.000 | 0.500 | 2.000 | 4.000 | 4.000 | 0.500 | 0.000 | 0.000 | 2.000 | 0.500 | 1.000 | 0.500 | 0.500 | yes |
| couple | reserved | forward | 0.000 | 0.500 | 2.000 | 4.000 | 4.000 | 0.000 | 0.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.000 | 0.000 | yes |
| couple | reserved | reverse | 0.000 | 0.500 | 2.000 | 4.000 | 4.000 | 1.000 | 0.500 | 0.500 | 2.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| dense | open | forward | 1.000 | 1.000 | 2.000 | 5.000 | 4.000 | 1.000 | 0.000 | 1.000 | 2.000 | 1.000 | 0.000 | 0.500 | 0.500 | yes |
| dense | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 0.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.500 | 0.500 | 1.000 | yes |
| dense | reserved | forward | 0.000 | 1.000 | 2.000 | 4.000 | 4.000 | 0.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| dense | reserved | reverse | 0.000 | 1.000 | 2.000 | 4.000 | 4.000 | 0.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 0.000 | 1.000 | yes |
| steps | open | forward | 0.000 | 1.000 | 2.000 | 4.000 | 4.000 | 0.500 | 0.000 | 0.000 | 2.000 | 0.500 | 0.500 | 1.000 | 1.000 | yes |
| steps | open | reverse | 0.500 | 1.000 | 2.000 | 4.000 | 4.000 | 0.000 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| steps | reserved | forward | 1.000 | 1.000 | 1.500 | 4.000 | 4.000 | 0.500 | 1.000 | 0.500 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| steps | reserved | reverse | 1.000 | 1.000 | 2.500 | 4.500 | 4.000 | 0.500 | 0.500 | 0.000 | 2.000 | 0.500 | 1.000 | 0.500 | 0.500 | yes |
| patches | open | forward | 1.000 | 0.000 | 2.000 | 4.000 | 4.000 | 0.500 | 1.000 | 0.500 | 1.500 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| patches | open | reverse | 0.500 | 1.000 | 2.500 | 4.000 | 3.000 | 1.000 | 0.500 | 0.500 | 2.000 | 1.000 | 1.000 | 0.000 | 0.500 | yes |
| patches | reserved | forward | 0.000 | 1.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| patches | reserved | reverse | 1.000 | 0.500 | 1.500 | 4.500 | 4.000 | 1.000 | 0.500 | 0.000 | 1.500 | 0.000 | 0.500 | 1.000 | 0.500 | yes |
| salt | open | forward | 1.000 | 3.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.500 | 4.000 | 2.000 | 4.000 | 1.000 | 1.000 | 0.500 | yes |
| salt | open | reverse | 1.000 | 3.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.500 | 2.000 | 3.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | reserved | forward | 1.000 | 3.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.000 | 2.000 | 3.000 | 1.000 | 0.500 | 0.500 | yes |
| salt | reserved | reverse | 1.000 | 3.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.000 | 2.000 | 3.500 | 1.000 | 1.000 | 0.000 | yes |
| spray | open | forward | 2.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 2.500 | 4.000 | 3.000 | 4.000 | 2.000 | 3.000 | 1.000 |  |
| spray | open | reverse | 2.000 | 3.000 | 3.000 | 4.000 | 3.500 | 2.000 | 2.000 | 4.000 | 2.000 | 4.000 | 2.500 | 2.000 | 0.000 |  |
| spray | reserved | forward | 2.000 | 4.000 | 2.500 | 4.000 | 4.000 | 2.000 | 2.000 | 3.500 | 3.000 | 4.000 | 2.000 | 2.000 | 0.000 |  |
| spray | reserved | reverse | 2.000 | 4.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.500 | 2.000 | 2.000 | 0.000 |  |
| rare | open | forward | 0.500 | 1.000 | 1.000 | 4.500 | 3.500 | 1.000 | 0.500 | 1.000 | 2.000 | 1.000 | 0.000 | 1.000 | 0.500 | yes |
| rare | open | reverse | 0.000 | 1.000 | 2.000 | 4.500 | 4.000 | 1.000 | 1.500 | 1.500 | 3.500 | 1.000 | 1.500 | 1.000 | 1.000 | yes |
| rare | reserved | forward | 0.000 | 1.000 | 1.000 | 4.500 | 4.000 | 0.000 | 0.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| rare | reserved | reverse | 0.500 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 2.000 | 3.500 | 5.000 | 2.000 | 1.000 | 1.000 | 1.000 | yes |
| twins | open | forward | 0.500 | 2.000 | 2.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 0.500 | yes |
| twins | open | reverse | 1.500 | 3.500 | 4.500 | 5.000 | 5.000 | 1.000 | 3.000 | 3.000 | 2.000 | 4.000 | 1.000 | 0.500 | 2.500 | yes |
| twins | reserved | forward | 1.000 | 2.000 | 1.500 | 4.000 | 4.000 | 1.000 | 0.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 0.500 | yes |
| twins | reserved | reverse | 2.500 | 4.000 | 3.000 | 9.500 | 8.000 | 3.000 | 2.500 | 3.000 | 4.000 | 4.500 | 1.500 | 1.000 | 1.500 | yes |

### i32 on WebKit 27.2

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | Prior | C | C resume | C sparse | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 2.000 | 3.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 1.500 | 2.000 | 2.500 | 0.500 |  |
| valid | open | reverse | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 1.500 | 2.000 | 0.000 |  |
| valid | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.500 | 4.000 | 3.000 | 0.000 |  |
| valid | reserved | reverse | 3.000 | 3.000 | 5.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| edges | open | forward | 3.000 | 2.500 | 4.000 | 2.000 | 1.500 | 2.500 | 3.000 | 3.000 | 3.000 | 1.500 | 1.500 | 3.000 | 0.500 |  |
| edges | open | reverse | 2.500 | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 2.500 | 3.000 | 3.500 | 1.500 | 2.000 | 3.000 | 0.500 |  |
| edges | reserved | forward | 3.500 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 5.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| edges | reserved | reverse | 3.000 | 4.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| scattered | open | forward | 3.500 | 3.000 | 7.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 6.500 | 3.000 | 3.000 | 3.500 | 0.500 |  |
| scattered | open | reverse | 3.000 | 3.000 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| scattered | reserved | forward | 4.000 | 4.000 | 7.500 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 8.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| scattered | reserved | reverse | 4.000 | 4.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 8.000 | 5.000 | 5.000 | 4.500 | 0.500 |  |
| burst | open | forward | 2.000 | 2.000 | 3.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.500 | 3.500 | 1.000 | 2.000 | 2.000 | 0.000 |  |
| burst | open | reverse | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 1.000 | 2.500 | 0.500 |  |
| burst | reserved | forward | 3.000 | 3.000 | 5.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 5.500 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 3.000 | 3.000 | 5.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| invalid | open | forward | 1.000 | 1.000 | 2.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.500 | 0.000 | 1.000 | 0.500 | 0.500 | yes |
| invalid | open | reverse | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 0.500 | 0.500 | 1.000 | 0.000 | yes |
| invalid | reserved | forward | 0.500 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.500 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| invalid | reserved | reverse | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| pulse | open | forward | 2.000 | 2.000 | 3.000 | 1.500 | 1.500 | 2.500 | 2.500 | 3.000 | 3.000 | 1.500 | 2.000 | 2.000 | 0.500 |  |
| pulse | open | reverse | 2.000 | 2.000 | 3.000 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 3.500 | 1.500 | 1.500 | 2.000 | 1.000 |  |
| pulse | reserved | forward | 3.000 | 3.000 | 5.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| pulse | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.500 | 3.500 | 3.000 | 0.000 |  |
| sparse | open | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| sparse | open | reverse | 3.000 | 3.000 | 4.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| sparse | reserved | forward | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| sparse | reserved | reverse | 4.000 | 4.000 | 5.500 | 5.000 | 4.000 | 4.000 | 4.000 | 4.500 | 6.000 | 5.000 | 5.000 | 5.000 | 1.000 |  |
| above | open | forward | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | 2.000 | 0.500 | 1.000 | 1.000 | 0.500 | yes |
| above | open | reverse | 1.000 | 1.000 | 2.000 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 2.000 | 0.000 | 1.000 | 1.000 | 0.000 | yes |
| above | reserved | forward | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| above | reserved | reverse | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| intervals | open | forward | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| intervals | open | reverse | 3.000 | 2.500 | 2.500 | 2.000 | 2.000 | 3.000 | 2.500 | 2.500 | 2.500 | 2.000 | 1.500 | 2.500 | 0.000 |  |
| intervals | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| intervals | reserved | reverse | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 3.000 | 0.000 |  |
| short | open | forward | 3.000 | 3.000 | 3.500 | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| short | open | reverse | 4.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 1.000 |  |
| short | reserved | forward | 4.000 | 3.500 | 4.500 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 0.500 |  |
| short | reserved | reverse | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 1.000 |  |
| irregular | open | forward | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 0.500 |  |
| irregular | open | reverse | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.500 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| irregular | reserved | forward | 4.000 | 4.000 | 4.500 | 4.500 | 5.000 | 4.000 | 4.000 | 4.500 | 5.000 | 5.000 | 4.500 | 4.000 | 0.000 |  |
| irregular | reserved | reverse | 4.000 | 4.000 | 4.500 | 4.500 | 5.000 | 4.500 | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 | 4.500 | 0.500 |  |
| islands | open | forward | 2.000 | 2.500 | 3.000 | 2.000 | 1.000 | 3.000 | 2.000 | 2.500 | 3.000 | 1.000 | 2.000 | 2.000 | 1.000 |  |
| islands | open | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | reserved | forward | 3.000 | 3.000 | 4.500 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| islands | reserved | reverse | 4.000 | 4.000 | 5.000 | 3.500 | 4.000 | 3.500 | 3.500 | 3.500 | 5.000 | 3.500 | 4.000 | 4.000 | 0.500 |  |
| switch | open | forward | 3.000 | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| switch | open | reverse | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.500 | 3.000 | 3.000 | 1.500 | 2.000 | 2.500 | 0.500 |  |
| switch | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.500 | 3.500 | 4.000 | 3.500 | 3.000 | 3.500 | 0.000 |  |
| switch | reserved | reverse | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.500 |  |
| bands | open | forward | 2.500 | 2.500 | 4.000 | 2.000 | 2.000 | 2.500 | 2.500 | 3.000 | 4.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| bands | open | reverse | 3.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.500 | 4.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| bands | reserved | forward | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 3.500 | 3.500 | 3.500 | 5.000 | 3.500 | 4.000 | 3.500 | 0.500 |  |
| bands | reserved | reverse | 3.000 | 3.500 | 5.500 | 4.000 | 4.000 | 3.000 | 3.500 | 4.000 | 6.000 | 4.000 | 4.000 | 4.000 | 0.500 |  |
| drift | open | forward | 3.000 | 3.000 | 5.000 | 2.500 | 2.500 | 3.000 | 3.000 | 3.000 | 5.000 | 2.500 | 2.500 | 3.000 | 0.000 |  |
| drift | open | reverse | 3.000 | 3.000 | 5.000 | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| drift | reserved | forward | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.500 | 4.000 | 0.000 |  |
| drift | reserved | reverse | 4.000 | 4.000 | 6.000 | 5.000 | 4.000 | 3.500 | 4.000 | 4.000 | 7.000 | 5.000 | 4.000 | 4.000 | 0.500 |  |
| mixedHigh | open | forward | 1.000 | 1.000 | 2.000 | 3.000 | 0.000 | 0.500 | 0.000 | 0.500 | 2.000 | 0.000 | 0.500 | 1.000 | 1.000 | yes |
| mixedHigh | open | reverse | 0.500 | 1.000 | 2.000 | 3.000 | 0.500 | 0.000 | 1.000 | 0.000 | 2.000 | 0.500 | 0.000 | 0.500 | 0.500 | yes |
| mixedHigh | reserved | forward | 1.000 | 0.500 | 3.000 | 5.000 | 1.000 | 0.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| mixedHigh | reserved | reverse | 1.000 | 1.000 | 2.000 | 5.000 | 1.000 | 0.000 | 1.000 | 0.500 | 2.000 | 0.500 | 1.000 | 0.000 | 1.000 | yes |
| rotate | open | forward | 1.000 | 0.500 | 2.000 | 3.000 | 0.500 | 0.500 | 1.000 | 1.000 | 2.000 | 0.000 | 0.500 | 0.000 | 1.000 | yes |
| rotate | open | reverse | 0.500 | 0.500 | 2.000 | 2.500 | 1.000 | 1.000 | 0.000 | 1.000 | 3.000 | 0.500 | 0.500 | 0.500 | 0.500 | yes |
| rotate | reserved | forward | 1.000 | 1.000 | 3.000 | 5.000 | 1.000 | 0.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.500 | 1.000 | 1.000 | yes |
| rotate | reserved | reverse | 1.000 | 1.000 | 3.000 | 4.500 | 1.000 | 0.500 | 0.000 | 1.000 | 2.000 | 0.000 | 0.500 | 1.000 | 1.000 | yes |
| gaps | open | forward | 0.000 | 1.000 | 3.000 | 3.500 | 3.000 | 1.000 | 0.500 | 1.000 | 2.000 | 0.500 | 0.500 | 1.000 | 1.000 | yes |
| gaps | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.000 | 1.000 | 2.000 | 1.000 | 0.500 | 0.500 | 0.500 | yes |
| gaps | reserved | forward | 0.500 | 0.000 | 3.000 | 5.000 | 4.000 | 1.000 | 0.000 | 1.000 | 2.000 | 0.000 | 0.000 | 0.000 | 0.500 | yes |
| gaps | reserved | reverse | 0.000 | 1.000 | 3.000 | 5.000 | 4.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.500 | 0.500 | 1.000 | yes |
| couple | open | forward | 0.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 0.500 | 2.000 | 1.000 | 0.500 | 1.000 | 1.000 | yes |
| couple | open | reverse | 1.000 | 1.000 | 2.500 | 4.000 | 3.500 | 1.000 | 0.000 | 1.000 | 2.000 | 0.500 | 0.500 | 1.000 | 1.000 | yes |
| couple | reserved | forward | 1.000 | 1.000 | 3.000 | 5.000 | 4.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.000 | 1.000 | 0.000 | yes |
| couple | reserved | reverse | 1.000 | 1.000 | 3.000 | 5.000 | 4.500 | 0.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| dense | open | forward | 1.000 | 1.500 | 3.000 | 3.500 | 4.000 | 0.500 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| dense | open | reverse | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.000 | 1.500 | 3.000 | 1.000 | 0.000 | 0.000 | 0.000 | yes |
| dense | reserved | forward | 0.500 | 2.000 | 3.000 | 5.000 | 5.000 | 1.000 | 0.000 | 1.500 | 3.000 | 2.000 | 1.000 | 1.000 | 1.000 | yes |
| dense | reserved | reverse | 1.000 | 1.500 | 3.000 | 5.000 | 5.000 | 0.000 | 0.000 | 2.000 | 3.000 | 2.000 | 0.500 | 1.000 | 1.000 | yes |
| steps | open | forward | 1.000 | 1.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| steps | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 0.500 | 0.500 | 1.000 | 0.000 | yes |
| steps | reserved | forward | 1.000 | 1.000 | 3.000 | 5.000 | 4.000 | 1.000 | 1.000 | 0.500 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| steps | reserved | reverse | 1.000 | 1.000 | 3.000 | 5.000 | 4.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| patches | open | forward | 1.000 | 1.000 | 2.000 | 4.000 | 3.000 | 0.500 | 0.500 | 1.000 | 2.000 | 1.000 | 0.500 | 0.500 | 0.500 | yes |
| patches | open | reverse | 1.000 | 1.000 | 3.000 | 3.500 | 3.000 | 1.000 | 0.500 | 0.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| patches | reserved | forward | 1.000 | 1.000 | 2.500 | 5.000 | 4.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| patches | reserved | reverse | 1.000 | 0.500 | 3.000 | 5.000 | 4.000 | 1.000 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| salt | open | forward | 1.000 | 3.000 | 2.500 | 3.000 | 4.000 | 1.000 | 1.000 | 3.500 | 2.000 | 3.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | open | reverse | 1.000 | 3.000 | 2.000 | 3.500 | 3.000 | 1.000 | 1.000 | 4.000 | 3.000 | 3.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | reserved | forward | 1.000 | 4.000 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 | 3.500 | 2.500 | 4.000 | 1.000 | 1.000 | 0.000 |  |
| salt | reserved | reverse | 1.000 | 3.500 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 | 4.000 | 2.000 | 4.000 | 1.000 | 1.000 | 0.000 |  |
| spray | open | forward | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 2.000 | 2.500 | 0.500 |  |
| spray | open | reverse | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 | 2.000 | 3.000 | 0.000 |  |
| spray | reserved | forward | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.500 | 5.000 | 3.000 | 3.000 | 0.000 |  |
| spray | reserved | reverse | 3.000 | 4.000 | 3.500 | 5.000 | 5.000 | 3.000 | 2.500 | 4.000 | 3.000 | 4.500 | 3.000 | 3.000 | 0.500 |  |
| rare | open | forward | 1.000 | 1.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| rare | open | reverse | 1.000 | 1.500 | 3.000 | 4.000 | 4.000 | 1.000 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 0.500 | 0.000 | yes |
| rare | reserved | forward | 1.000 | 1.000 | 3.000 | 5.000 | 4.000 | 0.000 | 0.000 | 2.000 | 3.000 | 1.500 | 1.000 | 0.500 | 1.000 | yes |
| rare | reserved | reverse | 0.000 | 1.000 | 2.500 | 5.000 | 4.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.000 | 0.500 | 1.000 | yes |
| twins | open | forward | 1.000 | 2.000 | 3.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 0.000 |  |
| twins | open | reverse | 1.000 | 2.000 | 2.500 | 3.500 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 0.000 | yes |
| twins | reserved | forward | 1.000 | 2.000 | 3.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.500 | 1.000 | 1.000 | 0.000 |  |
| twins | reserved | reverse | 1.000 | 2.000 | 3.000 | 5.000 | 4.500 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 0.000 |  |

### i64 on Node v26.14.0

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | Prior | C | C resume | C sparse | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.668 | 1.594 | 2.412 | 1.951 | 1.882 | 1.593 | 1.671 | 1.689 | 2.440 | 1.983 | 1.956 | 1.677 | 0.074 |  |
| valid | open | reverse | 1.768 | 1.869 | 2.532 | 2.052 | 2.080 | 1.811 | 1.731 | 1.645 | 2.446 | 1.971 | 2.064 | 1.651 | 0.080 |  |
| valid | reserved | forward | 1.741 | 1.750 | 2.475 | 1.994 | 1.934 | 1.719 | 1.714 | 1.807 | 2.506 | 2.002 | 2.093 | 1.688 | 0.026 |  |
| valid | reserved | reverse | 1.633 | 1.664 | 2.401 | 1.938 | 1.938 | 1.649 | 1.847 | 1.857 | 2.679 | 2.217 | 2.141 | 1.761 | 0.086 |  |
| edges | open | forward | 1.837 | 1.859 | 2.364 | 2.196 | 2.180 | 1.837 | 1.999 | 1.953 | 2.671 | 2.313 | 2.340 | 1.992 | 0.007 |  |
| edges | open | reverse | 2.009 | 2.099 | 2.542 | 2.341 | 2.472 | 2.034 | 1.988 | 2.028 | 2.622 | 2.330 | 2.376 | 2.002 | 0.025 |  |
| edges | reserved | forward | 2.072 | 1.999 | 2.502 | 2.289 | 2.303 | 1.929 | 1.980 | 1.977 | 2.610 | 2.311 | 2.314 | 2.091 | 0.143 |  |
| edges | reserved | reverse | 1.981 | 2.113 | 2.605 | 2.554 | 2.342 | 2.161 | 2.321 | 2.201 | 3.165 | 2.611 | 2.415 | 2.207 | 0.180 |  |
| scattered | open | forward | 2.555 | 2.561 | 5.651 | 3.000 | 2.981 | 2.604 | 2.629 | 2.766 | 6.382 | 3.406 | 3.255 | 2.866 | 0.237 |  |
| scattered | open | reverse | 2.670 | 2.657 | 5.822 | 3.064 | 3.078 | 2.599 | 2.710 | 2.710 | 5.990 | 3.140 | 3.163 | 2.653 | 0.071 |  |
| scattered | reserved | forward | 2.715 | 2.619 | 5.837 | 3.184 | 3.172 | 2.685 | 2.794 | 2.800 | 6.346 | 3.326 | 3.201 | 2.832 | 0.038 |  |
| scattered | reserved | reverse | 2.611 | 2.609 | 5.903 | 3.110 | 3.243 | 2.622 | 2.862 | 2.934 | 6.647 | 3.454 | 3.482 | 3.067 | 0.205 |  |
| burst | open | forward | 1.787 | 1.857 | 2.501 | 2.065 | 2.022 | 1.873 | 2.168 | 2.119 | 2.689 | 2.333 | 2.216 | 2.066 | 0.102 |  |
| burst | open | reverse | 1.815 | 1.759 | 2.511 | 2.063 | 2.074 | 1.805 | 1.674 | 1.733 | 2.435 | 1.987 | 2.033 | 1.803 | 0.129 |  |
| burst | reserved | forward | 1.690 | 1.728 | 2.407 | 2.010 | 2.017 | 1.727 | 1.689 | 1.774 | 2.482 | 2.014 | 2.013 | 1.676 | 0.036 |  |
| burst | reserved | reverse | 1.633 | 1.677 | 2.422 | 1.987 | 1.997 | 1.715 | 1.885 | 1.963 | 2.918 | 2.243 | 2.222 | 1.846 | 0.081 |  |
| invalid | open | forward | 1.238 | 1.310 | 1.527 | 1.393 | 1.221 | 1.223 | 1.262 | 1.347 | 1.677 | 1.368 | 1.343 | 1.360 | 0.098 |  |
| invalid | open | reverse | 1.356 | 1.448 | 1.659 | 1.483 | 1.450 | 1.519 | 1.495 | 1.217 | 1.648 | 1.260 | 1.364 | 1.296 | 0.199 |  |
| invalid | reserved | forward | 1.475 | 1.437 | 1.720 | 1.420 | 1.617 | 1.324 | 1.333 | 1.296 | 1.659 | 1.478 | 1.308 | 1.279 | 0.151 |  |
| invalid | reserved | reverse | 1.290 | 1.284 | 1.531 | 1.279 | 1.324 | 1.373 | 1.262 | 1.389 | 1.724 | 1.393 | 1.395 | 1.392 | 0.130 |  |
| pulse | open | forward | 1.663 | 1.639 | 2.385 | 1.961 | 1.981 | 1.631 | 2.248 | 2.195 | 3.135 | 2.525 | 2.372 | 2.291 | 0.043 |  |
| pulse | open | reverse | 1.702 | 1.696 | 2.360 | 1.981 | 1.963 | 1.710 | 1.790 | 1.662 | 2.419 | 2.013 | 2.011 | 1.702 | 0.088 |  |
| pulse | reserved | forward | 1.857 | 1.806 | 2.458 | 1.996 | 2.008 | 1.743 | 1.757 | 1.709 | 2.477 | 2.006 | 2.006 | 1.713 | 0.114 |  |
| pulse | reserved | reverse | 1.802 | 1.887 | 2.501 | 2.188 | 2.177 | 1.839 | 1.705 | 1.763 | 2.472 | 1.992 | 1.959 | 1.707 | 0.036 |  |
| sparse | open | forward | 2.576 | 2.577 | 3.196 | 3.057 | 3.134 | 2.611 | 2.562 | 2.570 | 3.290 | 3.069 | 3.142 | 2.700 | 0.138 |  |
| sparse | open | reverse | 2.566 | 2.556 | 3.181 | 3.017 | 3.115 | 2.538 | 2.866 | 2.927 | 3.651 | 3.516 | 3.530 | 2.957 | 0.091 |  |
| sparse | reserved | forward | 2.605 | 2.862 | 3.438 | 3.131 | 3.230 | 2.711 | 2.585 | 2.609 | 3.248 | 3.088 | 3.136 | 2.558 | 0.107 |  |
| sparse | reserved | reverse | 2.628 | 2.905 | 3.518 | 3.421 | 3.418 | 2.878 | 2.568 | 2.581 | 3.245 | 3.210 | 3.135 | 2.581 | 0.250 |  |
| above | open | forward | 1.062 | 1.130 | 1.426 | 1.146 | 1.126 | 1.073 | 1.238 | 1.322 | 1.634 | 1.321 | 1.267 | 1.355 | 0.116 |  |
| above | open | reverse | 1.310 | 1.234 | 1.545 | 1.242 | 1.310 | 1.281 | 1.446 | 1.510 | 1.835 | 1.674 | 1.500 | 1.364 | 0.082 |  |
| above | reserved | forward | 1.372 | 1.401 | 1.620 | 1.454 | 1.340 | 1.544 | 1.212 | 1.235 | 1.604 | 1.338 | 1.331 | 1.183 | 0.173 |  |
| above | reserved | reverse | 1.315 | 1.291 | 1.615 | 1.416 | 1.392 | 1.336 | 1.388 | 1.244 | 1.798 | 1.410 | 1.420 | 1.435 | 0.047 |  |
| intervals | open | forward | 1.786 | 1.800 | 2.153 | 1.894 | 1.923 | 1.752 | 1.880 | 1.852 | 2.318 | 2.015 | 2.019 | 1.899 | 0.034 |  |
| intervals | open | reverse | 1.845 | 1.857 | 2.157 | 1.960 | 1.970 | 1.877 | 1.884 | 1.943 | 2.392 | 1.992 | 2.078 | 1.875 | 0.031 |  |
| intervals | reserved | forward | 2.012 | 2.044 | 2.316 | 2.101 | 2.086 | 1.948 | 1.875 | 1.915 | 2.356 | 1.990 | 2.027 | 1.883 | 0.065 |  |
| intervals | reserved | reverse | 2.005 | 2.000 | 2.367 | 2.137 | 2.190 | 1.947 | 2.109 | 1.913 | 2.455 | 2.388 | 2.075 | 1.914 | 0.195 |  |
| short | open | forward | 1.961 | 2.000 | 2.269 | 2.273 | 2.314 | 2.013 | 2.127 | 2.160 | 2.550 | 2.427 | 2.382 | 2.104 | 0.052 |  |
| short | open | reverse | 2.040 | 2.080 | 2.322 | 2.353 | 2.384 | 2.043 | 2.135 | 2.161 | 2.439 | 2.421 | 2.413 | 2.188 | 0.053 |  |
| short | reserved | forward | 2.198 | 2.162 | 2.405 | 2.454 | 2.455 | 2.281 | 2.082 | 2.122 | 2.440 | 2.316 | 2.422 | 2.061 | 0.082 |  |
| short | reserved | reverse | 2.246 | 2.130 | 2.328 | 2.394 | 2.399 | 2.210 | 2.229 | 2.433 | 2.498 | 2.487 | 2.744 | 2.416 | 0.187 |  |
| irregular | open | forward | 2.936 | 2.894 | 2.920 | 3.151 | 3.152 | 2.951 | 3.092 | 3.040 | 3.239 | 3.255 | 3.311 | 3.130 | 0.038 |  |
| irregular | open | reverse | 3.035 | 2.984 | 3.023 | 3.174 | 3.229 | 3.000 | 3.041 | 2.984 | 3.134 | 3.187 | 3.345 | 3.080 | 0.039 |  |
| irregular | reserved | forward | 3.095 | 3.015 | 3.065 | 3.185 | 3.294 | 3.022 | 3.093 | 3.294 | 3.394 | 3.456 | 3.546 | 3.231 | 0.138 |  |
| irregular | reserved | reverse | 3.017 | 3.027 | 3.054 | 3.254 | 3.271 | 3.041 | 2.989 | 2.966 | 3.140 | 3.205 | 3.227 | 3.076 | 0.087 |  |
| islands | open | forward | 1.604 | 1.649 | 2.317 | 1.967 | 1.922 | 1.584 | 2.132 | 2.112 | 2.881 | 2.470 | 2.415 | 1.999 | 0.133 |  |
| islands | open | reverse | 1.727 | 1.772 | 2.406 | 2.031 | 2.042 | 1.765 | 1.857 | 1.881 | 2.485 | 2.107 | 2.132 | 1.811 | 0.045 |  |
| islands | reserved | forward | 1.785 | 1.762 | 2.428 | 2.035 | 2.047 | 1.742 | 1.767 | 1.745 | 2.449 | 2.038 | 2.140 | 1.782 | 0.043 |  |
| islands | reserved | reverse | 1.776 | 1.795 | 2.445 | 2.051 | 2.071 | 1.768 | 1.860 | 1.827 | 2.579 | 2.153 | 2.082 | 1.814 | 0.046 |  |
| switch | open | forward | 1.876 | 1.817 | 2.238 | 1.984 | 2.025 | 1.901 | 2.271 | 2.205 | 2.623 | 2.230 | 2.439 | 2.127 | 0.144 |  |
| switch | open | reverse | 1.978 | 1.864 | 2.267 | 2.038 | 2.017 | 1.939 | 2.021 | 2.080 | 2.533 | 2.094 | 2.257 | 2.093 | 0.072 |  |
| switch | reserved | forward | 1.994 | 1.929 | 2.392 | 2.049 | 2.083 | 2.021 | 1.943 | 1.962 | 2.352 | 1.998 | 2.119 | 1.971 | 0.027 |  |
| switch | reserved | reverse | 2.038 | 1.955 | 2.348 | 2.064 | 2.095 | 1.990 | 1.992 | 1.981 | 2.467 | 2.068 | 2.214 | 1.999 | 0.049 |  |
| bands | open | forward | 1.838 | 1.815 | 2.968 | 2.301 | 2.250 | 1.834 | 1.956 | 2.049 | 3.100 | 2.326 | 2.408 | 2.005 | 0.049 |  |
| bands | open | reverse | 1.883 | 1.915 | 3.027 | 2.324 | 2.300 | 1.926 | 1.991 | 1.963 | 3.143 | 2.345 | 2.402 | 2.015 | 0.042 |  |
| bands | reserved | forward | 1.917 | 1.930 | 3.069 | 2.330 | 2.352 | 1.954 | 1.899 | 1.882 | 3.093 | 2.385 | 2.441 | 1.912 | 0.037 |  |
| bands | reserved | reverse | 1.966 | 2.024 | 3.028 | 2.363 | 2.356 | 2.046 | 2.002 | 1.993 | 3.146 | 2.417 | 2.492 | 1.936 | 0.080 |  |
| drift | open | forward | 2.225 | 2.241 | 3.964 | 2.749 | 2.680 | 2.235 | 2.383 | 2.431 | 4.127 | 2.732 | 2.842 | 2.379 | 0.010 |  |
| drift | open | reverse | 2.334 | 2.270 | 3.999 | 2.824 | 2.734 | 2.254 | 2.340 | 2.343 | 4.018 | 2.740 | 2.801 | 2.308 | 0.080 |  |
| drift | reserved | forward | 2.300 | 2.323 | 4.088 | 2.758 | 2.818 | 2.333 | 2.294 | 2.330 | 4.180 | 2.774 | 2.806 | 2.349 | 0.055 |  |
| drift | reserved | reverse | 2.429 | 2.470 | 4.101 | 2.830 | 2.817 | 2.384 | 2.498 | 2.500 | 4.206 | 3.156 | 2.819 | 2.498 | 0.044 |  |
| mixedHigh | open | forward | 1.041 | 1.057 | 1.382 | 2.994 | 1.200 | 1.060 | 1.339 | 1.370 | 1.593 | 1.980 | 2.017 | 1.389 | 0.050 |  |
| mixedHigh | open | reverse | 1.219 | 1.235 | 1.473 | 3.086 | 1.411 | 1.161 | 1.357 | 1.439 | 1.778 | 2.027 | 2.098 | 1.416 | 0.059 |  |
| mixedHigh | reserved | forward | 1.327 | 1.553 | 1.657 | 3.120 | 1.515 | 1.341 | 1.368 | 1.386 | 1.739 | 2.191 | 2.198 | 1.376 | 0.014 |  |
| mixedHigh | reserved | reverse | 1.536 | 1.559 | 1.672 | 3.091 | 1.587 | 1.484 | 1.380 | 1.396 | 1.718 | 2.072 | 2.106 | 1.401 | 0.053 |  |
| rotate | open | forward | 1.088 | 1.079 | 1.411 | 2.951 | 1.208 | 1.174 | 1.323 | 1.376 | 1.706 | 1.977 | 2.021 | 1.379 | 0.086 |  |
| rotate | open | reverse | 1.207 | 1.272 | 1.509 | 3.007 | 1.399 | 1.304 | 1.486 | 1.384 | 1.919 | 2.246 | 2.258 | 1.476 | 0.096 |  |
| rotate | reserved | forward | 1.315 | 1.400 | 1.529 | 3.021 | 1.432 | 1.319 | 1.313 | 1.335 | 1.712 | 1.952 | 2.088 | 1.204 | 0.109 |  |
| rotate | reserved | reverse | 1.458 | 1.649 | 1.638 | 3.369 | 1.630 | 1.479 | 1.382 | 1.365 | 1.643 | 2.031 | 2.059 | 1.383 | 0.022 |  |
| gaps | open | forward | 1.100 | 1.123 | 1.433 | 3.697 | 3.398 | 1.083 | 1.522 | 1.339 | 1.668 | 2.098 | 2.081 | 1.293 | 0.229 |  |
| gaps | open | reverse | 1.272 | 1.242 | 1.513 | 3.769 | 3.482 | 1.375 | 1.585 | 1.452 | 1.989 | 2.474 | 2.471 | 1.775 | 0.190 |  |
| gaps | reserved | forward | 1.343 | 1.446 | 1.560 | 3.790 | 3.607 | 1.398 | 1.391 | 1.325 | 1.739 | 2.185 | 2.172 | 1.303 | 0.089 |  |
| gaps | reserved | reverse | 1.473 | 1.467 | 1.652 | 3.851 | 3.539 | 1.437 | 1.295 | 1.416 | 1.759 | 2.276 | 2.142 | 1.384 | 0.089 |  |
| couple | open | forward | 1.092 | 1.082 | 1.417 | 3.732 | 3.410 | 1.061 | 1.416 | 1.370 | 1.652 | 2.075 | 2.090 | 1.340 | 0.076 |  |
| couple | open | reverse | 1.221 | 1.235 | 1.470 | 3.742 | 3.472 | 1.146 | 1.420 | 1.358 | 1.752 | 2.124 | 2.151 | 1.370 | 0.074 |  |
| couple | reserved | forward | 1.355 | 1.403 | 1.567 | 4.165 | 3.525 | 1.312 | 1.243 | 1.294 | 1.695 | 2.207 | 2.110 | 1.304 | 0.061 |  |
| couple | reserved | reverse | 1.433 | 1.375 | 1.676 | 3.759 | 3.482 | 1.432 | 1.523 | 1.493 | 1.931 | 2.428 | 2.447 | 1.581 | 0.057 |  |
| dense | open | forward | 1.163 | 1.390 | 1.418 | 3.491 | 3.472 | 1.161 | 1.460 | 1.717 | 1.651 | 2.529 | 2.553 | 1.467 | 0.007 |  |
| dense | open | reverse | 1.269 | 1.469 | 1.537 | 3.530 | 3.508 | 1.277 | 1.421 | 1.594 | 1.651 | 2.480 | 2.284 | 1.481 | 0.060 |  |
| dense | reserved | forward | 1.349 | 1.586 | 1.579 | 3.550 | 3.587 | 1.332 | 1.292 | 1.554 | 1.627 | 2.472 | 2.167 | 1.300 | 0.017 |  |
| dense | reserved | reverse | 1.400 | 1.624 | 1.767 | 3.669 | 3.622 | 1.390 | 1.542 | 1.761 | 1.823 | 2.695 | 2.566 | 1.444 | 0.098 |  |
| steps | open | forward | 1.563 | 1.337 | 1.568 | 3.676 | 3.416 | 1.218 | 1.312 | 1.406 | 1.738 | 2.077 | 2.116 | 1.382 | 0.346 |  |
| steps | open | reverse | 1.260 | 1.366 | 1.633 | 3.716 | 3.467 | 1.232 | 1.498 | 1.447 | 1.761 | 2.141 | 2.231 | 1.481 | 0.028 |  |
| steps | reserved | forward | 1.316 | 1.523 | 1.702 | 3.767 | 3.520 | 1.320 | 1.209 | 1.349 | 1.678 | 2.042 | 2.116 | 1.224 | 0.015 |  |
| steps | reserved | reverse | 1.552 | 1.344 | 1.701 | 3.834 | 3.511 | 1.306 | 1.392 | 1.459 | 1.847 | 2.210 | 2.244 | 1.496 | 0.247 |  |
| patches | open | forward | 1.112 | 1.157 | 1.455 | 3.679 | 3.202 | 1.130 | 1.382 | 1.435 | 1.674 | 2.144 | 2.038 | 1.289 | 0.093 |  |
| patches | open | reverse | 1.238 | 1.299 | 1.587 | 3.768 | 3.217 | 1.321 | 1.490 | 1.407 | 1.718 | 2.114 | 2.134 | 1.421 | 0.083 |  |
| patches | reserved | forward | 1.348 | 1.391 | 1.621 | 3.734 | 3.308 | 1.436 | 1.374 | 1.364 | 1.697 | 2.088 | 2.145 | 1.387 | 0.088 |  |
| patches | reserved | reverse | 1.425 | 1.383 | 1.618 | 3.826 | 3.318 | 1.418 | 1.673 | 1.530 | 1.820 | 2.327 | 2.111 | 1.449 | 0.224 |  |
| salt | open | forward | 1.331 | 2.668 | 1.587 | 3.577 | 3.486 | 1.363 | 1.391 | 2.707 | 1.747 | 3.144 | 2.296 | 1.405 | 0.032 |  |
| salt | open | reverse | 1.385 | 2.684 | 1.639 | 3.578 | 3.472 | 1.423 | 1.626 | 2.839 | 1.932 | 3.328 | 2.395 | 1.592 | 0.038 |  |
| salt | reserved | forward | 1.568 | 2.803 | 1.704 | 3.596 | 3.673 | 1.597 | 1.465 | 2.788 | 1.798 | 3.212 | 2.308 | 1.464 | 0.028 |  |
| salt | reserved | reverse | 1.579 | 2.845 | 1.782 | 3.658 | 3.553 | 1.573 | 1.648 | 3.077 | 2.018 | 3.606 | 2.635 | 1.678 | 0.031 |  |
| spray | open | forward | 2.515 | 3.334 | 2.279 | 3.271 | 3.341 | 2.496 | 2.506 | 3.188 | 2.395 | 3.329 | 3.506 | 2.557 | 0.051 |  |
| spray | open | reverse | 2.512 | 3.194 | 2.315 | 3.324 | 3.269 | 2.525 | 2.630 | 3.335 | 2.487 | 3.471 | 3.584 | 2.593 | 0.037 |  |
| spray | reserved | forward | 2.572 | 3.337 | 2.376 | 3.417 | 3.444 | 2.591 | 2.555 | 3.254 | 2.478 | 3.377 | 3.492 | 2.584 | 0.030 |  |
| spray | reserved | reverse | 2.629 | 3.265 | 2.344 | 3.383 | 3.409 | 2.569 | 2.903 | 3.548 | 2.768 | 3.633 | 3.883 | 2.869 | 0.059 |  |
| rare | open | forward | 1.139 | 1.354 | 1.422 | 3.675 | 3.364 | 1.158 | 1.211 | 1.501 | 1.623 | 2.287 | 2.025 | 1.241 | 0.030 |  |
| rare | open | reverse | 1.176 | 1.359 | 1.519 | 3.684 | 3.381 | 1.131 | 1.478 | 1.627 | 1.730 | 2.397 | 2.134 | 1.491 | 0.045 |  |
| rare | reserved | forward | 1.292 | 1.604 | 1.586 | 3.807 | 3.499 | 1.276 | 1.353 | 1.527 | 1.636 | 2.311 | 2.044 | 1.294 | 0.059 |  |
| rare | reserved | reverse | 1.439 | 1.609 | 1.655 | 3.899 | 3.551 | 1.469 | 1.666 | 1.835 | 1.841 | 2.489 | 2.254 | 1.637 | 0.030 |  |
| twins | open | forward | 1.281 | 1.623 | 1.493 | 3.601 | 3.530 | 1.277 | 1.395 | 1.673 | 1.670 | 2.495 | 2.252 | 1.376 | 0.019 |  |
| twins | open | reverse | 1.369 | 1.681 | 1.542 | 3.632 | 3.575 | 1.368 | 1.533 | 1.813 | 1.761 | 2.701 | 2.375 | 1.527 | 0.006 |  |
| twins | reserved | forward | 1.429 | 1.809 | 1.623 | 3.704 | 3.626 | 1.474 | 1.505 | 1.804 | 1.714 | 2.559 | 2.308 | 1.449 | 0.055 |  |
| twins | reserved | reverse | 1.508 | 1.840 | 1.733 | 3.677 | 3.585 | 1.574 | 1.709 | 1.958 | 2.065 | 2.806 | 2.708 | 1.682 | 0.066 |  |

### i64 on Chromium 159.0.8154.58

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | Prior | C | C resume | C sparse | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.600 | 1.600 | 2.350 | 2.050 | 1.900 | 1.550 | 1.750 | 1.700 | 2.400 | 1.900 | 2.000 | 1.700 | 0.050 |  |
| valid | open | reverse | 1.600 | 1.650 | 2.400 | 2.000 | 2.000 | 1.600 | 1.650 | 1.750 | 2.500 | 2.000 | 1.950 | 1.700 | 0.050 |  |
| valid | reserved | forward | 1.700 | 1.800 | 2.400 | 2.150 | 2.000 | 1.750 | 1.750 | 2.000 | 2.500 | 2.150 | 2.150 | 1.800 | 0.050 |  |
| valid | reserved | reverse | 1.750 | 1.700 | 2.400 | 2.100 | 2.050 | 1.800 | 1.900 | 2.300 | 2.700 | 2.200 | 2.250 | 1.950 | 0.050 |  |
| edges | open | forward | 1.800 | 1.900 | 2.350 | 2.350 | 2.250 | 1.900 | 2.050 | 2.000 | 2.600 | 2.400 | 2.350 | 2.000 | 0.100 |  |
| edges | open | reverse | 1.950 | 1.900 | 2.400 | 2.400 | 2.200 | 1.950 | 1.950 | 2.000 | 2.550 | 2.200 | 2.300 | 2.000 | 0.050 |  |
| edges | reserved | forward | 2.000 | 1.950 | 2.400 | 2.400 | 2.300 | 1.900 | 2.000 | 2.050 | 2.600 | 2.300 | 2.350 | 2.000 | 0.100 |  |
| edges | reserved | reverse | 2.050 | 2.000 | 2.400 | 2.400 | 2.300 | 1.950 | 2.200 | 2.800 | 3.000 | 2.450 | 2.800 | 2.300 | 0.100 |  |
| scattered | open | forward | 2.600 | 2.600 | 5.750 | 3.150 | 3.150 | 2.600 | 2.500 | 2.600 | 5.800 | 3.100 | 3.100 | 2.550 | 0.050 |  |
| scattered | open | reverse | 2.600 | 2.550 | 5.800 | 3.150 | 3.100 | 2.550 | 2.650 | 2.650 | 5.800 | 3.200 | 3.200 | 2.700 | 0.050 |  |
| scattered | reserved | forward | 2.600 | 2.600 | 5.850 | 3.200 | 3.200 | 2.600 | 2.650 | 2.650 | 6.000 | 3.200 | 3.200 | 2.600 | 0.050 |  |
| scattered | reserved | reverse | 2.700 | 2.650 | 5.950 | 3.200 | 3.150 | 2.600 | 2.900 | 3.000 | 6.400 | 3.400 | 3.450 | 3.000 | 0.100 |  |
| burst | open | forward | 1.700 | 1.700 | 2.400 | 2.100 | 2.000 | 1.600 | 1.700 | 1.600 | 2.400 | 1.950 | 1.950 | 1.600 | 0.100 |  |
| burst | open | reverse | 1.600 | 1.600 | 2.300 | 2.000 | 1.900 | 1.600 | 1.800 | 1.700 | 2.500 | 2.000 | 2.000 | 1.650 | 0.150 |  |
| burst | reserved | forward | 1.800 | 1.750 | 2.500 | 2.100 | 2.000 | 1.750 | 1.700 | 1.700 | 2.400 | 1.950 | 1.950 | 1.700 | 0.050 |  |
| burst | reserved | reverse | 1.750 | 1.700 | 2.500 | 2.100 | 2.050 | 1.750 | 1.800 | 2.100 | 2.600 | 2.050 | 2.050 | 1.750 | 0.050 |  |
| invalid | open | forward | 1.150 | 1.100 | 1.400 | 1.100 | 1.100 | 1.050 | 1.200 | 1.250 | 1.600 | 1.200 | 1.150 | 1.200 | 0.100 |  |
| invalid | open | reverse | 1.100 | 1.150 | 1.400 | 1.100 | 1.100 | 1.100 | 1.300 | 1.300 | 1.600 | 1.350 | 1.350 | 1.250 | 0.050 |  |
| invalid | reserved | forward | 1.350 | 1.350 | 1.600 | 1.400 | 1.400 | 1.350 | 1.300 | 1.250 | 1.650 | 1.400 | 1.450 | 1.300 | 0.000 |  |
| invalid | reserved | reverse | 1.400 | 1.350 | 1.550 | 1.450 | 1.400 | 1.400 | 1.350 | 1.400 | 1.650 | 1.400 | 1.450 | 1.350 | 0.000 |  |
| pulse | open | forward | 1.650 | 1.700 | 2.350 | 2.100 | 2.050 | 1.650 | 1.700 | 1.750 | 2.350 | 1.950 | 1.950 | 1.700 | 0.000 |  |
| pulse | open | reverse | 1.700 | 1.650 | 2.350 | 2.050 | 1.900 | 1.650 | 1.900 | 1.800 | 2.650 | 2.100 | 2.200 | 1.850 | 0.050 |  |
| pulse | reserved | forward | 1.700 | 1.650 | 2.400 | 2.100 | 2.000 | 1.700 | 1.700 | 1.750 | 2.500 | 2.000 | 2.050 | 1.800 | 0.100 |  |
| pulse | reserved | reverse | 1.850 | 1.850 | 2.450 | 2.200 | 2.000 | 1.750 | 1.800 | 2.100 | 2.450 | 2.050 | 2.100 | 1.800 | 0.100 |  |
| sparse | open | forward | 2.650 | 2.600 | 3.200 | 3.150 | 3.200 | 2.600 | 2.600 | 2.600 | 3.150 | 3.150 | 3.100 | 2.500 | 0.100 |  |
| sparse | open | reverse | 2.500 | 2.550 | 3.150 | 3.150 | 3.100 | 2.500 | 2.700 | 2.650 | 3.350 | 3.300 | 3.250 | 2.600 | 0.100 |  |
| sparse | reserved | forward | 2.550 | 2.500 | 3.200 | 3.200 | 3.100 | 2.600 | 2.600 | 2.500 | 3.250 | 3.200 | 3.100 | 2.600 | 0.050 |  |
| sparse | reserved | reverse | 2.600 | 2.700 | 3.200 | 3.150 | 3.300 | 2.600 | 2.600 | 2.600 | 3.250 | 3.200 | 3.150 | 2.650 | 0.050 |  |
| above | open | forward | 1.100 | 1.200 | 1.450 | 1.100 | 1.200 | 1.200 | 1.150 | 1.300 | 1.700 | 1.350 | 1.300 | 1.250 | 0.100 |  |
| above | open | reverse | 1.050 | 1.100 | 1.400 | 1.150 | 1.100 | 1.100 | 1.400 | 1.500 | 1.800 | 1.400 | 1.400 | 1.350 | 0.050 |  |
| above | reserved | forward | 1.300 | 1.300 | 1.500 | 1.300 | 1.300 | 1.300 | 1.200 | 1.200 | 1.600 | 1.300 | 1.300 | 1.300 | 0.100 |  |
| above | reserved | reverse | 1.350 | 1.350 | 1.550 | 1.400 | 1.400 | 1.300 | 1.300 | 1.300 | 1.600 | 1.300 | 1.350 | 1.300 | 0.050 |  |
| intervals | open | forward | 1.800 | 1.800 | 2.300 | 2.150 | 2.000 | 1.800 | 1.800 | 1.900 | 2.300 | 2.000 | 1.950 | 1.850 | 0.050 |  |
| intervals | open | reverse | 1.700 | 1.700 | 2.150 | 2.000 | 2.000 | 1.700 | 2.000 | 1.900 | 2.400 | 2.100 | 2.150 | 1.950 | 0.050 |  |
| intervals | reserved | forward | 1.800 | 1.900 | 2.300 | 2.100 | 2.050 | 1.900 | 1.850 | 1.900 | 2.300 | 2.100 | 2.000 | 1.900 | 0.100 |  |
| intervals | reserved | reverse | 1.900 | 1.900 | 2.200 | 2.150 | 2.100 | 1.850 | 1.900 | 2.100 | 2.350 | 2.100 | 2.050 | 1.900 | 0.050 |  |
| short | open | forward | 2.000 | 2.050 | 2.250 | 2.500 | 2.400 | 2.000 | 2.100 | 2.100 | 2.400 | 2.400 | 2.400 | 2.100 | 0.000 |  |
| short | open | reverse | 2.050 | 2.000 | 2.200 | 2.450 | 2.400 | 2.000 | 2.250 | 2.300 | 2.500 | 2.500 | 2.550 | 2.200 | 0.050 |  |
| short | reserved | forward | 2.100 | 2.150 | 2.300 | 2.500 | 2.450 | 2.150 | 2.200 | 2.100 | 2.500 | 2.600 | 2.500 | 2.200 | 0.050 |  |
| short | reserved | reverse | 2.100 | 2.200 | 2.400 | 2.550 | 2.550 | 2.200 | 2.100 | 2.500 | 2.550 | 2.450 | 2.400 | 2.100 | 0.100 |  |
| irregular | open | forward | 3.000 | 3.000 | 3.000 | 3.300 | 3.300 | 3.000 | 3.000 | 2.900 | 3.150 | 3.350 | 3.400 | 3.000 | 0.000 |  |
| irregular | open | reverse | 2.950 | 2.850 | 2.900 | 3.200 | 3.200 | 2.950 | 3.050 | 3.000 | 3.200 | 3.400 | 3.400 | 3.000 | 0.050 |  |
| irregular | reserved | forward | 3.000 | 3.000 | 3.000 | 3.350 | 3.300 | 3.000 | 3.150 | 3.150 | 3.300 | 3.450 | 3.550 | 3.200 | 0.050 |  |
| irregular | reserved | reverse | 3.100 | 3.000 | 3.050 | 3.300 | 3.350 | 3.050 | 3.400 | 3.600 | 3.350 | 3.500 | 3.800 | 3.700 | 0.300 |  |
| islands | open | forward | 1.700 | 1.800 | 2.500 | 2.150 | 2.000 | 1.700 | 1.750 | 1.800 | 2.400 | 2.000 | 2.100 | 1.750 | 0.000 |  |
| islands | open | reverse | 1.700 | 1.700 | 2.300 | 2.100 | 1.950 | 1.600 | 1.850 | 1.850 | 2.550 | 2.200 | 2.250 | 1.850 | 0.100 |  |
| islands | reserved | forward | 1.700 | 1.700 | 2.400 | 2.200 | 2.100 | 1.700 | 1.900 | 1.900 | 2.600 | 2.150 | 2.100 | 1.850 | 0.050 |  |
| islands | reserved | reverse | 1.800 | 1.850 | 2.400 | 2.300 | 2.100 | 1.800 | 1.800 | 2.100 | 2.500 | 2.100 | 2.200 | 1.750 | 0.050 |  |
| switch | open | forward | 1.950 | 1.850 | 2.350 | 2.100 | 2.050 | 1.950 | 2.000 | 2.000 | 2.500 | 2.100 | 2.200 | 2.050 | 0.050 |  |
| switch | open | reverse | 2.000 | 1.900 | 2.400 | 2.150 | 2.000 | 2.000 | 2.050 | 2.000 | 2.400 | 2.200 | 2.200 | 2.100 | 0.050 |  |
| switch | reserved | forward | 2.000 | 1.950 | 2.350 | 2.100 | 2.100 | 2.050 | 2.100 | 2.000 | 2.550 | 2.200 | 2.350 | 2.150 | 0.050 |  |
| switch | reserved | reverse | 2.150 | 1.950 | 2.450 | 2.350 | 2.300 | 2.100 | 2.050 | 2.150 | 2.550 | 2.100 | 2.300 | 2.050 | 0.050 |  |
| bands | open | forward | 1.750 | 1.850 | 2.950 | 2.300 | 2.300 | 1.850 | 1.950 | 1.950 | 3.100 | 2.350 | 2.300 | 1.900 | 0.100 |  |
| bands | open | reverse | 1.850 | 1.900 | 3.000 | 2.300 | 2.250 | 1.850 | 2.150 | 2.000 | 3.250 | 2.500 | 2.550 | 2.100 | 0.050 |  |
| bands | reserved | forward | 1.900 | 1.950 | 3.050 | 2.350 | 2.200 | 2.000 | 2.050 | 2.050 | 3.100 | 2.350 | 2.400 | 1.950 | 0.100 |  |
| bands | reserved | reverse | 2.000 | 2.000 | 3.000 | 2.300 | 2.300 | 2.000 | 2.000 | 2.200 | 3.100 | 2.550 | 2.450 | 2.000 | 0.000 |  |
| drift | open | forward | 2.250 | 2.250 | 3.950 | 2.800 | 2.700 | 2.200 | 2.350 | 2.300 | 4.050 | 2.750 | 2.850 | 2.400 | 0.050 |  |
| drift | open | reverse | 2.250 | 2.300 | 3.900 | 2.800 | 2.700 | 2.250 | 2.500 | 2.600 | 4.600 | 3.150 | 3.200 | 2.600 | 0.100 |  |
| drift | reserved | forward | 2.400 | 2.350 | 4.100 | 2.900 | 2.800 | 2.300 | 2.450 | 2.500 | 4.250 | 2.900 | 2.850 | 2.400 | 0.100 |  |
| drift | reserved | reverse | 2.350 | 2.400 | 4.150 | 2.800 | 2.800 | 2.400 | 2.300 | 2.450 | 4.150 | 2.850 | 2.800 | 2.400 | 0.100 |  |
| mixedHigh | open | forward | 1.000 | 1.000 | 1.400 | 3.050 | 1.250 | 1.050 | 1.200 | 1.150 | 1.500 | 1.800 | 1.950 | 1.300 | 0.100 |  |
| mixedHigh | open | reverse | 1.150 | 1.150 | 1.400 | 3.050 | 1.300 | 1.100 | 1.300 | 1.600 | 1.950 | 1.950 | 2.200 | 1.400 | 0.100 |  |
| mixedHigh | reserved | forward | 1.400 | 1.450 | 1.600 | 3.100 | 1.500 | 1.400 | 1.400 | 1.400 | 1.700 | 1.900 | 2.050 | 1.350 | 0.050 |  |
| mixedHigh | reserved | reverse | 1.400 | 1.500 | 1.600 | 3.500 | 1.450 | 1.450 | 1.350 | 1.600 | 1.700 | 2.150 | 2.100 | 1.400 | 0.050 |  |
| rotate | open | forward | 1.000 | 1.000 | 1.400 | 3.050 | 1.250 | 1.050 | 1.150 | 1.200 | 1.600 | 1.800 | 2.000 | 1.200 | 0.050 |  |
| rotate | open | reverse | 1.250 | 1.100 | 1.500 | 3.150 | 1.350 | 1.200 | 1.200 | 1.300 | 1.600 | 1.900 | 2.100 | 1.300 | 0.100 |  |
| rotate | reserved | forward | 1.400 | 1.400 | 1.550 | 3.200 | 1.450 | 1.350 | 1.350 | 1.500 | 1.600 | 1.900 | 2.000 | 1.300 | 0.050 |  |
| rotate | reserved | reverse | 1.500 | 1.400 | 1.500 | 3.500 | 1.400 | 1.400 | 1.500 | 1.500 | 1.750 | 2.000 | 2.150 | 1.400 | 0.100 |  |
| gaps | open | forward | 1.000 | 1.100 | 1.500 | 3.700 | 3.400 | 1.050 | 1.200 | 1.200 | 1.600 | 1.900 | 2.000 | 1.250 | 0.050 |  |
| gaps | open | reverse | 1.200 | 1.250 | 1.500 | 4.000 | 3.550 | 1.200 | 1.250 | 1.200 | 1.700 | 2.000 | 2.100 | 1.200 | 0.050 |  |
| gaps | reserved | forward | 1.300 | 1.300 | 1.550 | 3.800 | 3.500 | 1.400 | 1.300 | 1.350 | 1.650 | 2.000 | 2.000 | 1.400 | 0.100 |  |
| gaps | reserved | reverse | 1.350 | 1.300 | 1.550 | 3.750 | 3.600 | 1.250 | 1.300 | 1.350 | 1.750 | 2.100 | 2.050 | 1.400 | 0.100 |  |
| couple | open | forward | 1.050 | 1.100 | 1.500 | 3.700 | 3.400 | 1.000 | 1.250 | 1.200 | 1.600 | 1.900 | 2.000 | 1.300 | 0.050 |  |
| couple | open | reverse | 1.250 | 1.250 | 1.600 | 3.750 | 3.400 | 1.250 | 1.350 | 1.400 | 1.800 | 2.050 | 2.200 | 1.350 | 0.000 |  |
| couple | reserved | forward | 1.200 | 1.350 | 1.550 | 3.700 | 3.500 | 1.150 | 1.300 | 1.450 | 1.750 | 1.950 | 2.150 | 1.250 | 0.050 |  |
| couple | reserved | reverse | 1.350 | 1.500 | 1.650 | 3.800 | 3.550 | 1.450 | 1.300 | 1.400 | 1.750 | 2.100 | 2.200 | 1.300 | 0.100 |  |
| dense | open | forward | 1.250 | 1.450 | 1.500 | 3.600 | 3.550 | 1.200 | 1.300 | 1.500 | 1.600 | 2.300 | 2.150 | 1.250 | 0.050 |  |
| dense | open | reverse | 1.250 | 1.400 | 1.400 | 3.500 | 3.500 | 1.100 | 1.500 | 1.750 | 1.800 | 2.400 | 2.450 | 1.700 | 0.200 |  |
| dense | reserved | forward | 1.200 | 1.400 | 1.400 | 3.400 | 3.400 | 1.300 | 1.450 | 1.600 | 1.750 | 2.300 | 2.300 | 1.400 | 0.100 |  |
| dense | reserved | reverse | 1.300 | 1.650 | 1.650 | 3.700 | 3.650 | 1.500 | 1.400 | 1.500 | 1.700 | 2.350 | 2.500 | 1.300 | 0.200 |  |
| steps | open | forward | 1.100 | 1.100 | 1.550 | 3.700 | 3.400 | 1.000 | 1.200 | 1.450 | 1.700 | 2.000 | 2.100 | 1.250 | 0.100 |  |
| steps | open | reverse | 1.300 | 1.400 | 1.650 | 4.100 | 4.000 | 1.300 | 1.650 | 1.700 | 2.000 | 2.100 | 2.400 | 1.700 | 0.050 |  |
| steps | reserved | forward | 1.300 | 1.400 | 1.650 | 3.750 | 3.450 | 1.250 | 1.300 | 1.400 | 1.700 | 2.000 | 2.200 | 1.300 | 0.050 |  |
| steps | reserved | reverse | 1.600 | 1.450 | 1.700 | 3.850 | 3.750 | 1.450 | 1.300 | 1.400 | 1.850 | 2.000 | 2.200 | 1.200 | 0.150 |  |
| patches | open | forward | 1.100 | 1.000 | 1.450 | 3.700 | 3.200 | 1.000 | 1.250 | 1.250 | 1.600 | 2.000 | 2.000 | 1.250 | 0.100 |  |
| patches | open | reverse | 1.150 | 1.150 | 1.550 | 3.900 | 3.300 | 1.200 | 1.500 | 1.500 | 1.900 | 2.200 | 2.400 | 1.500 | 0.050 |  |
| patches | reserved | forward | 1.300 | 1.300 | 1.600 | 3.800 | 3.300 | 1.400 | 1.600 | 1.550 | 1.850 | 2.150 | 2.200 | 1.650 | 0.100 |  |
| patches | reserved | reverse | 1.350 | 1.450 | 1.600 | 3.900 | 3.450 | 1.450 | 1.550 | 1.400 | 1.800 | 2.150 | 2.150 | 1.500 | 0.100 |  |
| salt | open | forward | 1.350 | 2.700 | 1.650 | 3.600 | 3.550 | 1.300 | 1.500 | 2.700 | 1.750 | 3.200 | 2.350 | 1.400 | 0.100 |  |
| salt | open | reverse | 1.450 | 2.850 | 1.600 | 3.750 | 3.500 | 1.450 | 1.650 | 3.050 | 1.900 | 3.550 | 2.550 | 1.550 | 0.100 |  |
| salt | reserved | forward | 1.550 | 2.800 | 1.700 | 3.550 | 3.600 | 1.400 | 1.700 | 3.200 | 2.100 | 3.600 | 2.800 | 1.700 | 0.150 |  |
| salt | reserved | reverse | 1.550 | 2.900 | 1.750 | 3.650 | 3.700 | 1.500 | 1.600 | 2.800 | 2.050 | 3.400 | 2.700 | 1.700 | 0.100 |  |
| spray | open | forward | 2.500 | 3.200 | 2.300 | 3.400 | 3.400 | 2.500 | 2.600 | 3.300 | 2.400 | 3.400 | 3.500 | 2.550 | 0.050 |  |
| spray | open | reverse | 2.500 | 3.100 | 2.300 | 3.300 | 3.300 | 2.600 | 2.750 | 3.350 | 2.600 | 3.600 | 3.800 | 2.750 | 0.100 |  |
| spray | reserved | forward | 2.600 | 3.200 | 2.350 | 3.400 | 3.350 | 2.600 | 2.800 | 3.400 | 2.750 | 3.800 | 4.150 | 3.100 | 0.300 |  |
| spray | reserved | reverse | 2.700 | 3.200 | 2.400 | 3.500 | 3.400 | 2.550 | 2.850 | 3.400 | 2.900 | 3.700 | 3.700 | 2.800 | 0.150 |  |
| rare | open | forward | 1.150 | 1.400 | 1.550 | 3.700 | 3.500 | 1.200 | 1.300 | 1.450 | 1.700 | 2.100 | 2.000 | 1.250 | 0.050 |  |
| rare | open | reverse | 1.100 | 1.300 | 1.400 | 3.650 | 3.350 | 1.100 | 1.500 | 1.750 | 1.750 | 2.350 | 2.300 | 1.500 | 0.000 |  |
| rare | reserved | forward | 1.250 | 1.600 | 1.600 | 3.700 | 3.500 | 1.300 | 1.400 | 1.750 | 1.750 | 2.250 | 2.150 | 1.400 | 0.050 |  |
| rare | reserved | reverse | 1.350 | 1.600 | 1.800 | 3.800 | 3.550 | 1.400 | 1.500 | 1.600 | 1.800 | 2.300 | 2.200 | 1.400 | 0.100 |  |
| twins | open | forward | 1.300 | 1.650 | 1.500 | 3.600 | 3.600 | 1.250 | 1.400 | 1.650 | 1.650 | 2.400 | 2.300 | 1.400 | 0.050 |  |
| twins | open | reverse | 1.350 | 1.650 | 1.500 | 3.650 | 3.600 | 1.250 | 1.600 | 1.900 | 1.800 | 2.550 | 2.400 | 1.600 | 0.100 |  |
| twins | reserved | forward | 1.450 | 1.700 | 1.650 | 3.700 | 3.600 | 1.400 | 1.550 | 1.900 | 1.800 | 2.800 | 2.500 | 1.600 | 0.050 |  |
| twins | reserved | reverse | 1.500 | 1.800 | 1.700 | 3.750 | 3.850 | 1.550 | 1.750 | 2.050 | 2.000 | 2.750 | 2.400 | 1.700 | 0.050 |  |

### i64 on Firefox 162.0

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | Prior | C | C resume | C sparse | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 1.500 | 4.000 | 2.500 | 2.000 | 2.500 | 2.500 | 3.500 | 6.000 | 4.000 | 3.000 | 3.500 | 1.000 |  |
| valid | open | reverse | 1.500 | 1.500 | 3.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| valid | reserved | forward | 3.500 | 2.500 | 7.500 | 3.000 | 4.000 | 3.000 | 2.500 | 3.500 | 4.500 | 3.000 | 2.500 | 2.000 | 0.500 | yes |
| valid | reserved | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| edges | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 1.500 | 3.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| edges | open | reverse | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.500 | 2.000 | 0.000 |  |
| edges | reserved | forward | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.500 | 2.000 | 3.000 | 2.500 | 0.500 |  |
| edges | reserved | reverse | 2.000 | 2.500 | 3.500 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 3.000 | 2.000 | 0.000 |  |
| scattered | open | forward | 3.000 | 2.000 | 6.500 | 3.500 | 3.000 | 2.000 | 3.000 | 2.500 | 6.000 | 4.000 | 3.000 | 3.000 | 1.000 |  |
| scattered | open | reverse | 2.500 | 2.000 | 6.500 | 3.500 | 3.000 | 2.000 | 2.500 | 2.500 | 6.000 | 3.000 | 4.000 | 2.500 | 0.500 |  |
| scattered | reserved | forward | 3.000 | 3.000 | 7.000 | 3.000 | 3.500 | 2.500 | 3.000 | 3.000 | 7.000 | 4.000 | 4.000 | 2.500 | 0.500 |  |
| scattered | reserved | reverse | 2.500 | 2.000 | 7.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 7.000 | 3.000 | 4.000 | 2.500 | 0.500 |  |
| burst | open | forward | 2.000 | 1.500 | 4.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| burst | open | reverse | 1.500 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| burst | reserved | forward | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 3.500 | 1.500 | 2.000 | 2.000 | 0.500 | yes |
| burst | reserved | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| invalid | open | forward | 1.000 | 1.000 | 2.000 | 1.500 | 1.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 0.000 | yes |
| invalid | open | reverse | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.500 | 2.000 | 1.000 | 1.500 | 1.000 | 0.500 |  |
| invalid | reserved | forward | 1.500 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.500 | 2.000 | 1.000 | 1.500 | 2.000 | 0.500 | yes |
| invalid | reserved | reverse | 2.000 | 2.000 | 2.500 | 1.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.000 | 0.000 |  |
| pulse | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 1.500 | 1.500 | 0.500 | yes |
| pulse | open | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 1.000 | 2.500 | 2.000 | 3.500 | 1.500 | 2.000 | 2.000 | 1.000 | yes |
| pulse | reserved | forward | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| pulse | reserved | reverse | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 3.000 | 2.000 | 0.000 |  |
| sparse | open | forward | 2.500 | 2.500 | 4.000 | 3.500 | 3.500 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 3.500 | 2.000 | 0.500 |  |
| sparse | open | reverse | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 2.500 | 2.000 | 3.000 | 4.000 | 4.000 | 4.000 | 2.500 | 0.500 |  |
| sparse | reserved | forward | 3.000 | 3.000 | 4.000 | 3.500 | 3.500 | 2.500 | 3.000 | 3.000 | 4.500 | 3.000 | 3.500 | 3.000 | 0.500 |  |
| sparse | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| above | open | forward | 1.000 | 1.000 | 2.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| above | open | reverse | 1.000 | 1.000 | 2.000 | 1.000 | 1.500 | 1.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | yes |
| above | reserved | forward | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.500 | 1.500 | 2.000 | 1.000 | 2.000 | 1.000 | 0.500 |  |
| above | reserved | reverse | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.500 | 2.000 | 1.500 | 2.000 | 1.500 | 1.000 | yes |
| intervals | open | forward | 1.500 | 2.000 | 3.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 6.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| intervals | open | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 7.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| intervals | reserved | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 6.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| intervals | reserved | reverse | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 5.000 | 2.500 | 2.000 | 2.500 | 0.500 | yes |
| short | open | forward | 2.000 | 2.000 | 3.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 8.000 | 2.000 | 2.500 | 2.000 | 0.000 |  |
| short | open | reverse | 2.500 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 8.000 | 2.500 | 3.000 | 2.000 | 0.500 |  |
| short | reserved | forward | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 10.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| short | reserved | reverse | 2.500 | 2.500 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 8.000 | 2.500 | 2.500 | 2.000 | 0.000 |  |
| irregular | open | forward | 2.500 | 3.000 | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 1.500 |  |
| irregular | open | reverse | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| irregular | reserved | forward | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 6.500 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| irregular | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 5.500 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| islands | open | forward | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 1.500 | 2.000 | 1.500 | 3.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | open | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| islands | reserved | forward | 2.000 | 2.000 | 3.500 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | reserved | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 1.500 | 0.500 |  |
| switch | open | forward | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 5.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| switch | open | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 5.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | reserved | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 6.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| switch | reserved | reverse | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 5.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| bands | open | forward | 2.000 | 2.000 | 3.500 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| bands | open | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 3.000 | 2.000 | 0.000 |  |
| bands | reserved | forward | 2.500 | 2.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| bands | reserved | reverse | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| drift | open | forward | 2.000 | 2.500 | 5.000 | 3.000 | 3.000 | 2.000 | 2.500 | 2.000 | 5.000 | 3.000 | 3.000 | 2.500 | 0.000 |  |
| drift | open | reverse | 2.500 | 2.000 | 5.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.500 | 5.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| drift | reserved | forward | 2.000 | 2.000 | 5.000 | 2.500 | 3.000 | 2.000 | 3.000 | 2.000 | 4.500 | 2.500 | 3.500 | 3.000 | 0.000 |  |
| drift | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 2.500 | 3.000 | 3.000 | 5.500 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| mixedHigh | open | forward | 1.500 | 1.000 | 2.500 | 3.500 | 1.500 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 0.000 | yes |
| mixedHigh | open | reverse | 1.000 | 1.000 | 2.000 | 3.500 | 1.500 | 1.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| mixedHigh | reserved | forward | 1.000 | 1.000 | 2.000 | 4.000 | 1.500 | 1.500 | 1.500 | 1.000 | 2.000 | 2.500 | 2.000 | 1.000 | 0.500 | yes |
| mixedHigh | reserved | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.500 | 1.000 | 0.000 | yes |
| rotate | open | forward | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.500 | 1.000 | 2.000 | 1.500 | 2.000 | 1.000 | 0.500 | yes |
| rotate | open | reverse | 1.500 | 1.000 | 2.000 | 3.500 | 1.000 | 1.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | yes |
| rotate | reserved | forward | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 | 2.500 | 2.500 | 2.000 | 1.000 | 1.000 | yes |
| rotate | reserved | reverse | 1.000 | 2.000 | 2.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 0.000 |  |
| gaps | open | forward | 1.000 | 1.000 | 2.000 | 4.500 | 4.000 | 1.000 | 1.000 | 1.000 | 2.500 | 2.000 | 2.000 | 1.000 | 0.000 | yes |
| gaps | open | reverse | 1.000 | 1.500 | 2.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 1.000 | yes |
| gaps | reserved | forward | 2.000 | 1.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 | yes |
| gaps | reserved | reverse | 2.000 | 2.000 | 2.000 | 4.500 | 5.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | yes |
| couple | open | forward | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 0.000 |  |
| couple | open | reverse | 1.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 0.000 | yes |
| couple | reserved | forward | 2.000 | 1.500 | 2.000 | 4.000 | 4.000 | 1.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| couple | reserved | reverse | 2.000 | 2.000 | 2.000 | 5.000 | 4.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.500 | 2.000 | 1.000 | 0.000 |  |
| dense | open | forward | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 0.500 | yes |
| dense | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.500 | 1.000 | 1.000 |  |
| dense | reserved | forward | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 0.500 |  |
| dense | reserved | reverse | 2.000 | 2.000 | 3.000 | 4.000 | 4.000 | 2.000 | 2.000 | 1.000 | 2.500 | 2.000 | 3.000 | 2.000 | 0.000 |  |
| steps | open | forward | 1.500 | 1.000 | 3.000 | 4.000 | 4.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 | yes |
| steps | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| steps | reserved | forward | 2.000 | 1.500 | 2.000 | 4.000 | 4.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 0.500 |  |
| steps | reserved | reverse | 2.000 | 1.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.000 | 1.500 | 3.000 | 2.000 | 2.500 | 1.500 | 0.500 |  |
| patches | open | forward | 1.500 | 1.500 | 2.000 | 4.500 | 4.000 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| patches | open | reverse | 1.000 | 1.000 | 2.000 | 5.000 | 4.000 | 1.000 | 1.500 | 1.000 | 2.000 | 1.500 | 2.000 | 1.000 | 0.500 |  |
| patches | reserved | forward | 1.500 | 1.500 | 2.000 | 4.500 | 4.000 | 1.000 | 1.000 | 1.500 | 3.000 | 2.000 | 2.000 | 1.000 | 0.500 |  |
| patches | reserved | reverse | 2.000 | 1.500 | 2.000 | 5.000 | 4.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.500 | 2.000 | 2.000 | 0.500 |  |
| salt | open | forward | 2.000 | 3.000 | 3.000 | 5.000 | 4.000 | 1.000 | 1.500 | 3.000 | 2.000 | 3.500 | 2.500 | 2.000 | 1.000 |  |
| salt | open | reverse | 1.500 | 3.000 | 2.000 | 4.000 | 4.000 | 1.000 | 2.000 | 3.000 | 2.000 | 3.500 | 2.000 | 2.000 | 0.500 |  |
| salt | reserved | forward | 2.000 | 3.000 | 2.000 | 4.000 | 4.000 | 1.500 | 2.000 | 3.000 | 2.500 | 4.000 | 3.000 | 1.000 | 1.000 |  |
| salt | reserved | reverse | 1.500 | 3.500 | 2.000 | 4.500 | 5.000 | 1.500 | 2.000 | 3.000 | 2.500 | 3.000 | 2.500 | 1.500 | 0.500 | yes |
| spray | open | forward | 3.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 2.500 | 0.500 |  |
| spray | open | reverse | 2.000 | 3.500 | 3.000 | 4.000 | 4.000 | 2.500 | 2.500 | 4.000 | 3.000 | 4.000 | 3.000 | 2.500 | 0.500 |  |
| spray | reserved | forward | 2.500 | 3.000 | 3.000 | 4.000 | 4.000 | 2.000 | 3.500 | 4.000 | 3.000 | 4.000 | 4.000 | 2.500 | 1.000 |  |
| spray | reserved | reverse | 2.500 | 3.500 | 3.000 | 4.000 | 4.000 | 3.000 | 2.000 | 3.500 | 3.000 | 4.000 | 3.500 | 2.000 | 0.500 |  |
| rare | open | forward | 1.000 | 1.500 | 2.000 | 4.500 | 4.500 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 0.000 | yes |
| rare | open | reverse | 1.000 | 1.000 | 2.000 | 4.500 | 4.000 | 1.000 | 2.000 | 1.000 | 2.000 | 2.500 | 2.000 | 1.500 | 0.500 | yes |
| rare | reserved | forward | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 | yes |
| rare | reserved | reverse | 1.500 | 2.000 | 2.000 | 5.000 | 4.000 | 2.000 | 1.500 | 2.000 | 2.500 | 2.500 | 2.500 | 1.500 | 0.500 |  |
| twins | open | forward | 2.000 | 2.000 | 2.000 | 4.500 | 4.000 | 1.500 | 1.500 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 0.500 | yes |
| twins | open | reverse | 2.000 | 2.500 | 3.500 | 6.500 | 5.000 | 2.000 | 2.500 | 4.000 | 3.500 | 4.000 | 3.500 | 3.000 | 0.500 |  |
| twins | reserved | forward | 2.000 | 2.000 | 2.000 | 4.000 | 4.500 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 0.500 |  |
| twins | reserved | reverse | 3.000 | 3.000 | 3.500 | 9.500 | 7.500 | 2.500 | 2.500 | 3.000 | 3.500 | 3.500 | 3.000 | 3.500 | 1.000 |  |

### i64 on WebKit 27.2

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | Prior | C | C resume | C sparse | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| valid | open | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| valid | reserved | forward | 3.000 | 3.000 | 4.500 | 4.000 | 3.500 | 3.000 | 3.000 | 3.500 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| valid | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| edges | open | forward | 3.000 | 2.500 | 3.500 | 2.000 | 2.000 | 3.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| edges | open | reverse | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| edges | reserved | forward | 3.000 | 3.500 | 5.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 6.000 | 4.000 | 5.000 | 3.000 | 1.000 |  |
| edges | reserved | reverse | 3.000 | 3.500 | 5.000 | 4.000 | 4.000 | 3.500 | 4.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| scattered | open | forward | 3.000 | 3.000 | 6.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| scattered | open | reverse | 3.000 | 3.500 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 6.000 | 3.000 | 3.000 | 3.500 | 0.500 |  |
| scattered | reserved | forward | 4.000 | 4.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 8.500 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| scattered | reserved | reverse | 4.000 | 4.500 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 8.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| burst | open | forward | 2.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| burst | open | reverse | 2.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 | 2.000 | 3.000 | 1.000 |  |
| burst | reserved | forward | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 5.500 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 4.000 | 3.000 | 6.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| invalid | open | forward | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 0.500 |  |
| invalid | open | reverse | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 0.500 |  |
| invalid | reserved | forward | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| invalid | reserved | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| pulse | open | forward | 2.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| pulse | open | reverse | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| pulse | reserved | forward | 3.000 | 3.500 | 5.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| pulse | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 | 6.000 | 4.000 | 4.500 | 3.500 | 0.500 |  |
| sparse | open | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 | 0.500 |  |
| sparse | open | reverse | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 0.500 |  |
| sparse | reserved | forward | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 6.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| sparse | reserved | reverse | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 6.000 | 5.000 | 5.000 | 4.500 | 0.500 |  |
| above | open | forward | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 0.500 |  |
| above | open | reverse | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 0.500 |  |
| above | reserved | forward | 2.000 | 2.000 | 2.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| above | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| intervals | open | forward | 3.000 | 3.000 | 3.500 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| intervals | open | reverse | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| intervals | reserved | forward | 3.500 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.500 | 3.500 | 0.500 |  |
| intervals | reserved | reverse | 3.500 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| short | open | forward | 3.000 | 3.500 | 3.500 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 0.000 |  |
| short | open | reverse | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.500 | 2.500 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| short | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| short | reserved | reverse | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 1.000 |  |
| irregular | open | forward | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 0.000 |  |
| irregular | open | reverse | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| irregular | reserved | forward | 4.000 | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 5.000 | 5.000 | 4.000 | 1.000 |  |
| irregular | reserved | reverse | 4.000 | 4.000 | 4.500 | 5.000 | 5.000 | 4.000 | 4.500 | 5.000 | 5.500 | 6.000 | 6.000 | 5.000 | 0.500 |  |
| islands | open | forward | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| islands | open | reverse | 2.000 | 2.000 | 3.000 | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | reserved | forward | 3.000 | 3.500 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| islands | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.500 | 5.000 | 4.000 | 4.000 | 3.500 | 0.000 |  |
| switch | open | forward | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| switch | open | reverse | 3.000 | 2.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| switch | reserved | forward | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| switch | reserved | reverse | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| bands | open | forward | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 4.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| bands | open | reverse | 3.000 | 3.000 | 3.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| bands | reserved | forward | 3.000 | 4.000 | 5.500 | 5.000 | 4.000 | 3.000 | 3.500 | 4.000 | 6.000 | 4.000 | 4.000 | 4.000 | 0.500 |  |
| bands | reserved | reverse | 3.000 | 3.000 | 6.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 5.000 | 4.000 | 0.000 |  |
| drift | open | forward | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.500 | 3.000 | 2.500 | 3.000 | 0.000 |  |
| drift | open | reverse | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.500 | 3.000 | 2.500 | 3.000 | 0.000 |  |
| drift | reserved | forward | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 3.500 | 4.000 | 4.000 | 6.500 | 4.500 | 5.000 | 4.000 | 0.500 |  |
| drift | reserved | reverse | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 7.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| mixedHigh | open | forward | 1.000 | 1.500 | 2.500 | 3.000 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| mixedHigh | open | reverse | 1.000 | 1.000 | 2.000 | 3.000 | 1.500 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| mixedHigh | reserved | forward | 2.000 | 1.500 | 2.000 | 5.000 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.000 |  |
| mixedHigh | reserved | reverse | 2.000 | 2.000 | 2.000 | 4.500 | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| rotate | open | forward | 2.000 | 2.000 | 2.500 | 3.000 | 1.500 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| rotate | open | reverse | 1.500 | 2.000 | 2.000 | 3.000 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| rotate | reserved | forward | 1.500 | 2.000 | 3.000 | 5.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 1.500 | 0.500 |  |
| rotate | reserved | reverse | 1.500 | 2.000 | 2.500 | 5.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 3.000 | 1.500 | 0.500 |  |
| gaps | open | forward | 1.500 | 2.000 | 3.000 | 3.500 | 4.000 | 1.500 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 0.000 |  |
| gaps | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| gaps | reserved | forward | 1.500 | 1.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 1.500 | 0.500 |  |
| gaps | reserved | reverse | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| couple | open | forward | 2.000 | 1.000 | 2.000 | 3.500 | 4.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| couple | open | reverse | 2.000 | 1.000 | 2.000 | 4.000 | 3.000 | 1.500 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| couple | reserved | forward | 2.000 | 2.000 | 2.500 | 5.000 | 5.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| couple | reserved | reverse | 2.000 | 2.000 | 3.000 | 5.000 | 4.500 | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| dense | open | forward | 2.000 | 2.000 | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 0.000 |  |
| dense | open | reverse | 2.000 | 2.000 | 3.000 | 3.500 | 3.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| dense | reserved | forward | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| dense | reserved | reverse | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| steps | open | forward | 2.000 | 1.000 | 2.500 | 4.000 | 3.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| steps | open | reverse | 2.000 | 1.500 | 2.500 | 4.000 | 4.000 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| steps | reserved | forward | 1.000 | 1.500 | 2.500 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 2.000 | 1.000 |  |
| steps | reserved | reverse | 2.000 | 2.000 | 3.000 | 5.000 | 4.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 3.000 | 2.000 | 0.000 |  |
| patches | open | forward | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| patches | open | reverse | 1.500 | 2.000 | 2.000 | 3.500 | 3.000 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| patches | reserved | forward | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 0.000 |  |
| patches | reserved | reverse | 2.000 | 2.000 | 3.000 | 5.000 | 4.000 | 2.000 | 2.000 | 1.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| salt | open | forward | 2.000 | 3.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 0.000 |  |
| salt | open | reverse | 2.000 | 3.000 | 3.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 2.000 | 1.500 | 0.500 |  |
| salt | reserved | forward | 2.000 | 3.500 | 2.000 | 5.000 | 4.000 | 1.000 | 2.000 | 4.000 | 3.000 | 4.000 | 3.000 | 2.000 | 1.000 |  |
| salt | reserved | reverse | 2.000 | 3.000 | 3.000 | 5.000 | 5.000 | 1.500 | 2.000 | 4.000 | 3.000 | 4.000 | 2.500 | 2.000 | 0.500 |  |
| spray | open | forward | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| spray | open | reverse | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| spray | reserved | forward | 3.000 | 4.000 | 3.500 | 5.000 | 5.000 | 3.000 | 3.000 | 4.000 | 3.500 | 5.000 | 4.500 | 3.000 | 0.000 |  |
| spray | reserved | reverse | 3.000 | 4.000 | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 3.000 | 0.000 |  |
| rare | open | forward | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| rare | open | reverse | 1.500 | 2.000 | 3.000 | 4.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| rare | reserved | forward | 1.500 | 2.000 | 2.000 | 5.000 | 4.500 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 1.000 | 1.000 |  |
| rare | reserved | reverse | 1.000 | 2.000 | 2.000 | 5.000 | 5.000 | 2.000 | 1.000 | 2.000 | 3.000 | 2.500 | 3.000 | 1.500 | 1.000 |  |
| twins | open | forward | 2.000 | 2.000 | 2.500 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| twins | open | reverse | 2.000 | 2.000 | 3.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| twins | reserved | forward | 2.000 | 2.000 | 2.500 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| twins | reserved | reverse | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 1.500 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
