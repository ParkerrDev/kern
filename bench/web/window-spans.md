# Rolling sums after a burst of errors

Metal Lang with `--opt` spent 7.7% to 13.7% less time than [1500da4](transitions.md) in Node on Islands, where a short burst of errors gives way to clean readings. On Switch, where the burst gives way to alternating runs of rejected and valid readings, it spent 5.0% to 13.4% less time. Those ranges cover both word widths and all four schedules. The default SDK loop is unchanged.

Across 15 patterns, two word widths and four engines, Metal Lang led the fastest of twelve peers 31 times and tied seven times. **82 comparisons were uncertain.** No loss cleared the control gap in all four schedules. All 31 leads came from Node and Chromium. Against 1500da4 itself, Metal Lang led ten times, tied 19 times and had 91 uncertain comparisons.

On Irregular, Metal Lang took 2.7% to 12.0% less time than 1500da4 in i64 Node. Metal Lang beat Zig in three schedules, then took 3.218 ms against Zig’s 3.151 ms. The last gap was smaller than the 0.249 ms difference between two copies of Metal Lang. On Short in i64 WebKit, Metal Lang took 4 ms in every schedule while the fastest peer took 2 to 3 ms. In two schedules the 1 ms deficit equaled the largest control gap, leaving the comparison uncertain.

On Drift, the input held out of tuning, Metal Lang took 0.2% to 4.0% longer than 1500da4 in all eight Node schedules across the two widths. Neither slowdown consistently exceeded the gaps between identical modules. Metal Lang still beat the fastest peer on Drift at both widths in Node and Chromium.

## When to test a group again

The [rolling sum](../../docs/web/rolling.kn) keeps the last 64 accepted readings. It accepts values from 0 to 65,535. An invalid reading returns −1 and leaves the window unchanged. Metal Lang can often classify four consecutive readings with two operations. If their bitwise OR fits, all four are valid. If their AND exceeds 65,535, all four are invalid. An inconclusive test requires individual checks. Retrying the group test too often costs time on scattered errors. Waiting too long costs time when a short burst ends.

The [previous compiler](transitions.md), called Prior below, retried after four individual checks. A second consecutive inconclusive test led to individual checks through the next multiple of 16 rows. A third led to the next multiple of 1,024. On Irregular, i64 Node trailed Zig in all four schedules of the previous study, though the comparison was uncertain.

The [new compiler](../../src/wasm_batch.s) usually retries sooner. On the third miss, it checks readings individually until the next multiple of 256 rows. For 2,048 rows after that boundary the loop treats a pair of consecutive misses as evidence of another noisy stretch. If the second group starts strictly before the deadline, Metal Lang continues to the next multiple of 2,048. Each extension starts a new deadline. A fully accepted or rejected group breaks a sequence of misses without changing the deadline.

For example, misses at rows 0, 4 and 16 bring the next group test to row 256. A pair at 2,296 and 2,300 sends the loop to 4,096. A pair at 2,300 and 2,304 instead sends it to 2,320 because the second group starts at the deadline. The loop clamps every span to the end of the complete groups. The original method processes any remaining one to three readings.

The [instrumented loops](#which-paths-ran) show the tradeoff. On Islands the count of individual checks fell from 524,288 to 131,072. On Switch it fell from 557,684 to 392,820. On Drift it rose from 1,220,784 to 1,430,284. On Irregular the count rose from 757,768 to 1,884,448. That left fewer groups for the OR and AND tests. Short and Intervals kept their previous counts.

The running cursor uses a byte offset. Its old slot number is unnecessary until the loop exits, so Metal Lang reuses that 64-bit local. The upper half records the next byte position plus one or two, according to the number of misses. The lower half holds the deadline in bytes. Group starts are at least 16 bytes apart. Advancing past a mark therefore breaks the sequence with no extra writes on the two paths for uniform groups. Metal Lang resets both fields on entry and restores the final slot number before the tail.

The [Lean model](../../proofs/WasmChunks.lean) checks the packed fields, tag comparisons, deadline arithmetic and bounds. [Node tests](../../tests/wasm.mjs) exercise both word widths and both buffer layouts, including calls starting with a nonzero cursor. [Browser tests](../../tests/wasm_browser.py) compare the batch with scalar calls in a separate instance. The compiler still requires the same guarded window and checks the same buffer bounds.

## What the probes ruled out

These examples use the first i32 Node schedule of each experiment. They explain the choices behind the full runs. None of the exploratory timings count toward the results.

* [First](window_span_probes.py) switched to a 1,024-row boundary immediately. Sparse fell from 2.878 ms to 2.678 ms, but Intervals rose from 1.655 ms to 3.085 ms. Twice waited for a second miss. Nearby let the third miss arrive up to 32 rows late. Stretch used an 8,192-row boundary after three misses.
* [Sink and Delta](window_span_variants.py) sent stores for rejected readings to unused private bytes. Scattered took 3.459 and 3.492 ms against 2.769 ms for Prior. Loose postponed masking the cursor. Result used a bitwise OR to produce −1.
* [Rearm and Hold](window_span_retry.py) let another miss near a long span trigger the next one immediately. Adaptive and Recent kept a separate deadline. On Switch, Stretch took 2.828 ms against 1.724 ms for Prior. Recent used 256 rows initially and 4,096 for a repeat within 1,024 rows. It took 1.648 ms.
* [Grace](window_span_recovery.py) shortened the interval for an immediate retry to eight rows. Window extended the time allowed for a third miss. Pace and Gap used an 8,192-row boundary for repeated misses. Pace took 2.666 ms on Islands against 1.746 ms for Prior.
* [Packed](window_span_packed.py) stored both positions in the old cursor local. Bridge, Later and Capped varied the span lengths. On Switch, Bridge took 1.737 ms against 1.736 ms for Recent. That near match left open how much time Bridge might spend checking clean readings after longer bursts.
* [Bands](window_span_bands.py) exposed that cost. Bridge took 2.497 ms against 1.708 ms for Prior. Quick, Return, Repeat and Extend lowered the threshold to two misses after a recent burst. Repeat used a 2,048-row boundary for extensions and took 1.698 ms.
* [Low, High, Bare and Split](window_span_tags.py) delayed the deadline comparison until the second miss. This also makes the second group decide what happens at the deadline. On Short, High took 2.020 ms against 2.096 ms for Repeat and 1.985 ms for Prior. On Sparse, High took 2.501 ms against 2.712 ms for Prior. Bare was faster than High on Irregular and Bands.

We chose High for both widths. It keeps the deadline in the lower half of the local, uses the smallest module of the four final probes and keeps the input position and memory in the same registers as Prior in i32 V8. The i64 compiler output matches High byte for byte. WABT moves a custom section in the i32 probe. Its size, decoded instructions and optimized V8 listing match Metal Lang.

## What the compilers emitted

[Zig](carry.zig.in) calls [push](events.zig) for each reading. Zig inlines the check in its i64 Wasm assembly. The Wasm branches around the state update for an out-of-range reading. V8 repeats that comparison in the optimized loop. Metal Lang tests a group first and reloads the four readings for conditional updates when classification fails. The optimized batch in V8 occupies 500 and 504 instruction bytes for Zig, 2,000 at both widths for Prior and 2,128 and 2,064 for Metal Lang.

We gave Clang the [same retry rule](window_span.c.in) at `-O3`. The [builder](window_span_runs.py) inserts it into the earlier C loop. C recent uses separate positions in rows, one memory and private cells the width of the input. Metal Lang uses two memories and eight-byte private cells. The V8 batch for C recent occupies 2,124 and 2,268 instruction bytes. The eleven earlier peers match their archived Wasm binaries and V8 listings.

In the [optimized Node listings](history/window-spans/code.json.gz), the separate i32 local in Recent changes the input register from `r11` to `r12` and the memory register from `r12` to `r15`. In High, V8 shifts the upper half of the saved value down to read the mark. A conditional move selects the boundary mask, `0x1fff` or `0x3ff` for i32 and `0x3fff` or `0x7ff` for i64. The [WebKit listings](history/window-spans/webkit.json.gz) cover eleven programs at each width. These measurements cannot isolate the cost of individual instructions.

## Inputs and scoring

Each timed operation is one prepared in-place call over 2,097,155 signed words. The [driver](rolling.js) resets the state and copies the input before timing. It checks every output, a 16-byte guard and all 64 recent cells after each call. Each instance gets two warmups. Startup, copies and worker delivery are outside the timer.

The [first eleven inputs](transitions.md) include Irregular, which alternates rejected and valid runs of 1 to 32 readings. Four more inputs test changes in error rate. In noisy stretches the generator rejects a reading when its top two bits are zero. For these four inputs, a valid reading uses the low 16 bits and a rejected reading adds 65,536.

| Input | Pattern | Rejected |
| --- | --- | ---: |
| Islands | Reject the first of every four readings for 48 rows out of each 4,096. | 6,145 |
| Switch | Start each block of 8,192 with 192 noisy rows, then alternate 19 rejected and 18 valid. | 1,064,822 |
| Bands | Start each block of 8,192 with 1,536 noisy rows. The rest are valid. | 98,025 |
| Drift | Alternate noisy and valid stretches, starting noisy. The top 12 bits at each change set the length from 257 to 4,352. | 258,616 |

We held Drift out of all seven experiments. The [independent tests](test_window_span_runs.py) reconstruct the inputs, counts and output hashes. All programs occupy each timing position once per schedule. Reversing the schedule reverses instance creation, inputs and engines. The second run reverses width order.

A lead or loss must clear the largest absolute median gap between copies of Metal Lang, Prior, C tagged, C recent or the byte-identical C and C++ programs in each schedule. We compare against the fastest peer in that schedule. A tie requires equal medians. All four schedules must agree. Any zero sample makes the comparison uncertain.

Of 12,544 rounds with 186,752 timings, 8,640 rounds count toward the scores. The other 3,904 include [704 preliminary rounds](history/window-spans/setup/SHA256SUMS) recorded before renaming two scripts to avoid a filename collision with an older study. The replay checks those original source fingerprints and modules separately. The tables use the seven experiments under their final filenames and the four scored schedules.

A separate i64 attempt received SIGTERM during the first WebKit schedule. We kept the [printed medians](history/window-spans/setup/i64-first-interrupted.txt) from Node, Chromium and Firefox in their original order. These are milliseconds rounded to three decimal places. The harness writes raw samples only after all eight schedules for a width finish. We retained the completed i32 run and repeated the entire i64 run with the same binaries, inputs, order and CPU. The partial medians are outside the totals above and never enter the scores.

The host observer flagged CPU and I/O pressure and increases in CPU throttling counters in all four full runs. It also flagged memory pressure in the second i32 run. Firefox recorded 806 zero samples and WebKit 245. They affected 18 comparisons. We kept every sample.

Both forward WebKit schedules took much longer overall than the corresponding reverse schedules. For i64, the forward schedules took 388.52 and 374.21 seconds against 62.11 and 63.77 in reverse. The prepared calls accounted for 18.53 to 19.69 seconds per schedule. We have no explanation for the difference. These timings cover a single busy x86-64 host. Other engines, architectures, applications and end-to-end costs remain untested here.

## Reproduce

Use the commit introducing this report. Python can replay the [archived schedules](history/window-spans/SHA256SUMS), check both sets of optimized listings and regenerate the tables. A rebuild also needs the [recorded tool versions](history/window-spans/builds.json), Rust’s wasm32-unknown-unknown target and the [browser prerequisites](README.md).

For the timed build, we applied this report’s `src/wasm_batch.s` to [f684568](https://github.com/ParkerrDev/metal-lang/commit/f684568be705fae763ca971c18eb5d3ee9c3ca1b). We used GNU Binutils 2.47 `objcopy --strip-debug` for compiler hashes. After integrating [df0035b](https://github.com/ParkerrDev/metal-lang/commit/df0035be44b45a9e2532e5cecaa7e790b2681de2), we verified that the Metal Lang help text, the two default modules and the two optimized modules matched the timing build byte for byte.

| Artifact | SHA-256 |
| --- | --- |
| Prior compiler, stripped | `5ce69aa6ca6c03934c3c555ab8e0b81da3e69ffce992560c2e5509d429df1f46` |
| Compiler used to build timed modules, stripped | `4581a763d9d4646140122f9926e627cb50265511873219dca86cffba335967a3` |
| Integrated compiler, stripped | `46b9840da90e20e4ed37223c9f38c0b2a63589826a697ef9900baa6b9244cce4` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `26935154516135ba2d5ad578bb3deb145e1fc6d1dd79a7ab13c1f7b05dbde7ab` |

```sh
python3 bench/web/window_span_report.py
python3 bench/web/test_window_span_runs.py
make -j1 slop
root=build/web-bench
timed="$root/window-spans/src-timed"
mkdir -p "$timed"
git archive f684568 Makefile src native | tar -x -C "$timed"
cp src/wasm_batch.s "$timed/src/"
make -j1 -C "$timed" slop
for pair in rolling/58a6239 window/2932f27 cursor/ada4f07 rejections/f713299 transitions/f9a723f window-spans/1500da4; do
  rev=${pair#*/}
  src="$root/${pair%/*}/src-$rev"
  mkdir -p "$src"
  git archive "$rev" Makefile src native | tar -x -C "$src"
  make -j1 -C "$src" slop
  cp "$src/slop" "$root/$pair"
done
objcopy --strip-debug "$root/window-spans/1500da4" "$timed/prior"
objcopy --strip-debug "$timed/slop" "$timed/timed"
objcopy --strip-debug slop "$timed/current"
./slop --help >"$timed/help" 2>&1 || test $? = 1
sha256sum "$timed/prior" "$timed/timed" "$timed/current" "$timed/help" docs/downloads/slop-web.zip
python3 bench/web/rolling_runs.py
python3 bench/web/window_runs.py
python3 bench/web/cursor_runs.py
python3 bench/web/reject_runs.py
python3 bench/web/transition_runs.py
python3 bench/web/window_span_runs.py
python3 bench/web/window_span_report.py --rebuilt
```

The first five builders provide the earlier comparison modules. The last emits the probes, Metal Lang and C recent, including Clang assembly, WABT disassembly and V8 listings. Capture WebKit separately with concurrent compilation disabled. The [reader](window_listing.py) labels process-local pointers and records relative branch targets. The [check](transition_report.py) recognizes the two previously recorded operand orders for C reset by full listing hash.

```sh
python3 bench/web/window_webkit.py build/web-bench/window-spans Prior Metal Lang C Zig 'C select' 'C groups' 'C bytes' 'C runs' 'C reset' 'C tagged' 'C recent'
python3 bench/web/window_span_report.py --rebuilt --webkit
```

To time fresh schedules, use empty trial directories, an available CPU and a separate CPU for the observer. Save the results away from the original archive.

```sh
cpu=27
for experiment in probes variants retry recovery packed bands tags; do
  python3 "bench/web/window_span_${experiment}.py" --cpu "$cpu"
done
python3 bench/web/window_span_runs.py --trial first --cpu "$cpu"
python3 bench/web/window_span_runs.py --trial second --cpu "$cpu"
python3 bench/web/window_span_report.py --archive --input build/web-bench/window-spans/new --rebuilt --webkit
```

## Which paths ran

The [counter script](window_span_trace.py) instruments separate Wasm copies and repeats the same inputs and output checks outside the timing runs. Each boundary column counts how often the loop selected that boundary, including spans shortened by the end of the input. The last column counts individual checks in the grouped loop, including first misses and excluding the three tail readings. Counts matched across widths. A [row-based model](test_window_span_runs.py) checks both versions on Short, Irregular and the four new inputs.

<!-- window span results -->

| Input | Program | 16 rows | 256 rows | 1,024 rows | 2,048 rows | Individually checked rows |
| --- | --- | --- | --- | --- | --- | --- |
| valid | Prior | 0 | 0 | 0 | 0 | 0 |
| valid | Slop | 0 | 0 | 0 | 0 | 0 |
| edges | Prior | 16,215 | 0 | 0 | 0 | 248,640 |
| edges | Slop | 16,215 | 0 | 0 | 0 | 248,640 |
| scattered | Prior | 3,028 | 0 | 2,048 | 0 | 2,079,348 |
| scattered | Slop | 2 | 1 | 0 | 1,024 | 2,092,700 |
| burst | Prior | 0 | 0 | 0 | 0 | 0 |
| burst | Slop | 0 | 0 | 0 | 0 | 0 |
| invalid | Prior | 0 | 0 | 0 | 0 | 0 |
| invalid | Slop | 0 | 0 | 0 | 0 | 0 |
| pulse | Prior | 1,024 | 0 | 0 | 0 | 16,384 |
| pulse | Slop | 1,024 | 0 | 0 | 0 | 16,384 |
| sparse | Prior | 8,059 | 0 | 1,837 | 0 | 1,479,228 |
| sparse | Slop | 7 | 1 | 0 | 1,024 | 2,026,248 |
| above | Prior | 0 | 0 | 0 | 0 | 0 |
| above | Slop | 0 | 0 | 0 | 0 | 0 |
| intervals | Prior | 0 | 0 | 0 | 0 | 340,080 |
| intervals | Slop | 0 | 0 | 0 | 0 | 340,080 |
| short | Prior | 0 | 0 | 0 | 0 | 599,184 |
| short | Slop | 0 | 0 | 0 | 0 | 599,184 |
| irregular | Prior | 6,581 | 0 | 764 | 0 | 757,768 |
| irregular | Slop | 10 | 1 | 0 | 1,023 | 1,884,448 |
| islands | Prior | 512 | 0 | 512 | 0 | 524,288 |
| islands | Slop | 512 | 512 | 0 | 0 | 131,072 |
| switch | Prior | 388 | 0 | 256 | 0 | 557,684 |
| switch | Slop | 388 | 256 | 0 | 0 | 392,820 |
| bands | Prior | 768 | 0 | 512 | 0 | 519,604 |
| bands | Slop | 388 | 256 | 0 | 256 | 520,596 |
| drift | Prior | 2,053 | 0 | 1,401 | 0 | 1,220,784 |
| drift | Slop | 202 | 141 | 0 | 873 | 1,430,284 |

## Time in the full schedules

Elapsed seconds include startup, preparation, checks and shutdown. Timed seconds sum the prepared calls. The [observer times](history/window-spans/elapsed.json) are in nanoseconds since the start of each run, in execution order.

| Width | Run | Order | Engine | Elapsed seconds | Timed seconds |
| --- | --- | --- | --- | --- | --- |
| i32 | first | forward | Node | 58.16 | 12.20 |
| i32 | first | forward | Chromium | 50.08 | 12.06 |
| i32 | first | forward | Firefox | 39.43 | 12.57 |
| i32 | first | forward | WebKit | 204.52 | 18.27 |
| i32 | first | reverse | WebKit | 41.94 | 18.61 |
| i32 | first | reverse | Firefox | 42.14 | 13.45 |
| i32 | first | reverse | Chromium | 49.63 | 12.06 |
| i32 | first | reverse | Node | 56.32 | 11.59 |
| i32 | second | forward | Node | 56.31 | 11.72 |
| i32 | second | forward | Chromium | 50.01 | 11.92 |
| i32 | second | forward | Firefox | 41.09 | 13.00 |
| i32 | second | forward | WebKit | 200.28 | 17.91 |
| i32 | second | reverse | WebKit | 41.42 | 18.22 |
| i32 | second | reverse | Firefox | 42.48 | 13.46 |
| i32 | second | reverse | Chromium | 52.54 | 12.69 |
| i32 | second | reverse | Node | 57.76 | 11.89 |
| i64 | first | forward | Node | 100.75 | 12.10 |
| i64 | first | forward | Chromium | 86.33 | 12.28 |
| i64 | first | forward | Firefox | 69.32 | 15.29 |
| i64 | first | forward | WebKit | 388.52 | 19.69 |
| i64 | first | reverse | WebKit | 62.11 | 18.53 |
| i64 | first | reverse | Firefox | 66.88 | 14.72 |
| i64 | first | reverse | Chromium | 89.16 | 13.05 |
| i64 | first | reverse | Node | 102.93 | 12.45 |
| i64 | second | forward | Node | 104.16 | 12.69 |
| i64 | second | forward | Chromium | 87.06 | 13.10 |
| i64 | second | forward | Firefox | 64.78 | 14.01 |
| i64 | second | forward | WebKit | 374.21 | 18.79 |
| i64 | second | reverse | WebKit | 63.77 | 19.06 |
| i64 | second | reverse | Firefox | 68.23 | 15.09 |
| i64 | second | reverse | Chromium | 90.31 | 13.31 |
| i64 | second | reverse | Node | 103.71 | 12.59 |

## Results across 120 cases

| Inputs | Slop against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| First eleven | 1500da4 | 5 | 15 | 68 | 0 |
| First eleven | Zig | 43 | 1 | 44 | 0 |
| First eleven | C recent | 33 | 1 | 54 | 0 |
| First eleven | Previous peers | 17 | 4 | 67 | 0 |
| First eleven | All peers | 16 | 4 | 68 | 0 |
| All fifteen | 1500da4 | 10 | 19 | 91 | 0 |
| All fifteen | Zig | 67 | 1 | 52 | 0 |
| All fifteen | C recent | 49 | 1 | 70 | 0 |
| All fifteen | Previous peers | 32 | 7 | 81 | 0 |
| All fifteen | All peers | 31 | 7 | 82 | 0 |

| Width | Engine | Input | 1500da4 | Zig | C recent | Previous peers | All peers | Fastest peer at least once | Zero samples |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Node | edges | uncertain | lead | lead | uncertain | uncertain | C groups | 0 |
| i32 | Node | scattered | uncertain | lead | lead | lead | lead | C bytes | 0 |
| i32 | Node | burst | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Node | invalid | uncertain | lead | uncertain | uncertain | uncertain | C runs, C tagged | 0 |
| i32 | Node | pulse | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Node | sparse | lead | lead | lead | lead | lead | C select | 0 |
| i32 | Node | above | uncertain | lead | uncertain | uncertain | uncertain | C tagged | 0 |
| i32 | Node | intervals | uncertain | lead | lead | lead | lead | C recent | 0 |
| i32 | Node | short | uncertain | lead | lead | uncertain | uncertain | C groups | 0 |
| i32 | Node | irregular | lead | uncertain | uncertain | uncertain | uncertain | Zig | 0 |
| i32 | Node | islands | lead | lead | lead | lead | lead | C groups, C recent | 0 |
| i32 | Node | switch | lead | lead | lead | lead | lead | C recent | 0 |
| i32 | Node | bands | uncertain | lead | lead | lead | lead | C runs | 0 |
| i32 | Node | drift | uncertain | lead | lead | lead | lead | C runs | 0 |
| i32 | Chromium | valid | uncertain | lead | lead | lead | lead | C runs | 0 |
| i32 | Chromium | edges | uncertain | lead | lead | uncertain | uncertain | C groups, C runs | 0 |
| i32 | Chromium | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i32 | Chromium | burst | tie | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Chromium | invalid | uncertain | lead | uncertain | uncertain | uncertain | C recent, C reset, C runs, C tagged | 0 |
| i32 | Chromium | pulse | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Chromium | sparse | lead | lead | lead | lead | lead | C recent, C select | 0 |
| i32 | Chromium | above | uncertain | lead | uncertain | uncertain | uncertain | C recent, C reset, C runs, C tagged | 0 |
| i32 | Chromium | intervals | uncertain | lead | lead | lead | lead | C recent, C tagged | 0 |
| i32 | Chromium | short | tie | lead | lead | uncertain | uncertain | C, C groups | 0 |
| i32 | Chromium | irregular | lead | uncertain | lead | uncertain | uncertain | C, Zig | 0 |
| i32 | Chromium | islands | lead | lead | lead | lead | lead | C recent, C runs | 0 |
| i32 | Chromium | switch | uncertain | lead | lead | lead | lead | C groups, C recent | 0 |
| i32 | Chromium | bands | uncertain | lead | lead | uncertain | uncertain | C recent, C runs | 0 |
| i32 | Chromium | drift | uncertain | lead | lead | lead | lead | C bytes, C runs | 0 |
| i32 | Firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 6 |
| i32 | Firefox | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 1 |
| i32 | Firefox | scattered | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C select, C tagged | 0 |
| i32 | Firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 3 |
| i32 | Firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 363 |
| i32 | Firefox | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 7 |
| i32 | Firefox | sparse | tie | uncertain | uncertain | tie | tie | C bytes, C groups, C recent, C reset, C runs, C select, C tagged | 0 |
| i32 | Firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C reset, C runs, C tagged | 358 |
| i32 | Firefox | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C, C groups, C recent, C reset, C tagged, C++, Zig | 4 |
| i32 | Firefox | short | tie | uncertain | uncertain | tie | tie | C groups, C recent, C reset, C tagged | 0 |
| i32 | Firefox | irregular | tie | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C select, C tagged, C++ | 0 |
| i32 | Firefox | islands | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 5 |
| i32 | Firefox | switch | uncertain | uncertain | uncertain | uncertain | uncertain | C, C groups, C recent, C reset, C tagged, C++, Zig | 2 |
| i32 | Firefox | bands | uncertain | lead | uncertain | tie | tie | C bytes, C groups, C recent, C reset, C runs, C tagged | 0 |
| i32 | Firefox | drift | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C select, C tagged | 0 |
| i32 | WebKit | valid | tie | uncertain | uncertain | uncertain | uncertain | C, C bytes, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i32 | WebKit | edges | tie | uncertain | uncertain | uncertain | uncertain | C, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i32 | WebKit | scattered | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C select, C tagged | 0 |
| i32 | WebKit | burst | tie | uncertain | uncertain | uncertain | uncertain | C, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i32 | WebKit | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 126 |
| i32 | WebKit | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i32 | WebKit | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C select, C tagged, C++, Zig | 0 |
| i32 | WebKit | above | uncertain | uncertain | uncertain | uncertain | uncertain | C groups, C recent, C reset, C runs, C tagged | 119 |
| i32 | WebKit | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C, C groups, C recent, C reset, C tagged, C++, Zig | 0 |
| i32 | WebKit | short | uncertain | tie | uncertain | uncertain | uncertain | C, C groups, C recent, C tagged, C++, Zig | 0 |
| i32 | WebKit | irregular | tie | uncertain | uncertain | uncertain | uncertain | C, C recent, C tagged, C++, Zig | 0 |
| i32 | WebKit | islands | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C tagged, C++, Zig | 0 |
| i32 | WebKit | switch | tie | uncertain | uncertain | uncertain | uncertain | C, C groups, C recent, C tagged, C++, Zig | 0 |
| i32 | WebKit | bands | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i32 | WebKit | drift | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C recent, C reset, C runs, C tagged | 0 |
| i64 | Node | valid | uncertain | lead | lead | lead | lead | C runs | 0 |
| i64 | Node | edges | uncertain | lead | lead | lead | lead | C groups | 0 |
| i64 | Node | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i64 | Node | burst | uncertain | lead | lead | lead | lead | C runs | 0 |
| i64 | Node | invalid | uncertain | lead | uncertain | uncertain | uncertain | C reset, C runs, C tagged | 0 |
| i64 | Node | pulse | uncertain | lead | lead | lead | lead | C runs | 0 |
| i64 | Node | sparse | lead | lead | lead | lead | lead | C select | 0 |
| i64 | Node | above | uncertain | lead | uncertain | uncertain | uncertain | C reset, C tagged | 0 |
| i64 | Node | intervals | uncertain | lead | uncertain | lead | uncertain | C recent, C reset | 0 |
| i64 | Node | short | uncertain | uncertain | lead | uncertain | uncertain | Zig | 0 |
| i64 | Node | irregular | uncertain | uncertain | uncertain | uncertain | uncertain | C++, Zig | 0 |
| i64 | Node | islands | lead | lead | lead | lead | lead | C recent | 0 |
| i64 | Node | switch | lead | lead | lead | lead | lead | C recent | 0 |
| i64 | Node | bands | uncertain | lead | lead | lead | lead | C runs | 0 |
| i64 | Node | drift | uncertain | lead | lead | lead | lead | C bytes, C reset, C runs, C tagged | 0 |
| i64 | Chromium | valid | uncertain | lead | lead | uncertain | uncertain | C reset, C runs | 0 |
| i64 | Chromium | edges | uncertain | lead | lead | uncertain | uncertain | C groups, C reset, C runs | 0 |
| i64 | Chromium | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i64 | Chromium | burst | uncertain | lead | lead | lead | lead | C reset, C runs | 0 |
| i64 | Chromium | invalid | uncertain | lead | uncertain | uncertain | uncertain | C recent, C reset, C runs, C tagged | 0 |
| i64 | Chromium | pulse | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i64 | Chromium | sparse | uncertain | lead | lead | lead | lead | C select | 0 |
| i64 | Chromium | above | uncertain | lead | uncertain | uncertain | uncertain | C recent, C reset, C runs, C tagged | 0 |
| i64 | Chromium | intervals | uncertain | lead | lead | uncertain | uncertain | C reset | 0 |
| i64 | Chromium | short | uncertain | uncertain | lead | uncertain | uncertain | C reset, Zig | 0 |
| i64 | Chromium | irregular | uncertain | uncertain | lead | uncertain | uncertain | Zig | 0 |
| i64 | Chromium | islands | uncertain | lead | lead | lead | lead | C recent, C runs | 0 |
| i64 | Chromium | switch | uncertain | lead | lead | lead | lead | C recent, C reset | 0 |
| i64 | Chromium | bands | uncertain | lead | lead | lead | lead | C bytes, C reset, C runs | 0 |
| i64 | Chromium | drift | uncertain | lead | lead | lead | lead | C bytes, C reset, C runs | 0 |
| i64 | Firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 5 |
| i64 | Firefox | edges | tie | lead | tie | tie | tie | C bytes, C groups, C recent, C reset, C runs, C tagged | 0 |
| i64 | Firefox | scattered | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C select, C tagged | 0 |
| i64 | Firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 3 |
| i64 | Firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 21 |
| i64 | Firefox | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 1 |
| i64 | Firefox | sparse | tie | uncertain | uncertain | tie | tie | C bytes, C groups, C recent, C reset, C runs, C select, C tagged | 0 |
| i64 | Firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 24 |
| i64 | Firefox | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C groups, C recent, C reset, C tagged | 1 |
| i64 | Firefox | short | tie | uncertain | uncertain | uncertain | uncertain | AssemblyScript, C groups, C recent, C reset, C tagged, Zig | 0 |
| i64 | Firefox | irregular | tie | uncertain | uncertain | uncertain | uncertain | C groups, C recent, C reset, C select, Zig | 0 |
| i64 | Firefox | islands | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C tagged | 2 |
| i64 | Firefox | switch | tie | lead | uncertain | tie | tie | C groups, C recent, C reset, C tagged | 0 |
| i64 | Firefox | bands | tie | lead | uncertain | tie | tie | C bytes, C groups, C recent, C reset, C runs, C tagged | 0 |
| i64 | Firefox | drift | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C groups, C recent, C reset, C runs, C select, C tagged | 0 |
| i64 | WebKit | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i64 | WebKit | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C tagged | 0 |
| i64 | WebKit | scattered | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C recent, C runs, C select, C tagged | 0 |
| i64 | WebKit | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i64 | WebKit | invalid | tie | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i64 | WebKit | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i64 | WebKit | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C select, C tagged, C++, Zig | 0 |
| i64 | WebKit | above | tie | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i64 | WebKit | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C tagged, C++, Zig | 0 |
| i64 | WebKit | short | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C++, Zig | 0 |
| i64 | WebKit | irregular | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C tagged, C++, Zig | 0 |
| i64 | WebKit | islands | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C tagged, C++, Zig | 0 |
| i64 | WebKit | switch | tie | uncertain | uncertain | uncertain | uncertain | C, C groups, C recent, C tagged, C++, Zig | 0 |
| i64 | WebKit | bands | uncertain | lead | uncertain | uncertain | uncertain | C, C bytes, C groups, C recent, C reset, C runs, C tagged, C++, Zig | 0 |
| i64 | WebKit | drift | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C recent, C reset, C runs, C tagged | 0 |

## Module size and generated instructions

Wasm gives the module size in bytes. V8 gives optimized instruction bytes in the batch function. WebKit counts conditional moves across that function. Empty cells indicate that no WebKit listing was collected.

| Program | i32 Wasm | i32 V8 | i32 WebKit | i64 Wasm | i64 V8 | i64 WebKit |
| --- | --- | --- | --- | --- | --- | --- |
| Prior | 1571 | 2000 | 9 | 1489 | 2000 | 9 |
| First | 1516 | 1924 |  | 1433 | 1932 |  |
| Twice | 1542 | 2000 |  | 1459 | 2000 |  |
| Nearby | 1572 | 2000 |  | 1490 | 2000 |  |
| Stretch | 1572 | 2000 |  | 1490 | 2000 |  |
| Loose | 1583 | 2060 |  | 1501 | 1992 |  |
| Sink | 1611 | 2120 |  | 1525 | 2056 |  |
| Delta | 1611 | 2120 |  | 1525 | 2056 |  |
| Result | 1575 | 2024 |  | 1497 | 1952 |  |
| Rearm | 1581 | 2064 |  | 1499 | 2000 |  |
| Hold | 1581 | 2064 |  | 1499 | 2000 |  |
| Adaptive | 1592 | 2140 |  | 1510 | 2076 |  |
| Recent | 1591 | 2140 |  | 1510 | 2076 |  |
| Grace | 1580 | 2064 |  | 1499 | 2000 |  |
| Window | 1572 | 2000 |  | 1491 | 2000 |  |
| Pace | 1592 | 2140 |  | 1510 | 2076 |  |
| Gap | 1592 | 2140 |  | 1510 | 2076 |  |
| Packed | 1627 | 2128 |  | 1546 | 2064 |  |
| Bridge | 1628 | 2128 |  | 1546 | 2064 |  |
| Later | 1628 | 2128 |  | 1546 | 2064 |  |
| Capped | 1627 | 2128 |  | 1546 | 2064 |  |
| Quick | 1636 | 2192 |  | 1555 | 2064 |  |
| Return | 1637 | 2192 |  | 1555 | 2064 |  |
| Repeat | 1637 | 2192 |  | 1556 | 2064 |  |
| Extend | 1638 | 2192 |  | 1556 | 2064 |  |
| Low | 1634 | 2128 |  | 1553 | 2064 |  |
| High | 1627 | 2128 |  | 1546 | 2064 |  |
| Bare | 1659 | 2192 |  | 1578 | 2128 |  |
| Split | 1642 | 2128 |  | 1561 | 2064 |  |
| Slop | 1627 | 2128 | 10 | 1546 | 2064 | 10 |
| C | 458 | 516 | 0 | 462 | 516 | 0 |
| C++ | 458 | 516 |  | 462 | 516 |  |
| Rust | 637 | 312 |  | 656 | 320 |  |
| Zig | 470 | 500 | 0 | 474 | 504 | 0 |
| AssemblyScript | 348 | 616 |  | 351 | 624 |  |
| C select | 454 | 596 | 2 | 463 | 608 | 2 |
| C groups | 1611 | 1884 | 8 | 1631 | 1952 | 8 |
| C bytes | 1301 | 1636 | 15 | 1317 | 1644 | 15 |
| C runs | 1431 | 2076 | 15 | 1441 | 2352 | 15 |
| C reset | 1561 | 2460 | 13 | 1571 | 2500 | 13 |
| C tagged | 1482 | 2124 | 13 | 1486 | 2272 | 13 |
| C recent | 1496 | 2124 | 14 | 1503 | 2268 | 14 |

## Recorded conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The raw files include monitoring gaps. No external acceptance test ran.

| Raw samples | CPU | Observations | Flags |
| --- | --- | --- | --- |
| [i32 probes](history/window-spans/i32-probes.json) | 27 | 26 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 variants](history/window-spans/i32-variants.json) | 27 | 22 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 retry](history/window-spans/i32-retry.json) | 27 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 recovery](history/window-spans/i32-recovery.json) | 27 | 28 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 packed](history/window-spans/i32-packed.json) | 27 | 33 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 bands](history/window-spans/i32-bands.json) | 27 | 35 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 tags](history/window-spans/i32-tags.json) | 27 | 31 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 first](history/window-spans/i32-first.json) | 27 | 545 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 second](history/window-spans/i32-second.json) | 27 | 544 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [i64 probes](history/window-spans/i64-probes.json) | 27 | 39 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 variants](history/window-spans/i64-variants.json) | 27 | 33 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64 retry](history/window-spans/i64-retry.json) | 27 | 44 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 recovery](history/window-spans/i64-recovery.json) | 27 | 47 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64 packed](history/window-spans/i64-packed.json) | 27 | 52 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64 bands](history/window-spans/i64-bands.json) | 27 | 58 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 tags](history/window-spans/i64-tags.json) | 27 | 50 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 first](history/window-spans/i64-first.json) | 27 | 969 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 second](history/window-spans/i64-second.json) | 27 | 959 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Median milliseconds per prepared call

