# Rolling sums across short runs of rejected readings

Metal Lang with `--opt` spent 30.0% to 38.5% less time than [f9a723f](rejections.md) on runs of 19 rejected readings followed by 18 valid ones. That range covers both word widths and all four schedules in Node and Chromium. On runs of 11 rejected and 10 valid readings, the reduction was 24.9% to 30.1%. The default SDK loop is unchanged.

All five losses in the [previous study](rejections.md) came from the 19 and 18 pattern. Against the same nine peers, four of those cases became leads in this run. The i32 Firefox case was uncertain. We also gave Clang two new strategies. Against the fastest of all eleven peers, Metal Lang led on this pattern in i32 Node and in Chromium at both widths. In i64 Node, Metal Lang took less time in all four schedules, but its first lead of 0.097 ms was smaller than the 0.128 ms gap between two copies of the old compiler’s output.

Across all 88 cases, Metal Lang led the fastest peer 16 times, tied seven times and had no confirmed losses. **65 comparisons were uncertain.** On irregular runs, i64 Node took 1.5% to 6.7% longer than f9a723f and 1.3% to 4.5% longer than Zig. In one schedule, Metal Lang trailed Zig by 0.042 ms and the largest gap between identical modules was 0.068 ms. This possible regression needs more measurements.

## Why rejected groups matter

The [rolling sum](../../docs/web/rolling.kn) keeps the last 64 accepted readings. It accepts values from 0 to 65,535 and returns −1 for each rejection. The [previous compiler](rejections.md) checks four readings at a time. If their OR fits, all four are valid. If their AND exceeds the limit, all four fail. Only an inconclusive group needs individual checks.

Checking each reading can be cheaper than retrying groups when errors are scattered. On the first inconclusive group, Metal Lang checks four readings individually. If the next group is also inconclusive, it keeps checking individual readings up to the next multiple of 16. If the first group at that boundary is also inconclusive, Metal Lang continues to the next multiple of 1,024. All spans stop at the last complete group. A scalar loop handles up to three remaining readings.

We call the compiler at [f9a723f](rejections.md) Prior in the tables. It kept the failure count across a run of rejected groups. On the Intervals input, groups overlap the ends of runs of 19 rejected and 18 valid readings. A stretch of rejected groups could separate the first and second failures. The resulting 16-row span sometimes skipped the valid group that would have cleared the count. That sent the loop into long stretches of individual checks.

The [new compiler](../../src/wasm_batch.s) records where the next mixed group would have to start. After four individual checks it saves the next byte position plus one. If that position is reached and the group is mixed, it saves the 16-row boundary plus two. The second tag requests the long span. A valid group, a rejected group or a long span advances past the saved position. Neither the valid path nor the rejected path needs to update a counter. Metal Lang continues to check 32 bytes at a time after a fully rejected group.

