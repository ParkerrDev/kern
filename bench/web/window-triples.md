# Three adjacent readings in a rolling sum

Metal Lang led all nine other implementations on Triplets in Node and Chromium at both widths. On i64 Dense it led in Node and was uncertain in Chromium. These are the inputs behind the three losses in the [previous study](window-pairs.md).

Metal Lang recorded 59 leads, 5 ties, 190 uncertain results and 2 losses in [256 cases](#results). Against d229168 it had 15 leads, 12 ties, 229 uncertain results and no clear losses. Both field losses came on inputs held out of development. Of the 24 held-out cases, 3 were leads, 1 was a tie and 18 were uncertain.

| Triplets | Metal Lang in ms | d229168 in ms | Time saved |
| --- | --- | --- | --- |
| Node i32 | 0.686 to 0.804 | 1.362 to 1.540 | 47.8% to 49.8% |
| Node i64 | 1.194 to 1.486 | 1.769 to 1.880 | 20.1% to 35.8% |
| Chromium i32 | 0.650 to 0.800 | 1.400 to 1.500 | 46.7% to 55.2% |
| Chromium i64 | 1.200 to 1.250 | 1.800 | 30.6% to 33.3% |

Ranges cover four medians in the group with d229168. Percentages compare unrounded times in matching schedules. Spray still needs attention. In this same group, i64 Chromium took 7.3% to 17.5% longer than d229168 on Spray. The duplicate gap left that comparison uncertain.

Zig won both cases where Metal Lang lost. For i64 Broken in Node, Zig took 1.491 to 1.506 ms and Metal Lang took 1.616 to 1.685. For i64 Quartets in Chromium, Zig took 1.500 to 1.600 ms and Metal Lang took 1.800 to 1.900. The [CSV](history/window-triples/comparisons.csv) includes each peer's verdict and the range of margins against the field.

## Why the scan stopped

[Metal Lang at d229168](window-pairs.md) sent an eight-row block to individual checks as soon as three readings passed the guard. On Triplets, that happened 10,151 times with exactly three matches. Zig beat Metal Lang in i64 Chromium, and C and Zig traded the lead in i64 Node. Dense had a different problem. The scan ran straight through, yet Metal Lang lost in i64 Chromium.

The [Zig loop](carry.zig.in) and [C loop](carry.c.in) each inline a conditional update. In their i64 Wasm assembly, `i64.gt_u` and `br_if` skip that update when a reading exceeds 65,535 as an unsigned integer. The instructions start at 0x172 and 0x173 in the Zig binary and 0x169 and 0x16a in C. Both optimized V8 loops compare against 0xffff and branch before accessing a private cell. The [Rust loop](carry.rs.in) uses the same guard in its optimized code. Its batch takes 320 instruction bytes in i64 V8 against 504 for Zig and 516 for C.

## What changed

The [compiler](../../src/wasm_batch.s) keeps the one and two reading paths for exact low-bit bounds. For more matches it counts trailing zeros and shifts the eight-bit validity mask right by that count. Only seven, binary 111, qualifies. The first valid row must then be in positions zero through five. All other groups of three or more leave the block untouched for individual checks.

The three private updates run in order. If a window has only one cell, the second update must subtract the first replacement and the third must subtract the second. The first two output addresses and results stay on the Wasm stack. After loading the third input, Metal Lang fills the block with rejection words and installs the three results in reverse order. A split buffer offsets only the public writes.

For i64 inputs the compiler tests an exact bound by shifting away the accepted bits and comparing against zero. Each lane of the comparison contains all zeros or all ones. A shuffle takes the low 32 bits from each of four flags. The [optimized V8 listing](history/window-triples/code.json.gz) shows `vshufps` at offsets 0x280 and 0x2ab followed by `vmovmskps`. This halves the number of mask extractions. At 0x41d V8 compares the shifted mask with seven. For i32 the compiler keeps the two original mask extractions. Both changes require `--opt --simd`. Rounded bounds keep their existing rejection check.

The two modules grew from 1,978 to 2,191 bytes and from 2,035 to 2,498 bytes respectively. The V8 batch functions grew from 3,128 to 3,384 and from 2,824 to 3,016 instruction bytes. The [WebKit listings](history/window-triples/webkit.json.gz) come from separate captures. A single capture cannot establish what code ran in every timed instance.

Two independent builds matched all 64 module hashes and V8 listings. Of 44 WebKit listings, 41 matched exactly. In the open i64 C triples listing, the two inputs to an AND exchanged places at offsets 0x2d4 and 0x2d7. Both i64 Metal Lang layouts had two vector load displacements that moved together. The [replay check](window_triples_report.py) reports these cases and checks the instruction offsets, registers, alignment and 16-byte spacing. It cannot verify the contents of the relocated addresses. Other differences fail the replay.

## Choosing the two implementations

Seven unscored experiments each compared three proposals with d229168 in Node and WebKit. The [prototype medians](#prototype-medians) include both orders. The figures below are from forward Node runs. Each comparison uses its own control.

* [Triple](window_triple.py) handled arbitrary triples. On i32 it cut Triplets from 1.415 to 0.750 ms but raised Spray from 1.746 to 2.070. Packing the flags did not fix that tradeoff.
* [Consecutive](window_consecutive.py) limited the new path to adjacent triples. Run took 0.726 ms on i32 Triplets against 1.375 and 1.644 ms on Spray against 1.595. We chose Run for i32.
* [Shifted](window_shifted.py) changed the upper-bit test and rejection constants. [Quads](window_quads.py) checked four rows first. Small reduced i64 Dense from 1.839 to 1.610 ms in one order but took 1.802 against 1.712 in reverse.
* [Uniform](window_uniform.py) combined a shift, a shuffle and a constant vector fill. Dwords took 1.749 and 1.312 ms on i64 Dense against 2.192 and 1.675. On Spray it took 2.096 and 2.098 against 2.246 and 2.124. We chose Dwords for i64.
* [Ahead](window_ahead.py) tested the planned span before checking empty blocks. [Compact](window_compact.py) tried shorter constants. Plain raised i32 Spray from 1.631 to 1.941 ms. The full comparison below tests whether either selected proposal holds up in fresh runs.

## Checking the results

[Instrumented copies](window_triples_trace.py) run outside timing. On Triplets the new code handled 11,910 adjacent triples directly. Individual work fell from 418,168 to 2,792 rows. Dense still took one scan, with 34,379 singles and 16 individual rows. Broken had 8,847 blocks of three matches and no direct triples. Quartets had 3,671 direct triples when a block boundary split a group.

[Lean](../../proofs/WasmChunks.lean) checks the shift, shuffle, adjacent mask, rejection word and ordered outputs given a correct state update. The proofs do not cover the assembler or runtime. [Executable tests](../../tests/wasm.mjs) check all 256 masks, signed rejection constants, wraparound, page boundaries, in-place and separate outputs. An [independent model](test_window_triples.py) checks counts and output hashes on 15 inputs and derives the CSV verdicts directly from the samples.

The [driver](window_triples_runs.py) keeps the previous 29 inputs. Three patterns were held out of the experiments. Steady accepts every 43rd reading. Broken accepts positions zero, one and three of a four-row group. Quartets accepts all four. Starts for the latter two are 5 to 260 rows apart. The same seeded generator supplies valid low words and single high bits for rejection.

Each timed call processes 2,097,155 readings in place. Reset, input preparation and verification are outside the timer. Every call, including two warmups per instance, checks all output words, a 16-byte guard and the last 64 readings. The scored runs contain 20,480 rounds and 81,920 timed calls. The experiments add 3,136 rounds and 12,544 calls.

Each runtime creates Metal Lang, two comparators and a duplicate Metal Lang instance. The five groups pair C with Zig, d229168 with Rust, C recent with C lanes, C resume with C sparse and C pairs with [C triples](window_triples.c.in). Each instance occupies every timing position once. Reverse runs reverse creation, input, engine and timing order. The reserved layout holds eight extra one-page memories and reverses width and group order.

For each schedule we subtract the local Metal Lang median from each peer median. The field uses the smallest of those margins. The noise check takes the largest absolute gap between the two Metal Lang medians within any group. A lead or loss requires all four margins to agree in direction and exceed their respective gaps, including after rounding medians and gaps to half a nanosecond. Four exact ties give a tie. Any zero sample in any group makes the result uncertain. The remaining inconclusive cases are also uncertain. The earlier study used two groups of six and six samples per instance. Its totals are not directly comparable.

These are local measurements on one x86-64 host at low priority on CPU 27. Every scored group recorded CPU pressure and increases in the throttling counter. Seventeen also recorded I/O pressure. There were 2,151 zero samples in 58 scored cases and 218 in the experiments. The first attempts at i32 languages and updates in the open layout were interrupted before writing complete records. We kept completed groups and repeated those two groups in full. The duplicate check supplies no confidence interval. There was no isolated acceptance run. Other workloads, machines, languages, startup costs and energy use remain untested here.

## Reproduce

The [build record](history/window-triples/builds.json) and [manifest](history/window-triples/SHA256SUMS) pin the compiler tools, sources, program hashes and measurements. The timed build used ea630a6 with this revision's `src/wasm_batch.s`. The [integrated build at e4d0538](https://github.com/ParkerrDev/metal-lang/commit/e4d0538a32fb1ac170eddc41c3fc1eb7ec9753d4) emitted the same timed binaries.

| Artifact | SHA-256 |
| --- | --- |
| Stripped timed compiler | `e2bef599656ad9debfabee616ed4f162fb264b6e0c00d594b2573cd6bbc546aa` |
| Stripped integrated compiler | `33fe80a2c1c2dfe5d27266f2aa2383a7df01f8dd1619c0242d8a6ca364f9d37c` |
| Metal Lang help | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| [Web SDK](https://github.com/ParkerrDev/metal-lang/blob/e4d0538/docs/downloads/slop-web.zip) | `9a0d63e5996183eba2b59c8f56987ebc1fcbd2bad5f8e61b553576073b9ee99f` |

Use the [benchmark setup](README.md) and scripts at this revision, with the Rust wasm32 target and all three browser engines. The first two commands replay the archive. The rest rebuild the programs and compare the listings and path counts.

```sh
python3 bench/web/window_triples_report.py
python3 bench/web/test_window_triples.py
make -j1 slop
root=build/web-bench/window-triples
mkdir -p "$root/base" "$root/timed" "$root/integrated"
git archive e4d0538 Makefile src native | tar -xf - -C "$root/integrated"
make -j1 -C "$root/integrated" slop
git archive d229168 Makefile src native | tar -xf - -C "$root/base"
git archive ea630a6 Makefile src native | tar -xf - -C "$root/timed"
cp src/wasm_batch.s "$root/timed/src/"
make -j1 -C "$root/base" slop
make -j1 -C "$root/timed" slop
objcopy --strip-debug "$root/integrated/slop" "$root/current"
objcopy --strip-debug "$root/timed/slop" "$root/stripped"
"$root/integrated/slop" --help >"$root/help" 2>&1 || test $? = 1
sha256sum "$root/current" "$root/stripped" "$root/help" docs/downloads/slop-web.zip
python3 bench/web/window_triples_code.py --previous "$root/base/slop" --webkit
python3 bench/web/window_triples_report.py --rebuilt --webkit
```

Start with unused trial directories for fresh timings and leave a second core available for the observer.

```sh
cpu=27
for experiment in triple consecutive shifted quads uniform ahead compact; do
  python3 "bench/web/window_${experiment}.py" --cpu "$cpu"
done
python3 bench/web/window_triples_runs.py --cpu "$cpu"
python3 bench/web/window_triples_report.py --archive --input "$root/fresh" --rebuilt --webkit
```

<!-- window triples results -->

## Results

| Patterns | Comparator | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| Previous 29 | d229168 | 11 | 11 | 210 | 0 |
| Previous 29 | Zig | 119 | 0 | 113 | 0 |
| Previous 29 | Rust | 161 | 0 | 71 | 0 |
| Previous 29 | C triples | 94 | 1 | 137 | 0 |
| Previous 29 | Previous seven | 57 | 3 | 172 | 0 |
| Previous 29 | All nine | 56 | 4 | 172 | 0 |
| Held out | d229168 | 4 | 1 | 19 | 0 |
| Held out | Zig | 5 | 0 | 17 | 2 |
| Held out | Rust | 14 | 0 | 10 | 0 |
| Held out | C triples | 12 | 0 | 12 | 0 |
| Held out | Previous seven | 3 | 1 | 18 | 2 |
| Held out | All nine | 3 | 1 | 18 | 2 |
| All | d229168 | 15 | 12 | 229 | 0 |
| All | Zig | 124 | 0 | 130 | 2 |
| All | Rust | 175 | 0 | 81 | 0 |
| All | C triples | 106 | 1 | 149 | 0 |
| All | Previous seven | 60 | 4 | 190 | 2 |
| All | All nine | 59 | 5 | 190 | 2 |

### All comparisons

The [CSV](history/window-triples/comparisons.csv) has a row for each width, engine and input. It includes each individual verdict, the minimum and maximum field margin, the maximum duplicate gap and the number of zero-duration samples. Margins and gaps are in milliseconds.

Each name in the last column had the smallest margin against its local copy of Slop in at least one schedule. A negative margin favors the peer. The comparisons use unrounded samples and the precision check described above.

| Width | Engine | Input | d229168 | Zig | Rust | C triples | Previous seven | All nine | Smallest margins |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | node | valid | uncertain | lead | lead | lead | lead | lead | C resume, C triples |
| i32 | node | edges | uncertain | lead | lead | lead | lead | lead | C resume, C triples |
| i32 | node | scattered | uncertain | lead | lead | lead | uncertain | uncertain | C recent, C lanes, C resume, C triples |
| i32 | node | burst | uncertain | lead | lead | uncertain | uncertain | uncertain | C lanes, C resume, C triples |
| i32 | node | invalid | uncertain | lead | lead | uncertain | uncertain | uncertain | C lanes, C sparse, C triples |
| i32 | node | pulse | uncertain | lead | lead | lead | lead | lead | C lanes, C resume, C triples |
| i32 | node | sparse | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C resume, C sparse |
| i32 | node | above | uncertain | lead | lead | uncertain | uncertain | uncertain | C lanes, C triples |
| i32 | node | intervals | uncertain | lead | lead | lead | lead | lead | C recent, C resume, C pairs |
| i32 | node | short | lead | lead | lead | lead | lead | lead | C, C recent |
| i32 | node | irregular | uncertain | uncertain | lead | lead | uncertain | uncertain | Zig |
| i32 | node | islands | uncertain | lead | lead | uncertain | lead | uncertain | C lanes, C resume, C triples |
| i32 | node | switch | uncertain | lead | lead | lead | lead | lead | C sparse, C triples |
| i32 | node | bands | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | node | drift | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | node | mixedHigh | uncertain | lead | lead | uncertain | uncertain | uncertain | C resume |
| i32 | node | rotate | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | node | gaps | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | node | couple | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | node | dense | uncertain | lead | lead | lead | lead | lead | C sparse |
| i32 | node | steps | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | node | patches | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | node | salt | uncertain | lead | lead | lead | lead | lead | C sparse, C pairs, C triples |
| i32 | node | spray | uncertain | lead | lead | lead | lead | lead | C, Zig |
| i32 | node | rare | uncertain | lead | lead | lead | lead | lead | C pairs, C triples |
| i32 | node | twins | uncertain | lead | lead | lead | lead | lead | C pairs, C triples |
| i32 | node | mist | uncertain | lead | lead | lead | lead | lead | C sparse, C pairs |
| i32 | node | shower | uncertain | lead | lead | lead | lead | lead | Zig |
| i32 | node | triplets | lead | lead | lead | lead | lead | lead | C triples |
| i32 | node | steady | uncertain | lead | lead | lead | uncertain | uncertain | C sparse |
| i32 | node | broken | uncertain | uncertain | lead | uncertain | uncertain | uncertain | Zig |
| i32 | node | quartets | lead | lead | lead | lead | lead | lead | Zig |
| i32 | chromium | valid | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C sparse |
| i32 | chromium | edges | uncertain | lead | lead | lead | uncertain | uncertain | C recent, C sparse |
| i32 | chromium | scattered | uncertain | lead | lead | lead | lead | lead | C recent, C lanes, C resume, C sparse |
| i32 | chromium | burst | uncertain | lead | lead | lead | uncertain | uncertain | C recent, C sparse |
| i32 | chromium | invalid | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | chromium | pulse | uncertain | lead | lead | lead | uncertain | uncertain | C recent, C lanes, C sparse |
| i32 | chromium | sparse | uncertain | lead | lead | lead | lead | lead | C recent, C lanes, C resume, C sparse |
| i32 | chromium | above | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C triples |
| i32 | chromium | intervals | uncertain | lead | lead | lead | uncertain | uncertain | C recent, C sparse |
| i32 | chromium | short | uncertain | uncertain | lead | lead | uncertain | uncertain | C, C recent, C lanes |
| i32 | chromium | irregular | uncertain | uncertain | lead | lead | uncertain | uncertain | Zig, C lanes |
| i32 | chromium | islands | uncertain | lead | lead | lead | uncertain | uncertain | C recent, C sparse |
| i32 | chromium | switch | uncertain | lead | lead | lead | uncertain | uncertain | C lanes, C sparse |
| i32 | chromium | bands | uncertain | lead | lead | lead | uncertain | uncertain | C recent |
| i32 | chromium | drift | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | chromium | mixedHigh | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C resume |
| i32 | chromium | rotate | uncertain | lead | lead | lead | uncertain | uncertain | C lanes, C resume |
| i32 | chromium | gaps | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | chromium | couple | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | chromium | dense | uncertain | lead | lead | lead | uncertain | uncertain | C sparse |
| i32 | chromium | steps | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | chromium | patches | uncertain | lead | lead | lead | uncertain | uncertain | C resume |
| i32 | chromium | salt | uncertain | lead | lead | lead | lead | lead | C sparse, C pairs, C triples |
| i32 | chromium | spray | uncertain | lead | lead | lead | lead | lead | Zig |
| i32 | chromium | rare | uncertain | lead | lead | lead | lead | lead | C sparse, C pairs, C triples |
| i32 | chromium | twins | uncertain | lead | lead | lead | lead | lead | C triples |
| i32 | chromium | mist | uncertain | lead | lead | lead | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | chromium | shower | uncertain | lead | lead | lead | lead | lead | Zig, C recent, C resume, C pairs |
| i32 | chromium | triplets | lead | lead | lead | lead | lead | lead | C triples |
| i32 | chromium | steady | uncertain | lead | lead | lead | uncertain | uncertain | C sparse |
| i32 | chromium | broken | uncertain | uncertain | lead | uncertain | uncertain | uncertain | Zig |
| i32 | chromium | quartets | uncertain | uncertain | lead | lead | uncertain | uncertain | Zig |
| i32 | firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | firefox | edges | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | firefox | scattered | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C pairs, C triples |
| i32 | firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i32 | firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C sparse, C pairs |
| i32 | firefox | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C resume, C sparse, C pairs |
| i32 | firefox | sparse | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C resume, C sparse, C pairs, C triples |
| i32 | firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse |
| i32 | firefox | short | uncertain | uncertain | lead | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C sparse, C triples |
| i32 | firefox | irregular | uncertain | uncertain | lead | uncertain | tie | tie | Zig, C lanes, C resume, C pairs, C triples |
| i32 | firefox | islands | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | firefox | switch | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C resume, C sparse, C pairs |
| i32 | firefox | bands | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | firefox | drift | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C sparse, C pairs, C triples |
| i32 | firefox | mixedHigh | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C triples |
| i32 | firefox | rotate | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse |
| i32 | firefox | gaps | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | firefox | couple | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | firefox | dense | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | firefox | steps | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C triples |
| i32 | firefox | patches | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i32 | firefox | salt | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C sparse, C pairs, C triples |
| i32 | firefox | spray | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C sparse, C pairs, C triples, Rust |
| i32 | firefox | rare | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | firefox | twins | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | firefox | mist | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | firefox | shower | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, C lanes, C resume, C pairs, C triples |
| i32 | firefox | triplets | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, C resume, C pairs, C triples |
| i32 | firefox | steady | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C sparse, C pairs, C triples |
| i32 | firefox | broken | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs, C triples |
| i32 | firefox | quartets | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse, C pairs |
| i32 | webkit | valid | uncertain | lead | lead | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | edges | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | scattered | uncertain | lead | lead | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | webkit | burst | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C pairs, C triples |
| i32 | webkit | pulse | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | sparse | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | above | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | intervals | tie | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | short | uncertain | uncertain | lead | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | irregular | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | islands | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C pairs |
| i32 | webkit | switch | tie | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | bands | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | drift | tie | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | mixedHigh | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | webkit | rotate | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | webkit | gaps | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | webkit | couple | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | webkit | dense | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | webkit | steps | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | webkit | patches | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | webkit | salt | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | webkit | spray | tie | lead | lead | lead | uncertain | uncertain | C, Zig, C sparse, C pairs, C triples |
| i32 | webkit | rare | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | webkit | twins | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | webkit | mist | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i32 | webkit | shower | tie | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i32 | webkit | triplets | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C triples |
| i32 | webkit | steady | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | webkit | broken | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i32 | webkit | quartets | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs, C triples |
| i64 | node | valid | uncertain | lead | lead | lead | lead | lead | C resume, C triples |
| i64 | node | edges | uncertain | lead | lead | lead | lead | lead | C triples |
| i64 | node | scattered | uncertain | lead | lead | lead | lead | lead | C recent, C resume |
| i64 | node | burst | uncertain | lead | lead | lead | lead | lead | C triples |
| i64 | node | invalid | uncertain | lead | lead | uncertain | uncertain | uncertain | C lanes, C resume, C triples |
| i64 | node | pulse | uncertain | lead | lead | lead | lead | lead | C lanes, C triples |
| i64 | node | sparse | uncertain | lead | lead | lead | lead | lead | C recent, C resume |
| i64 | node | above | uncertain | lead | lead | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i64 | node | intervals | uncertain | lead | lead | lead | lead | lead | C recent, C resume |
| i64 | node | short | uncertain | lead | lead | lead | lead | lead | Zig, C resume |
| i64 | node | irregular | uncertain | uncertain | lead | lead | uncertain | uncertain | Zig |
| i64 | node | islands | uncertain | lead | lead | lead | lead | lead | C recent, C triples |
| i64 | node | switch | uncertain | lead | lead | lead | uncertain | uncertain | C recent, C resume |
| i64 | node | bands | uncertain | lead | lead | lead | lead | lead | C triples |
| i64 | node | drift | uncertain | lead | lead | lead | lead | lead | C recent, C lanes, C resume |
| i64 | node | mixedHigh | lead | lead | lead | lead | lead | lead | C lanes |
| i64 | node | rotate | uncertain | lead | lead | lead | lead | lead | C lanes |
| i64 | node | gaps | uncertain | uncertain | lead | lead | uncertain | uncertain | Zig |
| i64 | node | couple | uncertain | lead | lead | lead | lead | lead | Zig |
| i64 | node | dense | lead | lead | lead | lead | lead | lead | Zig |
| i64 | node | steps | uncertain | lead | lead | lead | lead | lead | Zig |
| i64 | node | patches | uncertain | lead | lead | lead | lead | lead | Zig |
| i64 | node | salt | uncertain | lead | lead | lead | lead | lead | Zig |
| i64 | node | spray | lead | lead | lead | lead | lead | lead | Zig |
| i64 | node | rare | uncertain | lead | lead | lead | lead | lead | Zig |
| i64 | node | twins | uncertain | lead | lead | lead | lead | lead | Zig |
| i64 | node | mist | lead | lead | lead | lead | lead | lead | Zig |
| i64 | node | shower | lead | lead | lead | lead | lead | lead | Zig |
| i64 | node | triplets | lead | lead | lead | lead | lead | lead | Zig |
| i64 | node | steady | lead | lead | lead | lead | lead | lead | Zig |
| i64 | node | broken | uncertain | loss | lead | lead | loss | loss | Zig |
| i64 | node | quartets | lead | uncertain | lead | lead | uncertain | uncertain | Zig |
| i64 | chromium | valid | uncertain | lead | lead | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i64 | chromium | edges | uncertain | lead | lead | uncertain | uncertain | uncertain | C resume, C sparse |
| i64 | chromium | scattered | uncertain | lead | lead | lead | lead | lead | C lanes, C resume, C sparse, C pairs, C triples |
| i64 | chromium | burst | uncertain | lead | lead | uncertain | uncertain | uncertain | C lanes, C resume, C sparse |
| i64 | chromium | invalid | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | chromium | pulse | uncertain | lead | lead | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i64 | chromium | sparse | uncertain | lead | lead | lead | lead | lead | C, C recent, C resume, C sparse, C pairs, C triples |
| i64 | chromium | above | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C sparse, C pairs, C triples |
| i64 | chromium | intervals | uncertain | lead | lead | uncertain | uncertain | uncertain | C sparse, C pairs, C triples |
| i64 | chromium | short | uncertain | uncertain | lead | uncertain | uncertain | uncertain | Zig, C sparse, C pairs |
| i64 | chromium | irregular | uncertain | uncertain | lead | lead | uncertain | uncertain | Zig |
| i64 | chromium | islands | uncertain | lead | lead | uncertain | uncertain | uncertain | C resume, C sparse, C triples |
| i64 | chromium | switch | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | chromium | bands | uncertain | lead | lead | uncertain | uncertain | uncertain | C lanes, C resume, C sparse |
| i64 | chromium | drift | uncertain | lead | lead | lead | lead | lead | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | chromium | mixedHigh | uncertain | lead | lead | lead | uncertain | uncertain | C lanes |
| i64 | chromium | rotate | uncertain | lead | lead | lead | uncertain | uncertain | C lanes |
| i64 | chromium | gaps | uncertain | lead | lead | lead | lead | lead | C, Zig |
| i64 | chromium | couple | uncertain | lead | lead | lead | lead | lead | Zig |
| i64 | chromium | dense | lead | uncertain | lead | lead | uncertain | uncertain | Zig |
| i64 | chromium | steps | uncertain | lead | lead | lead | lead | lead | Zig |
| i64 | chromium | patches | uncertain | uncertain | lead | lead | uncertain | uncertain | Zig |
| i64 | chromium | salt | uncertain | uncertain | lead | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | spray | uncertain | uncertain | uncertain | lead | uncertain | uncertain | Zig |
| i64 | chromium | rare | uncertain | lead | lead | lead | lead | lead | Zig |
| i64 | chromium | twins | uncertain | uncertain | lead | lead | uncertain | uncertain | Zig |
| i64 | chromium | mist | uncertain | lead | lead | lead | lead | lead | C, Zig |
| i64 | chromium | shower | uncertain | lead | lead | lead | lead | lead | Zig, C recent, C resume |
| i64 | chromium | triplets | lead | lead | lead | lead | lead | lead | C, Zig |
| i64 | chromium | steady | uncertain | lead | lead | lead | lead | lead | C, Zig |
| i64 | chromium | broken | lead | uncertain | lead | lead | uncertain | uncertain | Zig |
| i64 | chromium | quartets | uncertain | loss | lead | lead | loss | loss | Zig |
| i64 | firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | firefox | edges | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | scattered | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C sparse, C pairs, C triples |
| i64 | firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | firefox | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C sparse, C pairs, C triples |
| i64 | firefox | sparse | uncertain | lead | lead | uncertain | uncertain | tie | C resume, C sparse, C pairs, C triples |
| i64 | firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | firefox | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | short | tie | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | irregular | tie | uncertain | lead | uncertain | tie | tie | Zig, C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | firefox | islands | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | firefox | switch | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | firefox | bands | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | firefox | drift | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | firefox | mixedHigh | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C lanes, C resume, C triples |
| i64 | firefox | rotate | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, C lanes |
| i64 | firefox | gaps | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs, C triples |
| i64 | firefox | couple | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs, C triples, Rust |
| i64 | firefox | dense | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C triples |
| i64 | firefox | steps | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C resume, C sparse, C pairs, C triples, Rust |
| i64 | firefox | patches | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse |
| i64 | firefox | salt | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | firefox | spray | tie | uncertain | lead | lead | uncertain | uncertain | C, Zig, Rust |
| i64 | firefox | rare | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C pairs, C triples |
| i64 | firefox | twins | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs, C triples, Rust |
| i64 | firefox | mist | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | firefox | shower | tie | uncertain | lead | uncertain | uncertain | uncertain | Zig, C recent, C resume |
| i64 | firefox | triplets | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse, C triples, Rust |
| i64 | firefox | steady | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse, C pairs, Rust |
| i64 | firefox | broken | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C triples |
| i64 | firefox | quartets | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C triples |
| i64 | webkit | valid | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | edges | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | scattered | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | burst | tie | uncertain | lead | tie | uncertain | uncertain | C recent, C lanes, C resume, C pairs, C triples |
| i64 | webkit | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C sparse, C pairs, C triples |
| i64 | webkit | pulse | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | sparse | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | above | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | short | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | irregular | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | islands | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | switch | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | bands | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs, C triples |
| i64 | webkit | drift | uncertain | lead | lead | uncertain | uncertain | uncertain | C recent, C resume, C pairs, C triples |
| i64 | webkit | mixedHigh | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C lanes, C resume, C sparse, C triples |
| i64 | webkit | rotate | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C lanes, C sparse, C triples |
| i64 | webkit | gaps | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs, C triples |
| i64 | webkit | couple | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs, C triples, Rust |
| i64 | webkit | dense | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, C sparse, C pairs, C triples |
| i64 | webkit | steps | uncertain | uncertain | uncertain | uncertain | tie | tie | C, C resume, C sparse, C pairs, C triples |
| i64 | webkit | patches | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs, C triples |
| i64 | webkit | salt | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse, C pairs, C triples, Rust |
| i64 | webkit | spray | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume |
| i64 | webkit | rare | uncertain | uncertain | lead | uncertain | uncertain | uncertain | C, C resume, C sparse, C pairs, C triples |
| i64 | webkit | twins | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, C triples |
| i64 | webkit | mist | tie | uncertain | lead | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | webkit | shower | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume |
| i64 | webkit | triplets | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C triples |
| i64 | webkit | steady | uncertain | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | webkit | broken | tie | uncertain | lead | lead | uncertain | uncertain | C, Zig, C sparse |
| i64 | webkit | quartets | uncertain | uncertain | uncertain | lead | tie | tie | C, Zig, C resume, C sparse, Rust |

## Prototype medians

Each cell shows forward / reverse medians in milliseconds for each listed input. A, B and C follow the listed order. Four instances ran per experiment, including the previous compiler. Each instance had four samples per order. See the run records for all fourteen inputs. These measurements did not enter the scored comparison.

| Study | Width | Input | Engine | A, B, C | Prior | A | B | C |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| triple | i32 | triplets | Node | Triple, Packed, Mix | 1.415 / 1.677 | 0.750 / 0.822 | 1.439 / 1.691 | 0.733 / 0.875 |
| triple | i32 | triplets | WebKit | Triple, Packed, Mix | 2.000 / 2.000 | 1.000 / 1.000 | 2.000 / 2.000 | 1.000 / 1.000 |
| triple | i32 | dense | Node | Triple, Packed, Mix | 0.562 / 0.612 | 0.643 / 0.620 | 0.600 / 0.627 | 0.572 / 0.619 |
| triple | i32 | dense | WebKit | Triple, Packed, Mix | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| triple | i32 | spray | Node | Triple, Packed, Mix | 1.746 / 1.786 | 2.070 / 2.165 | 1.855 / 1.893 | 2.245 / 2.207 |
| triple | i32 | spray | WebKit | Triple, Packed, Mix | 2.500 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 | 3.000 / 2.000 |
| triple | i64 | triplets | Node | Triple, Packed, Mix | 2.068 / 1.957 | 1.628 / 1.438 | 2.098 / 1.995 | 1.492 / 1.475 |
| triple | i64 | triplets | WebKit | Triple, Packed, Mix | 2.000 / 2.000 | 2.000 / 1.000 | 2.000 / 2.000 | 2.000 / 1.500 |
| triple | i64 | dense | Node | Triple, Packed, Mix | 1.738 / 1.728 | 1.556 / 1.949 | 1.517 / 1.753 | 1.694 / 1.737 |
| triple | i64 | dense | WebKit | Triple, Packed, Mix | 2.000 / 2.000 | 3.000 / 1.000 | 2.500 / 2.000 | 2.000 / 1.500 |
| triple | i64 | spray | Node | Triple, Packed, Mix | 2.284 / 2.128 | 2.673 / 2.545 | 2.544 / 2.201 | 2.718 / 2.482 |
| triple | i64 | spray | WebKit | Triple, Packed, Mix | 3.000 / 3.000 | 3.000 / 3.000 | 3.000 / 2.500 | 3.000 / 2.500 |
| consecutive | i32 | triplets | Node | Run, Flag, Late | 1.375 / 1.353 | 0.726 / 0.711 | 0.755 / 0.763 | 0.727 / 0.712 |
| consecutive | i32 | triplets | WebKit | Run, Flag, Late | 2.000 / 1.500 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| consecutive | i32 | dense | Node | Run, Flag, Late | 0.545 / 0.547 | 0.581 / 0.547 | 0.592 / 0.595 | 0.554 / 0.527 |
| consecutive | i32 | dense | WebKit | Run, Flag, Late | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 0.000 / 1.000 |
| consecutive | i32 | spray | Node | Run, Flag, Late | 1.595 / 1.609 | 1.644 / 1.627 | 1.866 / 1.875 | 1.812 / 1.811 |
| consecutive | i32 | spray | WebKit | Run, Flag, Late | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 |
| consecutive | i64 | triplets | Node | Run, Flag, Late | 1.933 / 1.913 | 1.468 / 1.308 | 1.529 / 1.331 | 1.476 / 1.345 |
| consecutive | i64 | triplets | WebKit | Run, Flag, Late | 2.000 / 3.000 | 1.000 / 2.000 | 1.500 / 2.000 | 2.000 / 2.000 |
| consecutive | i64 | dense | Node | Run, Flag, Late | 1.635 / 1.660 | 1.612 / 1.759 | 1.615 / 1.761 | 1.639 / 1.711 |
| consecutive | i64 | dense | WebKit | Run, Flag, Late | 2.000 / 2.000 | 2.000 / 2.000 | 1.500 / 2.000 | 1.000 / 2.000 |
| consecutive | i64 | spray | Node | Run, Flag, Late | 2.373 / 2.517 | 2.466 / 2.411 | 2.505 / 2.499 | 3.061 / 2.934 |
| consecutive | i64 | spray | WebKit | Run, Flag, Late | 3.000 / 3.000 | 2.500 / 3.000 | 2.000 / 3.000 | 3.000 / 3.000 |
| shifted | i32 | triplets | Node | Shift, Ones, Join | 1.345 / 1.625 | 0.724 / 0.810 | 0.718 / 0.793 | 0.742 / 0.838 |
| shifted | i32 | triplets | WebKit | Shift, Ones, Join | 2.000 / 1.500 | 1.000 / 1.000 | 1.000 / 1.000 | 1.500 / 1.000 |
| shifted | i32 | dense | Node | Shift, Ones, Join | 0.663 / 0.644 | 0.621 / 0.636 | 0.610 / 0.619 | 0.569 / 0.665 |
| shifted | i32 | dense | WebKit | Shift, Ones, Join | 1.000 / 1.000 | 0.500 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| shifted | i32 | spray | Node | Shift, Ones, Join | 1.641 / 1.884 | 1.881 / 2.130 | 1.622 / 1.840 | 1.869 / 2.131 |
| shifted | i32 | spray | WebKit | Shift, Ones, Join | 2.000 / 2.000 | 3.000 / 2.000 | 2.000 / 2.000 | 2.500 / 2.000 |
| shifted | i64 | triplets | Node | Shift, Ones, Join | 1.996 / 1.937 | 1.453 / 1.464 | 1.476 / 1.365 | 1.439 / 1.466 |
| shifted | i64 | triplets | WebKit | Shift, Ones, Join | 2.000 / 2.500 | 2.000 / 2.000 | 2.000 / 2.000 | 1.500 / 2.000 |
| shifted | i64 | dense | Node | Shift, Ones, Join | 1.837 / 1.749 | 1.877 / 1.836 | 1.722 / 1.755 | 1.634 / 1.739 |
| shifted | i64 | dense | WebKit | Shift, Ones, Join | 2.000 / 2.000 | 1.500 / 2.000 | 2.000 / 2.000 | 1.500 / 2.000 |
| shifted | i64 | spray | Node | Shift, Ones, Join | 2.219 / 2.105 | 2.240 / 2.316 | 2.106 / 2.092 | 2.109 / 2.089 |
| shifted | i64 | spray | WebKit | Shift, Ones, Join | 2.500 / 2.500 | 2.500 / 2.500 | 3.000 / 2.500 | 3.000 / 3.000 |
| quads | i32 | triplets | Node | Small, Edge, Phase | 1.398 / 1.418 | 0.877 / 0.840 | 0.795 / 0.857 | 0.833 / 0.908 |
| quads | i32 | triplets | WebKit | Small, Edge, Phase | 2.000 / 1.500 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| quads | i32 | dense | Node | Small, Edge, Phase | 0.522 / 0.551 | 0.721 / 0.753 | 0.685 / 0.733 | 0.691 / 0.738 |
| quads | i32 | dense | WebKit | Small, Edge, Phase | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| quads | i32 | spray | Node | Small, Edge, Phase | 1.622 / 1.574 | 2.086 / 2.100 | 1.547 / 1.559 | 1.798 / 1.757 |
| quads | i32 | spray | WebKit | Small, Edge, Phase | 2.000 / 2.000 | 2.500 / 3.000 | 2.000 / 2.000 | 2.000 / 2.000 |
| quads | i64 | triplets | Node | Small, Edge, Phase | 1.987 / 1.915 | 1.367 / 1.447 | 1.430 / 1.389 | 1.383 / 1.365 |
| quads | i64 | triplets | WebKit | Small, Edge, Phase | 3.000 / 2.500 | 2.000 / 2.000 | 2.000 / 1.500 | 2.000 / 2.000 |
| quads | i64 | dense | Node | Small, Edge, Phase | 1.839 / 1.712 | 1.610 / 1.802 | 1.618 / 1.796 | 1.696 / 1.854 |
| quads | i64 | dense | WebKit | Small, Edge, Phase | 1.500 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 |
| quads | i64 | spray | Node | Small, Edge, Phase | 2.136 / 2.093 | 2.463 / 2.461 | 2.111 / 2.111 | 2.152 / 2.183 |
| quads | i64 | spray | WebKit | Small, Edge, Phase | 2.000 / 3.000 | 3.000 / 3.000 | 3.000 / 2.000 | 3.000 / 3.000 |
| uniform | i32 | triplets | Node | Flat, Dwords, Same | 1.356 / 1.356 | 0.693 / 0.705 | 0.698 / 0.723 | 0.689 / 0.687 |
| uniform | i32 | triplets | WebKit | Flat, Dwords, Same | 2.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| uniform | i32 | dense | Node | Flat, Dwords, Same | 0.539 / 0.550 | 0.595 / 0.577 | 0.599 / 0.576 | 0.568 / 0.567 |
| uniform | i32 | dense | WebKit | Flat, Dwords, Same | 1.000 / 1.000 | 1.000 / 1.000 | 0.500 / 1.000 | 1.000 / 1.000 |
| uniform | i32 | spray | Node | Flat, Dwords, Same | 1.611 / 1.567 | 1.796 / 1.784 | 1.722 / 1.732 | 1.781 / 1.808 |
| uniform | i32 | spray | WebKit | Flat, Dwords, Same | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 |
| uniform | i64 | triplets | Node | Flat, Dwords, Same | 1.998 / 1.942 | 1.478 / 1.350 | 1.463 / 1.430 | 1.457 / 1.401 |
| uniform | i64 | triplets | WebKit | Flat, Dwords, Same | 2.000 / 3.000 | 2.000 / 2.000 | 1.500 / 1.500 | 1.500 / 1.000 |
| uniform | i64 | dense | Node | Flat, Dwords, Same | 2.192 / 1.675 | 2.136 / 1.665 | 1.749 / 1.312 | 2.150 / 1.655 |
| uniform | i64 | dense | WebKit | Flat, Dwords, Same | 2.000 / 2.000 | 1.500 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 |
| uniform | i64 | spray | Node | Flat, Dwords, Same | 2.246 / 2.124 | 2.178 / 2.132 | 2.096 / 2.098 | 2.150 / 2.188 |
| uniform | i64 | spray | WebKit | Flat, Dwords, Same | 3.000 / 2.000 | 3.000 / 2.500 | 3.000 / 2.500 | 3.000 / 3.000 |
| ahead | i32 | triplets | Node | Ahead, Fewer, Pairwise | 1.358 / 1.392 | 0.694 / 0.704 | 0.800 / 0.801 | 0.733 / 0.706 |
| ahead | i32 | triplets | WebKit | Ahead, Fewer, Pairwise | 2.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| ahead | i32 | dense | Node | Ahead, Fewer, Pairwise | 0.590 / 0.573 | 0.554 / 0.573 | 0.687 / 0.696 | 0.545 / 0.556 |
| ahead | i32 | dense | WebKit | Ahead, Fewer, Pairwise | 0.500 / 0.500 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 0.500 |
| ahead | i32 | spray | Node | Ahead, Fewer, Pairwise | 1.571 / 1.684 | 1.603 / 1.628 | 1.508 / 1.592 | 1.586 / 1.678 |
| ahead | i32 | spray | WebKit | Ahead, Fewer, Pairwise | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 |
| ahead | i64 | triplets | Node | Ahead, Fewer, Pairwise | 2.049 / 1.856 | 1.503 / 1.318 | 1.346 / 1.324 | 1.442 / 1.424 |
| ahead | i64 | triplets | WebKit | Ahead, Fewer, Pairwise | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 1.500 | 2.000 / 2.000 |
| ahead | i64 | dense | Node | Ahead, Fewer, Pairwise | 1.780 / 1.711 | 1.745 / 1.725 | 1.725 / 1.715 | 1.774 / 1.673 |
| ahead | i64 | dense | WebKit | Ahead, Fewer, Pairwise | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 | 1.000 / 2.000 |
| ahead | i64 | spray | Node | Ahead, Fewer, Pairwise | 2.155 / 2.122 | 2.134 / 2.081 | 2.050 / 2.040 | 2.192 / 2.158 |
| ahead | i64 | spray | WebKit | Ahead, Fewer, Pairwise | 3.000 / 2.500 | 3.000 / 3.000 | 2.500 / 3.000 | 3.000 / 3.000 |
| compact | i32 | triplets | Node | Plain, Invert, Octets | 1.367 / 1.382 | 0.752 / 0.766 | 0.759 / 0.755 | 0.736 / 0.711 |
| compact | i32 | triplets | WebKit | Plain, Invert, Octets | 2.000 / 2.500 | 1.000 / 1.000 | 1.000 / 1.000 | 1.500 / 1.000 |
| compact | i32 | dense | Node | Plain, Invert, Octets | 0.547 / 0.593 | 0.581 / 0.649 | 0.552 / 0.622 | 0.553 / 0.654 |
| compact | i32 | dense | WebKit | Plain, Invert, Octets | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| compact | i32 | spray | Node | Plain, Invert, Octets | 1.631 / 1.860 | 1.941 / 2.248 | 2.001 / 2.187 | 1.957 / 2.282 |
| compact | i32 | spray | WebKit | Plain, Invert, Octets | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.500 | 2.000 / 3.000 |
| compact | i64 | triplets | Node | Plain, Invert, Octets | 2.081 / 1.993 | 1.481 / 1.363 | 1.431 / 1.363 | 1.524 / 1.315 |
| compact | i64 | triplets | WebKit | Plain, Invert, Octets | 2.500 / 2.000 | 2.000 / 1.500 | 2.000 / 2.000 | 2.000 / 2.000 |
| compact | i64 | dense | Node | Plain, Invert, Octets | 1.749 / 1.939 | 1.816 / 1.728 | 1.734 / 1.846 | 1.764 / 2.010 |
| compact | i64 | dense | WebKit | Plain, Invert, Octets | 2.000 / 1.500 | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 |
| compact | i64 | spray | Node | Plain, Invert, Octets | 2.130 / 2.163 | 2.166 / 2.127 | 2.120 / 2.216 | 2.257 / 2.192 |
| compact | i64 | spray | WebKit | Plain, Invert, Octets | 3.000 / 2.000 | 2.500 / 3.000 | 3.000 / 2.500 | 3.000 / 2.500 |

## Execution counts

Skipped and Idle count empty blocks. Idle rewrites the current private cell with its previous value. Single, Pair and Triple count blocks updated directly. Individual rows omit classified groups and the final three rows. Three counts all blocks tested with three matches, including the adjacent triples processed directly. More counts blocks with at least four matches.

| Width | Input | Build | Scans | Skipped | Idle | Single | Pair | Triple | Individual rows | Three | More |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | valid | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | valid | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | edges | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 248,640 | 0 | 0 |
| i32 | edges | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 248,640 | 0 | 0 |
| i32 | scattered | Prior | 1,031 | 0 | 0 | 0 | 6 | 0 | 2,092,640 | 31 | 1,000 |
| i32 | scattered | Slop | 1,033 | 0 | 0 | 0 | 6 | 2 | 2,092,624 | 31 | 1,004 |
| i32 | burst | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | burst | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | invalid | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | invalid | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | pulse | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 16,384 | 0 | 0 |
| i32 | pulse | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 16,384 | 0 | 0 |
| i32 | sparse | Prior | 1,025 | 0 | 0 | 0 | 0 | 0 | 2,026,248 | 1 | 1,024 |
| i32 | sparse | Slop | 1,025 | 0 | 0 | 0 | 0 | 0 | 2,026,248 | 1 | 1,024 |
| i32 | above | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | above | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | intervals | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 340,080 | 0 | 0 |
| i32 | intervals | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 340,080 | 0 | 0 |
| i32 | short | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 599,184 | 0 | 0 |
| i32 | short | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 599,184 | 0 | 0 |
| i32 | irregular | Prior | 1,498 | 0 | 610 | 280 | 315 | 0 | 1,781,888 | 347 | 1,151 |
| i32 | irregular | Slop | 1,959 | 1 | 1,298 | 410 | 481 | 482 | 1,683,744 | 502 | 1,939 |
| i32 | islands | Prior | 512 | 0 | 0 | 0 | 0 | 0 | 131,072 | 0 | 512 |
| i32 | islands | Slop | 512 | 0 | 0 | 0 | 0 | 0 | 131,072 | 0 | 512 |
| i32 | switch | Prior | 257 | 0 | 0 | 0 | 1 | 0 | 394,308 | 10 | 247 |
| i32 | switch | Slop | 259 | 0 | 0 | 0 | 1 | 2 | 397,288 | 10 | 251 |
| i32 | bands | Prior | 513 | 0 | 0 | 0 | 2 | 0 | 520,576 | 17 | 496 |
| i32 | bands | Slop | 513 | 0 | 0 | 0 | 2 | 2 | 520,572 | 17 | 498 |
| i32 | drift | Prior | 1,019 | 0 | 0 | 0 | 5 | 0 | 1,430,240 | 32 | 987 |
| i32 | drift | Slop | 1,021 | 0 | 0 | 0 | 5 | 2 | 1,430,224 | 32 | 991 |
| i32 | mixedHigh | Prior | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i32 | mixedHigh | Slop | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i32 | rotate | Prior | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i32 | rotate | Slop | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i32 | gaps | Prior | 1 | 258,022 | 0 | 4,120 | 0 | 0 | 16 | 0 | 0 |
| i32 | gaps | Slop | 1 | 258,022 | 0 | 4,120 | 0 | 0 | 16 | 0 | 0 |
| i32 | couple | Prior | 1 | 257,507 | 0 | 1,030 | 3,605 | 0 | 16 | 0 | 0 |
| i32 | couple | Slop | 1 | 257,507 | 0 | 1,030 | 3,605 | 0 | 16 | 0 | 0 |
| i32 | dense | Prior | 1 | 227,742 | 21 | 34,379 | 0 | 0 | 16 | 0 | 0 |
| i32 | dense | Slop | 1 | 227,742 | 21 | 34,379 | 0 | 0 | 16 | 0 | 0 |
| i32 | steps | Prior | 8,192 | 245,758 | 0 | 0 | 0 | 0 | 98,312 | 0 | 8,191 |
| i32 | steps | Slop | 8,192 | 245,758 | 0 | 0 | 0 | 0 | 98,312 | 0 | 8,191 |
| i32 | patches | Prior | 2,314 | 242,292 | 14,482 | 505 | 558 | 0 | 27,896 | 417 | 1,896 |
| i32 | patches | Slop | 2,089 | 237,224 | 19,511 | 547 | 577 | 432 | 25,496 | 432 | 2,088 |
| i32 | salt | Prior | 57 | 229,899 | 1,212 | 29,278 | 1,614 | 0 | 1,128 | 54 | 2 |
| i32 | salt | Slop | 56 | 229,901 | 1,212 | 29,278 | 1,614 | 1 | 1,104 | 54 | 2 |
| i32 | spray | Prior | 2,754 | 59,241 | 94,763 | 82,029 | 19,231 | 0 | 55,036 | 2,517 | 236 |
| i32 | spray | Slop | 2,476 | 64,089 | 90,127 | 82,111 | 19,279 | 270 | 50,140 | 2,508 | 237 |
| i32 | rare | Prior | 1 | 254,107 | 0 | 7,922 | 113 | 0 | 16 | 0 | 0 |
| i32 | rare | Slop | 1 | 254,107 | 0 | 7,922 | 113 | 0 | 16 | 0 | 0 |
| i32 | twins | Prior | 164 | 239,420 | 4,562 | 3,961 | 13,815 | 0 | 3,088 | 83 | 80 |
| i32 | twins | Slop | 164 | 239,420 | 4,562 | 3,961 | 13,815 | 0 | 3,088 | 83 | 80 |
| i32 | mist | Prior | 405 | 187,551 | 15,312 | 52,470 | 5,907 | 0 | 7,232 | 386 | 18 |
| i32 | mist | Slop | 374 | 189,557 | 13,333 | 52,478 | 5,901 | 34 | 6,728 | 388 | 19 |
| i32 | shower | Prior | 10,024 | 6,867 | 43,923 | 58,271 | 29,108 | 0 | 991,768 | 8,326 | 1,698 |
| i32 | shower | Slop | 9,946 | 7,342 | 48,347 | 63,764 | 32,153 | 978 | 876,452 | 9,070 | 1,854 |
| i32 | triplets | Prior | 10,263 | 157,210 | 45,753 | 3,439 | 3,466 | 0 | 418,168 | 10,151 | 111 |
| i32 | triplets | Slop | 145 | 240,320 | 1,741 | 3,904 | 3,920 | 11,910 | 2,792 | 11,928 | 126 |
| i32 | steady | Prior | 1 | 213,350 | 22 | 48,770 | 0 | 0 | 16 | 0 | 0 |
| i32 | steady | Slop | 1 | 213,350 | 22 | 48,770 | 0 | 0 | 16 | 0 | 0 |
| i32 | broken | Prior | 8,944 | 142,898 | 72,135 | 5,366 | 5,404 | 0 | 290,720 | 8,847 | 96 |
| i32 | broken | Slop | 8,944 | 142,898 | 72,135 | 5,366 | 5,404 | 0 | 290,720 | 8,847 | 96 |
| i32 | quartets | Prior | 11,640 | 174,832 | 23,583 | 1,737 | 3,190 | 0 | 470,096 | 3,393 | 8,246 |
| i32 | quartets | Slop | 9,075 | 145,865 | 72,970 | 3,656 | 3,590 | 3,671 | 258,888 | 3,691 | 9,054 |
| i64 | valid | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | valid | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | edges | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 248,640 | 0 | 0 |
| i64 | edges | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 248,640 | 0 | 0 |
| i64 | scattered | Prior | 1,031 | 0 | 0 | 0 | 6 | 0 | 2,092,640 | 31 | 1,000 |
| i64 | scattered | Slop | 1,033 | 0 | 0 | 0 | 6 | 2 | 2,092,624 | 31 | 1,004 |
| i64 | burst | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | burst | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | invalid | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | invalid | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | pulse | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 16,384 | 0 | 0 |
| i64 | pulse | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 16,384 | 0 | 0 |
| i64 | sparse | Prior | 1,025 | 0 | 0 | 0 | 0 | 0 | 2,026,248 | 1 | 1,024 |
| i64 | sparse | Slop | 1,025 | 0 | 0 | 0 | 0 | 0 | 2,026,248 | 1 | 1,024 |
| i64 | above | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | above | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | intervals | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 340,080 | 0 | 0 |
| i64 | intervals | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 340,080 | 0 | 0 |
| i64 | short | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 599,184 | 0 | 0 |
| i64 | short | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 599,184 | 0 | 0 |
| i64 | irregular | Prior | 1,498 | 0 | 610 | 280 | 315 | 0 | 1,781,888 | 347 | 1,151 |
| i64 | irregular | Slop | 1,959 | 1 | 1,298 | 410 | 481 | 482 | 1,683,744 | 502 | 1,939 |
| i64 | islands | Prior | 512 | 0 | 0 | 0 | 0 | 0 | 131,072 | 0 | 512 |
| i64 | islands | Slop | 512 | 0 | 0 | 0 | 0 | 0 | 131,072 | 0 | 512 |
| i64 | switch | Prior | 257 | 0 | 0 | 0 | 1 | 0 | 394,308 | 10 | 247 |
| i64 | switch | Slop | 259 | 0 | 0 | 0 | 1 | 2 | 397,288 | 10 | 251 |
| i64 | bands | Prior | 513 | 0 | 0 | 0 | 2 | 0 | 520,576 | 17 | 496 |
| i64 | bands | Slop | 513 | 0 | 0 | 0 | 2 | 2 | 520,572 | 17 | 498 |
| i64 | drift | Prior | 1,019 | 0 | 0 | 0 | 5 | 0 | 1,430,240 | 32 | 987 |
| i64 | drift | Slop | 1,021 | 0 | 0 | 0 | 5 | 2 | 1,430,224 | 32 | 991 |
| i64 | mixedHigh | Prior | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i64 | mixedHigh | Slop | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i64 | rotate | Prior | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i64 | rotate | Slop | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i64 | gaps | Prior | 1 | 258,022 | 0 | 4,120 | 0 | 0 | 16 | 0 | 0 |
| i64 | gaps | Slop | 1 | 258,022 | 0 | 4,120 | 0 | 0 | 16 | 0 | 0 |
| i64 | couple | Prior | 1 | 257,507 | 0 | 1,030 | 3,605 | 0 | 16 | 0 | 0 |
| i64 | couple | Slop | 1 | 257,507 | 0 | 1,030 | 3,605 | 0 | 16 | 0 | 0 |
| i64 | dense | Prior | 1 | 227,742 | 21 | 34,379 | 0 | 0 | 16 | 0 | 0 |
| i64 | dense | Slop | 1 | 227,742 | 21 | 34,379 | 0 | 0 | 16 | 0 | 0 |
| i64 | steps | Prior | 8,192 | 245,758 | 0 | 0 | 0 | 0 | 98,312 | 0 | 8,191 |
| i64 | steps | Slop | 8,192 | 245,758 | 0 | 0 | 0 | 0 | 98,312 | 0 | 8,191 |
| i64 | patches | Prior | 2,314 | 242,292 | 14,482 | 505 | 558 | 0 | 27,896 | 417 | 1,896 |
| i64 | patches | Slop | 2,089 | 237,224 | 19,511 | 547 | 577 | 432 | 25,496 | 432 | 2,088 |
| i64 | salt | Prior | 57 | 229,899 | 1,212 | 29,278 | 1,614 | 0 | 1,128 | 54 | 2 |
| i64 | salt | Slop | 56 | 229,901 | 1,212 | 29,278 | 1,614 | 1 | 1,104 | 54 | 2 |
| i64 | spray | Prior | 2,754 | 59,241 | 94,763 | 82,029 | 19,231 | 0 | 55,036 | 2,517 | 236 |
| i64 | spray | Slop | 2,476 | 64,089 | 90,127 | 82,111 | 19,279 | 270 | 50,140 | 2,508 | 237 |
| i64 | rare | Prior | 1 | 254,107 | 0 | 7,922 | 113 | 0 | 16 | 0 | 0 |
| i64 | rare | Slop | 1 | 254,107 | 0 | 7,922 | 113 | 0 | 16 | 0 | 0 |
| i64 | twins | Prior | 164 | 239,420 | 4,562 | 3,961 | 13,815 | 0 | 3,088 | 83 | 80 |
| i64 | twins | Slop | 164 | 239,420 | 4,562 | 3,961 | 13,815 | 0 | 3,088 | 83 | 80 |
| i64 | mist | Prior | 405 | 187,551 | 15,312 | 52,470 | 5,907 | 0 | 7,232 | 386 | 18 |
| i64 | mist | Slop | 374 | 189,557 | 13,333 | 52,478 | 5,901 | 34 | 6,728 | 388 | 19 |
| i64 | shower | Prior | 10,024 | 6,867 | 43,923 | 58,271 | 29,108 | 0 | 991,768 | 8,326 | 1,698 |
| i64 | shower | Slop | 9,946 | 7,342 | 48,347 | 63,764 | 32,153 | 978 | 876,452 | 9,070 | 1,854 |
| i64 | triplets | Prior | 10,263 | 157,210 | 45,753 | 3,439 | 3,466 | 0 | 418,168 | 10,151 | 111 |
| i64 | triplets | Slop | 145 | 240,320 | 1,741 | 3,904 | 3,920 | 11,910 | 2,792 | 11,928 | 126 |
| i64 | steady | Prior | 1 | 213,350 | 22 | 48,770 | 0 | 0 | 16 | 0 | 0 |
| i64 | steady | Slop | 1 | 213,350 | 22 | 48,770 | 0 | 0 | 16 | 0 | 0 |
| i64 | broken | Prior | 8,944 | 142,898 | 72,135 | 5,366 | 5,404 | 0 | 290,720 | 8,847 | 96 |
| i64 | broken | Slop | 8,944 | 142,898 | 72,135 | 5,366 | 5,404 | 0 | 290,720 | 8,847 | 96 |
| i64 | quartets | Prior | 11,640 | 174,832 | 23,583 | 1,737 | 3,190 | 0 | 470,096 | 3,393 | 8,246 |
| i64 | quartets | Slop | 9,075 | 145,865 | 72,970 | 3,656 | 3,590 | 3,671 | 258,888 | 3,691 | 9,054 |

## Generated code

Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the batch function. The last column compares the two normalized WebKit listings.

| Width | Program | Wasm bytes | V8 bytes | Open lines | Reserved lines | WebKit code |
| --- | --- | --- | --- | --- | --- | --- |
| i32 | Prior | 1978 | 3128 | 615 | 783 | different |
| i32 | C | 458 | 516 | 59 | 115 | different |
| i32 | Zig | 470 | 500 | 57 | 130 | different |
| i32 | C recent | 1496 | 2124 | 330 | 669 | different |
| i32 | C lanes | 1760 | 2572 | 382 | 786 | different |
| i32 | C resume | 1700 | 2836 | 372 | 714 | different |
| i32 | C sparse | 1870 | 2628 | 401 | 806 | different |
| i32 | C pairs | 2008 | 2760 | 429 | 875 | different |
| i32 | C triples | 2249 | 3020 | 476 | 1021 | different |
| i32 | Rust | 637 | 312 | 99 | 146 | different |
| i32 | Slop | 2191 | 3384 | 737 | 906 | different |
| i64 | Prior | 2035 | 2824 | 693 | 828 | different |
| i64 | C | 462 | 516 | 59 | 114 | different |
| i64 | Zig | 474 | 504 | 57 | 130 | different |
| i64 | C recent | 1503 | 2268 | 309 | 687 | different |
| i64 | C lanes | 1770 | 2780 | 401 | 786 | different |
| i64 | C resume | 1759 | 3176 | 382 | 735 | different |
| i64 | C sparse | 1923 | 2840 | 401 | 831 | different |
| i64 | C pairs | 2199 | 3208 | 510 | 980 | different |
| i64 | C triples | 2478 | 3472 | 560 | 1106 | different |
| i64 | Rust | 656 | 320 | 97 | 144 | different |
| i64 | Slop | 2498 | 3016 | 819 | 993 | different |

## Run records

Elapsed seconds include startup, preparation and checks. Timed seconds include only recorded calls. The [observer times](history/window-triples/elapsed.json) are relative to each run.

| Run | Rounds | Calls | Zeros | Elapsed s | Timed s | Host samples | Warnings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [i32-triple.json](history/window-triples/i32-triple.json) | 224 | 896 | 29 | 26.577 | 1.326 | 29 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-consecutive.json](history/window-triples/i32-consecutive.json) | 224 | 896 | 40 | 24.868 | 1.216 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-shifted.json](history/window-triples/i32-shifted.json) | 224 | 896 | 33 | 27.656 | 1.362 | 30 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-quads.json](history/window-triples/i32-quads.json) | 224 | 896 | 14 | 23.818 | 1.339 | 26 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-uniform.json](history/window-triples/i32-uniform.json) | 224 | 896 | 32 | 25.081 | 1.236 | 28 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-ahead.json](history/window-triples/i32-ahead.json) | 224 | 896 | 41 | 25.263 | 1.246 | 28 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-compact.json](history/window-triples/i32-compact.json) | 224 | 896 | 29 | 24.571 | 1.311 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-simple-open.json](history/window-triples/i32-simple-open.json) | 1024 | 4096 | 140 | 105.600 | 8.103 | 108 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-languages-open.json](history/window-triples/i32-languages-open.json) | 1024 | 4096 | 173 | 110.876 | 8.729 | 113 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-groups-open.json](history/window-triples/i32-groups-open.json) | 1024 | 4096 | 171 | 105.594 | 8.779 | 108 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-singles-open.json](history/window-triples/i32-singles-open.json) | 1024 | 4096 | 258 | 124.669 | 6.426 | 127 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-updates-open.json](history/window-triples/i32-updates-open.json) | 1024 | 4096 | 284 | 122.693 | 6.142 | 125 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-simple-reserved.json](history/window-triples/i32-simple-reserved.json) | 1024 | 4096 | 117 | 122.368 | 8.294 | 125 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-languages-reserved.json](history/window-triples/i32-languages-reserved.json) | 1024 | 4096 | 201 | 103.048 | 8.659 | 106 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-groups-reserved.json](history/window-triples/i32-groups-reserved.json) | 1024 | 4096 | 188 | 102.298 | 9.328 | 105 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-singles-reserved.json](history/window-triples/i32-singles-reserved.json) | 1024 | 4096 | 254 | 98.637 | 6.994 | 101 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-updates-reserved.json](history/window-triples/i32-updates-reserved.json) | 1024 | 4096 | 234 | 98.496 | 6.644 | 101 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-triple.json](history/window-triples/i64-triple.json) | 224 | 896 | 0 | 43.350 | 1.821 | 46 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-consecutive.json](history/window-triples/i64-consecutive.json) | 224 | 896 | 0 | 45.633 | 1.862 | 48 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-shifted.json](history/window-triples/i64-shifted.json) | 224 | 896 | 0 | 42.047 | 1.749 | 45 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-quads.json](history/window-triples/i64-quads.json) | 224 | 896 | 0 | 40.805 | 1.814 | 43 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-uniform.json](history/window-triples/i64-uniform.json) | 224 | 896 | 0 | 41.707 | 1.780 | 44 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-ahead.json](history/window-triples/i64-ahead.json) | 224 | 896 | 0 | 42.288 | 1.843 | 45 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-compact.json](history/window-triples/i64-compact.json) | 224 | 896 | 0 | 42.892 | 1.831 | 45 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-simple-open.json](history/window-triples/i64-simple-open.json) | 1024 | 4096 | 10 | 159.922 | 8.781 | 162 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-languages-open.json](history/window-triples/i64-languages-open.json) | 1024 | 4096 | 27 | 160.779 | 9.169 | 163 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-groups-open.json](history/window-triples/i64-groups-open.json) | 1024 | 4096 | 11 | 157.182 | 9.484 | 160 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-singles-open.json](history/window-triples/i64-singles-open.json) | 1024 | 4096 | 12 | 159.395 | 8.399 | 162 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-updates-open.json](history/window-triples/i64-updates-open.json) | 1024 | 4096 | 9 | 157.223 | 8.638 | 160 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-simple-reserved.json](history/window-triples/i64-simple-reserved.json) | 1024 | 4096 | 6 | 158.203 | 9.447 | 161 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-languages-reserved.json](history/window-triples/i64-languages-reserved.json) | 1024 | 4096 | 21 | 157.737 | 9.780 | 160 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-groups-reserved.json](history/window-triples/i64-groups-reserved.json) | 1024 | 4096 | 9 | 158.572 | 10.365 | 161 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-singles-reserved.json](history/window-triples/i64-singles-reserved.json) | 1024 | 4096 | 14 | 157.089 | 9.105 | 160 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-updates-reserved.json](history/window-triples/i64-updates-reserved.json) | 1024 | 4096 | 12 | 156.551 | 9.278 | 159 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Medians in milliseconds

Each group has four timing columns. Slop B duplicates Slop. Gap is the largest absolute difference between copies within a group. Zero flags any zero sample in the five groups.

### i32 on Node v26.14.0

| Input | Layout | Order | Slop | C | Zig | Slop B | Slop | Prior | Rust | Slop B | Slop | C recent | C lanes | Slop B | Slop | C resume | C sparse | Slop B | Slop | C pairs | C triples | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.406 | 2.395 | 2.188 | 1.415 | 1.454 | 1.453 | 5.615 | 1.454 | 1.397 | 1.733 | 1.575 | 1.383 | 1.382 | 1.610 | 1.767 | 1.388 | 1.445 | 1.786 | 1.617 | 1.444 | 0.014 |  |
| valid | open | reverse | 1.374 | 2.298 | 2.133 | 1.385 | 1.379 | 1.398 | 5.525 | 1.394 | 1.379 | 1.712 | 1.590 | 1.416 | 1.491 | 1.665 | 1.769 | 1.480 | 1.435 | 1.692 | 1.562 | 1.401 | 0.037 |  |
| valid | reserved | forward | 1.388 | 2.349 | 2.153 | 1.400 | 1.415 | 1.388 | 5.557 | 1.431 | 1.410 | 1.708 | 1.600 | 1.401 | 1.396 | 1.576 | 1.702 | 1.389 | 1.395 | 1.729 | 1.619 | 1.410 | 0.016 |  |
| valid | reserved | reverse | 1.411 | 2.368 | 2.157 | 1.415 | 1.420 | 1.415 | 5.525 | 1.413 | 1.397 | 1.708 | 1.598 | 1.402 | 1.400 | 1.579 | 1.707 | 1.390 | 1.403 | 1.715 | 1.589 | 1.394 | 0.011 |  |
| edges | open | forward | 1.701 | 2.593 | 2.396 | 1.791 | 1.699 | 1.737 | 5.576 | 1.768 | 1.696 | 2.046 | 1.953 | 1.690 | 1.678 | 1.904 | 2.014 | 1.684 | 1.698 | 2.110 | 1.998 | 1.723 | 0.091 |  |
| edges | open | reverse | 1.683 | 2.396 | 2.272 | 1.728 | 1.727 | 1.689 | 5.569 | 1.730 | 1.708 | 2.074 | 1.963 | 1.705 | 1.719 | 2.001 | 2.120 | 1.691 | 1.694 | 2.059 | 1.936 | 1.726 | 0.045 |  |
| edges | reserved | forward | 1.703 | 2.404 | 2.290 | 1.701 | 1.726 | 1.720 | 5.536 | 1.709 | 1.683 | 2.022 | 1.944 | 1.709 | 1.704 | 1.928 | 2.033 | 1.713 | 1.709 | 2.050 | 1.998 | 1.703 | 0.026 |  |
| edges | reserved | reverse | 1.693 | 2.425 | 2.293 | 1.693 | 1.733 | 1.730 | 5.510 | 1.692 | 1.700 | 2.030 | 1.954 | 1.689 | 1.709 | 1.950 | 2.027 | 1.729 | 1.716 | 2.061 | 1.934 | 1.722 | 0.041 |  |
| scattered | open | forward | 2.594 | 6.685 | 5.765 | 2.881 | 2.575 | 2.579 | 8.294 | 2.683 | 2.707 | 2.908 | 2.923 | 2.576 | 2.510 | 2.920 | 2.888 | 2.519 | 2.587 | 2.976 | 3.024 | 2.640 | 0.288 |  |
| scattered | open | reverse | 2.557 | 5.781 | 5.733 | 2.545 | 2.519 | 2.522 | 8.115 | 2.545 | 2.570 | 2.903 | 2.991 | 2.581 | 2.587 | 2.894 | 3.039 | 2.640 | 2.569 | 2.907 | 2.911 | 2.549 | 0.053 |  |
| scattered | reserved | forward | 2.552 | 5.764 | 5.741 | 2.556 | 2.553 | 2.544 | 8.029 | 2.540 | 2.536 | 2.924 | 2.915 | 2.532 | 2.527 | 2.932 | 2.929 | 2.537 | 2.565 | 2.954 | 2.924 | 2.549 | 0.016 |  |
| scattered | reserved | reverse | 2.536 | 5.813 | 5.701 | 2.537 | 2.538 | 2.542 | 7.991 | 2.545 | 2.537 | 2.907 | 2.890 | 2.535 | 2.554 | 2.927 | 2.919 | 2.565 | 2.558 | 2.937 | 2.936 | 2.577 | 0.018 |  |
| burst | open | forward | 1.429 | 2.404 | 2.233 | 1.747 | 1.406 | 1.435 | 5.655 | 1.403 | 1.377 | 1.722 | 1.594 | 1.372 | 1.399 | 1.591 | 1.685 | 1.389 | 1.436 | 1.769 | 1.589 | 1.401 | 0.318 |  |
| burst | open | reverse | 1.427 | 2.293 | 2.211 | 1.408 | 1.393 | 1.393 | 5.493 | 1.378 | 1.415 | 1.724 | 1.584 | 1.413 | 1.399 | 1.620 | 1.769 | 1.439 | 1.394 | 1.708 | 1.640 | 1.388 | 0.040 |  |
| burst | reserved | forward | 1.390 | 2.275 | 2.148 | 1.403 | 1.401 | 1.395 | 5.563 | 1.409 | 1.394 | 1.698 | 1.573 | 1.391 | 1.396 | 1.607 | 1.727 | 1.405 | 1.394 | 1.734 | 1.598 | 1.420 | 0.026 |  |
| burst | reserved | reverse | 1.412 | 2.354 | 2.196 | 1.416 | 1.418 | 1.399 | 5.546 | 1.387 | 1.407 | 1.699 | 1.590 | 1.398 | 1.400 | 1.574 | 1.704 | 1.408 | 1.394 | 1.709 | 1.572 | 1.398 | 0.031 |  |
| invalid | open | forward | 0.465 | 1.300 | 1.367 | 0.442 | 0.446 | 0.488 | 1.846 | 0.466 | 0.424 | 0.465 | 0.437 | 0.449 | 0.457 | 0.473 | 0.478 | 0.437 | 0.429 | 0.466 | 0.451 | 0.431 | 0.025 |  |
| invalid | open | reverse | 0.412 | 1.261 | 1.139 | 0.424 | 0.438 | 0.442 | 1.618 | 0.426 | 0.445 | 0.470 | 0.456 | 0.425 | 0.447 | 0.457 | 0.437 | 0.459 | 0.461 | 0.485 | 0.464 | 0.477 | 0.019 |  |
| invalid | reserved | forward | 0.428 | 1.259 | 1.134 | 0.446 | 0.431 | 0.455 | 1.642 | 0.475 | 0.427 | 0.477 | 0.491 | 0.481 | 0.435 | 0.492 | 0.490 | 0.469 | 0.460 | 0.479 | 0.467 | 0.475 | 0.054 |  |
| invalid | reserved | reverse | 0.490 | 1.258 | 1.136 | 0.468 | 0.483 | 0.480 | 1.630 | 0.465 | 0.460 | 0.489 | 0.506 | 0.464 | 0.474 | 0.482 | 0.463 | 0.447 | 0.485 | 0.496 | 0.467 | 0.457 | 0.028 |  |
| pulse | open | forward | 1.469 | 2.987 | 2.239 | 1.623 | 1.441 | 1.476 | 5.653 | 1.575 | 1.493 | 1.886 | 1.721 | 1.469 | 1.474 | 1.747 | 1.843 | 1.448 | 1.415 | 1.792 | 1.662 | 1.465 | 0.155 |  |
| pulse | open | reverse | 1.449 | 2.199 | 2.173 | 1.432 | 1.403 | 1.413 | 5.506 | 1.419 | 1.426 | 1.742 | 1.643 | 1.437 | 1.473 | 1.662 | 1.754 | 1.449 | 1.415 | 1.763 | 1.595 | 1.424 | 0.024 |  |
| pulse | reserved | forward | 1.425 | 2.187 | 2.194 | 1.408 | 1.437 | 1.444 | 5.548 | 1.411 | 1.406 | 1.748 | 1.606 | 1.415 | 1.400 | 1.627 | 1.723 | 1.403 | 1.448 | 1.743 | 1.622 | 1.443 | 0.026 |  |
| pulse | reserved | reverse | 1.420 | 2.350 | 2.166 | 1.425 | 1.437 | 1.446 | 5.574 | 1.436 | 1.421 | 1.735 | 1.613 | 1.420 | 1.439 | 1.603 | 1.728 | 1.417 | 1.412 | 1.742 | 1.639 | 1.409 | 0.022 |  |
| sparse | open | forward | 2.672 | 3.433 | 3.220 | 3.142 | 2.675 | 2.731 | 6.616 | 2.749 | 2.515 | 2.897 | 2.905 | 2.494 | 2.607 | 3.013 | 3.132 | 2.611 | 2.573 | 3.001 | 3.033 | 2.573 | 0.470 |  |
| sparse | open | reverse | 2.493 | 3.183 | 3.040 | 2.495 | 2.651 | 2.619 | 6.572 | 2.651 | 2.510 | 2.974 | 2.931 | 2.533 | 2.609 | 2.942 | 2.985 | 2.605 | 2.512 | 2.918 | 2.914 | 2.517 | 0.023 |  |
| sparse | reserved | forward | 2.520 | 3.261 | 3.063 | 2.504 | 2.500 | 2.528 | 6.126 | 2.505 | 2.511 | 2.939 | 2.936 | 2.582 | 2.507 | 2.907 | 2.921 | 2.508 | 2.540 | 2.940 | 2.954 | 2.543 | 0.071 |  |
| sparse | reserved | reverse | 2.527 | 3.255 | 3.064 | 2.530 | 2.504 | 2.515 | 6.077 | 2.512 | 2.514 | 2.909 | 2.930 | 2.540 | 2.516 | 2.913 | 2.909 | 2.511 | 2.505 | 2.907 | 2.930 | 2.497 | 0.025 |  |
| above | open | forward | 0.464 | 1.493 | 1.216 | 0.456 | 0.427 | 0.421 | 1.676 | 0.424 | 0.411 | 0.460 | 0.458 | 0.443 | 0.428 | 0.480 | 0.484 | 0.442 | 0.415 | 0.476 | 0.464 | 0.441 | 0.032 |  |
| above | open | reverse | 0.452 | 1.276 | 1.140 | 0.439 | 0.424 | 0.425 | 1.646 | 0.424 | 0.447 | 0.474 | 0.471 | 0.446 | 0.433 | 0.481 | 0.466 | 0.458 | 0.448 | 0.472 | 0.444 | 0.436 | 0.025 |  |
| above | reserved | forward | 0.423 | 1.263 | 1.154 | 0.441 | 0.450 | 0.478 | 1.629 | 0.471 | 0.447 | 0.492 | 0.484 | 0.474 | 0.424 | 0.477 | 0.477 | 0.430 | 0.442 | 0.479 | 0.458 | 0.456 | 0.026 |  |
| above | reserved | reverse | 0.490 | 1.256 | 1.134 | 0.464 | 0.443 | 0.462 | 1.642 | 0.432 | 0.479 | 0.500 | 0.488 | 0.466 | 0.458 | 0.477 | 0.468 | 0.464 | 0.504 | 0.488 | 0.477 | 0.463 | 0.041 |  |
| intervals | open | forward | 1.740 | 2.268 | 2.327 | 1.682 | 1.904 | 1.917 | 3.935 | 1.859 | 1.712 | 1.779 | 1.937 | 1.731 | 1.708 | 1.879 | 1.801 | 1.701 | 1.641 | 1.856 | 1.838 | 1.662 | 0.057 |  |
| intervals | open | reverse | 1.588 | 2.157 | 2.163 | 1.602 | 1.587 | 1.628 | 3.488 | 1.605 | 1.631 | 1.823 | 1.817 | 1.601 | 1.668 | 1.889 | 1.906 | 1.708 | 1.600 | 1.772 | 1.792 | 1.603 | 0.040 |  |
| intervals | reserved | forward | 1.604 | 2.181 | 2.160 | 1.621 | 1.596 | 1.640 | 3.433 | 1.609 | 1.603 | 1.790 | 1.801 | 1.596 | 1.595 | 1.773 | 1.799 | 1.611 | 1.609 | 1.814 | 1.805 | 1.603 | 0.017 |  |
| intervals | reserved | reverse | 1.610 | 2.163 | 2.161 | 1.619 | 1.613 | 1.651 | 3.419 | 1.597 | 1.615 | 1.772 | 1.835 | 1.618 | 1.596 | 1.787 | 1.766 | 1.595 | 1.602 | 1.758 | 1.758 | 1.608 | 0.016 |  |
| short | open | forward | 2.239 | 2.970 | 2.531 | 2.252 | 1.979 | 2.101 | 4.242 | 2.022 | 2.194 | 2.393 | 2.500 | 2.193 | 2.074 | 2.362 | 2.433 | 2.123 | 2.006 | 2.344 | 2.321 | 2.044 | 0.049 |  |
| short | open | reverse | 2.002 | 2.216 | 2.221 | 2.002 | 1.996 | 2.115 | 3.425 | 1.992 | 2.002 | 2.318 | 2.290 | 1.975 | 2.062 | 2.412 | 2.323 | 1.998 | 2.007 | 2.277 | 2.273 | 2.030 | 0.064 |  |
| short | reserved | forward | 1.998 | 2.220 | 2.239 | 1.991 | 2.008 | 2.112 | 4.534 | 2.033 | 2.013 | 2.328 | 2.290 | 1.999 | 2.013 | 2.341 | 2.261 | 2.000 | 2.020 | 2.286 | 2.270 | 2.030 | 0.026 |  |
| short | reserved | reverse | 2.039 | 2.234 | 2.313 | 2.032 | 2.010 | 2.067 | 4.515 | 1.994 | 2.014 | 2.314 | 2.352 | 2.010 | 1.996 | 2.315 | 2.271 | 2.001 | 1.997 | 2.263 | 2.265 | 1.998 | 0.015 |  |
| irregular | open | forward | 3.098 | 3.085 | 2.969 | 2.926 | 3.104 | 3.176 | 4.772 | 2.998 | 2.975 | 3.300 | 3.240 | 3.096 | 2.975 | 3.221 | 3.196 | 3.038 | 2.943 | 3.214 | 3.161 | 2.871 | 0.173 |  |
| irregular | open | reverse | 2.847 | 3.065 | 2.959 | 2.908 | 3.018 | 2.943 | 4.762 | 2.978 | 2.821 | 3.038 | 3.026 | 2.825 | 2.912 | 3.188 | 3.175 | 2.989 | 2.862 | 3.074 | 3.140 | 2.884 | 0.077 |  |
| irregular | reserved | forward | 2.870 | 3.075 | 2.959 | 2.848 | 2.844 | 2.860 | 4.485 | 2.849 | 2.847 | 3.112 | 3.074 | 2.859 | 2.846 | 3.053 | 3.093 | 2.869 | 2.841 | 3.074 | 3.092 | 2.845 | 0.023 |  |
| irregular | reserved | reverse | 2.865 | 3.015 | 2.930 | 2.857 | 2.879 | 2.848 | 4.447 | 2.849 | 2.843 | 3.074 | 3.071 | 2.845 | 2.848 | 3.069 | 3.074 | 2.866 | 2.862 | 3.112 | 3.073 | 2.853 | 0.030 |  |
| islands | open | forward | 1.728 | 2.436 | 2.395 | 1.509 | 1.566 | 1.590 | 5.960 | 1.585 | 1.545 | 1.958 | 1.863 | 1.562 | 1.475 | 1.829 | 1.913 | 1.568 | 1.492 | 1.813 | 1.680 | 1.482 | 0.219 |  |
| islands | open | reverse | 1.471 | 2.136 | 2.157 | 1.471 | 1.482 | 1.462 | 5.514 | 1.475 | 1.456 | 1.814 | 1.662 | 1.472 | 1.536 | 1.746 | 1.836 | 1.520 | 1.475 | 1.794 | 1.800 | 1.467 | 0.016 |  |
| islands | reserved | forward | 1.468 | 2.275 | 2.166 | 1.476 | 1.476 | 1.494 | 5.522 | 1.493 | 1.466 | 1.805 | 1.686 | 1.476 | 1.475 | 1.676 | 1.782 | 1.476 | 1.468 | 1.798 | 1.661 | 1.478 | 0.017 |  |
| islands | reserved | reverse | 1.471 | 2.362 | 2.159 | 1.472 | 1.530 | 1.481 | 5.520 | 1.495 | 1.478 | 1.800 | 1.671 | 1.477 | 1.487 | 1.668 | 1.796 | 1.478 | 1.494 | 1.803 | 1.715 | 1.492 | 0.035 |  |
| switch | open | forward | 1.674 | 2.678 | 2.352 | 1.711 | 1.752 | 1.861 | 3.947 | 1.775 | 1.784 | 2.093 | 2.116 | 1.919 | 1.753 | 1.987 | 1.896 | 1.765 | 1.711 | 1.893 | 1.900 | 1.669 | 0.135 |  |
| switch | open | reverse | 1.671 | 2.271 | 2.269 | 1.673 | 1.761 | 1.986 | 4.052 | 1.696 | 1.646 | 1.865 | 1.864 | 1.668 | 1.913 | 2.193 | 2.184 | 1.930 | 1.657 | 1.858 | 1.847 | 1.640 | 0.065 |  |
| switch | reserved | forward | 1.639 | 2.259 | 2.256 | 1.666 | 1.648 | 1.706 | 3.503 | 1.655 | 1.650 | 1.876 | 1.912 | 1.656 | 1.652 | 1.856 | 1.861 | 1.649 | 1.661 | 1.866 | 1.857 | 1.663 | 0.028 |  |
| switch | reserved | reverse | 1.651 | 2.254 | 2.253 | 1.652 | 1.647 | 1.700 | 3.543 | 1.642 | 1.638 | 1.845 | 1.878 | 1.637 | 1.649 | 1.875 | 1.848 | 1.641 | 1.683 | 1.856 | 1.852 | 1.679 | 0.008 |  |
| bands | open | forward | 1.735 | 3.247 | 2.858 | 1.796 | 1.880 | 1.734 | 6.284 | 1.701 | 1.767 | 2.277 | 2.293 | 1.740 | 1.801 | 1.934 | 2.238 | 1.794 | 1.688 | 2.165 | 2.222 | 1.708 | 0.179 |  |
| bands | open | reverse | 1.686 | 2.984 | 2.799 | 1.681 | 1.861 | 1.848 | 6.210 | 1.845 | 1.712 | 2.127 | 2.132 | 1.725 | 1.763 | 2.002 | 2.091 | 1.722 | 1.693 | 2.113 | 2.013 | 1.719 | 0.041 |  |
| bands | reserved | forward | 1.690 | 3.000 | 2.823 | 1.693 | 1.696 | 1.723 | 5.994 | 1.694 | 1.681 | 2.149 | 2.094 | 1.702 | 1.703 | 1.945 | 2.106 | 1.689 | 1.698 | 2.114 | 2.098 | 1.697 | 0.022 |  |
| bands | reserved | reverse | 1.703 | 3.028 | 2.818 | 1.692 | 1.711 | 1.709 | 6.034 | 1.703 | 1.697 | 2.108 | 2.077 | 1.686 | 1.704 | 1.920 | 2.108 | 1.700 | 1.688 | 2.105 | 2.142 | 1.689 | 0.011 |  |
| drift | open | forward | 2.321 | 4.409 | 4.016 | 2.226 | 2.334 | 2.329 | 7.223 | 2.294 | 2.285 | 2.600 | 2.770 | 2.375 | 2.349 | 2.603 | 2.682 | 2.368 | 2.228 | 2.654 | 2.645 | 2.228 | 0.095 |  |
| drift | open | reverse | 2.232 | 4.075 | 3.916 | 2.246 | 2.530 | 2.378 | 6.966 | 2.198 | 2.187 | 2.561 | 2.570 | 2.163 | 2.272 | 2.508 | 2.684 | 2.275 | 2.187 | 2.570 | 2.561 | 2.171 | 0.332 |  |
| drift | reserved | forward | 2.175 | 4.066 | 3.906 | 2.185 | 2.187 | 2.209 | 6.786 | 2.191 | 2.179 | 2.566 | 2.568 | 2.181 | 2.186 | 2.529 | 2.622 | 2.200 | 2.192 | 2.584 | 2.602 | 2.192 | 0.014 |  |
| drift | reserved | reverse | 2.187 | 4.059 | 3.896 | 2.206 | 2.206 | 2.202 | 6.760 | 2.221 | 2.205 | 2.623 | 2.606 | 2.206 | 2.179 | 2.506 | 2.591 | 2.186 | 2.192 | 2.577 | 2.552 | 2.180 | 0.019 |  |
| mixedHigh | open | forward | 0.454 | 1.366 | 1.154 | 0.456 | 0.456 | 0.446 | 1.629 | 0.469 | 0.448 | 3.094 | 0.536 | 0.444 | 0.460 | 0.468 | 0.643 | 0.451 | 0.549 | 0.609 | 0.610 | 0.461 | 0.088 |  |
| mixedHigh | open | reverse | 0.548 | 1.296 | 1.132 | 0.473 | 0.454 | 0.533 | 1.667 | 0.457 | 0.445 | 2.900 | 0.529 | 0.449 | 0.441 | 0.460 | 0.664 | 0.443 | 0.484 | 0.609 | 0.625 | 0.487 | 0.075 |  |
| mixedHigh | reserved | forward | 0.457 | 1.256 | 1.131 | 0.478 | 0.424 | 0.504 | 1.636 | 0.463 | 0.456 | 2.917 | 0.551 | 0.471 | 0.451 | 0.451 | 0.650 | 0.480 | 0.440 | 0.609 | 0.618 | 0.444 | 0.038 |  |
| mixedHigh | reserved | reverse | 0.505 | 1.260 | 1.127 | 0.495 | 0.474 | 0.491 | 1.653 | 0.476 | 0.490 | 2.863 | 0.561 | 0.476 | 0.456 | 0.488 | 0.654 | 0.461 | 0.480 | 0.629 | 0.602 | 0.461 | 0.019 |  |
| rotate | open | forward | 0.443 | 1.282 | 1.150 | 0.450 | 0.429 | 0.423 | 1.662 | 0.443 | 0.451 | 3.060 | 0.560 | 0.458 | 0.489 | 0.442 | 0.654 | 0.476 | 0.447 | 0.593 | 0.681 | 0.449 | 0.015 |  |
| rotate | open | reverse | 0.458 | 1.532 | 1.159 | 0.505 | 0.516 | 0.518 | 1.818 | 0.578 | 0.458 | 3.150 | 0.535 | 0.455 | 0.448 | 0.454 | 0.663 | 0.451 | 0.510 | 0.627 | 0.605 | 0.477 | 0.062 |  |
| rotate | reserved | forward | 0.465 | 1.307 | 1.138 | 0.477 | 0.471 | 0.516 | 1.640 | 0.485 | 0.472 | 2.915 | 0.546 | 0.488 | 0.441 | 0.484 | 0.657 | 0.488 | 0.459 | 0.631 | 0.608 | 0.484 | 0.046 |  |
| rotate | reserved | reverse | 0.462 | 1.253 | 1.138 | 0.481 | 0.501 | 0.496 | 1.636 | 0.483 | 0.477 | 2.902 | 0.551 | 0.479 | 0.503 | 0.468 | 0.654 | 0.476 | 0.498 | 0.634 | 0.607 | 0.471 | 0.028 |  |
| gaps | open | forward | 0.464 | 1.374 | 1.170 | 0.479 | 0.453 | 0.474 | 1.889 | 0.489 | 0.452 | 3.879 | 3.379 | 0.515 | 0.536 | 0.580 | 0.800 | 0.586 | 0.458 | 0.673 | 0.659 | 0.450 | 0.063 |  |
| gaps | open | reverse | 0.461 | 1.350 | 1.159 | 0.442 | 0.481 | 0.521 | 1.862 | 0.539 | 0.482 | 3.820 | 3.444 | 0.475 | 0.470 | 0.591 | 0.675 | 0.450 | 0.506 | 0.676 | 0.665 | 0.485 | 0.058 |  |
| gaps | reserved | forward | 0.460 | 1.284 | 1.175 | 0.467 | 0.496 | 0.468 | 1.661 | 0.483 | 0.464 | 3.632 | 3.271 | 0.490 | 0.465 | 0.537 | 0.698 | 0.479 | 0.447 | 0.665 | 0.663 | 0.490 | 0.043 |  |
| gaps | reserved | reverse | 0.471 | 1.309 | 1.188 | 0.476 | 0.479 | 0.512 | 1.679 | 0.471 | 0.471 | 3.630 | 3.287 | 0.484 | 0.502 | 0.541 | 0.678 | 0.468 | 0.490 | 0.662 | 0.665 | 0.468 | 0.034 |  |
| couple | open | forward | 0.489 | 1.332 | 1.225 | 0.456 | 0.451 | 0.476 | 1.691 | 0.459 | 0.456 | 3.606 | 3.472 | 0.466 | 0.484 | 0.576 | 0.807 | 0.480 | 0.456 | 0.660 | 0.738 | 0.446 | 0.033 |  |
| couple | open | reverse | 0.455 | 1.269 | 1.177 | 0.497 | 0.512 | 0.657 | 1.979 | 0.486 | 0.509 | 3.698 | 3.325 | 0.458 | 0.542 | 0.508 | 0.759 | 0.492 | 0.483 | 0.670 | 0.674 | 0.465 | 0.052 |  |
| couple | reserved | forward | 0.470 | 1.282 | 1.170 | 0.487 | 0.443 | 0.479 | 1.677 | 0.457 | 0.456 | 3.648 | 3.277 | 0.479 | 0.464 | 0.529 | 0.755 | 0.459 | 0.457 | 0.686 | 0.685 | 0.466 | 0.023 |  |
| couple | reserved | reverse | 0.510 | 1.283 | 1.162 | 0.483 | 0.498 | 0.504 | 1.675 | 0.480 | 0.486 | 3.631 | 3.274 | 0.474 | 0.483 | 0.544 | 0.754 | 0.504 | 0.483 | 0.683 | 0.672 | 0.505 | 0.027 |  |
| dense | open | forward | 0.533 | 1.411 | 1.230 | 0.544 | 0.534 | 0.546 | 1.961 | 0.558 | 0.524 | 3.650 | 3.696 | 0.528 | 0.592 | 1.244 | 0.685 | 0.533 | 0.571 | 0.737 | 0.723 | 0.528 | 0.059 |  |
| dense | open | reverse | 0.533 | 1.325 | 1.278 | 0.535 | 0.620 | 0.590 | 2.105 | 0.689 | 0.549 | 3.538 | 3.547 | 0.560 | 0.546 | 1.234 | 0.673 | 0.545 | 0.580 | 0.731 | 0.732 | 0.562 | 0.069 |  |
| dense | reserved | forward | 0.547 | 1.300 | 1.207 | 0.549 | 0.548 | 0.554 | 1.877 | 0.559 | 0.543 | 3.428 | 3.436 | 0.552 | 0.519 | 1.210 | 0.700 | 0.549 | 0.512 | 0.713 | 0.742 | 0.541 | 0.030 |  |
| dense | reserved | reverse | 0.529 | 1.281 | 1.227 | 0.557 | 0.550 | 0.566 | 1.889 | 0.551 | 0.571 | 3.433 | 3.413 | 0.559 | 0.573 | 1.204 | 0.682 | 0.562 | 0.570 | 0.739 | 0.717 | 0.554 | 0.028 |  |
| steps | open | forward | 0.661 | 1.726 | 1.366 | 0.625 | 0.586 | 0.596 | 1.863 | 0.590 | 0.593 | 3.856 | 3.307 | 0.619 | 0.609 | 0.616 | 0.820 | 0.589 | 0.612 | 0.821 | 0.802 | 0.705 | 0.093 |  |
| steps | open | reverse | 0.592 | 1.343 | 1.463 | 0.598 | 0.614 | 0.726 | 1.929 | 0.590 | 0.609 | 3.651 | 3.294 | 0.602 | 0.608 | 0.601 | 0.819 | 0.585 | 0.618 | 0.790 | 0.787 | 0.599 | 0.024 |  |
| steps | reserved | forward | 0.593 | 1.354 | 1.243 | 0.609 | 0.614 | 0.619 | 1.810 | 0.608 | 0.589 | 3.584 | 3.231 | 0.603 | 0.588 | 0.617 | 0.828 | 0.602 | 0.588 | 0.784 | 0.800 | 0.609 | 0.022 |  |
| steps | reserved | reverse | 0.610 | 1.377 | 1.265 | 0.630 | 0.621 | 0.612 | 1.820 | 0.600 | 0.610 | 3.610 | 3.236 | 0.608 | 0.624 | 0.627 | 0.831 | 0.610 | 0.627 | 0.796 | 0.790 | 0.607 | 0.021 |  |
| patches | open | forward | 0.631 | 1.380 | 1.254 | 0.606 | 0.557 | 0.574 | 1.826 | 0.600 | 0.571 | 3.694 | 3.278 | 0.627 | 0.615 | 0.534 | 0.773 | 0.631 | 0.584 | 0.744 | 0.761 | 0.619 | 0.056 |  |
| patches | open | reverse | 0.571 | 1.338 | 1.186 | 0.573 | 0.570 | 0.583 | 1.871 | 0.666 | 0.602 | 3.722 | 3.057 | 0.595 | 0.587 | 0.543 | 0.749 | 0.598 | 0.609 | 0.769 | 0.773 | 0.599 | 0.096 |  |
| patches | reserved | forward | 0.598 | 1.314 | 1.195 | 0.615 | 0.587 | 0.599 | 1.716 | 0.614 | 0.581 | 3.631 | 3.005 | 0.610 | 0.584 | 0.565 | 0.750 | 0.604 | 0.594 | 0.755 | 0.777 | 0.598 | 0.029 |  |
| patches | reserved | reverse | 0.619 | 1.341 | 1.181 | 0.605 | 0.620 | 0.603 | 1.725 | 0.592 | 0.630 | 3.629 | 3.002 | 0.614 | 0.614 | 0.552 | 0.739 | 0.571 | 0.603 | 0.759 | 0.769 | 0.606 | 0.044 |  |
| salt | open | forward | 0.971 | 1.496 | 1.363 | 0.855 | 0.900 | 0.922 | 2.113 | 0.888 | 0.849 | 3.744 | 3.540 | 0.824 | 0.817 | 3.065 | 1.045 | 0.869 | 0.816 | 0.976 | 0.990 | 0.843 | 0.116 |  |
| salt | open | reverse | 0.852 | 1.481 | 1.343 | 0.814 | 0.853 | 0.815 | 1.991 | 0.868 | 0.825 | 3.527 | 3.423 | 0.820 | 0.821 | 2.911 | 1.008 | 0.826 | 0.840 | 1.010 | 1.008 | 0.817 | 0.038 |  |
| salt | reserved | forward | 0.822 | 1.479 | 1.357 | 0.845 | 0.817 | 0.818 | 1.886 | 0.834 | 0.818 | 3.491 | 3.407 | 0.829 | 0.837 | 2.902 | 0.996 | 0.824 | 0.810 | 1.012 | 1.000 | 0.819 | 0.023 |  |
| salt | reserved | reverse | 0.812 | 1.505 | 1.370 | 0.857 | 0.826 | 0.821 | 1.882 | 0.816 | 0.830 | 3.536 | 3.443 | 0.836 | 0.836 | 2.908 | 0.999 | 0.825 | 0.842 | 0.988 | 0.997 | 0.833 | 0.045 |  |
| spray | open | forward | 1.632 | 2.295 | 2.418 | 1.648 | 1.611 | 1.586 | 3.038 | 1.745 | 1.733 | 3.456 | 3.318 | 1.787 | 1.719 | 3.363 | 2.419 | 1.718 | 1.640 | 2.514 | 2.523 | 1.642 | 0.134 |  |
| spray | open | reverse | 1.598 | 2.182 | 2.183 | 1.615 | 1.849 | 1.685 | 2.824 | 1.839 | 1.652 | 3.373 | 3.330 | 1.641 | 1.639 | 3.322 | 2.442 | 1.636 | 1.633 | 2.466 | 2.452 | 1.632 | 0.017 |  |
| spray | reserved | forward | 1.608 | 2.155 | 2.058 | 1.612 | 1.603 | 1.580 | 2.706 | 1.612 | 1.610 | 3.302 | 3.263 | 1.611 | 1.620 | 3.288 | 2.394 | 1.650 | 1.627 | 2.462 | 2.448 | 1.620 | 0.030 |  |
| spray | reserved | reverse | 1.620 | 2.193 | 2.080 | 1.622 | 1.623 | 1.589 | 2.681 | 1.625 | 1.616 | 3.272 | 3.239 | 1.622 | 1.629 | 3.223 | 2.389 | 1.610 | 1.624 | 2.461 | 2.447 | 1.608 | 0.019 |  |
| rare | open | forward | 0.602 | 1.485 | 1.261 | 0.554 | 0.536 | 0.530 | 1.722 | 0.531 | 0.547 | 3.709 | 3.542 | 0.554 | 0.539 | 1.053 | 0.725 | 0.555 | 0.584 | 0.782 | 0.756 | 0.594 | 0.048 |  |
| rare | open | reverse | 0.530 | 1.315 | 1.169 | 0.569 | 0.543 | 0.567 | 1.871 | 0.554 | 0.531 | 3.662 | 3.296 | 0.530 | 0.533 | 1.011 | 0.737 | 0.549 | 0.557 | 0.708 | 0.725 | 0.547 | 0.039 |  |
| rare | reserved | forward | 0.536 | 1.314 | 1.207 | 0.556 | 0.519 | 0.552 | 1.695 | 0.543 | 0.540 | 3.591 | 3.240 | 0.549 | 0.518 | 1.014 | 0.730 | 0.535 | 0.536 | 0.720 | 0.717 | 0.555 | 0.024 |  |
| rare | reserved | reverse | 0.541 | 1.312 | 1.186 | 0.528 | 0.553 | 0.534 | 1.705 | 0.542 | 0.580 | 3.623 | 3.238 | 0.547 | 0.562 | 1.017 | 0.715 | 0.555 | 0.546 | 0.698 | 0.694 | 0.539 | 0.032 |  |
| twins | open | forward | 0.699 | 1.487 | 1.342 | 0.735 | 0.813 | 0.799 | 2.188 | 0.829 | 0.664 | 3.862 | 3.734 | 0.667 | 0.697 | 1.625 | 1.124 | 0.728 | 0.659 | 0.831 | 0.853 | 0.673 | 0.035 |  |
| twins | open | reverse | 0.714 | 1.432 | 1.284 | 0.680 | 0.714 | 0.718 | 1.923 | 0.718 | 0.666 | 3.544 | 3.415 | 0.640 | 0.679 | 1.612 | 1.097 | 0.659 | 0.675 | 0.837 | 0.867 | 0.698 | 0.034 |  |
| twins | reserved | forward | 0.663 | 1.403 | 1.260 | 0.683 | 0.685 | 0.690 | 1.787 | 0.691 | 0.680 | 3.562 | 3.439 | 0.680 | 0.675 | 1.603 | 1.080 | 0.679 | 0.662 | 0.850 | 0.854 | 0.683 | 0.021 |  |
| twins | reserved | reverse | 0.677 | 1.384 | 1.277 | 0.659 | 0.690 | 0.690 | 1.817 | 0.673 | 0.674 | 3.549 | 3.476 | 0.703 | 0.695 | 1.599 | 1.076 | 0.682 | 0.678 | 0.845 | 0.841 | 0.681 | 0.029 |  |
| mist | open | forward | 1.223 | 1.785 | 1.809 | 1.321 | 1.484 | 1.431 | 2.576 | 1.441 | 1.284 | 3.656 | 3.501 | 1.215 | 1.277 | 3.495 | 1.425 | 1.259 | 1.213 | 1.414 | 1.434 | 1.222 | 0.098 |  |
| mist | open | reverse | 1.221 | 1.727 | 1.687 | 1.289 | 1.296 | 1.318 | 2.388 | 1.236 | 1.213 | 3.443 | 3.391 | 1.214 | 1.228 | 3.324 | 1.431 | 1.235 | 1.217 | 1.422 | 1.424 | 1.211 | 0.068 |  |
| mist | reserved | forward | 1.221 | 1.733 | 1.589 | 1.210 | 1.195 | 1.195 | 2.197 | 1.210 | 1.205 | 3.418 | 3.353 | 1.205 | 1.198 | 3.281 | 1.419 | 1.212 | 1.194 | 1.413 | 1.445 | 1.225 | 0.031 |  |
| mist | reserved | reverse | 1.231 | 1.745 | 1.590 | 1.211 | 1.209 | 1.213 | 2.142 | 1.210 | 1.208 | 3.391 | 3.316 | 1.209 | 1.224 | 3.260 | 1.395 | 1.206 | 1.234 | 1.437 | 1.426 | 1.214 | 0.020 |  |
| shower | open | forward | 2.412 | 3.355 | 3.129 | 2.523 | 2.419 | 2.449 | 3.837 | 2.419 | 2.509 | 3.330 | 3.292 | 2.444 | 2.470 | 3.206 | 3.336 | 2.517 | 2.389 | 3.149 | 3.157 | 2.366 | 0.111 |  |
| shower | open | reverse | 2.406 | 3.111 | 3.031 | 2.390 | 2.571 | 2.635 | 4.017 | 2.423 | 2.418 | 3.107 | 3.094 | 2.357 | 2.346 | 3.178 | 3.198 | 2.371 | 2.355 | 3.060 | 3.063 | 2.329 | 0.149 |  |
| shower | reserved | forward | 2.337 | 3.070 | 2.998 | 2.353 | 2.342 | 2.390 | 3.762 | 2.362 | 2.332 | 3.111 | 3.114 | 2.343 | 2.336 | 3.146 | 3.155 | 2.375 | 2.343 | 3.078 | 3.157 | 2.371 | 0.039 |  |
| shower | reserved | reverse | 2.353 | 3.078 | 3.004 | 2.346 | 2.351 | 2.400 | 3.750 | 2.360 | 2.335 | 3.088 | 3.069 | 2.329 | 2.358 | 3.114 | 3.160 | 2.346 | 2.359 | 3.114 | 3.137 | 2.349 | 0.011 |  |
| triplets | open | forward | 0.711 | 1.433 | 1.297 | 0.687 | 0.732 | 1.459 | 1.914 | 0.727 | 0.731 | 3.797 | 3.505 | 0.728 | 0.730 | 1.787 | 1.552 | 0.724 | 0.681 | 1.565 | 0.853 | 0.708 | 0.027 |  |
| triplets | open | reverse | 0.686 | 1.408 | 1.292 | 0.680 | 0.804 | 1.540 | 2.148 | 0.820 | 0.692 | 3.598 | 3.497 | 0.693 | 0.680 | 1.691 | 1.574 | 0.669 | 0.705 | 1.547 | 0.857 | 0.680 | 0.026 |  |
| triplets | reserved | forward | 0.696 | 1.397 | 1.275 | 0.701 | 0.686 | 1.366 | 1.845 | 0.682 | 0.693 | 3.554 | 3.449 | 0.709 | 0.691 | 1.677 | 1.555 | 0.702 | 0.680 | 1.551 | 0.885 | 0.691 | 0.017 |  |
| triplets | reserved | reverse | 0.681 | 1.391 | 1.277 | 0.691 | 0.705 | 1.362 | 1.830 | 0.704 | 0.695 | 3.563 | 3.457 | 0.695 | 0.717 | 1.674 | 1.544 | 0.695 | 0.742 | 1.556 | 0.849 | 0.708 | 0.034 |  |
| steady | open | forward | 0.601 | 1.333 | 1.214 | 0.648 | 0.566 | 0.564 | 2.157 | 0.580 | 0.603 | 3.413 | 3.562 | 0.606 | 0.609 | 1.526 | 0.616 | 0.572 | 0.558 | 0.734 | 0.799 | 0.566 | 0.047 |  |
| steady | open | reverse | 0.584 | 1.307 | 1.155 | 0.575 | 0.648 | 0.621 | 2.279 | 0.632 | 0.569 | 3.412 | 3.359 | 0.567 | 0.566 | 1.464 | 0.612 | 0.579 | 0.592 | 0.737 | 0.780 | 0.566 | 0.026 |  |
| steady | reserved | forward | 0.590 | 1.301 | 1.185 | 0.564 | 0.550 | 0.573 | 2.028 | 0.574 | 0.570 | 3.381 | 3.326 | 0.574 | 0.565 | 1.466 | 0.650 | 0.568 | 0.556 | 0.738 | 0.796 | 0.586 | 0.030 |  |
| steady | reserved | reverse | 0.591 | 1.290 | 1.199 | 0.591 | 0.577 | 0.574 | 1.996 | 0.571 | 0.590 | 3.369 | 3.353 | 0.576 | 0.616 | 1.453 | 0.633 | 0.571 | 0.594 | 0.736 | 0.784 | 0.584 | 0.045 |  |
| broken | open | forward | 1.403 | 1.545 | 1.332 | 1.638 | 1.410 | 1.411 | 2.166 | 1.445 | 1.295 | 3.814 | 3.786 | 1.355 | 1.350 | 1.662 | 1.478 | 1.337 | 1.267 | 1.491 | 1.490 | 1.260 | 0.236 |  |
| broken | open | reverse | 1.255 | 1.397 | 1.275 | 1.261 | 1.369 | 1.302 | 1.981 | 1.358 | 1.238 | 3.597 | 3.517 | 1.248 | 1.262 | 1.641 | 1.493 | 1.262 | 1.257 | 1.475 | 1.492 | 1.262 | 0.011 |  |
| broken | reserved | forward | 1.244 | 1.404 | 1.282 | 1.260 | 1.241 | 1.267 | 1.825 | 1.256 | 1.242 | 3.548 | 3.442 | 1.253 | 1.228 | 1.619 | 1.483 | 1.240 | 1.250 | 1.481 | 1.490 | 1.270 | 0.020 |  |
| broken | reserved | reverse | 1.261 | 1.389 | 1.282 | 1.252 | 1.290 | 1.255 | 1.812 | 1.252 | 1.254 | 3.552 | 3.439 | 1.245 | 1.254 | 1.618 | 1.478 | 1.248 | 1.305 | 1.493 | 1.479 | 1.258 | 0.047 |  |
| quartets | open | forward | 1.234 | 1.443 | 1.317 | 1.228 | 1.229 | 1.417 | 2.013 | 1.301 | 1.290 | 3.595 | 3.726 | 1.314 | 1.229 | 1.636 | 1.616 | 1.263 | 1.231 | 1.572 | 1.464 | 1.229 | 0.072 |  |
| quartets | open | reverse | 1.251 | 1.406 | 1.314 | 1.244 | 1.310 | 1.529 | 2.060 | 1.321 | 1.203 | 3.611 | 3.431 | 1.203 | 1.247 | 1.616 | 1.563 | 1.255 | 1.224 | 1.582 | 1.439 | 1.219 | 0.011 |  |
| quartets | reserved | forward | 1.215 | 1.420 | 1.287 | 1.237 | 1.215 | 1.369 | 1.859 | 1.225 | 1.218 | 3.554 | 3.456 | 1.222 | 1.211 | 1.570 | 1.547 | 1.232 | 1.210 | 1.571 | 1.450 | 1.239 | 0.029 |  |
| quartets | reserved | reverse | 1.227 | 1.408 | 1.285 | 1.214 | 1.225 | 1.384 | 1.854 | 1.230 | 1.227 | 3.575 | 3.441 | 1.222 | 1.235 | 1.571 | 1.534 | 1.217 | 1.213 | 1.567 | 1.446 | 1.225 | 0.018 |  |

### i32 on Chromium 159.0.8154.58

| Input | Layout | Order | Slop | C | Zig | Slop B | Slop | Prior | Rust | Slop B | Slop | C recent | C lanes | Slop B | Slop | C resume | C sparse | Slop B | Slop | C pairs | C triples | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.500 | 4.500 | 4.250 | 3.400 | 1.700 | 1.600 | 6.400 | 1.700 | 1.700 | 1.850 | 1.850 | 1.450 | 1.500 | 1.850 | 1.800 | 1.500 | 1.450 | 1.850 | 1.850 | 1.500 | 0.900 |  |
| valid | open | reverse | 1.400 | 2.450 | 2.200 | 1.400 | 1.600 | 1.500 | 5.850 | 1.550 | 1.400 | 1.700 | 1.850 | 1.450 | 1.400 | 1.800 | 1.750 | 1.450 | 1.450 | 1.750 | 1.800 | 1.500 | 0.050 |  |
| valid | reserved | forward | 1.400 | 2.800 | 2.150 | 1.400 | 1.400 | 1.450 | 5.400 | 1.550 | 1.700 | 1.800 | 1.750 | 1.450 | 1.400 | 1.800 | 1.750 | 1.450 | 1.400 | 1.750 | 1.800 | 1.450 | 0.250 |  |
| valid | reserved | reverse | 1.450 | 2.350 | 2.200 | 1.400 | 1.450 | 1.400 | 5.600 | 1.400 | 1.400 | 1.700 | 1.700 | 1.400 | 1.450 | 1.800 | 1.700 | 1.450 | 1.400 | 1.800 | 1.800 | 1.450 | 0.050 |  |
| edges | open | forward | 1.900 | 2.600 | 2.400 | 1.900 | 1.900 | 1.900 | 6.100 | 1.900 | 1.850 | 2.200 | 2.250 | 1.950 | 1.850 | 2.450 | 2.000 | 1.800 | 1.750 | 2.100 | 2.100 | 1.750 | 0.100 |  |
| edges | open | reverse | 1.750 | 2.400 | 2.400 | 1.750 | 1.900 | 1.900 | 6.100 | 1.900 | 1.700 | 2.050 | 2.100 | 1.700 | 1.750 | 2.200 | 2.100 | 1.800 | 1.700 | 2.150 | 2.200 | 1.700 | 0.050 |  |
| edges | reserved | forward | 1.800 | 2.400 | 2.300 | 1.750 | 1.750 | 1.850 | 5.600 | 1.800 | 2.050 | 2.000 | 2.050 | 1.750 | 1.800 | 2.250 | 2.100 | 1.750 | 1.800 | 2.100 | 2.200 | 1.800 | 0.300 |  |
| edges | reserved | reverse | 1.800 | 2.450 | 2.300 | 1.750 | 1.700 | 1.800 | 5.550 | 1.800 | 1.800 | 2.050 | 2.100 | 1.800 | 1.750 | 2.100 | 2.100 | 1.800 | 1.700 | 2.100 | 2.200 | 1.700 | 0.100 |  |
| scattered | open | forward | 2.700 | 6.250 | 6.450 | 2.750 | 3.100 | 3.150 | 10.250 | 3.200 | 2.750 | 3.150 | 3.100 | 2.650 | 2.650 | 3.250 | 3.300 | 2.600 | 2.550 | 3.100 | 3.050 | 2.550 | 0.100 |  |
| scattered | open | reverse | 2.600 | 5.950 | 5.900 | 2.550 | 2.800 | 2.700 | 9.400 | 2.600 | 2.550 | 2.900 | 3.050 | 2.600 | 2.600 | 3.050 | 3.050 | 2.600 | 2.500 | 3.000 | 3.050 | 2.600 | 0.200 |  |
| scattered | reserved | forward | 2.600 | 5.800 | 5.700 | 2.600 | 2.600 | 2.600 | 8.400 | 2.600 | 2.500 | 3.000 | 3.000 | 2.600 | 2.600 | 3.000 | 3.000 | 2.600 | 2.550 | 3.000 | 3.000 | 2.550 | 0.100 |  |
| scattered | reserved | reverse | 2.650 | 5.800 | 5.700 | 2.550 | 2.550 | 2.600 | 8.300 | 2.550 | 2.600 | 3.000 | 3.050 | 2.600 | 2.600 | 3.050 | 2.950 | 2.600 | 2.600 | 3.050 | 3.050 | 2.550 | 0.100 |  |
| burst | open | forward | 1.400 | 2.500 | 2.300 | 1.450 | 1.550 | 1.550 | 6.000 | 1.500 | 1.500 | 1.900 | 1.800 | 1.500 | 1.450 | 1.800 | 1.700 | 1.450 | 1.400 | 1.800 | 1.900 | 1.450 | 0.050 |  |
| burst | open | reverse | 1.500 | 2.250 | 2.200 | 1.450 | 1.450 | 1.600 | 6.100 | 1.500 | 1.450 | 1.750 | 1.850 | 1.500 | 1.400 | 1.800 | 1.700 | 1.450 | 1.450 | 1.800 | 1.800 | 1.400 | 0.050 |  |
| burst | reserved | forward | 1.400 | 2.300 | 2.200 | 1.500 | 1.450 | 1.500 | 5.500 | 1.500 | 1.750 | 1.700 | 1.800 | 1.450 | 1.400 | 1.800 | 1.700 | 1.400 | 1.400 | 1.800 | 1.750 | 1.400 | 0.300 |  |
| burst | reserved | reverse | 1.400 | 2.250 | 2.200 | 1.400 | 1.400 | 1.400 | 5.500 | 1.550 | 1.500 | 1.700 | 1.800 | 1.400 | 1.400 | 1.800 | 1.750 | 1.400 | 1.450 | 1.800 | 1.800 | 1.500 | 0.150 |  |
| invalid | open | forward | 0.450 | 1.300 | 1.150 | 0.500 | 0.450 | 0.500 | 1.850 | 0.450 | 0.450 | 0.500 | 0.400 | 0.450 | 0.400 | 0.500 | 0.400 | 0.600 | 0.450 | 0.500 | 0.450 | 0.400 | 0.200 |  |
| invalid | open | reverse | 0.450 | 1.200 | 1.100 | 0.500 | 0.450 | 0.600 | 1.750 | 0.500 | 0.400 | 0.450 | 0.400 | 0.400 | 0.450 | 0.500 | 0.450 | 0.450 | 0.450 | 0.450 | 0.500 | 0.550 | 0.100 |  |
| invalid | reserved | forward | 0.400 | 1.200 | 1.100 | 0.500 | 0.450 | 0.450 | 1.650 | 0.450 | 0.450 | 0.500 | 0.400 | 0.450 | 0.450 | 0.500 | 0.500 | 0.450 | 0.400 | 0.500 | 0.450 | 0.500 | 0.100 |  |
| invalid | reserved | reverse | 0.450 | 1.300 | 1.100 | 0.500 | 0.450 | 0.500 | 1.600 | 0.450 | 0.450 | 0.450 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.450 | 0.400 | 0.500 | 0.450 | 0.500 | 0.100 |  |
| pulse | open | forward | 1.500 | 2.400 | 2.600 | 1.550 | 1.700 | 1.650 | 6.200 | 1.600 | 1.450 | 1.850 | 1.750 | 1.600 | 1.500 | 2.100 | 1.950 | 1.450 | 1.450 | 1.800 | 1.850 | 1.500 | 0.150 |  |
| pulse | open | reverse | 1.500 | 2.400 | 2.200 | 1.550 | 1.500 | 1.500 | 6.100 | 1.550 | 1.400 | 1.800 | 1.800 | 1.500 | 1.500 | 1.800 | 1.700 | 1.400 | 1.500 | 1.850 | 1.800 | 1.400 | 0.100 |  |
| pulse | reserved | forward | 1.500 | 2.300 | 2.200 | 1.400 | 1.450 | 1.500 | 5.600 | 1.500 | 1.700 | 1.700 | 1.800 | 1.500 | 1.450 | 1.800 | 1.750 | 1.500 | 1.400 | 1.850 | 1.850 | 1.400 | 0.200 |  |
| pulse | reserved | reverse | 1.350 | 2.250 | 2.200 | 1.450 | 1.450 | 1.400 | 5.550 | 1.450 | 1.450 | 1.700 | 1.700 | 1.450 | 1.500 | 1.800 | 1.700 | 1.500 | 1.500 | 1.800 | 1.750 | 1.400 | 0.100 |  |
| sparse | open | forward | 2.800 | 3.550 | 3.350 | 3.050 | 2.650 | 2.700 | 6.600 | 2.700 | 2.500 | 3.100 | 3.500 | 2.500 | 2.600 | 3.050 | 3.050 | 2.500 | 2.600 | 3.100 | 3.250 | 2.600 | 0.250 |  |
| sparse | open | reverse | 2.600 | 3.350 | 3.150 | 2.600 | 2.700 | 2.650 | 6.950 | 2.750 | 2.600 | 2.950 | 3.050 | 2.450 | 2.500 | 3.050 | 2.900 | 2.600 | 2.500 | 3.000 | 3.050 | 2.550 | 0.150 |  |
| sparse | reserved | forward | 2.550 | 3.300 | 3.000 | 2.600 | 2.600 | 2.550 | 6.500 | 2.600 | 2.550 | 3.000 | 2.950 | 2.500 | 2.550 | 3.050 | 3.000 | 2.500 | 2.500 | 3.000 | 3.000 | 2.500 | 0.050 |  |
| sparse | reserved | reverse | 2.500 | 3.250 | 3.100 | 2.550 | 2.500 | 2.500 | 6.150 | 2.550 | 2.500 | 2.900 | 2.900 | 2.500 | 2.550 | 3.050 | 2.900 | 2.500 | 2.550 | 3.000 | 3.100 | 2.500 | 0.050 |  |
| above | open | forward | 0.600 | 1.550 | 1.550 | 0.550 | 0.400 | 0.400 | 1.800 | 0.450 | 0.500 | 0.400 | 0.400 | 0.550 | 0.450 | 0.550 | 0.500 | 0.450 | 0.400 | 0.450 | 0.450 | 0.450 | 0.050 |  |
| above | open | reverse | 0.500 | 1.300 | 1.200 | 0.450 | 0.400 | 0.400 | 1.800 | 0.500 | 0.400 | 0.450 | 0.450 | 0.450 | 0.400 | 0.500 | 0.450 | 0.400 | 0.400 | 0.450 | 0.400 | 0.400 | 0.100 |  |
| above | reserved | forward | 0.500 | 1.250 | 1.050 | 0.400 | 0.500 | 0.500 | 1.700 | 0.500 | 0.400 | 0.400 | 0.450 | 0.500 | 0.450 | 0.500 | 0.450 | 0.500 | 0.400 | 0.400 | 0.500 | 0.450 | 0.100 |  |
| above | reserved | reverse | 0.500 | 1.300 | 1.100 | 0.450 | 0.500 | 0.500 | 1.700 | 0.500 | 0.450 | 0.500 | 0.450 | 0.400 | 0.500 | 0.450 | 0.500 | 0.500 | 0.450 | 0.450 | 0.450 | 0.450 | 0.050 |  |
| intervals | open | forward | 1.900 | 2.500 | 2.400 | 1.850 | 1.900 | 1.900 | 4.000 | 1.900 | 1.600 | 2.000 | 2.000 | 1.600 | 1.800 | 2.150 | 2.100 | 1.700 | 1.600 | 1.950 | 2.000 | 1.600 | 0.100 |  |
| intervals | open | reverse | 1.650 | 2.250 | 2.250 | 1.600 | 1.650 | 1.650 | 3.850 | 1.800 | 1.600 | 1.800 | 1.850 | 1.600 | 1.700 | 1.950 | 1.850 | 1.650 | 1.650 | 1.900 | 1.950 | 1.600 | 0.150 |  |
| intervals | reserved | forward | 1.600 | 2.200 | 2.200 | 1.650 | 1.600 | 1.550 | 3.400 | 1.550 | 1.800 | 1.850 | 1.850 | 1.600 | 1.600 | 2.000 | 1.800 | 1.600 | 1.650 | 1.950 | 1.950 | 1.650 | 0.200 |  |
| intervals | reserved | reverse | 1.650 | 2.200 | 2.200 | 1.600 | 1.500 | 1.600 | 3.350 | 1.550 | 1.600 | 1.950 | 1.950 | 1.700 | 1.600 | 1.950 | 1.800 | 1.600 | 1.600 | 1.900 | 1.950 | 1.600 | 0.100 |  |
| short | open | forward | 2.100 | 2.650 | 2.500 | 2.400 | 2.350 | 2.300 | 4.850 | 2.300 | 2.400 | 2.450 | 2.350 | 2.000 | 2.000 | 2.350 | 2.350 | 2.150 | 2.050 | 2.450 | 2.550 | 1.950 | 0.400 |  |
| short | open | reverse | 2.000 | 2.300 | 2.300 | 2.000 | 2.250 | 2.200 | 4.350 | 2.000 | 1.950 | 2.450 | 2.450 | 2.050 | 2.000 | 2.500 | 2.300 | 2.050 | 1.900 | 2.350 | 2.500 | 2.000 | 0.250 |  |
| short | reserved | forward | 2.000 | 2.300 | 2.300 | 2.000 | 1.950 | 1.950 | 4.000 | 2.000 | 2.300 | 2.300 | 2.400 | 1.950 | 1.950 | 2.500 | 2.350 | 2.000 | 2.000 | 2.400 | 2.500 | 2.000 | 0.350 |  |
| short | reserved | reverse | 1.950 | 2.200 | 2.250 | 2.000 | 2.000 | 2.000 | 4.000 | 1.900 | 1.900 | 2.300 | 2.300 | 2.000 | 2.000 | 2.450 | 2.300 | 1.950 | 2.000 | 2.300 | 2.500 | 1.900 | 0.100 |  |
| irregular | open | forward | 3.700 | 3.300 | 3.200 | 3.450 | 3.150 | 3.150 | 5.350 | 3.200 | 2.850 | 3.250 | 3.500 | 3.000 | 2.900 | 3.250 | 3.150 | 2.900 | 2.900 | 3.200 | 3.250 | 2.900 | 0.250 |  |
| irregular | open | reverse | 2.950 | 3.100 | 3.000 | 2.850 | 3.150 | 3.150 | 4.800 | 3.100 | 2.950 | 3.200 | 3.100 | 2.850 | 2.850 | 3.150 | 3.100 | 2.900 | 2.900 | 3.150 | 3.250 | 2.850 | 0.100 |  |
| irregular | reserved | forward | 2.800 | 3.050 | 2.900 | 2.800 | 2.900 | 2.900 | 4.500 | 2.900 | 3.000 | 3.100 | 3.050 | 2.850 | 2.850 | 3.200 | 3.000 | 2.850 | 2.850 | 3.200 | 3.200 | 2.850 | 0.150 |  |
| irregular | reserved | reverse | 2.850 | 3.000 | 2.950 | 2.900 | 2.850 | 2.800 | 4.450 | 2.900 | 2.900 | 3.100 | 3.050 | 2.800 | 2.850 | 3.100 | 3.100 | 2.850 | 2.850 | 3.200 | 3.200 | 2.850 | 0.100 |  |
| islands | open | forward | 1.650 | 2.650 | 2.300 | 1.550 | 1.600 | 1.650 | 6.200 | 1.650 | 1.550 | 1.850 | 1.900 | 1.450 | 1.500 | 1.900 | 1.850 | 1.650 | 1.500 | 1.900 | 2.000 | 1.500 | 0.150 |  |
| islands | open | reverse | 1.500 | 2.350 | 2.300 | 1.550 | 1.700 | 1.650 | 5.750 | 1.600 | 1.500 | 1.800 | 1.900 | 1.550 | 1.550 | 1.850 | 1.800 | 1.500 | 1.500 | 1.900 | 1.850 | 1.400 | 0.100 |  |
| islands | reserved | forward | 1.500 | 2.300 | 2.150 | 1.500 | 1.500 | 1.500 | 5.550 | 1.550 | 1.700 | 1.800 | 1.900 | 1.500 | 1.500 | 1.900 | 1.800 | 1.500 | 1.500 | 1.900 | 1.850 | 1.500 | 0.200 |  |
| islands | reserved | reverse | 1.500 | 2.300 | 2.200 | 1.550 | 1.500 | 1.500 | 5.500 | 1.500 | 1.550 | 1.900 | 1.850 | 1.500 | 1.500 | 1.850 | 1.750 | 1.500 | 1.550 | 1.850 | 1.900 | 1.550 | 0.050 |  |
| switch | open | forward | 1.700 | 2.600 | 2.400 | 1.700 | 1.800 | 1.850 | 3.950 | 1.700 | 1.650 | 1.950 | 2.000 | 1.800 | 1.850 | 2.150 | 2.050 | 1.750 | 1.650 | 2.000 | 2.100 | 1.650 | 0.150 |  |
| switch | open | reverse | 1.650 | 2.250 | 2.350 | 1.700 | 1.850 | 1.700 | 4.000 | 1.850 | 1.800 | 2.300 | 2.050 | 1.700 | 1.700 | 2.000 | 1.900 | 1.650 | 1.650 | 1.950 | 2.000 | 1.700 | 0.100 |  |
| switch | reserved | forward | 1.650 | 2.250 | 2.250 | 1.700 | 1.700 | 1.700 | 3.750 | 1.600 | 1.800 | 1.900 | 1.900 | 1.650 | 1.600 | 2.000 | 1.900 | 1.650 | 1.600 | 2.000 | 2.000 | 1.600 | 0.150 |  |
| switch | reserved | reverse | 1.700 | 2.300 | 2.300 | 1.700 | 1.600 | 1.700 | 3.500 | 1.600 | 1.650 | 1.900 | 1.900 | 1.650 | 1.700 | 2.050 | 1.900 | 1.700 | 1.700 | 2.000 | 2.000 | 1.700 | 0.000 |  |
| bands | open | forward | 1.850 | 3.550 | 3.450 | 1.850 | 2.050 | 2.250 | 6.900 | 2.050 | 1.800 | 2.100 | 2.350 | 1.700 | 1.850 | 2.250 | 2.150 | 1.850 | 1.750 | 2.200 | 2.150 | 1.800 | 0.100 |  |
| bands | open | reverse | 1.800 | 3.100 | 3.000 | 1.800 | 1.800 | 1.700 | 6.550 | 1.900 | 1.900 | 2.000 | 2.100 | 1.850 | 1.700 | 2.200 | 2.100 | 1.750 | 1.700 | 2.150 | 2.150 | 1.800 | 0.100 |  |
| bands | reserved | forward | 1.750 | 3.000 | 2.800 | 1.700 | 1.700 | 1.800 | 6.100 | 1.700 | 1.900 | 2.000 | 2.300 | 1.750 | 1.650 | 2.200 | 2.050 | 1.700 | 1.700 | 2.100 | 2.100 | 1.750 | 0.150 |  |
| bands | reserved | reverse | 1.700 | 3.000 | 2.850 | 1.750 | 1.700 | 1.700 | 6.050 | 1.750 | 1.700 | 2.000 | 2.250 | 1.750 | 1.700 | 2.100 | 2.050 | 1.800 | 1.700 | 2.100 | 2.250 | 1.700 | 0.100 |  |
| drift | open | forward | 2.400 | 5.100 | 4.250 | 2.750 | 2.550 | 2.400 | 7.900 | 2.550 | 2.150 | 2.750 | 3.500 | 2.200 | 2.450 | 2.700 | 2.850 | 2.450 | 2.200 | 2.700 | 2.750 | 2.200 | 0.350 |  |
| drift | open | reverse | 2.250 | 4.250 | 3.950 | 2.200 | 2.350 | 2.300 | 7.650 | 2.350 | 2.200 | 2.600 | 2.750 | 2.250 | 2.300 | 2.800 | 2.800 | 2.300 | 2.550 | 2.700 | 2.700 | 2.200 | 0.350 |  |
| drift | reserved | forward | 2.200 | 4.100 | 3.900 | 2.200 | 2.200 | 2.150 | 6.900 | 2.250 | 2.300 | 2.650 | 2.650 | 2.200 | 2.200 | 2.650 | 2.550 | 2.200 | 2.200 | 2.700 | 2.650 | 2.250 | 0.100 |  |
| drift | reserved | reverse | 2.250 | 4.050 | 3.900 | 2.200 | 2.200 | 2.200 | 6.900 | 2.300 | 2.200 | 2.600 | 2.600 | 2.300 | 2.200 | 2.700 | 2.550 | 2.200 | 2.300 | 2.650 | 2.700 | 2.200 | 0.100 |  |
| mixedHigh | open | forward | 0.450 | 1.300 | 1.200 | 0.450 | 0.500 | 0.500 | 1.700 | 0.450 | 0.400 | 3.000 | 0.600 | 0.400 | 0.400 | 0.450 | 0.600 | 0.400 | 0.400 | 0.750 | 0.700 | 0.500 | 0.100 |  |
| mixedHigh | open | reverse | 0.400 | 1.300 | 1.150 | 0.450 | 0.550 | 0.500 | 1.850 | 0.500 | 0.400 | 3.000 | 0.600 | 0.500 | 0.500 | 0.500 | 0.750 | 0.500 | 0.500 | 0.700 | 0.700 | 0.450 | 0.100 |  |
| mixedHigh | reserved | forward | 0.450 | 1.250 | 1.100 | 0.400 | 0.450 | 0.450 | 1.600 | 0.500 | 0.400 | 2.900 | 0.600 | 0.450 | 0.500 | 0.500 | 0.650 | 0.500 | 0.400 | 0.700 | 0.800 | 0.500 | 0.100 |  |
| mixedHigh | reserved | reverse | 0.450 | 1.250 | 1.100 | 0.500 | 0.500 | 0.500 | 1.650 | 0.500 | 0.500 | 2.900 | 0.550 | 0.500 | 1.500 | 0.450 | 0.650 | 0.500 | 0.500 | 0.700 | 0.800 | 0.500 | 1.000 |  |
| rotate | open | forward | 0.450 | 1.300 | 1.200 | 0.500 | 0.450 | 0.500 | 1.950 | 0.500 | 0.400 | 3.050 | 0.550 | 0.450 | 0.400 | 0.400 | 0.700 | 0.500 | 0.500 | 0.750 | 0.700 | 0.400 | 0.100 |  |
| rotate | open | reverse | 0.400 | 1.300 | 1.200 | 0.400 | 0.500 | 0.500 | 2.000 | 0.500 | 0.650 | 2.900 | 0.650 | 0.550 | 0.400 | 0.400 | 0.650 | 0.450 | 0.450 | 0.800 | 0.750 | 0.500 | 0.100 |  |
| rotate | reserved | forward | 0.450 | 1.300 | 2.100 | 0.500 | 0.500 | 0.500 | 1.700 | 0.450 | 0.500 | 3.500 | 0.550 | 0.550 | 0.500 | 0.500 | 0.700 | 0.500 | 0.400 | 0.750 | 0.750 | 0.500 | 0.100 |  |
| rotate | reserved | reverse | 0.400 | 1.300 | 1.100 | 0.500 | 0.550 | 0.500 | 1.600 | 0.450 | 0.500 | 3.050 | 0.500 | 0.500 | 0.450 | 0.500 | 0.600 | 0.500 | 0.400 | 0.700 | 0.700 | 0.450 | 0.100 |  |
| gaps | open | forward | 0.450 | 1.300 | 1.250 | 0.450 | 0.500 | 0.450 | 1.700 | 0.450 | 0.550 | 3.650 | 3.400 | 0.500 | 0.450 | 0.500 | 0.700 | 0.500 | 0.500 | 0.750 | 0.800 | 0.450 | 0.050 |  |
| gaps | open | reverse | 0.450 | 1.300 | 1.200 | 0.500 | 0.600 | 0.550 | 1.950 | 0.500 | 0.500 | 3.650 | 3.500 | 0.650 | 0.500 | 0.500 | 0.700 | 0.500 | 0.500 | 0.800 | 0.750 | 0.500 | 0.150 |  |
| gaps | reserved | forward | 0.400 | 1.300 | 1.250 | 0.500 | 0.400 | 0.400 | 1.650 | 0.450 | 0.450 | 3.650 | 3.250 | 0.500 | 0.500 | 0.500 | 0.650 | 0.500 | 0.450 | 0.750 | 0.800 | 0.550 | 0.100 |  |
| gaps | reserved | reverse | 0.450 | 1.300 | 1.200 | 0.500 | 0.500 | 0.500 | 1.700 | 0.500 | 0.450 | 3.600 | 3.300 | 0.500 | 0.500 | 0.550 | 0.600 | 0.500 | 0.500 | 0.750 | 0.700 | 0.450 | 0.050 |  |
| couple | open | forward | 0.450 | 1.300 | 1.200 | 0.450 | 0.500 | 0.500 | 1.800 | 0.450 | 0.450 | 3.650 | 3.400 | 0.450 | 0.450 | 0.550 | 0.750 | 0.500 | 0.450 | 0.800 | 0.750 | 0.400 | 0.050 |  |
| couple | open | reverse | 0.500 | 1.300 | 1.200 | 0.400 | 0.400 | 0.450 | 1.800 | 0.450 | 0.500 | 3.800 | 3.650 | 0.400 | 0.450 | 0.500 | 0.700 | 0.500 | 0.500 | 0.800 | 0.750 | 0.450 | 0.100 |  |
| couple | reserved | forward | 0.500 | 1.350 | 1.200 | 0.450 | 0.500 | 0.450 | 1.700 | 0.500 | 0.500 | 3.600 | 3.300 | 0.500 | 0.500 | 0.600 | 0.750 | 0.500 | 0.450 | 0.800 | 0.750 | 0.500 | 0.050 |  |
| couple | reserved | reverse | 0.450 | 1.350 | 1.150 | 0.500 | 0.500 | 0.450 | 1.700 | 0.500 | 0.500 | 3.700 | 3.300 | 0.500 | 0.500 | 0.500 | 0.750 | 0.450 | 0.450 | 0.750 | 0.750 | 0.500 | 0.050 |  |
| dense | open | forward | 0.600 | 1.300 | 1.200 | 0.550 | 0.600 | 0.650 | 2.200 | 0.600 | 0.500 | 3.450 | 3.550 | 0.600 | 0.550 | 1.250 | 0.650 | 0.550 | 0.500 | 0.800 | 0.800 | 0.600 | 0.100 |  |
| dense | open | reverse | 0.500 | 1.300 | 1.250 | 0.500 | 0.600 | 0.550 | 2.000 | 0.600 | 0.600 | 3.500 | 3.700 | 0.550 | 0.600 | 1.200 | 0.700 | 0.600 | 0.600 | 0.800 | 0.800 | 0.550 | 0.050 |  |
| dense | reserved | forward | 0.650 | 1.300 | 1.200 | 0.550 | 0.500 | 0.600 | 1.900 | 0.600 | 0.600 | 3.400 | 3.400 | 0.600 | 0.600 | 1.300 | 0.650 | 0.550 | 0.550 | 0.800 | 0.700 | 0.600 | 0.100 |  |
| dense | reserved | reverse | 0.650 | 1.350 | 1.300 | 0.600 | 0.600 | 0.600 | 2.000 | 0.600 | 0.600 | 3.400 | 3.350 | 0.600 | 0.550 | 1.200 | 0.700 | 0.550 | 0.550 | 0.850 | 0.800 | 0.600 | 0.050 |  |
| steps | open | forward | 0.600 | 1.400 | 1.300 | 0.600 | 0.650 | 0.650 | 2.100 | 0.700 | 0.650 | 3.700 | 3.250 | 0.600 | 0.600 | 0.600 | 0.800 | 0.600 | 0.600 | 0.900 | 0.950 | 0.600 | 0.050 |  |
| steps | open | reverse | 0.600 | 1.450 | 1.300 | 0.600 | 0.650 | 0.600 | 2.000 | 0.650 | 0.600 | 3.650 | 3.300 | 0.750 | 0.600 | 0.650 | 0.850 | 0.600 | 0.650 | 0.900 | 0.900 | 0.600 | 0.150 |  |
| steps | reserved | forward | 0.650 | 1.400 | 1.300 | 0.600 | 0.550 | 0.600 | 1.850 | 0.550 | 0.600 | 3.550 | 3.250 | 0.600 | 0.600 | 0.650 | 0.800 | 0.600 | 0.650 | 0.850 | 1.000 | 0.600 | 0.050 |  |
| steps | reserved | reverse | 0.600 | 1.400 | 1.300 | 0.650 | 0.700 | 0.650 | 1.800 | 0.600 | 0.650 | 3.600 | 3.300 | 0.650 | 0.700 | 0.600 | 0.800 | 0.650 | 0.600 | 0.850 | 0.950 | 0.600 | 0.100 |  |
| patches | open | forward | 0.750 | 1.450 | 1.300 | 0.650 | 0.700 | 0.700 | 2.100 | 0.700 | 0.600 | 3.600 | 3.000 | 0.650 | 0.600 | 0.550 | 0.750 | 0.600 | 0.600 | 0.800 | 0.850 | 0.600 | 0.100 |  |
| patches | open | reverse | 0.700 | 1.250 | 1.150 | 0.550 | 0.650 | 0.600 | 1.900 | 0.600 | 0.700 | 3.650 | 3.150 | 0.650 | 0.650 | 0.550 | 0.800 | 0.600 | 0.600 | 0.800 | 0.850 | 0.700 | 0.150 |  |
| patches | reserved | forward | 0.600 | 1.300 | 1.200 | 0.600 | 0.600 | 0.600 | 1.700 | 0.650 | 0.600 | 3.600 | 3.000 | 0.600 | 0.650 | 0.550 | 0.750 | 0.600 | 0.600 | 0.900 | 0.800 | 0.600 | 0.050 |  |
| patches | reserved | reverse | 0.600 | 1.400 | 1.150 | 0.650 | 0.650 | 0.600 | 1.700 | 0.650 | 0.600 | 3.700 | 3.000 | 0.600 | 0.700 | 0.550 | 0.750 | 0.600 | 0.650 | 0.850 | 0.900 | 0.600 | 0.100 |  |
| salt | open | forward | 0.800 | 1.550 | 1.400 | 0.900 | 0.950 | 0.900 | 2.050 | 0.900 | 0.850 | 3.550 | 3.350 | 0.850 | 0.800 | 2.900 | 1.000 | 0.800 | 0.800 | 1.100 | 1.100 | 0.850 | 0.100 |  |
| salt | open | reverse | 0.800 | 1.500 | 1.350 | 0.800 | 0.900 | 0.800 | 2.000 | 0.900 | 0.950 | 3.450 | 3.550 | 0.900 | 0.850 | 3.000 | 1.000 | 0.900 | 0.800 | 1.100 | 1.000 | 0.850 | 0.050 |  |
| salt | reserved | forward | 0.800 | 1.500 | 1.350 | 0.900 | 0.800 | 0.850 | 1.950 | 0.800 | 0.850 | 3.500 | 3.400 | 0.800 | 0.800 | 2.850 | 1.050 | 0.800 | 0.900 | 1.100 | 1.100 | 0.800 | 0.100 |  |
| salt | reserved | reverse | 0.800 | 1.500 | 1.400 | 0.800 | 0.900 | 0.800 | 1.950 | 0.850 | 0.800 | 3.500 | 3.450 | 0.800 | 0.800 | 2.900 | 1.000 | 0.800 | 0.850 | 1.050 | 1.100 | 0.900 | 0.050 |  |
| spray | open | forward | 1.850 | 2.150 | 2.050 | 1.800 | 2.150 | 2.050 | 3.350 | 2.100 | 1.800 | 3.350 | 3.300 | 1.800 | 1.800 | 3.350 | 2.450 | 1.800 | 1.900 | 2.450 | 2.550 | 1.800 | 0.100 |  |
| spray | open | reverse | 1.800 | 2.300 | 2.100 | 1.750 | 1.800 | 1.700 | 2.700 | 1.800 | 1.850 | 3.300 | 3.350 | 1.800 | 1.850 | 3.400 | 2.450 | 1.800 | 1.850 | 2.400 | 2.400 | 1.800 | 0.050 |  |
| spray | reserved | forward | 1.800 | 2.200 | 2.100 | 1.750 | 1.800 | 1.700 | 2.800 | 1.800 | 1.800 | 3.300 | 3.300 | 1.800 | 1.800 | 3.300 | 2.450 | 1.750 | 1.750 | 2.400 | 2.450 | 1.800 | 0.050 |  |
| spray | reserved | reverse | 1.800 | 2.150 | 2.050 | 1.800 | 1.800 | 1.700 | 2.750 | 1.800 | 1.800 | 3.300 | 3.200 | 1.750 | 1.800 | 3.300 | 2.400 | 1.800 | 1.900 | 2.400 | 2.400 | 1.800 | 0.100 |  |
| rare | open | forward | 0.500 | 1.400 | 1.250 | 0.550 | 0.600 | 0.650 | 1.900 | 0.550 | 0.500 | 3.650 | 3.200 | 0.450 | 0.550 | 1.000 | 0.700 | 0.550 | 0.550 | 0.800 | 0.800 | 0.450 | 0.100 |  |
| rare | open | reverse | 0.550 | 1.300 | 1.200 | 0.500 | 0.550 | 0.550 | 1.750 | 0.500 | 0.650 | 3.650 | 3.400 | 0.600 | 0.500 | 1.100 | 0.800 | 0.600 | 0.550 | 0.800 | 0.800 | 0.500 | 0.100 |  |
| rare | reserved | forward | 0.550 | 1.350 | 1.200 | 0.600 | 0.550 | 0.550 | 1.650 | 0.550 | 0.550 | 3.700 | 3.200 | 0.550 | 0.500 | 1.100 | 0.700 | 0.550 | 0.500 | 0.800 | 0.750 | 0.550 | 0.050 |  |
| rare | reserved | reverse | 0.600 | 1.200 | 1.150 | 0.550 | 0.550 | 0.550 | 1.700 | 0.550 | 0.550 | 3.600 | 3.300 | 0.600 | 0.600 | 1.000 | 0.750 | 0.600 | 0.500 | 0.800 | 0.800 | 0.550 | 0.050 |  |
| twins | open | forward | 0.700 | 1.500 | 1.250 | 0.700 | 0.750 | 0.800 | 2.000 | 0.700 | 0.600 | 3.550 | 3.400 | 0.700 | 0.700 | 1.600 | 1.050 | 0.700 | 0.700 | 0.950 | 0.900 | 0.700 | 0.100 |  |
| twins | open | reverse | 0.700 | 1.350 | 1.200 | 0.700 | 0.700 | 0.700 | 1.750 | 0.650 | 0.700 | 3.550 | 3.650 | 0.650 | 0.700 | 1.700 | 1.150 | 0.750 | 0.700 | 0.950 | 0.900 | 0.700 | 0.050 |  |
| twins | reserved | forward | 0.700 | 1.300 | 1.250 | 0.750 | 0.600 | 0.750 | 1.850 | 0.700 | 0.700 | 3.650 | 3.500 | 0.700 | 0.650 | 1.600 | 1.100 | 0.700 | 0.700 | 1.000 | 0.900 | 0.700 | 0.100 |  |
| twins | reserved | reverse | 0.700 | 1.400 | 1.300 | 0.700 | 0.650 | 0.700 | 1.850 | 0.700 | 0.750 | 3.600 | 3.500 | 0.650 | 0.700 | 1.650 | 1.100 | 0.700 | 0.700 | 0.950 | 0.900 | 0.650 | 0.100 |  |
| mist | open | forward | 1.300 | 1.700 | 1.600 | 1.250 | 1.350 | 1.300 | 2.350 | 1.350 | 1.200 | 3.400 | 3.300 | 1.200 | 1.200 | 3.350 | 1.500 | 1.200 | 1.500 | 1.650 | 1.650 | 1.450 | 0.050 |  |
| mist | open | reverse | 1.200 | 1.750 | 1.600 | 1.250 | 1.300 | 1.300 | 2.200 | 1.250 | 1.350 | 3.600 | 3.550 | 1.400 | 1.350 | 3.400 | 1.450 | 1.250 | 1.350 | 1.500 | 1.500 | 1.250 | 0.100 |  |
| mist | reserved | forward | 1.300 | 1.700 | 1.600 | 1.300 | 1.250 | 1.300 | 2.200 | 1.300 | 1.200 | 3.400 | 3.300 | 1.300 | 1.200 | 3.350 | 1.500 | 1.250 | 1.200 | 1.500 | 1.450 | 1.350 | 0.150 |  |
| mist | reserved | reverse | 1.300 | 1.750 | 1.600 | 1.300 | 1.250 | 1.200 | 2.200 | 1.300 | 1.250 | 3.400 | 3.450 | 1.300 | 1.300 | 3.300 | 1.400 | 1.300 | 1.300 | 1.450 | 1.450 | 1.300 | 0.050 |  |
| shower | open | forward | 2.550 | 3.150 | 3.100 | 2.600 | 2.900 | 2.850 | 4.650 | 2.900 | 2.500 | 3.150 | 3.150 | 2.450 | 2.550 | 3.100 | 3.250 | 2.550 | 2.500 | 3.150 | 3.250 | 2.600 | 0.100 |  |
| shower | open | reverse | 2.450 | 3.200 | 3.050 | 2.550 | 2.500 | 2.400 | 3.850 | 2.450 | 2.650 | 3.150 | 3.300 | 2.600 | 2.400 | 3.200 | 3.400 | 2.550 | 2.500 | 3.050 | 3.100 | 2.450 | 0.150 |  |
| shower | reserved | forward | 2.500 | 3.100 | 3.050 | 2.450 | 2.450 | 2.500 | 3.900 | 2.450 | 2.500 | 3.200 | 3.100 | 2.500 | 2.500 | 3.150 | 3.150 | 2.500 | 2.500 | 3.050 | 3.150 | 2.550 | 0.050 |  |
| shower | reserved | reverse | 2.500 | 3.100 | 3.000 | 2.500 | 2.500 | 2.500 | 3.900 | 2.500 | 2.500 | 3.250 | 3.200 | 2.500 | 2.500 | 3.200 | 3.250 | 2.500 | 2.500 | 3.150 | 3.200 | 2.500 | 0.000 |  |
| triplets | open | forward | 0.700 | 1.400 | 1.300 | 0.750 | 0.800 | 1.500 | 2.200 | 0.750 | 0.650 | 3.600 | 3.400 | 0.700 | 0.700 | 1.600 | 1.550 | 0.700 | 0.700 | 1.650 | 0.900 | 0.700 | 0.050 |  |
| triplets | open | reverse | 0.650 | 1.400 | 1.300 | 0.650 | 0.700 | 1.500 | 1.900 | 0.750 | 0.750 | 3.750 | 3.550 | 0.700 | 0.700 | 1.700 | 1.500 | 0.650 | 0.700 | 1.600 | 0.900 | 0.650 | 0.050 |  |
| triplets | reserved | forward | 0.650 | 1.400 | 1.300 | 0.700 | 0.650 | 1.450 | 1.800 | 0.700 | 0.750 | 3.500 | 3.550 | 0.700 | 0.700 | 1.700 | 1.500 | 0.750 | 0.700 | 1.600 | 0.900 | 0.600 | 0.100 |  |
| triplets | reserved | reverse | 0.700 | 1.400 | 1.300 | 0.700 | 0.700 | 1.400 | 1.750 | 0.750 | 0.700 | 3.600 | 3.450 | 0.750 | 0.700 | 1.700 | 1.550 | 0.750 | 0.700 | 1.600 | 0.950 | 0.700 | 0.050 |  |
| steady | open | forward | 0.600 | 1.300 | 1.250 | 0.700 | 0.700 | 0.650 | 2.150 | 0.600 | 0.600 | 3.350 | 3.350 | 0.600 | 0.600 | 1.550 | 0.650 | 0.700 | 0.600 | 0.900 | 0.900 | 0.600 | 0.100 |  |
| steady | open | reverse | 0.600 | 1.300 | 1.200 | 0.600 | 0.700 | 0.700 | 2.300 | 0.700 | 0.650 | 3.500 | 3.550 | 0.600 | 0.600 | 1.550 | 0.550 | 0.650 | 0.600 | 0.800 | 0.850 | 0.650 | 0.050 |  |
| steady | reserved | forward | 0.600 | 1.300 | 1.200 | 0.600 | 0.550 | 0.600 | 2.000 | 0.650 | 0.600 | 3.550 | 3.300 | 0.600 | 0.600 | 1.450 | 0.700 | 0.600 | 0.550 | 0.850 | 0.950 | 0.700 | 0.150 |  |
| steady | reserved | reverse | 0.600 | 1.300 | 1.200 | 0.650 | 0.650 | 0.700 | 2.000 | 0.600 | 0.700 | 3.400 | 3.450 | 0.600 | 0.600 | 1.550 | 0.600 | 0.600 | 0.650 | 0.850 | 0.850 | 0.600 | 0.100 |  |
| broken | open | forward | 1.400 | 1.450 | 1.400 | 1.350 | 1.450 | 1.300 | 1.900 | 1.400 | 1.300 | 3.500 | 3.450 | 1.300 | 1.350 | 1.600 | 1.450 | 1.350 | 1.350 | 1.500 | 1.600 | 1.400 | 0.050 |  |
| broken | open | reverse | 1.400 | 1.400 | 1.350 | 1.300 | 1.500 | 1.450 | 2.100 | 1.450 | 1.400 | 3.850 | 3.750 | 1.400 | 1.350 | 1.600 | 1.500 | 1.400 | 1.400 | 1.450 | 1.500 | 1.350 | 0.100 |  |
| broken | reserved | forward | 1.350 | 1.400 | 1.250 | 1.450 | 1.350 | 1.300 | 1.850 | 1.350 | 1.300 | 3.500 | 3.500 | 1.300 | 1.300 | 1.700 | 1.500 | 1.300 | 1.350 | 1.550 | 1.500 | 1.350 | 0.100 |  |
| broken | reserved | reverse | 1.350 | 1.400 | 1.350 | 1.300 | 1.350 | 1.250 | 1.900 | 1.400 | 1.300 | 3.600 | 3.500 | 1.400 | 1.400 | 1.700 | 1.500 | 1.300 | 1.300 | 1.550 | 1.650 | 1.350 | 0.100 |  |
| quartets | open | forward | 1.300 | 1.450 | 1.250 | 1.300 | 1.350 | 1.500 | 2.150 | 1.500 | 1.300 | 3.500 | 3.450 | 1.350 | 1.300 | 1.550 | 1.500 | 1.300 | 1.350 | 1.650 | 1.550 | 1.400 | 0.150 |  |
| quartets | open | reverse | 1.300 | 1.400 | 1.300 | 1.300 | 1.300 | 1.400 | 1.850 | 1.300 | 1.350 | 3.750 | 3.600 | 1.400 | 1.300 | 1.600 | 1.550 | 1.300 | 1.250 | 1.700 | 1.500 | 1.350 | 0.100 |  |
| quartets | reserved | forward | 1.400 | 1.400 | 1.350 | 1.350 | 1.300 | 1.350 | 1.900 | 1.300 | 1.300 | 3.500 | 3.500 | 1.350 | 1.300 | 1.500 | 1.600 | 1.350 | 1.250 | 1.650 | 1.600 | 1.350 | 0.100 |  |
| quartets | reserved | reverse | 1.400 | 1.400 | 1.350 | 1.300 | 1.300 | 1.400 | 1.800 | 1.300 | 1.350 | 3.550 | 3.400 | 1.300 | 1.400 | 1.600 | 1.600 | 1.250 | 1.300 | 1.650 | 1.550 | 1.400 | 0.150 |  |

### i32 on Firefox 162.0

| Input | Layout | Order | Slop | C | Zig | Slop B | Slop | Prior | Rust | Slop B | Slop | C recent | C lanes | Slop B | Slop | C resume | C sparse | Slop B | Slop | C pairs | C triples | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 6.000 | 4.000 | 2.000 | 2.500 | 3.500 | 10.500 | 2.000 | 2.500 | 4.000 | 4.500 | 3.500 | 2.500 | 3.000 | 3.000 | 1.500 | 3.500 | 5.000 | 4.500 | 4.000 | 1.000 |  |
| valid | open | reverse | 1.000 | 4.000 | 3.500 | 1.500 | 1.500 | 1.500 | 6.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | yes |
| valid | reserved | forward | 3.000 | 5.000 | 3.500 | 1.500 | 4.000 | 3.500 | 12.000 | 2.500 | 2.500 | 4.500 | 2.500 | 4.000 | 2.500 | 3.000 | 3.000 | 4.500 | 2.000 | 4.000 | 1.500 | 1.000 | 2.000 |  |
| valid | reserved | reverse | 1.500 | 2.500 | 4.000 | 1.500 | 1.500 | 2.000 | 5.500 | 1.500 | 1.500 | 2.000 | 1.000 | 1.500 | 1.500 | 1.500 | 2.000 | 1.500 | 1.000 | 1.500 | 1.500 | 1.500 | 0.500 | yes |
| edges | open | forward | 2.000 | 4.000 | 3.500 | 2.000 | 2.000 | 1.500 | 6.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| edges | open | reverse | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 1.500 | 6.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| edges | reserved | forward | 1.500 | 3.500 | 3.000 | 1.500 | 1.500 | 1.500 | 5.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| edges | reserved | reverse | 2.000 | 3.000 | 3.000 | 1.000 | 1.500 | 1.000 | 6.000 | 2.000 | 1.500 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| scattered | open | forward | 2.500 | 6.000 | 6.000 | 2.500 | 3.000 | 2.500 | 9.500 | 3.000 | 3.000 | 3.000 | 4.000 | 2.500 | 2.500 | 4.000 | 3.500 | 2.500 | 3.000 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| scattered | open | reverse | 3.000 | 6.000 | 6.000 | 3.000 | 3.000 | 3.000 | 8.500 | 2.500 | 2.500 | 3.000 | 3.500 | 2.000 | 2.500 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 0.500 |  |
| scattered | reserved | forward | 2.000 | 6.000 | 6.000 | 2.500 | 2.500 | 3.000 | 8.000 | 3.000 | 2.500 | 3.000 | 3.500 | 3.000 | 2.000 | 3.000 | 3.500 | 3.000 | 2.000 | 3.000 | 4.000 | 2.000 | 1.000 |  |
| scattered | reserved | reverse | 2.000 | 6.000 | 6.000 | 3.000 | 3.000 | 2.000 | 8.000 | 3.000 | 3.000 | 3.500 | 3.000 | 2.500 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 | 3.500 | 2.000 | 1.000 |  |
| burst | open | forward | 1.000 | 3.000 | 3.500 | 1.000 | 2.000 | 1.000 | 6.000 | 2.500 | 2.000 | 2.000 | 1.000 | 2.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.500 | 1.500 | 1.000 | 2.000 | 0.500 |  |
| burst | open | reverse | 1.000 | 3.000 | 3.000 | 2.000 | 1.000 | 1.000 | 5.000 | 2.000 | 1.500 | 1.500 | 2.000 | 1.000 | 1.500 | 1.000 | 2.000 | 1.500 | 1.500 | 1.000 | 2.000 | 1.000 | 1.000 |  |
| burst | reserved | forward | 1.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 5.500 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 1.000 | 1.500 | 1.500 | 1.000 | 1.500 | 1.000 | 0.500 | yes |
| burst | reserved | reverse | 1.000 | 3.000 | 3.000 | 2.000 | 1.000 | 1.000 | 6.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.500 | 1.000 | 1.500 | 1.500 | 1.500 | 1.000 |  |
| invalid | open | forward | 0.000 | 1.000 | 2.000 | 0.000 | 0.000 | 0.000 | 2.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.000 | 0.000 | 0.500 | 1.000 | 0.000 | 0.500 | 0.000 | 0.500 | 0.500 | 1.000 | yes |
| invalid | open | reverse | 0.000 | 1.500 | 2.000 | 0.000 | 0.000 | 0.500 | 2.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | 0.500 | 0.000 | 0.500 | 0.000 | 0.500 | 0.500 | 0.000 | 1.000 | yes |
| invalid | reserved | forward | 1.000 | 2.000 | 2.000 | 0.000 | 0.500 | 0.000 | 1.000 | 0.000 | 0.500 | 0.000 | 0.500 | 0.000 | 1.000 | 1.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.500 | 0.000 | 1.000 | yes |
| invalid | reserved | reverse | 0.000 | 2.000 | 1.500 | 0.500 | 0.000 | 0.500 | 2.000 | 0.500 | 0.500 | 0.500 | 0.500 | 0.000 | 0.000 | 0.500 | 1.000 | 0.500 | 0.000 | 0.000 | 0.500 | 0.500 | 0.500 | yes |
| pulse | open | forward | 1.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 6.500 | 2.000 | 1.500 | 1.000 | 2.000 | 1.500 | 2.000 | 1.500 | 1.500 | 2.000 | 1.500 | 1.000 | 1.500 | 1.500 | 1.000 |  |
| pulse | open | reverse | 1.000 | 3.500 | 3.000 | 1.000 | 1.500 | 2.000 | 5.000 | 1.000 | 1.500 | 1.500 | 2.000 | 1.500 | 1.500 | 1.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.500 | 0.500 | yes |
| pulse | reserved | forward | 1.000 | 3.000 | 3.000 | 2.000 | 1.000 | 1.000 | 6.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | yes |
| pulse | reserved | reverse | 1.500 | 3.000 | 4.000 | 1.000 | 1.000 | 1.000 | 6.000 | 1.500 | 1.500 | 2.000 | 1.500 | 1.500 | 2.000 | 1.500 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | yes |
| sparse | open | forward | 3.000 | 4.000 | 4.000 | 2.500 | 3.000 | 3.000 | 7.000 | 2.500 | 2.500 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 2.000 | 1.000 |  |
| sparse | open | reverse | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 6.500 | 3.000 | 2.500 | 3.000 | 3.500 | 3.000 | 2.000 | 4.000 | 4.500 | 2.000 | 2.500 | 4.000 | 3.000 | 3.000 | 0.500 |  |
| sparse | reserved | forward | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 7.000 | 3.000 | 2.500 | 3.000 | 3.500 | 2.500 | 3.000 | 3.000 | 4.000 | 3.000 | 2.500 | 3.000 | 3.000 | 2.500 | 0.000 |  |
| sparse | reserved | reverse | 3.000 | 4.000 | 4.500 | 3.000 | 3.000 | 3.000 | 7.500 | 3.000 | 3.000 | 3.500 | 3.500 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 2.000 | 1.000 |  |
| above | open | forward | 0.000 | 1.500 | 1.000 | 0.000 | 0.500 | 0.500 | 2.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | 0.000 | 0.000 | 1.000 | 1.000 | 0.500 | 0.500 | 0.500 | 0.500 | yes |
| above | open | reverse | 0.000 | 2.000 | 1.500 | 0.000 | 0.000 | 0.500 | 2.000 | 1.000 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 | 0.500 | 1.000 | 0.000 | 0.000 | 0.500 | 0.500 | 1.000 | 1.000 | yes |
| above | reserved | forward | 1.000 | 2.000 | 1.500 | 1.000 | 0.500 | 0.500 | 1.000 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | 0.000 | 1.000 | yes |
| above | reserved | reverse | 1.000 | 2.000 | 1.500 | 0.000 | 0.000 | 0.000 | 1.500 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 | 0.500 | 1.000 | 0.500 | 0.500 | 0.500 | 0.500 | 1.000 | 0.000 | 1.000 | yes |
| intervals | open | forward | 2.000 | 2.500 | 2.500 | 2.000 | 3.000 | 2.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| intervals | open | reverse | 2.000 | 2.500 | 2.000 | 2.000 | 1.000 | 2.000 | 4.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| intervals | reserved | forward | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 4.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| intervals | reserved | reverse | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 4.000 | 2.000 | 2.000 | 1.500 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | yes |
| short | open | forward | 3.500 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 4.500 | 2.000 | 2.500 | 2.500 | 2.500 | 2.500 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 1.500 |  |
| short | open | reverse | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 4.500 | 3.000 | 3.000 | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| short | reserved | forward | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| short | reserved | reverse | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 3.500 | 1.500 | 1.500 | 2.500 | 3.000 | 2.000 | 2.500 | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 0.500 |  |
| irregular | open | forward | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 6.000 | 3.000 | 3.500 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 2.500 | 0.500 |  |
| irregular | open | reverse | 3.000 | 4.000 | 3.500 | 3.000 | 4.000 | 3.500 | 7.000 | 4.000 | 3.000 | 3.500 | 4.000 | 3.500 | 3.000 | 3.000 | 3.500 | 2.500 | 3.000 | 4.000 | 3.000 | 3.500 | 0.500 |  |
| irregular | reserved | forward | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 2.500 | 3.000 | 4.500 | 3.500 | 2.500 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| irregular | reserved | reverse | 3.000 | 4.000 | 4.000 | 2.500 | 2.500 | 2.500 | 5.000 | 3.000 | 3.000 | 3.500 | 3.000 | 2.500 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 0.500 |  |
| islands | open | forward | 2.000 | 3.500 | 3.000 | 1.000 | 2.000 | 1.500 | 6.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 1.000 | 1.000 | 1.500 | 1.500 | 1.000 | 1.000 | yes |
| islands | open | reverse | 1.500 | 4.000 | 3.000 | 1.500 | 1.500 | 1.000 | 6.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 2.000 | 1.500 | 2.000 | 1.500 | 0.500 | yes |
| islands | reserved | forward | 1.500 | 3.000 | 3.000 | 1.500 | 1.000 | 1.000 | 6.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | yes |
| islands | reserved | reverse | 1.500 | 3.000 | 3.000 | 1.500 | 2.000 | 1.500 | 6.000 | 1.500 | 1.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | yes |
| switch | open | forward | 1.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 2.000 | 1.500 | 0.500 |  |
| switch | open | reverse | 2.000 | 3.000 | 3.000 | 1.500 | 2.000 | 2.000 | 5.000 | 3.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.000 |  |
| switch | reserved | forward | 1.500 | 3.000 | 2.500 | 1.500 | 2.000 | 1.500 | 4.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| switch | reserved | reverse | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 | 1.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.500 | 1.500 | 1.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| bands | open | forward | 2.000 | 3.500 | 4.000 | 1.500 | 2.000 | 1.500 | 7.000 | 2.000 | 1.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| bands | open | reverse | 2.000 | 4.000 | 3.500 | 1.500 | 2.000 | 2.000 | 6.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 1.500 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.500 | 1.000 |  |
| bands | reserved | forward | 1.000 | 4.000 | 3.500 | 2.000 | 2.000 | 1.500 | 6.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| bands | reserved | reverse | 2.000 | 4.000 | 3.000 | 1.000 | 2.000 | 2.000 | 6.500 | 1.500 | 1.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.000 |  |
| drift | open | forward | 2.500 | 5.000 | 4.000 | 2.000 | 2.500 | 2.500 | 8.500 | 3.000 | 2.500 | 3.000 | 3.000 | 2.000 | 1.500 | 3.000 | 3.000 | 2.500 | 2.000 | 2.500 | 3.000 | 2.500 | 1.000 |  |
| drift | open | reverse | 2.500 | 5.000 | 5.000 | 2.000 | 2.500 | 2.500 | 7.500 | 3.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 2.500 | 2.000 | 0.500 |  |
| drift | reserved | forward | 2.000 | 4.500 | 4.500 | 2.500 | 2.500 | 2.500 | 7.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 0.500 |  |
| drift | reserved | reverse | 2.000 | 4.000 | 4.500 | 3.000 | 2.000 | 2.500 | 7.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 | 1.000 |  |
| mixedHigh | open | forward | 0.000 | 2.000 | 2.000 | 0.500 | 1.000 | 0.500 | 2.000 | 1.000 | 0.500 | 3.000 | 0.500 | 0.500 | 1.000 | 0.500 | 0.000 | 1.000 | 0.500 | 0.500 | 0.500 | 0.000 | 0.500 | yes |
| mixedHigh | open | reverse | 1.000 | 1.500 | 2.000 | 0.000 | 1.000 | 0.000 | 1.000 | 0.000 | 0.000 | 3.000 | 0.500 | 0.500 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 | 0.500 | 0.000 | 0.500 | 1.000 | yes |
| mixedHigh | reserved | forward | 0.000 | 1.500 | 2.000 | 1.000 | 0.500 | 1.000 | 2.000 | 0.500 | 0.000 | 3.500 | 1.000 | 0.000 | 0.000 | 0.500 | 0.000 | 0.500 | 0.000 | 1.000 | 0.500 | 0.500 | 1.000 | yes |
| mixedHigh | reserved | reverse | 1.000 | 2.000 | 1.500 | 0.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.500 | 3.000 | 0.500 | 0.500 | 1.000 | 0.500 | 0.500 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| rotate | open | forward | 0.500 | 2.000 | 2.000 | 1.000 | 0.000 | 1.000 | 2.000 | 1.000 | 0.500 | 3.000 | 0.500 | 0.500 | 0.500 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| rotate | open | reverse | 1.000 | 1.000 | 1.500 | 0.500 | 0.500 | 0.500 | 2.000 | 0.500 | 1.000 | 3.500 | 1.000 | 1.000 | 1.000 | 0.500 | 0.000 | 1.000 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | yes |
| rotate | reserved | forward | 0.500 | 1.500 | 1.000 | 1.000 | 0.500 | 0.000 | 2.000 | 0.500 | 0.000 | 4.000 | 0.500 | 1.000 | 0.500 | 0.000 | 0.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| rotate | reserved | reverse | 0.000 | 1.500 | 1.500 | 0.500 | 1.000 | 0.000 | 1.500 | 0.500 | 1.000 | 3.000 | 0.000 | 0.000 | 0.500 | 0.500 | 0.500 | 0.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | yes |
| gaps | open | forward | 0.500 | 2.000 | 2.000 | 1.000 | 1.000 | 0.000 | 2.000 | 1.000 | 0.000 | 4.000 | 4.000 | 0.500 | 0.500 | 1.000 | 1.000 | 0.000 | 0.500 | 0.500 | 1.000 | 0.000 | 0.500 | yes |
| gaps | open | reverse | 0.500 | 1.000 | 2.000 | 1.000 | 0.500 | 0.500 | 2.000 | 0.000 | 0.500 | 4.000 | 4.000 | 1.000 | 0.000 | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | 0.000 | 1.000 | yes |
| gaps | reserved | forward | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 0.500 | 1.500 | 0.000 | 0.000 | 4.000 | 3.500 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 | 0.000 | 0.000 | 1.000 | 1.000 | yes |
| gaps | reserved | reverse | 1.000 | 2.000 | 2.000 | 0.000 | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 4.000 | 4.000 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| couple | open | forward | 0.000 | 2.000 | 2.000 | 0.000 | 0.500 | 1.000 | 2.000 | 0.500 | 0.500 | 4.000 | 3.000 | 0.000 | 0.500 | 1.000 | 1.000 | 0.000 | 0.000 | 0.500 | 0.500 | 0.500 | 0.500 | yes |
| couple | open | reverse | 0.500 | 2.000 | 2.000 | 0.500 | 1.000 | 0.500 | 2.000 | 0.500 | 0.500 | 4.500 | 3.000 | 1.000 | 0.500 | 0.500 | 0.500 | 0.500 | 0.000 | 0.500 | 1.000 | 0.500 | 0.500 | yes |
| couple | reserved | forward | 1.000 | 2.000 | 2.000 | 0.000 | 0.500 | 0.500 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 0.000 | 0.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| couple | reserved | reverse | 0.500 | 1.000 | 1.500 | 1.000 | 1.000 | 0.500 | 2.000 | 0.500 | 0.500 | 4.000 | 4.000 | 1.000 | 0.000 | 0.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | yes |
| dense | open | forward | 0.500 | 1.500 | 2.000 | 0.500 | 0.500 | 0.500 | 2.000 | 0.500 | 0.500 | 4.500 | 3.500 | 1.000 | 0.500 | 1.500 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 0.000 | 0.500 | yes |
| dense | open | reverse | 0.500 | 2.000 | 2.000 | 0.000 | 0.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 0.500 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| dense | reserved | forward | 0.500 | 2.000 | 1.500 | 0.500 | 0.500 | 0.500 | 2.000 | 0.000 | 0.000 | 3.500 | 4.000 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 | 0.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| dense | reserved | reverse | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 0.500 | 2.500 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 1.500 | 0.500 | 0.000 | 0.500 | 0.500 | 0.500 | 1.000 | 1.000 | yes |
| steps | open | forward | 0.000 | 1.500 | 1.500 | 1.000 | 0.000 | 0.500 | 2.000 | 1.000 | 0.500 | 3.500 | 4.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 1.000 | yes |
| steps | open | reverse | 0.500 | 2.000 | 2.000 | 1.000 | 1.000 | 0.500 | 2.000 | 1.000 | 1.000 | 4.500 | 3.000 | 0.500 | 0.500 | 0.000 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| steps | reserved | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 3.500 | 1.000 | 1.000 | 1.000 | 0.000 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| steps | reserved | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.500 | 4.000 | 4.000 | 0.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| patches | open | forward | 1.000 | 2.000 | 1.500 | 1.000 | 0.500 | 0.500 | 2.000 | 0.000 | 1.000 | 5.000 | 3.500 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| patches | open | reverse | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.000 | 4.000 | 3.000 | 0.500 | 1.500 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| patches | reserved | forward | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 4.500 | 3.500 | 0.500 | 1.000 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| patches | reserved | reverse | 1.000 | 2.000 | 1.500 | 1.000 | 0.000 | 1.000 | 2.000 | 1.000 | 0.500 | 4.000 | 3.000 | 0.000 | 1.000 | 0.500 | 0.500 | 0.500 | 0.500 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| salt | open | forward | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 5.000 | 4.000 | 1.000 | 1.000 | 3.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| salt | open | reverse | 1.000 | 2.000 | 2.000 | 0.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 3.500 | 1.000 | 0.500 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| salt | reserved | forward | 0.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 3.500 | 4.000 | 1.000 | 1.000 | 3.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| salt | reserved | reverse | 1.000 | 2.000 | 1.000 | 0.500 | 1.000 | 0.500 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 0.500 | 3.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| spray | open | forward | 1.500 | 3.000 | 2.500 | 2.000 | 2.000 | 1.000 | 3.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.500 | 3.000 | 2.000 | 1.000 | 3.000 | 3.000 | 1.500 | 1.000 |  |
| spray | open | reverse | 1.000 | 2.500 | 3.000 | 1.000 | 2.000 | 1.500 | 3.000 | 1.500 | 2.000 | 4.000 | 4.000 | 1.000 | 1.500 | 3.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.500 | 2.000 | 1.000 | yes |
| spray | reserved | forward | 1.000 | 2.500 | 2.500 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 | 3.500 | 4.000 | 2.000 | 1.500 | 4.000 | 2.000 | 2.000 | 1.000 | 2.500 | 2.500 | 2.000 | 1.000 |  |
| spray | reserved | reverse | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 | 3.000 | 2.000 | 2.000 | 4.000 | 3.500 | 1.500 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| rare | open | forward | 0.000 | 1.500 | 2.000 | 0.500 | 1.000 | 0.000 | 2.500 | 0.500 | 0.500 | 5.000 | 3.500 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | yes |
| rare | open | reverse | 1.000 | 2.000 | 2.500 | 0.500 | 1.000 | 0.500 | 2.500 | 0.000 | 0.500 | 4.500 | 4.000 | 0.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| rare | reserved | forward | 1.000 | 1.500 | 1.500 | 1.000 | 0.500 | 0.000 | 2.000 | 0.000 | 0.500 | 4.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | 0.000 | 1.000 | yes |
| rare | reserved | reverse | 1.000 | 2.000 | 1.500 | 0.500 | 0.000 | 0.500 | 2.000 | 0.000 | 0.500 | 4.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.000 | 0.500 | 1.000 | 0.000 | 0.500 | yes |
| twins | open | forward | 1.000 | 1.500 | 2.000 | 0.000 | 1.000 | 1.000 | 2.000 | 0.000 | 1.000 | 4.500 | 4.000 | 1.000 | 0.500 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| twins | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 0.500 | 0.500 | 2.000 | 0.500 | 1.000 | 4.000 | 4.000 | 0.500 | 1.000 | 2.000 | 1.500 | 1.000 | 0.500 | 1.000 | 0.000 | 1.000 | 0.500 | yes |
| twins | reserved | forward | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 0.000 | 1.500 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 | yes |
| twins | reserved | reverse | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 0.000 | 2.000 | 0.500 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 0.500 | yes |
| mist | open | forward | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.500 | 1.500 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 4.500 | 2.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 0.500 | yes |
| mist | open | reverse | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.500 | 4.500 | 4.000 | 1.000 | 1.500 | 4.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| mist | reserved | forward | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.500 | 4.000 | 1.500 | 1.000 | 1.000 | 1.500 | 1.000 | 1.500 | 0.500 | yes |
| mist | reserved | reverse | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.500 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.500 | 0.500 | yes |
| shower | open | forward | 3.000 | 3.000 | 3.500 | 2.500 | 2.500 | 3.000 | 4.000 | 2.000 | 3.000 | 3.500 | 4.000 | 2.000 | 2.000 | 3.500 | 4.000 | 2.500 | 2.500 | 3.000 | 3.000 | 2.500 | 1.000 |  |
| shower | open | reverse | 2.500 | 3.000 | 3.000 | 2.500 | 2.500 | 3.000 | 4.500 | 3.000 | 2.000 | 3.000 | 4.000 | 2.000 | 3.000 | 3.000 | 3.500 | 2.500 | 3.000 | 3.000 | 3.000 | 2.500 | 0.500 |  |
| shower | reserved | forward | 2.000 | 2.500 | 3.000 | 2.500 | 3.000 | 2.500 | 4.000 | 2.000 | 2.500 | 4.000 | 4.000 | 3.000 | 2.000 | 4.000 | 3.500 | 2.000 | 2.500 | 3.000 | 3.500 | 2.500 | 1.000 |  |
| shower | reserved | reverse | 2.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.500 | 4.000 | 3.000 | 2.500 | 4.000 | 3.500 | 3.000 | 2.500 | 4.000 | 4.000 | 2.500 | 2.000 | 3.000 | 3.500 | 2.000 | 1.000 |  |
| triplets | open | forward | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 4.000 | 4.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.500 | 0.500 | yes |
| triplets | open | reverse | 0.500 | 2.000 | 2.000 | 1.000 | 0.500 | 1.500 | 2.000 | 1.000 | 0.500 | 4.000 | 4.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.500 | yes |
| triplets | reserved | forward | 1.000 | 1.500 | 2.000 | 1.000 | 0.500 | 1.000 | 2.500 | 1.000 | 1.000 | 4.000 | 4.000 | 0.500 | 1.000 | 2.000 | 2.000 | 1.000 | 0.500 | 1.500 | 1.000 | 1.500 | 1.000 | yes |
| triplets | reserved | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 2.000 | 0.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| steady | open | forward | 0.500 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 2.000 | 0.000 | 1.000 | 4.000 | 4.000 | 1.000 | 0.500 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| steady | open | reverse | 0.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.500 | 1.000 | 1.000 | 3.500 | 4.500 | 0.000 | 0.000 | 2.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| steady | reserved | forward | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 4.000 | 4.000 | 0.500 | 0.000 | 1.500 | 1.000 | 0.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| steady | reserved | reverse | 0.500 | 2.000 | 2.000 | 0.500 | 0.000 | 1.000 | 2.000 | 0.500 | 0.000 | 4.000 | 4.000 | 0.000 | 0.500 | 1.500 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.000 | 1.000 | yes |
| broken | open | forward | 2.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.500 | 2.000 | 1.500 | 1.500 | 4.500 | 3.500 | 1.000 | 1.500 | 1.500 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 |  |
| broken | open | reverse | 2.000 | 2.500 | 3.500 | 1.000 | 1.500 | 1.500 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.500 | 1.500 | 1.000 | 1.000 |  |
| broken | reserved | forward | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 4.500 | 4.000 | 1.500 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.500 | 1.500 | 1.500 | 0.500 | yes |
| broken | reserved | reverse | 1.500 | 2.000 | 1.500 | 1.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.500 | 2.000 | 1.500 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | yes |
| quartets | open | forward | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.500 | 3.000 | 2.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 2.000 | 1.000 |  |
| quartets | open | reverse | 1.500 | 1.500 | 2.000 | 1.000 | 3.000 | 2.500 | 4.500 | 4.000 | 1.000 | 8.000 | 4.500 | 2.000 | 1.500 | 2.500 | 4.500 | 2.000 | 1.500 | 4.000 | 3.000 | 3.000 | 1.500 |  |
| quartets | reserved | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 3.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.500 | 1.000 | 0.000 | yes |
| quartets | reserved | reverse | 3.500 | 2.500 | 1.500 | 3.000 | 2.000 | 3.000 | 4.000 | 4.000 | 3.500 | 7.500 | 6.500 | 1.500 | 1.000 | 4.000 | 2.500 | 2.000 | 1.000 | 3.500 | 1.500 | 2.500 | 2.000 | yes |

### i32 on WebKit 27.2

| Input | Layout | Order | Slop | C | Zig | Slop B | Slop | Prior | Rust | Slop B | Slop | C recent | C lanes | Slop B | Slop | C resume | C sparse | Slop B | Slop | C pairs | C triples | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 3.000 | 4.000 | 2.500 | 2.000 | 2.500 | 5.000 | 3.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.500 | 1.000 | 2.000 | 2.000 | 2.500 | 1.000 | 1.000 | 3.000 | 1.000 |  |
| valid | open | reverse | 2.000 | 3.500 | 3.500 | 2.000 | 3.000 | 2.500 | 6.000 | 3.000 | 3.000 | 2.000 | 1.500 | 2.500 | 2.000 | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 1.000 | 2.000 | 0.500 |  |
| valid | reserved | forward | 3.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 0.000 |  |
| valid | reserved | reverse | 3.000 | 4.500 | 4.500 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| edges | open | forward | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 5.500 | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 2.500 | 1.500 | 2.000 | 2.500 | 3.000 | 2.000 | 1.500 | 2.500 | 0.500 |  |
| edges | open | reverse | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| edges | reserved | forward | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.500 | 8.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| edges | reserved | reverse | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 0.500 |  |
| scattered | open | forward | 3.000 | 6.500 | 7.000 | 3.000 | 3.500 | 4.000 | 9.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 4.000 | 3.000 | 1.000 |  |
| scattered | open | reverse | 4.000 | 6.000 | 7.000 | 3.000 | 3.500 | 4.000 | 8.500 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| scattered | reserved | forward | 4.000 | 8.000 | 7.500 | 4.000 | 4.000 | 4.000 | 10.500 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 4.500 | 4.000 | 0.000 |  |
| scattered | reserved | reverse | 4.000 | 8.000 | 7.000 | 4.000 | 4.000 | 4.000 | 11.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 4.500 | 4.000 | 4.000 | 4.500 | 4.500 | 4.000 | 0.000 |  |
| burst | open | forward | 2.500 | 3.000 | 3.000 | 2.000 | 3.000 | 2.500 | 5.000 | 2.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.500 | 0.500 |  |
| burst | open | reverse | 3.000 | 4.000 | 4.000 | 3.000 | 2.500 | 3.000 | 5.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 1.500 | 1.500 | 2.000 | 0.500 |  |
| burst | reserved | forward | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| invalid | open | forward | 0.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.000 | 0.500 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 0.500 | yes |
| invalid | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 1.000 | 0.000 | yes |
| invalid | reserved | forward | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 0.500 | 1.000 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| invalid | reserved | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| pulse | open | forward | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.500 | 1.000 |  |
| pulse | open | reverse | 2.000 | 3.500 | 4.000 | 3.000 | 2.000 | 3.000 | 5.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 1.000 | 3.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 |  |
| pulse | reserved | forward | 3.000 | 5.000 | 4.500 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| pulse | reserved | reverse | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 0.000 |  |
| sparse | open | forward | 3.000 | 4.000 | 4.000 | 3.500 | 4.000 | 3.500 | 6.000 | 3.500 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 2.500 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| sparse | open | reverse | 3.500 | 4.000 | 4.000 | 3.000 | 4.000 | 3.500 | 6.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| sparse | reserved | forward | 4.000 | 5.000 | 5.500 | 4.000 | 4.000 | 4.000 | 9.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 4.500 | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 0.000 |  |
| sparse | reserved | reverse | 4.000 | 6.000 | 5.500 | 4.000 | 4.000 | 4.000 | 8.500 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| above | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 0.000 | 0.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 1.000 | 0.000 | yes |
| above | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 0.500 | 3.000 | 1.000 | 1.000 | 0.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.500 | 0.500 | 0.500 | 0.500 | 0.000 | yes |
| above | reserved | forward | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| above | reserved | reverse | 1.000 | 2.500 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| intervals | open | forward | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.500 | 1.000 |  |
| intervals | open | reverse | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| intervals | reserved | forward | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 5.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| intervals | reserved | reverse | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| short | open | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 0.500 |  |
| short | open | reverse | 3.000 | 3.000 | 2.500 | 3.000 | 4.000 | 3.500 | 5.000 | 4.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| short | reserved | forward | 3.500 | 4.000 | 4.000 | 3.500 | 3.000 | 3.500 | 6.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.500 | 4.000 | 3.000 | 1.000 |  |
| short | reserved | reverse | 3.500 | 5.000 | 3.500 | 3.000 | 3.500 | 4.000 | 6.000 | 3.500 | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 1.000 |  |
| irregular | open | forward | 3.500 | 3.000 | 4.000 | 4.000 | 3.000 | 4.000 | 5.000 | 4.000 | 3.500 | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 4.000 | 1.000 |  |
| irregular | open | reverse | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 | 6.000 | 4.500 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 0.500 |  |
| irregular | reserved | forward | 4.000 | 5.000 | 4.500 | 4.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 0.000 |  |
| irregular | reserved | reverse | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 6.500 | 4.000 | 4.000 | 4.500 | 5.000 | 4.000 | 4.000 | 4.500 | 4.500 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 0.000 |  |
| islands | open | forward | 2.500 | 3.500 | 3.000 | 2.500 | 3.000 | 2.500 | 4.500 | 2.500 | 2.000 | 1.000 | 1.500 | 2.500 | 2.500 | 1.000 | 2.000 | 2.500 | 2.500 | 1.500 | 1.500 | 3.000 | 0.500 |  |
| islands | open | reverse | 2.500 | 3.000 | 3.500 | 2.500 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 1.000 | 2.000 | 3.000 | 2.500 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 0.500 |  |
| islands | reserved | forward | 3.500 | 5.000 | 4.500 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| islands | reserved | reverse | 3.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.500 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 0.500 |  |
| switch | open | forward | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| switch | open | reverse | 2.500 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.500 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 1.000 |  |
| switch | reserved | forward | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| switch | reserved | reverse | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| bands | open | forward | 3.000 | 4.000 | 4.000 | 2.500 | 3.000 | 3.000 | 5.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| bands | open | reverse | 3.000 | 4.000 | 4.500 | 3.000 | 3.000 | 2.500 | 6.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| bands | reserved | forward | 3.500 | 5.500 | 5.000 | 3.000 | 3.000 | 3.000 | 9.000 | 3.500 | 3.000 | 3.500 | 3.500 | 3.500 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| bands | reserved | reverse | 3.500 | 6.000 | 5.000 | 3.000 | 3.500 | 3.500 | 9.000 | 4.000 | 3.500 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| drift | open | forward | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 6.500 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 0.000 |  |
| drift | open | reverse | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 6.500 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.500 | 2.500 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 0.000 |  |
| drift | reserved | forward | 3.500 | 6.000 | 6.500 | 3.500 | 4.000 | 4.000 | 9.500 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 0.500 |  |
| drift | reserved | reverse | 4.000 | 7.000 | 6.000 | 3.500 | 4.000 | 4.000 | 9.500 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.500 | 4.000 | 1.000 |  |
| mixedHigh | open | forward | 1.000 | 2.000 | 2.000 | 0.500 | 1.000 | 1.000 | 2.500 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.500 | yes |
| mixedHigh | open | reverse | 1.000 | 2.000 | 2.000 | 0.500 | 1.000 | 1.000 | 3.000 | 0.500 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 0.500 | 1.000 | 0.500 | 0.500 | 1.000 | 0.500 | yes |
| mixedHigh | reserved | forward | 0.500 | 2.000 | 3.000 | 1.000 | 0.500 | 1.000 | 3.000 | 1.000 | 1.000 | 4.500 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 0.500 | yes |
| mixedHigh | reserved | reverse | 0.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.500 | 0.500 | 1.000 | 5.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | yes |
| rotate | open | forward | 0.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 0.500 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| rotate | open | reverse | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 3.000 | 0.500 | 0.500 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.500 | yes |
| rotate | reserved | forward | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.000 | 3.000 | 1.000 | 1.000 | 5.000 | 1.000 | 0.500 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.000 | 1.000 | 0.500 | yes |
| rotate | reserved | reverse | 0.500 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 4.000 | 2.000 | 0.500 | 5.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 0.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| gaps | open | forward | 1.000 | 2.500 | 2.500 | 1.000 | 1.000 | 0.500 | 3.000 | 1.000 | 1.000 | 3.500 | 3.500 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.000 | 0.500 | yes |
| gaps | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.000 | 3.500 | 1.000 | 0.500 | 1.000 | 0.000 | 0.500 | 0.000 | 1.000 | 0.500 | 1.000 | 1.000 | yes |
| gaps | reserved | forward | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.000 | 3.500 | 1.000 | 1.000 | 5.000 | 5.000 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.000 | 1.000 | yes |
| gaps | reserved | reverse | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.500 | 3.500 | 0.000 | 1.000 | 5.000 | 4.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 1.000 | 0.500 | 1.000 | yes |
| couple | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 0.500 | 3.000 | 1.000 | 1.000 | 4.000 | 3.500 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.000 | yes |
| couple | open | reverse | 1.000 | 2.500 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.500 | 1.000 | 0.000 | yes |
| couple | reserved | forward | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 4.000 | 1.000 | 1.000 | 5.000 | 4.000 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| couple | reserved | reverse | 1.000 | 2.000 | 3.000 | 0.000 | 1.000 | 0.000 | 3.500 | 0.500 | 1.000 | 5.000 | 4.500 | 1.000 | 0.000 | 0.500 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| dense | open | forward | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 0.500 | 3.000 | 3.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.000 | 1.000 | 0.500 | yes |
| dense | open | reverse | 1.000 | 3.000 | 2.500 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| dense | reserved | forward | 1.000 | 2.500 | 3.000 | 1.000 | 0.500 | 0.500 | 3.000 | 1.000 | 1.000 | 5.000 | 5.000 | 0.000 | 1.000 | 2.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| dense | reserved | reverse | 1.000 | 2.500 | 3.000 | 0.500 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 5.000 | 4.500 | 1.000 | 1.000 | 2.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| steps | open | forward | 0.500 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.000 | 3.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.500 | yes |
| steps | open | reverse | 1.000 | 2.000 | 2.000 | 0.500 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.000 | 3.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 0.000 | 0.500 | 1.000 | 0.500 | yes |
| steps | reserved | forward | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 5.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| steps | reserved | reverse | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 5.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| patches | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 0.000 | 4.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| patches | open | reverse | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 0.500 | 4.000 | 3.500 | 1.000 | 1.000 | 0.000 | 0.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 0.500 | yes |
| patches | reserved | forward | 0.500 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.500 | 1.000 | 1.000 | 5.000 | 4.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| patches | reserved | reverse | 1.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.500 | 1.000 | 1.000 | 5.000 | 4.000 | 0.500 | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| salt | open | forward | 1.000 | 3.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 3.500 | 3.500 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | open | reverse | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.000 | 3.500 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 0.500 |  |
| salt | reserved | forward | 1.000 | 2.500 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 5.000 | 5.000 | 1.000 | 1.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |  |
| salt | reserved | reverse | 1.000 | 2.500 | 3.000 | 1.000 | 1.000 | 1.000 | 4.000 | 1.000 | 1.000 | 4.000 | 5.000 | 1.000 | 1.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 0.000 |  |
| spray | open | forward | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| spray | open | reverse | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.500 | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| spray | reserved | forward | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 4.500 | 2.000 | 2.000 | 5.000 | 5.000 | 2.000 | 2.000 | 4.500 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| spray | reserved | reverse | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 5.000 | 5.000 | 2.000 | 2.000 | 5.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| rare | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.500 | 1.000 | 1.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.000 | yes |
| rare | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 0.000 | 4.000 | 1.000 | 1.000 | 4.000 | 3.500 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | 0.500 | 0.500 | 0.500 | yes |
| rare | reserved | forward | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.500 | 1.000 | 1.000 | 5.000 | 5.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| rare | reserved | reverse | 1.000 | 2.500 | 3.000 | 1.000 | 1.000 | 1.000 | 3.500 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.000 | yes |
| twins | open | forward | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.000 | 3.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| twins | open | reverse | 1.000 | 2.500 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.000 | yes |
| twins | reserved | forward | 1.000 | 2.500 | 3.000 | 1.000 | 0.500 | 1.000 | 3.000 | 1.000 | 1.000 | 5.000 | 5.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| twins | reserved | reverse | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 5.000 | 5.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| mist | open | forward | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 1.500 | 3.000 | 3.500 | 1.000 | 2.000 | 4.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 | 0.500 |  |
| mist | open | reverse | 1.500 | 3.000 | 2.500 | 2.000 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 1.500 | 1.000 | 1.500 | 1.000 | 2.000 | 1.000 | 1.000 |  |
| mist | reserved | forward | 1.000 | 3.000 | 3.000 | 1.500 | 1.500 | 2.000 | 4.000 | 2.000 | 1.000 | 5.000 | 4.000 | 1.000 | 1.500 | 4.500 | 1.000 | 1.500 | 1.500 | 1.000 | 2.000 | 1.000 | 0.500 |  |
| mist | reserved | reverse | 1.000 | 3.000 | 3.000 | 2.000 | 1.500 | 1.500 | 4.000 | 1.500 | 1.500 | 4.500 | 5.000 | 1.500 | 1.500 | 4.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| shower | open | forward | 2.500 | 4.000 | 4.500 | 3.500 | 3.500 | 3.500 | 5.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| shower | open | reverse | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| shower | reserved | forward | 3.000 | 4.500 | 5.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.500 | 5.000 | 5.000 | 3.500 | 3.000 | 5.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| shower | reserved | reverse | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 4.500 | 5.000 | 3.000 | 3.000 | 5.000 | 5.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.500 | 0.000 |  |
| triplets | open | forward | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 3.000 | 4.000 | 1.000 | 1.000 | 1.500 | 1.500 | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 0.000 | yes |
| triplets | open | reverse | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 0.000 | yes |
| triplets | reserved | forward | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 2.000 | 3.500 | 1.000 | 1.000 | 5.000 | 5.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.000 | yes |
| triplets | reserved | reverse | 1.000 | 2.500 | 3.000 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.000 | yes |
| steady | open | forward | 0.500 | 2.500 | 3.000 | 1.000 | 1.000 | 1.000 | 4.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| steady | open | reverse | 1.000 | 2.000 | 2.500 | 0.500 | 1.000 | 1.000 | 3.000 | 1.000 | 0.500 | 3.000 | 3.500 | 0.500 | 1.000 | 1.500 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| steady | reserved | forward | 1.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 4.000 | 1.000 | 1.000 | 4.000 | 5.000 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| steady | reserved | reverse | 1.000 | 2.500 | 3.000 | 0.500 | 1.000 | 1.000 | 4.000 | 1.000 | 1.000 | 5.000 | 5.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| broken | open | forward | 2.000 | 3.000 | 3.000 | 2.000 | 1.500 | 2.000 | 3.000 | 1.500 | 1.000 | 3.500 | 3.000 | 1.500 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.500 | 1.000 | 1.000 |  |
| broken | open | reverse | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.500 | 1.500 | 1.500 | 1.000 | 2.000 | 0.500 |  |
| broken | reserved | forward | 1.000 | 2.000 | 3.000 | 2.000 | 1.000 | 1.000 | 3.000 | 1.500 | 1.000 | 5.000 | 5.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| broken | reserved | reverse | 2.000 | 2.500 | 3.000 | 1.000 | 1.500 | 2.000 | 3.500 | 2.000 | 2.000 | 5.000 | 4.500 | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 1.500 | 2.000 | 1.500 | 1.000 | 1.000 |  |
| quartets | open | forward | 1.500 | 2.500 | 3.000 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 | 4.000 | 3.500 | 2.000 | 1.000 | 1.500 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 2.000 | 1.000 |  |
| quartets | open | reverse | 2.000 | 3.000 | 2.500 | 1.500 | 2.000 | 1.500 | 3.000 | 2.000 | 1.500 | 4.000 | 4.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 |  |
| quartets | reserved | forward | 2.000 | 2.500 | 3.000 | 1.500 | 1.500 | 2.000 | 3.500 | 1.500 | 2.000 | 4.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| quartets | reserved | reverse | 1.000 | 2.000 | 3.000 | 1.000 | 1.500 | 2.000 | 4.000 | 2.000 | 2.000 | 5.000 | 5.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |

### i64 on Node v26.14.0

| Input | Layout | Order | Slop | C | Zig | Slop B | Slop | Prior | Rust | Slop B | Slop | C recent | C lanes | Slop B | Slop | C resume | C sparse | Slop B | Slop | C pairs | C triples | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.627 | 2.339 | 2.306 | 1.649 | 1.599 | 1.603 | 4.883 | 1.614 | 1.609 | 1.861 | 1.868 | 1.620 | 1.601 | 1.859 | 1.864 | 1.642 | 1.651 | 1.927 | 1.834 | 1.624 | 0.041 |  |
| valid | open | reverse | 1.613 | 2.321 | 2.296 | 1.626 | 1.602 | 1.612 | 4.863 | 1.604 | 1.601 | 1.863 | 1.849 | 1.613 | 1.627 | 1.864 | 1.869 | 1.623 | 1.609 | 1.887 | 1.789 | 1.649 | 0.040 |  |
| valid | reserved | forward | 1.606 | 2.325 | 2.296 | 1.608 | 1.617 | 1.606 | 4.926 | 1.613 | 1.607 | 1.840 | 1.858 | 1.609 | 1.624 | 1.860 | 1.878 | 1.623 | 1.619 | 1.852 | 1.819 | 1.619 | 0.003 |  |
| valid | reserved | reverse | 1.633 | 2.322 | 2.294 | 1.611 | 1.608 | 1.608 | 4.869 | 1.627 | 1.610 | 1.840 | 1.859 | 1.623 | 1.682 | 1.856 | 1.858 | 1.649 | 1.640 | 1.884 | 1.859 | 1.633 | 0.033 |  |
| edges | open | forward | 1.880 | 2.556 | 2.369 | 1.902 | 1.880 | 1.900 | 4.942 | 1.914 | 1.855 | 2.197 | 2.227 | 1.867 | 1.854 | 2.161 | 2.207 | 1.925 | 1.906 | 2.241 | 2.163 | 1.889 | 0.071 |  |
| edges | open | reverse | 1.907 | 2.501 | 2.363 | 1.918 | 1.871 | 1.863 | 4.922 | 1.878 | 1.867 | 2.147 | 2.157 | 1.865 | 1.954 | 2.257 | 2.274 | 1.958 | 1.974 | 2.202 | 2.162 | 1.869 | 0.104 |  |
| edges | reserved | forward | 1.851 | 2.509 | 2.367 | 1.880 | 1.854 | 1.929 | 4.938 | 1.874 | 1.868 | 2.206 | 2.200 | 1.859 | 1.899 | 2.247 | 2.283 | 1.909 | 1.854 | 2.209 | 2.161 | 1.856 | 0.029 |  |
| edges | reserved | reverse | 1.880 | 2.482 | 2.344 | 1.902 | 1.956 | 1.911 | 4.913 | 1.886 | 1.867 | 2.163 | 2.145 | 1.869 | 1.859 | 2.180 | 2.179 | 1.872 | 1.879 | 2.252 | 2.157 | 1.863 | 0.070 |  |
| scattered | open | forward | 2.486 | 5.550 | 5.605 | 2.516 | 2.484 | 2.517 | 7.793 | 2.482 | 2.458 | 2.961 | 2.966 | 2.457 | 2.445 | 2.911 | 2.992 | 2.460 | 2.484 | 2.995 | 2.970 | 2.483 | 0.031 |  |
| scattered | open | reverse | 2.525 | 5.609 | 5.601 | 2.510 | 2.456 | 2.514 | 7.740 | 2.454 | 2.459 | 2.981 | 2.997 | 2.457 | 2.582 | 3.028 | 3.044 | 2.583 | 2.465 | 2.949 | 3.006 | 2.446 | 0.020 |  |
| scattered | reserved | forward | 2.453 | 5.567 | 5.586 | 2.454 | 2.572 | 2.651 | 7.827 | 2.455 | 2.487 | 2.933 | 2.961 | 2.496 | 2.456 | 2.942 | 2.972 | 2.482 | 2.463 | 2.959 | 2.989 | 2.445 | 0.117 |  |
| scattered | reserved | reverse | 2.466 | 5.607 | 5.593 | 2.469 | 2.534 | 2.530 | 7.774 | 2.519 | 2.459 | 2.966 | 3.034 | 2.475 | 2.471 | 2.900 | 2.980 | 2.462 | 2.459 | 3.008 | 2.979 | 2.502 | 0.042 |  |
| burst | open | forward | 1.621 | 2.337 | 2.361 | 1.636 | 1.602 | 1.605 | 4.859 | 1.601 | 1.626 | 1.847 | 1.850 | 1.634 | 1.599 | 1.850 | 1.868 | 1.605 | 1.607 | 1.878 | 1.816 | 1.639 | 0.032 |  |
| burst | open | reverse | 1.647 | 2.381 | 2.315 | 1.631 | 1.606 | 1.606 | 4.866 | 1.625 | 1.651 | 1.844 | 1.877 | 1.621 | 1.707 | 1.962 | 1.952 | 1.773 | 1.634 | 1.896 | 1.812 | 1.640 | 0.066 |  |
| burst | reserved | forward | 1.612 | 2.334 | 2.283 | 1.621 | 1.650 | 1.618 | 4.929 | 1.616 | 1.604 | 1.834 | 1.857 | 1.601 | 1.624 | 1.840 | 1.842 | 1.640 | 1.613 | 1.872 | 1.811 | 1.631 | 0.034 |  |
| burst | reserved | reverse | 1.646 | 2.443 | 2.324 | 1.633 | 1.623 | 1.612 | 4.879 | 1.615 | 1.618 | 1.854 | 1.842 | 1.599 | 1.608 | 1.855 | 1.845 | 1.656 | 1.620 | 1.863 | 1.834 | 1.630 | 0.048 |  |
| invalid | open | forward | 1.039 | 1.501 | 1.396 | 1.070 | 1.050 | 1.060 | 1.802 | 1.045 | 1.025 | 1.044 | 1.036 | 1.047 | 1.031 | 1.052 | 1.060 | 1.036 | 1.030 | 1.051 | 1.046 | 1.036 | 0.030 |  |
| invalid | open | reverse | 1.069 | 1.491 | 1.416 | 1.065 | 1.074 | 1.043 | 1.815 | 1.070 | 1.051 | 1.058 | 1.060 | 1.116 | 1.198 | 1.205 | 1.268 | 1.231 | 1.036 | 1.057 | 1.044 | 1.057 | 0.065 |  |
| invalid | reserved | forward | 1.029 | 1.492 | 1.363 | 1.100 | 1.066 | 1.100 | 1.812 | 1.259 | 1.035 | 1.058 | 1.076 | 1.034 | 1.062 | 1.067 | 1.078 | 1.047 | 1.025 | 1.058 | 1.047 | 1.039 | 0.194 |  |
| invalid | reserved | reverse | 1.046 | 1.486 | 1.430 | 1.091 | 1.045 | 1.038 | 1.820 | 1.062 | 1.051 | 1.074 | 1.058 | 1.041 | 1.057 | 1.096 | 1.080 | 1.043 | 1.045 | 1.060 | 1.043 | 1.058 | 0.045 |  |
| pulse | open | forward | 1.655 | 2.374 | 2.322 | 1.641 | 1.618 | 1.621 | 4.853 | 1.630 | 1.636 | 1.849 | 1.865 | 1.645 | 1.626 | 1.871 | 1.866 | 1.643 | 1.653 | 1.895 | 1.838 | 1.668 | 0.017 |  |
| pulse | open | reverse | 1.639 | 2.326 | 2.314 | 1.618 | 1.642 | 1.629 | 4.874 | 1.632 | 1.633 | 1.853 | 1.856 | 1.630 | 1.770 | 1.946 | 1.960 | 1.679 | 1.655 | 1.897 | 1.806 | 1.642 | 0.091 |  |
| pulse | reserved | forward | 1.628 | 2.315 | 2.275 | 1.642 | 1.636 | 1.706 | 4.942 | 1.645 | 1.621 | 1.879 | 1.862 | 1.630 | 1.621 | 1.912 | 1.876 | 1.630 | 1.634 | 1.858 | 1.823 | 1.631 | 0.014 |  |
| pulse | reserved | reverse | 1.628 | 2.341 | 2.355 | 1.630 | 1.628 | 1.640 | 4.923 | 1.644 | 1.666 | 1.939 | 1.902 | 1.633 | 1.641 | 1.900 | 1.881 | 1.627 | 1.627 | 1.932 | 1.905 | 1.628 | 0.032 |  |
| sparse | open | forward | 2.520 | 3.171 | 3.106 | 2.484 | 2.441 | 2.478 | 5.633 | 2.464 | 2.493 | 2.969 | 2.987 | 2.488 | 2.431 | 3.013 | 2.977 | 2.474 | 2.466 | 2.982 | 2.997 | 2.494 | 0.043 |  |
| sparse | open | reverse | 2.488 | 3.110 | 3.085 | 2.503 | 2.466 | 2.472 | 5.637 | 2.451 | 2.479 | 2.979 | 2.991 | 2.484 | 2.446 | 2.934 | 2.980 | 2.460 | 2.493 | 3.003 | 3.003 | 2.460 | 0.033 |  |
| sparse | reserved | forward | 2.499 | 3.126 | 3.050 | 2.481 | 2.472 | 2.516 | 5.694 | 2.503 | 2.501 | 2.995 | 2.993 | 2.516 | 2.453 | 2.914 | 2.980 | 2.489 | 2.460 | 2.991 | 2.966 | 2.440 | 0.035 |  |
| sparse | reserved | reverse | 2.484 | 3.075 | 3.061 | 2.456 | 2.501 | 2.492 | 5.686 | 2.510 | 2.503 | 2.962 | 2.978 | 2.478 | 2.471 | 2.965 | 3.039 | 2.494 | 2.445 | 3.121 | 3.015 | 2.479 | 0.034 |  |
| above | open | forward | 1.064 | 1.533 | 1.417 | 1.054 | 1.042 | 1.037 | 1.814 | 1.032 | 1.032 | 1.049 | 1.047 | 1.047 | 1.032 | 1.040 | 1.053 | 1.025 | 1.028 | 1.052 | 1.068 | 1.046 | 0.018 |  |
| above | open | reverse | 1.071 | 1.500 | 1.384 | 1.064 | 1.054 | 1.065 | 1.847 | 1.092 | 1.078 | 1.054 | 1.034 | 1.036 | 1.062 | 1.073 | 1.061 | 1.047 | 1.032 | 1.054 | 1.043 | 1.021 | 0.042 |  |
| above | reserved | forward | 1.017 | 1.477 | 1.364 | 1.035 | 1.086 | 1.162 | 1.854 | 1.097 | 1.025 | 1.058 | 1.094 | 1.049 | 1.042 | 1.051 | 1.035 | 1.038 | 1.027 | 1.045 | 1.075 | 1.040 | 0.024 |  |
| above | reserved | reverse | 1.038 | 1.489 | 1.380 | 1.059 | 1.075 | 1.071 | 1.817 | 1.097 | 1.037 | 1.051 | 1.047 | 1.023 | 1.032 | 1.047 | 1.044 | 1.037 | 1.044 | 1.049 | 1.053 | 1.051 | 0.022 |  |
| intervals | open | forward | 1.791 | 2.258 | 2.135 | 1.798 | 1.779 | 1.762 | 3.265 | 1.783 | 1.790 | 1.855 | 1.890 | 1.789 | 1.790 | 1.882 | 1.871 | 1.807 | 1.804 | 1.940 | 1.904 | 1.805 | 0.017 |  |
| intervals | open | reverse | 1.801 | 2.311 | 2.120 | 1.806 | 1.825 | 1.806 | 3.222 | 1.788 | 1.782 | 1.860 | 1.901 | 1.783 | 1.819 | 1.878 | 1.885 | 1.815 | 1.810 | 1.870 | 1.904 | 1.800 | 0.038 |  |
| intervals | reserved | forward | 1.800 | 2.260 | 2.130 | 1.787 | 1.842 | 1.792 | 3.250 | 1.845 | 1.789 | 1.927 | 1.908 | 1.788 | 1.792 | 1.862 | 1.917 | 1.793 | 1.794 | 1.865 | 1.884 | 1.786 | 0.013 |  |
| intervals | reserved | reverse | 1.799 | 2.253 | 2.126 | 1.796 | 1.813 | 1.756 | 3.191 | 1.788 | 1.796 | 1.867 | 1.923 | 1.811 | 1.799 | 1.870 | 1.878 | 1.816 | 1.781 | 1.874 | 1.870 | 1.795 | 0.025 |  |
| short | open | forward | 2.143 | 2.357 | 2.216 | 2.088 | 2.045 | 2.020 | 3.873 | 2.098 | 2.030 | 2.220 | 2.317 | 2.050 | 2.046 | 2.234 | 2.260 | 2.063 | 2.034 | 2.339 | 2.277 | 2.048 | 0.055 |  |
| short | open | reverse | 2.034 | 2.338 | 2.212 | 2.079 | 2.046 | 1.996 | 3.842 | 2.043 | 2.050 | 2.212 | 2.283 | 2.050 | 2.049 | 2.205 | 2.274 | 2.039 | 2.054 | 2.278 | 2.277 | 2.063 | 0.045 |  |
| short | reserved | forward | 2.054 | 2.335 | 2.223 | 2.117 | 2.101 | 2.040 | 3.282 | 2.156 | 2.048 | 2.226 | 2.286 | 2.054 | 2.046 | 2.229 | 2.263 | 2.167 | 2.036 | 2.278 | 2.228 | 2.045 | 0.121 |  |
| short | reserved | reverse | 2.056 | 2.348 | 2.218 | 2.112 | 2.098 | 1.991 | 3.825 | 2.066 | 2.041 | 2.240 | 2.326 | 2.033 | 2.071 | 2.220 | 2.269 | 2.043 | 2.045 | 2.285 | 2.268 | 2.027 | 0.056 |  |
| irregular | open | forward | 2.898 | 3.051 | 2.954 | 2.909 | 2.913 | 2.893 | 4.249 | 2.927 | 2.895 | 3.119 | 3.143 | 2.908 | 2.899 | 3.170 | 3.199 | 2.903 | 2.914 | 3.174 | 3.168 | 2.918 | 0.014 |  |
| irregular | open | reverse | 2.902 | 3.033 | 2.912 | 2.895 | 2.894 | 2.942 | 4.300 | 2.896 | 2.912 | 3.137 | 3.143 | 2.945 | 2.907 | 3.092 | 3.204 | 2.913 | 2.884 | 3.200 | 3.196 | 2.889 | 0.033 |  |
| irregular | reserved | forward | 2.925 | 3.027 | 2.928 | 2.932 | 2.954 | 2.919 | 4.238 | 2.950 | 2.910 | 3.095 | 3.138 | 2.926 | 2.913 | 3.122 | 3.182 | 2.906 | 2.895 | 3.164 | 3.196 | 2.945 | 0.050 |  |
| irregular | reserved | reverse | 2.907 | 3.021 | 2.920 | 2.881 | 2.912 | 2.897 | 4.241 | 2.914 | 2.902 | 3.090 | 3.128 | 2.926 | 2.905 | 3.084 | 3.182 | 2.912 | 2.915 | 3.205 | 3.188 | 2.928 | 0.026 |  |
| islands | open | forward | 1.691 | 2.332 | 2.317 | 1.693 | 1.659 | 1.677 | 4.912 | 1.669 | 1.694 | 1.918 | 1.955 | 1.668 | 1.674 | 1.909 | 1.945 | 1.652 | 1.729 | 2.028 | 1.909 | 1.722 | 0.026 |  |
| islands | open | reverse | 1.666 | 2.312 | 2.295 | 1.723 | 1.670 | 1.660 | 4.908 | 1.669 | 1.678 | 1.946 | 1.914 | 1.697 | 1.669 | 1.965 | 1.940 | 1.667 | 1.682 | 1.933 | 1.917 | 1.659 | 0.057 |  |
| islands | reserved | forward | 1.662 | 2.318 | 2.275 | 1.667 | 1.796 | 1.792 | 5.538 | 1.854 | 1.672 | 1.999 | 1.995 | 1.740 | 1.667 | 1.917 | 1.963 | 1.660 | 1.661 | 1.969 | 1.888 | 1.692 | 0.067 |  |
| islands | reserved | reverse | 1.670 | 2.369 | 2.334 | 1.667 | 1.683 | 1.674 | 4.902 | 1.677 | 1.673 | 1.909 | 1.923 | 1.662 | 1.695 | 1.974 | 1.955 | 1.680 | 1.684 | 2.009 | 2.006 | 1.689 | 0.015 |  |
| switch | open | forward | 1.844 | 2.357 | 2.273 | 1.837 | 1.824 | 1.817 | 3.316 | 1.817 | 1.830 | 1.916 | 1.952 | 1.812 | 1.833 | 1.941 | 2.063 | 1.824 | 1.810 | 1.945 | 1.959 | 1.840 | 0.030 |  |
| switch | open | reverse | 1.826 | 2.369 | 2.255 | 1.841 | 1.858 | 1.799 | 3.303 | 1.835 | 1.806 | 1.941 | 1.936 | 1.810 | 1.875 | 1.984 | 2.198 | 1.823 | 1.841 | 1.952 | 2.010 | 1.822 | 0.052 |  |
| switch | reserved | forward | 1.819 | 2.319 | 2.210 | 1.832 | 1.967 | 2.026 | 3.645 | 2.072 | 1.830 | 1.941 | 1.958 | 1.853 | 1.851 | 1.936 | 2.068 | 1.825 | 1.814 | 1.951 | 1.961 | 1.819 | 0.105 |  |
| switch | reserved | reverse | 1.825 | 2.331 | 2.221 | 1.822 | 1.839 | 1.795 | 3.315 | 1.826 | 1.828 | 1.915 | 1.965 | 1.823 | 1.835 | 1.966 | 2.067 | 1.823 | 1.817 | 1.958 | 1.971 | 1.817 | 0.013 |  |
| bands | open | forward | 1.852 | 2.971 | 2.951 | 1.860 | 1.811 | 1.852 | 5.441 | 1.836 | 1.916 | 2.245 | 2.268 | 1.885 | 1.839 | 2.239 | 2.218 | 1.853 | 1.863 | 2.225 | 2.149 | 1.897 | 0.034 |  |
| bands | open | reverse | 1.844 | 2.932 | 2.894 | 1.842 | 1.890 | 1.888 | 5.436 | 1.854 | 1.854 | 2.224 | 2.225 | 1.875 | 1.824 | 2.202 | 2.207 | 1.827 | 1.833 | 2.226 | 2.154 | 1.835 | 0.036 |  |
| bands | reserved | forward | 1.844 | 2.935 | 2.886 | 1.868 | 1.871 | 1.842 | 5.391 | 1.860 | 1.839 | 2.221 | 2.228 | 1.850 | 1.841 | 2.205 | 2.214 | 1.829 | 1.836 | 2.217 | 2.156 | 1.860 | 0.025 |  |
| bands | reserved | reverse | 1.843 | 2.972 | 2.916 | 1.844 | 1.899 | 1.858 | 5.432 | 1.942 | 1.836 | 2.224 | 2.235 | 1.863 | 1.830 | 2.189 | 2.217 | 1.830 | 1.834 | 2.249 | 2.165 | 1.840 | 0.043 |  |
| drift | open | forward | 2.252 | 3.993 | 4.020 | 2.251 | 2.216 | 2.246 | 6.318 | 2.251 | 2.311 | 2.655 | 2.672 | 2.299 | 2.247 | 2.626 | 2.668 | 2.224 | 2.210 | 2.675 | 2.627 | 2.202 | 0.035 |  |
| drift | open | reverse | 2.243 | 3.940 | 3.906 | 2.268 | 2.207 | 2.261 | 6.316 | 2.205 | 2.242 | 2.660 | 2.642 | 2.218 | 2.221 | 2.642 | 2.672 | 2.200 | 2.224 | 2.657 | 2.631 | 2.216 | 0.025 |  |
| drift | reserved | forward | 2.243 | 3.992 | 3.939 | 2.283 | 2.257 | 2.243 | 6.282 | 2.246 | 2.261 | 2.679 | 2.663 | 2.268 | 2.261 | 2.636 | 2.678 | 2.249 | 2.228 | 2.689 | 2.620 | 2.226 | 0.041 |  |
| drift | reserved | reverse | 2.240 | 3.955 | 3.971 | 2.270 | 2.237 | 2.287 | 6.318 | 2.235 | 2.204 | 2.647 | 2.645 | 2.202 | 2.272 | 2.639 | 2.660 | 2.245 | 2.210 | 2.712 | 2.672 | 2.258 | 0.048 |  |
| mixedHigh | open | forward | 1.080 | 1.480 | 1.392 | 1.139 | 1.064 | 1.176 | 1.806 | 1.067 | 1.214 | 2.993 | 1.327 | 1.167 | 1.069 | 1.886 | 1.878 | 1.089 | 1.056 | 2.159 | 1.947 | 1.057 | 0.059 |  |
| mixedHigh | open | reverse | 1.063 | 1.508 | 1.397 | 1.072 | 1.111 | 1.192 | 1.830 | 1.070 | 1.078 | 2.948 | 1.191 | 1.058 | 1.079 | 1.829 | 1.861 | 1.084 | 1.064 | 2.139 | 1.962 | 1.069 | 0.041 |  |
| mixedHigh | reserved | forward | 1.058 | 1.481 | 1.377 | 1.061 | 1.083 | 1.106 | 1.816 | 1.070 | 1.047 | 2.921 | 1.190 | 1.068 | 1.053 | 1.856 | 1.826 | 1.065 | 1.065 | 2.195 | 1.954 | 1.082 | 0.021 |  |
| mixedHigh | reserved | reverse | 1.091 | 1.482 | 1.374 | 1.073 | 1.053 | 1.081 | 1.800 | 1.070 | 1.077 | 2.930 | 1.183 | 1.080 | 1.102 | 1.848 | 1.859 | 1.080 | 1.076 | 2.194 | 1.973 | 1.069 | 0.022 |  |
| rotate | open | forward | 1.091 | 1.534 | 1.403 | 1.103 | 1.063 | 1.086 | 1.801 | 1.073 | 1.270 | 3.011 | 1.366 | 1.196 | 1.068 | 1.906 | 1.860 | 1.085 | 1.086 | 2.169 | 1.959 | 1.073 | 0.074 |  |
| rotate | open | reverse | 1.070 | 1.531 | 1.366 | 1.057 | 1.063 | 1.086 | 1.817 | 1.087 | 1.065 | 2.939 | 1.183 | 1.066 | 1.074 | 1.837 | 1.850 | 1.060 | 1.054 | 2.132 | 1.948 | 1.054 | 0.023 |  |
| rotate | reserved | forward | 1.053 | 1.504 | 1.370 | 1.103 | 1.085 | 1.094 | 1.820 | 1.065 | 1.089 | 2.988 | 1.256 | 1.096 | 1.084 | 1.873 | 1.869 | 1.077 | 1.030 | 2.159 | 1.961 | 1.059 | 0.050 |  |
| rotate | reserved | reverse | 1.119 | 1.533 | 1.401 | 1.138 | 1.091 | 1.111 | 1.808 | 1.071 | 1.082 | 2.955 | 1.189 | 1.057 | 1.072 | 1.847 | 1.841 | 1.068 | 1.059 | 2.167 | 1.932 | 1.106 | 0.047 |  |
| gaps | open | forward | 1.101 | 1.528 | 1.410 | 1.094 | 1.083 | 1.117 | 1.861 | 1.113 | 1.291 | 3.735 | 3.431 | 1.311 | 1.071 | 1.977 | 1.907 | 1.063 | 1.070 | 2.238 | 2.006 | 1.098 | 0.030 |  |
| gaps | open | reverse | 1.094 | 1.503 | 1.398 | 1.073 | 1.104 | 1.150 | 1.849 | 1.087 | 1.099 | 3.671 | 3.359 | 1.077 | 1.078 | 1.985 | 1.889 | 1.107 | 1.058 | 2.263 | 2.014 | 1.114 | 0.055 |  |
| gaps | reserved | forward | 1.077 | 1.516 | 1.395 | 1.071 | 1.063 | 1.136 | 1.834 | 1.079 | 1.107 | 3.649 | 3.404 | 1.084 | 1.060 | 1.994 | 1.897 | 1.074 | 1.064 | 2.222 | 1.997 | 1.065 | 0.023 |  |
| gaps | reserved | reverse | 1.233 | 1.535 | 1.393 | 1.072 | 1.107 | 1.149 | 1.837 | 1.075 | 1.102 | 3.660 | 3.374 | 1.066 | 1.070 | 2.007 | 1.923 | 1.129 | 1.088 | 2.242 | 2.043 | 1.075 | 0.161 |  |
| couple | open | forward | 1.087 | 1.521 | 1.406 | 1.107 | 1.063 | 1.116 | 1.831 | 1.111 | 1.181 | 3.716 | 3.479 | 1.255 | 1.081 | 1.928 | 1.974 | 1.095 | 1.094 | 2.253 | 2.013 | 1.094 | 0.074 |  |
| couple | open | reverse | 1.089 | 1.512 | 1.393 | 1.073 | 1.104 | 1.186 | 1.947 | 1.271 | 1.099 | 3.673 | 3.414 | 1.093 | 1.066 | 1.941 | 1.934 | 1.059 | 1.076 | 2.216 | 2.002 | 1.066 | 0.167 |  |
| couple | reserved | forward | 1.124 | 1.599 | 1.403 | 1.114 | 1.063 | 1.136 | 1.854 | 1.093 | 1.090 | 3.675 | 3.382 | 1.083 | 1.075 | 1.923 | 1.961 | 1.102 | 1.069 | 2.221 | 2.110 | 1.117 | 0.048 |  |
| couple | reserved | reverse | 1.078 | 1.505 | 1.401 | 1.102 | 1.115 | 1.136 | 1.891 | 1.151 | 1.092 | 3.664 | 3.422 | 1.079 | 1.080 | 1.942 | 1.938 | 1.074 | 1.095 | 2.243 | 2.054 | 1.113 | 0.035 |  |
| dense | open | forward | 1.083 | 1.543 | 1.434 | 1.142 | 1.096 | 1.446 | 2.050 | 1.102 | 1.212 | 3.529 | 3.514 | 1.271 | 1.092 | 2.314 | 2.217 | 1.104 | 1.101 | 2.683 | 2.487 | 1.144 | 0.060 |  |
| dense | open | reverse | 1.113 | 1.537 | 1.436 | 1.149 | 1.137 | 1.411 | 2.022 | 1.113 | 1.100 | 3.515 | 3.494 | 1.090 | 1.136 | 2.401 | 2.265 | 1.120 | 1.097 | 2.683 | 2.447 | 1.088 | 0.036 |  |
| dense | reserved | forward | 1.106 | 1.541 | 1.432 | 1.151 | 1.087 | 1.392 | 2.027 | 1.108 | 1.103 | 3.458 | 3.465 | 1.119 | 1.108 | 2.297 | 2.310 | 1.129 | 1.110 | 2.649 | 2.431 | 1.118 | 0.045 |  |
| dense | reserved | reverse | 1.143 | 1.536 | 1.406 | 1.117 | 1.116 | 1.438 | 2.037 | 1.144 | 1.105 | 3.472 | 3.437 | 1.094 | 1.088 | 2.338 | 2.227 | 1.100 | 1.213 | 2.916 | 2.702 | 1.335 | 0.122 |  |
| steps | open | forward | 1.142 | 1.563 | 1.450 | 1.162 | 1.148 | 1.179 | 1.949 | 1.200 | 1.149 | 3.609 | 3.333 | 1.159 | 1.143 | 2.022 | 2.005 | 1.148 | 1.179 | 2.283 | 2.079 | 1.199 | 0.052 |  |
| steps | open | reverse | 1.155 | 1.591 | 1.482 | 1.199 | 1.180 | 1.186 | 1.949 | 1.182 | 1.167 | 3.617 | 3.350 | 1.165 | 1.207 | 2.048 | 2.110 | 1.182 | 1.168 | 2.248 | 2.065 | 1.179 | 0.044 |  |
| steps | reserved | forward | 1.149 | 1.580 | 1.460 | 1.145 | 1.148 | 1.187 | 1.939 | 1.153 | 1.144 | 3.661 | 3.370 | 1.155 | 1.150 | 1.962 | 2.020 | 1.154 | 1.142 | 2.239 | 2.063 | 1.139 | 0.011 |  |
| steps | reserved | reverse | 1.149 | 1.585 | 1.473 | 1.227 | 1.149 | 1.202 | 1.934 | 1.166 | 1.178 | 3.615 | 3.330 | 1.144 | 1.170 | 1.965 | 2.030 | 1.175 | 1.292 | 2.368 | 2.125 | 1.309 | 0.079 |  |
| patches | open | forward | 1.201 | 1.544 | 1.428 | 1.172 | 1.171 | 1.187 | 1.874 | 1.155 | 1.224 | 3.658 | 3.172 | 1.142 | 1.146 | 1.968 | 1.934 | 1.149 | 1.235 | 2.317 | 2.158 | 1.198 | 0.082 |  |
| patches | open | reverse | 1.167 | 1.532 | 1.416 | 1.142 | 1.160 | 1.188 | 1.883 | 1.154 | 1.140 | 3.682 | 3.191 | 1.160 | 1.177 | 1.970 | 1.959 | 1.184 | 1.151 | 2.281 | 2.111 | 1.144 | 0.024 |  |
| patches | reserved | forward | 1.145 | 1.557 | 1.410 | 1.155 | 1.201 | 1.211 | 1.888 | 1.153 | 1.153 | 3.671 | 3.181 | 1.165 | 1.154 | 1.937 | 1.934 | 1.159 | 1.160 | 2.317 | 2.146 | 1.157 | 0.048 |  |
| patches | reserved | reverse | 1.152 | 1.557 | 1.419 | 1.177 | 1.157 | 1.222 | 2.018 | 1.158 | 1.168 | 3.662 | 3.206 | 1.156 | 1.176 | 1.951 | 1.968 | 1.158 | 1.329 | 2.406 | 2.245 | 1.318 | 0.025 |  |
| salt | open | forward | 1.287 | 1.691 | 1.587 | 1.297 | 1.288 | 1.362 | 2.029 | 1.287 | 1.256 | 3.511 | 3.519 | 1.308 | 1.258 | 3.134 | 2.209 | 1.272 | 1.271 | 2.603 | 2.359 | 1.276 | 0.052 |  |
| salt | open | reverse | 1.278 | 1.696 | 1.560 | 1.257 | 1.278 | 1.344 | 2.044 | 1.275 | 1.275 | 3.553 | 3.489 | 1.284 | 1.259 | 3.159 | 2.252 | 1.296 | 1.307 | 2.616 | 2.335 | 1.308 | 0.037 |  |
| salt | reserved | forward | 1.267 | 1.677 | 1.587 | 1.289 | 1.574 | 1.535 | 2.361 | 1.439 | 1.259 | 3.517 | 3.468 | 1.276 | 1.288 | 3.122 | 2.222 | 1.266 | 1.261 | 2.596 | 2.351 | 1.294 | 0.135 |  |
| salt | reserved | reverse | 1.374 | 1.711 | 1.579 | 1.325 | 1.273 | 1.377 | 2.022 | 1.275 | 1.264 | 3.505 | 3.442 | 1.290 | 1.286 | 3.141 | 2.239 | 1.286 | 1.425 | 2.643 | 2.440 | 1.351 | 0.073 |  |
| spray | open | forward | 1.916 | 2.366 | 2.220 | 1.900 | 1.893 | 1.967 | 2.794 | 1.905 | 1.880 | 3.262 | 3.254 | 1.890 | 1.915 | 3.327 | 3.413 | 1.953 | 1.925 | 4.158 | 3.950 | 1.951 | 0.038 |  |
| spray | open | reverse | 1.910 | 2.349 | 2.205 | 1.901 | 1.908 | 2.037 | 2.856 | 1.944 | 1.931 | 3.312 | 3.317 | 1.909 | 1.933 | 3.362 | 3.460 | 1.921 | 1.933 | 4.179 | 3.940 | 1.913 | 0.036 |  |
| spray | reserved | forward | 1.899 | 2.345 | 2.230 | 1.906 | 1.906 | 1.968 | 2.788 | 1.891 | 1.892 | 3.256 | 3.262 | 1.895 | 1.888 | 3.319 | 3.434 | 1.906 | 1.915 | 4.136 | 3.981 | 1.937 | 0.023 |  |
| spray | reserved | reverse | 1.909 | 2.327 | 2.219 | 1.931 | 1.920 | 1.985 | 2.760 | 1.938 | 1.956 | 3.331 | 3.362 | 1.982 | 1.917 | 3.305 | 3.416 | 1.913 | 2.021 | 4.242 | 4.051 | 1.989 | 0.031 |  |
| rare | open | forward | 1.115 | 1.559 | 1.456 | 1.131 | 1.109 | 1.147 | 1.866 | 1.116 | 1.109 | 3.640 | 3.347 | 1.132 | 1.111 | 2.226 | 1.925 | 1.125 | 1.103 | 2.272 | 2.069 | 1.113 | 0.023 |  |
| rare | open | reverse | 1.111 | 1.558 | 1.446 | 1.107 | 1.141 | 1.144 | 1.871 | 1.110 | 1.105 | 3.647 | 3.350 | 1.106 | 1.139 | 2.248 | 1.949 | 1.120 | 1.116 | 2.285 | 2.037 | 1.153 | 0.038 |  |
| rare | reserved | forward | 1.105 | 1.561 | 1.469 | 1.109 | 1.118 | 1.172 | 1.890 | 1.125 | 1.119 | 3.673 | 3.352 | 1.154 | 1.096 | 2.228 | 1.936 | 1.124 | 1.125 | 2.280 | 2.103 | 1.129 | 0.034 |  |
| rare | reserved | reverse | 1.106 | 1.545 | 1.407 | 1.127 | 1.109 | 1.157 | 1.855 | 1.100 | 1.114 | 3.645 | 3.371 | 1.109 | 1.112 | 2.207 | 1.949 | 1.109 | 1.247 | 2.326 | 2.143 | 1.197 | 0.051 |  |
| twins | open | forward | 1.186 | 1.604 | 1.527 | 1.211 | 1.178 | 1.237 | 1.983 | 1.183 | 1.190 | 3.617 | 3.525 | 1.182 | 1.211 | 2.457 | 2.207 | 1.184 | 1.215 | 2.401 | 2.212 | 1.186 | 0.029 |  |
| twins | open | reverse | 1.210 | 1.648 | 1.503 | 1.187 | 1.196 | 1.242 | 1.949 | 1.190 | 1.212 | 3.637 | 3.497 | 1.201 | 1.177 | 2.503 | 2.247 | 1.239 | 1.179 | 2.425 | 2.202 | 1.178 | 0.062 |  |
| twins | reserved | forward | 1.180 | 1.595 | 1.472 | 1.189 | 1.185 | 1.245 | 1.976 | 1.180 | 1.173 | 3.567 | 3.512 | 1.200 | 1.187 | 2.471 | 2.209 | 1.192 | 1.162 | 2.401 | 2.185 | 1.180 | 0.027 |  |
| twins | reserved | reverse | 1.281 | 1.603 | 1.532 | 1.225 | 1.200 | 1.248 | 1.944 | 1.199 | 1.203 | 3.574 | 3.525 | 1.193 | 1.364 | 2.509 | 2.323 | 1.256 | 1.291 | 2.542 | 2.277 | 1.163 | 0.129 |  |
| mist | open | forward | 1.555 | 1.897 | 1.786 | 1.566 | 1.538 | 1.647 | 2.271 | 1.559 | 1.596 | 3.389 | 3.445 | 1.628 | 1.548 | 3.403 | 2.617 | 1.568 | 1.540 | 3.042 | 2.805 | 1.557 | 0.033 |  |
| mist | open | reverse | 1.547 | 1.872 | 1.775 | 1.573 | 1.578 | 1.665 | 2.320 | 1.541 | 1.548 | 3.452 | 3.511 | 1.558 | 1.561 | 3.405 | 2.611 | 1.562 | 1.549 | 3.076 | 2.812 | 1.553 | 0.037 |  |
| mist | reserved | forward | 1.559 | 1.892 | 1.771 | 1.577 | 1.538 | 1.673 | 2.292 | 1.576 | 1.547 | 3.433 | 3.394 | 1.556 | 1.551 | 3.386 | 2.615 | 1.545 | 1.559 | 3.088 | 2.819 | 1.594 | 0.038 |  |
| mist | reserved | reverse | 1.556 | 1.915 | 1.883 | 1.550 | 1.591 | 1.675 | 2.277 | 1.629 | 1.546 | 3.443 | 3.385 | 1.547 | 1.562 | 3.408 | 2.628 | 1.552 | 1.569 | 3.062 | 2.815 | 1.545 | 0.038 |  |
| shower | open | forward | 2.592 | 3.230 | 3.104 | 2.619 | 2.586 | 2.642 | 3.860 | 2.625 | 2.542 | 3.138 | 3.147 | 2.566 | 2.581 | 3.200 | 5.028 | 2.578 | 2.620 | 4.144 | 4.033 | 2.648 | 0.039 |  |
| shower | open | reverse | 2.611 | 3.212 | 3.077 | 2.649 | 2.564 | 2.618 | 3.872 | 2.554 | 2.550 | 3.188 | 3.162 | 2.554 | 2.625 | 3.173 | 5.109 | 2.593 | 2.553 | 4.095 | 4.063 | 2.594 | 0.041 |  |
| shower | reserved | forward | 2.593 | 3.252 | 3.077 | 2.585 | 2.540 | 2.632 | 3.888 | 2.538 | 2.564 | 3.145 | 3.188 | 2.591 | 2.578 | 3.190 | 5.175 | 2.578 | 2.537 | 4.097 | 4.026 | 2.569 | 0.032 |  |
| shower | reserved | reverse | 2.588 | 3.257 | 3.091 | 2.612 | 2.666 | 2.805 | 3.900 | 2.571 | 2.580 | 3.157 | 3.187 | 2.555 | 2.589 | 3.215 | 5.075 | 2.581 | 2.554 | 4.127 | 4.032 | 2.570 | 0.095 |  |
| triplets | open | forward | 1.200 | 1.626 | 1.506 | 1.235 | 1.257 | 1.769 | 1.963 | 1.206 | 1.192 | 3.576 | 3.518 | 1.199 | 1.219 | 2.488 | 2.322 | 1.192 | 1.174 | 2.866 | 2.228 | 1.205 | 0.052 |  |
| triplets | open | reverse | 1.199 | 1.619 | 1.498 | 1.190 | 1.206 | 1.880 | 1.959 | 1.207 | 1.227 | 3.604 | 3.511 | 1.192 | 1.191 | 2.521 | 2.342 | 1.246 | 1.208 | 2.885 | 2.217 | 1.188 | 0.055 |  |
| triplets | reserved | forward | 1.192 | 1.599 | 1.497 | 1.187 | 1.194 | 1.791 | 1.979 | 1.205 | 1.182 | 3.569 | 3.530 | 1.201 | 1.198 | 2.512 | 2.315 | 1.234 | 1.181 | 2.875 | 2.206 | 1.194 | 0.036 |  |
| triplets | reserved | reverse | 1.202 | 1.615 | 1.510 | 1.199 | 1.486 | 1.859 | 1.995 | 1.406 | 1.188 | 3.584 | 3.508 | 1.188 | 1.238 | 2.489 | 2.333 | 1.188 | 1.200 | 2.890 | 2.209 | 1.174 | 0.080 |  |
| steady | open | forward | 1.133 | 1.519 | 1.413 | 1.192 | 1.108 | 1.223 | 2.122 | 1.117 | 1.141 | 3.368 | 3.443 | 1.132 | 1.093 | 2.494 | 2.118 | 1.121 | 1.147 | 2.610 | 2.414 | 1.141 | 0.059 |  |
| steady | open | reverse | 1.118 | 1.543 | 1.397 | 1.120 | 1.111 | 1.243 | 2.143 | 1.123 | 1.119 | 3.409 | 3.388 | 1.120 | 1.112 | 2.497 | 2.088 | 1.111 | 1.115 | 2.506 | 2.330 | 1.119 | 0.012 |  |
| steady | reserved | forward | 1.115 | 1.528 | 1.429 | 1.180 | 1.110 | 1.263 | 2.141 | 1.120 | 1.124 | 3.382 | 3.343 | 1.134 | 1.108 | 2.518 | 2.109 | 1.119 | 1.195 | 2.507 | 2.342 | 1.127 | 0.068 |  |
| steady | reserved | reverse | 1.124 | 1.504 | 1.398 | 1.122 | 1.255 | 1.380 | 2.356 | 1.250 | 1.143 | 3.388 | 3.406 | 1.186 | 1.147 | 2.501 | 2.099 | 1.117 | 1.109 | 2.505 | 2.351 | 1.119 | 0.043 |  |
| broken | open | forward | 1.616 | 1.602 | 1.498 | 1.676 | 1.635 | 1.690 | 1.965 | 1.664 | 1.609 | 3.582 | 3.536 | 1.674 | 1.587 | 2.556 | 2.363 | 1.622 | 1.644 | 2.910 | 2.751 | 1.619 | 0.065 |  |
| broken | open | reverse | 1.644 | 1.599 | 1.501 | 1.623 | 1.648 | 1.688 | 1.975 | 1.630 | 1.611 | 3.605 | 3.520 | 1.621 | 1.615 | 2.518 | 2.287 | 1.630 | 1.657 | 2.924 | 2.767 | 1.664 | 0.020 |  |
| broken | reserved | forward | 1.628 | 1.592 | 1.506 | 1.615 | 1.662 | 1.742 | 1.993 | 1.653 | 1.623 | 3.577 | 3.497 | 1.643 | 1.616 | 2.491 | 2.299 | 1.677 | 1.747 | 2.945 | 2.805 | 1.677 | 0.070 |  |
| broken | reserved | reverse | 1.685 | 1.632 | 1.491 | 1.634 | 1.689 | 1.712 | 2.018 | 1.662 | 1.621 | 3.621 | 3.513 | 1.612 | 1.640 | 2.512 | 2.379 | 1.672 | 1.660 | 2.939 | 2.745 | 1.674 | 0.051 |  |
| quartets | open | forward | 1.587 | 1.622 | 1.513 | 1.579 | 1.588 | 1.776 | 1.991 | 1.607 | 1.588 | 3.575 | 3.475 | 1.605 | 1.662 | 2.513 | 2.476 | 1.681 | 1.574 | 2.836 | 2.727 | 1.590 | 0.019 |  |
| quartets | open | reverse | 1.599 | 1.626 | 1.515 | 1.579 | 1.627 | 1.824 | 2.063 | 1.613 | 1.646 | 3.607 | 3.499 | 1.605 | 1.661 | 2.530 | 2.455 | 1.708 | 1.594 | 2.830 | 2.729 | 1.596 | 0.047 |  |
| quartets | reserved | forward | 1.586 | 1.628 | 1.566 | 1.608 | 1.605 | 1.813 | 2.002 | 1.581 | 1.576 | 3.587 | 3.509 | 1.595 | 1.597 | 2.441 | 2.341 | 1.601 | 1.600 | 2.855 | 2.746 | 1.611 | 0.023 |  |
| quartets | reserved | reverse | 1.613 | 1.613 | 1.502 | 1.607 | 1.688 | 2.035 | 2.080 | 1.686 | 1.599 | 3.586 | 3.512 | 1.592 | 1.595 | 2.473 | 2.314 | 1.589 | 1.589 | 2.844 | 2.739 | 1.592 | 0.008 |  |

### i64 on Chromium 159.0.8154.58

| Input | Layout | Order | Slop | C | Zig | Slop B | Slop | Prior | Rust | Slop B | Slop | C recent | C lanes | Slop B | Slop | C resume | C sparse | Slop B | Slop | C pairs | C triples | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.600 | 2.300 | 2.300 | 1.550 | 1.550 | 1.600 | 4.950 | 1.600 | 1.500 | 2.000 | 1.900 | 1.500 | 1.550 | 1.850 | 1.800 | 1.550 | 1.550 | 1.900 | 1.900 | 1.550 | 0.050 |  |
| valid | open | reverse | 1.550 | 2.400 | 2.300 | 1.550 | 1.600 | 1.500 | 4.900 | 1.600 | 1.450 | 2.000 | 1.850 | 1.550 | 1.500 | 1.850 | 1.900 | 1.550 | 1.500 | 1.800 | 1.850 | 1.550 | 0.100 |  |
| valid | reserved | forward | 1.600 | 2.400 | 2.300 | 1.600 | 1.500 | 1.600 | 4.800 | 1.500 | 1.500 | 2.050 | 1.950 | 1.550 | 2.050 | 2.000 | 2.000 | 1.700 | 1.900 | 1.900 | 1.900 | 1.550 | 0.350 |  |
| valid | reserved | reverse | 1.500 | 2.400 | 2.300 | 1.850 | 1.700 | 1.600 | 5.100 | 1.800 | 1.600 | 2.000 | 1.900 | 1.550 | 1.850 | 1.900 | 1.900 | 1.550 | 1.500 | 1.900 | 1.800 | 1.600 | 0.350 |  |
| edges | open | forward | 1.800 | 2.500 | 2.350 | 1.750 | 1.800 | 1.900 | 4.950 | 1.850 | 1.800 | 2.200 | 2.200 | 1.800 | 1.900 | 2.150 | 2.200 | 1.800 | 1.750 | 2.200 | 2.200 | 1.800 | 0.100 |  |
| edges | open | reverse | 1.850 | 2.500 | 2.400 | 1.800 | 1.800 | 1.800 | 4.900 | 1.800 | 1.800 | 2.300 | 2.200 | 1.850 | 1.900 | 2.200 | 2.200 | 1.850 | 1.800 | 2.300 | 2.200 | 1.800 | 0.050 |  |
| edges | reserved | forward | 1.900 | 2.500 | 2.300 | 1.850 | 1.800 | 1.850 | 5.550 | 1.800 | 1.800 | 2.350 | 2.250 | 1.800 | 2.100 | 2.100 | 2.150 | 1.800 | 2.100 | 2.250 | 2.200 | 1.900 | 0.300 |  |
| edges | reserved | reverse | 1.850 | 2.500 | 2.350 | 2.100 | 1.800 | 1.900 | 4.950 | 1.850 | 1.850 | 2.250 | 2.250 | 1.800 | 2.200 | 2.200 | 2.250 | 1.900 | 1.800 | 2.150 | 2.150 | 1.800 | 0.300 |  |
| scattered | open | forward | 2.500 | 5.550 | 5.550 | 2.500 | 2.650 | 2.600 | 7.900 | 2.500 | 2.600 | 3.100 | 3.050 | 2.450 | 2.500 | 3.100 | 3.000 | 2.500 | 2.500 | 3.100 | 3.100 | 2.500 | 0.150 |  |
| scattered | open | reverse | 2.400 | 5.700 | 5.550 | 2.500 | 2.500 | 2.550 | 7.900 | 2.500 | 2.500 | 3.100 | 3.050 | 2.500 | 2.500 | 3.100 | 3.050 | 2.450 | 2.550 | 3.100 | 3.100 | 2.450 | 0.100 |  |
| scattered | reserved | forward | 2.450 | 5.650 | 5.650 | 2.500 | 2.500 | 2.500 | 7.900 | 2.400 | 2.500 | 3.100 | 3.100 | 2.500 | 2.500 | 3.200 | 3.150 | 2.550 | 2.500 | 3.000 | 3.150 | 2.500 | 0.100 |  |
| scattered | reserved | reverse | 2.550 | 5.550 | 5.600 | 2.500 | 2.550 | 2.550 | 8.000 | 2.450 | 2.450 | 3.100 | 3.000 | 2.600 | 2.500 | 3.000 | 3.000 | 2.500 | 2.500 | 3.050 | 3.050 | 2.500 | 0.150 |  |
| burst | open | forward | 1.500 | 2.400 | 2.300 | 1.600 | 1.550 | 1.550 | 5.500 | 1.550 | 1.550 | 1.950 | 1.800 | 1.500 | 1.500 | 1.850 | 1.850 | 1.500 | 1.550 | 1.900 | 1.900 | 1.550 | 0.100 |  |
| burst | open | reverse | 1.500 | 2.350 | 2.300 | 1.500 | 1.550 | 1.550 | 4.900 | 1.550 | 1.600 | 2.000 | 1.850 | 1.550 | 1.600 | 1.900 | 1.850 | 1.600 | 1.550 | 1.900 | 1.900 | 1.550 | 0.050 |  |
| burst | reserved | forward | 1.600 | 2.400 | 2.400 | 1.600 | 1.500 | 1.600 | 4.900 | 1.500 | 1.550 | 2.000 | 1.900 | 1.600 | 1.900 | 1.900 | 1.800 | 1.550 | 1.850 | 1.900 | 1.850 | 1.550 | 0.350 |  |
| burst | reserved | reverse | 1.500 | 2.400 | 2.300 | 1.900 | 1.600 | 1.600 | 4.900 | 1.600 | 1.550 | 2.000 | 1.850 | 1.550 | 1.900 | 1.900 | 1.900 | 1.550 | 1.550 | 1.850 | 1.950 | 1.600 | 0.400 |  |
| invalid | open | forward | 1.000 | 1.500 | 1.400 | 1.050 | 1.100 | 1.100 | 1.750 | 1.000 | 1.100 | 1.100 | 1.100 | 1.050 | 1.100 | 1.050 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.100 |  |
| invalid | open | reverse | 1.050 | 1.500 | 1.400 | 1.050 | 1.100 | 1.050 | 1.850 | 1.050 | 1.000 | 1.100 | 1.100 | 1.000 | 1.200 | 1.050 | 1.100 | 1.050 | 1.100 | 1.100 | 1.050 | 1.050 | 0.150 |  |
| invalid | reserved | forward | 1.100 | 1.550 | 1.450 | 1.100 | 1.000 | 1.100 | 1.850 | 1.100 | 1.050 | 1.100 | 1.100 | 1.100 | 1.050 | 1.100 | 1.100 | 1.100 | 1.050 | 1.000 | 1.050 | 1.050 | 0.100 |  |
| invalid | reserved | reverse | 1.100 | 1.500 | 1.400 | 1.000 | 1.100 | 1.100 | 1.850 | 1.100 | 1.100 | 1.050 | 1.050 | 1.050 | 1.050 | 1.050 | 1.100 | 1.100 | 1.100 | 1.100 | 1.100 | 1.050 | 0.100 |  |
| pulse | open | forward | 1.600 | 2.300 | 2.300 | 1.600 | 1.600 | 1.600 | 4.950 | 1.600 | 1.550 | 2.000 | 1.900 | 1.650 | 1.600 | 1.900 | 1.950 | 1.600 | 1.500 | 1.900 | 1.850 | 1.650 | 0.150 |  |
| pulse | open | reverse | 1.500 | 2.300 | 2.250 | 1.550 | 1.600 | 1.600 | 4.900 | 1.550 | 1.600 | 2.000 | 1.900 | 1.550 | 1.600 | 1.900 | 1.900 | 1.600 | 1.600 | 1.900 | 1.950 | 1.550 | 0.050 |  |
| pulse | reserved | forward | 1.550 | 2.300 | 2.300 | 1.900 | 1.500 | 1.650 | 4.900 | 1.600 | 1.500 | 2.050 | 1.950 | 1.550 | 2.000 | 1.900 | 1.850 | 1.550 | 1.850 | 1.950 | 1.900 | 1.600 | 0.450 |  |
| pulse | reserved | reverse | 1.550 | 2.300 | 2.350 | 1.850 | 1.900 | 1.950 | 5.500 | 1.850 | 1.600 | 2.000 | 1.950 | 1.600 | 1.900 | 1.900 | 1.900 | 1.600 | 1.600 | 1.950 | 1.850 | 1.550 | 0.300 |  |
| sparse | open | forward | 2.450 | 3.150 | 3.100 | 2.500 | 2.450 | 2.500 | 5.700 | 2.550 | 2.500 | 3.150 | 3.150 | 2.500 | 2.500 | 3.100 | 3.050 | 2.500 | 2.500 | 3.000 | 3.050 | 2.500 | 0.100 |  |
| sparse | open | reverse | 2.500 | 3.100 | 3.150 | 2.500 | 2.500 | 2.450 | 5.700 | 2.500 | 2.450 | 3.100 | 3.100 | 2.500 | 2.450 | 3.100 | 3.100 | 2.500 | 2.500 | 3.100 | 3.050 | 2.500 | 0.050 |  |
| sparse | reserved | forward | 2.500 | 3.050 | 3.100 | 2.500 | 2.500 | 2.450 | 5.750 | 2.500 | 2.450 | 3.100 | 3.100 | 2.500 | 2.500 | 3.050 | 3.050 | 2.450 | 2.450 | 3.100 | 3.100 | 2.450 | 0.050 |  |
| sparse | reserved | reverse | 2.400 | 3.100 | 3.050 | 2.500 | 2.500 | 2.500 | 5.800 | 2.500 | 2.500 | 3.000 | 3.050 | 2.450 | 2.600 | 3.150 | 3.100 | 2.450 | 2.500 | 3.100 | 3.100 | 2.500 | 0.150 |  |
| above | open | forward | 1.000 | 1.450 | 1.450 | 1.050 | 1.100 | 1.100 | 1.750 | 1.000 | 1.000 | 1.000 | 1.000 | 1.100 | 1.100 | 1.150 | 1.150 | 1.100 | 1.000 | 1.000 | 1.050 | 1.050 | 0.100 |  |
| above | open | reverse | 1.000 | 1.500 | 1.300 | 1.050 | 1.100 | 1.100 | 1.850 | 1.100 | 1.100 | 1.200 | 1.100 | 1.100 | 1.100 | 1.100 | 1.100 | 1.000 | 1.050 | 1.100 | 1.100 | 1.100 | 0.100 |  |
| above | reserved | forward | 1.050 | 1.400 | 1.400 | 1.100 | 1.000 | 1.050 | 1.900 | 1.100 | 1.000 | 1.100 | 1.100 | 1.050 | 1.000 | 1.100 | 1.100 | 1.050 | 1.100 | 1.200 | 1.150 | 1.050 | 0.100 |  |
| above | reserved | reverse | 1.050 | 1.500 | 1.400 | 1.000 | 1.050 | 1.100 | 1.850 | 1.050 | 1.100 | 1.000 | 1.100 | 1.050 | 1.100 | 1.050 | 1.050 | 1.000 | 1.000 | 1.100 | 1.050 | 1.100 | 0.100 |  |
| intervals | open | forward | 1.600 | 2.300 | 2.150 | 1.700 | 1.700 | 1.800 | 3.200 | 1.700 | 1.600 | 1.950 | 1.950 | 1.700 | 1.600 | 1.950 | 1.950 | 1.700 | 1.700 | 1.950 | 2.000 | 1.750 | 0.100 |  |
| intervals | open | reverse | 1.700 | 2.250 | 2.150 | 1.750 | 1.700 | 1.700 | 3.200 | 1.650 | 1.700 | 2.050 | 2.000 | 1.700 | 1.700 | 2.000 | 2.000 | 1.750 | 1.800 | 1.900 | 1.850 | 1.750 | 0.050 |  |
| intervals | reserved | forward | 1.700 | 2.250 | 2.200 | 1.950 | 1.650 | 1.650 | 3.150 | 1.650 | 1.700 | 2.000 | 2.000 | 1.700 | 2.000 | 2.000 | 1.950 | 1.750 | 1.900 | 1.900 | 1.950 | 1.750 | 0.250 |  |
| intervals | reserved | reverse | 1.750 | 2.200 | 2.100 | 1.900 | 1.600 | 1.600 | 3.200 | 1.700 | 1.650 | 2.000 | 1.950 | 1.700 | 1.950 | 1.950 | 1.900 | 1.700 | 1.850 | 2.000 | 2.000 | 1.750 | 0.250 |  |
| short | open | forward | 2.050 | 2.300 | 2.200 | 1.850 | 1.900 | 1.950 | 4.200 | 1.900 | 1.900 | 3.000 | 2.350 | 1.850 | 1.900 | 2.450 | 2.350 | 2.200 | 1.950 | 2.300 | 2.350 | 2.250 | 0.300 |  |
| short | open | reverse | 1.900 | 2.350 | 2.200 | 1.900 | 1.900 | 1.900 | 3.950 | 1.850 | 1.900 | 2.350 | 2.350 | 1.950 | 1.900 | 2.300 | 2.300 | 1.900 | 1.950 | 2.300 | 2.300 | 1.900 | 0.050 |  |
| short | reserved | forward | 1.950 | 2.350 | 2.300 | 2.350 | 1.900 | 2.200 | 3.250 | 1.900 | 1.850 | 2.400 | 2.350 | 1.900 | 2.450 | 2.400 | 2.450 | 1.950 | 2.400 | 2.300 | 2.350 | 1.850 | 0.550 |  |
| short | reserved | reverse | 1.900 | 2.250 | 2.250 | 2.300 | 2.000 | 1.950 | 4.050 | 1.950 | 1.900 | 2.400 | 2.300 | 1.800 | 2.300 | 2.300 | 2.250 | 1.900 | 1.850 | 2.300 | 2.350 | 1.900 | 0.400 |  |
| irregular | open | forward | 2.900 | 3.050 | 2.950 | 2.950 | 2.900 | 2.900 | 4.300 | 2.900 | 2.900 | 3.200 | 3.150 | 2.850 | 2.900 | 3.250 | 3.200 | 3.000 | 2.900 | 3.200 | 3.300 | 2.900 | 0.100 |  |
| irregular | open | reverse | 2.950 | 2.950 | 2.900 | 2.900 | 2.850 | 2.900 | 4.500 | 2.900 | 2.900 | 3.200 | 3.200 | 2.900 | 2.900 | 3.200 | 3.300 | 2.900 | 2.900 | 3.200 | 3.300 | 2.900 | 0.050 |  |
| irregular | reserved | forward | 2.950 | 3.000 | 2.950 | 3.000 | 2.850 | 2.850 | 4.200 | 2.900 | 2.900 | 3.150 | 3.300 | 2.900 | 2.950 | 3.200 | 3.250 | 2.900 | 2.900 | 3.200 | 3.250 | 2.900 | 0.050 |  |
| irregular | reserved | reverse | 2.900 | 3.000 | 2.900 | 2.950 | 2.900 | 2.900 | 4.300 | 2.850 | 2.950 | 3.250 | 3.200 | 2.950 | 2.950 | 3.200 | 3.250 | 2.900 | 2.850 | 3.200 | 3.250 | 2.950 | 0.100 |  |
| islands | open | forward | 1.600 | 2.350 | 2.250 | 1.600 | 1.600 | 1.600 | 4.900 | 1.650 | 1.650 | 2.050 | 2.000 | 1.600 | 1.650 | 1.900 | 1.900 | 1.650 | 1.550 | 2.000 | 1.900 | 1.650 | 0.100 |  |
| islands | open | reverse | 1.650 | 2.300 | 2.300 | 1.700 | 1.600 | 1.600 | 4.900 | 1.550 | 1.600 | 2.100 | 2.000 | 1.650 | 1.600 | 1.950 | 1.900 | 1.600 | 1.600 | 2.000 | 1.900 | 1.600 | 0.050 |  |
| islands | reserved | forward | 1.550 | 2.250 | 2.350 | 1.900 | 1.700 | 1.800 | 5.050 | 1.900 | 1.600 | 2.000 | 2.000 | 1.650 | 1.900 | 1.900 | 2.000 | 1.650 | 1.900 | 1.950 | 1.950 | 1.600 | 0.350 |  |
| islands | reserved | reverse | 1.650 | 2.400 | 2.350 | 1.900 | 1.650 | 1.600 | 4.900 | 1.550 | 1.700 | 2.100 | 2.000 | 1.700 | 1.900 | 1.900 | 1.900 | 1.600 | 1.600 | 1.950 | 1.900 | 1.650 | 0.300 |  |
| switch | open | forward | 1.700 | 2.350 | 2.300 | 1.750 | 1.650 | 1.800 | 3.350 | 1.700 | 1.700 | 2.000 | 2.000 | 1.700 | 1.700 | 2.000 | 2.100 | 1.750 | 1.650 | 2.000 | 2.000 | 1.750 | 0.100 |  |
| switch | open | reverse | 1.700 | 2.400 | 2.250 | 1.750 | 1.700 | 1.700 | 3.350 | 1.800 | 1.750 | 2.100 | 2.000 | 1.700 | 1.700 | 2.050 | 2.050 | 1.750 | 1.750 | 2.050 | 1.950 | 1.850 | 0.100 |  |
| switch | reserved | forward | 1.850 | 2.400 | 2.200 | 2.000 | 1.700 | 1.700 | 3.400 | 1.700 | 1.700 | 2.000 | 2.000 | 1.700 | 1.900 | 2.050 | 2.050 | 1.750 | 1.900 | 2.050 | 2.050 | 1.800 | 0.150 |  |
| switch | reserved | reverse | 1.800 | 2.350 | 2.250 | 2.000 | 1.650 | 1.750 | 3.400 | 1.800 | 1.900 | 2.150 | 2.050 | 1.850 | 2.000 | 2.000 | 2.100 | 1.750 | 1.700 | 1.950 | 2.000 | 1.800 | 0.250 |  |
| bands | open | forward | 1.850 | 3.000 | 3.000 | 1.900 | 1.850 | 1.850 | 5.500 | 1.900 | 1.800 | 2.300 | 2.150 | 1.800 | 1.800 | 2.200 | 2.200 | 1.800 | 1.800 | 2.200 | 2.200 | 1.800 | 0.050 |  |
| bands | open | reverse | 1.850 | 2.900 | 2.950 | 1.800 | 1.850 | 1.750 | 5.450 | 1.800 | 1.750 | 2.250 | 2.200 | 1.800 | 1.850 | 2.200 | 2.150 | 1.900 | 1.800 | 2.200 | 2.200 | 1.850 | 0.050 |  |
| bands | reserved | forward | 1.750 | 2.950 | 2.950 | 2.050 | 1.800 | 1.750 | 5.450 | 1.750 | 1.800 | 2.200 | 2.150 | 1.800 | 2.000 | 2.200 | 2.150 | 1.800 | 2.000 | 2.200 | 2.200 | 1.800 | 0.300 |  |
| bands | reserved | reverse | 1.800 | 3.000 | 2.900 | 2.000 | 1.800 | 1.800 | 5.450 | 1.800 | 1.900 | 2.400 | 2.300 | 1.800 | 2.100 | 2.100 | 2.200 | 1.900 | 1.800 | 2.200 | 2.200 | 1.800 | 0.200 |  |
| drift | open | forward | 2.250 | 4.000 | 4.100 | 2.300 | 2.200 | 2.200 | 6.300 | 2.200 | 2.200 | 2.700 | 2.700 | 2.200 | 2.200 | 2.700 | 2.700 | 2.250 | 2.250 | 2.750 | 2.750 | 2.200 | 0.050 |  |
| drift | open | reverse | 2.200 | 3.900 | 3.900 | 2.200 | 2.200 | 2.200 | 6.350 | 2.250 | 2.200 | 2.750 | 2.700 | 2.300 | 2.200 | 2.700 | 2.750 | 2.250 | 2.250 | 2.700 | 2.700 | 2.200 | 0.100 |  |
| drift | reserved | forward | 2.150 | 3.950 | 4.000 | 2.250 | 2.200 | 2.200 | 6.350 | 2.200 | 2.200 | 2.800 | 2.750 | 2.150 | 2.300 | 2.750 | 2.700 | 2.200 | 2.300 | 2.700 | 2.700 | 2.250 | 0.100 |  |
| drift | reserved | reverse | 2.200 | 3.950 | 4.000 | 2.300 | 2.300 | 2.350 | 6.450 | 2.200 | 2.300 | 2.850 | 2.800 | 2.400 | 2.300 | 2.700 | 2.700 | 2.250 | 2.200 | 2.800 | 2.800 | 2.200 | 0.100 |  |
| mixedHigh | open | forward | 1.200 | 1.550 | 1.450 | 1.250 | 1.000 | 1.200 | 1.900 | 1.100 | 1.000 | 3.000 | 1.200 | 1.000 | 1.050 | 1.700 | 1.850 | 1.150 | 1.100 | 2.150 | 2.000 | 1.000 | 0.100 |  |
| mixedHigh | open | reverse | 1.150 | 1.500 | 1.400 | 1.150 | 1.000 | 1.100 | 1.850 | 1.000 | 1.050 | 3.000 | 1.200 | 1.100 | 1.100 | 1.900 | 1.900 | 1.100 | 1.200 | 2.200 | 2.000 | 1.150 | 0.050 |  |
| mixedHigh | reserved | forward | 1.050 | 1.450 | 1.400 | 1.200 | 1.050 | 1.100 | 1.800 | 1.100 | 1.100 | 3.000 | 1.200 | 1.050 | 1.100 | 1.800 | 1.900 | 1.050 | 1.000 | 2.200 | 1.950 | 1.100 | 0.150 |  |
| mixedHigh | reserved | reverse | 1.100 | 1.550 | 1.450 | 1.000 | 1.000 | 1.100 | 1.800 | 1.100 | 1.150 | 3.100 | 1.300 | 1.150 | 1.100 | 1.800 | 1.900 | 1.100 | 1.150 | 2.150 | 2.050 | 1.150 | 0.100 |  |
| rotate | open | forward | 1.150 | 1.600 | 1.500 | 1.250 | 1.000 | 1.100 | 1.800 | 1.100 | 1.050 | 3.000 | 1.200 | 1.050 | 1.050 | 1.850 | 1.850 | 1.100 | 1.050 | 2.200 | 1.950 | 1.100 | 0.100 |  |
| rotate | open | reverse | 1.050 | 1.500 | 1.400 | 1.050 | 1.100 | 1.250 | 1.850 | 1.100 | 1.100 | 3.050 | 1.150 | 1.100 | 1.100 | 1.800 | 1.900 | 1.050 | 1.100 | 2.150 | 1.900 | 1.100 | 0.050 |  |
| rotate | reserved | forward | 1.100 | 1.500 | 1.400 | 1.100 | 1.100 | 1.150 | 1.850 | 1.150 | 0.950 | 3.000 | 1.200 | 1.050 | 1.000 | 1.800 | 1.800 | 1.100 | 1.150 | 2.200 | 2.000 | 1.200 | 0.100 |  |
| rotate | reserved | reverse | 1.050 | 1.450 | 1.350 | 1.100 | 1.050 | 1.100 | 1.900 | 1.150 | 1.000 | 3.100 | 1.250 | 1.100 | 1.050 | 1.750 | 1.800 | 1.000 | 1.100 | 2.150 | 2.000 | 1.000 | 0.100 |  |
| gaps | open | forward | 1.250 | 1.600 | 1.500 | 1.200 | 1.000 | 1.100 | 1.800 | 1.100 | 1.100 | 3.750 | 3.400 | 1.100 | 1.050 | 1.850 | 1.950 | 1.050 | 1.050 | 2.300 | 2.100 | 1.050 | 0.100 |  |
| gaps | open | reverse | 1.100 | 1.500 | 1.400 | 1.050 | 1.100 | 1.100 | 1.800 | 1.100 | 1.000 | 3.650 | 3.400 | 1.100 | 1.100 | 1.900 | 1.850 | 1.200 | 1.100 | 2.250 | 2.050 | 1.150 | 0.100 |  |
| gaps | reserved | forward | 1.150 | 1.500 | 1.500 | 1.100 | 1.100 | 1.150 | 1.800 | 1.150 | 1.200 | 3.700 | 3.400 | 1.150 | 1.050 | 1.900 | 2.000 | 1.100 | 1.000 | 2.200 | 2.000 | 1.100 | 0.100 |  |
| gaps | reserved | reverse | 1.100 | 1.600 | 1.400 | 1.150 | 1.100 | 1.150 | 1.800 | 1.100 | 1.050 | 3.700 | 3.350 | 1.100 | 1.150 | 1.900 | 1.900 | 1.100 | 1.200 | 2.300 | 2.000 | 1.100 | 0.100 |  |
| couple | open | forward | 1.000 | 1.600 | 1.500 | 1.050 | 1.050 | 1.150 | 1.900 | 1.100 | 1.100 | 3.700 | 3.400 | 1.100 | 1.100 | 1.750 | 2.000 | 1.050 | 1.100 | 2.300 | 2.050 | 1.100 | 0.050 |  |
| couple | open | reverse | 1.100 | 1.500 | 1.450 | 1.150 | 1.200 | 1.150 | 1.900 | 1.150 | 1.100 | 3.650 | 3.400 | 1.000 | 1.100 | 1.800 | 1.950 | 1.100 | 1.100 | 2.300 | 2.100 | 1.100 | 0.100 |  |
| couple | reserved | forward | 1.100 | 1.550 | 1.450 | 1.150 | 1.050 | 1.200 | 1.850 | 1.100 | 1.100 | 3.650 | 3.400 | 1.150 | 1.050 | 1.800 | 1.900 | 1.100 | 1.100 | 2.350 | 2.050 | 1.100 | 0.050 |  |
| couple | reserved | reverse | 1.100 | 1.500 | 1.400 | 1.050 | 1.250 | 1.200 | 1.900 | 1.100 | 1.100 | 3.700 | 3.450 | 1.100 | 1.100 | 1.850 | 1.900 | 1.050 | 1.100 | 2.300 | 2.000 | 1.100 | 0.150 |  |
| dense | open | forward | 1.300 | 1.550 | 1.400 | 1.300 | 1.250 | 1.450 | 2.000 | 1.300 | 1.300 | 3.500 | 3.500 | 1.400 | 1.300 | 2.200 | 2.100 | 1.400 | 1.350 | 2.700 | 2.400 | 1.300 | 0.100 |  |
| dense | open | reverse | 1.250 | 1.500 | 1.400 | 1.300 | 1.300 | 1.450 | 2.050 | 1.300 | 1.300 | 3.350 | 3.500 | 1.250 | 1.350 | 2.250 | 2.050 | 1.350 | 1.450 | 2.700 | 2.500 | 1.400 | 0.050 |  |
| dense | reserved | forward | 1.250 | 1.600 | 1.450 | 1.350 | 1.200 | 1.450 | 2.100 | 1.300 | 1.300 | 3.400 | 3.450 | 1.200 | 1.250 | 2.200 | 2.100 | 1.300 | 1.350 | 2.650 | 2.500 | 1.450 | 0.100 |  |
| dense | reserved | reverse | 1.300 | 1.550 | 1.400 | 1.350 | 1.300 | 1.400 | 2.100 | 1.250 | 1.300 | 3.550 | 3.500 | 1.350 | 1.350 | 2.100 | 2.250 | 1.350 | 1.300 | 2.650 | 2.500 | 1.300 | 0.050 |  |
| steps | open | forward | 1.150 | 1.600 | 1.500 | 1.200 | 1.250 | 1.100 | 1.950 | 1.150 | 1.150 | 3.650 | 3.450 | 1.150 | 1.450 | 2.200 | 2.250 | 1.350 | 1.100 | 2.300 | 2.100 | 1.200 | 0.100 |  |
| steps | open | reverse | 1.150 | 1.600 | 1.450 | 1.200 | 1.200 | 1.200 | 1.950 | 1.200 | 1.150 | 3.600 | 3.400 | 1.150 | 1.200 | 1.850 | 2.000 | 1.100 | 1.200 | 2.300 | 2.150 | 1.200 | 0.100 |  |
| steps | reserved | forward | 1.100 | 1.600 | 1.500 | 1.200 | 1.100 | 1.250 | 2.000 | 1.200 | 1.150 | 3.650 | 3.300 | 1.200 | 1.150 | 1.800 | 2.050 | 1.150 | 1.150 | 2.300 | 2.050 | 1.150 | 0.100 |  |
| steps | reserved | reverse | 1.200 | 1.600 | 1.450 | 1.150 | 1.200 | 1.200 | 1.950 | 1.200 | 1.200 | 3.650 | 3.400 | 1.150 | 1.200 | 1.800 | 2.000 | 1.200 | 1.200 | 2.300 | 2.100 | 1.200 | 0.050 |  |
| patches | open | forward | 1.250 | 1.550 | 1.400 | 1.100 | 1.150 | 1.150 | 1.900 | 1.200 | 1.100 | 3.700 | 3.200 | 1.200 | 1.200 | 1.950 | 2.000 | 1.250 | 1.150 | 2.500 | 2.150 | 1.200 | 0.150 |  |
| patches | open | reverse | 1.250 | 1.500 | 1.450 | 1.200 | 1.200 | 1.200 | 1.800 | 1.150 | 1.150 | 3.700 | 3.150 | 1.200 | 1.150 | 1.800 | 1.900 | 1.200 | 1.250 | 2.400 | 2.150 | 1.250 | 0.050 |  |
| patches | reserved | forward | 1.200 | 1.600 | 1.500 | 1.250 | 1.200 | 1.200 | 1.900 | 1.300 | 1.100 | 3.650 | 3.200 | 1.200 | 1.200 | 1.800 | 2.000 | 1.200 | 1.250 | 2.300 | 2.100 | 1.200 | 0.100 |  |
| patches | reserved | reverse | 1.100 | 1.600 | 1.450 | 1.250 | 1.200 | 1.200 | 1.800 | 1.200 | 1.200 | 3.750 | 3.250 | 1.200 | 1.250 | 1.850 | 1.900 | 1.200 | 1.250 | 2.400 | 2.200 | 1.150 | 0.150 |  |
| salt | open | forward | 1.300 | 1.700 | 1.500 | 1.300 | 1.350 | 1.400 | 2.100 | 1.300 | 1.250 | 3.500 | 3.550 | 1.300 | 1.200 | 3.100 | 2.350 | 1.250 | 1.300 | 2.600 | 2.350 | 1.300 | 0.050 |  |
| salt | open | reverse | 1.400 | 1.700 | 1.600 | 1.200 | 1.350 | 1.450 | 2.050 | 1.300 | 1.300 | 3.550 | 3.500 | 1.300 | 1.500 | 3.100 | 2.250 | 1.300 | 1.250 | 2.650 | 2.800 | 1.350 | 0.200 |  |
| salt | reserved | forward | 1.300 | 1.700 | 1.550 | 1.250 | 1.300 | 1.450 | 2.050 | 1.200 | 1.300 | 3.650 | 3.450 | 1.200 | 1.400 | 3.150 | 2.300 | 1.250 | 1.250 | 2.550 | 2.350 | 1.300 | 0.150 |  |
| salt | reserved | reverse | 1.300 | 1.700 | 1.700 | 1.300 | 1.300 | 1.400 | 2.100 | 1.300 | 1.250 | 3.600 | 3.500 | 1.300 | 1.250 | 3.100 | 2.300 | 1.300 | 1.250 | 2.600 | 2.400 | 1.350 | 0.100 |  |
| spray | open | forward | 2.300 | 2.300 | 2.250 | 2.150 | 2.400 | 2.050 | 2.800 | 2.300 | 2.300 | 3.300 | 3.300 | 2.350 | 2.150 | 3.400 | 3.500 | 2.000 | 2.450 | 4.150 | 3.900 | 2.400 | 0.150 |  |
| spray | open | reverse | 1.900 | 2.400 | 2.150 | 1.950 | 2.300 | 2.000 | 2.700 | 1.900 | 2.050 | 3.300 | 3.350 | 1.900 | 1.950 | 3.450 | 3.450 | 1.950 | 2.350 | 4.200 | 3.950 | 2.400 | 0.400 |  |
| spray | reserved | forward | 2.300 | 2.300 | 2.200 | 2.350 | 2.350 | 2.000 | 2.850 | 2.400 | 2.300 | 3.300 | 3.400 | 2.400 | 2.450 | 3.400 | 3.400 | 2.350 | 2.100 | 4.100 | 3.950 | 1.900 | 0.200 |  |
| spray | reserved | reverse | 1.900 | 2.450 | 2.200 | 1.950 | 2.200 | 2.050 | 2.900 | 2.300 | 2.200 | 3.450 | 3.350 | 1.950 | 2.000 | 3.400 | 3.500 | 1.900 | 2.300 | 4.200 | 4.000 | 2.250 | 0.250 |  |
| rare | open | forward | 1.200 | 1.600 | 1.450 | 1.050 | 1.100 | 1.200 | 1.950 | 1.200 | 1.050 | 3.650 | 3.400 | 1.100 | 1.100 | 2.100 | 2.000 | 1.100 | 1.100 | 2.300 | 2.100 | 1.150 | 0.150 |  |
| rare | open | reverse | 1.000 | 1.550 | 1.500 | 1.100 | 1.100 | 1.100 | 1.900 | 1.000 | 1.100 | 3.700 | 3.350 | 1.150 | 1.150 | 2.000 | 1.950 | 1.100 | 1.200 | 2.300 | 2.200 | 1.200 | 0.100 |  |
| rare | reserved | forward | 1.150 | 1.600 | 1.450 | 1.250 | 1.100 | 1.200 | 1.850 | 1.100 | 1.200 | 3.650 | 3.400 | 1.100 | 1.150 | 2.100 | 2.000 | 1.150 | 1.050 | 2.300 | 2.000 | 1.100 | 0.100 |  |
| rare | reserved | reverse | 1.100 | 1.500 | 1.400 | 1.150 | 1.100 | 1.200 | 1.900 | 1.100 | 1.150 | 3.700 | 3.400 | 1.150 | 1.150 | 2.050 | 2.050 | 1.100 | 1.100 | 2.350 | 2.100 | 1.200 | 0.100 |  |
| twins | open | forward | 1.300 | 1.600 | 1.500 | 1.200 | 1.150 | 1.300 | 2.000 | 1.300 | 1.200 | 3.650 | 3.600 | 1.200 | 1.200 | 2.500 | 2.400 | 1.400 | 1.100 | 2.450 | 2.200 | 1.200 | 0.200 |  |
| twins | open | reverse | 1.200 | 1.600 | 1.450 | 1.200 | 1.200 | 1.300 | 2.000 | 1.250 | 1.200 | 3.600 | 3.550 | 1.200 | 1.200 | 2.400 | 2.200 | 1.200 | 1.200 | 2.450 | 2.200 | 1.250 | 0.050 |  |
| twins | reserved | forward | 1.350 | 1.800 | 1.700 | 1.250 | 1.150 | 1.200 | 1.950 | 1.200 | 1.200 | 3.600 | 3.600 | 1.200 | 1.150 | 2.350 | 2.200 | 1.300 | 1.200 | 2.500 | 2.200 | 1.200 | 0.150 |  |
| twins | reserved | reverse | 1.200 | 1.500 | 1.400 | 1.200 | 1.250 | 1.300 | 2.000 | 1.200 | 1.200 | 3.600 | 3.550 | 1.200 | 1.200 | 2.400 | 2.250 | 1.200 | 1.200 | 2.500 | 2.200 | 1.200 | 0.050 |  |
| mist | open | forward | 1.500 | 1.850 | 1.800 | 1.550 | 1.500 | 1.650 | 2.300 | 1.500 | 1.600 | 3.400 | 3.400 | 1.550 | 1.600 | 3.500 | 2.700 | 1.750 | 1.550 | 3.250 | 2.750 | 1.500 | 0.150 |  |
| mist | open | reverse | 1.650 | 1.950 | 1.800 | 1.600 | 1.600 | 1.700 | 2.350 | 1.600 | 1.600 | 3.400 | 3.450 | 1.600 | 1.600 | 3.500 | 2.700 | 1.500 | 1.600 | 3.200 | 2.750 | 1.600 | 0.100 |  |
| mist | reserved | forward | 1.550 | 1.900 | 1.850 | 1.650 | 1.500 | 1.700 | 2.300 | 1.550 | 1.500 | 3.400 | 3.400 | 1.550 | 1.550 | 3.500 | 2.650 | 1.550 | 1.550 | 3.200 | 2.850 | 1.550 | 0.100 |  |
| mist | reserved | reverse | 1.550 | 1.900 | 1.900 | 1.600 | 1.550 | 1.700 | 2.300 | 1.600 | 1.500 | 3.400 | 3.500 | 1.600 | 1.600 | 3.350 | 2.600 | 1.500 | 1.600 | 3.150 | 2.900 | 1.550 | 0.100 |  |
| shower | open | forward | 2.850 | 3.250 | 3.100 | 2.850 | 2.750 | 2.650 | 3.900 | 2.950 | 2.850 | 3.200 | 3.350 | 2.950 | 2.800 | 3.300 | 5.050 | 2.650 | 2.900 | 4.250 | 4.100 | 2.800 | 0.200 |  |
| shower | open | reverse | 2.750 | 3.250 | 3.100 | 2.650 | 2.750 | 2.700 | 3.900 | 2.700 | 2.900 | 3.200 | 3.300 | 2.800 | 2.550 | 3.250 | 4.950 | 2.700 | 2.800 | 4.200 | 4.100 | 2.800 | 0.150 |  |
| shower | reserved | forward | 2.600 | 3.300 | 3.100 | 2.700 | 2.800 | 2.600 | 3.900 | 2.800 | 2.800 | 3.250 | 3.250 | 2.900 | 2.950 | 3.300 | 5.050 | 2.900 | 2.750 | 4.200 | 4.100 | 2.800 | 0.100 |  |
| shower | reserved | reverse | 2.800 | 3.200 | 3.100 | 2.900 | 2.900 | 2.700 | 4.200 | 2.850 | 2.800 | 3.150 | 3.150 | 2.600 | 2.800 | 3.300 | 5.000 | 2.850 | 2.850 | 4.250 | 4.100 | 2.650 | 0.200 |  |
| triplets | open | forward | 1.200 | 1.600 | 1.500 | 1.200 | 1.200 | 1.800 | 1.950 | 1.200 | 1.250 | 3.600 | 3.550 | 1.200 | 1.250 | 2.600 | 2.500 | 1.300 | 1.250 | 2.950 | 2.250 | 1.200 | 0.050 |  |
| triplets | open | reverse | 1.200 | 1.700 | 1.550 | 1.200 | 1.200 | 1.800 | 1.950 | 1.200 | 1.200 | 3.600 | 3.550 | 1.200 | 1.250 | 2.450 | 2.300 | 1.200 | 1.250 | 2.950 | 2.250 | 1.250 | 0.050 |  |
| triplets | reserved | forward | 1.300 | 1.650 | 1.500 | 1.200 | 1.250 | 1.800 | 2.050 | 1.200 | 1.250 | 3.600 | 3.600 | 1.250 | 1.250 | 2.350 | 2.350 | 1.200 | 1.250 | 3.050 | 2.200 | 1.300 | 0.100 |  |
| triplets | reserved | reverse | 1.200 | 1.550 | 1.600 | 1.200 | 1.250 | 1.800 | 2.000 | 1.200 | 1.250 | 3.650 | 3.500 | 1.250 | 1.250 | 2.450 | 2.300 | 1.300 | 1.300 | 2.950 | 2.250 | 1.250 | 0.050 |  |
| steady | open | forward | 1.150 | 1.550 | 1.400 | 1.100 | 1.150 | 1.300 | 2.150 | 1.250 | 1.200 | 3.450 | 3.500 | 1.200 | 1.600 | 2.550 | 2.350 | 1.500 | 1.200 | 2.550 | 2.400 | 1.150 | 0.100 |  |
| steady | open | reverse | 1.100 | 1.500 | 1.500 | 1.150 | 1.150 | 1.200 | 2.150 | 1.200 | 1.200 | 3.500 | 3.400 | 1.150 | 1.100 | 2.450 | 2.100 | 1.200 | 1.150 | 2.550 | 2.400 | 1.200 | 0.100 |  |
| steady | reserved | forward | 1.250 | 1.550 | 1.450 | 1.200 | 1.100 | 1.350 | 2.200 | 1.200 | 1.200 | 3.450 | 3.400 | 1.150 | 1.150 | 2.450 | 2.400 | 1.200 | 1.200 | 2.500 | 2.400 | 1.250 | 0.100 |  |
| steady | reserved | reverse | 1.200 | 1.600 | 1.400 | 1.150 | 1.200 | 1.250 | 2.250 | 1.150 | 1.100 | 3.500 | 3.450 | 1.200 | 1.200 | 2.400 | 2.100 | 1.150 | 1.100 | 2.550 | 2.350 | 1.200 | 0.100 |  |
| broken | open | forward | 1.600 | 1.650 | 1.500 | 1.600 | 1.650 | 1.800 | 2.000 | 1.700 | 1.600 | 3.600 | 3.550 | 1.600 | 1.650 | 2.300 | 2.300 | 1.600 | 1.600 | 3.000 | 2.750 | 1.600 | 0.050 |  |
| broken | open | reverse | 1.600 | 1.650 | 1.550 | 1.650 | 1.600 | 1.750 | 2.000 | 1.600 | 1.600 | 3.600 | 3.600 | 1.700 | 1.550 | 2.350 | 2.300 | 1.650 | 1.600 | 3.150 | 2.800 | 1.700 | 0.100 |  |
| broken | reserved | forward | 1.650 | 1.600 | 1.500 | 1.650 | 1.550 | 1.700 | 2.000 | 1.550 | 1.650 | 3.550 | 3.500 | 1.600 | 1.650 | 2.400 | 2.300 | 1.600 | 1.550 | 3.000 | 2.800 | 1.600 | 0.050 |  |
| broken | reserved | reverse | 1.650 | 1.650 | 1.550 | 1.600 | 1.600 | 1.700 | 2.000 | 1.600 | 1.600 | 3.600 | 3.500 | 1.600 | 1.600 | 2.400 | 2.350 | 1.600 | 1.650 | 3.150 | 2.850 | 1.700 | 0.050 |  |
| quartets | open | forward | 1.800 | 1.600 | 1.600 | 1.800 | 1.700 | 1.850 | 2.050 | 1.800 | 1.850 | 3.600 | 3.500 | 1.750 | 1.800 | 2.350 | 2.350 | 1.800 | 1.950 | 2.900 | 2.750 | 1.800 | 0.150 |  |
| quartets | open | reverse | 1.900 | 1.600 | 1.500 | 1.800 | 1.800 | 1.800 | 2.000 | 1.750 | 1.850 | 3.600 | 3.600 | 1.850 | 1.800 | 2.300 | 2.350 | 1.900 | 1.800 | 2.900 | 2.800 | 1.800 | 0.100 |  |
| quartets | reserved | forward | 1.850 | 1.650 | 1.550 | 1.900 | 1.800 | 1.800 | 2.000 | 1.850 | 1.900 | 3.600 | 3.500 | 1.850 | 1.700 | 2.300 | 2.400 | 1.650 | 1.750 | 2.950 | 2.750 | 1.800 | 0.050 |  |
| quartets | reserved | reverse | 1.800 | 1.650 | 1.600 | 1.900 | 1.800 | 1.850 | 2.050 | 1.950 | 1.800 | 3.600 | 3.450 | 1.800 | 1.850 | 2.300 | 2.300 | 1.750 | 1.800 | 2.900 | 2.850 | 1.800 | 0.150 |  |

### i64 on Firefox 162.0

| Input | Layout | Order | Slop | C | Zig | Slop B | Slop | Prior | Rust | Slop B | Slop | C recent | C lanes | Slop B | Slop | C resume | C sparse | Slop B | Slop | C pairs | C triples | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 4.500 | 4.500 | 2.000 | 3.500 | 3.500 | 11.500 | 3.000 | 3.500 | 3.500 | 4.000 | 3.000 | 3.500 | 4.000 | 3.500 | 3.500 | 3.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| valid | open | reverse | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 | 2.000 | 6.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 | yes |
| valid | reserved | forward | 3.500 | 6.500 | 5.500 | 4.000 | 3.000 | 3.000 | 13.000 | 4.000 | 3.500 | 2.000 | 3.500 | 2.500 | 5.000 | 2.500 | 2.500 | 3.500 | 2.500 | 2.500 | 4.000 | 2.500 | 1.500 |  |
| valid | reserved | reverse | 1.500 | 3.000 | 3.000 | 1.500 | 1.000 | 1.000 | 6.500 | 1.500 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| edges | open | forward | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 6.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 1.000 | 1.500 | 3.000 | 2.000 | 1.500 | 1.000 |  |
| edges | open | reverse | 2.000 | 3.500 | 3.000 | 2.000 | 1.500 | 2.000 | 6.500 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 1.500 | 0.500 |  |
| edges | reserved | forward | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 6.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 0.500 |  |
| edges | reserved | reverse | 2.000 | 4.000 | 3.000 | 2.500 | 2.000 | 1.500 | 6.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| scattered | open | forward | 3.000 | 6.500 | 6.500 | 3.000 | 2.500 | 3.000 | 8.500 | 2.000 | 3.000 | 3.500 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.500 | 2.500 | 3.000 | 3.500 | 2.000 | 0.500 |  |
| scattered | open | reverse | 2.500 | 6.000 | 6.500 | 3.000 | 2.000 | 3.000 | 10.000 | 2.000 | 2.500 | 3.000 | 4.000 | 2.000 | 2.500 | 3.500 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 0.500 |  |
| scattered | reserved | forward | 2.000 | 6.000 | 6.500 | 3.000 | 2.000 | 3.000 | 9.000 | 2.500 | 2.000 | 4.000 | 3.000 | 3.000 | 2.500 | 3.000 | 4.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.500 | 1.000 |  |
| scattered | reserved | reverse | 3.000 | 6.500 | 6.500 | 2.000 | 2.000 | 2.500 | 8.500 | 2.500 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 2.000 | 3.000 | 3.500 | 3.500 | 2.500 | 1.000 |  |
| burst | open | forward | 1.500 | 3.500 | 3.000 | 2.000 | 2.000 | 1.500 | 6.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.000 | yes |
| burst | open | reverse | 1.500 | 3.000 | 3.000 | 1.000 | 2.000 | 2.000 | 6.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| burst | reserved | forward | 1.000 | 3.000 | 3.500 | 1.500 | 2.000 | 1.500 | 6.500 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.500 | 1.000 | yes |
| burst | reserved | reverse | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 1.500 | 6.000 | 2.000 | 1.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| invalid | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| invalid | open | reverse | 1.000 | 1.500 | 1.500 | 1.500 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 0.500 | yes |
| invalid | reserved | forward | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 0.000 | yes |
| invalid | reserved | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| pulse | open | forward | 1.500 | 3.000 | 3.000 | 1.000 | 1.500 | 2.000 | 6.000 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 1.500 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 | yes |
| pulse | open | reverse | 1.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 7.000 | 2.000 | 1.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | yes |
| pulse | reserved | forward | 1.500 | 3.500 | 3.000 | 2.000 | 1.500 | 2.000 | 7.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 0.500 |  |
| pulse | reserved | reverse | 1.500 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 6.000 | 1.500 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| sparse | open | forward | 3.000 | 4.500 | 4.000 | 2.500 | 3.000 | 2.000 | 7.500 | 3.000 | 1.500 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 3.000 | 4.000 | 3.000 | 3.000 | 0.500 |  |
| sparse | open | reverse | 2.000 | 4.000 | 4.000 | 2.500 | 2.000 | 2.000 | 7.500 | 2.500 | 2.500 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 2.500 | 3.000 | 3.500 | 2.500 | 0.500 |  |
| sparse | reserved | forward | 2.000 | 4.000 | 4.000 | 2.500 | 3.000 | 2.500 | 7.000 | 2.000 | 2.500 | 3.500 | 3.000 | 2.500 | 2.500 | 3.500 | 3.000 | 2.000 | 3.000 | 3.500 | 3.000 | 2.500 | 1.000 |  |
| sparse | reserved | reverse | 2.000 | 4.000 | 4.000 | 2.000 | 2.500 | 2.500 | 8.000 | 2.000 | 2.500 | 3.500 | 3.000 | 2.000 | 2.500 | 3.000 | 3.500 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| above | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.500 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| above | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 0.500 | 1.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 0.500 | yes |
| above | reserved | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| above | reserved | reverse | 1.000 | 1.500 | 2.000 | 1.500 | 1.000 | 1.000 | 2.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| intervals | open | forward | 2.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.500 | 1.500 | 2.000 | 2.000 | 2.500 | 2.000 | 0.500 |  |
| intervals | open | reverse | 2.000 | 6.000 | 3.000 | 2.000 | 2.000 | 1.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| intervals | reserved | forward | 2.000 | 6.000 | 2.000 | 2.000 | 1.000 | 1.500 | 4.500 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.500 | 1.500 | 0.500 | yes |
| intervals | reserved | reverse | 2.000 | 5.000 | 2.000 | 1.000 | 1.500 | 2.000 | 4.500 | 2.000 | 2.000 | 1.500 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.500 | 2.000 | 1.000 | 1.000 |  |
| short | open | forward | 2.000 | 8.000 | 3.000 | 2.000 | 2.000 | 2.000 | 5.000 | 2.000 | 2.500 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 0.500 |  |
| short | open | reverse | 2.000 | 8.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.500 | 2.000 | 3.000 | 2.000 | 0.500 |  |
| short | reserved | forward | 2.000 | 8.000 | 4.000 | 2.000 | 2.000 | 2.000 | 5.000 | 2.000 | 2.000 | 3.000 | 2.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 0.500 |  |
| short | reserved | reverse | 2.000 | 8.000 | 4.000 | 2.000 | 2.000 | 2.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.500 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 |  |
| irregular | open | forward | 3.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 2.500 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| irregular | open | reverse | 3.500 | 5.000 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 | 4.500 | 3.000 | 0.500 |  |
| irregular | reserved | forward | 3.000 | 6.000 | 3.000 | 2.500 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 0.500 |  |
| irregular | reserved | reverse | 3.000 | 6.000 | 3.500 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 2.500 | 0.500 |  |
| islands | open | forward | 2.000 | 3.000 | 3.000 | 1.500 | 1.500 | 2.000 | 6.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| islands | open | reverse | 2.000 | 3.500 | 3.000 | 2.000 | 1.500 | 2.000 | 7.000 | 2.000 | 1.000 | 2.000 | 1.000 | 2.000 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| islands | reserved | forward | 1.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.500 | 6.500 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 1.500 | 2.500 | 1.500 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | yes |
| islands | reserved | reverse | 1.500 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 6.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 1.500 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | yes |
| switch | open | forward | 1.500 | 5.500 | 3.000 | 1.500 | 1.500 | 1.500 | 4.500 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| switch | open | reverse | 2.000 | 6.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.500 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.500 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| switch | reserved | forward | 1.500 | 6.000 | 2.500 | 2.000 | 2.000 | 1.500 | 4.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.500 | 1.500 | 0.500 |  |
| switch | reserved | reverse | 2.000 | 5.500 | 2.500 | 1.500 | 1.500 | 2.000 | 4.500 | 1.500 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| bands | open | forward | 1.500 | 3.500 | 3.000 | 2.000 | 1.500 | 2.000 | 6.500 | 2.000 | 1.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 0.500 |  |
| bands | open | reverse | 2.000 | 4.000 | 4.000 | 2.000 | 1.500 | 2.000 | 7.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 0.000 |  |
| bands | reserved | forward | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 6.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 1.000 | yes |
| bands | reserved | reverse | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 6.500 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 0.000 |  |
| drift | open | forward | 2.000 | 4.000 | 4.000 | 2.000 | 2.500 | 2.000 | 8.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| drift | open | reverse | 2.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.500 | 8.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| drift | reserved | forward | 2.000 | 4.500 | 4.500 | 3.000 | 3.000 | 2.500 | 7.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.500 | 2.500 | 3.000 | 2.500 | 2.000 | 1.000 |  |
| drift | reserved | reverse | 2.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 7.500 | 2.000 | 2.500 | 3.000 | 3.000 | 1.500 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.500 | 1.000 |  |
| mixedHigh | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.500 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.500 | 2.500 | 1.000 | 0.000 | yes |
| mixedHigh | open | reverse | 1.500 | 2.000 | 1.500 | 1.000 | 1.000 | 1.500 | 2.500 | 1.500 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.500 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 0.500 | yes |
| mixedHigh | reserved | forward | 1.000 | 2.000 | 2.000 | 1.000 | 0.500 | 1.000 | 3.000 | 1.000 | 1.000 | 3.000 | 1.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | yes |
| mixedHigh | reserved | reverse | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 0.500 | 2.000 | 2.000 | 1.000 | 2.000 | 3.000 | 2.000 | 1.000 | 1.000 | yes |
| rotate | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 3.500 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.500 | 3.000 | 2.000 | 1.000 | 0.500 |  |
| rotate | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 2.500 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | yes |
| rotate | reserved | forward | 0.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.500 | 1.000 | 1.000 | 4.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.500 | 2.000 | 1.500 | 1.500 | yes |
| rotate | reserved | reverse | 2.500 | 1.500 | 3.000 | 1.000 | 2.500 | 1.000 | 2.500 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | yes |
| gaps | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.500 | 1.000 | 5.000 | 3.500 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 0.500 | yes |
| gaps | open | reverse | 1.000 | 1.500 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| gaps | reserved | forward | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 0.500 | yes |
| gaps | reserved | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 3.500 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.500 | 1.000 | 1.000 | 1.000 | yes |
| couple | open | forward | 1.000 | 2.500 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.500 | 4.000 | 4.000 | 2.000 | 1.000 | 2.000 | 2.000 | 0.500 | 1.000 | 2.000 | 2.000 | 1.000 | 0.500 | yes |
| couple | open | reverse | 1.000 | 2.000 | 2.000 | 1.500 | 0.500 | 1.000 | 2.000 | 1.500 | 1.000 | 4.000 | 3.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | yes |
| couple | reserved | forward | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.500 | 1.500 | 1.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.500 | 2.000 | 1.500 | 0.500 | yes |
| couple | reserved | reverse | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.500 | 3.500 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.500 | 2.000 | 1.000 | 0.500 | yes |
| dense | open | forward | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.500 | 3.500 | 4.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.500 | 2.000 | 1.000 | 1.000 |  |
| dense | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 3.500 | 1.500 | 1.000 | 2.000 | 1.500 | 2.000 | 1.500 | 3.000 | 3.000 | 2.000 | 1.000 | yes |
| dense | reserved | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 3.500 | 4.500 | 1.500 | 1.500 | 2.500 | 2.000 | 1.000 | 1.000 | 3.000 | 2.000 | 1.000 | 0.500 | yes |
| dense | reserved | reverse | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 3.000 | 1.500 | 1.000 | 4.500 | 4.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 2.500 | 2.500 | 2.000 | 0.500 | yes |
| steps | open | forward | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | 0.500 | 3.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.500 | 2.000 | 0.500 | yes |
| steps | open | reverse | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.000 | 4.000 | 2.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 2.000 | 2.500 | 1.500 | 1.000 | yes |
| steps | reserved | forward | 1.000 | 3.000 | 2.000 | 1.000 | 1.500 | 1.000 | 2.500 | 1.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| steps | reserved | reverse | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.500 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | yes |
| patches | open | forward | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 0.500 | 2.500 | 1.500 | 1.000 | 4.000 | 3.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 0.500 | yes |
| patches | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 4.000 | 3.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| patches | reserved | forward | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 1.500 | 1.000 | 4.000 | 4.000 | 1.000 | 1.500 | 2.500 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | yes |
| patches | reserved | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.000 | 2.500 | 1.500 | 1.000 | 4.000 | 4.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 2.500 | 2.500 | 1.000 | 0.500 |  |
| salt | open | forward | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 1.000 | 3.000 | 0.000 | 1.500 | 4.000 | 4.000 | 1.500 | 1.000 | 3.500 | 2.500 | 1.000 | 1.500 | 2.500 | 3.000 | 2.000 | 2.000 | yes |
| salt | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 2.500 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.500 | 3.000 | 2.000 | 1.000 | 1.000 | 3.000 | 3.000 | 1.000 | 1.000 | yes |
| salt | reserved | forward | 2.000 | 2.500 | 2.000 | 1.000 | 1.000 | 1.500 | 3.000 | 2.000 | 1.500 | 4.000 | 4.000 | 1.000 | 1.000 | 3.500 | 2.000 | 2.000 | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | yes |
| salt | reserved | reverse | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 1.500 | 3.000 | 2.000 | 1.500 | 4.000 | 3.000 | 1.000 | 1.000 | 3.000 | 2.000 | 1.500 | 1.000 | 2.500 | 2.000 | 1.000 | 0.500 | yes |
| spray | open | forward | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 4.500 | 4.500 | 2.000 | 0.000 |  |
| spray | open | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.500 | 4.000 | 4.000 | 1.500 | 0.000 |  |
| spray | reserved | forward | 2.000 | 2.500 | 2.500 | 2.000 | 1.500 | 1.500 | 3.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 4.000 | 3.500 | 2.000 | 2.000 | 4.000 | 4.500 | 2.000 | 0.500 |  |
| spray | reserved | reverse | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 4.500 | 4.000 | 2.000 | 1.500 | 4.000 | 4.000 | 2.000 | 2.000 | 4.500 | 4.500 | 2.000 | 0.500 |  |
| rare | open | forward | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.500 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 0.500 | yes |
| rare | open | reverse | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.500 | 4.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.500 | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | yes |
| rare | reserved | forward | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 1.000 | 3.000 | 1.000 | 1.000 | 4.500 | 4.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.500 | 2.500 | 2.000 | 1.000 | yes |
| rare | reserved | reverse | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.500 | 1.500 | 1.000 | 4.500 | 3.500 | 1.500 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 0.500 | yes |
| twins | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 2.000 | 1.500 | 1.500 | 4.000 | 4.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.000 | 0.500 |  |
| twins | open | reverse | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 1.000 | 3.000 | 1.000 | 2.000 | 4.000 | 3.500 | 1.000 | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | 3.000 | 2.500 | 2.000 | 1.000 |  |
| twins | reserved | forward | 1.500 | 1.500 | 1.500 | 1.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 4.000 | 4.000 | 2.000 | 1.000 | 2.500 | 2.500 | 1.500 | 2.000 | 2.000 | 2.500 | 1.000 | 1.000 | yes |
| twins | reserved | reverse | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 1.000 | 2.500 | 1.000 | 1.500 | 4.000 | 4.000 | 1.000 | 2.000 | 2.500 | 1.500 | 1.500 | 1.500 | 2.000 | 2.500 | 1.500 | 1.000 | yes |
| mist | open | forward | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 3.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.500 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| mist | open | reverse | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 1.500 | 3.500 | 4.500 | 1.500 | 2.000 | 4.500 | 2.500 | 1.500 | 2.000 | 3.500 | 3.000 | 2.000 | 0.500 |  |
| mist | reserved | forward | 2.000 | 3.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.500 | 1.000 | 1.500 | 4.000 | 4.000 | 2.000 | 1.500 | 4.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.500 | 0.500 |  |
| mist | reserved | reverse | 2.000 | 2.500 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.500 | 2.000 | 3.000 | 2.500 | 1.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| shower | open | forward | 3.000 | 4.000 | 3.500 | 2.500 | 3.000 | 3.000 | 4.500 | 3.000 | 2.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 5.500 | 2.000 | 2.500 | 4.000 | 4.500 | 3.000 | 1.000 |  |
| shower | open | reverse | 3.000 | 3.500 | 4.000 | 2.500 | 2.500 | 2.500 | 4.500 | 2.500 | 3.000 | 3.000 | 4.000 | 3.000 | 2.000 | 3.500 | 5.500 | 2.500 | 3.000 | 5.000 | 4.000 | 2.000 | 1.000 |  |
| shower | reserved | forward | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 2.500 | 3.000 | 4.000 | 3.000 | 2.500 | 3.000 | 5.000 | 3.000 | 2.500 | 4.500 | 4.000 | 3.000 | 0.500 |  |
| shower | reserved | reverse | 3.000 | 4.000 | 3.500 | 2.500 | 3.000 | 3.000 | 5.000 | 2.500 | 2.500 | 3.000 | 3.500 | 2.000 | 3.000 | 3.000 | 5.000 | 2.500 | 2.000 | 4.000 | 4.000 | 2.000 | 0.500 |  |
| triplets | open | forward | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 2.500 | 2.000 | 2.000 | 1.000 | 4.000 | 4.000 | 1.000 | 1.500 | 3.000 | 2.000 | 1.000 | 1.500 | 3.000 | 2.500 | 2.000 | 0.500 | yes |
| triplets | open | reverse | 2.000 | 2.000 | 2.000 | 0.500 | 1.000 | 2.500 | 2.000 | 1.500 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.000 | 3.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | yes |
| triplets | reserved | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.500 | 3.000 | 1.000 | 1.500 | 3.000 | 2.000 | 1.000 | 0.500 | yes |
| triplets | reserved | reverse | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 3.000 | 1.000 | 2.000 | 4.000 | 4.500 | 1.000 | 1.500 | 3.000 | 3.000 | 1.000 | 1.000 | 3.000 | 2.000 | 1.000 | 1.000 | yes |
| steady | open | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.000 | 2.000 | 1.000 | 1.000 | 3.000 | 3.000 | 1.000 | 0.500 | yes |
| steady | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.000 | 2.000 | 1.500 | 1.000 | 4.000 | 4.000 | 2.000 | 1.000 | 3.000 | 2.000 | 1.000 | 1.000 | 2.500 | 3.000 | 1.000 | 1.000 | yes |
| steady | reserved | forward | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 4.000 | 4.000 | 1.500 | 1.500 | 3.000 | 2.000 | 1.000 | 1.500 | 3.000 | 3.000 | 1.000 | 0.500 | yes |
| steady | reserved | reverse | 1.500 | 2.000 | 2.000 | 1.500 | 1.500 | 1.000 | 2.000 | 1.000 | 1.500 | 4.000 | 4.000 | 1.500 | 1.000 | 2.500 | 2.000 | 1.000 | 2.000 | 2.000 | 2.500 | 1.500 | 0.500 | yes |
| broken | open | forward | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 | 4.000 | 4.000 | 2.000 | 1.500 | 3.000 | 2.500 | 1.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 | yes |
| broken | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.500 | 2.000 | 2.000 | 4.500 | 4.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 0.500 | yes |
| broken | reserved | forward | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 3.000 | 1.500 | 1.500 | 4.000 | 3.500 | 2.000 | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.500 | 1.000 | 1.000 |  |
| broken | reserved | reverse | 2.000 | 2.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.500 | 1.500 | 2.000 | 4.500 | 4.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.000 | 2.500 | 3.500 | 3.000 | 1.500 | 1.000 |  |
| quartets | open | forward | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 1.500 | 1.500 | 4.000 | 4.500 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| quartets | open | reverse | 3.000 | 4.000 | 4.000 | 2.000 | 2.500 | 3.000 | 4.000 | 2.500 | 3.000 | 6.000 | 5.500 | 2.500 | 3.500 | 4.000 | 3.000 | 3.500 | 3.500 | 4.000 | 3.500 | 3.000 | 1.000 |  |
| quartets | reserved | forward | 2.000 | 2.000 | 2.000 | 2.500 | 1.000 | 2.000 | 3.000 | 1.500 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.000 | 2.000 | 1.500 | 2.000 | 2.500 | 3.500 | 1.000 | 1.000 |  |
| quartets | reserved | reverse | 2.000 | 4.000 | 4.000 | 3.000 | 1.500 | 3.500 | 5.000 | 3.000 | 2.000 | 8.000 | 7.500 | 2.500 | 3.000 | 4.000 | 4.500 | 3.000 | 4.000 | 5.000 | 4.500 | 4.500 | 1.500 |  |

### i64 on WebKit 27.2

| Input | Layout | Order | Slop | C | Zig | Slop B | Slop | Prior | Rust | Slop B | Slop | C recent | C lanes | Slop B | Slop | C resume | C sparse | Slop B | Slop | C pairs | C triples | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 5.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 1.000 |  |
| valid | open | reverse | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 5.000 | 2.500 | 2.500 | 1.000 | 1.500 | 3.000 | 2.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| valid | reserved | forward | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 2.500 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| valid | reserved | reverse | 2.500 | 4.500 | 4.500 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 0.500 |  |
| edges | open | forward | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 2.500 | 5.000 | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| edges | open | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 5.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.500 | 2.000 | 1.500 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| edges | reserved | forward | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 0.000 |  |
| edges | reserved | reverse | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.500 | 8.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.500 | 3.500 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| scattered | open | forward | 3.000 | 6.000 | 6.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| scattered | open | reverse | 3.000 | 6.000 | 6.000 | 3.000 | 3.500 | 3.000 | 8.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| scattered | reserved | forward | 4.000 | 8.000 | 7.500 | 4.000 | 4.000 | 4.000 | 11.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 5.000 | 4.000 | 4.000 | 5.000 | 4.500 | 4.000 | 0.000 |  |
| scattered | reserved | reverse | 4.000 | 7.500 | 7.500 | 4.000 | 4.000 | 4.000 | 11.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| burst | open | forward | 2.500 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 5.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| burst | open | reverse | 2.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 5.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.500 | 2.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| burst | reserved | forward | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| invalid | open | forward | 2.000 | 2.000 | 2.500 | 1.500 | 2.000 | 2.000 | 3.000 | 1.500 | 1.500 | 1.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 |  |
| invalid | open | reverse | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.500 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.500 | 0.500 |  |
| invalid | reserved | forward | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.500 | 3.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 1.500 | 2.000 | 1.500 | 1.500 | 0.500 |  |
| invalid | reserved | reverse | 1.500 | 2.000 | 2.500 | 1.500 | 1.500 | 2.000 | 3.000 | 1.000 | 2.000 | 1.500 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 |  |
| pulse | open | forward | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| pulse | open | reverse | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 5.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| pulse | reserved | forward | 3.000 | 5.000 | 5.000 | 3.000 | 3.500 | 3.000 | 8.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 0.500 |  |
| pulse | reserved | reverse | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| sparse | open | forward | 3.500 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 6.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| sparse | open | reverse | 3.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 5.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| sparse | reserved | forward | 4.000 | 5.500 | 5.500 | 4.000 | 4.000 | 4.000 | 9.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 4.500 | 4.000 | 0.000 |  |
| sparse | reserved | reverse | 4.000 | 5.500 | 6.000 | 4.000 | 4.000 | 4.000 | 8.500 | 4.500 | 4.500 | 5.000 | 4.500 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 0.500 |  |
| above | open | forward | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.500 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 0.500 |  |
| above | open | reverse | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 1.500 | 3.000 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 |  |
| above | reserved | forward | 2.000 | 2.500 | 2.000 | 2.000 | 1.500 | 1.500 | 3.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 1.500 | 1.500 | 1.000 |  |
| above | reserved | reverse | 1.500 | 2.500 | 2.000 | 1.500 | 1.500 | 1.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 |  |
| intervals | open | forward | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| intervals | open | reverse | 2.500 | 2.500 | 4.000 | 2.500 | 2.000 | 3.000 | 3.500 | 3.000 | 2.500 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| intervals | reserved | forward | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| intervals | reserved | reverse | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 0.500 |  |
| short | open | forward | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 0.000 |  |
| short | open | reverse | 3.000 | 2.000 | 2.500 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.500 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.500 | 0.500 |  |
| short | reserved | forward | 3.500 | 4.500 | 3.500 | 4.000 | 4.000 | 4.000 | 5.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| short | reserved | reverse | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 1.000 |  |
| irregular | open | forward | 4.000 | 3.000 | 3.500 | 4.000 | 3.500 | 3.500 | 4.500 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 | 1.000 |  |
| irregular | open | reverse | 3.500 | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| irregular | reserved | forward | 4.000 | 4.500 | 5.000 | 4.000 | 4.000 | 4.000 | 6.500 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 0.000 |  |
| irregular | reserved | reverse | 4.000 | 5.000 | 4.000 | 4.500 | 4.000 | 4.000 | 6.500 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 4.500 | 4.500 | 4.000 | 5.000 | 4.500 | 4.000 | 0.500 |  |
| islands | open | forward | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| islands | open | reverse | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 5.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.500 | 2.000 | 1.500 | 2.000 | 3.000 | 1.000 |  |
| islands | reserved | forward | 3.000 | 5.000 | 5.000 | 3.000 | 3.500 | 3.000 | 8.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 0.500 |  |
| islands | reserved | reverse | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 8.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| switch | open | forward | 3.000 | 2.000 | 3.000 | 2.500 | 3.000 | 3.000 | 4.000 | 2.500 | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| switch | open | reverse | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 4.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.500 | 2.500 | 0.500 |  |
| switch | reserved | forward | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 5.500 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 0.000 |  |
| switch | reserved | reverse | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 | 5.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| bands | open | forward | 2.500 | 3.500 | 4.000 | 2.000 | 2.500 | 3.000 | 6.000 | 2.500 | 2.000 | 2.500 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| bands | open | reverse | 2.500 | 4.000 | 4.000 | 3.000 | 2.000 | 2.500 | 6.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| bands | reserved | forward | 3.000 | 5.000 | 6.000 | 3.500 | 3.000 | 3.000 | 8.500 | 3.000 | 3.000 | 4.500 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 1.000 |  |
| bands | reserved | reverse | 3.000 | 5.500 | 5.500 | 3.500 | 3.000 | 3.000 | 8.000 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.500 | 4.000 | 1.000 |  |
| drift | open | forward | 3.000 | 4.000 | 5.000 | 3.000 | 3.000 | 3.000 | 7.000 | 3.000 | 3.000 | 2.500 | 2.500 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 0.000 |  |
| drift | open | reverse | 3.000 | 4.000 | 5.000 | 3.000 | 3.000 | 3.000 | 6.500 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| drift | reserved | forward | 4.000 | 6.000 | 6.000 | 4.000 | 4.000 | 4.000 | 9.000 | 4.000 | 3.500 | 4.000 | 4.500 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 0.500 |  |
| drift | reserved | reverse | 3.500 | 6.000 | 6.000 | 4.000 | 3.500 | 4.000 | 10.000 | 4.000 | 3.500 | 4.500 | 4.500 | 4.000 | 3.500 | 4.500 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 0.500 |  |
| mixedHigh | open | forward | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.500 | 2.000 | 1.500 | 1.000 |  |
| mixedHigh | open | reverse | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| mixedHigh | reserved | forward | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.500 | 2.000 | 1.000 | 4.500 | 1.500 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| mixedHigh | reserved | reverse | 1.500 | 3.000 | 2.500 | 1.000 | 2.000 | 1.000 | 3.000 | 1.000 | 1.500 | 5.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.500 | 1.000 | 2.000 | 2.500 | 2.000 | 1.000 | 1.000 |  |
| rotate | open | forward | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 3.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| rotate | open | reverse | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.500 | 1.000 | 1.000 | 3.000 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| rotate | reserved | forward | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 3.000 | 1.000 | 1.000 | 5.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 2.000 | 3.000 | 2.000 | 1.000 | 1.000 |  |
| rotate | reserved | reverse | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 3.000 | 2.000 | 1.500 | 5.000 | 1.500 | 1.500 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.500 | 2.000 | 1.500 | 1.000 |  |
| gaps | open | forward | 1.000 | 2.000 | 2.000 | 1.500 | 1.500 | 1.000 | 3.000 | 1.000 | 1.500 | 4.000 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| gaps | open | reverse | 1.500 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 3.000 | 2.000 | 1.000 | 4.000 | 3.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| gaps | reserved | forward | 1.000 | 3.000 | 2.000 | 2.000 | 1.000 | 1.500 | 3.000 | 1.000 | 1.000 | 4.500 | 4.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 3.000 | 2.000 | 1.000 | 1.000 |  |
| gaps | reserved | reverse | 2.000 | 2.500 | 2.000 | 1.500 | 2.000 | 1.500 | 3.000 | 1.000 | 1.000 | 5.000 | 4.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 3.000 | 2.000 | 1.500 | 1.000 |  |
| couple | open | forward | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 | 1.500 | 4.000 | 3.500 | 1.500 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| couple | open | reverse | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.500 | 2.000 | 1.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| couple | reserved | forward | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 1.000 | 3.000 | 1.000 | 1.500 | 5.000 | 4.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| couple | reserved | reverse | 1.500 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 4.500 | 4.500 | 2.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.500 | 2.500 | 2.000 | 1.500 | 1.000 |  |
| dense | open | forward | 1.000 | 2.000 | 3.000 | 2.000 | 1.000 | 1.500 | 3.000 | 1.000 | 2.000 | 3.500 | 3.500 | 1.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| dense | open | reverse | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 2.000 | 3.000 | 4.000 | 1.000 | 1.500 | 3.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| dense | reserved | forward | 1.500 | 3.000 | 3.000 | 1.000 | 1.000 | 2.000 | 3.000 | 2.000 | 2.000 | 5.000 | 4.500 | 2.000 | 1.500 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.500 | 1.000 |  |
| dense | reserved | reverse | 2.000 | 2.500 | 3.000 | 1.500 | 2.000 | 2.000 | 3.000 | 1.500 | 1.500 | 4.500 | 5.000 | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.500 | 1.500 | 0.500 |  |
| steps | open | forward | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 | 1.500 | 1.500 | 4.000 | 3.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| steps | open | reverse | 2.000 | 2.000 | 2.500 | 1.000 | 2.000 | 1.500 | 3.000 | 1.500 | 2.000 | 3.500 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| steps | reserved | forward | 2.000 | 2.000 | 2.500 | 2.000 | 1.500 | 1.000 | 3.000 | 2.000 | 1.500 | 5.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 3.000 | 3.000 | 1.000 | 1.000 |  |
| steps | reserved | reverse | 2.000 | 2.000 | 2.500 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 1.500 | 4.500 | 4.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 0.500 |  |
| patches | open | forward | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.500 | 2.500 | 1.000 | 2.000 | 3.000 | 3.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| patches | open | reverse | 1.500 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.500 | 1.500 | 1.500 | 4.000 | 3.500 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| patches | reserved | forward | 2.000 | 2.000 | 2.500 | 1.500 | 2.000 | 1.500 | 3.000 | 1.500 | 2.000 | 5.000 | 4.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 1.500 | 1.000 |  |
| patches | reserved | reverse | 1.000 | 3.000 | 2.000 | 1.000 | 2.000 | 1.000 | 3.000 | 2.000 | 1.500 | 5.000 | 4.000 | 2.000 | 2.000 | 3.000 | 2.500 | 1.000 | 2.000 | 2.500 | 2.000 | 2.000 | 1.000 |  |
| salt | open | forward | 2.000 | 2.000 | 2.500 | 1.500 | 2.000 | 1.500 | 2.500 | 2.000 | 2.000 | 3.000 | 4.000 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.500 | 0.500 |  |
| salt | open | reverse | 1.500 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.500 | 3.500 | 3.500 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.500 | 2.000 | 0.500 |  |
| salt | reserved | forward | 1.500 | 2.500 | 3.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 5.000 | 5.000 | 1.500 | 2.000 | 4.000 | 3.000 | 1.500 | 2.000 | 3.000 | 3.000 | 1.500 | 0.500 |  |
| salt | reserved | reverse | 2.000 | 3.000 | 2.500 | 2.000 | 1.500 | 1.500 | 3.000 | 2.000 | 2.000 | 5.000 | 4.500 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.500 | 0.500 |  |
| spray | open | forward | 2.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.500 | 4.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 2.500 | 2.500 | 4.000 | 4.000 | 2.500 | 1.000 |  |
| spray | open | reverse | 2.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 4.000 | 3.500 | 3.000 | 2.500 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 2.000 | 1.000 |  |
| spray | reserved | forward | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.500 | 4.000 | 3.000 | 3.000 | 5.000 | 4.500 | 2.500 | 3.000 | 5.000 | 4.000 | 3.000 | 3.000 | 5.000 | 4.500 | 3.000 | 1.000 |  |
| spray | reserved | reverse | 3.000 | 4.000 | 3.000 | 2.500 | 3.000 | 2.000 | 4.000 | 3.000 | 2.500 | 5.000 | 5.000 | 2.500 | 3.000 | 5.000 | 4.000 | 3.000 | 3.000 | 4.500 | 4.500 | 3.000 | 0.500 |  |
| rare | open | forward | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 2.000 | 4.000 | 3.500 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| rare | open | reverse | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 3.000 | 2.000 | 2.000 | 4.000 | 3.500 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| rare | reserved | forward | 1.000 | 3.000 | 2.500 | 1.000 | 2.000 | 1.000 | 3.000 | 2.000 | 1.500 | 4.500 | 4.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| rare | reserved | reverse | 1.000 | 2.500 | 3.000 | 1.500 | 1.000 | 1.500 | 3.000 | 1.000 | 1.000 | 4.000 | 4.500 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.500 | 3.000 | 1.000 | 0.500 |  |
| twins | open | forward | 2.000 | 2.000 | 2.500 | 2.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.500 | 3.000 | 4.000 | 2.000 | 1.500 | 2.500 | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 1.500 | 0.500 |  |
| twins | open | reverse | 1.500 | 2.000 | 2.000 | 1.000 | 2.000 | 1.000 | 2.500 | 2.000 | 1.500 | 4.000 | 3.500 | 2.000 | 1.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.500 | 2.000 | 1.000 | 1.000 |  |
| twins | reserved | forward | 1.500 | 2.000 | 3.000 | 1.500 | 1.500 | 1.500 | 3.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.500 | 1.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| twins | reserved | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 1.000 | 3.000 | 1.000 | 2.000 | 5.000 | 4.500 | 2.000 | 2.000 | 3.000 | 3.000 | 1.500 | 1.500 | 3.000 | 2.500 | 1.500 | 1.000 |  |
| mist | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| mist | open | reverse | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 4.000 | 3.500 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| mist | reserved | forward | 2.500 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 5.000 | 4.500 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| mist | reserved | reverse | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 5.000 | 5.000 | 2.500 | 2.000 | 4.500 | 3.000 | 2.000 | 2.000 | 3.500 | 3.500 | 3.000 | 1.000 |  |
| shower | open | forward | 3.500 | 3.500 | 4.000 | 3.000 | 3.500 | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 5.000 | 3.500 | 3.000 | 4.000 | 4.500 | 3.000 | 0.500 |  |
| shower | open | reverse | 3.000 | 3.500 | 4.000 | 3.000 | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| shower | reserved | forward | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 3.500 | 3.500 | 5.000 | 5.000 | 3.500 | 3.000 | 5.000 | 6.000 | 4.000 | 3.000 | 5.000 | 5.000 | 3.500 | 1.000 |  |
| shower | reserved | reverse | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 5.500 | 4.000 | 4.000 | 5.000 | 4.500 | 3.500 | 3.500 | 5.000 | 6.000 | 4.000 | 4.000 | 5.000 | 5.000 | 3.500 | 1.000 |  |
| triplets | open | forward | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.500 | 1.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.500 | 2.500 | 2.000 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 1.000 |  |
| triplets | open | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 1.500 | 2.000 | 3.000 | 1.500 | 2.000 | 4.000 | 3.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.500 | 2.000 | 2.500 | 1.000 | 0.500 |  |
| triplets | reserved | forward | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 5.000 | 4.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.500 | 4.000 | 2.000 | 2.000 | 0.500 |  |
| triplets | reserved | reverse | 1.500 | 2.500 | 2.500 | 1.500 | 1.000 | 2.000 | 3.000 | 1.500 | 2.000 | 5.000 | 5.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.500 | 2.000 | 4.000 | 2.000 | 2.000 | 0.500 |  |
| steady | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 | 2.000 | 1.500 | 4.000 | 3.500 | 1.500 | 2.000 | 3.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.500 | 2.000 | 1.000 |  |
| steady | open | reverse | 1.000 | 2.000 | 2.500 | 1.000 | 1.500 | 1.500 | 3.000 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.500 | 2.000 | 0.500 |  |
| steady | reserved | forward | 1.500 | 3.000 | 3.000 | 2.000 | 1.500 | 1.500 | 3.500 | 2.000 | 2.000 | 5.000 | 5.000 | 1.500 | 1.500 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.500 | 0.500 |  |
| steady | reserved | reverse | 1.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 3.000 | 1.000 | 2.000 | 5.000 | 4.500 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.500 | 2.000 | 1.000 |  |
| broken | open | forward | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| broken | open | reverse | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 4.000 | 3.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| broken | reserved | forward | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 5.000 | 5.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.500 | 2.000 | 0.000 |  |
| broken | reserved | reverse | 2.500 | 2.500 | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.500 | 5.000 | 5.000 | 2.500 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 4.000 | 3.500 | 2.000 | 0.000 |  |
| quartets | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 0.500 |  |
| quartets | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.500 | 3.500 | 3.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| quartets | reserved | forward | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 5.000 | 4.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| quartets | reserved | reverse | 2.500 | 2.500 | 3.000 | 2.500 | 2.500 | 2.000 | 3.000 | 2.000 | 2.000 | 5.000 | 4.500 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 3.500 | 2.000 | 0.500 |  |