Each cell summarizes eight exploratory or eighteen final samples. B marks a second instance of the same module. Clang emitted identical modules for the original C and C++ loops.

### Probes run, forward order

| Width | Engine | Input | Prior | First | Twice | Nearby | Stretch | C tagged | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 3.177 | 3.081 | 3.100 | 3.171 | 3.118 | 3.469 | 3.152 | 3.205 |
| i32 | Node | scattered | 2.750 | 2.783 | 2.777 | 2.741 | 2.732 | 3.166 | 6.160 | 2.761 |
| i32 | Node | sparse | 2.878 | 2.678 | 2.729 | 2.736 | 2.679 | 3.335 | 3.313 | 2.901 |
| i32 | Node | pulse | 1.556 | 2.122 | 2.149 | 1.569 | 1.565 | 1.866 | 2.370 | 1.553 |
| i32 | Node | short | 2.125 | 3.019 | 2.108 | 2.115 | 2.124 | 2.574 | 2.429 | 2.121 |
| i32 | Node | intervals | 1.655 | 3.085 | 1.654 | 1.685 | 1.686 | 2.027 | 2.320 | 1.675 |
| i32 | Chromium | irregular | 3.300 | 3.200 | 3.200 | 3.250 | 3.300 | 3.600 | 3.400 | 3.400 |
| i32 | Chromium | scattered | 2.800 | 2.750 | 2.750 | 2.850 | 2.800 | 3.200 | 6.250 | 2.850 |
| i32 | Chromium | sparse | 2.900 | 2.700 | 2.800 | 2.800 | 2.800 | 3.450 | 3.250 | 2.900 |
| i32 | Chromium | pulse | 1.600 | 2.050 | 2.100 | 1.600 | 1.900 | 2.000 | 2.350 | 1.600 |
| i32 | Chromium | short | 2.200 | 3.000 | 2.200 | 2.200 | 2.500 | 2.700 | 2.400 | 2.200 |
| i32 | Chromium | intervals | 1.800 | 3.100 | 1.650 | 1.700 | 1.950 | 2.100 | 2.400 | 1.800 |
| i64 | Node | irregular | 3.177 | 2.926 | 3.056 | 3.113 | 3.038 | 3.539 | 3.120 | 3.220 |
| i64 | Node | scattered | 2.687 | 2.652 | 2.658 | 2.693 | 2.631 | 3.121 | 5.885 | 2.684 |
| i64 | Node | sparse | 2.857 | 2.596 | 2.655 | 2.682 | 2.645 | 3.376 | 3.296 | 2.857 |
| i64 | Node | pulse | 1.757 | 2.171 | 2.159 | 1.667 | 1.693 | 2.060 | 2.476 | 1.710 |
| i64 | Node | short | 2.135 | 2.933 | 2.118 | 2.058 | 2.062 | 2.450 | 2.354 | 2.091 |
| i64 | Node | intervals | 1.857 | 3.051 | 1.837 | 1.835 | 1.924 | 2.075 | 2.269 | 1.846 |
| i64 | Chromium | irregular | 3.100 | 3.000 | 3.000 | 3.000 | 3.100 | 3.550 | 3.050 | 3.100 |
| i64 | Chromium | scattered | 2.700 | 2.650 | 2.650 | 2.700 | 2.600 | 3.400 | 5.950 | 2.600 |
| i64 | Chromium | sparse | 2.800 | 2.600 | 2.700 | 2.700 | 2.700 | 3.550 | 3.300 | 2.800 |
| i64 | Chromium | pulse | 1.600 | 2.000 | 2.100 | 1.600 | 1.950 | 2.200 | 2.400 | 1.600 |
| i64 | Chromium | short | 2.050 | 2.900 | 2.050 | 2.050 | 2.400 | 2.500 | 2.250 | 2.000 |
| i64 | Chromium | intervals | 1.750 | 2.950 | 1.800 | 1.800 | 2.000 | 2.150 | 2.250 | 1.800 |

### Probes run, reverse order

| Width | Engine | Input | Prior | First | Twice | Nearby | Stretch | C tagged | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 3.264 | 3.179 | 3.149 | 3.207 | 3.131 | 3.551 | 3.279 | 3.232 |
| i32 | Node | scattered | 2.909 | 2.867 | 2.882 | 2.893 | 2.846 | 3.328 | 6.431 | 2.895 |
| i32 | Node | sparse | 2.993 | 2.828 | 2.829 | 2.888 | 2.791 | 3.462 | 3.436 | 3.020 |
| i32 | Node | pulse | 1.612 | 2.191 | 2.191 | 1.589 | 1.579 | 1.932 | 2.450 | 1.616 |
| i32 | Node | short | 2.069 | 2.936 | 1.978 | 2.034 | 2.084 | 2.430 | 2.309 | 2.049 |
| i32 | Node | intervals | 1.652 | 3.029 | 1.597 | 1.644 | 1.651 | 1.986 | 2.294 | 1.646 |
| i32 | Chromium | irregular | 3.200 | 3.100 | 3.100 | 3.100 | 3.100 | 3.450 | 3.150 | 3.200 |
| i32 | Chromium | scattered | 2.850 | 2.700 | 2.800 | 2.800 | 2.700 | 3.200 | 6.200 | 2.800 |
| i32 | Chromium | sparse | 3.050 | 2.750 | 2.900 | 2.900 | 2.750 | 3.550 | 3.350 | 3.000 |
| i32 | Chromium | pulse | 1.650 | 2.200 | 2.150 | 1.600 | 1.600 | 2.000 | 2.300 | 1.600 |
| i32 | Chromium | short | 2.200 | 3.000 | 2.100 | 2.200 | 2.150 | 2.700 | 2.400 | 2.100 |
| i32 | Chromium | intervals | 1.750 | 3.000 | 1.700 | 1.800 | 1.750 | 2.100 | 2.400 | 1.700 |
| i64 | Node | irregular | 3.351 | 3.170 | 3.165 | 3.245 | 3.219 | 3.678 | 3.270 | 3.350 |
| i64 | Node | scattered | 2.751 | 2.764 | 2.717 | 2.771 | 2.732 | 3.239 | 6.163 | 2.796 |
| i64 | Node | sparse | 2.921 | 2.571 | 2.676 | 2.693 | 2.650 | 3.343 | 3.280 | 2.835 |
| i64 | Node | pulse | 1.707 | 2.138 | 2.185 | 1.732 | 1.715 | 2.046 | 2.476 | 1.707 |
| i64 | Node | short | 2.081 | 2.950 | 2.133 | 2.058 | 2.072 | 2.489 | 2.291 | 2.082 |
| i64 | Node | intervals | 1.820 | 2.990 | 1.820 | 1.852 | 1.804 | 2.062 | 2.221 | 1.830 |
| i64 | Chromium | irregular | 3.200 | 3.050 | 3.050 | 3.150 | 3.100 | 3.700 | 3.100 | 3.100 |
| i64 | Chromium | scattered | 2.700 | 2.700 | 2.600 | 2.650 | 2.600 | 3.300 | 5.900 | 2.600 |
| i64 | Chromium | sparse | 2.900 | 2.550 | 2.600 | 2.700 | 2.600 | 3.600 | 3.300 | 2.850 |
| i64 | Chromium | pulse | 1.700 | 2.150 | 2.200 | 1.700 | 2.000 | 2.300 | 2.400 | 1.700 |
| i64 | Chromium | short | 2.100 | 3.050 | 2.100 | 2.100 | 2.600 | 2.650 | 2.450 | 2.100 |
| i64 | Chromium | intervals | 1.900 | 3.000 | 1.800 | 1.800 | 2.000 | 2.200 | 2.300 | 1.850 |

### Variants run, forward order

| Width | Engine | Input | Prior | Loose | Sink | Delta | Result | Stretch | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 3.086 | 3.091 | 3.262 | 3.248 | 3.082 | 2.989 | 3.112 | 3.100 |
| i32 | Node | scattered | 2.769 | 2.839 | 3.459 | 3.492 | 2.742 | 2.738 | 6.224 | 2.765 |
| i32 | Node | sparse | 2.956 | 2.974 | 3.441 | 3.469 | 2.867 | 2.772 | 3.342 | 2.940 |
| i32 | Node | short | 2.150 | 2.205 | 2.321 | 2.306 | 2.096 | 2.146 | 2.458 | 2.148 |
| i32 | Node | valid | 1.532 | 1.562 | 1.504 | 1.489 | 1.551 | 1.514 | 2.306 | 1.481 |
| i32 | Chromium | irregular | 3.150 | 3.200 | 3.400 | 3.400 | 3.400 | 3.100 | 3.200 | 3.150 |
| i32 | Chromium | scattered | 2.800 | 3.100 | 3.550 | 3.700 | 2.750 | 2.800 | 6.300 | 2.800 |
| i32 | Chromium | sparse | 2.900 | 3.050 | 3.500 | 3.600 | 3.000 | 2.700 | 3.200 | 2.900 |
| i32 | Chromium | short | 2.200 | 2.250 | 2.350 | 2.250 | 2.450 | 2.150 | 2.400 | 2.150 |
| i32 | Chromium | valid | 1.550 | 1.500 | 1.500 | 1.550 | 1.900 | 1.500 | 2.300 | 1.600 |
| i64 | Node | irregular | 3.168 | 3.171 | 3.234 | 3.361 | 3.137 | 3.054 | 3.088 | 3.173 |
| i64 | Node | scattered | 2.601 | 2.686 | 3.136 | 3.203 | 2.571 | 2.566 | 5.785 | 2.633 |
| i64 | Node | sparse | 2.833 | 2.860 | 3.270 | 3.323 | 2.804 | 2.613 | 3.251 | 2.879 |
| i64 | Node | short | 2.043 | 2.080 | 2.132 | 2.165 | 2.031 | 2.085 | 2.309 | 2.047 |
| i64 | Node | valid | 1.617 | 1.607 | 1.580 | 1.620 | 1.575 | 1.544 | 2.362 | 1.612 |
| i64 | Chromium | irregular | 3.000 | 3.100 | 3.100 | 3.250 | 3.300 | 2.950 | 2.950 | 3.000 |
| i64 | Chromium | scattered | 2.600 | 2.550 | 3.100 | 3.200 | 2.500 | 2.500 | 5.700 | 2.550 |
| i64 | Chromium | sparse | 2.750 | 2.800 | 3.100 | 3.200 | 2.900 | 2.550 | 3.100 | 2.750 |
| i64 | Chromium | short | 2.000 | 2.050 | 2.100 | 2.050 | 2.300 | 1.950 | 2.250 | 2.000 |
| i64 | Chromium | valid | 1.500 | 1.600 | 1.600 | 1.600 | 1.800 | 1.550 | 2.300 | 1.600 |