The [path counts](#which-paths-ran) show what changed. On Intervals the number of readings checked individually fell from 1,575,580 to 340,080. Metal Lang no longer chose the long span on either fixed pattern. Irregular also needed fewer individual checks, down from 1,746,532 to 757,768, but more frequent group tests did not consistently save time.

A complete group covers 16 or 32 bytes, so neither tag can match another group start. The [Lean arithmetic model](../../proofs/WasmChunks.lean) checks that advancing makes stale tags expire, clamping cannot cause a false match and the position arithmetic fits in 32 bits. [Execution tests](../../tests/wasm.mjs) check both layouts, both widths, the window contents and tail results. [Browser tests](../../tests/wasm_browser.py) compare separate input and output with scalar calls to a second instance. The match requirements, trap behavior and default SDK loop are unchanged.

## Probes and failures

The [first probes](transition_probes.py) clear the count as soon as the AND test proves a complete group can be rejected. Reset keeps the conditional updates. Branch and Inline branch on each reading in the first mixed group, using a loop or the four saved inputs. Narrow changes the second span boundary to eight rows. In the first Node i32 schedule, Reset cut Intervals from 2.746 to 1.768 ms, but mixed bursts rose from 1.460 to 1.561 ms. Narrow took 2.153 ms on mixed bursts.

The [next probes](transition_variants.py) vary where that reset happens. After moves it past the rejected run. V8 generated identical listings for After and Reset at each width. Long resets only after another 32 rejected bytes. Pairs combines two pairs of words in the OR and AND tests. Direct branches back from the rejected path when another complete group remains. In the first Node i32 schedule Long took 1.435 ms on valid input against 1.414 ms for Prior and 1.533 ms for Reset.

The [last probes](transition_retry.py) include an input with runs too short for Long to reset reliably. Limit checks whether the group starts at the previous loop limit. Tagged records the position with one of two tags. Mixed reverses the inner branch order. Early branches back directly after a valid group. In the first Node i32 schedule Long took 2.809 ms on Short against 2.091 ms for Tagged and 1.980 ms for Mixed. On i64 the same comparison gave 2.092, 2.077 and 2.165 ms.

We chose Tagged for both widths. Mixed beat it on Short in both i32 Node schedules, but Tagged won both i32 Chromium schedules on Short and both i64 Node schedules on all six probe inputs. Long was often faster on valid data, but its i32 time on Short rose to 3.365 ms in the reverse Node schedule. The generated i64 binary matches Tagged exactly. WABT moves the i32 custom section in the probe, but the size, decoded instructions and optimized V8 listing match.

The first Early probe returned a wrong result at word 2,097,152 on Intervals. Its final branch skipped conversion of the byte cursor back to a slot before the scalar tail. The same error existed in Direct. The [failure replay](transition_failures.py) rebuilds all four discarded binaries by hash. The faulty Early returns 14 for the final sum of 1, 2, 3, 4, 5. Direct does the same if four invalid readings precede the 5. The corrected probes and Metal Lang return 15 and preserve the previous reading of 4. We discarded the affected probe runs and repeated both sets after fixing the exits. No discarded timings enter the tables.

## What the compilers emitted

The [C groups source](window.c.in) branches on individual readings for the first two mixed groups. Its longer conditional loop starts on the third. On Intervals it never takes that third step. [Zig](carry.zig.in) calls [push](events.zig) on every reading. Its i64 assembly and Wasm have an unsigned comparison and a branch around the state change. V8 repeats the comparison across several readings in the optimized loop.

The [comparison builder](transition_runs.py) gives Clang two [additional strategies](transition.c.in) at `-O3`. C reset clears the count on both fully accepted and fully rejected groups. C tagged uses row positions plus the same two tags. Both reuse the [C runs](reject.c.in) input checks, 32-byte loop and byte offsets for private cells. The C peers use one memory and input-width private cells. Metal Lang keeps the public data separate and uses eight-byte private cells. Prior and the earlier nine peers match their archived binaries and optimized V8 listings.

In the [optimized Node listings](history/transitions/code.json.gz), Reset adds two register moves at the top of the i32 loop. Tagged keeps the input position in the same register as Prior. Its i32 mixed path tests the saved value against the byte position plus one and plus two. When neither matches, V8 forms the next limit and tag with `leal` at offsets 16 and 17. Each optimized Metal Lang module grew by 17 bytes. The batch function still occupies 2,000 instruction bytes in V8 at either width. The [WebKit listings](history/transitions/webkit.json.gz) cover ten programs at each width. The comparisons do not isolate the cost of individual instructions.

The first clean replay of WebKit reproduced 18 of 20 listings exactly. In C reset only, WebKit exchanged the two operands of a register AND. At i32 offsets `567` and `56a` (hex), it copied `r15` into `r11` and ANDed with `r12` instead of copying `r12` and ANDing with `r15`. At i64 offsets `523` and `526`, the same exchange involved `rdi` and `r11`, with the result in `rsi`. A third capture matched all 20 original listings. The [replay check](transition_report.py) accepts only the two observed full listing hashes for each affected module. The [test](test_transition_runs.py) reconstructs both operand orders from the archive and checks that changing one source alone fails.

## How the timings were scored

Each timed operation is a single prepared, in-place call over 2,097,155 signed words. The [driver](rolling.js) resets state and copies the input before the timer starts. It checks every output, a 16-byte guard and all 64 recent cells after every call. Each instance gets two warmups. Startup, copying and worker delivery are outside the measurement.

The [first nine inputs](rejections.md) include Intervals. Short repeats 11 rejected and 10 valid readings, with 1,098,515 rejections in total. Irregular alternates rejected and valid runs of 1 to 32 readings, starting with a rejection. The five high bits of the seeded generator at each change determine the next length. It rejects 1,049,475 readings. We held Irregular out of all probes. The [independent checks](test_transition_runs.py) reconstruct both fixtures and verify the expected output hashes.

Every program occupies every timing position once in a schedule. Reversing the schedule also reverses instance creation, input order and engine order. The second run reverses width order. Each comparison uses the fastest competing median in that schedule. A lead or loss must exceed the largest absolute median gap between duplicate instances of Metal Lang, Prior, C tagged or the identical C and C++ modules. A tie requires equal medians. All four schedules must agree. Any zero sample makes the entire comparison uncertain.

The archive contains 98,304 timings in 6,656 rounds. The 1,024 exploratory rounds have no weight in the scores. The 5,632 scored rounds cover 11 inputs, two widths, four engines and four schedules. Firefox recorded 585 zero samples and WebKit 225. They affected 13 comparisons. We kept every sample.

The observer flagged CPU and I/O pressure and increases in CPU throttling counters in all four full runs. It also flagged memory pressure in the first i64 run. The two WebKit schedules in that run took 218.70 and 38.84 seconds overall, even though the measured calls in each totaled 10.68 seconds. In the second i64 run the schedules took 41.18 and 40.47 seconds. We have no explanation for the first discrepancy. These measurements cover one busy x86-64 host. Other architectures, other engines, other patterns and end-to-end application times remain untested here.

## Reproduce

Use the commit introducing this report. The [manifest](history/transitions/SHA256SUMS) covers every raw schedule, both sets of optimized listings, build records and path counts. Replay needs Python. A rebuild also needs the [recorded tools](history/transitions/builds.json), Rust’s wasm32-unknown-unknown target and the [browser prerequisites](README.md).

The timing compiler used this report’s `src/wasm_batch.s` on [26990e6](https://github.com/ParkerrDev/metal-lang/commit/26990e6c08d1801ea84aa76d4afc34e78e6b3bdb). Compiler hashes use GNU Binutils 2.47 `objcopy --strip-debug`. The Metal Lang help text and both default Wasm builds matched Prior. The [native search update](https://github.com/ParkerrDev/metal-lang/commit/4e293a6be7824ebff53fe5351edc910d06ccb376) landed during testing. The compiler rebuilt on [92b28d3](https://github.com/ParkerrDev/metal-lang/commit/92b28d30bf346985629beb1f443f88d0632a57c5) reproduced both optimized modules, both default modules and the help text byte for byte.

| Artifact | SHA-256 |
| --- | --- |
| Prior compiler, stripped | `4fcd6ef15d5612d9f824688679900f7e32b472460b6c29fcfa677d1fe1c4b0ae` |
| Compiler used to build timed modules, stripped | `e23a0d37c5c6cf6190d48a280b919bcf22e9aa9c0cd8b16fd8755ef9138241cb` |
| Integrated compiler, stripped | `5ce69aa6ca6c03934c3c555ab8e0b81da3e69ffce992560c2e5509d429df1f46` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `26935154516135ba2d5ad578bb3deb145e1fc6d1dd79a7ab13c1f7b05dbde7ab` |

```sh
python3 bench/web/transition_report.py
python3 bench/web/test_transition_runs.py
make -j1 slop
root=build/web-bench
timed="$root/transitions/src-timed"
mkdir -p "$timed"
git archive 26990e6 Makefile src native | tar -x -C "$timed"
cp src/wasm_batch.s "$timed/src/"
make -j1 -C "$timed" slop
for pair in rolling/58a6239 window/2932f27 cursor/ada4f07 rejections/f713299 transitions/f9a723f; do
  rev=${pair#*/}
  src="$root/${pair%/*}/src-$rev"
  mkdir -p "$src"
  git archive "$rev" Makefile src native | tar -x -C "$src"
  make -j1 -C "$src" slop
  cp "$src/slop" "$root/$pair"
done
objcopy --strip-debug "$root/transitions/f9a723f" "$timed/prior"
objcopy --strip-debug "$timed/slop" "$timed/timed"
objcopy --strip-debug slop "$timed/current"
./slop --help >"$timed/help" 2>&1 || test $? = 1
sha256sum "$timed/prior" "$timed/timed" "$timed/current" "$timed/help" docs/downloads/slop-web.zip
python3 bench/web/rolling_runs.py
python3 bench/web/window_runs.py
python3 bench/web/cursor_runs.py
python3 bench/web/reject_runs.py
python3 bench/web/transition_runs.py
python3 bench/web/transition_failures.py
python3 bench/web/transition_report.py --rebuilt
```

The first four builders supply the earlier competitors. The last compiles both new C programs, probes and Metal Lang. It saves Clang assembly for the new peers, WABT disassembly and optimized Node listings. Capture WebKit separately with concurrent compilation disabled. The [reader](window_listing.py) replaces process-local pointers with labels and records relative branch targets.

```sh
python3 bench/web/window_webkit.py build/web-bench/transitions Prior Metal Lang C Zig 'C select' 'C groups' 'C bytes' 'C runs' 'C reset' 'C tagged'
python3 bench/web/transition_report.py --rebuilt --webkit
```

For new timings use fresh trial directories, an available CPU and another CPU for the observer. Keep the original archive for comparison.

```sh
cpu=27
python3 bench/web/transition_probes.py --cpu "$cpu"
python3 bench/web/transition_variants.py --cpu "$cpu"
python3 bench/web/transition_retry.py --cpu "$cpu"
python3 bench/web/transition_runs.py --trial first --cpu "$cpu"
python3 bench/web/transition_runs.py --trial second --cpu "$cpu"
python3 bench/web/transition_report.py --archive --input build/web-bench/transitions/new --rebuilt --webkit
```

## Which paths ran

The [counter script](transition_trace.py) adds three globals to separate copies of the Wasm and replays the same inputs, guards and cell checks outside the timing runs. The first two columns of counts show how often the loop chose each boundary. The last counts individual updates, including each first group and excluding the three tail readings. The counts matched across widths. The [independent model](test_transition_runs.py) also checks both fixed intervals and Irregular against these counts.

<!-- transition results -->

| Input | Program | 16-row boundary | 1,024-row boundary | Individually checked rows |
| --- | --- | --- | --- | --- |
| valid | Prior | 0 | 0 | 0 |
| valid | Slop | 0 | 0 | 0 |
| edges | Prior | 16,215 | 0 | 248,640 |
| edges | Slop | 16,215 | 0 | 248,640 |
| scattered | Prior | 3,014 | 2,048 | 2,079,484 |
| scattered | Slop | 3,028 | 2,048 | 2,079,348 |
| burst | Prior | 0 | 0 | 0 |
| burst | Slop | 0 | 0 | 0 |
| invalid | Prior | 0 | 0 | 0 |
| invalid | Slop | 0 | 0 | 0 |
| pulse | Prior | 1,024 | 0 | 16,384 |
| pulse | Slop | 1,024 | 0 | 16,384 |
| sparse | Prior | 8,059 | 1,837 | 1,479,228 |
| sparse | Slop | 8,059 | 1,837 | 1,479,228 |
| above | Prior | 0 | 0 | 0 |
| above | Slop | 0 | 0 | 0 |
| intervals | Prior | 8,858 | 2,048 | 1,575,580 |
| intervals | Slop | 0 | 0 | 340,080 |
| short | Prior | 2,927 | 2,048 | 2,010,864 |
| short | Slop | 0 | 0 | 599,184 |
| irregular | Prior | 6,698 | 2,033 | 1,746,532 |
| irregular | Slop | 6,581 | 764 | 757,768 |

## Time in the full schedules

Elapsed time includes startup, preparation, warmup, checks and shutdown. Timed seconds sum the individual calls used for scoring. The [observer times](history/transitions/elapsed.json) are in nanoseconds from the start of each run, in execution order.

| Width | Run | Order | Engine | Elapsed seconds | Timed seconds |
| --- | --- | --- | --- | --- | --- |
| i32 | first | forward | Node | 34.99 | 7.16 |
| i32 | first | forward | Chromium | 30.05 | 7.18 |
| i32 | first | forward | Firefox | 26.20 | 7.82 |
| i32 | first | forward | WebKit | 25.00 | 10.12 |
| i32 | first | reverse | WebKit | 24.86 | 10.13 |
| i32 | first | reverse | Firefox | 24.72 | 7.46 |
| i32 | first | reverse | Chromium | 28.00 | 6.75 |
| i32 | first | reverse | Node | 32.63 | 6.66 |
| i32 | second | forward | Node | 33.08 | 6.76 |
| i32 | second | forward | Chromium | 28.97 | 6.89 |
| i32 | second | forward | Firefox | 24.46 | 7.40 |
| i32 | second | forward | WebKit | 24.00 | 9.79 |
| i32 | second | reverse | WebKit | 23.49 | 9.74 |
| i32 | second | reverse | Firefox | 24.33 | 7.39 |
| i32 | second | reverse | Chromium | 27.90 | 6.77 |
| i32 | second | reverse | Node | 32.16 | 6.64 |
| i64 | first | forward | Node | 64.39 | 7.79 |
| i64 | first | forward | Chromium | 53.71 | 7.85 |
| i64 | first | forward | Firefox | 43.00 | 9.19 |
| i64 | first | forward | WebKit | 218.70 | 10.68 |
| i64 | first | reverse | WebKit | 38.84 | 10.68 |
| i64 | first | reverse | Firefox | 41.65 | 8.84 |
| i64 | first | reverse | Chromium | 50.83 | 7.77 |
| i64 | first | reverse | Node | 65.73 | 8.02 |
| i64 | second | forward | Node | 67.75 | 8.34 |
| i64 | second | forward | Chromium | 57.05 | 8.41 |
| i64 | second | forward | Firefox | 44.02 | 9.31 |
| i64 | second | forward | WebKit | 41.18 | 10.99 |
| i64 | second | reverse | WebKit | 40.47 | 11.32 |
| i64 | second | reverse | Firefox | 40.69 | 8.59 |
| i64 | second | reverse | Chromium | 50.30 | 7.40 |
| i64 | second | reverse | Node | 60.44 | 7.22 |

## Results across 88 cases

| Inputs | Slop against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| First nine | f9a723f | 4 | 9 | 59 | 0 |
| First nine | C groups | 35 | 6 | 31 | 0 |
| First nine | C tagged | 28 | 3 | 41 | 0 |
| First nine | Previous peers | 16 | 5 | 51 | 0 |
| First nine | All peers | 14 | 5 | 53 | 0 |
| All eleven | f9a723f | 8 | 10 | 70 | 0 |
| All eleven | C groups | 41 | 7 | 40 | 0 |
| All eleven | C tagged | 36 | 3 | 49 | 0 |
| All eleven | Previous peers | 18 | 7 | 63 | 0 |
| All eleven | All peers | 16 | 7 | 65 | 0 |

| Width | Engine | Input | f9a723f | C groups | C tagged | Previous peers | All peers | Fastest peer at least once | Zero samples |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Node | edges | uncertain | lead | lead | lead | lead | C groups | 0 |
| i32 | Node | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i32 | Node | burst | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Node | invalid | uncertain | lead | lead | lead | uncertain | C reset, C runs | 0 |
| i32 | Node | pulse | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Node | sparse | uncertain | lead | lead | lead | lead | C select | 0 |
| i32 | Node | above | uncertain | lead | uncertain | uncertain | uncertain | C reset, C runs, C tagged | 0 |
| i32 | Node | intervals | lead | lead | lead | lead | lead | C groups | 0 |
| i32 | Node | short | lead | uncertain | lead | uncertain | uncertain | C groups | 0 |
| i32 | Node | irregular | uncertain | lead | lead | uncertain | uncertain | C bytes, Zig | 0 |
| i32 | Chromium | valid | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Chromium | edges | uncertain | uncertain | lead | uncertain | uncertain | C groups, C runs | 0 |
| i32 | Chromium | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i32 | Chromium | burst | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i32 | Chromium | invalid | uncertain | lead | uncertain | uncertain | uncertain | C reset, C runs, C tagged | 0 |
| i32 | Chromium | pulse | uncertain | lead | lead | uncertain | uncertain | C reset, C runs | 0 |
| i32 | Chromium | sparse | uncertain | lead | lead | uncertain | uncertain | C select | 0 |
| i32 | Chromium | above | uncertain | lead | tie | uncertain | uncertain | C reset, C runs, C tagged | 0 |
| i32 | Chromium | intervals | lead | lead | lead | lead | lead | C groups, C tagged | 0 |
| i32 | Chromium | short | lead | uncertain | lead | uncertain | uncertain | C groups | 0 |
| i32 | Chromium | irregular | uncertain | lead | lead | uncertain | uncertain | C, C++, Zig | 0 |
| i32 | Firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C tagged | 6 |
| i32 | Firefox | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C tagged | 5 |
| i32 | Firefox | scattered | tie | tie | uncertain | tie | tie | C bytes, C groups, C reset, C runs, C select, C tagged | 0 |
| i32 | Firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C tagged | 9 |
| i32 | Firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C tagged, C++, Zig | 258 |
| i32 | Firefox | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C tagged | 2 |
| i32 | Firefox | sparse | uncertain | uncertain | uncertain | tie | tie | C bytes, C groups, C reset, C runs, C select, C tagged | 0 |
| i32 | Firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | C reset, C tagged | 269 |
| i32 | Firefox | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C, C groups, C reset, C tagged, C++, Zig | 1 |
| i32 | Firefox | short | uncertain | tie | uncertain | tie | tie | C groups, C reset, C tagged, Zig | 0 |
| i32 | Firefox | irregular | tie | uncertain | uncertain | tie | tie | C, C bytes, C groups, C reset, C runs, C select, C tagged, C++, Zig | 0 |
| i32 | WebKit | valid | tie | uncertain | uncertain | uncertain | uncertain | C, C bytes, C reset, C runs, C++, Zig | 0 |
| i32 | WebKit | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C reset, C runs, C tagged, C++, Zig | 0 |
| i32 | WebKit | scattered | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C select, C tagged | 0 |
| i32 | WebKit | burst | tie | uncertain | uncertain | uncertain | uncertain | C, C reset, C runs, C++, Zig | 0 |
| i32 | WebKit | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C reset, C runs, C tagged | 115 |
| i32 | WebKit | pulse | tie | uncertain | uncertain | uncertain | uncertain | C, C reset, C runs, C tagged, C++, Zig | 0 |
| i32 | WebKit | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C reset, C runs, C tagged, C++, Zig | 0 |
| i32 | WebKit | above | uncertain | uncertain | uncertain | uncertain | uncertain | C groups, C reset, C runs, C tagged | 110 |
| i32 | WebKit | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C reset, C tagged, C++ | 0 |
| i32 | WebKit | short | uncertain | uncertain | uncertain | uncertain | uncertain | C, C groups, C reset, C++, Zig | 0 |
| i32 | WebKit | irregular | uncertain | uncertain | uncertain | uncertain | uncertain | C, C reset, C runs, C tagged, C++, Rust, Zig | 0 |
| i64 | Node | valid | uncertain | lead | lead | lead | lead | C runs | 0 |
| i64 | Node | edges | uncertain | lead | lead | lead | lead | C groups, C runs | 0 |
| i64 | Node | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i64 | Node | burst | uncertain | lead | lead | lead | lead | C runs | 0 |
| i64 | Node | invalid | uncertain | lead | uncertain | uncertain | uncertain | C reset, C runs, C tagged | 0 |
| i64 | Node | pulse | uncertain | lead | lead | lead | lead | C reset, C runs | 0 |
| i64 | Node | sparse | uncertain | lead | lead | uncertain | uncertain | C select | 0 |
| i64 | Node | above | uncertain | lead | uncertain | uncertain | uncertain | C reset, C runs | 0 |
| i64 | Node | intervals | lead | lead | uncertain | lead | uncertain | C reset, C tagged | 0 |
| i64 | Node | short | lead | lead | lead | lead | lead | C reset, Zig | 0 |
| i64 | Node | irregular | uncertain | lead | lead | uncertain | uncertain | Zig | 0 |
| i64 | Chromium | valid | uncertain | lead | lead | uncertain | uncertain | C reset, C runs | 0 |
| i64 | Chromium | edges | uncertain | uncertain | lead | uncertain | uncertain | C groups, C reset, C runs | 0 |
| i64 | Chromium | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i64 | Chromium | burst | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i64 | Chromium | invalid | uncertain | lead | uncertain | uncertain | uncertain | C reset, C runs, C tagged | 0 |
| i64 | Chromium | pulse | uncertain | lead | lead | uncertain | uncertain | C runs | 0 |
| i64 | Chromium | sparse | uncertain | lead | lead | lead | lead | C select | 0 |
| i64 | Chromium | above | uncertain | lead | uncertain | uncertain | uncertain | C reset, C runs, C tagged | 0 |
| i64 | Chromium | intervals | lead | lead | lead | lead | lead | C reset | 0 |
| i64 | Chromium | short | lead | lead | lead | lead | lead | C reset, Zig | 0 |
| i64 | Chromium | irregular | uncertain | lead | lead | uncertain | uncertain | C, C++, Zig | 0 |
| i64 | Firefox | valid | uncertain | tie | tie | tie | tie | C bytes, C groups, C reset, C runs, C tagged | 0 |
| i64 | Firefox | edges | tie | tie | uncertain | tie | tie | C bytes, C groups, C reset, C runs, C tagged | 0 |
| i64 | Firefox | scattered | tie | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C select, C tagged | 0 |
| i64 | Firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C tagged | 1 |
| i64 | Firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C groups, C reset, C runs, C tagged | 13 |
| i64 | Firefox | pulse | uncertain | tie | tie | tie | tie | C bytes, C groups, C reset, C runs, C tagged | 0 |
| i64 | Firefox | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C select, C tagged, C++, Zig | 0 |
| i64 | Firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C reset, C runs, C tagged | 20 |
| i64 | Firefox | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C groups, C reset, C tagged, Zig | 1 |
| i64 | Firefox | short | uncertain | uncertain | uncertain | uncertain | uncertain | C groups | 0 |
| i64 | Firefox | irregular | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C reset, C runs, C select, C tagged, Zig | 0 |
| i64 | WebKit | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C reset, C runs, C tagged, C++ | 0 |
| i64 | WebKit | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C, C reset, C runs, C tagged, Zig | 0 |
| i64 | WebKit | scattered | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C reset, C runs, C select, C tagged | 0 |
| i64 | WebKit | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C, C reset, C runs, C tagged, C++, Zig | 0 |
| i64 | WebKit | invalid | tie | tie | uncertain | uncertain | uncertain | C, C bytes, C groups, C reset, C runs, C tagged, C++, Rust, Zig | 0 |
| i64 | WebKit | pulse | tie | uncertain | uncertain | uncertain | uncertain | C, C reset, C runs, C tagged, C++, Zig | 0 |
| i64 | WebKit | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C reset, C runs, C tagged, C++, Zig | 0 |
| i64 | WebKit | above | tie | tie | uncertain | uncertain | uncertain | C, C bytes, C groups, C reset, C runs, C tagged, C++, Rust, Zig | 0 |
| i64 | WebKit | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C, C groups, C reset, C tagged, C++, Zig | 0 |
| i64 | WebKit | short | uncertain | uncertain | uncertain | uncertain | uncertain | C, C reset, C tagged, C++, Zig | 0 |
| i64 | WebKit | irregular | uncertain | uncertain | uncertain | uncertain | uncertain | C, C reset, C runs, C tagged, C++, Zig | 0 |

## Module size and generated instructions

Wasm gives the module size in bytes. V8 gives optimized instruction bytes in the batch function. WebKit counts conditional moves across that function. Empty cells indicate that no WebKit listing was collected.

| Program | i32 Wasm | i32 V8 | i32 WebKit | i64 Wasm | i64 V8 | i64 WebKit |
| --- | --- | --- | --- | --- | --- | --- |
| Prior | 1554 | 2000 | 9 | 1472 | 2000 | 9 |
| Reset | 1558 | 1992 |  | 1476 | 1992 |  |
| Branch | 1642 | 2444 |  | 1557 | 2380 |  |
| Inline | 1796 | 2312 |  | 1702 | 2248 |  |
| Narrow | 1558 | 2052 |  | 1475 | 1992 |  |
| After | 1558 | 1992 |  | 1476 | 1992 |  |
| Long | 1558 | 1992 |  | 1476 | 2056 |  |
| Pairs | 1558 | 2116 |  | 1476 | 1988 |  |
| Direct | 1565 | 1992 |  | 1483 | 2056 |  |
| Limit | 1562 | 2072 |  | 1480 | 2008 |  |
| Tagged | 1571 | 2000 |  | 1489 | 2000 |  |
| Mixed | 1559 | 1992 |  | 1477 | 1992 |  |
| Early | 1566 | 2056 |  | 1484 | 2056 |  |
| Slop | 1571 | 2000 | 9 | 1489 | 2000 | 9 |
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

## Recorded conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The raw files include monitoring gaps. No external acceptance test ran.

| Raw samples | CPU | Observations | Flags |
| --- | --- | --- | --- |
| [i32 probes](history/transitions/i32-probes.json) | 27 | 22 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 variants](history/transitions/i32-variants.json) | 27 | 22 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 retry](history/transitions/i32-retry.json) | 27 | 25 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 first](history/transitions/i32-first.json) | 27 | 229 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 second](history/transitions/i32-second.json) | 27 | 221 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 probes](history/transitions/i64-probes.json) | 27 | 34 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64 variants](history/transitions/i64-variants.json) | 27 | 38 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64 retry](history/transitions/i64-retry.json) | 27 | 41 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 first](history/transitions/i64-first.json) | 27 | 579 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [i64 second](history/transitions/i64-second.json) | 27 | 404 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Median milliseconds per prepared call