### Variants run, reverse order

| Width | Engine | Input | Prior | Loose | Sink | Delta | Result | Stretch | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 3.158 | 3.186 | 3.308 | 3.364 | 3.119 | 3.051 | 3.138 | 3.126 |
| i32 | Node | scattered | 2.689 | 2.748 | 3.310 | 3.354 | 2.655 | 2.630 | 6.006 | 2.732 |
| i32 | Node | sparse | 2.869 | 2.900 | 3.346 | 3.361 | 2.774 | 2.656 | 3.257 | 2.891 |
| i32 | Node | short | 2.064 | 2.092 | 2.213 | 2.237 | 2.017 | 2.056 | 2.347 | 2.069 |
| i32 | Node | valid | 1.502 | 1.509 | 1.460 | 1.461 | 1.487 | 1.505 | 2.313 | 1.509 |
| i32 | Chromium | irregular | 3.200 | 3.300 | 3.500 | 3.500 | 3.200 | 3.100 | 3.200 | 3.250 |
| i32 | Chromium | scattered | 2.700 | 2.900 | 3.500 | 3.450 | 2.650 | 2.700 | 5.950 | 2.750 |
| i32 | Chromium | sparse | 2.900 | 3.000 | 3.500 | 3.500 | 2.850 | 2.700 | 3.250 | 2.950 |
| i32 | Chromium | short | 2.100 | 2.100 | 2.300 | 2.300 | 2.000 | 2.200 | 2.400 | 2.100 |
| i32 | Chromium | valid | 1.600 | 1.600 | 1.600 | 1.500 | 1.600 | 1.600 | 2.350 | 1.600 |
| i64 | Node | irregular | 3.006 | 3.014 | 3.111 | 3.167 | 2.977 | 2.917 | 2.909 | 3.003 |
| i64 | Node | scattered | 2.535 | 2.544 | 3.041 | 3.122 | 2.482 | 2.479 | 5.605 | 2.524 |
| i64 | Node | sparse | 2.688 | 2.720 | 3.095 | 3.133 | 2.641 | 2.485 | 3.068 | 2.696 |
| i64 | Node | short | 1.987 | 2.021 | 2.055 | 2.093 | 1.909 | 1.971 | 2.223 | 2.036 |
| i64 | Node | valid | 1.526 | 1.537 | 1.518 | 1.505 | 1.523 | 1.530 | 2.302 | 1.544 |
| i64 | Chromium | irregular | 3.250 | 3.150 | 3.500 | 3.300 | 3.150 | 2.950 | 3.100 | 3.150 |
| i64 | Chromium | scattered | 2.500 | 2.600 | 3.050 | 3.200 | 2.500 | 2.500 | 5.650 | 2.600 |
| i64 | Chromium | sparse | 2.800 | 2.800 | 3.250 | 3.250 | 2.700 | 2.550 | 3.200 | 2.700 |
| i64 | Chromium | short | 2.000 | 2.000 | 2.500 | 2.050 | 1.900 | 2.000 | 2.250 | 1.950 |
| i64 | Chromium | valid | 1.500 | 1.600 | 1.900 | 1.550 | 1.550 | 1.600 | 2.300 | 1.600 |

### Retry run, forward order

| Width | Engine | Input | Prior | Stretch | Rearm | Hold | Adaptive | Recent | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 2.919 | 2.867 | 2.842 | 2.827 | 2.899 | 2.989 | 2.929 | 2.925 |
| i32 | Node | scattered | 2.584 | 2.530 | 2.542 | 2.553 | 2.635 | 2.665 | 5.750 | 2.595 |
| i32 | Node | sparse | 2.697 | 2.517 | 2.508 | 2.495 | 2.547 | 2.580 | 3.054 | 2.691 |
| i32 | Node | islands | 1.701 | 2.492 | 1.697 | 1.701 | 1.563 | 1.610 | 2.162 | 1.699 |
| i32 | Node | switch | 1.724 | 2.828 | 2.836 | 2.840 | 2.829 | 1.648 | 2.251 | 1.716 |
| i32 | Node | pulse | 1.427 | 1.463 | 1.445 | 1.444 | 1.539 | 1.540 | 2.183 | 1.445 |
| i32 | Node | valid | 1.412 | 1.414 | 1.420 | 1.421 | 1.519 | 1.517 | 2.165 | 1.407 |
| i32 | Chromium | irregular | 3.050 | 2.950 | 2.900 | 2.900 | 2.950 | 3.000 | 2.950 | 3.000 |
| i32 | Chromium | scattered | 2.600 | 2.550 | 2.600 | 2.600 | 2.500 | 2.500 | 5.800 | 2.600 |
| i32 | Chromium | sparse | 2.800 | 2.600 | 2.550 | 2.500 | 2.500 | 2.600 | 3.100 | 2.700 |
| i32 | Chromium | islands | 1.700 | 2.500 | 1.800 | 1.750 | 1.500 | 1.550 | 2.200 | 1.700 |
| i32 | Chromium | switch | 1.700 | 2.800 | 2.900 | 2.900 | 2.850 | 1.600 | 2.300 | 1.800 |
| i32 | Chromium | pulse | 1.500 | 1.500 | 1.500 | 1.450 | 1.500 | 1.500 | 2.200 | 1.500 |
| i32 | Chromium | valid | 1.550 | 1.600 | 1.600 | 1.600 | 1.500 | 1.550 | 2.300 | 1.600 |
| i64 | Node | irregular | 3.000 | 2.883 | 2.873 | 2.858 | 2.927 | 3.002 | 2.954 | 3.007 |
| i64 | Node | scattered | 2.532 | 2.540 | 2.502 | 2.532 | 2.495 | 2.534 | 5.610 | 2.576 |
| i64 | Node | sparse | 2.700 | 2.487 | 2.465 | 2.448 | 2.477 | 2.526 | 3.097 | 2.684 |
| i64 | Node | islands | 1.812 | 2.458 | 1.808 | 1.893 | 1.689 | 1.738 | 2.296 | 1.810 |
| i64 | Node | switch | 1.868 | 2.857 | 2.869 | 2.851 | 2.833 | 1.785 | 2.214 | 1.877 |
| i64 | Node | pulse | 1.567 | 1.571 | 1.593 | 1.601 | 1.608 | 1.597 | 2.362 | 1.559 |
| i64 | Node | valid | 1.637 | 1.625 | 1.581 | 1.540 | 1.567 | 1.612 | 2.331 | 1.588 |
| i64 | Chromium | irregular | 3.000 | 2.900 | 2.800 | 2.900 | 2.950 | 3.000 | 2.950 | 3.000 |
| i64 | Chromium | scattered | 2.550 | 2.500 | 2.550 | 2.500 | 2.500 | 2.500 | 5.600 | 2.550 |
| i64 | Chromium | sparse | 2.700 | 2.500 | 2.400 | 2.450 | 2.500 | 2.550 | 3.100 | 2.700 |
| i64 | Chromium | islands | 1.750 | 2.400 | 1.800 | 1.800 | 1.550 | 1.600 | 2.300 | 1.800 |
| i64 | Chromium | switch | 1.900 | 2.850 | 2.900 | 2.900 | 2.900 | 1.800 | 2.250 | 1.900 |
| i64 | Chromium | pulse | 1.550 | 1.600 | 1.600 | 1.650 | 1.600 | 1.600 | 2.400 | 1.600 |
| i64 | Chromium | valid | 1.700 | 1.700 | 1.650 | 1.650 | 1.700 | 1.700 | 2.400 | 1.650 |

### Retry run, reverse order

| Width | Engine | Input | Prior | Stretch | Rearm | Hold | Adaptive | Recent | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 2.932 | 2.846 | 2.830 | 2.821 | 2.899 | 2.973 | 2.936 | 2.933 |
| i32 | Node | scattered | 2.563 | 2.509 | 2.521 | 2.521 | 2.541 | 2.541 | 5.670 | 2.558 |
| i32 | Node | sparse | 2.682 | 2.495 | 2.487 | 2.484 | 2.521 | 2.555 | 3.040 | 2.676 |
| i32 | Node | islands | 1.681 | 2.474 | 1.689 | 1.693 | 1.549 | 1.581 | 2.154 | 1.686 |
| i32 | Node | switch | 1.706 | 2.804 | 2.805 | 2.823 | 2.844 | 1.619 | 2.243 | 1.705 |
| i32 | Node | pulse | 1.436 | 1.431 | 1.431 | 1.429 | 1.537 | 1.538 | 2.177 | 1.439 |
| i32 | Node | valid | 1.421 | 1.427 | 1.418 | 1.428 | 1.525 | 1.522 | 2.160 | 1.418 |
| i32 | Chromium | irregular | 3.050 | 2.950 | 2.900 | 2.850 | 2.900 | 3.000 | 3.000 | 3.000 |
| i32 | Chromium | scattered | 2.600 | 2.500 | 2.600 | 2.600 | 2.550 | 2.600 | 5.750 | 2.700 |
| i32 | Chromium | sparse | 2.800 | 2.600 | 2.600 | 2.600 | 2.600 | 2.550 | 3.000 | 2.800 |
| i32 | Chromium | islands | 1.700 | 2.600 | 1.700 | 1.700 | 1.500 | 1.550 | 2.150 | 1.700 |
| i32 | Chromium | switch | 1.800 | 2.800 | 2.800 | 2.900 | 2.800 | 1.600 | 2.250 | 1.750 |
| i32 | Chromium | pulse | 1.500 | 1.500 | 1.500 | 1.500 | 1.500 | 1.500 | 2.200 | 1.500 |
| i32 | Chromium | valid | 1.500 | 1.400 | 1.550 | 1.500 | 1.500 | 1.500 | 2.150 | 1.500 |
| i64 | Node | irregular | 3.002 | 2.892 | 2.836 | 2.825 | 2.904 | 2.975 | 2.912 | 3.000 |
| i64 | Node | scattered | 2.572 | 2.517 | 2.487 | 2.493 | 2.493 | 2.509 | 5.594 | 2.541 |
| i64 | Node | sparse | 2.673 | 2.484 | 2.452 | 2.508 | 2.512 | 2.537 | 3.070 | 2.705 |
| i64 | Node | islands | 1.766 | 2.468 | 1.775 | 1.801 | 1.599 | 1.640 | 2.300 | 1.783 |
| i64 | Node | switch | 1.927 | 2.858 | 2.851 | 2.887 | 2.841 | 1.776 | 2.236 | 1.886 |
| i64 | Node | pulse | 1.553 | 1.561 | 1.554 | 1.580 | 1.606 | 1.654 | 2.359 | 1.557 |
| i64 | Node | valid | 1.546 | 1.539 | 1.534 | 1.537 | 1.550 | 1.555 | 2.306 | 1.533 |
| i64 | Chromium | irregular | 3.000 | 2.900 | 2.850 | 2.850 | 3.050 | 3.100 | 3.000 | 3.000 |
| i64 | Chromium | scattered | 2.650 | 2.600 | 2.600 | 2.650 | 2.700 | 2.650 | 6.000 | 2.650 |
| i64 | Chromium | sparse | 2.800 | 2.500 | 2.400 | 2.500 | 2.500 | 2.600 | 3.100 | 2.700 |
| i64 | Chromium | islands | 1.800 | 2.400 | 1.800 | 1.800 | 1.600 | 1.600 | 2.300 | 1.800 |
| i64 | Chromium | switch | 1.900 | 2.850 | 2.850 | 2.900 | 2.850 | 1.800 | 2.300 | 1.900 |
| i64 | Chromium | pulse | 1.600 | 1.600 | 1.600 | 1.600 | 1.600 | 1.600 | 2.400 | 1.600 |
| i64 | Chromium | valid | 1.550 | 1.600 | 1.650 | 1.650 | 1.650 | 1.650 | 2.400 | 1.600 |

### Recovery run, forward order

| Width | Engine | Input | Prior | Recent | Grace | Window | Pace | Gap | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 2.990 | 3.062 | 2.976 | 2.884 | 3.002 | 2.991 | 3.006 | 3.028 |
| i32 | Node | scattered | 2.607 | 2.662 | 2.597 | 2.613 | 2.656 | 2.633 | 5.790 | 2.607 |
| i32 | Node | sparse | 2.724 | 2.690 | 2.649 | 2.553 | 2.584 | 2.576 | 3.137 | 2.754 |
| i32 | Node | islands | 1.746 | 1.649 | 1.696 | 2.044 | 2.666 | 1.728 | 2.217 | 1.715 |
| i32 | Node | switch | 1.756 | 1.735 | 1.945 | 1.901 | 1.644 | 1.767 | 2.295 | 1.730 |
| i32 | Node | pulse | 1.472 | 1.613 | 1.464 | 1.454 | 1.597 | 1.619 | 2.262 | 1.492 |
| i32 | Node | valid | 1.440 | 1.583 | 1.454 | 1.458 | 1.559 | 1.572 | 2.237 | 1.436 |
| i32 | Chromium | irregular | 3.050 | 3.000 | 3.000 | 2.900 | 2.900 | 2.950 | 3.100 | 3.050 |
| i32 | Chromium | scattered | 2.700 | 2.600 | 2.700 | 2.600 | 2.600 | 2.550 | 5.950 | 2.700 |
| i32 | Chromium | sparse | 2.850 | 2.650 | 2.700 | 2.700 | 2.600 | 2.550 | 3.100 | 2.800 |
| i32 | Chromium | islands | 1.800 | 1.600 | 1.800 | 2.000 | 2.500 | 1.650 | 2.200 | 1.750 |
| i32 | Chromium | switch | 1.800 | 1.650 | 2.000 | 2.000 | 1.700 | 1.700 | 2.300 | 1.850 |
| i32 | Chromium | pulse | 1.600 | 1.600 | 1.550 | 1.600 | 1.500 | 1.500 | 2.300 | 1.500 |
| i32 | Chromium | valid | 1.600 | 1.600 | 1.600 | 1.550 | 1.600 | 1.650 | 2.400 | 1.600 |
| i64 | Node | irregular | 3.104 | 3.084 | 3.021 | 2.945 | 2.977 | 3.005 | 3.011 | 3.100 |
| i64 | Node | scattered | 2.625 | 2.730 | 2.647 | 2.654 | 2.652 | 2.714 | 5.962 | 2.661 |
| i64 | Node | sparse | 3.141 | 2.947 | 2.976 | 2.871 | 2.909 | 2.876 | 3.586 | 3.068 |
| i64 | Node | islands | 2.203 | 2.044 | 2.113 | 2.390 | 3.046 | 2.124 | 2.907 | 2.231 |
| i64 | Node | switch | 2.067 | 2.017 | 2.254 | 2.266 | 1.964 | 2.077 | 2.402 | 1.991 |
| i64 | Node | pulse | 1.866 | 1.860 | 1.749 | 1.738 | 1.739 | 1.727 | 2.451 | 1.728 |
| i64 | Node | valid | 1.669 | 1.740 | 1.747 | 1.681 | 1.711 | 1.706 | 2.425 | 1.696 |
| i64 | Chromium | irregular | 3.400 | 3.300 | 3.200 | 3.300 | 3.250 | 3.200 | 3.250 | 3.200 |
| i64 | Chromium | scattered | 2.700 | 2.750 | 2.700 | 2.700 | 2.700 | 2.700 | 6.200 | 2.650 |
| i64 | Chromium | sparse | 2.850 | 2.800 | 2.750 | 2.700 | 2.700 | 2.700 | 3.250 | 2.950 |
| i64 | Chromium | islands | 1.950 | 1.800 | 1.950 | 2.100 | 2.600 | 1.900 | 2.500 | 2.000 |
| i64 | Chromium | switch | 2.000 | 1.950 | 2.150 | 2.100 | 1.900 | 1.900 | 2.450 | 1.900 |
| i64 | Chromium | pulse | 1.700 | 1.650 | 1.650 | 1.750 | 1.700 | 1.700 | 2.500 | 1.700 |
| i64 | Chromium | valid | 1.900 | 1.950 | 1.800 | 1.800 | 1.850 | 1.800 | 2.650 | 1.850 |

### Recovery run, reverse order

| Width | Engine | Input | Prior | Recent | Grace | Window | Pace | Gap | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 3.030 | 3.091 | 3.002 | 2.912 | 2.957 | 2.964 | 2.942 | 2.992 |
| i32 | Node | scattered | 2.680 | 2.690 | 2.602 | 2.620 | 2.670 | 2.626 | 5.882 | 2.691 |
| i32 | Node | sparse | 2.747 | 2.663 | 2.646 | 2.559 | 2.556 | 2.557 | 3.127 | 2.713 |
| i32 | Node | islands | 1.713 | 1.650 | 1.747 | 2.015 | 2.534 | 1.696 | 2.205 | 1.703 |
| i32 | Node | switch | 1.766 | 1.690 | 1.986 | 1.901 | 1.652 | 1.699 | 2.271 | 1.748 |
| i32 | Node | pulse | 1.442 | 1.594 | 1.477 | 1.450 | 1.566 | 1.591 | 2.240 | 1.472 |
| i32 | Node | valid | 1.466 | 1.540 | 1.441 | 1.434 | 1.538 | 1.543 | 2.205 | 1.426 |
| i32 | Chromium | irregular | 3.000 | 3.000 | 3.000 | 2.900 | 2.900 | 2.900 | 3.000 | 3.050 |
| i32 | Chromium | scattered | 2.600 | 2.600 | 2.600 | 2.600 | 2.500 | 2.500 | 5.750 | 2.600 |
| i32 | Chromium | sparse | 2.800 | 2.550 | 2.650 | 2.600 | 2.500 | 2.600 | 3.050 | 2.800 |
| i32 | Chromium | islands | 1.750 | 1.500 | 1.800 | 2.100 | 2.500 | 1.650 | 2.150 | 1.750 |
| i32 | Chromium | switch | 1.800 | 1.650 | 1.900 | 2.050 | 1.600 | 1.700 | 2.300 | 1.750 |
| i32 | Chromium | pulse | 1.500 | 1.550 | 1.500 | 1.800 | 1.500 | 1.500 | 2.200 | 1.500 |
| i32 | Chromium | valid | 1.500 | 1.500 | 1.550 | 1.700 | 1.500 | 1.500 | 2.250 | 1.500 |
| i64 | Node | irregular | 3.426 | 3.436 | 3.378 | 3.099 | 3.265 | 3.103 | 3.232 | 3.415 |
| i64 | Node | scattered | 2.952 | 2.964 | 3.108 | 3.085 | 2.961 | 2.941 | 6.307 | 2.854 |
| i64 | Node | sparse | 3.282 | 3.062 | 3.035 | 2.858 | 2.894 | 2.948 | 3.666 | 3.241 |
| i64 | Node | islands | 2.107 | 1.919 | 2.016 | 2.443 | 2.833 | 1.985 | 2.574 | 2.047 |
| i64 | Node | switch | 2.141 | 2.007 | 2.241 | 2.328 | 1.994 | 2.057 | 2.423 | 2.116 |
| i64 | Node | pulse | 1.752 | 1.744 | 1.757 | 1.763 | 1.783 | 1.781 | 2.528 | 1.779 |
| i64 | Node | valid | 1.606 | 1.685 | 1.622 | 1.693 | 1.699 | 1.675 | 2.443 | 1.614 |
| i64 | Chromium | irregular | 3.350 | 3.450 | 3.200 | 3.250 | 3.450 | 3.400 | 3.300 | 3.550 |
| i64 | Chromium | scattered | 2.800 | 2.750 | 2.700 | 2.750 | 2.700 | 2.600 | 6.100 | 2.700 |
| i64 | Chromium | sparse | 2.850 | 2.800 | 2.900 | 2.700 | 2.800 | 2.700 | 3.350 | 2.900 |
| i64 | Chromium | islands | 2.150 | 1.950 | 2.150 | 2.600 | 3.000 | 1.950 | 2.750 | 2.250 |
| i64 | Chromium | switch | 2.150 | 2.100 | 2.250 | 2.550 | 2.000 | 2.100 | 2.400 | 2.200 |
| i64 | Chromium | pulse | 1.650 | 1.650 | 1.700 | 2.000 | 1.700 | 1.600 | 2.350 | 1.650 |
| i64 | Chromium | valid | 1.700 | 1.750 | 1.750 | 2.100 | 1.750 | 1.700 | 2.600 | 1.800 |

### Packed run, forward order