Each cell summarizes eight exploratory or sixteen final samples. B marks a second instance of the same module. Clang emitted identical modules for the original C and C++ loops.

### Probes run, forward order

| Width | Engine | Input | Prior | Reset | Branch | Inline | Narrow | C groups | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | intervals | 2.746 | 1.768 | 1.897 | 1.796 | 1.836 | 2.044 | 2.388 | 2.724 |
| i32 | Node | edges | 1.751 | 1.840 | 1.738 | 1.915 | 1.931 | 1.807 | 2.340 | 1.787 |
| i32 | Node | pulse | 1.460 | 1.561 | 1.545 | 1.702 | 2.153 | 2.094 | 2.420 | 1.521 |
| i32 | Node | sparse | 2.776 | 2.909 | 2.943 | 2.959 | 2.907 | 3.563 | 3.276 | 2.799 |
| i32 | Node | scattered | 2.621 | 2.760 | 2.642 | 2.746 | 2.612 | 3.479 | 6.022 | 2.837 |
| i32 | Chromium | intervals | 2.700 | 1.700 | 1.600 | 1.600 | 1.750 | 2.000 | 2.250 | 2.600 |
| i32 | Chromium | edges | 1.700 | 1.800 | 1.700 | 1.600 | 1.800 | 1.950 | 2.300 | 1.800 |
| i32 | Chromium | pulse | 1.500 | 1.600 | 1.600 | 1.550 | 2.000 | 2.100 | 2.250 | 1.500 |
| i32 | Chromium | sparse | 2.750 | 2.800 | 2.900 | 2.850 | 2.700 | 3.600 | 3.050 | 2.850 |
| i32 | Chromium | scattered | 2.700 | 2.650 | 2.700 | 2.700 | 2.700 | 3.400 | 5.800 | 2.600 |
| i64 | Node | intervals | 2.772 | 1.930 | 1.990 | 1.961 | 1.957 | 2.292 | 2.295 | 2.856 |
| i64 | Node | edges | 1.940 | 2.032 | 2.234 | 2.012 | 2.061 | 2.274 | 2.574 | 2.002 |
| i64 | Node | pulse | 1.643 | 1.734 | 1.743 | 1.713 | 2.194 | 2.258 | 2.455 | 1.644 |
| i64 | Node | sparse | 2.884 | 2.911 | 3.131 | 3.058 | 2.915 | 3.897 | 3.304 | 2.860 |
| i64 | Node | scattered | 2.763 | 2.763 | 2.801 | 2.795 | 2.745 | 3.701 | 6.187 | 2.731 |
| i64 | Chromium | intervals | 2.800 | 1.850 | 1.950 | 1.900 | 1.900 | 2.400 | 2.300 | 2.800 |
| i64 | Chromium | edges | 1.900 | 2.000 | 2.250 | 1.800 | 1.900 | 2.250 | 2.500 | 1.900 |
| i64 | Chromium | pulse | 1.850 | 1.750 | 1.800 | 1.950 | 2.200 | 2.550 | 2.600 | 1.800 |
| i64 | Chromium | sparse | 2.700 | 2.800 | 2.900 | 2.800 | 2.800 | 3.750 | 3.150 | 2.750 |
| i64 | Chromium | scattered | 2.500 | 2.600 | 2.600 | 2.600 | 2.500 | 3.500 | 5.600 | 2.550 |

### Probes run, reverse order

| Width | Engine | Input | Prior | Reset | Branch | Inline | Narrow | C groups | Zig | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | intervals | 2.688 | 1.785 | 1.851 | 1.757 | 1.794 | 2.020 | 2.398 | 2.719 |
| i32 | Node | edges | 1.819 | 1.969 | 1.809 | 1.783 | 1.931 | 1.885 | 2.467 | 1.855 |
| i32 | Node | pulse | 1.526 | 1.642 | 1.681 | 1.654 | 2.205 | 2.005 | 2.314 | 1.534 |
| i32 | Node | sparse | 2.923 | 3.014 | 3.182 | 3.068 | 2.933 | 3.841 | 3.339 | 2.904 |
| i32 | Node | scattered | 2.627 | 2.629 | 2.658 | 2.693 | 2.612 | 3.415 | 5.814 | 2.626 |
| i32 | Chromium | intervals | 2.550 | 1.650 | 1.600 | 1.500 | 1.700 | 1.950 | 2.200 | 2.750 |
| i32 | Chromium | edges | 1.900 | 1.800 | 1.850 | 1.800 | 2.000 | 2.350 | 2.800 | 1.950 |
| i32 | Chromium | pulse | 1.500 | 1.500 | 1.500 | 1.500 | 2.100 | 2.000 | 2.200 | 1.500 |
| i32 | Chromium | sparse | 2.950 | 2.800 | 2.900 | 2.800 | 2.800 | 3.600 | 3.050 | 2.950 |
| i32 | Chromium | scattered | 2.850 | 2.850 | 2.900 | 2.800 | 2.800 | 3.550 | 5.950 | 2.900 |
| i64 | Node | intervals | 2.574 | 1.840 | 1.880 | 1.823 | 1.776 | 2.113 | 2.167 | 2.585 |
| i64 | Node | edges | 1.907 | 1.947 | 2.145 | 1.864 | 1.882 | 2.097 | 2.411 | 1.818 |
| i64 | Node | pulse | 1.565 | 1.659 | 1.731 | 1.769 | 2.088 | 2.158 | 2.309 | 1.573 |
| i64 | Node | sparse | 2.734 | 2.766 | 2.979 | 2.885 | 2.763 | 3.664 | 3.236 | 2.726 |
| i64 | Node | scattered | 2.548 | 2.562 | 2.580 | 2.571 | 2.563 | 3.385 | 5.671 | 2.542 |
| i64 | Chromium | intervals | 2.600 | 1.700 | 1.900 | 1.800 | 1.800 | 2.200 | 2.200 | 2.600 |
| i64 | Chromium | edges | 1.850 | 1.800 | 2.100 | 1.800 | 1.800 | 2.150 | 2.350 | 1.850 |
| i64 | Chromium | pulse | 1.600 | 1.600 | 1.700 | 1.600 | 2.000 | 2.350 | 2.350 | 1.650 |
| i64 | Chromium | sparse | 2.750 | 2.700 | 2.900 | 2.850 | 2.700 | 3.750 | 3.100 | 2.700 |
| i64 | Chromium | scattered | 2.600 | 2.550 | 2.600 | 2.600 | 2.600 | 3.450 | 5.700 | 2.600 |

### Variants run, forward order

| Width | Engine | Input | Prior | Reset | After | Long | Pairs | Direct | C groups | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.414 | 1.533 | 1.525 | 1.435 | 1.741 | 1.522 | 1.720 | 1.417 |
| i32 | Node | intervals | 2.483 | 1.644 | 1.611 | 1.670 | 1.675 | 1.653 | 1.832 | 2.482 |
| i32 | Node | edges | 1.710 | 1.820 | 1.831 | 1.721 | 1.994 | 1.830 | 1.764 | 1.712 |
| i32 | Node | pulse | 1.433 | 1.732 | 1.543 | 1.447 | 1.735 | 1.566 | 1.862 | 1.442 |
| i32 | Node | scattered | 2.583 | 2.582 | 2.570 | 2.582 | 2.606 | 2.584 | 3.278 | 2.577 |
| i32 | WebKit | valid | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | intervals | 3.000 | 2.500 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i32 | WebKit | edges | 2.500 | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | pulse | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | scattered | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.500 |
| i64 | Node | valid | 2.010 | 1.914 | 1.925 | 1.984 | 2.030 | 2.021 | 2.317 | 2.074 |
| i64 | Node | intervals | 2.870 | 2.236 | 1.990 | 2.025 | 2.133 | 1.987 | 2.363 | 2.898 |
| i64 | Node | edges | 2.041 | 2.254 | 2.261 | 2.280 | 2.343 | 2.227 | 2.263 | 2.309 |
| i64 | Node | pulse | 1.912 | 1.942 | 1.901 | 1.868 | 2.035 | 1.950 | 2.360 | 1.849 |
| i64 | Node | scattered | 2.852 | 2.793 | 2.815 | 2.808 | 2.822 | 2.838 | 3.670 | 2.844 |
| i64 | WebKit | valid | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.500 | 4.000 | 3.000 |
| i64 | WebKit | intervals | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.500 | 4.500 | 4.000 |
| i64 | WebKit | pulse | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.500 | 4.000 | 3.000 |
| i64 | WebKit | scattered | 4.000 | 3.500 | 4.000 | 4.000 | 4.500 | 4.000 | 6.000 | 4.000 |

### Variants run, reverse order

| Width | Engine | Input | Prior | Reset | After | Long | Pairs | Direct | C groups | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.478 | 1.555 | 1.568 | 1.474 | 1.727 | 1.552 | 1.754 | 1.461 |
| i32 | Node | intervals | 2.570 | 1.645 | 1.626 | 1.686 | 1.682 | 1.697 | 1.818 | 2.526 |
| i32 | Node | edges | 1.709 | 1.873 | 1.835 | 1.762 | 1.968 | 1.951 | 1.827 | 1.721 |
| i32 | Node | pulse | 1.450 | 1.548 | 1.563 | 1.458 | 1.740 | 1.545 | 1.891 | 1.440 |
| i32 | Node | scattered | 2.593 | 2.603 | 2.614 | 2.591 | 2.614 | 2.603 | 3.358 | 2.603 |
| i32 | WebKit | valid | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 |
| i32 | WebKit | intervals | 4.000 | 3.000 | 3.000 | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 |
| i32 | WebKit | edges | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 |
| i32 | WebKit | pulse | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | Node | valid | 1.578 | 1.658 | 1.716 | 1.630 | 1.730 | 1.667 | 2.088 | 1.615 |
| i64 | Node | intervals | 2.866 | 1.942 | 1.973 | 1.867 | 2.004 | 1.895 | 2.360 | 2.852 |
| i64 | Node | edges | 1.860 | 1.952 | 1.987 | 1.923 | 2.037 | 1.965 | 2.167 | 1.887 |
| i64 | Node | pulse | 1.685 | 1.831 | 1.810 | 1.654 | 1.761 | 1.804 | 2.201 | 1.680 |
| i64 | Node | scattered | 2.698 | 2.616 | 2.641 | 2.723 | 2.677 | 2.646 | 3.640 | 2.622 |
| i64 | WebKit | valid | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 |
| i64 | WebKit | intervals | 4.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 |
| i64 | WebKit | edges | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.500 |
| i64 | WebKit | scattered | 4.500 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |

### Retry run, forward order

| Width | Engine | Input | Prior | Reset | Long | Limit | Tagged | Mixed | Early | C groups |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.449 | 1.538 | 1.444 | 1.529 | 1.443 | 1.431 | 1.492 | 1.739 |
| i32 | Node | intervals | 2.796 | 1.837 | 1.864 | 1.778 | 1.746 | 1.723 | 1.914 | 2.014 |
| i32 | Node | short | 2.726 | 2.212 | 2.809 | 2.043 | 2.091 | 1.980 | 2.307 | 2.119 |
| i32 | Node | edges | 1.799 | 1.891 | 1.774 | 1.894 | 1.773 | 1.824 | 1.847 | 1.816 |
| i32 | Node | pulse | 1.467 | 1.536 | 1.448 | 1.601 | 1.515 | 1.439 | 1.523 | 1.877 |
| i32 | Node | sparse | 2.735 | 2.797 | 2.758 | 2.770 | 2.723 | 2.791 | 2.781 | 3.559 |
| i32 | Chromium | valid | 1.550 | 1.600 | 1.550 | 1.700 | 1.600 | 1.700 | 1.600 | 2.100 |
| i32 | Chromium | intervals | 2.600 | 1.700 | 1.700 | 1.700 | 1.800 | 1.900 | 1.900 | 2.100 |
| i32 | Chromium | short | 2.800 | 2.000 | 2.800 | 2.000 | 2.100 | 2.200 | 2.150 | 2.200 |
| i32 | Chromium | edges | 1.950 | 2.000 | 1.900 | 1.950 | 2.000 | 2.050 | 1.800 | 2.200 |
| i32 | Chromium | pulse | 1.600 | 1.500 | 1.600 | 1.600 | 1.500 | 1.600 | 1.600 | 2.100 |
| i32 | Chromium | sparse | 2.850 | 2.950 | 2.750 | 3.000 | 2.950 | 3.200 | 2.800 | 4.000 |
| i64 | Node | valid | 1.746 | 1.874 | 1.716 | 1.831 | 1.767 | 1.904 | 1.779 | 2.226 |
| i64 | Node | intervals | 2.882 | 1.996 | 1.888 | 1.994 | 1.916 | 1.987 | 2.010 | 2.348 |
| i64 | Node | short | 2.966 | 2.227 | 2.092 | 2.308 | 2.077 | 2.165 | 2.191 | 2.446 |
| i64 | Node | edges | 2.005 | 2.050 | 1.974 | 2.290 | 2.013 | 2.062 | 2.091 | 2.281 |
| i64 | Node | pulse | 1.779 | 1.894 | 1.798 | 1.874 | 1.838 | 1.893 | 1.868 | 2.346 |
| i64 | Node | sparse | 2.793 | 2.990 | 2.969 | 2.916 | 2.859 | 2.886 | 2.917 | 4.004 |
| i64 | Chromium | valid | 1.800 | 1.850 | 1.800 | 1.800 | 1.800 | 1.800 | 1.750 | 2.400 |
| i64 | Chromium | intervals | 2.800 | 1.950 | 2.000 | 2.000 | 1.900 | 1.900 | 2.050 | 2.350 |
| i64 | Chromium | short | 2.950 | 2.100 | 2.100 | 2.150 | 2.200 | 2.100 | 2.300 | 2.600 |
| i64 | Chromium | edges | 2.050 | 2.050 | 2.050 | 2.100 | 2.000 | 2.000 | 2.050 | 2.350 |
| i64 | Chromium | pulse | 1.800 | 1.800 | 1.800 | 1.850 | 1.850 | 1.850 | 1.800 | 2.500 |
| i64 | Chromium | sparse | 2.950 | 2.950 | 3.000 | 3.150 | 3.000 | 3.050 | 3.100 | 4.100 |

### Retry run, reverse order

| Width | Engine | Input | Prior | Reset | Long | Limit | Tagged | Mixed | Early | C groups |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.543 | 1.781 | 1.561 | 1.674 | 1.565 | 1.541 | 1.574 | 1.837 |
| i32 | Node | intervals | 2.712 | 1.764 | 1.829 | 1.706 | 1.699 | 1.674 | 1.913 | 1.975 |
| i32 | Node | short | 3.423 | 2.635 | 3.365 | 2.472 | 2.411 | 2.349 | 2.697 | 2.469 |
| i32 | Node | edges | 1.988 | 2.281 | 2.033 | 2.147 | 2.040 | 2.082 | 2.140 | 2.099 |
| i32 | Node | pulse | 1.641 | 1.824 | 1.614 | 1.682 | 1.660 | 1.660 | 1.748 | 2.326 |
| i32 | Node | sparse | 3.274 | 3.206 | 3.126 | 3.248 | 3.201 | 3.230 | 3.283 | 4.170 |
| i32 | Chromium | valid | 1.550 | 1.650 | 1.600 | 1.600 | 1.600 | 1.600 | 1.500 | 2.050 |
| i32 | Chromium | intervals | 2.750 | 1.700 | 1.700 | 1.650 | 1.700 | 1.850 | 1.850 | 1.900 |
| i32 | Chromium | short | 2.750 | 2.000 | 2.950 | 2.100 | 2.150 | 2.300 | 2.300 | 2.250 |
| i32 | Chromium | edges | 1.950 | 1.900 | 1.900 | 2.050 | 2.000 | 1.950 | 1.900 | 2.200 |
| i32 | Chromium | pulse | 1.600 | 1.650 | 1.700 | 1.750 | 1.850 | 1.950 | 1.800 | 2.500 |
| i32 | Chromium | sparse | 2.900 | 2.800 | 2.800 | 2.800 | 2.800 | 2.950 | 2.800 | 3.650 |
| i64 | Node | valid | 1.655 | 1.702 | 1.572 | 1.650 | 1.629 | 1.680 | 1.565 | 1.997 |
| i64 | Node | intervals | 2.591 | 1.814 | 1.783 | 1.858 | 1.780 | 1.907 | 1.851 | 2.251 |
| i64 | Node | short | 2.812 | 2.064 | 2.005 | 2.059 | 2.007 | 2.089 | 2.107 | 2.403 |
| i64 | Node | edges | 1.805 | 1.948 | 1.824 | 1.969 | 1.827 | 1.906 | 1.901 | 2.111 |
| i64 | Node | pulse | 1.590 | 1.688 | 1.634 | 1.681 | 1.579 | 1.684 | 1.620 | 2.141 |
| i64 | Node | sparse | 2.758 | 2.805 | 2.702 | 2.774 | 2.777 | 2.786 | 2.811 | 3.762 |
| i64 | Chromium | valid | 1.650 | 2.000 | 1.700 | 1.700 | 1.600 | 1.700 | 1.600 | 2.400 |
| i64 | Chromium | intervals | 2.650 | 1.850 | 1.750 | 1.800 | 1.750 | 1.750 | 1.800 | 2.250 |
| i64 | Chromium | short | 3.100 | 2.700 | 2.250 | 2.100 | 2.100 | 2.150 | 2.400 | 2.550 |
| i64 | Chromium | edges | 1.900 | 2.300 | 1.950 | 2.000 | 1.900 | 2.000 | 2.000 | 2.200 |
| i64 | Chromium | pulse | 1.850 | 2.150 | 1.800 | 1.850 | 1.800 | 1.900 | 1.850 | 2.550 |
| i64 | Chromium | sparse | 3.050 | 3.200 | 3.100 | 3.050 | 3.100 | 3.050 | 3.100 | 4.250 |

### First run, forward order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | C reset | C tagged | Slop B | Prior B | C tagged B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.486 | 1.487 | 2.470 | 2.434 | 5.614 | 2.266 | 3.064 | 2.858 | 1.750 | 1.777 | 1.502 | 1.633 | 1.877 | 1.454 | 1.463 | 1.766 |
| i32 | Node | edges | 1.845 | 1.810 | 2.567 | 2.556 | 5.818 | 2.398 | 3.174 | 2.992 | 1.911 | 2.188 | 1.926 | 2.034 | 2.185 | 1.835 | 1.843 | 2.136 |
| i32 | Node | scattered | 2.849 | 2.927 | 6.534 | 6.624 | 8.835 | 6.126 | 7.143 | 3.112 | 3.676 | 3.156 | 3.160 | 3.304 | 3.198 | 2.826 | 2.779 | 3.260 |
| i32 | Node | burst | 1.524 | 1.551 | 2.588 | 2.674 | 5.957 | 2.308 | 3.614 | 3.178 | 1.926 | 1.866 | 1.639 | 1.657 | 1.853 | 1.543 | 1.591 | 1.963 |
| i32 | Node | invalid | 0.448 | 0.454 | 1.339 | 1.360 | 1.722 | 1.198 | 1.833 | 2.937 | 1.241 | 1.312 | 0.473 | 0.467 | 0.486 | 0.451 | 0.455 | 0.480 |
| i32 | Node | pulse | 1.459 | 1.577 | 2.441 | 2.417 | 5.670 | 2.215 | 3.070 | 2.859 | 1.971 | 1.789 | 1.511 | 1.689 | 1.768 | 1.537 | 1.532 | 1.742 |
| i32 | Node | sparse | 2.743 | 2.722 | 3.301 | 3.287 | 6.232 | 3.077 | 4.646 | 2.877 | 3.595 | 3.008 | 3.144 | 3.158 | 3.183 | 2.732 | 2.750 | 3.151 |
| i32 | Node | above | 0.454 | 0.462 | 1.297 | 1.296 | 1.738 | 1.175 | 1.842 | 2.838 | 1.246 | 1.324 | 0.460 | 0.471 | 0.484 | 0.448 | 0.456 | 0.482 |
| i32 | Node | intervals | 1.652 | 2.519 | 2.287 | 2.289 | 3.635 | 2.348 | 2.768 | 3.196 | 1.894 | 2.811 | 2.887 | 2.093 | 2.026 | 1.679 | 2.637 | 1.970 |
| i32 | Node | short | 2.175 | 3.052 | 2.439 | 2.359 | 3.587 | 2.389 | 2.800 | 3.300 | 2.209 | 3.071 | 3.388 | 2.754 | 2.527 | 2.145 | 3.006 | 2.635 |
| i32 | Node | irregular | 3.149 | 3.164 | 3.315 | 3.328 | 4.863 | 3.210 | 3.931 | 3.363 | 3.424 | 3.198 | 3.375 | 3.539 | 3.472 | 3.172 | 3.100 | 3.387 |
| i32 | Chromium | valid | 1.500 | 1.500 | 2.400 | 2.350 | 5.600 | 2.200 | 3.250 | 2.800 | 2.000 | 1.900 | 1.600 | 1.700 | 1.900 | 1.700 | 1.500 | 1.900 |
| i32 | Chromium | edges | 1.850 | 1.800 | 2.400 | 2.400 | 5.650 | 2.300 | 3.450 | 2.900 | 2.000 | 2.200 | 2.000 | 2.100 | 2.300 | 2.150 | 1.800 | 2.300 |
| i32 | Chromium | scattered | 2.700 | 2.600 | 5.800 | 5.950 | 8.400 | 5.800 | 7.050 | 2.900 | 3.400 | 3.000 | 3.150 | 3.100 | 3.100 | 2.700 | 2.700 | 3.000 |
| i32 | Chromium | burst | 1.500 | 1.500 | 2.300 | 2.300 | 5.600 | 2.200 | 3.200 | 2.850 | 2.000 | 1.900 | 1.600 | 1.700 | 1.900 | 1.800 | 1.500 | 1.900 |
| i32 | Chromium | invalid | 0.500 | 0.500 | 1.300 | 1.300 | 1.700 | 1.200 | 1.750 | 2.800 | 1.200 | 0.900 | 0.500 | 0.500 | 0.500 | 0.450 | 0.400 | 0.400 |
| i32 | Chromium | pulse | 1.600 | 1.700 | 2.400 | 2.500 | 6.050 | 2.400 | 3.450 | 3.150 | 2.200 | 2.100 | 1.700 | 1.700 | 1.900 | 1.900 | 1.600 | 2.100 |
| i32 | Chromium | sparse | 3.100 | 3.050 | 3.550 | 3.600 | 7.000 | 3.400 | 4.900 | 3.200 | 4.100 | 3.450 | 3.500 | 3.600 | 3.600 | 3.300 | 3.100 | 3.600 |
| i32 | Chromium | above | 0.500 | 0.400 | 1.300 | 1.300 | 1.700 | 1.200 | 1.800 | 2.850 | 1.300 | 1.000 | 0.500 | 0.500 | 0.500 | 0.500 | 0.450 | 0.500 |
| i32 | Chromium | intervals | 1.600 | 2.600 | 2.200 | 2.200 | 3.400 | 2.200 | 2.800 | 3.100 | 1.900 | 2.700 | 2.750 | 2.000 | 1.900 | 1.900 | 2.600 | 1.900 |
| i32 | Chromium | short | 2.000 | 2.700 | 2.300 | 2.250 | 4.100 | 2.300 | 2.650 | 3.050 | 2.200 | 3.000 | 3.100 | 2.500 | 2.500 | 2.400 | 2.800 | 2.600 |
| i32 | Chromium | irregular | 3.050 | 3.150 | 3.250 | 3.150 | 5.100 | 3.300 | 4.150 | 3.400 | 3.700 | 3.250 | 3.450 | 3.650 | 3.650 | 3.450 | 3.150 | 3.400 |
| i32 | Firefox | valid | 2.000 | 1.000 | 3.000 | 4.000 | 6.000 | 3.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 1.000 | 3.500 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 3.000 | 6.500 | 6.000 | 9.000 | 6.000 | 8.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 4.000 | 3.000 | 6.000 | 3.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 |
| i32 | Firefox | invalid | 0.000 | 0.000 | 1.500 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.500 | 1.000 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.500 | 2.000 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 3.500 | 4.000 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 |
| i32 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 0.500 | 0.000 |
| i32 | Firefox | intervals | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i32 | Firefox | short | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 3.000 | 2.500 |
| i32 | Firefox | irregular | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i32 | WebKit | valid | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 |
| i32 | WebKit | edges | 3.000 | 3.000 | 4.000 | 4.000 | 5.500 | 4.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.500 |
| i32 | WebKit | scattered | 3.500 | 3.000 | 6.000 | 6.000 | 8.000 | 7.000 | 8.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 |
| i32 | WebKit | burst | 2.000 | 2.000 | 3.000 | 3.000 | 4.500 | 3.000 | 5.000 | 5.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i32 | WebKit | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 5.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 4.500 | 3.000 | 5.000 | 5.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 |
| i32 | WebKit | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 5.500 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 5.000 |
| i32 | WebKit | above | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | intervals | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 4.000 | 5.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | short | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | irregular | 4.000 | 3.500 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 |
| i64 | Node | valid | 1.643 | 1.706 | 2.615 | 2.646 | 5.367 | 2.505 | 3.257 | 3.080 | 2.255 | 1.994 | 1.855 | 2.107 | 2.023 | 1.636 | 1.619 | 1.901 |
| i64 | Node | edges | 2.029 | 1.987 | 2.785 | 2.859 | 5.517 | 2.602 | 3.695 | 3.219 | 2.335 | 2.441 | 2.351 | 2.393 | 2.425 | 2.060 | 2.037 | 2.428 |
| i64 | Node | scattered | 2.637 | 2.618 | 5.710 | 5.768 | 8.027 | 6.075 | 6.907 | 2.993 | 3.505 | 2.985 | 3.168 | 3.089 | 3.022 | 2.629 | 2.683 | 3.062 |
| i64 | Node | burst | 1.753 | 1.707 | 2.428 | 2.478 | 5.138 | 2.543 | 3.509 | 3.284 | 2.225 | 2.085 | 1.915 | 2.060 | 2.053 | 1.747 | 1.662 | 2.097 |
| i64 | Node | invalid | 1.222 | 1.246 | 1.658 | 1.648 | 1.944 | 1.552 | 2.344 | 3.087 | 2.787 | 1.572 | 1.259 | 1.279 | 1.257 | 1.208 | 1.257 | 1.297 |
| i64 | Node | pulse | 1.829 | 1.984 | 2.782 | 2.781 | 5.611 | 2.701 | 3.558 | 3.297 | 2.444 | 2.179 | 2.239 | 2.169 | 2.317 | 1.925 | 1.898 | 2.360 |
| i64 | Node | sparse | 3.142 | 3.006 | 3.468 | 3.621 | 6.425 | 3.676 | 4.800 | 3.210 | 4.261 | 3.643 | 3.472 | 3.529 | 3.697 | 3.186 | 3.163 | 3.777 |
| i64 | Node | above | 1.228 | 1.197 | 1.601 | 1.631 | 2.033 | 1.539 | 2.180 | 2.932 | 2.596 | 1.486 | 1.241 | 1.238 | 1.240 | 1.201 | 1.191 | 1.224 |
| i64 | Node | intervals | 1.925 | 2.750 | 2.370 | 2.300 | 3.267 | 2.304 | 2.773 | 3.368 | 2.174 | 2.909 | 2.977 | 2.120 | 2.022 | 1.811 | 2.622 | 2.021 |
| i64 | Node | short | 2.130 | 3.047 | 2.471 | 2.411 | 3.448 | 2.429 | 2.966 | 3.095 | 2.459 | 3.254 | 3.379 | 2.347 | 2.527 | 2.112 | 2.911 | 2.519 |
| i64 | Node | irregular | 3.401 | 3.187 | 3.290 | 3.292 | 4.451 | 3.255 | 4.013 | 3.392 | 3.555 | 3.470 | 3.461 | 3.569 | 3.644 | 3.344 | 3.288 | 3.764 |
| i64 | Chromium | valid | 1.700 | 1.700 | 2.600 | 2.500 | 5.450 | 2.600 | 3.750 | 3.350 | 2.550 | 2.100 | 2.000 | 2.100 | 2.300 | 1.800 | 1.700 | 2.300 |
| i64 | Chromium | edges | 2.150 | 2.200 | 2.950 | 2.900 | 5.800 | 2.700 | 3.800 | 3.400 | 2.400 | 2.450 | 2.500 | 2.500 | 2.800 | 2.200 | 2.100 | 2.800 |
| i64 | Chromium | scattered | 2.950 | 2.800 | 5.950 | 6.000 | 8.500 | 5.800 | 7.750 | 3.200 | 3.800 | 3.300 | 3.500 | 3.450 | 3.350 | 2.750 | 2.950 | 3.600 |
| i64 | Chromium | burst | 1.700 | 1.650 | 2.500 | 2.500 | 5.150 | 2.550 | 3.450 | 3.300 | 2.350 | 2.000 | 1.950 | 2.000 | 2.200 | 1.750 | 1.700 | 2.350 |
| i64 | Chromium | invalid | 1.200 | 1.150 | 1.600 | 1.600 | 1.950 | 1.600 | 2.200 | 3.000 | 1.650 | 1.450 | 1.200 | 1.200 | 1.200 | 1.250 | 1.200 | 1.200 |
| i64 | Chromium | pulse | 1.900 | 1.800 | 2.700 | 2.700 | 5.500 | 2.600 | 3.800 | 3.300 | 2.600 | 2.250 | 2.100 | 2.200 | 2.450 | 1.800 | 1.750 | 2.450 |
| i64 | Chromium | sparse | 2.900 | 3.000 | 3.450 | 3.400 | 6.000 | 3.400 | 4.600 | 3.100 | 4.150 | 3.400 | 3.400 | 3.450 | 3.700 | 3.050 | 3.050 | 3.700 |
| i64 | Chromium | above | 1.100 | 1.100 | 1.600 | 1.550 | 1.900 | 1.500 | 2.100 | 3.100 | 1.600 | 1.400 | 1.100 | 1.100 | 1.100 | 1.100 | 1.100 | 1.100 |
| i64 | Chromium | intervals | 1.950 | 2.800 | 2.500 | 2.500 | 3.600 | 2.350 | 2.950 | 3.450 | 2.400 | 3.050 | 3.100 | 2.200 | 2.250 | 1.900 | 2.850 | 2.250 |
| i64 | Chromium | short | 2.050 | 2.900 | 2.500 | 2.500 | 3.900 | 2.400 | 2.800 | 3.200 | 2.500 | 3.100 | 3.300 | 2.350 | 2.600 | 2.000 | 2.850 | 2.500 |
| i64 | Chromium | irregular | 3.250 | 3.200 | 3.200 | 3.250 | 4.700 | 3.100 | 4.000 | 3.400 | 3.700 | 3.400 | 3.550 | 3.600 | 3.700 | 3.300 | 3.150 | 3.700 |
| i64 | Firefox | valid | 2.000 | 1.500 | 4.000 | 3.500 | 7.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 3.500 | 4.500 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 7.000 | 7.500 | 11.000 | 8.000 | 9.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 4.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 3.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 3.000 | 4.000 | 7.000 | 3.000 | 4.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 2.500 | 3.000 | 4.500 | 4.000 | 8.000 | 4.500 | 5.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 2.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 1.000 |
| i64 | Firefox | intervals | 2.000 | 3.000 | 6.000 | 6.500 | 5.000 | 3.000 | 3.500 | 3.000 | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | Firefox | short | 2.000 | 3.000 | 9.000 | 9.000 | 5.000 | 3.000 | 3.000 | 4.000 | 2.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 |
| i64 | Firefox | irregular | 3.000 | 3.500 | 6.000 | 6.000 | 6.000 | 4.000 | 4.500 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | valid | 2.500 | 3.000 | 4.000 | 4.000 | 5.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.500 | 4.000 |
| i64 | WebKit | edges | 3.000 | 2.500 | 3.500 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 |
| i64 | WebKit | scattered | 3.000 | 4.000 | 6.000 | 6.000 | 8.000 | 6.500 | 9.000 | 5.000 | 5.500 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 5.000 |
| i64 | WebKit | burst | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | sparse | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 |
| i64 | WebKit | above | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | intervals | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | short | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | irregular | 4.000 | 3.000 | 3.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.500 | 4.000 | 5.000 |