| Width | Engine | Input | Prior | Recent | Packed | Bridge | Later | Capped | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 3.222 | 3.270 | 3.257 | 3.182 | 3.181 | 3.264 | 3.191 | 3.233 |
| i32 | Node | scattered | 2.769 | 2.714 | 2.649 | 2.660 | 2.639 | 2.744 | 6.054 | 2.749 |
| i32 | Node | sparse | 2.947 | 2.843 | 2.730 | 2.701 | 2.822 | 2.784 | 3.300 | 2.868 |
| i32 | Node | islands | 1.822 | 1.731 | 1.636 | 1.622 | 1.718 | 1.633 | 2.360 | 1.833 |
| i32 | Node | switch | 1.823 | 1.736 | 1.737 | 1.781 | 1.824 | 1.785 | 2.436 | 1.863 |
| i32 | Node | pulse | 1.565 | 1.678 | 1.560 | 1.566 | 1.553 | 1.570 | 2.337 | 1.536 |
| i32 | Node | valid | 1.533 | 1.616 | 1.519 | 1.497 | 1.492 | 1.528 | 2.348 | 1.516 |
| i32 | Node | short | 2.093 | 2.120 | 2.134 | 2.114 | 2.133 | 2.125 | 2.331 | 2.079 |
| i32 | Chromium | irregular | 3.100 | 3.100 | 3.100 | 3.000 | 3.100 | 3.150 | 3.100 | 3.100 |
| i32 | Chromium | scattered | 2.850 | 2.700 | 2.800 | 2.850 | 2.700 | 2.850 | 6.200 | 2.800 |
| i32 | Chromium | sparse | 2.950 | 2.750 | 2.650 | 2.750 | 2.700 | 2.850 | 3.250 | 3.000 |
| i32 | Chromium | islands | 1.800 | 1.650 | 1.600 | 1.550 | 1.750 | 1.600 | 2.300 | 1.800 |
| i32 | Chromium | switch | 1.800 | 1.700 | 1.700 | 1.700 | 1.700 | 1.750 | 2.350 | 1.950 |
| i32 | Chromium | pulse | 1.650 | 1.650 | 1.550 | 1.550 | 1.600 | 1.600 | 2.300 | 1.600 |
| i32 | Chromium | valid | 1.700 | 1.700 | 1.650 | 1.600 | 1.600 | 1.600 | 2.550 | 1.750 |
| i32 | Chromium | short | 2.200 | 2.300 | 2.200 | 2.200 | 2.250 | 2.300 | 2.550 | 2.200 |
| i64 | Node | irregular | 3.315 | 3.317 | 3.288 | 3.208 | 3.260 | 3.487 | 3.197 | 3.366 |
| i64 | Node | scattered | 2.852 | 2.811 | 2.816 | 2.849 | 2.843 | 2.835 | 6.388 | 2.891 |
| i64 | Node | sparse | 2.963 | 2.791 | 2.837 | 2.729 | 2.767 | 2.841 | 3.376 | 2.981 |
| i64 | Node | islands | 1.948 | 1.830 | 1.777 | 1.760 | 1.827 | 1.830 | 2.557 | 1.963 |
| i64 | Node | switch | 2.194 | 2.040 | 2.001 | 2.034 | 2.095 | 2.078 | 2.508 | 2.084 |
| i64 | Node | pulse | 1.711 | 1.726 | 1.663 | 1.721 | 1.727 | 1.720 | 2.525 | 1.727 |
| i64 | Node | valid | 1.784 | 1.746 | 1.713 | 1.674 | 1.685 | 1.695 | 2.524 | 1.697 |
| i64 | Node | short | 2.088 | 2.077 | 2.119 | 2.165 | 2.129 | 2.094 | 2.358 | 2.062 |
| i64 | Chromium | irregular | 3.350 | 3.350 | 3.350 | 3.250 | 3.200 | 3.350 | 3.300 | 3.400 |
| i64 | Chromium | scattered | 2.850 | 2.800 | 2.800 | 2.800 | 2.750 | 2.800 | 6.300 | 2.800 |
| i64 | Chromium | sparse | 2.950 | 2.800 | 2.700 | 2.700 | 2.700 | 2.850 | 3.500 | 3.000 |
| i64 | Chromium | islands | 2.000 | 1.900 | 1.800 | 1.800 | 2.000 | 1.800 | 2.700 | 1.950 |
| i64 | Chromium | switch | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.400 | 2.100 |
| i64 | Chromium | pulse | 1.750 | 1.800 | 1.750 | 1.750 | 1.650 | 1.700 | 2.450 | 1.650 |
| i64 | Chromium | valid | 1.550 | 1.600 | 1.700 | 1.600 | 1.600 | 1.650 | 2.400 | 1.600 |
| i64 | Chromium | short | 2.100 | 2.200 | 2.100 | 2.100 | 2.150 | 2.200 | 2.300 | 2.100 |

### Packed run, reverse order

| Width | Engine | Input | Prior | Recent | Packed | Bridge | Later | Capped | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 3.052 | 3.085 | 3.097 | 3.027 | 3.025 | 3.201 | 3.193 | 3.068 |
| i32 | Node | scattered | 2.656 | 2.669 | 2.626 | 2.590 | 2.634 | 2.647 | 6.213 | 2.680 |
| i32 | Node | sparse | 2.807 | 2.683 | 2.620 | 2.619 | 2.617 | 2.714 | 3.169 | 2.779 |
| i32 | Node | islands | 1.795 | 1.707 | 1.590 | 1.554 | 1.622 | 1.552 | 2.280 | 1.870 |
| i32 | Node | switch | 1.934 | 1.843 | 1.822 | 1.846 | 1.895 | 1.864 | 2.536 | 1.931 |
| i32 | Node | pulse | 1.504 | 1.632 | 1.510 | 1.513 | 1.524 | 1.517 | 2.265 | 1.500 |
| i32 | Node | valid | 1.471 | 1.587 | 1.465 | 1.476 | 1.479 | 1.469 | 2.283 | 1.477 |
| i32 | Node | short | 2.029 | 2.096 | 2.082 | 2.068 | 2.082 | 2.078 | 2.310 | 2.025 |
| i32 | Chromium | irregular | 3.100 | 3.100 | 3.100 | 3.000 | 2.950 | 3.100 | 3.050 | 3.100 |
| i32 | Chromium | scattered | 2.700 | 2.600 | 2.700 | 2.700 | 2.650 | 2.800 | 5.900 | 2.750 |
| i32 | Chromium | sparse | 2.900 | 2.650 | 2.800 | 2.650 | 2.600 | 2.850 | 3.200 | 2.900 |
| i32 | Chromium | islands | 1.750 | 1.600 | 1.650 | 1.600 | 1.700 | 1.600 | 2.300 | 1.800 |
| i32 | Chromium | switch | 1.900 | 1.700 | 1.800 | 1.750 | 1.800 | 1.700 | 2.300 | 1.850 |
| i32 | Chromium | pulse | 1.700 | 1.600 | 1.700 | 1.600 | 1.600 | 1.700 | 2.350 | 1.650 |
| i32 | Chromium | valid | 1.600 | 1.600 | 1.550 | 1.500 | 1.500 | 1.600 | 2.350 | 1.500 |
| i32 | Chromium | short | 2.100 | 2.100 | 2.150 | 2.100 | 2.200 | 2.100 | 2.400 | 2.200 |
| i64 | Node | irregular | 3.055 | 3.052 | 3.073 | 2.974 | 2.975 | 3.076 | 3.007 | 3.080 |
| i64 | Node | scattered | 2.577 | 2.565 | 2.570 | 2.586 | 2.556 | 2.539 | 5.673 | 2.590 |
| i64 | Node | sparse | 2.772 | 2.682 | 2.644 | 2.626 | 2.566 | 2.723 | 3.308 | 2.745 |
| i64 | Node | islands | 1.938 | 1.686 | 1.675 | 1.718 | 1.757 | 1.768 | 2.403 | 1.831 |
| i64 | Node | switch | 1.889 | 1.859 | 1.841 | 1.800 | 1.850 | 1.830 | 2.275 | 1.913 |
| i64 | Node | pulse | 1.611 | 1.691 | 1.629 | 1.630 | 1.679 | 1.612 | 2.350 | 1.595 |
| i64 | Node | valid | 1.632 | 1.764 | 1.630 | 1.701 | 1.600 | 1.659 | 2.471 | 1.696 |
| i64 | Node | short | 2.016 | 2.012 | 2.039 | 2.030 | 2.047 | 2.061 | 2.245 | 1.997 |
| i64 | Chromium | irregular | 3.200 | 3.100 | 3.100 | 3.100 | 3.000 | 3.100 | 3.100 | 3.200 |
| i64 | Chromium | scattered | 2.600 | 2.500 | 2.550 | 2.550 | 2.600 | 2.600 | 5.800 | 2.650 |
| i64 | Chromium | sparse | 2.800 | 2.650 | 2.550 | 2.500 | 2.550 | 2.800 | 3.250 | 2.850 |
| i64 | Chromium | islands | 1.900 | 1.750 | 1.750 | 1.800 | 1.850 | 1.800 | 2.500 | 1.950 |
| i64 | Chromium | switch | 1.900 | 1.850 | 1.900 | 1.900 | 1.900 | 1.850 | 2.350 | 2.000 |
| i64 | Chromium | pulse | 1.600 | 1.750 | 1.800 | 1.750 | 1.800 | 1.600 | 2.500 | 1.700 |
| i64 | Chromium | valid | 1.600 | 1.600 | 1.650 | 1.650 | 1.700 | 1.700 | 2.450 | 1.600 |
| i64 | Chromium | short | 2.050 | 2.150 | 2.250 | 2.200 | 2.200 | 2.200 | 2.300 | 2.000 |

### Bands run, forward order

| Width | Engine | Input | Prior | Bridge | Quick | Return | Repeat | Extend | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 2.957 | 2.934 | 2.895 | 2.902 | 2.870 | 2.841 | 2.985 | 2.950 |
| i32 | Node | scattered | 2.598 | 2.562 | 2.616 | 2.601 | 2.567 | 2.567 | 5.726 | 2.592 |
| i32 | Node | sparse | 2.698 | 2.543 | 2.614 | 2.559 | 2.555 | 2.542 | 3.182 | 2.715 |
| i32 | Node | islands | 1.725 | 1.512 | 1.490 | 1.518 | 1.512 | 1.506 | 2.258 | 1.743 |
| i32 | Node | switch | 1.830 | 1.668 | 1.852 | 1.725 | 1.758 | 1.750 | 2.323 | 1.847 |
| i32 | Node | pulse | 1.438 | 1.437 | 1.450 | 1.433 | 1.426 | 1.445 | 2.186 | 1.437 |
| i32 | Node | valid | 1.424 | 1.451 | 1.427 | 1.426 | 1.424 | 1.435 | 2.216 | 1.447 |
| i32 | Node | short | 1.960 | 2.001 | 2.093 | 2.077 | 2.074 | 2.083 | 2.260 | 1.945 |
| i32 | Node | bands | 1.708 | 2.497 | 1.708 | 1.723 | 1.698 | 1.961 | 2.795 | 1.707 |
| i32 | Chromium | irregular | 3.400 | 3.050 | 3.050 | 3.000 | 3.000 | 3.000 | 3.100 | 3.100 |
| i32 | Chromium | scattered | 2.600 | 2.600 | 2.650 | 2.600 | 2.600 | 2.600 | 5.700 | 2.600 |
| i32 | Chromium | sparse | 3.200 | 2.800 | 2.900 | 2.800 | 2.750 | 2.750 | 3.400 | 3.000 |
| i32 | Chromium | islands | 2.300 | 1.700 | 1.700 | 1.700 | 1.700 | 1.700 | 2.400 | 2.000 |
| i32 | Chromium | switch | 1.950 | 1.650 | 1.800 | 1.700 | 1.700 | 1.700 | 2.300 | 1.700 |
| i32 | Chromium | pulse | 1.700 | 1.500 | 1.500 | 1.500 | 1.500 | 1.500 | 2.200 | 1.500 |
| i32 | Chromium | valid | 1.700 | 1.500 | 1.500 | 1.450 | 1.500 | 1.500 | 2.200 | 1.450 |
| i32 | Chromium | short | 2.700 | 2.350 | 2.400 | 2.400 | 2.400 | 2.400 | 2.600 | 2.300 |
| i32 | Chromium | bands | 2.000 | 2.600 | 1.800 | 1.850 | 1.800 | 2.100 | 2.800 | 1.750 |
| i64 | Node | irregular | 3.064 | 2.984 | 2.983 | 2.949 | 2.920 | 2.920 | 2.993 | 3.004 |
| i64 | Node | scattered | 2.583 | 2.614 | 2.601 | 2.641 | 2.713 | 2.787 | 6.162 | 2.705 |
| i64 | Node | sparse | 2.764 | 2.585 | 2.607 | 2.617 | 2.611 | 2.568 | 3.171 | 2.799 |
| i64 | Node | islands | 1.958 | 1.785 | 1.763 | 1.808 | 1.875 | 1.841 | 2.590 | 1.950 |
| i64 | Node | switch | 1.930 | 1.865 | 2.052 | 1.852 | 1.895 | 1.886 | 2.298 | 1.944 |
| i64 | Node | pulse | 1.671 | 1.688 | 1.645 | 1.589 | 1.598 | 1.606 | 2.350 | 1.610 |
| i64 | Node | valid | 1.586 | 1.547 | 1.576 | 1.546 | 1.591 | 1.545 | 2.340 | 1.595 |
| i64 | Node | short | 1.963 | 1.991 | 1.996 | 2.005 | 2.006 | 2.024 | 2.196 | 1.943 |
| i64 | Node | bands | 1.880 | 2.594 | 1.915 | 1.927 | 1.880 | 2.111 | 3.083 | 1.875 |
| i64 | Chromium | irregular | 3.500 | 3.150 | 3.100 | 3.100 | 3.100 | 3.100 | 3.200 | 3.200 |
| i64 | Chromium | scattered | 2.700 | 2.700 | 2.750 | 2.750 | 2.750 | 2.700 | 6.150 | 2.800 |
| i64 | Chromium | sparse | 3.100 | 2.650 | 2.700 | 2.600 | 2.600 | 2.700 | 3.250 | 2.850 |
| i64 | Chromium | islands | 2.200 | 1.700 | 1.750 | 1.750 | 1.700 | 2.100 | 2.450 | 1.900 |
| i64 | Chromium | switch | 2.100 | 1.900 | 2.000 | 1.900 | 1.900 | 2.000 | 2.200 | 1.900 |
| i64 | Chromium | pulse | 1.900 | 1.600 | 1.600 | 1.650 | 1.600 | 1.900 | 2.400 | 1.600 |
| i64 | Chromium | valid | 2.000 | 1.600 | 1.700 | 1.700 | 1.700 | 2.100 | 2.550 | 1.700 |
| i64 | Chromium | short | 2.800 | 2.400 | 2.400 | 2.400 | 2.400 | 2.850 | 2.550 | 2.300 |
| i64 | Chromium | bands | 2.100 | 2.500 | 1.900 | 1.900 | 1.850 | 2.300 | 3.050 | 1.900 |

### Bands run, reverse order

| Width | Engine | Input | Prior | Bridge | Quick | Return | Repeat | Extend | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 3.245 | 3.058 | 3.030 | 3.194 | 3.085 | 2.991 | 3.139 | 3.233 |
| i32 | Node | scattered | 2.715 | 2.648 | 2.665 | 2.610 | 2.591 | 2.565 | 5.966 | 2.723 |
| i32 | Node | sparse | 2.712 | 2.519 | 2.534 | 2.574 | 2.531 | 2.492 | 3.107 | 2.747 |
| i32 | Node | islands | 1.708 | 1.497 | 1.466 | 1.509 | 1.496 | 1.498 | 2.194 | 1.710 |
| i32 | Node | switch | 1.904 | 1.820 | 1.925 | 1.756 | 1.805 | 1.810 | 2.369 | 1.915 |
| i32 | Node | pulse | 1.460 | 1.476 | 1.458 | 1.454 | 1.462 | 1.448 | 2.187 | 1.452 |
| i32 | Node | valid | 1.528 | 1.469 | 1.464 | 1.472 | 1.494 | 1.437 | 2.213 | 1.524 |
| i32 | Node | short | 2.028 | 2.049 | 2.118 | 2.197 | 2.159 | 2.129 | 2.258 | 1.967 |
| i32 | Node | bands | 1.860 | 2.670 | 1.848 | 1.854 | 1.871 | 2.114 | 3.056 | 1.866 |
| i32 | Chromium | irregular | 3.000 | 3.000 | 2.900 | 2.900 | 2.900 | 2.950 | 3.000 | 3.300 |
| i32 | Chromium | scattered | 2.600 | 2.500 | 2.600 | 2.650 | 2.600 | 2.500 | 5.750 | 2.700 |
| i32 | Chromium | sparse | 2.950 | 2.600 | 2.650 | 2.850 | 2.800 | 2.800 | 3.200 | 3.100 |
| i32 | Chromium | islands | 1.850 | 1.600 | 1.500 | 1.650 | 1.600 | 1.700 | 2.300 | 2.100 |
| i32 | Chromium | switch | 1.800 | 1.700 | 1.800 | 1.750 | 1.750 | 1.700 | 2.300 | 2.050 |
| i32 | Chromium | pulse | 1.500 | 1.500 | 1.500 | 1.500 | 1.500 | 1.500 | 2.300 | 1.800 |
| i32 | Chromium | valid | 1.600 | 1.500 | 1.600 | 1.600 | 1.550 | 1.550 | 2.450 | 1.800 |
| i32 | Chromium | short | 2.200 | 2.150 | 2.200 | 2.200 | 2.200 | 2.200 | 2.500 | 2.550 |
| i32 | Chromium | bands | 1.800 | 2.600 | 1.800 | 1.800 | 1.800 | 2.100 | 2.900 | 2.000 |
| i64 | Node | irregular | 3.381 | 3.396 | 3.436 | 3.425 | 3.356 | 3.295 | 3.465 | 3.570 |
| i64 | Node | scattered | 2.611 | 2.499 | 2.521 | 2.567 | 2.518 | 2.567 | 5.601 | 2.557 |
| i64 | Node | sparse | 2.778 | 2.579 | 2.617 | 2.600 | 2.596 | 2.581 | 3.190 | 2.763 |
| i64 | Node | islands | 1.842 | 1.630 | 1.619 | 1.644 | 1.620 | 1.632 | 2.304 | 1.835 |
| i64 | Node | switch | 2.047 | 1.924 | 2.112 | 1.955 | 1.958 | 1.999 | 2.401 | 2.117 |
| i64 | Node | pulse | 1.656 | 1.733 | 1.737 | 1.670 | 1.672 | 1.615 | 2.475 | 1.687 |
| i64 | Node | valid | 1.623 | 1.635 | 1.623 | 1.618 | 1.552 | 1.634 | 2.352 | 1.568 |
| i64 | Node | short | 2.043 | 2.037 | 2.115 | 2.110 | 2.105 | 2.132 | 2.299 | 2.137 |
| i64 | Node | bands | 2.033 | 2.608 | 1.984 | 2.051 | 1.985 | 2.237 | 3.087 | 2.084 |
| i64 | Chromium | irregular | 3.100 | 3.100 | 3.300 | 3.150 | 2.950 | 2.900 | 3.000 | 3.350 |
| i64 | Chromium | scattered | 2.550 | 2.550 | 2.750 | 2.600 | 2.550 | 2.550 | 5.700 | 2.700 |
| i64 | Chromium | sparse | 2.800 | 2.700 | 2.650 | 2.600 | 2.700 | 2.600 | 3.200 | 3.000 |
| i64 | Chromium | islands | 1.900 | 1.700 | 2.100 | 1.800 | 1.700 | 1.700 | 2.550 | 2.150 |
| i64 | Chromium | switch | 2.050 | 2.150 | 2.350 | 2.000 | 2.100 | 2.050 | 2.600 | 2.350 |
| i64 | Chromium | pulse | 1.900 | 1.950 | 2.150 | 1.900 | 1.850 | 1.900 | 2.750 | 2.150 |
| i64 | Chromium | valid | 1.650 | 1.700 | 2.000 | 1.700 | 1.700 | 1.700 | 2.550 | 1.900 |
| i64 | Chromium | short | 2.100 | 2.050 | 2.650 | 2.200 | 2.200 | 2.150 | 2.300 | 2.500 |
| i64 | Chromium | bands | 2.200 | 3.000 | 2.500 | 2.250 | 2.150 | 2.550 | 3.550 | 2.500 |

### Tags run, forward order

| Width | Engine | Input | Prior | Repeat | Low | High | Bare | Split | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 2.935 | 2.871 | 2.883 | 2.838 | 2.827 | 2.834 | 2.969 | 2.960 |
| i32 | Node | sparse | 2.712 | 2.527 | 2.497 | 2.501 | 2.508 | 2.533 | 3.101 | 2.692 |
| i32 | Node | islands | 1.702 | 1.491 | 1.494 | 1.506 | 1.494 | 1.508 | 2.173 | 1.705 |
| i32 | Node | switch | 1.797 | 1.759 | 1.669 | 1.686 | 1.737 | 1.668 | 2.284 | 1.787 |
| i32 | Node | valid | 1.464 | 1.414 | 1.453 | 1.449 | 1.483 | 1.435 | 2.207 | 1.413 |
| i32 | Node | short | 1.985 | 2.096 | 2.074 | 2.020 | 2.097 | 2.060 | 2.260 | 1.967 |
| i32 | Node | intervals | 1.554 | 1.621 | 1.572 | 1.599 | 1.576 | 1.593 | 2.170 | 1.532 |
| i32 | Node | bands | 1.784 | 1.817 | 1.808 | 1.867 | 1.782 | 1.802 | 3.089 | 1.850 |
| i32 | Chromium | irregular | 3.350 | 2.950 | 2.950 | 3.050 | 3.050 | 2.800 | 3.050 | 3.050 |
| i32 | Chromium | sparse | 2.950 | 2.600 | 2.500 | 2.600 | 2.600 | 2.700 | 3.200 | 2.800 |
| i32 | Chromium | islands | 1.950 | 1.550 | 1.550 | 1.550 | 1.550 | 1.500 | 2.200 | 1.700 |
| i32 | Chromium | switch | 2.000 | 1.700 | 1.750 | 1.700 | 1.700 | 1.650 | 2.400 | 1.900 |
| i32 | Chromium | valid | 1.700 | 1.500 | 1.450 | 1.500 | 1.500 | 1.500 | 2.200 | 1.500 |
| i32 | Chromium | short | 2.300 | 2.100 | 2.050 | 2.000 | 2.000 | 2.050 | 2.300 | 2.100 |
| i32 | Chromium | intervals | 1.800 | 1.650 | 1.600 | 1.750 | 1.700 | 1.600 | 2.250 | 1.600 |
| i32 | Chromium | bands | 2.000 | 1.750 | 1.900 | 1.900 | 1.800 | 1.950 | 3.000 | 1.850 |
| i64 | Node | irregular | 3.025 | 2.885 | 2.868 | 2.878 | 2.897 | 2.890 | 2.942 | 3.048 |
| i64 | Node | sparse | 2.674 | 2.497 | 2.487 | 2.478 | 2.508 | 2.488 | 3.063 | 2.680 |
| i64 | Node | islands | 1.767 | 1.650 | 1.617 | 1.600 | 1.636 | 1.596 | 2.306 | 1.776 |
| i64 | Node | switch | 1.914 | 1.826 | 1.782 | 1.810 | 1.850 | 1.782 | 2.255 | 1.911 |
| i64 | Node | valid | 1.651 | 1.662 | 1.653 | 1.667 | 1.712 | 1.656 | 2.371 | 1.670 |
| i64 | Node | short | 2.024 | 2.183 | 2.223 | 2.146 | 2.234 | 2.206 | 2.474 | 2.117 |
| i64 | Node | intervals | 1.851 | 1.866 | 1.827 | 1.799 | 1.856 | 1.799 | 2.184 | 1.848 |
| i64 | Node | bands | 1.945 | 1.953 | 1.907 | 1.944 | 1.931 | 1.983 | 3.114 | 1.908 |
| i64 | Chromium | irregular | 3.000 | 2.900 | 2.900 | 2.900 | 2.900 | 2.900 | 3.000 | 3.300 |
| i64 | Chromium | sparse | 2.800 | 2.600 | 2.600 | 2.500 | 2.550 | 2.500 | 3.200 | 2.900 |
| i64 | Chromium | islands | 1.900 | 1.800 | 1.750 | 1.700 | 1.700 | 1.800 | 2.400 | 2.200 |
| i64 | Chromium | switch | 1.900 | 1.900 | 1.900 | 1.850 | 1.850 | 1.900 | 2.300 | 2.100 |
| i64 | Chromium | valid | 1.650 | 1.600 | 1.650 | 1.650 | 1.650 | 1.600 | 2.300 | 1.900 |
| i64 | Chromium | short | 2.000 | 2.100 | 2.000 | 2.000 | 2.000 | 2.000 | 2.200 | 2.400 |
| i64 | Chromium | intervals | 1.700 | 1.800 | 1.750 | 1.750 | 1.700 | 1.750 | 2.200 | 2.050 |
| i64 | Chromium | bands | 1.800 | 1.800 | 1.800 | 1.850 | 1.800 | 1.900 | 2.900 | 2.100 |