### First run, reverse order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | C reset | C tagged | Slop B | Prior B | C tagged B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.399 | 1.401 | 2.324 | 2.338 | 5.482 | 2.156 | 3.610 | 2.773 | 1.710 | 1.703 | 1.448 | 1.559 | 1.689 | 1.402 | 1.398 | 1.726 |
| i32 | Node | edges | 1.702 | 1.695 | 2.396 | 2.381 | 5.544 | 2.266 | 3.390 | 2.813 | 1.777 | 2.009 | 1.845 | 1.893 | 2.023 | 1.708 | 1.703 | 2.026 |
| i32 | Node | scattered | 2.554 | 2.562 | 5.807 | 5.826 | 8.025 | 5.722 | 6.496 | 2.825 | 3.300 | 2.820 | 2.930 | 2.965 | 2.930 | 2.569 | 2.567 | 2.944 |
| i32 | Node | burst | 1.424 | 1.435 | 2.337 | 2.360 | 5.573 | 2.185 | 3.037 | 2.820 | 1.737 | 1.716 | 1.458 | 1.586 | 1.738 | 1.457 | 1.441 | 1.732 |
| i32 | Node | invalid | 0.433 | 0.441 | 1.266 | 1.263 | 1.673 | 1.153 | 1.815 | 2.780 | 1.215 | 1.230 | 0.460 | 0.462 | 0.465 | 0.452 | 0.430 | 0.447 |
| i32 | Node | pulse | 1.438 | 1.437 | 2.281 | 2.236 | 5.561 | 2.183 | 3.032 | 2.845 | 1.866 | 1.736 | 1.478 | 1.613 | 1.729 | 1.428 | 1.443 | 1.732 |
| i32 | Node | sparse | 2.730 | 2.752 | 3.299 | 3.252 | 6.236 | 3.095 | 4.149 | 2.848 | 3.526 | 3.011 | 3.059 | 3.068 | 3.137 | 2.727 | 2.721 | 3.122 |
| i32 | Node | above | 0.451 | 0.445 | 1.255 | 1.244 | 1.647 | 1.139 | 1.781 | 2.733 | 1.196 | 1.236 | 0.461 | 0.445 | 0.460 | 0.440 | 0.450 | 0.457 |
| i32 | Node | intervals | 1.537 | 2.456 | 2.141 | 2.143 | 3.409 | 2.149 | 2.633 | 3.021 | 1.798 | 2.646 | 2.671 | 1.972 | 1.863 | 1.537 | 2.472 | 1.865 |
| i32 | Node | short | 1.944 | 2.708 | 2.208 | 2.212 | 3.410 | 2.225 | 2.607 | 2.976 | 2.072 | 2.893 | 3.001 | 2.536 | 2.352 | 1.943 | 2.746 | 2.353 |
| i32 | Node | irregular | 2.927 | 2.909 | 3.042 | 3.016 | 4.417 | 2.944 | 3.536 | 3.024 | 3.158 | 3.042 | 3.124 | 3.174 | 3.160 | 2.928 | 2.888 | 3.172 |
| i32 | Chromium | valid | 1.500 | 1.400 | 2.200 | 2.200 | 5.500 | 2.200 | 3.200 | 2.800 | 1.900 | 1.900 | 1.600 | 1.700 | 1.800 | 1.500 | 1.500 | 1.800 |
| i32 | Chromium | edges | 1.800 | 1.700 | 2.400 | 2.400 | 5.550 | 2.300 | 3.300 | 2.800 | 2.000 | 2.100 | 1.900 | 2.100 | 2.200 | 1.700 | 1.700 | 2.150 |
| i32 | Chromium | scattered | 2.600 | 2.650 | 5.750 | 5.800 | 8.200 | 5.700 | 6.700 | 2.850 | 3.400 | 2.900 | 3.000 | 3.100 | 3.000 | 2.600 | 2.600 | 3.000 |
| i32 | Chromium | burst | 1.500 | 1.500 | 2.200 | 2.200 | 5.500 | 2.200 | 3.200 | 2.800 | 1.900 | 1.900 | 1.600 | 1.800 | 1.800 | 1.500 | 1.500 | 1.800 |
| i32 | Chromium | invalid | 0.400 | 0.400 | 1.300 | 1.250 | 1.600 | 1.100 | 1.800 | 2.700 | 1.200 | 0.900 | 0.450 | 0.500 | 0.500 | 0.400 | 0.500 | 0.500 |
| i32 | Chromium | pulse | 1.500 | 1.400 | 2.300 | 2.200 | 5.500 | 2.150 | 3.200 | 2.800 | 2.000 | 1.900 | 1.600 | 1.700 | 1.900 | 1.450 | 1.500 | 1.800 |
| i32 | Chromium | sparse | 2.800 | 2.700 | 3.200 | 3.200 | 6.150 | 3.050 | 4.100 | 2.800 | 3.600 | 3.100 | 3.100 | 3.200 | 3.150 | 2.800 | 2.700 | 3.200 |
| i32 | Chromium | above | 0.500 | 0.400 | 1.300 | 1.300 | 1.600 | 1.100 | 1.800 | 2.750 | 1.200 | 0.900 | 0.400 | 0.450 | 0.500 | 0.450 | 0.500 | 0.450 |
| i32 | Chromium | intervals | 1.600 | 2.500 | 2.200 | 2.200 | 3.500 | 2.150 | 2.650 | 3.100 | 1.900 | 2.700 | 2.700 | 1.950 | 1.900 | 1.600 | 2.500 | 1.900 |
| i32 | Chromium | short | 2.000 | 2.700 | 2.250 | 2.200 | 4.000 | 2.300 | 2.600 | 3.000 | 2.100 | 2.900 | 3.000 | 2.400 | 2.500 | 2.000 | 2.700 | 2.600 |
| i32 | Chromium | irregular | 3.000 | 2.950 | 3.000 | 3.000 | 4.400 | 3.000 | 3.600 | 3.100 | 3.300 | 3.100 | 3.200 | 3.300 | 3.250 | 3.000 | 2.900 | 3.300 |
| i32 | Firefox | valid | 1.000 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.500 | 3.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 |
| i32 | Firefox | edges | 1.500 | 2.000 | 4.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 3.000 | 6.000 | 6.000 | 8.500 | 6.000 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | Firefox | burst | 2.000 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 |
| i32 | Firefox | invalid | 0.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 0.000 | 0.500 | 0.000 | 0.500 | 0.000 | 1.000 |
| i32 | Firefox | pulse | 2.000 | 1.500 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 2.500 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 |
| i32 | Firefox | above | 0.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.500 | 0.000 | 0.000 | 1.000 |
| i32 | Firefox | intervals | 1.000 | 3.000 | 3.000 | 2.000 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i32 | Firefox | short | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i32 | Firefox | irregular | 3.000 | 3.000 | 4.000 | 3.500 | 5.000 | 4.000 | 5.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |
| i32 | WebKit | edges | 3.000 | 4.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 8.000 | 8.000 | 11.000 | 8.000 | 8.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 |
| i32 | WebKit | burst | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 1.000 | 2.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | pulse | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | sparse | 4.500 | 5.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 5.000 | 6.000 | 5.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 |
| i32 | WebKit | above | 1.000 | 1.000 | 2.000 | 2.000 | 3.500 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | intervals | 3.000 | 4.000 | 4.000 | 4.000 | 6.000 | 3.000 | 4.000 | 5.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i32 | WebKit | short | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.500 |
| i32 | WebKit | irregular | 4.000 | 4.000 | 5.000 | 5.000 | 7.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 |
| i64 | Node | valid | 1.893 | 1.902 | 2.818 | 2.836 | 5.669 | 2.734 | 3.602 | 3.392 | 2.377 | 2.279 | 2.189 | 2.324 | 2.313 | 1.905 | 1.891 | 2.284 |
| i64 | Node | edges | 2.115 | 2.087 | 2.821 | 2.859 | 5.576 | 2.710 | 3.970 | 3.272 | 2.389 | 2.466 | 2.373 | 2.465 | 2.486 | 2.134 | 2.092 | 2.512 |
| i64 | Node | scattered | 2.887 | 2.847 | 6.267 | 6.259 | 8.742 | 6.419 | 7.649 | 3.289 | 3.812 | 3.372 | 3.467 | 3.393 | 3.348 | 2.880 | 2.851 | 3.366 |
| i64 | Node | burst | 1.755 | 1.754 | 2.594 | 2.596 | 5.506 | 2.584 | 3.381 | 3.212 | 2.222 | 2.143 | 1.947 | 2.118 | 2.105 | 1.759 | 1.753 | 2.114 |
| i64 | Node | invalid | 1.389 | 1.427 | 1.784 | 1.750 | 2.066 | 1.645 | 2.406 | 3.160 | 2.868 | 1.658 | 1.480 | 1.362 | 1.541 | 1.370 | 1.337 | 1.425 |
| i64 | Node | pulse | 1.815 | 1.822 | 2.670 | 2.669 | 5.620 | 2.653 | 3.430 | 3.235 | 2.354 | 2.178 | 2.007 | 2.136 | 2.152 | 1.832 | 1.846 | 2.169 |
| i64 | Node | sparse | 3.119 | 3.146 | 3.525 | 3.577 | 6.797 | 3.547 | 4.922 | 3.234 | 4.118 | 3.644 | 3.597 | 3.524 | 3.573 | 3.050 | 3.066 | 3.512 |
| i64 | Node | above | 1.348 | 1.330 | 1.676 | 1.723 | 2.053 | 1.652 | 2.354 | 3.134 | 2.563 | 1.573 | 1.261 | 1.296 | 1.428 | 1.351 | 1.227 | 1.368 |
| i64 | Node | intervals | 1.985 | 2.893 | 2.531 | 2.534 | 3.544 | 2.408 | 3.044 | 3.417 | 2.340 | 3.179 | 3.174 | 2.165 | 2.201 | 1.994 | 2.889 | 2.180 |
| i64 | Node | short | 2.220 | 3.092 | 2.674 | 2.618 | 3.620 | 2.474 | 3.051 | 3.461 | 2.578 | 3.508 | 3.498 | 2.523 | 2.656 | 2.237 | 3.063 | 2.652 |
| i64 | Node | irregular | 3.247 | 3.119 | 3.286 | 3.244 | 4.612 | 3.175 | 3.871 | 3.353 | 3.618 | 3.456 | 3.501 | 3.571 | 3.618 | 3.232 | 3.176 | 3.643 |
| i64 | Chromium | valid | 1.750 | 1.750 | 2.500 | 2.500 | 5.200 | 2.500 | 3.400 | 3.100 | 2.400 | 2.050 | 1.900 | 2.000 | 2.200 | 1.700 | 2.000 | 2.200 |
| i64 | Chromium | edges | 2.000 | 1.900 | 2.600 | 2.700 | 5.250 | 2.500 | 3.400 | 3.100 | 2.200 | 2.300 | 2.300 | 2.200 | 2.500 | 1.950 | 2.300 | 2.600 |
| i64 | Chromium | scattered | 2.750 | 2.700 | 6.050 | 6.050 | 8.550 | 6.100 | 7.600 | 3.200 | 3.800 | 3.300 | 3.400 | 3.400 | 3.400 | 2.800 | 2.800 | 3.400 |
| i64 | Chromium | burst | 1.700 | 1.700 | 2.500 | 2.500 | 5.200 | 2.500 | 3.500 | 3.100 | 2.350 | 2.000 | 1.950 | 2.000 | 2.200 | 1.700 | 2.100 | 2.300 |
| i64 | Chromium | invalid | 1.200 | 1.200 | 1.600 | 1.700 | 2.000 | 1.500 | 2.200 | 3.100 | 1.600 | 1.500 | 1.200 | 1.200 | 1.200 | 1.200 | 1.100 | 1.200 |
| i64 | Chromium | pulse | 1.800 | 1.750 | 2.600 | 2.600 | 5.350 | 2.550 | 3.500 | 3.200 | 2.450 | 2.100 | 2.050 | 2.100 | 2.350 | 1.750 | 2.100 | 2.300 |
| i64 | Chromium | sparse | 2.900 | 3.000 | 3.300 | 3.350 | 6.150 | 3.300 | 4.600 | 3.200 | 4.000 | 3.400 | 3.500 | 3.500 | 3.600 | 2.900 | 3.100 | 3.600 |
| i64 | Chromium | above | 1.200 | 1.200 | 1.700 | 1.600 | 2.000 | 1.550 | 2.100 | 3.100 | 1.700 | 1.500 | 1.300 | 1.200 | 1.200 | 1.200 | 1.200 | 1.200 |
| i64 | Chromium | intervals | 1.900 | 2.900 | 2.500 | 2.500 | 3.500 | 2.400 | 2.900 | 3.400 | 2.350 | 3.050 | 3.200 | 2.100 | 2.300 | 1.900 | 2.900 | 2.200 |
| i64 | Chromium | short | 2.200 | 3.050 | 2.550 | 2.600 | 4.300 | 2.400 | 3.000 | 3.400 | 2.650 | 3.350 | 3.400 | 2.500 | 2.650 | 2.100 | 3.050 | 2.700 |
| i64 | Chromium | irregular | 3.400 | 3.200 | 3.300 | 3.300 | 4.750 | 3.300 | 4.050 | 3.400 | 3.800 | 3.500 | 3.600 | 3.600 | 3.800 | 3.400 | 3.300 | 3.800 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 3.500 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 7.000 | 7.000 | 10.000 | 7.000 | 8.000 | 3.000 | 4.000 | 3.500 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.500 | 4.000 | 7.000 | 3.500 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.500 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 3.500 | 3.000 | 7.000 | 3.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 5.000 | 4.000 | 8.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.500 | 3.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | intervals | 2.000 | 3.000 | 6.000 | 6.000 | 5.000 | 3.000 | 3.000 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | Firefox | short | 2.000 | 3.000 | 9.000 | 8.500 | 5.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 4.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 |
| i64 | Firefox | irregular | 3.000 | 3.000 | 6.000 | 6.000 | 6.000 | 4.000 | 4.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 6.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 |
| i64 | WebKit | scattered | 4.000 | 4.000 | 8.000 | 8.000 | 11.000 | 8.000 | 8.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 |
| i64 | WebKit | burst | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 |
| i64 | WebKit | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 5.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | sparse | 5.000 | 4.000 | 6.000 | 6.000 | 10.000 | 6.000 | 6.000 | 5.000 | 6.000 | 5.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | above | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 4.000 | 5.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 |
| i64 | WebKit | intervals | 3.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 | 3.500 | 5.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | short | 4.000 | 4.000 | 4.000 | 4.000 | 5.500 | 4.000 | 4.000 | 4.500 | 3.000 | 5.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | irregular | 4.500 | 4.000 | 5.000 | 5.000 | 7.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 |

### Second run, forward order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | C reset | C tagged | Slop B | Prior B | C tagged B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.420 | 1.417 | 2.352 | 2.381 | 5.549 | 2.166 | 2.997 | 2.812 | 1.843 | 1.707 | 1.460 | 1.578 | 1.724 | 1.417 | 1.426 | 1.715 |
| i32 | Node | edges | 1.709 | 1.710 | 2.425 | 2.424 | 5.578 | 2.272 | 3.009 | 2.823 | 1.766 | 2.015 | 1.845 | 1.904 | 2.039 | 1.719 | 1.713 | 2.041 |
| i32 | Node | scattered | 2.598 | 2.611 | 5.869 | 5.869 | 8.189 | 5.805 | 6.585 | 2.870 | 3.353 | 2.842 | 2.969 | 3.001 | 3.013 | 2.606 | 2.619 | 2.988 |
| i32 | Node | burst | 1.550 | 1.551 | 2.490 | 2.566 | 6.074 | 2.367 | 3.293 | 3.084 | 1.866 | 1.858 | 1.585 | 1.724 | 1.870 | 1.551 | 1.553 | 1.867 |
| i32 | Node | invalid | 0.439 | 0.437 | 1.247 | 1.247 | 1.631 | 1.129 | 1.800 | 2.744 | 1.210 | 1.267 | 0.450 | 0.457 | 0.455 | 0.446 | 0.430 | 0.457 |
| i32 | Node | pulse | 1.459 | 1.461 | 2.400 | 2.385 | 5.579 | 2.235 | 3.186 | 2.836 | 1.891 | 1.781 | 1.507 | 1.640 | 1.757 | 1.451 | 1.471 | 1.747 |
| i32 | Node | sparse | 2.731 | 2.719 | 3.282 | 3.291 | 6.262 | 3.076 | 4.458 | 2.873 | 3.594 | 3.002 | 3.082 | 3.089 | 3.174 | 2.741 | 2.741 | 3.148 |
| i32 | Node | above | 0.444 | 0.451 | 1.260 | 1.257 | 1.650 | 1.135 | 1.794 | 2.748 | 1.200 | 1.265 | 0.466 | 0.461 | 0.472 | 0.446 | 0.430 | 0.467 |
| i32 | Node | intervals | 1.555 | 2.494 | 2.196 | 2.172 | 3.492 | 2.171 | 2.655 | 3.069 | 1.847 | 2.700 | 2.711 | 1.992 | 1.889 | 1.564 | 2.489 | 1.881 |
| i32 | Node | short | 1.955 | 2.732 | 2.232 | 2.225 | 3.421 | 2.237 | 2.612 | 2.991 | 2.056 | 2.918 | 2.998 | 2.574 | 2.373 | 1.965 | 2.742 | 2.364 |
| i32 | Node | irregular | 2.962 | 2.927 | 3.067 | 3.062 | 4.462 | 2.971 | 3.602 | 3.063 | 3.247 | 3.067 | 3.154 | 3.239 | 3.208 | 2.967 | 2.931 | 3.193 |
| i32 | Chromium | valid | 1.500 | 1.500 | 2.300 | 2.300 | 5.600 | 2.200 | 3.250 | 2.800 | 1.900 | 1.900 | 1.650 | 1.700 | 1.900 | 1.500 | 1.450 | 1.900 |
| i32 | Chromium | edges | 1.800 | 1.800 | 2.400 | 2.400 | 5.600 | 2.300 | 3.300 | 2.900 | 2.000 | 2.200 | 2.000 | 2.100 | 2.200 | 1.800 | 1.800 | 2.200 |
| i32 | Chromium | scattered | 2.700 | 2.700 | 5.850 | 5.800 | 8.500 | 5.800 | 6.900 | 2.900 | 3.400 | 2.900 | 3.100 | 3.100 | 3.000 | 2.700 | 2.700 | 3.000 |
| i32 | Chromium | burst | 1.500 | 1.450 | 2.300 | 2.200 | 5.600 | 2.200 | 3.200 | 2.800 | 1.900 | 1.900 | 1.600 | 1.700 | 1.800 | 1.500 | 1.500 | 1.900 |
| i32 | Chromium | invalid | 0.400 | 0.450 | 1.300 | 1.300 | 1.650 | 1.150 | 1.750 | 2.750 | 1.200 | 0.900 | 0.500 | 0.450 | 0.450 | 0.500 | 0.500 | 0.500 |
| i32 | Chromium | pulse | 1.550 | 1.500 | 2.300 | 2.300 | 5.600 | 2.250 | 3.450 | 2.900 | 2.100 | 1.900 | 1.650 | 1.700 | 1.900 | 1.500 | 1.600 | 1.900 |
| i32 | Chromium | sparse | 2.800 | 2.700 | 3.200 | 3.250 | 6.300 | 3.100 | 4.300 | 2.800 | 3.600 | 3.100 | 3.100 | 3.200 | 3.200 | 2.750 | 2.700 | 3.300 |
| i32 | Chromium | above | 0.500 | 0.500 | 1.300 | 1.300 | 1.700 | 1.100 | 1.800 | 2.800 | 1.200 | 0.900 | 0.500 | 0.500 | 0.500 | 0.450 | 0.500 | 0.500 |
| i32 | Chromium | intervals | 1.650 | 2.600 | 2.200 | 2.200 | 3.500 | 2.200 | 2.700 | 3.100 | 1.900 | 2.700 | 2.800 | 2.000 | 1.900 | 1.600 | 2.500 | 1.900 |
| i32 | Chromium | short | 2.000 | 2.800 | 2.250 | 2.250 | 3.650 | 2.300 | 2.600 | 3.000 | 2.100 | 3.000 | 3.000 | 2.450 | 2.600 | 2.000 | 2.800 | 2.600 |
| i32 | Chromium | irregular | 3.000 | 2.950 | 3.000 | 3.050 | 4.500 | 3.000 | 3.700 | 3.100 | 3.300 | 3.100 | 3.200 | 3.300 | 3.300 | 3.000 | 3.000 | 3.300 |
| i32 | Firefox | valid | 1.000 | 1.500 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 3.000 | 6.000 | 6.000 | 8.500 | 6.000 | 7.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 |
| i32 | Firefox | burst | 1.500 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 |
| i32 | Firefox | invalid | 0.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.000 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 3.500 | 7.000 | 4.000 | 5.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i32 | Firefox | above | 0.000 | 0.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 |
| i32 | Firefox | intervals | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 2.500 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.000 |
| i32 | Firefox | short | 2.000 | 3.000 | 3.000 | 2.500 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 |
| i32 | Firefox | irregular | 3.000 | 3.000 | 3.500 | 3.000 | 5.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i32 | WebKit | valid | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.000 | 3.500 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i32 | WebKit | edges | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.000 | 3.500 | 4.000 | 4.000 | 3.500 | 4.000 | 3.000 | 3.000 | 4.000 |
| i32 | WebKit | scattered | 3.000 | 3.000 | 6.000 | 6.000 | 8.000 | 7.000 | 8.000 | 4.500 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 |
| i32 | WebKit | burst | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 |
| i32 | WebKit | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i32 | WebKit | sparse | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 4.500 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 |
| i32 | WebKit | above | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.500 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | intervals | 2.000 | 3.000 | 3.000 | 2.500 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 |
| i32 | WebKit | short | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 4.500 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | irregular | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| i64 | Node | valid | 1.821 | 1.876 | 2.642 | 2.601 | 5.373 | 2.594 | 3.472 | 3.208 | 2.240 | 2.138 | 1.976 | 2.122 | 2.152 | 1.777 | 1.837 | 2.119 |
| i64 | Node | edges | 2.064 | 2.092 | 2.759 | 2.795 | 6.014 | 2.709 | 3.763 | 3.173 | 2.355 | 2.411 | 2.287 | 2.370 | 2.369 | 2.109 | 1.976 | 2.416 |
| i64 | Node | scattered | 2.862 | 2.879 | 6.270 | 6.262 | 8.854 | 6.499 | 7.695 | 3.268 | 3.847 | 3.251 | 3.471 | 3.392 | 3.358 | 2.855 | 2.841 | 3.310 |
| i64 | Node | burst | 1.943 | 1.972 | 2.703 | 2.814 | 6.038 | 2.669 | 3.996 | 3.352 | 2.352 | 2.212 | 2.063 | 2.206 | 2.162 | 1.910 | 1.885 | 2.277 |
| i64 | Node | invalid | 1.590 | 1.693 | 1.925 | 1.961 | 2.356 | 1.832 | 2.706 | 3.559 | 3.084 | 1.915 | 1.631 | 1.670 | 1.634 | 1.608 | 1.656 | 1.577 |
| i64 | Node | pulse | 2.014 | 2.026 | 2.818 | 2.725 | 6.268 | 2.680 | 3.523 | 3.361 | 2.540 | 2.315 | 2.210 | 2.212 | 2.265 | 1.962 | 1.935 | 2.295 |
| i64 | Node | sparse | 3.177 | 3.311 | 3.954 | 3.988 | 6.902 | 3.854 | 5.286 | 3.641 | 4.714 | 3.937 | 4.100 | 3.963 | 3.926 | 3.279 | 3.293 | 3.848 |
| i64 | Node | above | 1.365 | 1.491 | 1.750 | 1.745 | 2.180 | 1.655 | 2.493 | 3.318 | 2.871 | 1.655 | 1.345 | 1.357 | 1.358 | 1.369 | 1.295 | 1.306 |
| i64 | Node | intervals | 2.122 | 3.110 | 2.757 | 2.671 | 3.787 | 2.576 | 3.223 | 3.745 | 2.464 | 3.385 | 3.395 | 2.319 | 2.362 | 2.086 | 3.028 | 2.410 |
| i64 | Node | short | 2.416 | 3.215 | 2.710 | 2.740 | 3.797 | 2.539 | 3.236 | 3.658 | 2.718 | 3.657 | 3.599 | 2.604 | 2.663 | 2.300 | 3.192 | 2.754 |
| i64 | Node | irregular | 3.355 | 3.305 | 3.433 | 3.431 | 4.661 | 3.313 | 4.096 | 3.478 | 3.706 | 3.541 | 3.652 | 3.757 | 3.792 | 3.346 | 3.267 | 3.724 |
| i64 | Chromium | valid | 1.800 | 1.800 | 2.800 | 2.750 | 6.050 | 2.700 | 3.800 | 3.350 | 2.500 | 2.250 | 2.150 | 2.100 | 2.500 | 1.900 | 1.850 | 2.500 |
| i64 | Chromium | edges | 2.100 | 2.150 | 2.950 | 2.950 | 5.800 | 2.900 | 3.850 | 3.500 | 2.650 | 2.600 | 2.500 | 2.500 | 2.700 | 2.200 | 2.100 | 2.700 |
| i64 | Chromium | scattered | 3.100 | 3.100 | 6.850 | 6.650 | 9.650 | 6.950 | 8.250 | 3.400 | 4.000 | 3.600 | 3.800 | 3.700 | 3.800 | 3.200 | 3.050 | 3.600 |
| i64 | Chromium | burst | 2.000 | 1.900 | 3.000 | 2.900 | 5.850 | 2.850 | 4.000 | 3.650 | 2.550 | 2.300 | 2.150 | 2.200 | 2.600 | 2.000 | 1.900 | 2.450 |
| i64 | Chromium | invalid | 1.450 | 1.400 | 1.850 | 1.900 | 2.200 | 1.750 | 2.400 | 3.300 | 1.900 | 1.700 | 1.500 | 1.500 | 1.500 | 1.450 | 1.500 | 1.400 |
| i64 | Chromium | pulse | 1.900 | 1.900 | 2.700 | 2.700 | 5.550 | 2.700 | 3.700 | 3.350 | 2.550 | 2.250 | 2.150 | 2.200 | 2.400 | 1.900 | 1.900 | 2.500 |
| i64 | Chromium | sparse | 3.100 | 3.300 | 3.700 | 3.600 | 6.600 | 3.650 | 5.200 | 3.300 | 4.400 | 3.600 | 3.800 | 3.800 | 3.950 | 3.200 | 3.200 | 3.800 |
| i64 | Chromium | above | 1.350 | 1.300 | 1.800 | 1.800 | 2.200 | 1.700 | 2.300 | 3.350 | 1.800 | 1.550 | 1.350 | 1.400 | 1.450 | 1.350 | 1.350 | 1.400 |
| i64 | Chromium | intervals | 2.100 | 3.000 | 2.600 | 2.600 | 3.600 | 2.500 | 3.050 | 3.550 | 2.500 | 3.300 | 3.350 | 2.200 | 2.400 | 2.050 | 2.950 | 2.400 |
| i64 | Chromium | short | 2.400 | 3.300 | 2.800 | 2.800 | 3.800 | 2.700 | 3.200 | 3.650 | 2.750 | 3.550 | 3.700 | 2.700 | 2.950 | 2.400 | 3.250 | 2.900 |
| i64 | Chromium | irregular | 3.350 | 3.200 | 3.300 | 3.350 | 4.800 | 3.250 | 4.000 | 3.600 | 3.950 | 3.550 | 3.600 | 3.700 | 3.950 | 3.450 | 3.300 | 3.900 |
| i64 | Firefox | valid | 2.000 | 1.000 | 3.000 | 4.000 | 7.500 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.500 | 4.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 7.000 | 7.000 | 10.000 | 7.000 | 8.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 4.000 | 7.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 1.000 | 2.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 4.000 | 4.000 | 7.500 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 4.500 | 5.000 | 8.000 | 5.000 | 6.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 3.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | intervals | 2.000 | 3.000 | 7.000 | 6.000 | 5.000 | 3.000 | 3.000 | 4.000 | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | Firefox | short | 3.000 | 3.000 | 9.000 | 9.000 | 5.000 | 3.000 | 3.000 | 4.000 | 2.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 |
| i64 | Firefox | irregular | 3.000 | 3.000 | 6.000 | 6.000 | 6.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 4.000 |
| i64 | WebKit | valid | 2.000 | 2.500 | 4.000 | 3.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | edges | 3.000 | 2.500 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 3.000 | 3.000 | 6.500 | 6.500 | 9.000 | 7.000 | 9.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 |
| i64 | WebKit | burst | 2.000 | 2.000 | 3.500 | 3.000 | 5.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | sparse | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.500 | 4.500 | 5.000 |
| i64 | WebKit | above | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | intervals | 3.000 | 3.000 | 2.500 | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 3.000 | 5.000 | 4.000 | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | short | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 4.000 | 5.000 | 5.000 | 4.500 | 5.000 | 4.500 | 4.500 | 5.000 |
| i64 | WebKit | irregular | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 5.000 | 5.000 | 6.000 | 5.500 | 5.500 | 5.000 | 5.000 | 5.000 | 5.000 |