### Tags run, reverse order

| Width | Engine | Input | Prior | Repeat | Low | High | Bare | Split | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | irregular | 2.946 | 2.867 | 2.843 | 2.864 | 2.834 | 2.842 | 2.947 | 2.942 |
| i32 | Node | sparse | 2.699 | 2.488 | 2.522 | 2.491 | 2.510 | 2.495 | 3.063 | 2.712 |
| i32 | Node | islands | 1.719 | 1.514 | 1.513 | 1.511 | 1.515 | 1.510 | 2.192 | 1.719 |
| i32 | Node | switch | 1.703 | 1.655 | 1.625 | 1.642 | 1.651 | 1.637 | 2.230 | 1.702 |
| i32 | Node | valid | 1.405 | 1.401 | 1.403 | 1.404 | 1.405 | 1.406 | 2.140 | 1.402 |
| i32 | Node | short | 1.936 | 2.059 | 2.013 | 1.977 | 2.086 | 2.023 | 2.210 | 1.935 |
| i32 | Node | intervals | 1.540 | 1.614 | 1.569 | 1.604 | 1.583 | 1.582 | 2.145 | 1.538 |
| i32 | Node | bands | 1.696 | 1.696 | 1.695 | 1.697 | 1.697 | 1.692 | 2.793 | 1.701 |
| i32 | Chromium | irregular | 3.000 | 2.900 | 2.900 | 2.850 | 2.900 | 2.850 | 2.900 | 3.250 |
| i32 | Chromium | sparse | 2.900 | 2.600 | 2.550 | 2.700 | 2.700 | 2.550 | 3.550 | 3.000 |
| i32 | Chromium | islands | 1.800 | 1.600 | 1.500 | 1.600 | 1.600 | 1.550 | 2.250 | 2.000 |
| i32 | Chromium | switch | 1.850 | 1.800 | 1.700 | 1.750 | 1.800 | 1.750 | 2.400 | 2.050 |
| i32 | Chromium | valid | 1.500 | 1.500 | 1.500 | 1.550 | 1.500 | 1.500 | 2.400 | 1.700 |
| i32 | Chromium | short | 2.000 | 2.200 | 2.000 | 2.200 | 2.300 | 2.050 | 2.350 | 2.400 |
| i32 | Chromium | intervals | 1.650 | 1.650 | 1.700 | 1.600 | 1.600 | 1.650 | 2.250 | 1.900 |
| i32 | Chromium | bands | 1.800 | 1.850 | 1.900 | 1.800 | 1.900 | 1.800 | 2.950 | 2.050 |
| i64 | Node | irregular | 3.027 | 2.918 | 2.891 | 2.924 | 2.904 | 2.899 | 2.987 | 2.992 |
| i64 | Node | sparse | 2.702 | 2.494 | 2.496 | 2.515 | 2.480 | 2.484 | 3.098 | 2.666 |
| i64 | Node | islands | 1.802 | 1.608 | 1.656 | 1.619 | 1.634 | 1.626 | 2.332 | 1.777 |
| i64 | Node | switch | 1.912 | 1.870 | 1.788 | 1.788 | 1.877 | 1.784 | 2.221 | 1.923 |
| i64 | Node | valid | 1.551 | 1.566 | 1.531 | 1.534 | 1.552 | 1.525 | 2.320 | 1.523 |
| i64 | Node | short | 1.977 | 2.066 | 2.018 | 2.034 | 1.976 | 1.984 | 2.226 | 1.971 |
| i64 | Node | intervals | 1.842 | 1.842 | 1.856 | 1.823 | 1.814 | 1.846 | 2.251 | 1.818 |
| i64 | Node | bands | 1.898 | 1.882 | 1.851 | 1.893 | 1.895 | 1.927 | 3.045 | 1.904 |
| i64 | Chromium | irregular | 3.200 | 3.050 | 3.050 | 2.950 | 3.050 | 3.000 | 3.150 | 3.100 |
| i64 | Chromium | sparse | 2.800 | 2.550 | 2.600 | 2.700 | 2.600 | 2.600 | 3.200 | 2.850 |
| i64 | Chromium | islands | 1.900 | 1.700 | 1.700 | 2.000 | 1.700 | 1.800 | 2.400 | 1.850 |
| i64 | Chromium | switch | 1.900 | 1.900 | 2.000 | 2.000 | 1.900 | 1.800 | 2.300 | 2.000 |
| i64 | Chromium | valid | 1.700 | 1.700 | 1.700 | 1.900 | 1.650 | 1.650 | 2.550 | 1.700 |
| i64 | Chromium | short | 1.950 | 2.050 | 2.000 | 2.400 | 1.950 | 2.000 | 2.300 | 2.000 |
| i64 | Chromium | intervals | 1.700 | 1.900 | 1.800 | 1.750 | 1.700 | 1.700 | 2.150 | 1.750 |
| i64 | Chromium | bands | 1.850 | 1.850 | 1.800 | 1.850 | 1.800 | 1.900 | 3.000 | 1.850 |

### First run, forward order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | C reset | C tagged | C recent | Slop B | Prior B | C tagged B | C recent B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.502 | 1.517 | 2.396 | 2.423 | 5.707 | 2.243 | 3.117 | 2.916 | 1.781 | 1.784 | 1.540 | 1.638 | 1.796 | 1.805 | 1.479 | 1.473 | 1.776 | 1.815 |
| i32 | Node | edges | 1.840 | 1.924 | 2.522 | 2.528 | 5.931 | 2.425 | 3.191 | 2.994 | 1.916 | 2.163 | 1.955 | 2.021 | 2.172 | 2.168 | 1.836 | 1.827 | 2.175 | 2.163 |
| i32 | Node | scattered | 2.702 | 2.771 | 6.176 | 6.120 | 8.609 | 6.060 | 6.908 | 3.032 | 3.533 | 2.999 | 3.137 | 3.159 | 3.149 | 3.086 | 2.683 | 2.747 | 3.102 | 3.103 |
| i32 | Node | burst | 1.509 | 1.548 | 2.466 | 2.450 | 5.935 | 2.320 | 3.243 | 3.005 | 1.814 | 1.813 | 1.546 | 1.678 | 1.821 | 1.815 | 1.509 | 1.506 | 1.819 | 1.818 |
| i32 | Node | invalid | 0.479 | 0.476 | 1.330 | 1.335 | 1.745 | 1.197 | 1.905 | 2.931 | 1.269 | 1.350 | 0.482 | 0.492 | 0.488 | 0.494 | 0.468 | 0.472 | 0.491 | 0.495 |
| i32 | Node | pulse | 1.526 | 1.577 | 2.442 | 2.471 | 5.911 | 2.316 | 3.200 | 2.998 | 2.225 | 1.836 | 1.569 | 1.704 | 1.839 | 1.842 | 1.527 | 1.524 | 1.839 | 1.838 |
| i32 | Node | sparse | 2.665 | 2.973 | 3.417 | 3.439 | 6.568 | 3.246 | 4.581 | 2.981 | 3.695 | 3.143 | 3.222 | 3.223 | 3.314 | 3.104 | 2.671 | 2.858 | 3.256 | 3.099 |
| i32 | Node | above | 0.467 | 0.479 | 1.334 | 1.334 | 1.768 | 1.213 | 1.912 | 2.958 | 1.269 | 1.355 | 0.498 | 0.498 | 0.483 | 0.501 | 0.474 | 0.466 | 0.492 | 0.492 |
| i32 | Node | intervals | 1.725 | 1.832 | 2.318 | 2.365 | 3.723 | 2.311 | 2.838 | 3.259 | 1.947 | 2.910 | 2.880 | 2.124 | 2.002 | 1.904 | 1.715 | 1.656 | 2.029 | 1.928 |
| i32 | Node | short | 2.161 | 2.322 | 2.396 | 2.396 | 4.426 | 2.420 | 2.791 | 3.196 | 2.198 | 3.062 | 3.175 | 2.751 | 2.567 | 2.466 | 2.150 | 2.091 | 2.555 | 2.473 |
| i32 | Node | irregular | 3.019 | 3.437 | 3.270 | 3.257 | 4.793 | 3.151 | 3.919 | 3.276 | 3.513 | 3.231 | 3.364 | 3.424 | 3.397 | 3.304 | 3.024 | 3.146 | 3.414 | 3.294 |
| i32 | Node | islands | 1.588 | 1.841 | 2.423 | 2.468 | 5.907 | 2.311 | 3.769 | 2.997 | 1.900 | 2.092 | 1.938 | 2.036 | 2.143 | 1.902 | 1.590 | 1.807 | 2.142 | 1.902 |
| i32 | Node | switch | 1.727 | 1.994 | 2.403 | 2.403 | 3.768 | 2.401 | 2.950 | 3.251 | 2.024 | 2.896 | 2.920 | 2.271 | 2.160 | 1.968 | 1.743 | 1.827 | 2.156 | 1.967 |
| i32 | Node | bands | 1.820 | 1.858 | 3.212 | 3.185 | 6.368 | 3.006 | 5.121 | 3.005 | 2.236 | 2.208 | 1.953 | 2.037 | 2.155 | 2.249 | 1.818 | 1.827 | 2.155 | 2.238 |
| i32 | Node | drift | 2.328 | 2.287 | 4.354 | 4.357 | 7.267 | 4.175 | 5.669 | 3.005 | 2.783 | 2.577 | 2.500 | 2.567 | 2.620 | 2.778 | 2.335 | 2.255 | 2.619 | 2.745 |
| i32 | Chromium | valid | 1.600 | 1.600 | 2.500 | 2.500 | 5.700 | 2.300 | 3.450 | 3.100 | 2.000 | 2.000 | 1.700 | 1.850 | 2.000 | 1.900 | 1.600 | 1.550 | 2.000 | 1.900 |
| i32 | Chromium | edges | 2.000 | 1.900 | 2.700 | 2.650 | 6.200 | 2.550 | 3.650 | 3.100 | 2.100 | 2.350 | 2.150 | 2.200 | 2.400 | 2.300 | 2.000 | 1.900 | 2.400 | 2.300 |
| i32 | Chromium | scattered | 2.800 | 2.900 | 6.350 | 6.400 | 9.300 | 6.300 | 7.500 | 3.100 | 3.800 | 3.200 | 3.300 | 3.400 | 3.300 | 3.200 | 2.900 | 2.900 | 3.300 | 3.200 |
| i32 | Chromium | burst | 1.500 | 1.500 | 2.400 | 2.350 | 5.750 | 2.300 | 3.400 | 2.900 | 2.000 | 2.000 | 1.600 | 1.800 | 1.900 | 1.800 | 1.550 | 1.500 | 1.900 | 1.800 |
| i32 | Chromium | invalid | 0.500 | 0.500 | 1.300 | 1.300 | 1.700 | 1.100 | 1.800 | 2.800 | 1.200 | 0.900 | 0.500 | 0.400 | 0.500 | 0.500 | 0.400 | 0.400 | 0.500 | 0.500 |
| i32 | Chromium | pulse | 1.500 | 1.500 | 2.300 | 2.200 | 5.550 | 2.200 | 3.200 | 2.800 | 2.100 | 2.000 | 1.600 | 1.800 | 1.900 | 1.800 | 1.500 | 1.500 | 1.800 | 1.800 |
| i32 | Chromium | sparse | 2.600 | 2.750 | 3.250 | 3.250 | 6.300 | 3.100 | 4.300 | 2.800 | 3.600 | 3.050 | 3.200 | 3.200 | 3.200 | 3.000 | 2.600 | 2.750 | 3.300 | 2.950 |
| i32 | Chromium | above | 0.400 | 0.500 | 1.300 | 1.250 | 1.650 | 1.100 | 1.700 | 2.800 | 1.200 | 0.900 | 0.450 | 0.500 | 0.400 | 0.500 | 0.400 | 0.500 | 0.500 | 0.500 |
| i32 | Chromium | intervals | 1.600 | 1.600 | 2.200 | 2.200 | 3.500 | 2.200 | 2.700 | 3.100 | 1.900 | 2.700 | 2.700 | 2.000 | 1.900 | 1.900 | 1.600 | 1.600 | 1.900 | 1.900 |
| i32 | Chromium | short | 2.000 | 2.000 | 2.200 | 2.250 | 3.500 | 2.300 | 2.600 | 3.050 | 2.200 | 3.000 | 3.100 | 2.500 | 2.500 | 2.400 | 2.000 | 2.000 | 2.600 | 2.400 |
| i32 | Chromium | irregular | 2.900 | 3.100 | 3.100 | 3.100 | 4.650 | 3.000 | 3.800 | 3.100 | 3.400 | 3.150 | 3.300 | 3.300 | 3.350 | 3.250 | 3.000 | 3.150 | 3.400 | 3.200 |
| i32 | Chromium | islands | 1.500 | 1.750 | 2.300 | 2.250 | 5.600 | 2.100 | 3.200 | 2.800 | 2.000 | 2.200 | 1.900 | 2.100 | 2.100 | 1.800 | 1.600 | 1.700 | 2.100 | 1.800 |
| i32 | Chromium | switch | 1.700 | 1.800 | 2.300 | 2.300 | 3.600 | 2.350 | 2.850 | 3.100 | 2.000 | 2.800 | 2.900 | 2.150 | 2.100 | 2.000 | 1.700 | 1.800 | 2.100 | 1.900 |
| i32 | Chromium | bands | 1.700 | 1.800 | 3.050 | 3.000 | 6.100 | 2.800 | 4.800 | 2.900 | 2.200 | 2.100 | 2.000 | 2.150 | 2.200 | 2.000 | 1.800 | 1.800 | 2.200 | 2.000 |
| i32 | Chromium | drift | 2.300 | 2.200 | 4.100 | 4.050 | 6.900 | 3.900 | 5.550 | 2.900 | 2.700 | 2.500 | 2.400 | 2.600 | 2.600 | 2.600 | 2.250 | 2.200 | 2.600 | 2.600 |
| i32 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 2.500 | 3.000 | 6.000 | 6.000 | 9.000 | 6.000 | 7.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 |
| i32 | Firefox | burst | 1.000 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 1.000 | 2.000 |
| i32 | Firefox | invalid | 0.000 | 0.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | Firefox | pulse | 1.000 | 2.000 | 3.500 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.500 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | Firefox | above | 0.000 | 0.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | 0.000 | 0.500 |
| i32 | Firefox | intervals | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | short | 2.000 | 2.000 | 2.500 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i32 | Firefox | irregular | 3.000 | 3.000 | 3.500 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i32 | Firefox | islands | 1.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.000 |
| i32 | Firefox | switch | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | bands | 2.000 | 1.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 |
| i32 | Firefox | drift | 2.000 | 2.000 | 5.000 | 5.000 | 7.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i32 | WebKit | valid | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | edges | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.500 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 6.000 | 6.000 | 8.000 | 7.000 | 8.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 |
| i32 | WebKit | burst | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | sparse | 3.000 | 4.000 | 4.000 | 4.000 | 5.500 | 4.000 | 6.000 | 5.000 | 5.500 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.500 | 4.500 | 5.000 | 5.000 |
| i32 | WebKit | above | 1.000 | 1.000 | 2.500 | 2.500 | 3.000 | 2.000 | 4.000 | 5.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | intervals | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | short | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.500 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | irregular | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 5.000 | 5.000 |
| i32 | WebKit | islands | 2.000 | 3.000 | 4.000 | 3.500 | 5.000 | 4.000 | 5.000 | 5.000 | 4.500 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | switch | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | bands | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | drift | 3.500 | 3.000 | 5.000 | 5.000 | 7.000 | 5.500 | 7.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 |
| i64 | Node | valid | 1.550 | 1.598 | 2.338 | 2.328 | 4.925 | 2.316 | 3.045 | 2.903 | 1.974 | 1.871 | 1.734 | 1.885 | 1.878 | 1.855 | 1.574 | 1.561 | 1.889 | 1.862 |
| i64 | Node | edges | 1.829 | 1.911 | 2.477 | 2.488 | 4.970 | 2.376 | 3.099 | 2.900 | 2.060 | 2.147 | 2.103 | 2.158 | 2.158 | 2.198 | 1.827 | 1.808 | 2.164 | 2.176 |
| i64 | Node | scattered | 2.494 | 2.586 | 5.556 | 5.533 | 7.857 | 5.655 | 6.804 | 2.935 | 3.451 | 2.931 | 3.090 | 3.016 | 2.976 | 2.985 | 2.503 | 2.558 | 2.974 | 2.984 |
| i64 | Node | burst | 1.538 | 1.633 | 2.333 | 2.328 | 4.879 | 2.297 | 3.116 | 2.923 | 1.979 | 1.850 | 1.758 | 1.873 | 1.868 | 1.853 | 1.537 | 1.540 | 1.862 | 1.859 |
| i64 | Node | invalid | 1.042 | 1.048 | 1.484 | 1.482 | 1.812 | 1.388 | 2.097 | 2.861 | 2.283 | 1.370 | 1.052 | 1.070 | 1.074 | 1.068 | 1.058 | 1.051 | 1.068 | 1.063 |
| i64 | Node | pulse | 1.562 | 1.650 | 2.327 | 2.324 | 4.884 | 2.289 | 3.297 | 2.879 | 2.082 | 1.865 | 1.756 | 1.869 | 1.883 | 1.895 | 1.561 | 1.560 | 1.888 | 1.885 |
| i64 | Node | sparse | 2.490 | 2.801 | 3.072 | 3.105 | 5.675 | 3.082 | 4.384 | 2.897 | 3.644 | 3.131 | 3.192 | 3.158 | 3.170 | 2.985 | 2.497 | 2.699 | 3.151 | 3.011 |
| i64 | Node | above | 1.138 | 1.117 | 1.535 | 1.536 | 1.893 | 1.447 | 2.143 | 2.876 | 2.307 | 1.420 | 1.183 | 1.192 | 1.156 | 1.181 | 1.152 | 1.166 | 1.156 | 1.135 |
| i64 | Node | intervals | 1.741 | 1.828 | 2.268 | 2.268 | 3.254 | 2.142 | 2.749 | 3.141 | 2.114 | 2.806 | 2.850 | 1.925 | 1.962 | 1.902 | 1.761 | 1.745 | 1.953 | 1.891 |
| i64 | Node | short | 1.961 | 2.223 | 2.331 | 2.336 | 3.808 | 2.209 | 2.714 | 3.053 | 2.312 | 3.019 | 3.103 | 2.244 | 2.331 | 2.266 | 1.963 | 1.956 | 2.348 | 2.257 |
| i64 | Node | irregular | 2.889 | 3.219 | 3.006 | 3.005 | 4.384 | 2.945 | 3.664 | 3.104 | 3.339 | 3.153 | 3.251 | 3.288 | 3.313 | 3.107 | 2.877 | 3.007 | 3.313 | 3.133 |
| i64 | Node | islands | 1.600 | 1.822 | 2.331 | 2.319 | 4.899 | 2.292 | 3.080 | 2.876 | 2.019 | 2.112 | 2.069 | 2.141 | 2.134 | 1.917 | 1.595 | 1.774 | 2.147 | 1.920 |
| i64 | Node | switch | 1.757 | 1.963 | 2.337 | 2.358 | 3.356 | 2.216 | 2.792 | 3.127 | 2.183 | 2.832 | 2.867 | 2.073 | 2.086 | 1.927 | 1.772 | 1.880 | 2.100 | 1.947 |
| i64 | Node | bands | 1.808 | 1.876 | 2.949 | 2.936 | 5.501 | 2.969 | 4.726 | 2.925 | 2.383 | 2.244 | 2.096 | 2.178 | 2.186 | 2.247 | 1.822 | 1.812 | 2.179 | 2.249 |
| i64 | Node | drift | 2.222 | 2.216 | 3.916 | 3.919 | 6.386 | 3.993 | 5.320 | 2.937 | 2.799 | 2.553 | 2.576 | 2.582 | 2.571 | 2.700 | 2.234 | 2.162 | 2.572 | 2.698 |
| i64 | Chromium | valid | 1.550 | 1.600 | 2.400 | 2.400 | 5.000 | 2.300 | 3.300 | 3.000 | 2.200 | 1.900 | 1.800 | 1.800 | 2.100 | 2.000 | 1.600 | 1.500 | 2.100 | 2.000 |
| i64 | Chromium | edges | 1.900 | 1.900 | 2.500 | 2.500 | 5.000 | 2.400 | 3.350 | 3.000 | 2.150 | 2.200 | 2.200 | 2.200 | 2.400 | 2.300 | 1.900 | 1.900 | 2.400 | 2.300 |
| i64 | Chromium | scattered | 2.500 | 2.600 | 5.600 | 5.600 | 7.900 | 5.600 | 7.000 | 3.000 | 3.500 | 3.000 | 3.150 | 3.100 | 3.200 | 3.100 | 2.600 | 2.600 | 3.150 | 3.100 |
| i64 | Chromium | burst | 1.600 | 1.600 | 2.350 | 2.400 | 4.900 | 2.300 | 3.300 | 2.900 | 2.400 | 1.900 | 1.800 | 1.800 | 2.100 | 2.000 | 1.550 | 1.500 | 2.100 | 2.000 |
| i64 | Chromium | invalid | 1.100 | 1.100 | 1.500 | 1.500 | 1.800 | 1.400 | 1.900 | 2.900 | 1.500 | 1.300 | 1.100 | 1.100 | 1.100 | 1.100 | 1.000 | 1.100 | 1.100 | 1.100 |
| i64 | Chromium | pulse | 1.600 | 1.600 | 2.350 | 2.400 | 4.900 | 2.300 | 3.300 | 2.900 | 2.250 | 1.900 | 1.800 | 1.900 | 2.100 | 2.000 | 1.600 | 1.600 | 2.100 | 2.000 |
| i64 | Chromium | sparse | 2.500 | 2.700 | 3.100 | 3.100 | 5.700 | 3.100 | 4.200 | 2.900 | 3.700 | 3.200 | 3.200 | 3.200 | 3.350 | 3.000 | 2.450 | 2.700 | 3.300 | 3.100 |
| i64 | Chromium | above | 1.000 | 1.000 | 1.500 | 1.500 | 1.850 | 1.400 | 2.000 | 2.800 | 1.500 | 1.300 | 1.100 | 1.100 | 1.100 | 1.100 | 1.050 | 1.100 | 1.100 | 1.000 |
| i64 | Chromium | intervals | 1.750 | 1.750 | 2.300 | 2.300 | 3.200 | 2.200 | 2.700 | 3.100 | 2.150 | 2.800 | 2.900 | 1.900 | 2.100 | 2.000 | 1.700 | 1.700 | 2.050 | 2.000 |
| i64 | Chromium | short | 1.950 | 2.000 | 2.300 | 2.350 | 3.200 | 2.200 | 2.700 | 3.050 | 2.350 | 3.000 | 3.100 | 2.300 | 2.500 | 2.400 | 2.000 | 2.000 | 2.400 | 2.400 |
| i64 | Chromium | irregular | 2.850 | 3.000 | 3.000 | 3.000 | 4.300 | 2.900 | 3.700 | 3.100 | 3.400 | 3.200 | 3.300 | 3.300 | 3.450 | 3.200 | 2.850 | 3.000 | 3.500 | 3.200 |
| i64 | Chromium | islands | 1.600 | 1.800 | 2.300 | 2.350 | 4.900 | 2.300 | 3.200 | 2.900 | 2.300 | 2.100 | 2.100 | 2.100 | 2.400 | 2.100 | 1.600 | 1.800 | 2.350 | 2.050 |
| i64 | Chromium | switch | 1.800 | 1.900 | 2.400 | 2.400 | 3.400 | 2.300 | 2.800 | 3.150 | 2.250 | 2.900 | 2.900 | 2.100 | 2.200 | 2.050 | 1.850 | 1.900 | 2.200 | 2.100 |
| i64 | Chromium | bands | 1.900 | 1.900 | 3.000 | 3.000 | 5.500 | 3.000 | 4.600 | 2.950 | 2.400 | 2.200 | 2.200 | 2.200 | 2.400 | 2.300 | 1.900 | 1.900 | 2.400 | 2.300 |
| i64 | Chromium | drift | 2.200 | 2.200 | 4.000 | 4.000 | 6.500 | 4.000 | 5.350 | 3.000 | 2.900 | 2.600 | 2.600 | 2.600 | 2.800 | 2.750 | 2.200 | 2.200 | 2.800 | 2.800 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 4.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 2.500 | 3.000 | 6.000 | 7.000 | 9.500 | 7.000 | 8.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | burst | 2.000 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 3.000 | 4.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 8.000 | 4.000 | 5.000 | 3.500 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 |
| i64 | Firefox | above | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 3.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 |
| i64 | Firefox | intervals | 2.000 | 2.000 | 6.500 | 6.000 | 5.000 | 3.000 | 3.000 | 4.000 | 2.000 | 4.000 | 3.500 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | short | 2.000 | 2.000 | 9.000 | 9.000 | 5.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 3.000 |
| i64 | Firefox | irregular | 3.000 | 3.000 | 6.000 | 6.000 | 6.000 | 4.000 | 5.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 |
| i64 | Firefox | islands | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.500 | 3.000 | 2.500 |
| i64 | Firefox | switch | 2.000 | 2.000 | 7.000 | 7.000 | 6.000 | 3.000 | 4.000 | 4.000 | 2.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | Firefox | bands | 2.000 | 2.000 | 5.000 | 5.000 | 8.000 | 5.000 | 6.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | Firefox | drift | 2.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | valid | 3.000 | 2.500 | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.500 | 4.000 | 6.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 3.000 | 4.000 | 4.500 |
| i64 | WebKit | scattered | 3.500 | 4.000 | 7.000 | 7.000 | 9.000 | 6.500 | 9.000 | 5.000 | 6.000 | 6.000 | 5.500 | 5.500 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| i64 | WebKit | burst | 2.000 | 2.500 | 4.000 | 4.000 | 6.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 6.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 3.500 | 4.000 | 5.000 |
| i64 | WebKit | sparse | 4.000 | 4.000 | 5.000 | 5.000 | 7.000 | 5.000 | 7.000 | 5.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 5.000 | 5.000 | 6.000 | 6.000 |
| i64 | WebKit | above | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | intervals | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 |
| i64 | WebKit | short | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| i64 | WebKit | irregular | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 |
| i64 | WebKit | islands | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | switch | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 5.000 | 4.500 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | bands | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 4.000 | 4.000 |
| i64 | WebKit | drift | 3.000 | 3.000 | 5.000 | 5.000 | 6.000 | 5.000 | 7.000 | 5.000 | 4.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 |

### First run, reverse order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | C reset | C tagged | C recent | Slop B | Prior B | C tagged B | C recent B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.419 | 1.421 | 2.277 | 2.316 | 5.526 | 2.166 | 3.645 | 2.815 | 1.700 | 1.697 | 1.446 | 1.578 | 1.708 | 1.704 | 1.413 | 1.417 | 1.703 | 1.715 |
| i32 | Node | edges | 1.728 | 1.725 | 2.430 | 2.416 | 5.538 | 2.280 | 4.193 | 2.834 | 1.779 | 2.022 | 1.869 | 1.916 | 2.046 | 2.041 | 1.718 | 1.717 | 2.064 | 2.041 |
| i32 | Node | scattered | 2.542 | 2.581 | 5.846 | 5.827 | 7.956 | 5.725 | 6.547 | 2.846 | 3.328 | 2.787 | 2.961 | 2.968 | 2.955 | 2.938 | 2.537 | 2.593 | 2.952 | 2.959 |
| i32 | Node | burst | 1.414 | 1.419 | 2.240 | 2.274 | 5.496 | 2.166 | 3.001 | 2.826 | 1.707 | 1.711 | 1.454 | 1.591 | 1.704 | 1.712 | 1.419 | 1.416 | 1.721 | 1.706 |
| i32 | Node | invalid | 0.466 | 0.467 | 1.255 | 1.257 | 1.637 | 1.138 | 1.772 | 2.752 | 1.200 | 1.260 | 0.476 | 0.487 | 0.488 | 0.485 | 0.462 | 0.457 | 0.482 | 0.488 |
| i32 | Node | pulse | 1.439 | 1.435 | 2.276 | 2.259 | 5.541 | 2.188 | 3.077 | 2.818 | 1.870 | 1.733 | 1.477 | 1.603 | 1.727 | 1.728 | 1.442 | 1.441 | 1.745 | 1.734 |
| i32 | Node | sparse | 2.498 | 2.691 | 3.262 | 3.249 | 5.677 | 3.050 | 4.620 | 2.821 | 3.502 | 2.994 | 3.056 | 3.044 | 3.102 | 2.917 | 2.527 | 2.711 | 3.103 | 2.922 |
| i32 | Node | above | 0.448 | 0.454 | 1.262 | 1.267 | 1.638 | 1.146 | 1.787 | 2.751 | 1.204 | 1.249 | 0.478 | 0.480 | 0.477 | 0.486 | 0.461 | 0.453 | 0.471 | 0.479 |
| i32 | Node | intervals | 1.614 | 1.553 | 2.168 | 2.172 | 3.424 | 2.182 | 2.678 | 3.055 | 1.836 | 2.695 | 2.731 | 2.006 | 1.877 | 1.771 | 1.603 | 1.552 | 1.871 | 1.778 |
| i32 | Node | short | 2.019 | 1.976 | 2.253 | 2.250 | 3.484 | 2.273 | 2.630 | 3.033 | 2.115 | 2.956 | 3.056 | 2.575 | 2.397 | 2.342 | 2.025 | 1.986 | 2.415 | 2.370 |
| i32 | Node | irregular | 2.888 | 3.029 | 3.080 | 3.153 | 4.482 | 3.033 | 3.709 | 3.095 | 3.197 | 3.085 | 3.191 | 3.262 | 3.259 | 3.144 | 2.876 | 2.973 | 3.266 | 3.171 |
| i32 | Node | islands | 1.552 | 1.755 | 2.397 | 2.405 | 5.746 | 2.292 | 3.779 | 2.929 | 1.859 | 2.060 | 1.940 | 2.027 | 2.092 | 1.859 | 1.574 | 1.767 | 2.090 | 1.856 |
| i32 | Node | switch | 1.653 | 1.750 | 2.290 | 2.315 | 3.544 | 2.332 | 2.760 | 3.113 | 1.947 | 2.764 | 2.837 | 2.197 | 2.089 | 1.891 | 1.651 | 1.756 | 2.090 | 1.884 |
| i32 | Node | bands | 1.733 | 1.726 | 3.084 | 3.059 | 5.926 | 2.847 | 4.624 | 2.855 | 2.147 | 2.081 | 1.867 | 1.964 | 2.064 | 2.125 | 1.736 | 1.720 | 2.063 | 2.142 |
| i32 | Node | drift | 2.211 | 2.125 | 4.096 | 4.106 | 6.693 | 3.925 | 5.446 | 2.833 | 2.613 | 2.432 | 2.385 | 2.417 | 2.484 | 2.601 | 2.224 | 2.144 | 2.475 | 2.610 |
| i32 | Chromium | valid | 1.500 | 1.500 | 2.300 | 2.300 | 5.600 | 2.200 | 3.450 | 2.800 | 1.900 | 1.900 | 1.600 | 1.700 | 1.850 | 1.700 | 1.500 | 1.500 | 1.900 | 1.700 |
| i32 | Chromium | edges | 1.800 | 1.800 | 2.400 | 2.450 | 5.600 | 2.300 | 3.400 | 2.900 | 2.000 | 2.150 | 2.000 | 2.100 | 2.200 | 2.100 | 1.800 | 1.800 | 2.200 | 2.000 |
| i32 | Chromium | scattered | 2.600 | 2.650 | 5.900 | 5.900 | 8.400 | 5.800 | 7.000 | 2.900 | 3.400 | 2.900 | 3.000 | 3.100 | 3.000 | 3.000 | 2.600 | 2.700 | 3.000 | 3.000 |
| i32 | Chromium | burst | 1.600 | 1.600 | 2.500 | 2.400 | 5.900 | 2.300 | 3.500 | 3.050 | 2.000 | 2.000 | 1.700 | 1.800 | 2.000 | 1.900 | 1.600 | 1.550 | 2.000 | 1.800 |
| i32 | Chromium | invalid | 0.500 | 0.500 | 1.300 | 1.300 | 1.750 | 1.200 | 1.800 | 2.900 | 1.300 | 0.950 | 0.450 | 0.500 | 0.450 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 |
| i32 | Chromium | pulse | 1.500 | 1.500 | 2.300 | 2.400 | 5.600 | 2.200 | 3.300 | 2.900 | 2.100 | 1.900 | 1.650 | 1.800 | 1.900 | 1.800 | 1.600 | 1.500 | 1.900 | 1.800 |
| i32 | Chromium | sparse | 2.650 | 2.800 | 3.300 | 3.300 | 6.400 | 3.100 | 4.550 | 2.900 | 3.600 | 3.100 | 3.200 | 3.200 | 3.300 | 2.900 | 2.600 | 2.700 | 3.300 | 3.000 |
| i32 | Chromium | above | 0.500 | 0.400 | 1.300 | 1.300 | 1.700 | 1.100 | 1.800 | 2.800 | 1.200 | 0.900 | 0.500 | 0.500 | 0.500 | 0.400 | 0.500 | 0.400 | 0.500 | 0.400 |
| i32 | Chromium | intervals | 1.650 | 1.700 | 2.200 | 2.200 | 3.600 | 2.200 | 2.600 | 3.100 | 2.000 | 2.800 | 2.800 | 2.000 | 2.000 | 1.900 | 1.650 | 1.700 | 1.900 | 1.900 |
| i32 | Chromium | short | 2.100 | 2.100 | 2.350 | 2.300 | 3.700 | 2.300 | 2.700 | 3.100 | 2.200 | 3.050 | 3.300 | 2.500 | 2.600 | 2.400 | 2.100 | 2.100 | 2.600 | 2.450 |
| i32 | Chromium | irregular | 3.000 | 3.100 | 3.100 | 3.150 | 4.750 | 3.100 | 3.800 | 3.200 | 3.400 | 3.300 | 3.350 | 3.400 | 3.400 | 3.300 | 3.000 | 3.100 | 3.400 | 3.250 |
| i32 | Chromium | islands | 1.600 | 1.800 | 2.400 | 2.300 | 5.800 | 2.250 | 3.400 | 2.950 | 2.100 | 2.200 | 2.000 | 2.100 | 2.200 | 1.900 | 1.600 | 1.800 | 2.200 | 1.900 |
| i32 | Chromium | switch | 1.800 | 1.900 | 2.450 | 2.400 | 3.900 | 2.400 | 3.000 | 3.300 | 2.100 | 2.900 | 3.000 | 2.300 | 2.200 | 2.000 | 1.800 | 1.900 | 2.200 | 2.050 |
| i32 | Chromium | bands | 1.800 | 1.800 | 3.100 | 3.100 | 6.100 | 2.900 | 4.450 | 2.850 | 2.200 | 2.100 | 2.000 | 2.100 | 2.250 | 2.200 | 1.800 | 1.800 | 2.200 | 2.100 |
| i32 | Chromium | drift | 2.300 | 2.300 | 4.200 | 4.300 | 7.400 | 4.200 | 5.600 | 3.000 | 2.900 | 2.700 | 2.600 | 2.700 | 2.700 | 2.750 | 2.400 | 2.300 | 2.700 | 2.750 |
| i32 | Firefox | valid | 1.500 | 2.000 | 3.000 | 4.000 | 6.500 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 3.000 | 6.000 | 6.000 | 9.000 | 7.000 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i32 | Firefox | burst | 1.000 | 1.500 | 4.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 1.500 | 2.000 |
| i32 | Firefox | invalid | 0.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.000 | 1.000 | 0.500 | 0.000 | 0.000 | 1.000 |
| i32 | Firefox | pulse | 1.500 | 1.500 | 3.000 | 3.000 | 6.000 | 3.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.500 | 4.000 | 3.000 | 2.000 | 3.000 | 3.500 | 3.000 |
| i32 | Firefox | above | 0.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 0.000 | 0.500 | 0.000 | 1.000 | 0.000 | 0.000 | 1.000 | 1.000 |
| i32 | Firefox | intervals | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | short | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 | 3.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i32 | Firefox | irregular | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 3.500 | 3.500 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 |
| i32 | Firefox | islands | 1.000 | 2.000 | 3.000 | 3.000 | 6.500 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | switch | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 2.000 | 3.000 | 4.000 | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | bands | 2.000 | 2.000 | 5.000 | 4.000 | 8.000 | 4.000 | 5.000 | 3.000 | 2.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i32 | Firefox | drift | 3.000 | 2.500 | 6.000 | 6.000 | 9.000 | 5.500 | 7.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 |
| i32 | WebKit | edges | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 |
| i32 | WebKit | scattered | 4.000 | 5.000 | 9.000 | 9.000 | 12.000 | 9.000 | 9.000 | 5.000 | 6.000 | 6.000 | 6.000 | 6.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 |
| i32 | WebKit | burst | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 4.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | invalid | 1.000 | 1.000 | 3.000 | 2.000 | 3.500 | 3.000 | 3.000 | 5.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | pulse | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | sparse | 4.000 | 5.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 |
| i32 | WebKit | above | 1.000 | 1.000 | 2.000 | 2.000 | 4.000 | 3.000 | 3.000 | 5.000 | 1.500 | 2.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 |
| i32 | WebKit | intervals | 3.000 | 3.000 | 4.000 | 4.000 | 6.500 | 4.000 | 4.500 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i32 | WebKit | short | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 |
| i32 | WebKit | irregular | 4.000 | 4.000 | 5.000 | 5.000 | 7.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 |
| i32 | WebKit | islands | 3.500 | 4.000 | 5.500 | 6.000 | 9.000 | 5.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 |
| i32 | WebKit | switch | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 |
| i32 | WebKit | bands | 3.000 | 3.500 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 |
| i32 | WebKit | drift | 4.000 | 4.000 | 7.000 | 6.000 | 10.000 | 6.000 | 7.000 | 5.000 | 5.000 | 4.500 | 4.000 | 4.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | Node | valid | 1.551 | 1.556 | 2.370 | 2.363 | 4.925 | 2.339 | 3.094 | 2.915 | 2.018 | 1.889 | 1.791 | 1.954 | 1.912 | 1.882 | 1.610 | 1.544 | 1.908 | 1.905 |
| i64 | Node | edges | 1.861 | 1.836 | 2.560 | 2.524 | 5.010 | 2.423 | 3.469 | 2.977 | 2.111 | 2.167 | 2.146 | 2.182 | 2.263 | 2.217 | 1.856 | 1.863 | 2.167 | 2.184 |
| i64 | Node | scattered | 2.536 | 2.598 | 5.613 | 5.544 | 7.816 | 5.651 | 6.844 | 2.968 | 3.454 | 2.984 | 3.116 | 2.999 | 3.013 | 3.085 | 2.529 | 2.542 | 3.035 | 2.967 |
| i64 | Node | burst | 1.581 | 1.581 | 2.352 | 2.382 | 4.920 | 2.340 | 3.713 | 2.956 | 1.997 | 1.913 | 1.762 | 1.923 | 1.922 | 1.942 | 1.546 | 1.594 | 1.893 | 1.924 |
| i64 | Node | invalid | 1.143 | 1.135 | 1.521 | 1.572 | 1.858 | 1.400 | 2.128 | 2.842 | 2.266 | 1.385 | 1.098 | 1.090 | 1.100 | 1.098 | 1.125 | 1.138 | 1.139 | 1.096 |
| i64 | Node | pulse | 1.606 | 1.584 | 2.388 | 2.394 | 4.949 | 2.341 | 3.134 | 2.956 | 2.124 | 1.911 | 1.820 | 1.909 | 1.900 | 1.874 | 1.598 | 1.606 | 1.948 | 1.920 |
| i64 | Node | sparse | 2.535 | 2.790 | 3.150 | 3.159 | 5.773 | 3.188 | 4.365 | 2.920 | 3.686 | 3.204 | 3.260 | 3.195 | 3.228 | 3.053 | 2.549 | 2.742 | 3.237 | 3.041 |
| i64 | Node | above | 1.081 | 1.080 | 1.556 | 1.509 | 1.880 | 1.447 | 2.131 | 2.863 | 2.263 | 1.419 | 1.074 | 1.070 | 1.093 | 1.123 | 1.120 | 1.092 | 1.101 | 1.076 |
| i64 | Node | intervals | 1.761 | 1.865 | 2.340 | 2.326 | 3.320 | 2.177 | 2.793 | 3.166 | 2.213 | 2.936 | 2.904 | 1.963 | 1.997 | 2.013 | 1.795 | 1.762 | 2.003 | 1.936 |
| i64 | Node | short | 2.036 | 2.023 | 2.381 | 2.399 | 3.293 | 2.263 | 2.779 | 3.123 | 2.360 | 2.998 | 3.238 | 2.301 | 2.400 | 2.292 | 2.014 | 1.982 | 2.358 | 2.300 |
| i64 | Node | irregular | 2.982 | 3.141 | 3.140 | 3.128 | 4.407 | 3.039 | 3.809 | 3.211 | 3.399 | 3.265 | 3.367 | 3.368 | 3.449 | 3.224 | 2.985 | 3.142 | 3.421 | 3.230 |
| i64 | Node | islands | 1.659 | 1.878 | 2.424 | 2.407 | 5.077 | 2.405 | 3.430 | 2.978 | 2.126 | 2.170 | 2.135 | 2.182 | 2.243 | 1.986 | 1.662 | 1.880 | 2.224 | 1.989 |
| i64 | Node | switch | 1.844 | 1.948 | 2.408 | 2.415 | 3.494 | 2.288 | 2.840 | 3.209 | 2.262 | 2.932 | 2.938 | 2.159 | 2.208 | 2.014 | 1.851 | 1.942 | 2.161 | 2.019 |
| i64 | Node | bands | 1.917 | 1.871 | 3.052 | 3.005 | 5.635 | 3.025 | 4.373 | 2.968 | 2.407 | 2.286 | 2.164 | 2.224 | 2.243 | 2.299 | 1.863 | 1.853 | 2.240 | 2.306 |
| i64 | Node | drift | 2.329 | 2.256 | 4.110 | 4.087 | 6.569 | 4.144 | 5.623 | 3.024 | 2.898 | 2.659 | 2.658 | 2.700 | 2.660 | 2.779 | 2.330 | 2.293 | 2.663 | 2.834 |
| i64 | Chromium | valid | 1.800 | 1.800 | 2.700 | 2.600 | 5.550 | 2.550 | 3.600 | 3.200 | 2.400 | 2.100 | 2.000 | 2.100 | 2.400 | 2.200 | 1.800 | 2.100 | 2.400 | 2.300 |
| i64 | Chromium | edges | 2.000 | 2.000 | 2.600 | 2.750 | 5.200 | 2.500 | 3.500 | 3.050 | 2.200 | 2.400 | 2.300 | 2.300 | 2.600 | 2.450 | 2.000 | 2.300 | 2.500 | 2.500 |
| i64 | Chromium | scattered | 2.650 | 2.700 | 5.900 | 6.000 | 8.300 | 5.850 | 7.350 | 3.050 | 3.600 | 3.100 | 3.300 | 3.200 | 3.300 | 3.200 | 2.600 | 2.700 | 3.200 | 3.200 |
| i64 | Chromium | burst | 1.600 | 1.700 | 2.400 | 2.450 | 5.150 | 2.500 | 3.400 | 3.000 | 2.300 | 2.000 | 1.900 | 1.900 | 2.200 | 2.100 | 1.700 | 1.900 | 2.200 | 2.100 |
| i64 | Chromium | invalid | 1.150 | 1.100 | 1.600 | 1.600 | 2.000 | 1.500 | 2.100 | 3.000 | 1.600 | 1.400 | 1.100 | 1.100 | 1.200 | 1.150 | 1.100 | 1.150 | 1.150 | 1.100 |
| i64 | Chromium | pulse | 1.700 | 1.700 | 2.500 | 2.500 | 5.200 | 2.500 | 3.500 | 3.000 | 2.300 | 2.000 | 1.900 | 1.950 | 2.250 | 2.100 | 1.700 | 2.000 | 2.300 | 2.200 |
| i64 | Chromium | sparse | 2.700 | 2.900 | 3.300 | 3.300 | 6.100 | 3.300 | 4.500 | 3.100 | 4.000 | 3.350 | 3.550 | 3.450 | 3.600 | 3.300 | 2.700 | 3.100 | 3.600 | 3.300 |
| i64 | Chromium | above | 1.200 | 1.200 | 1.650 | 1.600 | 2.000 | 1.550 | 2.100 | 3.000 | 1.650 | 1.400 | 1.200 | 1.200 | 1.200 | 1.200 | 1.200 | 1.200 | 1.200 | 1.200 |
| i64 | Chromium | intervals | 1.900 | 1.900 | 2.450 | 2.500 | 3.500 | 2.300 | 2.900 | 3.400 | 2.350 | 3.050 | 3.100 | 2.100 | 2.200 | 2.200 | 1.950 | 2.100 | 2.200 | 2.200 |
| i64 | Chromium | short | 2.100 | 2.100 | 2.500 | 2.500 | 3.450 | 2.400 | 2.800 | 3.250 | 2.500 | 3.200 | 3.300 | 2.400 | 2.600 | 2.500 | 2.100 | 2.500 | 2.600 | 2.500 |
| i64 | Chromium | irregular | 3.000 | 3.200 | 3.200 | 3.200 | 4.500 | 3.100 | 3.900 | 3.300 | 3.500 | 3.300 | 3.500 | 3.400 | 3.600 | 3.300 | 3.000 | 3.400 | 3.600 | 3.400 |
| i64 | Chromium | islands | 1.700 | 1.900 | 2.400 | 2.450 | 5.150 | 2.400 | 3.400 | 3.000 | 2.500 | 2.300 | 2.200 | 2.300 | 2.500 | 2.200 | 1.700 | 2.100 | 2.500 | 2.200 |
| i64 | Chromium | switch | 1.900 | 2.000 | 2.400 | 2.400 | 3.500 | 2.300 | 2.850 | 3.200 | 2.300 | 3.000 | 3.000 | 2.200 | 2.300 | 2.100 | 1.800 | 2.150 | 2.300 | 2.100 |
| i64 | Chromium | bands | 1.900 | 1.950 | 3.000 | 3.050 | 5.600 | 3.000 | 4.700 | 3.000 | 2.450 | 2.300 | 2.200 | 2.300 | 2.400 | 2.350 | 1.900 | 2.100 | 2.450 | 2.300 |
| i64 | Chromium | drift | 2.300 | 2.300 | 4.150 | 4.100 | 6.600 | 4.100 | 5.700 | 3.050 | 3.000 | 2.700 | 2.700 | 2.700 | 2.900 | 2.800 | 2.400 | 2.400 | 2.900 | 2.800 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 6.500 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 7.000 | 6.000 | 9.000 | 7.000 | 7.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 | 2.500 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 3.000 | 5.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 8.000 | 4.000 | 5.000 | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | intervals | 2.000 | 1.500 | 6.000 | 6.000 | 5.000 | 3.000 | 3.500 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | short | 2.000 | 2.000 | 8.500 | 9.000 | 5.000 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 | 4.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | Firefox | irregular | 3.000 | 3.000 | 6.000 | 6.000 | 6.000 | 4.000 | 5.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.500 |
| i64 | Firefox | islands | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 3.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | Firefox | switch | 2.000 | 2.000 | 6.000 | 6.000 | 5.000 | 3.000 | 4.000 | 3.000 | 2.000 | 3.500 | 4.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | Firefox | bands | 2.000 | 2.000 | 4.000 | 4.000 | 8.000 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | Firefox | drift | 2.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 |
| i64 | WebKit | scattered | 4.000 | 4.000 | 8.000 | 8.000 | 11.000 | 8.000 | 9.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | burst | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | invalid | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.500 | 3.500 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | sparse | 4.000 | 5.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 |
| i64 | WebKit | above | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 |
| i64 | WebKit | intervals | 3.000 | 3.000 | 4.000 | 4.000 | 5.500 | 4.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i64 | WebKit | short | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 5.000 | 3.500 | 5.000 | 5.000 | 4.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | irregular | 4.000 | 5.000 | 5.000 | 5.000 | 7.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 |
| i64 | WebKit | islands | 3.000 | 3.000 | 5.000 | 5.000 | 8.500 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | switch | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 | 3.000 | 5.000 | 4.500 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i64 | WebKit | bands | 3.000 | 3.000 | 5.000 | 5.500 | 9.000 | 5.500 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i64 | WebKit | drift | 4.000 | 4.000 | 6.000 | 6.000 | 9.000 | 6.000 | 7.000 | 4.500 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 2.500 | 3.000 | 3.000 | 2.500 | 3.000 |