### Second run, reverse order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | C reset | C tagged | Slop B | Prior B | C tagged B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.399 | 1.402 | 2.215 | 2.287 | 5.481 | 2.136 | 3.963 | 2.784 | 1.715 | 1.702 | 1.441 | 1.574 | 1.872 | 1.407 | 1.401 | 1.874 |
| i32 | Node | edges | 1.696 | 1.684 | 2.378 | 2.375 | 5.516 | 2.247 | 3.036 | 2.807 | 1.738 | 1.989 | 1.822 | 1.896 | 2.022 | 1.715 | 1.698 | 2.014 |
| i32 | Node | scattered | 2.568 | 2.574 | 5.776 | 5.785 | 7.861 | 5.689 | 6.495 | 2.828 | 3.285 | 2.762 | 2.965 | 2.932 | 2.934 | 2.571 | 2.568 | 2.938 |
| i32 | Node | burst | 1.401 | 1.400 | 2.308 | 2.295 | 5.479 | 2.156 | 2.979 | 2.788 | 1.686 | 1.696 | 1.432 | 1.562 | 1.690 | 1.400 | 1.400 | 1.703 |
| i32 | Node | invalid | 0.456 | 0.459 | 1.240 | 1.243 | 1.619 | 1.138 | 1.778 | 2.731 | 1.198 | 1.213 | 0.472 | 0.475 | 0.472 | 0.457 | 0.448 | 0.470 |
| i32 | Node | pulse | 1.445 | 1.423 | 2.227 | 2.275 | 5.493 | 2.165 | 3.033 | 2.809 | 1.858 | 1.705 | 1.470 | 1.580 | 1.730 | 1.426 | 1.425 | 1.748 |
| i32 | Node | sparse | 2.705 | 2.680 | 3.253 | 3.200 | 6.039 | 3.043 | 4.612 | 2.789 | 3.474 | 2.985 | 3.009 | 3.049 | 3.076 | 2.708 | 2.688 | 3.082 |
| i32 | Node | above | 0.467 | 0.457 | 1.240 | 1.258 | 1.628 | 1.120 | 1.775 | 2.746 | 1.185 | 1.223 | 0.476 | 0.477 | 0.473 | 0.460 | 0.462 | 0.473 |
| i32 | Node | intervals | 1.535 | 2.481 | 2.161 | 2.148 | 3.415 | 2.144 | 2.660 | 3.041 | 1.851 | 2.663 | 2.691 | 1.968 | 1.857 | 1.538 | 2.455 | 1.858 |
| i32 | Node | short | 1.941 | 2.718 | 2.206 | 2.198 | 3.429 | 2.217 | 2.579 | 2.962 | 2.048 | 2.893 | 2.989 | 2.544 | 2.380 | 1.974 | 2.707 | 2.339 |
| i32 | Node | irregular | 2.945 | 2.916 | 3.064 | 3.052 | 4.429 | 2.951 | 3.552 | 3.042 | 3.209 | 3.089 | 3.168 | 3.250 | 3.184 | 2.950 | 2.928 | 3.193 |
| i32 | Chromium | valid | 1.500 | 1.500 | 2.200 | 2.200 | 5.500 | 2.200 | 3.250 | 2.800 | 1.900 | 1.900 | 1.600 | 1.700 | 1.850 | 1.400 | 1.500 | 1.900 |
| i32 | Chromium | edges | 1.700 | 1.800 | 2.400 | 2.400 | 5.600 | 2.200 | 3.300 | 2.900 | 1.900 | 2.100 | 1.900 | 2.000 | 2.150 | 1.700 | 1.800 | 2.200 |
| i32 | Chromium | scattered | 2.600 | 2.600 | 5.700 | 5.700 | 8.300 | 5.700 | 6.800 | 2.800 | 3.400 | 2.900 | 3.000 | 3.050 | 3.000 | 2.600 | 2.600 | 3.000 |
| i32 | Chromium | burst | 1.500 | 1.500 | 2.300 | 2.300 | 5.500 | 2.200 | 3.200 | 2.800 | 1.900 | 1.900 | 1.600 | 1.700 | 1.800 | 1.500 | 1.500 | 1.850 |
| i32 | Chromium | invalid | 0.500 | 0.400 | 1.250 | 1.300 | 1.600 | 1.100 | 1.800 | 2.700 | 1.200 | 0.900 | 0.400 | 0.500 | 0.500 | 0.400 | 0.450 | 0.450 |
| i32 | Chromium | pulse | 1.500 | 1.500 | 2.250 | 2.200 | 5.500 | 2.200 | 3.200 | 2.800 | 2.000 | 1.900 | 1.600 | 1.700 | 1.800 | 1.450 | 1.500 | 1.850 |
| i32 | Chromium | sparse | 2.700 | 2.700 | 3.200 | 3.200 | 6.200 | 3.000 | 4.250 | 2.800 | 3.600 | 3.100 | 3.100 | 3.200 | 3.200 | 2.700 | 2.750 | 3.200 |
| i32 | Chromium | above | 0.500 | 0.500 | 1.250 | 1.300 | 1.600 | 1.100 | 1.700 | 2.700 | 1.200 | 0.900 | 0.450 | 0.500 | 0.500 | 0.450 | 0.400 | 0.500 |
| i32 | Chromium | intervals | 1.600 | 2.500 | 2.200 | 2.150 | 3.500 | 2.200 | 2.700 | 3.100 | 1.900 | 2.700 | 2.800 | 2.000 | 1.900 | 1.600 | 2.550 | 1.900 |
| i32 | Chromium | short | 2.000 | 2.700 | 2.200 | 2.200 | 3.400 | 2.200 | 2.600 | 3.000 | 2.100 | 2.900 | 3.100 | 2.400 | 2.600 | 2.000 | 2.750 | 2.550 |
| i32 | Chromium | irregular | 3.000 | 3.000 | 3.100 | 3.100 | 4.500 | 3.000 | 3.600 | 3.100 | 3.300 | 3.100 | 3.200 | 3.300 | 3.300 | 3.000 | 2.950 | 3.300 |
| i32 | Firefox | valid | 1.500 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 3.000 | 6.000 | 6.000 | 9.000 | 6.000 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 |
| i32 | Firefox | burst | 1.000 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 |
| i32 | Firefox | invalid | 0.000 | 0.500 | 2.000 | 2.000 | 2.000 | 1.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.500 |
| i32 | Firefox | pulse | 1.500 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 2.500 | 4.000 | 4.000 | 7.000 | 4.000 | 4.500 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.500 | 3.000 |
| i32 | Firefox | above | 0.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 | 0.500 |
| i32 | Firefox | intervals | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i32 | Firefox | short | 2.000 | 3.000 | 3.000 | 2.500 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.000 |
| i32 | Firefox | irregular | 3.000 | 3.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 4.500 | 5.000 | 4.500 | 4.000 | 3.500 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | edges | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 8.000 | 8.000 | 10.500 | 8.000 | 8.000 | 4.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | burst | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 |
| i32 | WebKit | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 1.000 | 2.000 | 0.000 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 |
| i32 | WebKit | pulse | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | sparse | 4.000 | 4.000 | 6.000 | 5.000 | 9.000 | 5.500 | 6.000 | 4.000 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 |
| i32 | WebKit | above | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 5.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| i32 | WebKit | intervals | 3.000 | 4.000 | 4.000 | 4.000 | 6.000 | 3.500 | 4.000 | 5.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i32 | WebKit | short | 3.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 5.000 | 3.500 | 5.000 | 3.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 |
| i32 | WebKit | irregular | 4.000 | 4.000 | 5.000 | 5.000 | 7.000 | 5.000 | 5.000 | 4.000 | 4.500 | 5.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 |
| i64 | Node | valid | 1.689 | 1.591 | 2.376 | 2.352 | 4.950 | 2.361 | 3.166 | 2.981 | 2.048 | 1.897 | 1.771 | 1.939 | 1.936 | 1.632 | 1.629 | 1.959 |
| i64 | Node | edges | 1.842 | 1.835 | 2.493 | 2.540 | 4.989 | 2.373 | 3.552 | 2.895 | 2.083 | 2.188 | 2.088 | 2.186 | 2.196 | 1.852 | 1.836 | 2.178 |
| i64 | Node | scattered | 2.576 | 2.569 | 5.722 | 5.706 | 7.867 | 5.705 | 6.870 | 2.998 | 3.429 | 3.013 | 3.097 | 3.068 | 3.018 | 2.595 | 2.565 | 3.030 |
| i64 | Node | burst | 1.580 | 1.605 | 2.364 | 2.439 | 4.948 | 2.336 | 3.058 | 2.921 | 2.009 | 1.878 | 1.757 | 1.923 | 1.911 | 1.594 | 1.579 | 1.899 |
| i64 | Node | invalid | 1.095 | 1.107 | 1.525 | 1.517 | 1.864 | 1.412 | 2.111 | 2.849 | 2.393 | 1.455 | 1.079 | 1.114 | 1.093 | 1.110 | 1.082 | 1.127 |
| i64 | Node | pulse | 1.598 | 1.655 | 2.445 | 2.385 | 4.929 | 2.355 | 3.163 | 2.957 | 2.129 | 1.932 | 1.823 | 1.905 | 1.931 | 1.572 | 1.600 | 1.929 |
| i64 | Node | sparse | 2.776 | 2.774 | 3.171 | 3.173 | 5.835 | 3.248 | 4.569 | 2.928 | 3.772 | 3.164 | 3.264 | 3.266 | 3.199 | 2.731 | 2.758 | 3.224 |
| i64 | Node | above | 1.066 | 1.056 | 1.548 | 1.522 | 1.859 | 1.402 | 2.170 | 2.877 | 2.361 | 1.359 | 1.059 | 1.081 | 1.118 | 1.050 | 1.093 | 1.078 |
| i64 | Node | intervals | 1.784 | 2.577 | 2.275 | 2.260 | 3.224 | 2.172 | 2.762 | 3.177 | 2.141 | 2.895 | 2.855 | 1.980 | 1.985 | 1.778 | 2.577 | 2.005 |
| i64 | Node | short | 2.083 | 2.785 | 2.373 | 2.383 | 3.374 | 2.237 | 2.802 | 3.177 | 2.322 | 3.054 | 3.138 | 2.276 | 2.364 | 2.036 | 2.790 | 2.472 |
| i64 | Node | irregular | 3.048 | 2.953 | 3.083 | 3.105 | 4.283 | 3.002 | 3.704 | 3.176 | 3.434 | 3.232 | 3.351 | 3.354 | 3.375 | 3.055 | 2.967 | 3.367 |
| i64 | Chromium | valid | 1.600 | 1.600 | 2.400 | 2.400 | 5.700 | 2.400 | 3.400 | 2.900 | 2.350 | 2.000 | 1.850 | 1.900 | 2.200 | 1.600 | 1.900 | 2.100 |
| i64 | Chromium | edges | 1.800 | 1.800 | 2.500 | 2.500 | 5.000 | 2.400 | 3.300 | 2.900 | 2.100 | 2.200 | 2.100 | 2.100 | 2.400 | 1.800 | 2.200 | 2.400 |
| i64 | Chromium | scattered | 2.600 | 2.550 | 5.600 | 5.600 | 7.900 | 5.600 | 7.100 | 3.000 | 3.500 | 3.000 | 3.150 | 3.100 | 3.200 | 2.500 | 2.600 | 3.200 |
| i64 | Chromium | burst | 1.600 | 1.700 | 2.400 | 2.400 | 5.100 | 2.400 | 3.450 | 3.100 | 2.300 | 1.950 | 1.900 | 2.100 | 2.250 | 1.700 | 2.000 | 2.350 |
| i64 | Chromium | invalid | 1.200 | 1.150 | 1.600 | 1.600 | 1.950 | 1.500 | 2.100 | 2.900 | 1.600 | 1.450 | 1.200 | 1.250 | 1.200 | 1.200 | 1.200 | 1.200 |
| i64 | Chromium | pulse | 1.600 | 1.650 | 2.450 | 2.400 | 5.000 | 2.300 | 3.300 | 2.950 | 2.300 | 2.000 | 1.900 | 1.900 | 2.200 | 1.600 | 1.950 | 2.150 |
| i64 | Chromium | sparse | 2.700 | 2.800 | 3.200 | 3.150 | 5.850 | 3.200 | 4.500 | 2.900 | 3.800 | 3.200 | 3.300 | 3.300 | 3.450 | 2.800 | 2.950 | 3.400 |
| i64 | Chromium | above | 1.100 | 1.100 | 1.600 | 1.550 | 1.900 | 1.500 | 2.000 | 2.900 | 1.600 | 1.400 | 1.100 | 1.100 | 1.100 | 1.100 | 1.100 | 1.200 |
| i64 | Chromium | intervals | 1.800 | 2.600 | 2.300 | 2.350 | 3.300 | 2.200 | 2.750 | 3.100 | 2.200 | 2.900 | 2.900 | 2.000 | 2.100 | 1.800 | 2.700 | 2.100 |
| i64 | Chromium | short | 2.000 | 2.800 | 2.400 | 2.400 | 3.750 | 2.250 | 2.700 | 3.100 | 2.400 | 3.100 | 3.300 | 2.300 | 2.500 | 2.000 | 2.800 | 2.500 |
| i64 | Chromium | irregular | 3.000 | 3.000 | 3.100 | 3.100 | 4.300 | 3.000 | 3.700 | 3.200 | 3.500 | 3.200 | 3.400 | 3.400 | 3.500 | 3.100 | 3.100 | 3.500 |
| i64 | Firefox | valid | 2.000 | 2.000 | 4.000 | 3.500 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 6.500 | 3.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 6.500 | 6.000 | 9.000 | 7.000 | 7.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.500 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | pulse | 2.000 | 1.500 | 3.500 | 3.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 |
| i64 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | intervals | 2.000 | 2.000 | 6.000 | 6.000 | 5.000 | 2.000 | 3.500 | 4.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 2.000 | 3.000 | 2.000 |
| i64 | Firefox | short | 2.000 | 3.000 | 9.000 | 9.000 | 4.500 | 3.000 | 3.000 | 3.000 | 2.000 | 3.500 | 3.500 | 2.500 | 3.000 | 2.000 | 3.000 | 2.000 |
| i64 | Firefox | irregular | 3.000 | 3.000 | 6.000 | 6.000 | 6.000 | 4.000 | 4.500 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | edges | 3.000 | 3.500 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | scattered | 4.000 | 4.000 | 8.000 | 8.000 | 11.500 | 8.000 | 9.000 | 5.000 | 6.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | burst | 3.500 | 3.000 | 6.000 | 6.000 | 9.000 | 5.500 | 6.000 | 5.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | invalid | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 2.500 | 4.000 | 5.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 5.000 | 5.500 | 9.000 | 6.000 | 6.000 | 5.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | sparse | 5.000 | 5.000 | 7.000 | 7.000 | 10.000 | 6.500 | 6.500 | 5.000 | 6.000 | 6.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | above | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 2.500 | 3.000 | 5.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 |
| i64 | WebKit | intervals | 4.000 | 5.000 | 5.000 | 4.000 | 6.000 | 4.000 | 5.000 | 5.000 | 4.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 4.000 | 2.000 |
| i64 | WebKit | short | 4.000 | 5.000 | 4.500 | 4.500 | 6.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 3.000 | 2.500 | 3.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | irregular | 5.000 | 5.000 | 5.000 | 5.000 | 7.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 3.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 |