### Second run, forward order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | C reset | C tagged | C recent | Slop B | Prior B | C tagged B | C recent B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.426 | 1.468 | 2.347 | 2.372 | 5.537 | 2.184 | 3.020 | 2.813 | 1.718 | 1.737 | 1.457 | 1.580 | 1.742 | 1.714 | 1.426 | 1.419 | 1.737 | 1.720 |
| i32 | Node | edges | 1.763 | 1.870 | 2.434 | 2.418 | 5.713 | 2.333 | 3.222 | 2.891 | 1.836 | 2.086 | 1.919 | 1.946 | 2.136 | 2.080 | 1.775 | 1.767 | 2.145 | 2.112 |
| i32 | Node | scattered | 2.571 | 2.609 | 5.870 | 5.825 | 8.192 | 5.798 | 6.658 | 2.854 | 3.377 | 2.801 | 2.956 | 2.958 | 2.968 | 2.919 | 2.545 | 2.595 | 2.958 | 2.923 |
| i32 | Node | burst | 1.432 | 1.452 | 2.341 | 2.309 | 5.580 | 2.183 | 2.986 | 2.831 | 1.717 | 1.714 | 1.459 | 1.587 | 1.719 | 1.720 | 1.417 | 1.429 | 1.705 | 1.709 |
| i32 | Node | invalid | 0.458 | 0.454 | 1.263 | 1.256 | 1.640 | 1.139 | 1.789 | 2.784 | 1.204 | 1.281 | 0.463 | 0.472 | 0.467 | 0.474 | 0.444 | 0.447 | 0.466 | 0.475 |
| i32 | Node | pulse | 1.445 | 1.486 | 2.349 | 2.285 | 5.547 | 2.184 | 3.062 | 2.830 | 1.862 | 1.748 | 1.489 | 1.606 | 1.736 | 1.736 | 1.450 | 1.441 | 1.727 | 1.743 |
| i32 | Node | sparse | 2.549 | 2.855 | 3.288 | 3.294 | 6.290 | 3.091 | 4.287 | 2.858 | 3.534 | 3.025 | 3.079 | 3.115 | 3.147 | 2.956 | 2.575 | 2.744 | 3.120 | 2.990 |
| i32 | Node | above | 0.477 | 0.458 | 1.268 | 1.269 | 1.670 | 1.148 | 1.800 | 2.768 | 1.216 | 1.226 | 0.468 | 0.470 | 0.460 | 0.465 | 0.454 | 0.448 | 0.470 | 0.473 |
| i32 | Node | intervals | 1.630 | 1.733 | 2.170 | 2.188 | 3.422 | 2.187 | 2.683 | 3.075 | 1.827 | 2.710 | 2.740 | 2.009 | 1.904 | 1.792 | 1.620 | 1.584 | 1.938 | 1.796 |
| i32 | Node | short | 2.024 | 2.187 | 2.240 | 2.254 | 4.083 | 2.279 | 2.623 | 3.005 | 2.076 | 2.916 | 3.067 | 2.581 | 2.406 | 2.298 | 2.008 | 1.968 | 2.394 | 2.290 |
| i32 | Node | irregular | 2.856 | 3.224 | 3.043 | 3.053 | 4.495 | 2.991 | 3.682 | 3.078 | 3.227 | 3.080 | 3.173 | 3.249 | 3.221 | 3.089 | 2.865 | 2.955 | 3.215 | 3.096 |
| i32 | Node | islands | 1.515 | 1.753 | 2.271 | 2.266 | 5.568 | 2.192 | 4.376 | 2.840 | 1.815 | 1.981 | 1.860 | 1.937 | 2.020 | 1.795 | 1.493 | 1.699 | 2.033 | 1.821 |
| i32 | Node | switch | 1.688 | 1.931 | 2.319 | 2.310 | 3.645 | 2.388 | 2.814 | 3.139 | 1.966 | 2.763 | 2.847 | 2.204 | 2.118 | 1.900 | 1.680 | 1.758 | 2.070 | 1.910 |
| i32 | Node | bands | 1.721 | 1.750 | 3.036 | 3.041 | 5.991 | 2.875 | 4.829 | 2.816 | 2.109 | 2.082 | 1.832 | 1.933 | 2.049 | 2.111 | 1.715 | 1.733 | 2.044 | 2.120 |
| i32 | Node | drift | 2.192 | 2.170 | 4.054 | 4.083 | 6.834 | 3.986 | 5.510 | 2.842 | 2.625 | 2.424 | 2.357 | 2.417 | 2.474 | 2.614 | 2.212 | 2.131 | 2.459 | 2.603 |
| i32 | Chromium | valid | 1.500 | 1.450 | 2.400 | 2.300 | 5.600 | 2.200 | 3.200 | 2.800 | 1.900 | 1.900 | 1.600 | 1.700 | 1.900 | 1.700 | 1.500 | 1.500 | 1.900 | 1.800 |
| i32 | Chromium | edges | 1.700 | 1.800 | 2.400 | 2.400 | 5.600 | 2.300 | 3.300 | 2.900 | 1.900 | 2.100 | 1.900 | 2.000 | 2.100 | 2.000 | 1.800 | 1.800 | 2.200 | 2.000 |
| i32 | Chromium | scattered | 2.600 | 2.600 | 5.850 | 5.850 | 8.500 | 5.800 | 6.900 | 2.900 | 3.500 | 2.900 | 3.000 | 3.100 | 3.000 | 2.950 | 2.600 | 2.600 | 3.000 | 3.000 |
| i32 | Chromium | burst | 1.500 | 1.500 | 2.300 | 2.200 | 5.600 | 2.200 | 3.200 | 2.900 | 1.900 | 1.900 | 1.600 | 1.700 | 1.850 | 1.700 | 1.400 | 1.500 | 1.800 | 1.700 |
| i32 | Chromium | invalid | 0.400 | 0.500 | 1.300 | 1.300 | 1.700 | 1.200 | 1.700 | 2.800 | 1.200 | 0.950 | 0.450 | 0.500 | 0.400 | 0.500 | 0.450 | 0.450 | 0.500 | 0.500 |
| i32 | Chromium | pulse | 1.500 | 1.500 | 2.300 | 2.200 | 5.600 | 2.200 | 3.300 | 2.800 | 2.100 | 1.900 | 1.600 | 1.700 | 1.900 | 1.700 | 1.500 | 1.500 | 1.900 | 1.700 |
| i32 | Chromium | sparse | 2.600 | 2.800 | 3.200 | 3.300 | 6.200 | 3.100 | 4.200 | 2.800 | 3.600 | 3.100 | 3.100 | 3.200 | 3.250 | 2.900 | 2.500 | 2.800 | 3.200 | 3.000 |
| i32 | Chromium | above | 0.450 | 0.400 | 1.300 | 1.300 | 1.700 | 1.150 | 1.800 | 2.800 | 1.200 | 0.900 | 0.400 | 0.500 | 0.500 | 0.500 | 0.500 | 0.450 | 0.400 | 0.400 |
| i32 | Chromium | intervals | 1.600 | 1.650 | 2.200 | 2.200 | 3.500 | 2.200 | 2.700 | 3.100 | 1.900 | 2.700 | 2.800 | 2.000 | 1.900 | 1.900 | 1.600 | 1.600 | 1.900 | 1.900 |
| i32 | Chromium | short | 2.000 | 2.000 | 2.300 | 2.200 | 4.100 | 2.300 | 2.600 | 3.000 | 2.100 | 2.900 | 3.100 | 2.500 | 2.500 | 2.400 | 2.000 | 2.000 | 2.550 | 2.300 |
| i32 | Chromium | irregular | 2.900 | 3.000 | 3.100 | 3.050 | 4.500 | 2.950 | 3.600 | 3.100 | 3.250 | 3.100 | 3.200 | 3.300 | 3.300 | 3.100 | 2.900 | 3.000 | 3.300 | 3.100 |
| i32 | Chromium | islands | 1.600 | 1.800 | 2.400 | 2.300 | 5.850 | 2.200 | 3.800 | 2.900 | 2.000 | 2.250 | 2.000 | 2.300 | 2.200 | 1.900 | 1.600 | 1.800 | 2.200 | 1.850 |
| i32 | Chromium | switch | 1.700 | 1.800 | 2.350 | 2.300 | 3.600 | 2.300 | 2.900 | 3.100 | 2.000 | 2.800 | 2.900 | 2.100 | 2.150 | 2.000 | 1.700 | 1.800 | 2.150 | 1.900 |
| i32 | Chromium | bands | 1.800 | 1.800 | 3.300 | 3.050 | 6.150 | 2.950 | 4.350 | 2.900 | 2.300 | 2.200 | 2.000 | 2.200 | 2.300 | 2.150 | 1.800 | 1.800 | 2.300 | 2.150 |
| i32 | Chromium | drift | 2.300 | 2.200 | 4.100 | 4.100 | 7.000 | 4.000 | 5.600 | 2.900 | 2.750 | 2.500 | 2.500 | 2.600 | 2.600 | 2.600 | 2.300 | 2.200 | 2.600 | 2.600 |
| i32 | Firefox | valid | 1.000 | 2.000 | 3.500 | 3.000 | 6.000 | 3.500 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 3.500 | 6.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 2.500 | 6.000 | 6.000 | 9.000 | 6.000 | 7.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | Firefox | burst | 2.000 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 1.000 | 2.000 | 2.000 |
| i32 | Firefox | invalid | 1.000 | 0.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 |
| i32 | Firefox | pulse | 1.000 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | Firefox | above | 0.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.500 | 1.000 | 0.500 |
| i32 | Firefox | intervals | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | short | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.500 | 2.500 |
| i32 | Firefox | irregular | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.500 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i32 | Firefox | islands | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | switch | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 2.500 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | bands | 2.000 | 2.000 | 4.000 | 4.000 | 6.000 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | drift | 2.000 | 2.000 | 5.000 | 5.000 | 7.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i32 | WebKit | valid | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 |
| i32 | WebKit | edges | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i32 | WebKit | scattered | 3.000 | 3.000 | 6.000 | 6.000 | 8.000 | 7.000 | 8.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 |
| i32 | WebKit | burst | 2.000 | 2.000 | 3.000 | 3.000 | 4.500 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 |
| i32 | WebKit | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 |
| i32 | WebKit | sparse | 3.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 |
| i32 | WebKit | above | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | intervals | 3.000 | 2.500 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 |
| i32 | WebKit | short | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.500 | 5.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.500 | 4.000 | 4.000 | 5.000 | 4.000 |
| i32 | WebKit | irregular | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.500 | 4.000 | 5.000 | 5.000 | 5.000 |
| i32 | WebKit | islands | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.500 |
| i32 | WebKit | switch | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 |
| i32 | WebKit | bands | 3.000 | 2.500 | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 4.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 3.500 | 4.000 | 4.000 |
| i32 | WebKit | drift | 3.000 | 3.000 | 5.000 | 5.000 | 6.000 | 5.000 | 7.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| i64 | Node | valid | 1.668 | 1.689 | 2.405 | 2.428 | 4.995 | 2.410 | 3.140 | 2.996 | 2.080 | 1.952 | 1.826 | 1.960 | 1.999 | 1.942 | 1.641 | 1.663 | 1.961 | 1.984 |
| i64 | Node | edges | 1.902 | 2.003 | 2.604 | 2.581 | 5.171 | 2.446 | 3.226 | 3.016 | 2.156 | 2.267 | 2.167 | 2.234 | 2.218 | 2.255 | 1.870 | 1.871 | 2.301 | 2.266 |
| i64 | Node | scattered | 2.548 | 2.652 | 5.632 | 5.806 | 7.963 | 5.715 | 6.881 | 3.017 | 3.448 | 3.058 | 3.230 | 3.088 | 3.046 | 3.029 | 2.536 | 2.643 | 3.098 | 3.059 |
| i64 | Node | burst | 1.565 | 1.667 | 2.401 | 2.371 | 4.922 | 2.372 | 3.119 | 2.960 | 2.029 | 1.957 | 1.833 | 1.929 | 1.919 | 1.931 | 1.600 | 1.616 | 1.987 | 1.897 |
| i64 | Node | invalid | 1.112 | 1.172 | 1.521 | 1.557 | 1.884 | 1.469 | 2.182 | 2.888 | 2.588 | 1.416 | 1.171 | 1.144 | 1.171 | 1.193 | 1.120 | 1.163 | 1.134 | 1.188 |
| i64 | Node | pulse | 1.691 | 1.793 | 2.479 | 2.437 | 5.021 | 2.383 | 3.701 | 2.979 | 2.198 | 2.045 | 1.853 | 1.986 | 2.026 | 1.997 | 1.674 | 1.705 | 2.004 | 2.021 |
| i64 | Node | sparse | 2.638 | 3.038 | 3.302 | 3.345 | 6.139 | 3.359 | 4.589 | 3.027 | 3.941 | 3.303 | 3.476 | 3.420 | 3.474 | 3.128 | 2.667 | 2.921 | 3.326 | 3.067 |
| i64 | Node | above | 1.153 | 1.160 | 1.645 | 1.640 | 1.969 | 1.463 | 2.319 | 3.160 | 2.632 | 1.549 | 1.167 | 1.131 | 1.165 | 1.162 | 1.141 | 1.179 | 1.192 | 1.207 |
| i64 | Node | intervals | 1.894 | 1.926 | 2.423 | 2.394 | 3.474 | 2.340 | 2.884 | 3.288 | 2.249 | 3.016 | 3.016 | 2.079 | 2.116 | 2.010 | 1.877 | 1.910 | 2.112 | 2.016 |
| i64 | Node | short | 1.995 | 2.286 | 2.351 | 2.376 | 3.314 | 2.224 | 2.758 | 3.152 | 2.341 | 3.046 | 3.188 | 2.334 | 2.433 | 2.293 | 2.064 | 2.000 | 2.418 | 2.287 |
| i64 | Node | irregular | 2.896 | 3.291 | 3.123 | 3.052 | 4.358 | 3.056 | 3.768 | 3.212 | 3.446 | 3.223 | 3.371 | 3.447 | 3.532 | 3.194 | 2.948 | 3.131 | 3.372 | 3.162 |
| i64 | Node | islands | 1.713 | 1.938 | 2.457 | 2.373 | 5.326 | 2.314 | 3.610 | 2.964 | 2.222 | 2.257 | 2.202 | 2.220 | 2.311 | 2.014 | 1.722 | 1.867 | 2.237 | 1.978 |
| i64 | Node | switch | 1.793 | 2.031 | 2.369 | 2.381 | 3.391 | 2.310 | 2.881 | 3.175 | 2.220 | 2.976 | 2.900 | 2.127 | 2.159 | 1.968 | 1.818 | 1.940 | 2.150 | 1.989 |
| i64 | Node | bands | 1.842 | 1.930 | 2.995 | 2.984 | 5.541 | 3.041 | 4.427 | 2.928 | 2.375 | 2.291 | 2.143 | 2.206 | 2.269 | 2.262 | 1.952 | 1.841 | 2.201 | 2.277 |
| i64 | Node | drift | 2.267 | 2.222 | 3.996 | 3.980 | 6.450 | 3.986 | 5.457 | 2.925 | 2.882 | 2.647 | 2.600 | 2.575 | 2.592 | 2.726 | 2.296 | 2.210 | 2.635 | 2.708 |
| i64 | Chromium | valid | 1.600 | 1.600 | 2.400 | 2.400 | 5.000 | 2.400 | 7.500 | 3.000 | 2.100 | 1.900 | 1.800 | 1.900 | 2.200 | 2.100 | 1.650 | 1.600 | 2.200 | 2.050 |
| i64 | Chromium | edges | 1.900 | 1.900 | 2.600 | 2.600 | 5.000 | 2.450 | 7.100 | 3.100 | 2.200 | 2.250 | 2.200 | 2.200 | 2.500 | 2.400 | 1.900 | 1.900 | 2.500 | 2.400 |
| i64 | Chromium | scattered | 2.600 | 2.600 | 5.700 | 5.750 | 8.050 | 5.800 | 7.500 | 3.000 | 3.550 | 3.100 | 3.200 | 3.200 | 3.200 | 3.100 | 2.600 | 2.700 | 3.200 | 3.100 |
| i64 | Chromium | burst | 1.700 | 1.700 | 2.400 | 2.400 | 4.900 | 2.350 | 7.300 | 2.900 | 2.200 | 1.950 | 1.800 | 1.900 | 2.100 | 2.000 | 1.600 | 1.700 | 2.150 | 2.100 |
| i64 | Chromium | invalid | 1.100 | 1.100 | 1.500 | 1.500 | 1.850 | 1.400 | 2.000 | 2.900 | 1.500 | 1.300 | 1.100 | 1.100 | 1.100 | 1.100 | 1.050 | 1.100 | 1.050 | 1.100 |
| i64 | Chromium | pulse | 1.700 | 1.700 | 2.400 | 2.300 | 4.900 | 2.300 | 7.300 | 2.900 | 2.250 | 1.950 | 1.900 | 1.900 | 2.100 | 2.000 | 1.600 | 1.600 | 2.100 | 2.100 |
| i64 | Chromium | sparse | 2.500 | 2.700 | 3.100 | 3.100 | 5.650 | 3.100 | 6.800 | 2.900 | 3.800 | 3.200 | 3.200 | 3.200 | 3.300 | 3.100 | 2.500 | 2.700 | 3.400 | 3.100 |
| i64 | Chromium | above | 1.200 | 1.200 | 1.600 | 1.600 | 1.900 | 1.500 | 2.000 | 2.800 | 1.600 | 1.400 | 1.200 | 1.250 | 1.250 | 1.250 | 1.200 | 1.200 | 1.300 | 1.200 |
| i64 | Chromium | intervals | 1.800 | 1.800 | 2.300 | 2.300 | 3.300 | 2.200 | 4.100 | 3.100 | 2.200 | 2.900 | 2.900 | 1.900 | 2.100 | 2.000 | 1.800 | 1.800 | 2.150 | 2.100 |
| i64 | Chromium | short | 2.000 | 2.100 | 2.400 | 2.400 | 4.000 | 2.200 | 3.900 | 3.100 | 2.400 | 3.050 | 3.200 | 2.300 | 2.500 | 2.400 | 2.000 | 2.100 | 2.500 | 2.400 |
| i64 | Chromium | irregular | 2.900 | 3.100 | 3.100 | 3.100 | 4.300 | 3.000 | 4.700 | 3.150 | 3.450 | 3.200 | 3.350 | 3.400 | 3.500 | 3.300 | 2.900 | 3.100 | 3.500 | 3.250 |
| i64 | Chromium | islands | 1.700 | 1.800 | 2.400 | 2.400 | 4.900 | 2.300 | 7.350 | 2.900 | 2.200 | 2.150 | 2.150 | 2.200 | 2.400 | 2.100 | 1.700 | 1.800 | 2.400 | 2.100 |
| i64 | Chromium | switch | 1.800 | 1.900 | 2.400 | 2.300 | 3.300 | 2.250 | 4.200 | 3.100 | 2.200 | 2.900 | 2.900 | 2.000 | 2.200 | 2.050 | 1.800 | 1.900 | 2.200 | 2.100 |
| i64 | Chromium | bands | 1.800 | 1.800 | 3.000 | 2.950 | 5.400 | 2.900 | 7.300 | 2.900 | 2.300 | 2.200 | 2.200 | 2.200 | 2.400 | 2.300 | 1.800 | 1.800 | 2.300 | 2.200 |
| i64 | Chromium | drift | 2.200 | 2.100 | 3.900 | 3.900 | 6.400 | 3.900 | 7.300 | 2.900 | 2.800 | 2.600 | 2.600 | 2.600 | 2.700 | 2.700 | 2.200 | 2.200 | 2.700 | 2.700 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 6.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 2.500 | 3.000 | 6.000 | 6.000 | 9.000 | 7.000 | 7.000 | 3.000 | 3.000 | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 2.000 | 3.000 | 4.000 | 3.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 6.500 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 |
| i64 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | intervals | 2.000 | 2.000 | 6.000 | 5.000 | 4.000 | 2.500 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | short | 2.000 | 2.000 | 8.000 | 8.000 | 5.000 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 |
| i64 | Firefox | irregular | 3.000 | 3.000 | 6.000 | 6.000 | 6.000 | 3.000 | 4.500 | 3.500 | 4.000 | 3.500 | 3.500 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 |
| i64 | Firefox | islands | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | switch | 2.000 | 2.000 | 6.000 | 6.000 | 5.000 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | bands | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | drift | 2.000 | 2.000 | 5.000 | 5.000 | 8.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | WebKit | valid | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | edges | 2.500 | 2.000 | 3.000 | 4.000 | 5.000 | 3.500 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 4.000 | 3.500 | 6.000 | 7.000 | 9.000 | 6.000 | 9.000 | 5.000 | 6.000 | 5.000 | 5.000 | 6.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 |
| i64 | WebKit | burst | 2.000 | 2.000 | 3.500 | 3.500 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 |
| i64 | WebKit | above | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | intervals | 3.000 | 3.000 | 2.500 | 2.000 | 4.000 | 3.000 | 4.000 | 5.000 | 4.000 | 4.500 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | short | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.500 | 5.000 | 5.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 |
| i64 | WebKit | irregular | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 |
| i64 | WebKit | islands | 3.000 | 2.000 | 3.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | switch | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | bands | 2.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | drift | 3.000 | 3.000 | 5.000 | 5.000 | 7.000 | 5.000 | 7.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 |

### Second run, reverse order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | C reset | C tagged | C recent | Slop B | Prior B | C tagged B | C recent B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.468 | 1.465 | 2.439 | 2.380 | 5.637 | 2.213 | 3.744 | 2.917 | 1.769 | 1.764 | 1.505 | 1.635 | 1.773 | 1.772 | 1.466 | 1.469 | 1.776 | 1.768 |
| i32 | Node | edges | 1.782 | 1.775 | 2.468 | 2.474 | 5.670 | 2.359 | 3.528 | 2.930 | 1.815 | 2.081 | 1.883 | 1.978 | 2.099 | 2.105 | 1.775 | 1.773 | 2.108 | 2.110 |
| i32 | Node | scattered | 2.637 | 2.680 | 5.985 | 6.007 | 8.170 | 5.943 | 6.803 | 2.958 | 3.464 | 2.929 | 3.071 | 3.083 | 3.070 | 3.043 | 2.636 | 2.683 | 3.072 | 3.044 |
| i32 | Node | burst | 1.452 | 1.464 | 2.440 | 2.399 | 5.604 | 2.243 | 3.084 | 2.924 | 1.764 | 1.768 | 1.505 | 1.633 | 1.776 | 1.766 | 1.464 | 1.432 | 1.765 | 1.751 |
| i32 | Node | invalid | 0.471 | 0.458 | 1.334 | 1.331 | 1.744 | 1.197 | 1.893 | 2.910 | 1.265 | 1.292 | 0.475 | 0.476 | 0.466 | 0.470 | 0.453 | 0.455 | 0.474 | 0.481 |
| i32 | Node | pulse | 1.476 | 1.459 | 2.359 | 2.413 | 5.575 | 2.207 | 3.576 | 2.825 | 2.082 | 1.733 | 1.512 | 1.619 | 1.748 | 1.789 | 1.441 | 1.453 | 1.759 | 1.761 |
| i32 | Node | sparse | 2.676 | 2.862 | 3.410 | 3.406 | 6.459 | 3.250 | 4.664 | 3.007 | 3.686 | 3.183 | 3.230 | 3.235 | 3.312 | 3.092 | 2.674 | 2.883 | 3.310 | 3.107 |
| i32 | Node | above | 0.447 | 0.438 | 1.298 | 1.297 | 1.698 | 1.171 | 1.856 | 2.845 | 1.234 | 1.263 | 0.464 | 0.473 | 0.458 | 0.469 | 0.449 | 0.442 | 0.461 | 0.468 |
| i32 | Node | intervals | 1.672 | 1.615 | 2.260 | 2.299 | 3.574 | 2.259 | 2.781 | 3.199 | 1.899 | 2.826 | 2.834 | 2.080 | 1.978 | 1.852 | 1.664 | 1.636 | 1.956 | 1.857 |
| i32 | Node | short | 2.078 | 2.035 | 2.300 | 2.290 | 4.157 | 2.324 | 2.705 | 3.104 | 2.121 | 2.978 | 3.094 | 2.629 | 2.455 | 2.401 | 2.075 | 2.033 | 2.454 | 2.388 |
| i32 | Node | irregular | 2.947 | 3.069 | 3.155 | 3.155 | 4.553 | 3.063 | 3.690 | 3.174 | 3.320 | 3.163 | 3.281 | 3.345 | 3.304 | 3.194 | 2.942 | 3.062 | 3.299 | 3.189 |
| i32 | Node | islands | 1.557 | 1.766 | 2.414 | 2.402 | 5.664 | 2.249 | 3.830 | 2.926 | 1.858 | 2.039 | 1.892 | 1.987 | 2.088 | 1.856 | 1.551 | 1.764 | 2.091 | 1.856 |
| i32 | Node | switch | 1.706 | 1.797 | 2.348 | 2.343 | 3.624 | 2.348 | 2.852 | 3.135 | 1.978 | 2.859 | 2.867 | 2.220 | 2.111 | 1.921 | 1.716 | 1.789 | 2.111 | 1.933 |
| i32 | Node | bands | 1.817 | 1.806 | 3.162 | 3.160 | 6.070 | 2.984 | 4.925 | 2.946 | 2.334 | 2.164 | 1.963 | 2.003 | 2.132 | 2.221 | 1.779 | 1.826 | 2.140 | 2.227 |
| i32 | Node | drift | 2.279 | 2.198 | 4.223 | 4.188 | 6.827 | 4.015 | 5.474 | 2.933 | 2.677 | 2.481 | 2.419 | 2.476 | 2.558 | 2.681 | 2.254 | 2.182 | 2.528 | 2.694 |
| i32 | Chromium | valid | 1.500 | 1.500 | 2.400 | 2.400 | 5.800 | 2.200 | 3.300 | 2.900 | 2.050 | 1.950 | 1.650 | 1.700 | 1.900 | 1.800 | 1.500 | 1.500 | 1.900 | 1.800 |
| i32 | Chromium | edges | 1.900 | 1.800 | 2.500 | 2.500 | 5.900 | 2.400 | 3.500 | 2.900 | 2.000 | 2.200 | 2.100 | 2.250 | 2.200 | 2.100 | 1.900 | 1.850 | 2.300 | 2.100 |
| i32 | Chromium | scattered | 2.700 | 2.700 | 6.000 | 6.000 | 8.750 | 6.000 | 7.050 | 3.000 | 3.600 | 3.000 | 3.200 | 3.250 | 3.200 | 3.100 | 2.700 | 2.700 | 3.200 | 3.100 |
| i32 | Chromium | burst | 1.500 | 1.500 | 2.500 | 2.450 | 5.750 | 2.350 | 3.300 | 2.900 | 2.100 | 2.000 | 1.650 | 1.700 | 1.950 | 1.800 | 1.500 | 1.500 | 1.900 | 1.800 |
| i32 | Chromium | invalid | 0.400 | 0.500 | 1.300 | 1.350 | 1.700 | 1.200 | 1.800 | 2.850 | 1.300 | 0.950 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 |
| i32 | Chromium | pulse | 1.750 | 1.800 | 2.700 | 2.700 | 6.600 | 2.500 | 3.800 | 3.100 | 2.350 | 2.050 | 1.850 | 1.900 | 2.200 | 2.000 | 1.650 | 1.700 | 2.100 | 2.000 |
| i32 | Chromium | sparse | 2.900 | 3.150 | 3.650 | 3.650 | 7.000 | 3.500 | 4.950 | 3.200 | 4.100 | 3.500 | 3.500 | 3.600 | 3.700 | 3.300 | 2.900 | 3.100 | 3.650 | 3.450 |
| i32 | Chromium | above | 0.450 | 0.500 | 1.400 | 1.400 | 1.800 | 1.200 | 1.900 | 3.000 | 1.300 | 1.050 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 |
| i32 | Chromium | intervals | 1.700 | 1.700 | 2.400 | 2.400 | 3.800 | 2.300 | 2.900 | 3.300 | 2.050 | 2.900 | 2.900 | 2.100 | 2.000 | 1.950 | 1.700 | 1.800 | 2.000 | 2.100 |
| i32 | Chromium | short | 2.100 | 2.100 | 2.400 | 2.300 | 3.650 | 2.350 | 2.800 | 3.100 | 2.200 | 3.100 | 3.300 | 2.500 | 2.700 | 2.400 | 2.150 | 2.150 | 2.600 | 2.400 |
| i32 | Chromium | irregular | 2.900 | 3.100 | 3.100 | 3.150 | 4.700 | 3.150 | 3.800 | 3.200 | 3.400 | 3.300 | 3.300 | 3.400 | 3.450 | 3.200 | 3.000 | 3.100 | 3.400 | 3.250 |
| i32 | Chromium | islands | 1.700 | 1.900 | 2.500 | 2.600 | 5.700 | 2.300 | 3.700 | 3.000 | 2.100 | 2.250 | 2.100 | 2.200 | 2.300 | 2.100 | 1.750 | 1.950 | 2.350 | 2.000 |
| i32 | Chromium | switch | 1.700 | 1.800 | 2.400 | 2.350 | 3.900 | 2.300 | 2.900 | 3.200 | 2.050 | 2.800 | 2.900 | 2.200 | 2.100 | 2.000 | 1.700 | 1.900 | 2.200 | 1.950 |
| i32 | Chromium | bands | 2.050 | 2.100 | 3.500 | 3.400 | 6.900 | 3.300 | 5.050 | 3.300 | 2.600 | 2.400 | 2.300 | 2.400 | 2.500 | 2.400 | 2.050 | 2.050 | 2.500 | 2.400 |
| i32 | Chromium | drift | 2.500 | 2.500 | 4.650 | 4.550 | 7.700 | 4.500 | 6.150 | 3.300 | 3.150 | 2.800 | 2.850 | 2.900 | 2.950 | 2.900 | 2.500 | 2.500 | 2.850 | 2.950 |
| i32 | Firefox | valid | 1.000 | 2.000 | 4.000 | 4.000 | 7.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 3.000 | 7.000 | 7.000 | 9.000 | 6.000 | 8.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | Firefox | burst | 2.000 | 1.500 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 |
| i32 | Firefox | invalid | 1.000 | 0.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 0.500 | 0.000 | 0.000 | 0.500 | 1.000 | 0.000 | 1.000 | 0.000 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 3.500 | 3.000 | 6.000 | 3.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i32 | Firefox | above | 0.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 | 0.500 | 0.000 | 0.000 |
| i32 | Firefox | intervals | 1.500 | 2.000 | 3.000 | 2.000 | 4.000 | 3.000 | 3.500 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | short | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 | 4.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 |
| i32 | Firefox | irregular | 3.000 | 3.000 | 4.000 | 4.000 | 5.500 | 3.500 | 5.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | Firefox | islands | 1.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.500 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | switch | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | bands | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | drift | 2.000 | 2.000 | 5.000 | 5.000 | 7.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 4.500 | 4.000 | 4.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |
| i32 | WebKit | edges | 3.500 | 3.500 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 8.000 | 8.000 | 11.000 | 8.000 | 9.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 |
| i32 | WebKit | burst | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | invalid | 1.000 | 1.000 | 2.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | pulse | 3.500 | 3.000 | 5.500 | 6.000 | 9.000 | 5.500 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | sparse | 4.000 | 5.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 4.500 | 5.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 |
| i32 | WebKit | above | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 4.500 | 1.000 | 2.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 | 1.000 | 0.000 |
| i32 | WebKit | intervals | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 |
| i32 | WebKit | short | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 4.500 | 3.500 | 5.000 | 5.000 | 4.000 | 2.500 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 |
| i32 | WebKit | irregular | 4.000 | 4.000 | 5.000 | 5.000 | 7.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 |
| i32 | WebKit | islands | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 |
| i32 | WebKit | switch | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 5.000 | 3.000 | 4.000 | 5.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i32 | WebKit | bands | 3.500 | 4.000 | 6.000 | 6.000 | 9.500 | 6.000 | 6.000 | 5.000 | 4.500 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i32 | WebKit | drift | 4.000 | 4.000 | 6.500 | 6.000 | 9.000 | 6.000 | 7.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | Node | valid | 1.588 | 1.593 | 2.404 | 2.514 | 4.976 | 2.319 | 3.246 | 2.950 | 2.016 | 1.909 | 1.760 | 1.962 | 2.025 | 1.924 | 1.622 | 1.631 | 1.954 | 2.011 |
| i64 | Node | edges | 1.936 | 1.929 | 2.607 | 2.609 | 5.362 | 2.435 | 3.175 | 3.008 | 2.127 | 2.265 | 2.242 | 2.207 | 2.274 | 2.296 | 1.920 | 1.957 | 2.353 | 2.288 |
| i64 | Node | scattered | 2.520 | 2.565 | 5.632 | 5.626 | 7.888 | 5.718 | 6.779 | 2.939 | 3.476 | 2.954 | 3.120 | 3.024 | 3.006 | 3.000 | 2.550 | 2.591 | 3.023 | 2.988 |
| i64 | Node | burst | 1.625 | 1.589 | 2.387 | 2.387 | 5.399 | 2.358 | 3.170 | 2.929 | 2.023 | 1.906 | 1.782 | 1.898 | 1.924 | 1.920 | 1.607 | 1.565 | 1.928 | 1.893 |
| i64 | Node | invalid | 1.202 | 1.195 | 1.574 | 1.612 | 1.870 | 1.505 | 2.180 | 2.886 | 2.207 | 1.481 | 1.177 | 1.183 | 1.148 | 1.169 | 1.129 | 1.128 | 1.155 | 1.121 |
| i64 | Node | pulse | 1.663 | 1.648 | 2.426 | 2.390 | 4.929 | 2.361 | 3.678 | 2.936 | 2.176 | 1.969 | 1.816 | 1.981 | 1.982 | 1.953 | 1.658 | 1.637 | 2.012 | 1.963 |
| i64 | Node | sparse | 2.580 | 2.759 | 3.160 | 3.141 | 5.696 | 3.110 | 4.419 | 2.941 | 3.703 | 3.222 | 3.268 | 3.275 | 3.272 | 3.069 | 2.556 | 2.749 | 3.225 | 3.007 |
| i64 | Node | above | 1.135 | 1.174 | 1.562 | 1.514 | 1.884 | 1.490 | 2.165 | 2.866 | 2.393 | 1.461 | 1.146 | 1.145 | 1.144 | 1.161 | 1.105 | 1.123 | 1.179 | 1.219 |
| i64 | Node | intervals | 1.879 | 1.885 | 2.320 | 2.344 | 3.316 | 2.210 | 2.817 | 3.312 | 2.162 | 2.886 | 2.937 | 1.978 | 2.011 | 1.928 | 1.794 | 1.841 | 2.066 | 2.015 |
| i64 | Node | short | 2.042 | 2.039 | 2.398 | 2.399 | 4.019 | 2.309 | 2.824 | 3.178 | 2.378 | 3.126 | 3.184 | 2.314 | 2.463 | 2.326 | 2.047 | 2.062 | 2.428 | 2.355 |
| i64 | Node | irregular | 3.218 | 3.309 | 3.205 | 3.175 | 4.460 | 3.151 | 3.866 | 3.249 | 3.633 | 3.392 | 3.431 | 3.463 | 3.557 | 3.241 | 2.969 | 3.167 | 3.696 | 3.392 |
| i64 | Node | islands | 1.695 | 1.837 | 2.369 | 2.395 | 4.879 | 2.336 | 3.146 | 2.893 | 2.093 | 2.149 | 2.105 | 2.200 | 2.175 | 1.962 | 1.649 | 1.831 | 2.173 | 1.954 |
| i64 | Node | switch | 1.878 | 1.992 | 2.445 | 2.429 | 3.460 | 2.322 | 2.894 | 3.251 | 2.276 | 2.970 | 3.008 | 2.207 | 2.184 | 2.041 | 1.915 | 2.011 | 2.208 | 2.043 |
| i64 | Node | bands | 1.853 | 1.892 | 2.997 | 3.014 | 5.517 | 2.983 | 4.358 | 2.938 | 2.377 | 2.266 | 2.127 | 2.196 | 2.215 | 2.323 | 1.880 | 1.861 | 2.229 | 2.301 |
| i64 | Node | drift | 2.307 | 2.239 | 4.059 | 4.072 | 6.390 | 4.024 | 5.447 | 3.003 | 2.906 | 2.674 | 2.654 | 2.628 | 2.599 | 2.791 | 2.355 | 2.269 | 2.626 | 2.759 |
| i64 | Chromium | valid | 1.700 | 1.700 | 2.400 | 2.400 | 5.150 | 2.400 | 3.400 | 3.000 | 2.300 | 2.000 | 1.850 | 1.900 | 2.200 | 2.100 | 1.600 | 1.700 | 2.200 | 2.100 |
| i64 | Chromium | edges | 2.000 | 2.000 | 2.600 | 2.600 | 5.150 | 2.400 | 3.400 | 3.000 | 2.200 | 2.300 | 2.250 | 2.300 | 2.500 | 2.400 | 1.900 | 1.900 | 2.600 | 2.400 |
| i64 | Chromium | scattered | 2.750 | 2.700 | 6.050 | 6.100 | 8.600 | 6.100 | 7.550 | 3.100 | 3.700 | 3.250 | 3.300 | 3.300 | 3.350 | 3.200 | 2.800 | 2.700 | 3.300 | 3.300 |
| i64 | Chromium | burst | 1.600 | 1.600 | 2.400 | 2.450 | 5.000 | 2.400 | 3.400 | 3.050 | 2.250 | 2.000 | 1.800 | 1.900 | 2.100 | 2.000 | 1.700 | 1.600 | 2.150 | 2.100 |
| i64 | Chromium | invalid | 1.200 | 1.200 | 1.600 | 1.500 | 1.950 | 1.550 | 2.100 | 3.000 | 1.600 | 1.400 | 1.200 | 1.150 | 1.200 | 1.200 | 1.100 | 1.100 | 1.200 | 1.100 |
| i64 | Chromium | pulse | 1.700 | 1.600 | 2.400 | 2.400 | 5.000 | 2.500 | 3.300 | 3.000 | 2.500 | 2.000 | 1.900 | 1.900 | 2.200 | 2.100 | 1.600 | 1.700 | 2.200 | 2.100 |
| i64 | Chromium | sparse | 2.600 | 2.800 | 3.200 | 3.300 | 5.800 | 3.150 | 4.300 | 3.000 | 3.800 | 3.250 | 3.350 | 3.350 | 3.400 | 3.100 | 2.600 | 2.800 | 3.400 | 3.150 |
| i64 | Chromium | above | 1.200 | 1.250 | 1.600 | 1.600 | 1.950 | 1.500 | 2.050 | 3.000 | 1.700 | 1.400 | 1.300 | 1.200 | 1.300 | 1.200 | 1.150 | 1.200 | 1.250 | 1.250 |
| i64 | Chromium | intervals | 1.850 | 1.900 | 2.400 | 2.400 | 3.500 | 2.200 | 2.900 | 3.200 | 2.200 | 2.950 | 3.000 | 2.000 | 2.150 | 2.100 | 1.800 | 1.800 | 2.150 | 2.200 |
| i64 | Chromium | short | 2.150 | 2.200 | 2.500 | 2.600 | 3.800 | 2.500 | 3.000 | 3.400 | 2.600 | 3.400 | 3.350 | 2.450 | 2.800 | 2.600 | 2.100 | 2.150 | 2.600 | 2.600 |
| i64 | Chromium | irregular | 3.100 | 3.250 | 3.300 | 3.350 | 4.600 | 3.250 | 3.800 | 3.450 | 3.650 | 3.550 | 3.500 | 3.600 | 3.800 | 3.400 | 3.100 | 3.250 | 3.700 | 3.450 |
| i64 | Chromium | islands | 1.900 | 2.100 | 2.800 | 2.750 | 5.950 | 2.650 | 3.700 | 3.400 | 2.900 | 2.500 | 2.550 | 2.600 | 2.850 | 2.450 | 2.000 | 2.200 | 2.800 | 2.400 |
| i64 | Chromium | switch | 2.000 | 2.200 | 2.700 | 2.700 | 3.900 | 2.500 | 3.250 | 3.500 | 2.500 | 3.250 | 3.350 | 2.300 | 2.550 | 2.400 | 2.100 | 2.100 | 2.500 | 2.400 |
| i64 | Chromium | bands | 2.100 | 2.050 | 3.250 | 3.250 | 5.750 | 3.150 | 5.150 | 3.150 | 2.600 | 2.400 | 2.300 | 2.350 | 2.500 | 2.500 | 2.000 | 2.000 | 2.600 | 2.500 |
| i64 | Chromium | drift | 2.550 | 2.500 | 4.450 | 4.400 | 7.150 | 4.500 | 6.100 | 3.300 | 3.100 | 2.900 | 2.900 | 2.800 | 3.000 | 3.000 | 2.600 | 2.400 | 3.150 | 3.100 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 4.000 | 7.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 6.000 | 3.000 | 4.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 6.000 | 6.500 | 9.000 | 7.000 | 7.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 4.000 | 3.500 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 3.000 | 1.500 | 2.000 | 1.500 | 1.000 | 2.000 | 1.500 | 1.000 | 2.000 | 1.500 | 1.000 |
| i64 | Firefox | intervals | 2.000 | 2.000 | 6.000 | 6.000 | 5.000 | 3.000 | 3.000 | 3.500 | 2.000 | 3.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | short | 2.000 | 2.000 | 9.000 | 9.000 | 5.000 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 | 4.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | Firefox | irregular | 3.000 | 3.000 | 6.000 | 6.000 | 5.500 | 4.000 | 5.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | Firefox | islands | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 3.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | switch | 2.000 | 2.000 | 6.000 | 6.000 | 5.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 |
| i64 | Firefox | bands | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.500 | 2.000 |
| i64 | Firefox | drift | 2.500 | 2.000 | 6.000 | 5.000 | 9.000 | 5.000 | 6.500 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 3.500 |
| i64 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | edges | 3.500 | 3.500 | 6.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 |
| i64 | WebKit | scattered | 4.000 | 4.000 | 8.000 | 8.000 | 11.500 | 8.000 | 9.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 |
| i64 | WebKit | burst | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | invalid | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 |
| i64 | WebKit | pulse | 4.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | sparse | 4.000 | 5.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 |
| i64 | WebKit | above | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 |
| i64 | WebKit | intervals | 3.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 2.500 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i64 | WebKit | short | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | irregular | 4.000 | 5.000 | 5.000 | 5.000 | 6.500 | 5.000 | 5.500 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 |
| i64 | WebKit | islands | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 |
| i64 | WebKit | switch | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.500 | 3.000 | 5.000 | 4.500 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i64 | WebKit | bands | 3.000 | 3.500 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 5.000 | 4.500 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i64 | WebKit | drift | 4.000 | 3.000 | 6.500 | 7.000 | 10.000 | 6.000 | 7.000 | 5.000 | 5.000 | 4.500 | 4.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 |
