# Updating two valid readings in one SIMD block

With `--opt --simd`, Metal Lang can now apply two accepted readings in an eight-row block while preserving the order of the rolling sum. On Spray, Metal Lang led all seven other implementations in the three cases where it previously lost to Zig. On the same machine, Metal Lang also lost ground on regularly spaced readings and groups of three.

| Spray | Metal Lang in ms | Metal Lang at 173575b in ms | Zig in ms | Time saved against 173575b |
| --- | --- | --- | --- | --- |
| Node i32 | 1.556 to 1.627 | 2.325 to 2.443 | 2.068 to 2.139 | 32.4% to 33.9% |
| Chromium i32 | 1.650 to 1.700 | 2.400 | 2.100 to 2.150 | 29.2% to 31.3% |
| Node i64 | 2.084 to 2.309 | 2.567 to 2.647 | 2.361 to 2.491 | 12.8% to 18.8% |

Ranges cover four medians for each implementation in the same group. Percentages compare matched schedules using unrounded times.

Over [232 cases](#results), Metal Lang recorded 63 leads, 8 ties, 158 uncertain results and 3 losses against the fastest of six C implementations and Zig in each schedule. Of the 24 cases held out during development, 5 were leads, 1 was a tie, 16 were uncertain and 2 were losses. The [CSV](history/window-pairs/comparisons.csv) also has results against each implementation separately.

All three losses were i64. Zig beat Metal Lang on Dense and Triplets in Chromium. On Triplets in Node, Zig had the largest advantage in three schedules and C in the other. In the reverse run with no extra memories, Zig's 0.057 ms advantage fell inside the 0.113 ms gap between duplicate Metal Lang runs. C's 0.187 ms advantage exceeded that gap. This gives a loss against the field and an uncertain result against Zig alone.

Against the previous Metal Lang compiler there were 13 leads, 10 ties, 202 uncertain results and 7 losses. Node regressed on i32 Intervals, Switch and Gaps and i64 Valid and Dense. Chromium regressed on i64 Dense and Triplets. The largest relative slowdown was on i64 Dense in Node, where the new code took 22% to 40% longer. Dense has one accepted reading every 61 rows. The previous scan handled 34,379 single matches directly, with no exits for a pair. Valid never entered the vector scan, so its timing difference cannot be attributed to doing more work inside the scan.

## Why the scan stopped

[Metal Lang at 173575b](window-sparse.md) lost three comparisons on Spray. Zig won both widths in Node and i32 in Chromium. On this input 131,095 of 2,097,155 readings pass the guard. Valid readings fall at irregular positions. The [rolling sum](../../docs/web/rolling.kn) saves the latest 64 accepted values. A rejected reading returns −1 without changing that history.

Zig's [source](carry.zig.in) calls [push](events.zig) for each reading. The compiler inlines the update. The i32 Wasm assembly compares against 65,535 with `i32.le_u`, then branches to the update. The binary has these operations at offsets 0x167 and 0x168. At offsets 0x172 and 0x173 the i64 version branches past the update with `i64.gt_u` and `br_if`. In both [optimized V8 loops](history/window-pairs/code.json.gz) the rejected path needs no access to a saved reading.

The previous Metal Lang loop could update a single valid reading in a 32-byte block. At two matches it left the scan, processed the block individually and retried. It took this exit 16,995 times on i32 Spray and 10,540 times on i64 Spray. Each individual check can load and store a private cell even when the guard rejects the row.

## How the two updates work

The [new compiler](../../src/wasm_batch.s) uses eight readings per block at both widths. This requires `--opt --simd` and an exact unsigned bound such as 0 through 65,535. For a bound of 1,000, the high-bit test covers values up to 1,023. Metal Lang keeps the 32-byte rejection test and checks possible matches individually in that case. The default and scalar optimized rolling modules are unchanged.

Metal Lang combines two i32 or four i64 vector masks into one byte of bits in input order. With more than two bits set, it leaves the entire block untouched for the individual loop. Otherwise the count of trailing zeros identifies the first valid row. When there are two, 31 minus the count of leading zeros in the 32-bit mask identifies the second.

Both private updates run in input order. In a one-cell window the second update must subtract the reading just stored by the first. Metal Lang keeps the first output address and result on the Wasm stack. It saves the second input before writing rejection values over the block. It writes the second result, then the first. The two output positions are distinct. A separate output buffer starts one checked input length later.

An empty block normally needs only the rejection stores. After the first match, the loop handles empty blocks differently up to the original planned stop. When the mask is zero, `i32.ctz` returns 32. Masking that count with seven gives row zero, inside the block. Metal Lang selects the old private value, adds zero to the total, keeps the same cursor and selects the rejection result. Past the stop, it skips empty blocks again. The last byte before the stop is odd, so the saved marker cannot equal the aligned cursor when choosing a retry.

In the i64 V8 listing, `popcntl` at 0x31f counts the matches. The first index uses `tzcntl` and `andl`. Three conditional moves choose the replacement word, returned value and cursor increment. The code checks the saved count again before finding the last index with `lzcntl`. The [matching C implementation](window_pairs.c.in) uses the same eight-row rule. Its optimized V8 code also uses one instruction each for the population count and the two index operations.

## What the counters show

The [instrumented copies](window_pairs_trace.py) run outside timing. On Spray the new scan handled 82,029 single readings and 19,231 pairs directly. It skipped 59,241 empty blocks and used the conditional update on 94,763 more. The individual loop processed 55,036 rows at each width, down from 431,552 on i32 and 98,112 on i64.

A wider block also encounters more groups of three or more. On i64 Shower, individual work rose from 492,576 to 991,768 rows. On i64 Triplets it rose from 230,280 to 418,168. On i32 Triplets it fell from 529,408 to 418,168. On Triplets, 10,151 of 10,263 scans stopped on exactly three matches. Another 111 stopped on more than three. On Dense at both widths, one scan handled 34,379 single matches and no pairs. These counts do not measure the time spent on each path.

[Lean](../../proofs/WasmChunks.lean) checks lane order, selection of the two positions, empty updates, addresses, retries and the output and final state for a pair. The state proof assumes a valid update function. [Executable tests](../../tests/wasm.mjs) compare all 256 masks with the scalar method, including wraparound, stale cells, split outputs, page ends and window sizes one, two and 64. A [Python model](test_window_pairs.py) independently checks output hashes, rejection counts and execution counts on twelve patterns. The proofs do not cover translation from assembly into Wasm.

The i32 and i64 modules grew by 85 and 190 bytes. V8's optimized batch grew from 3,100 to 3,128 instruction bytes on i32 and shrank from 3,004 to 2,824 on i64. The [WebKit listings](history/window-pairs/webkit.json.gz) come from separate runs of one module with zero or eight extra live memories. They cannot identify the exact machine code of every instance during timing.

## Choosing the scan

Each experiment compared three candidates with 173575b on 13 inputs, in both orders in Node and WebKit. See the [prototype medians](#prototype-medians) and [raw records](#run-records). The examples below use forward Node medians from the same runtime. The scored comparison excludes all seven experiments.

| Experiment | Change and tradeoff |
| --- | --- |
| [Dual](window_dual.py) | Double updates a pair directly. Early computes the mask before the empty check. Keep visits each set bit after retaining valid inputs in place. Keep cut i32 Spray from 2.639 to 2.106 ms, but i64 Scattered took 6.074 ms against 2.661. |
| [Widths](window_widths.py) | Shared, Four and Six share the first update and scan 32, 64 or 96 bytes. Six cut i64 Spray from 2.661 to 2.406 ms but raised i32 Spray from 2.371 to 2.631. |
| [Masked](window_masked.py) | Masked and Line update conditionally on every 32 or 64 bytes. Partial checks 16 bytes on i32 and 128 on i64. Masked cut i32 Spray from 2.472 to 1.302 ms but raised Rotate from 0.399 to 1.020. |
| [Active](window_active.py) | Near and Recent limit conditional updates by distance from a match. Two uses pairs to refresh a longer span. Two took 1.490 ms on i32 Spray against 2.430 but 1.277 on Twins against 0.844. |
| [Close](window_close.py) | Close and Long extend a span after nearby matches. Clump also requires a pair to extend it. Long took 1.671 ms on i32 Spray against 2.497 but 1.060 on Salt against 0.837. |
| [Planned](window_planned.py) | Plan uses the original proposed stop from the beginning of a scan. Cap tries a fixed number of blocks. Half changes the distance or width. Plan cut i32 Spray from 2.462 to 1.713 ms but raised Steps from 0.530 to 1.259. |
| [Gated](window_gated.py) | Gate waits for a match before enabling conditional updates up to the planned stop. Fast repeats the address calculation. Mark uses a flag and a separate stop check. Gate took 1.610 ms on i32 Spray against 2.338 and 0.603 on Steps against 0.555. |

We selected Gate for the same block size in rows at both widths. It kept most of the Spray improvement while reducing the Steps penalty observed with Plan. Fast took less time on i32 Spray in both orders, but Gate took less time on i64 Spray in both. Other choices were faster on some inputs. The emitted modules decode to the same instructions as Gate. The i64 binaries match exactly. WABT places the i32 custom section differently.

## How to read the results

The [driver](window_pairs_runs.py) keeps all 26 patterns from the previous comparison and adds three held out of the experiments. They use the same seed and single high bits as Spray. A valid reading uses the low 16 bits of the random word.

| Input | Valid positions | Valid count |
| --- | --- | --- |
| Mist | Top five bits are zero | 65,640 |
| Shower | Top three bits are zero | 262,101 |
| Triplets | Three consecutive positions with starts 4 to 259 rows apart | 48,255 |

A timed call processes 2,097,155 readings in place. Startup, allocation, reset, copying and verification are outside the timer. The driver checks every output, a 16-byte guard and the last 64 values after every call, including two warmups per instance. The scored runs contain 11,136 rounds and 66,816 calls. The diagnostic runs contain 2,912 rounds and 11,648 calls.

Each group runs in a separate runtime. Prior is Metal Lang at 173575b. Metal Lang B is a second instance of the current module. C pairs replaces Prior in the vectors group so each peer appears once and each group still has six instances.

| Group | Forward creation order | Module memories |
| --- | --- | --- |
| Loops | Metal Lang, Prior, Zig, C recent, C lanes, Metal Lang B | 9 |
| Vectors | Metal Lang, C, C resume, C sparse, C pairs, Metal Lang B | 8 |

Open uses no extra memories. Reserved keeps eight extra one-page memories alive and reverses the order of widths and groups. Each layout runs in both directions, reversing creation order, input order, engine order and timing rounds. The six rotations put each instance in every timing position once.

Each peer's margin is its median minus Metal Lang's median in the same group. The field uses the smallest margin across peers in each schedule. A negative margin favors the peer. Within each group we measure the absolute gap between the two Metal Lang medians. We use the larger of the two gaps. All subtractions use times from the same runtime. The comparison with Prior uses its group and the same gap as the field.

All four schedules must agree beyond the gap for a lead or loss. This must still hold after rounding medians and gaps to the nearest half nanosecond, following the [previous precision check](window-sparse.md#precision-check). Four exact ties give a tie. A zero-duration sample anywhere in either group, inconsistent direction or insufficient separation gives an uncertain result.

The precision check moved four field results to uncertain, all in Chromium. The unrounded margins suggested leads on i32 Switch and Mist and i64 Couple, and a loss on i32 Triplets. There were 1,673 zero-duration samples across 44 scored cases, and 279 more in the experiments.

These are local observations from one x86-64 host. The timed jobs ran at low priority on CPU 27. All eight scored runs recorded CPU and I/O pressure and increases in the throttling counter. Four recorded memory pressure. The open i64 vectors run had a gap in observer samples. No isolated acceptance run was performed. The duplicate gap is a check for instability within a run and gives no confidence interval. Other machines, languages, application workloads and energy use remain untested here.

## Reproduce the comparison

The [manifest](history/window-pairs/SHA256SUMS) covers the [build record](history/window-pairs/builds.json), raw measurements, observer times, execution counts and optimized listings. The timed compiler was [ceafe46](https://github.com/ParkerrDev/metal-lang/commit/ceafe464708a49b56b9c77c1be84d88de32498e8) with this revision's `src/wasm_batch.s`. The compiler built on [9026d35](https://github.com/ParkerrDev/metal-lang/commit/9026d35da605c5167adb79854f00f2356f087fa1) with the same change emits the same two timed modules. They also match the [Metal Lang SDK](../../docs/downloads/metallang-web.zip).

| Artifact | SHA-256 |
| --- | --- |
| Compiler at 173575b, stripped of debug information | `05b0923884ef1ecf5ee6d06af2f181eb1c5eb9a89f8e45b370c0d6ac69f7a1d1` |
| Timed compiler, stripped of debug information | `35b730d4505432ae5c0c92555056298f38cfe30caad01ff9a5e22ac0c3dcf021` |
| Integrated compiler, stripped of debug information | `2abbff99c8c9a7a968ca82217ddbe9ace8dc6e96380b35eede2a37d26d44dfe2` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `32967cd309757948f6ebc859b8995280db02e1d5685394ebe7874427ca3cc970` |

Run the commands from the repository root at this revision. Use the versions in the build record and the [web benchmark setup](README.md), including Playwright WebKit and the Rust wasm32 target.

```sh
python3 bench/web/window_pairs_report.py
python3 bench/web/test_window_pairs.py
make -j1 slop
root=build/web-bench/window-pairs
mkdir -p "$root/base" "$root/timed"
git archive 173575b Makefile src native | tar -x -C "$root/base"
git archive ceafe46 Makefile src native | tar -x -C "$root/timed"
cp src/wasm_batch.s "$root/timed/src/"
for name in base timed; do
  make -j1 -C "$root/$name" slop
  objcopy --strip-debug "$root/$name/slop" "$root/$name/stripped"
done
objcopy --strip-debug slop "$root/current"
./slop --help >"$root/help" 2>&1 || test $? = 1
sha256sum "$root/base/stripped" "$root/timed/stripped" "$root/current" "$root/help" docs/downloads/slop-web.zip
python3 bench/web/window_pairs_code.py --previous "$root/base/slop" --webkit
python3 bench/web/window_pairs_report.py --rebuilt --webkit
```

To repeat the compiler and site pixel checks, install the three browser engines, WABT, Lean and QEMU for AArch64. Build the cross compiler first. On a clean checkout, enabling `KERN_ARM` without that step caused the native comparison in `tests/wasm_dropbefore.mjs` to fail with `spawnSync ./kern-cross ENOENT`.

```sh
make -j1 kern-cross
KERN_ARM=1 KERN_WABT=1 SLOP_WABT=1 SLOP_WEB_ENGINES=chromium,firefox,webkit make -j1 wasm-browser
make -j1 wasm-proofs
python3 tools/web_sdk.py --check
```

To time fresh runs, start with empty trial directories after the rebuild. Leave a separate core available for the observer. Use a new directory to preserve the original archive.

```sh
cpu=27
for experiment in dual widths masked active close planned gated; do
  python3 "bench/web/window_${experiment}.py" --cpu "$cpu"
done
python3 bench/web/window_pairs_runs.py --cpu "$cpu"
python3 bench/web/window_pairs_report.py --archive --input "$root/fresh" --rebuilt --webkit
```

<!-- window pairs results -->

## Results

| Patterns | Comparator | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| Previous 26 | 173575b | 6 | 8 | 188 | 6 |
| Previous 26 | Zig | 118 | 0 | 89 | 1 |
| Previous 26 | C pairs | 98 | 3 | 107 | 0 |
| Previous 26 | Previous six | 59 | 7 | 141 | 1 |
| Previous 26 | All seven | 58 | 7 | 142 | 1 |
| Held out | 173575b | 7 | 2 | 14 | 1 |
| Held out | Zig | 10 | 0 | 13 | 1 |
| Held out | C pairs | 14 | 0 | 10 | 0 |
| Held out | Previous six | 5 | 1 | 16 | 2 |
| Held out | All seven | 5 | 1 | 16 | 2 |
| All | 173575b | 13 | 10 | 202 | 7 |
| All | Zig | 128 | 0 | 102 | 2 |
| All | C pairs | 112 | 3 | 117 | 0 |
| All | Previous six | 64 | 8 | 157 | 3 |
| All | All seven | 63 | 8 | 158 | 3 |

### All comparisons

The [CSV](history/window-pairs/comparisons.csv) has a row for each width, engine and input. It includes each individual verdict, the minimum and maximum field margin, the maximum duplicate gap and the number of zero-duration samples. Margins and gaps are in milliseconds.

Each name in the last column had the smallest margin against its local copy of Slop in at least one schedule. A negative margin favors the peer. The comparisons use unrounded samples and the precision check described above.

| Width | Engine | Input | 173575b | Zig | C pairs | Previous six | All seven | Smallest margins |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | node | valid | uncertain | lead | lead | uncertain | uncertain | C lanes, C resume |
| i32 | node | edges | uncertain | lead | lead | lead | lead | C resume |
| i32 | node | scattered | uncertain | lead | lead | lead | lead | C lanes, C resume, C pairs |
| i32 | node | burst | uncertain | lead | lead | lead | lead | C resume |
| i32 | node | invalid | uncertain | lead | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | node | pulse | uncertain | lead | lead | lead | lead | C lanes, C resume |
| i32 | node | sparse | uncertain | lead | lead | lead | lead | C recent |
| i32 | node | above | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C pairs |
| i32 | node | intervals | loss | lead | lead | lead | lead | C recent, C pairs |
| i32 | node | short | uncertain | uncertain | lead | uncertain | uncertain | C, Zig |
| i32 | node | irregular | uncertain | lead | lead | lead | lead | Zig |
| i32 | node | islands | uncertain | lead | lead | lead | lead | C lanes, C resume |
| i32 | node | switch | loss | lead | lead | lead | lead | C recent, C lanes, C pairs |
| i32 | node | bands | uncertain | lead | lead | lead | lead | C resume |
| i32 | node | drift | uncertain | lead | lead | lead | lead | C resume |
| i32 | node | mixedHigh | uncertain | lead | lead | uncertain | uncertain | C resume |
| i32 | node | rotate | uncertain | lead | lead | uncertain | uncertain | C resume |
| i32 | node | gaps | loss | lead | lead | lead | lead | C resume |
| i32 | node | couple | uncertain | lead | lead | lead | lead | C resume |
| i32 | node | dense | uncertain | lead | lead | lead | lead | C sparse |
| i32 | node | steps | uncertain | lead | lead | uncertain | uncertain | C resume |
| i32 | node | patches | uncertain | lead | lead | uncertain | uncertain | C resume |
| i32 | node | salt | uncertain | lead | lead | lead | lead | C sparse, C pairs |
| i32 | node | spray | lead | lead | lead | lead | lead | Zig |
| i32 | node | rare | uncertain | lead | lead | lead | lead | C pairs |
| i32 | node | twins | lead | lead | lead | lead | lead | C pairs |
| i32 | node | mist | lead | lead | lead | lead | lead | C sparse, C pairs |
| i32 | node | shower | lead | lead | lead | lead | lead | Zig |
| i32 | node | triplets | uncertain | uncertain | uncertain | uncertain | uncertain | Zig |
| i32 | chromium | valid | uncertain | lead | lead | lead | lead | C recent, C resume, C sparse |
| i32 | chromium | edges | uncertain | lead | lead | lead | lead | C recent, C lanes, C sparse, C pairs |
| i32 | chromium | scattered | uncertain | lead | lead | lead | lead | C recent, C lanes, C sparse |
| i32 | chromium | burst | uncertain | lead | lead | lead | lead | C recent, C lanes |
| i32 | chromium | invalid | uncertain | lead | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i32 | chromium | pulse | uncertain | lead | lead | lead | lead | C recent, C sparse |
| i32 | chromium | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C sparse |
| i32 | chromium | above | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | chromium | intervals | uncertain | lead | lead | lead | lead | C recent, C lanes, C sparse |
| i32 | chromium | short | uncertain | lead | lead | lead | lead | C, Zig, C sparse |
| i32 | chromium | irregular | uncertain | uncertain | lead | uncertain | uncertain | C, Zig |
| i32 | chromium | islands | uncertain | lead | lead | lead | lead | C recent, C lanes |
| i32 | chromium | switch | uncertain | lead | lead | uncertain | uncertain | C lanes, C sparse, C pairs |
| i32 | chromium | bands | uncertain | lead | lead | lead | lead | C recent, C sparse |
| i32 | chromium | drift | uncertain | lead | lead | lead | lead | C recent, C sparse |
| i32 | chromium | mixedHigh | uncertain | lead | lead | uncertain | uncertain | C resume |
| i32 | chromium | rotate | uncertain | lead | lead | uncertain | uncertain | C lanes, C resume |
| i32 | chromium | gaps | uncertain | lead | lead | uncertain | uncertain | C resume |
| i32 | chromium | couple | uncertain | lead | lead | uncertain | uncertain | C resume |
| i32 | chromium | dense | uncertain | lead | lead | lead | lead | C sparse |
| i32 | chromium | steps | uncertain | lead | lead | uncertain | uncertain | C resume |
| i32 | chromium | patches | uncertain | lead | lead | uncertain | uncertain | C resume |
| i32 | chromium | salt | uncertain | lead | lead | lead | lead | C sparse |
| i32 | chromium | spray | lead | lead | lead | lead | lead | Zig |
| i32 | chromium | rare | uncertain | lead | lead | lead | lead | C sparse, C pairs |
| i32 | chromium | twins | uncertain | lead | lead | lead | lead | C pairs |
| i32 | chromium | mist | uncertain | lead | lead | uncertain | uncertain | C sparse |
| i32 | chromium | shower | lead | lead | lead | lead | lead | Zig, C lanes |
| i32 | chromium | triplets | uncertain | uncertain | lead | uncertain | uncertain | Zig |
| i32 | firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | edges | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | scattered | uncertain | lead | lead | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i32 | firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C sparse, C pairs |
| i32 | firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C resume, C sparse, C pairs |
| i32 | firefox | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | short | uncertain | lead | tie | tie | tie | C lanes, C resume, C sparse, C pairs |
| i32 | firefox | irregular | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | islands | uncertain | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i32 | firefox | switch | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | bands | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | drift | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C pairs |
| i32 | firefox | mixedHigh | uncertain | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i32 | firefox | rotate | uncertain | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C pairs |
| i32 | firefox | gaps | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | firefox | couple | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C resume, C sparse, C pairs |
| i32 | firefox | dense | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | firefox | steps | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | firefox | patches | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | firefox | salt | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs |
| i32 | firefox | spray | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse, C pairs |
| i32 | firefox | rare | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C resume, C sparse, C pairs |
| i32 | firefox | twins | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs |
| i32 | firefox | mist | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs |
| i32 | firefox | shower | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i32 | firefox | triplets | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C sparse, C pairs |
| i32 | webkit | valid | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C sparse, C pairs |
| i32 | webkit | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C pairs |
| i32 | webkit | scattered | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C pairs |
| i32 | webkit | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | webkit | sparse | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | above | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C resume, C sparse, C pairs |
| i32 | webkit | short | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | irregular | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | islands | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C pairs |
| i32 | webkit | switch | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | bands | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | drift | tie | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | mixedHigh | uncertain | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i32 | webkit | rotate | uncertain | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i32 | webkit | gaps | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | webkit | couple | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | webkit | dense | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs |
| i32 | webkit | steps | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | webkit | patches | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | webkit | salt | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs |
| i32 | webkit | spray | uncertain | lead | uncertain | uncertain | uncertain | C, C sparse, C pairs |
| i32 | webkit | rare | uncertain | uncertain | uncertain | uncertain | uncertain | C resume, C sparse, C pairs |
| i32 | webkit | twins | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs |
| i32 | webkit | mist | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs |
| i32 | webkit | shower | lead | lead | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse, C pairs |
| i32 | webkit | triplets | uncertain | uncertain | uncertain | uncertain | uncertain | C sparse, C pairs |
| i64 | node | valid | loss | lead | lead | uncertain | uncertain | C lanes, C resume, C pairs |
| i64 | node | edges | uncertain | lead | lead | lead | lead | C recent, C lanes |
| i64 | node | scattered | uncertain | lead | lead | lead | lead | C recent, C resume, C pairs |
| i64 | node | burst | uncertain | lead | lead | lead | lead | C recent, C lanes, C sparse |
| i64 | node | invalid | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes |
| i64 | node | pulse | uncertain | lead | lead | lead | lead | C recent, C resume |
| i64 | node | sparse | uncertain | lead | lead | lead | lead | C resume |
| i64 | node | above | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume |
| i64 | node | intervals | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C pairs |
| i64 | node | short | uncertain | lead | lead | lead | lead | Zig |
| i64 | node | irregular | uncertain | uncertain | lead | uncertain | uncertain | C, Zig, C recent, C lanes |
| i64 | node | islands | uncertain | lead | lead | lead | lead | C lanes, C pairs |
| i64 | node | switch | uncertain | lead | uncertain | lead | uncertain | C recent, C resume, C pairs |
| i64 | node | bands | uncertain | lead | lead | lead | lead | C lanes, C sparse |
| i64 | node | drift | uncertain | lead | lead | lead | lead | C recent, C lanes, C resume |
| i64 | node | mixedHigh | uncertain | lead | lead | uncertain | uncertain | C lanes |
| i64 | node | rotate | uncertain | lead | lead | uncertain | uncertain | C lanes |
| i64 | node | gaps | uncertain | lead | lead | uncertain | uncertain | C |
| i64 | node | couple | uncertain | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | node | dense | loss | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | node | steps | uncertain | lead | lead | lead | lead | C, Zig |
| i64 | node | patches | uncertain | lead | lead | lead | lead | C, Zig |
| i64 | node | salt | uncertain | lead | lead | lead | lead | C, Zig |
| i64 | node | spray | lead | lead | lead | lead | lead | Zig |
| i64 | node | rare | uncertain | lead | lead | lead | lead | Zig |
| i64 | node | twins | uncertain | uncertain | lead | uncertain | uncertain | Zig |
| i64 | node | mist | uncertain | lead | lead | uncertain | uncertain | C, Zig |
| i64 | node | shower | lead | lead | lead | lead | lead | C recent, C lanes, C resume |
| i64 | node | triplets | uncertain | uncertain | lead | loss | loss | C, Zig |
| i64 | chromium | valid | uncertain | lead | lead | lead | lead | C resume, C sparse |
| i64 | chromium | edges | uncertain | lead | lead | lead | lead | C lanes, C resume, C sparse, C pairs |
| i64 | chromium | scattered | uncertain | lead | lead | lead | lead | C lanes, C resume, C pairs |
| i64 | chromium | burst | uncertain | lead | lead | lead | lead | C lanes, C resume, C sparse |
| i64 | chromium | invalid | uncertain | lead | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i64 | chromium | pulse | uncertain | lead | lead | lead | lead | C lanes, C resume, C sparse, C pairs |
| i64 | chromium | sparse | uncertain | lead | lead | lead | lead | Zig, C lanes, C sparse, C pairs |
| i64 | chromium | above | uncertain | lead | uncertain | uncertain | uncertain | C recent, C resume |
| i64 | chromium | intervals | uncertain | lead | uncertain | uncertain | uncertain | C resume, C pairs |
| i64 | chromium | short | uncertain | lead | lead | lead | lead | Zig |
| i64 | chromium | irregular | uncertain | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | islands | uncertain | lead | lead | uncertain | uncertain | C lanes, C sparse, C pairs |
| i64 | chromium | switch | uncertain | lead | uncertain | uncertain | uncertain | C recent, C pairs |
| i64 | chromium | bands | uncertain | lead | lead | uncertain | uncertain | C recent, C lanes |
| i64 | chromium | drift | uncertain | lead | lead | lead | lead | C recent, C lanes, C sparse |
| i64 | chromium | mixedHigh | uncertain | lead | lead | uncertain | uncertain | C, C lanes |
| i64 | chromium | rotate | uncertain | lead | lead | uncertain | uncertain | Zig, C lanes |
| i64 | chromium | gaps | uncertain | lead | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | couple | uncertain | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | dense | loss | loss | lead | loss | loss | C, Zig |
| i64 | chromium | steps | uncertain | uncertain | lead | uncertain | uncertain | Zig |
| i64 | chromium | patches | uncertain | lead | lead | lead | lead | C, Zig |
| i64 | chromium | salt | uncertain | uncertain | lead | uncertain | uncertain | Zig |
| i64 | chromium | spray | lead | uncertain | lead | uncertain | uncertain | Zig |
| i64 | chromium | rare | uncertain | lead | lead | lead | lead | Zig |
| i64 | chromium | twins | uncertain | lead | lead | lead | lead | C, Zig |
| i64 | chromium | mist | uncertain | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | chromium | shower | lead | lead | lead | lead | lead | Zig, C recent |
| i64 | chromium | triplets | loss | loss | lead | loss | loss | Zig |
| i64 | firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | edges | tie | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | scattered | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | pulse | uncertain | lead | tie | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | sparse | uncertain | lead | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C pairs |
| i64 | firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | intervals | uncertain | lead | uncertain | tie | tie | C lanes, C resume, C sparse, C pairs |
| i64 | firefox | short | uncertain | uncertain | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C sparse |
| i64 | firefox | irregular | uncertain | lead | uncertain | uncertain | uncertain | Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | islands | uncertain | lead | tie | tie | tie | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | switch | tie | uncertain | uncertain | tie | tie | Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | bands | uncertain | lead | uncertain | uncertain | uncertain | C lanes, C resume, C pairs |
| i64 | firefox | drift | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | mixedHigh | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C lanes, C sparse, C pairs |
| i64 | firefox | rotate | uncertain | uncertain | uncertain | uncertain | uncertain | C, C lanes, C resume, C sparse, C pairs |
| i64 | firefox | gaps | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs |
| i64 | firefox | couple | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs |
| i64 | firefox | dense | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | firefox | steps | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs |
| i64 | firefox | patches | uncertain | uncertain | lead | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs |
| i64 | firefox | salt | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | firefox | spray | lead | lead | lead | uncertain | uncertain | C, Zig, C sparse |
| i64 | firefox | rare | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | firefox | twins | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse |
| i64 | firefox | mist | tie | uncertain | uncertain | tie | tie | C, Zig, C sparse, C pairs |
| i64 | firefox | shower | lead | lead | lead | uncertain | uncertain | C, Zig, C recent, C lanes, C resume |
| i64 | firefox | triplets | uncertain | uncertain | lead | uncertain | uncertain | C, Zig, C resume |
| i64 | webkit | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | scattered | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse |
| i64 | webkit | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C, C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i64 | webkit | above | uncertain | uncertain | uncertain | uncertain | uncertain | C recent, C resume, C sparse, C pairs |
| i64 | webkit | intervals | tie | lead | uncertain | uncertain | uncertain | C lanes, C resume, C sparse |
| i64 | webkit | short | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | irregular | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | islands | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | switch | tie | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | bands | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | drift | uncertain | lead | uncertain | uncertain | uncertain | C recent, C lanes, C resume, C sparse, C pairs |
| i64 | webkit | mixedHigh | uncertain | uncertain | uncertain | uncertain | uncertain | C lanes, C resume, C sparse, C pairs |
| i64 | webkit | rotate | uncertain | uncertain | uncertain | tie | tie | C, Zig, C lanes, C resume, C sparse |
| i64 | webkit | gaps | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse |
| i64 | webkit | couple | tie | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | webkit | dense | tie | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs |
| i64 | webkit | steps | uncertain | uncertain | uncertain | tie | tie | C, Zig, C resume, C sparse |
| i64 | webkit | patches | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs |
| i64 | webkit | salt | tie | uncertain | lead | uncertain | uncertain | C, Zig, C sparse, C pairs |
| i64 | webkit | spray | uncertain | uncertain | lead | tie | tie | C |
| i64 | webkit | rare | uncertain | uncertain | uncertain | uncertain | uncertain | C, C resume, C sparse, C pairs |
| i64 | webkit | twins | uncertain | uncertain | lead | uncertain | uncertain | C, Zig |
| i64 | webkit | mist | tie | uncertain | uncertain | uncertain | uncertain | C, Zig, C sparse, C pairs |
| i64 | webkit | shower | uncertain | lead | lead | uncertain | uncertain | C, C recent, C lanes, C resume |
| i64 | webkit | triplets | uncertain | uncertain | uncertain | uncertain | uncertain | C, Zig, C resume, C sparse, C pairs |

## Prototype medians

Each cell shows forward / reverse medians in milliseconds for Spray or one contrasting input. A, B and C follow the listed order. Four instances ran per experiment, including the previous compiler. Each instance had four samples per order. See the run records for all thirteen inputs. These measurements did not enter the scored comparison.

| Study | Width | Input | Engine | A, B, C | Prior | A | B | C |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dual | i32 | spray | Node | Double, Early, Keep | 2.639 / 2.364 | 2.043 / 1.991 | 2.011 / 1.943 | 2.106 / 2.004 |
| dual | i32 | spray | WebKit | Double, Early, Keep | 3.000 / 3.000 | 2.000 / 2.500 | 2.000 / 2.000 | 2.500 / 2.000 |
| dual | i32 | scattered | Node | Double, Early, Keep | 2.723 / 3.123 | 2.708 / 3.122 | 2.662 / 3.115 | 2.746 / 3.119 |
| dual | i32 | scattered | WebKit | Double, Early, Keep | 4.000 / 3.500 | 4.000 / 3.500 | 4.000 / 3.000 | 4.000 / 4.000 |
| dual | i64 | spray | Node | Double, Early, Keep | 2.814 / 2.795 | 2.789 / 2.664 | 2.669 / 2.609 | 2.831 / 2.873 |
| dual | i64 | spray | WebKit | Double, Early, Keep | 3.000 / 3.000 | 2.500 / 3.000 | 3.000 / 3.000 | 3.000 / 3.000 |
| dual | i64 | scattered | Node | Double, Early, Keep | 2.661 / 2.615 | 2.715 / 2.579 | 2.701 / 2.631 | 6.074 / 6.028 |
| dual | i64 | scattered | WebKit | Double, Early, Keep | 3.500 / 4.000 | 3.500 / 3.500 | 3.500 / 4.000 | 7.000 / 7.000 |
| widths | i32 | spray | Node | Shared, Four, Six | 2.371 / 2.564 | 1.905 / 2.068 | 1.995 / 2.177 | 2.631 / 2.850 |
| widths | i32 | spray | WebKit | Shared, Four, Six | 2.500 / 3.000 | 2.000 / 2.000 | 2.000 / 2.000 | 3.000 / 3.500 |
| widths | i32 | dense | Node | Shared, Four, Six | 0.479 / 0.516 | 0.575 / 0.565 | 0.504 / 0.488 | 0.465 / 0.483 |
| widths | i32 | dense | WebKit | Shared, Four, Six | 1.000 / 0.000 | 1.000 / 1.000 | 0.500 / 1.000 | 1.000 / 1.000 |
| widths | i64 | spray | Node | Shared, Four, Six | 2.661 / 2.689 | 2.478 / 2.521 | 2.458 / 2.514 | 2.406 / 2.479 |
| widths | i64 | spray | WebKit | Shared, Four, Six | 3.000 / 3.000 | 3.000 / 3.000 | 3.000 / 3.000 | 3.000 / 3.000 |
| widths | i64 | dense | Node | Shared, Four, Six | 1.168 / 1.273 | 1.242 / 1.340 | 1.345 / 1.490 | 1.160 / 1.304 |
| widths | i64 | dense | WebKit | Shared, Four, Six | 2.000 / 2.000 | 2.000 / 2.000 | 1.500 / 1.500 | 2.000 / 1.500 |
| masked | i32 | spray | Node | Masked, Line, Partial | 2.472 / 2.561 | 1.302 / 1.387 | 1.835 / 1.924 | 1.857 / 1.922 |
| masked | i32 | spray | WebKit | Masked, Line, Partial | 2.500 / 2.500 | 1.000 / 1.000 | 3.000 / 2.000 | 2.000 / 2.000 |
| masked | i32 | rotate | Node | Masked, Line, Partial | 0.399 / 0.418 | 1.020 / 1.044 | 0.691 / 0.719 | 1.694 / 1.763 |
| masked | i32 | rotate | WebKit | Masked, Line, Partial | 0.500 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 2.000 / 2.000 |
| masked | i64 | spray | Node | Masked, Line, Partial | 2.738 / 2.515 | 2.343 / 2.185 | 1.827 / 1.741 | 2.270 / 2.131 |
| masked | i64 | spray | WebKit | Masked, Line, Partial | 3.000 / 3.000 | 3.000 / 2.500 | 2.000 / 2.000 | 3.000 / 3.000 |
| masked | i64 | rotate | Node | Masked, Line, Partial | 1.230 / 1.145 | 2.225 / 2.156 | 1.585 / 1.533 | 1.291 / 1.285 |
| masked | i64 | rotate | WebKit | Masked, Line, Partial | 1.000 / 1.500 | 2.000 / 2.000 | 1.500 / 2.000 | 2.000 / 1.000 |
| active | i32 | spray | Node | Near, Recent, Two | 2.430 / 2.325 | 1.643 / 1.585 | 1.527 / 1.446 | 1.490 / 1.414 |
| active | i32 | spray | WebKit | Near, Recent, Two | 3.000 / 2.500 | 2.000 / 2.000 | 1.500 / 1.500 | 2.000 / 2.000 |
| active | i32 | twins | Node | Near, Recent, Two | 0.844 / 0.834 | 0.889 / 0.893 | 1.205 / 1.182 | 1.277 / 1.228 |
| active | i32 | twins | WebKit | Near, Recent, Two | 1.000 / 1.000 | 1.000 / 1.000 | 1.500 / 1.000 | 1.000 / 1.500 |
| active | i64 | spray | Node | Near, Recent, Two | 2.500 / 2.456 | 2.012 / 1.998 | 1.914 / 1.863 | 1.819 / 1.783 |
| active | i64 | spray | WebKit | Near, Recent, Two | 3.000 / 3.000 | 2.500 / 3.000 | 2.000 / 2.000 | 2.000 / 2.500 |
| active | i64 | twins | Node | Near, Recent, Two | 1.314 / 1.264 | 1.412 / 1.382 | 1.667 / 1.599 | 1.671 / 1.612 |
| active | i64 | twins | WebKit | Near, Recent, Two | 1.500 / 2.000 | 2.000 / 1.500 | 2.000 / 2.000 | 2.500 / 2.000 |
| close | i32 | spray | Node | Close, Long, Clump | 2.497 / 2.338 | 1.721 / 1.662 | 1.671 / 1.590 | 2.205 / 2.104 |
| close | i32 | spray | WebKit | Close, Long, Clump | 2.500 / 3.000 | 2.000 / 2.000 | 2.000 / 2.000 | 2.500 / 3.000 |
| close | i32 | salt | Node | Close, Long, Clump | 0.837 / 0.811 | 0.959 / 0.953 | 1.060 / 1.075 | 0.909 / 0.893 |
| close | i32 | salt | WebKit | Close, Long, Clump | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| close | i64 | spray | Node | Close, Long, Clump | 2.495 / 2.523 | 2.054 / 2.023 | 1.959 / 1.941 | 2.534 / 2.508 |
| close | i64 | spray | WebKit | Close, Long, Clump | 3.000 / 3.000 | 2.500 / 2.000 | 3.000 / 3.000 | 3.000 / 3.000 |
| close | i64 | salt | Node | Close, Long, Clump | 1.303 / 1.289 | 1.545 / 1.411 | 1.552 / 1.492 | 1.378 / 1.384 |
| close | i64 | salt | WebKit | Close, Long, Clump | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 | 1.500 / 2.000 |
| planned | i32 | spray | Node | Plan, Cap, Half | 2.462 / 2.457 | 1.713 / 1.709 | 1.917 / 1.894 | 1.775 / 1.740 |
| planned | i32 | spray | WebKit | Plan, Cap, Half | 3.000 / 3.000 | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 |
| planned | i32 | steps | Node | Plan, Cap, Half | 0.530 / 0.561 | 1.259 / 1.332 | 1.256 / 1.303 | 1.263 / 1.284 |
| planned | i32 | steps | WebKit | Plan, Cap, Half | 1.000 / 1.000 | 1.000 / 2.000 | 1.000 / 1.000 | 2.000 / 1.500 |
| planned | i64 | spray | Node | Plan, Cap, Half | 2.557 / 2.539 | 2.016 / 2.041 | 2.312 / 2.373 | 2.411 / 2.430 |
| planned | i64 | spray | WebKit | Plan, Cap, Half | 3.000 / 3.000 | 2.000 / 2.000 | 3.000 / 3.000 | 3.000 / 3.000 |
| planned | i64 | steps | Node | Plan, Cap, Half | 1.152 / 1.195 | 1.724 / 1.774 | 1.709 / 1.730 | 2.261 / 2.330 |
| planned | i64 | steps | WebKit | Plan, Cap, Half | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 | 3.000 / 3.000 |
| gated | i32 | spray | Node | Gate, Fast, Mark | 2.338 / 2.521 | 1.610 / 1.720 | 1.569 / 1.696 | 1.639 / 1.761 |
| gated | i32 | spray | WebKit | Gate, Fast, Mark | 3.000 / 3.000 | 2.000 / 2.000 | 2.000 / 2.000 | 2.000 / 2.000 |
| gated | i32 | steps | Node | Gate, Fast, Mark | 0.555 / 0.534 | 0.603 / 0.598 | 0.609 / 0.604 | 0.628 / 0.628 |
| gated | i32 | steps | WebKit | Gate, Fast, Mark | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| gated | i64 | spray | Node | Gate, Fast, Mark | 2.951 / 2.730 | 2.328 / 2.249 | 2.424 / 2.264 | 2.474 / 2.177 |
| gated | i64 | spray | WebKit | Gate, Fast, Mark | 3.000 / 3.000 | 3.000 / 2.500 | 2.500 / 2.500 | 3.000 / 2.500 |
| gated | i64 | steps | Node | Gate, Fast, Mark | 1.107 / 1.230 | 1.248 / 1.344 | 1.266 / 1.430 | 1.295 / 1.322 |
| gated | i64 | steps | WebKit | Gate, Fast, Mark | 1.500 / 1.500 | 1.000 / 2.000 | 1.500 / 1.500 | 1.000 / 1.000 |

## Execution counts

Skipped and Idle count empty blocks. Idle rewrites the current private cell with its previous value. Single and Pair count blocks updated directly. Retry counts two-hit blocks sent to the individual loop. Individual rows omit classified groups and the last three readings. Three and More count new scans that stop on exactly three or on more than three matches. These last two counters apply only to the new scan and are set to zero for Prior.

| Width | Input | Build | Scans | Skipped | Idle | Single | Pair | Retry | Individual rows | Three | More |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | valid | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | valid | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | edges | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 248,640 | 0 | 0 |
| i32 | edges | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 248,640 | 0 | 0 |
| i32 | scattered | Prior | 1,031 | 0 | 0 | 0 | 0 | 6 | 2,092,676 | 0 | 0 |
| i32 | scattered | Slop | 1,031 | 0 | 0 | 0 | 6 | 0 | 2,092,640 | 31 | 1,000 |
| i32 | burst | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | burst | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | invalid | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | invalid | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | pulse | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 16,384 | 0 | 0 |
| i32 | pulse | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 16,384 | 0 | 0 |
| i32 | sparse | Prior | 1,025 | 0 | 0 | 0 | 0 | 0 | 2,026,248 | 0 | 0 |
| i32 | sparse | Slop | 1,025 | 0 | 0 | 0 | 0 | 0 | 2,026,248 | 1 | 1,024 |
| i32 | above | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | above | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i32 | intervals | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 340,080 | 0 | 0 |
| i32 | intervals | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 340,080 | 0 | 0 |
| i32 | short | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 599,184 | 0 | 0 |
| i32 | short | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 599,184 | 0 | 0 |
| i32 | irregular | Prior | 1,490 | 269 | 0 | 243 | 0 | 272 | 1,789,552 | 0 | 0 |
| i32 | irregular | Slop | 1,498 | 0 | 610 | 280 | 315 | 0 | 1,781,888 | 347 | 1,151 |
| i32 | islands | Prior | 512 | 0 | 0 | 0 | 0 | 0 | 131,072 | 0 | 0 |
| i32 | islands | Slop | 512 | 0 | 0 | 0 | 0 | 0 | 131,072 | 0 | 512 |
| i32 | switch | Prior | 257 | 0 | 0 | 0 | 0 | 1 | 394,312 | 0 | 0 |
| i32 | switch | Slop | 257 | 0 | 0 | 0 | 1 | 0 | 394,308 | 10 | 247 |
| i32 | bands | Prior | 513 | 0 | 0 | 0 | 0 | 2 | 520,584 | 0 | 0 |
| i32 | bands | Slop | 513 | 0 | 0 | 0 | 2 | 0 | 520,576 | 17 | 496 |
| i32 | drift | Prior | 1,019 | 0 | 0 | 0 | 0 | 5 | 1,430,252 | 0 | 0 |
| i32 | drift | Slop | 1,019 | 0 | 0 | 0 | 5 | 0 | 1,430,240 | 32 | 987 |
| i32 | mixedHigh | Prior | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i32 | mixedHigh | Slop | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i32 | rotate | Prior | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i32 | rotate | Slop | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i32 | gaps | Prior | 1 | 258,022 | 0 | 4,120 | 0 | 0 | 16 | 0 | 0 |
| i32 | gaps | Slop | 1 | 258,022 | 0 | 4,120 | 0 | 0 | 16 | 0 | 0 |
| i32 | couple | Prior | 3,091 | 255,445 | 0 | 2,060 | 0 | 3,090 | 37,104 | 0 | 0 |
| i32 | couple | Slop | 1 | 257,507 | 0 | 1,030 | 3,605 | 0 | 16 | 0 | 0 |
| i32 | dense | Prior | 1 | 227,763 | 0 | 34,379 | 0 | 0 | 16 | 0 | 0 |
| i32 | dense | Slop | 1 | 227,742 | 21 | 34,379 | 0 | 0 | 16 | 0 | 0 |
| i32 | steps | Prior | 8,192 | 245,758 | 0 | 0 | 0 | 0 | 98,312 | 0 | 0 |
| i32 | steps | Slop | 8,192 | 245,758 | 0 | 0 | 0 | 0 | 98,312 | 0 | 8,191 |
| i32 | patches | Prior | 2,552 | 256,799 | 0 | 495 | 0 | 510 | 30,672 | 0 | 0 |
| i32 | patches | Slop | 2,314 | 242,292 | 14,482 | 505 | 558 | 0 | 27,896 | 417 | 1,896 |
| i32 | salt | Prior | 1,646 | 230,260 | 0 | 29,199 | 0 | 1,596 | 21,476 | 0 | 0 |
| i32 | salt | Slop | 57 | 229,899 | 1,212 | 29,278 | 1,614 | 0 | 1,128 | 54 | 2 |
| i32 | spray | Prior | 19,478 | 136,168 | 0 | 72,026 | 0 | 16,995 | 431,552 | 0 | 0 |
| i32 | spray | Slop | 2,754 | 59,241 | 94,763 | 82,029 | 19,231 | 0 | 55,036 | 2,517 | 236 |
| i32 | rare | Prior | 108 | 253,952 | 0 | 7,927 | 0 | 107 | 2,120 | 0 | 0 |
| i32 | rare | Slop | 1 | 254,107 | 0 | 7,922 | 113 | 0 | 16 | 0 | 0 |
| i32 | twins | Prior | 13,788 | 237,067 | 0 | 3,930 | 0 | 13,615 | 169,144 | 0 | 0 |
| i32 | twins | Slop | 164 | 239,420 | 4,562 | 3,961 | 13,815 | 0 | 3,088 | 83 | 80 |
| i32 | mist | Prior | 6,219 | 200,422 | 0 | 51,884 | 0 | 5,843 | 78,688 | 0 | 0 |
| i32 | mist | Slop | 405 | 187,551 | 15,312 | 52,470 | 5,907 | 0 | 7,232 | 386 | 18 |
| i32 | shower | Prior | 15,094 | 19,987 | 0 | 22,425 | 0 | 11,280 | 1,757,792 | 0 | 0 |
| i32 | shower | Slop | 10,024 | 6,867 | 43,923 | 58,271 | 29,108 | 0 | 991,768 | 8,326 | 1,698 |
| i32 | triplets | Prior | 13,122 | 194,247 | 0 | 1,716 | 0 | 3,314 | 529,408 | 0 | 0 |
| i32 | triplets | Slop | 10,263 | 157,210 | 45,753 | 3,439 | 3,466 | 0 | 418,168 | 10,151 | 111 |
| i64 | valid | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | valid | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | edges | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 248,640 | 0 | 0 |
| i64 | edges | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 248,640 | 0 | 0 |
| i64 | scattered | Prior | 1,641 | 0 | 0 | 113 | 0 | 536 | 2,089,276 | 0 | 0 |
| i64 | scattered | Slop | 1,031 | 0 | 0 | 0 | 6 | 0 | 2,092,640 | 31 | 1,000 |
| i64 | burst | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | burst | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | invalid | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | invalid | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | pulse | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 16,384 | 0 | 0 |
| i64 | pulse | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 16,384 | 0 | 0 |
| i64 | sparse | Prior | 1,132 | 0 | 0 | 5 | 0 | 102 | 2,018,244 | 0 | 0 |
| i64 | sparse | Slop | 1,025 | 0 | 0 | 0 | 0 | 0 | 2,026,248 | 1 | 1,024 |
| i64 | above | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | above | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| i64 | intervals | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 340,080 | 0 | 0 |
| i64 | intervals | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 340,080 | 0 | 0 |
| i64 | short | Prior | 0 | 0 | 0 | 0 | 0 | 0 | 599,184 | 0 | 0 |
| i64 | short | Slop | 0 | 0 | 0 | 0 | 0 | 0 | 599,184 | 0 | 0 |
| i64 | irregular | Prior | 2,783 | 1,619 | 0 | 1,027 | 0 | 1,059 | 1,518,284 | 0 | 0 |
| i64 | irregular | Slop | 1,498 | 0 | 610 | 280 | 315 | 0 | 1,781,888 | 347 | 1,151 |
| i64 | islands | Prior | 512 | 0 | 0 | 0 | 0 | 0 | 131,072 | 0 | 0 |
| i64 | islands | Slop | 512 | 0 | 0 | 0 | 0 | 0 | 131,072 | 0 | 512 |
| i64 | switch | Prior | 415 | 0 | 0 | 33 | 0 | 134 | 542,100 | 0 | 0 |
| i64 | switch | Slop | 257 | 0 | 0 | 0 | 1 | 0 | 394,308 | 10 | 247 |
| i64 | bands | Prior | 668 | 0 | 0 | 47 | 0 | 220 | 519,856 | 0 | 0 |
| i64 | bands | Slop | 513 | 0 | 0 | 0 | 2 | 0 | 520,576 | 17 | 496 |
| i64 | drift | Prior | 1,522 | 0 | 0 | 119 | 0 | 471 | 1,423,396 | 0 | 0 |
| i64 | drift | Slop | 1,019 | 0 | 0 | 0 | 5 | 0 | 1,430,240 | 32 | 987 |
| i64 | mixedHigh | Prior | 1 | 524,284 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i64 | mixedHigh | Slop | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i64 | rotate | Prior | 1 | 524,284 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i64 | rotate | Slop | 1 | 262,142 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| i64 | gaps | Prior | 1 | 520,164 | 0 | 4,120 | 0 | 0 | 16 | 0 | 0 |
| i64 | gaps | Slop | 1 | 258,022 | 0 | 4,120 | 0 | 0 | 16 | 0 | 0 |
| i64 | couple | Prior | 3,091 | 516,040 | 0 | 2,060 | 0 | 3,090 | 24,744 | 0 | 0 |
| i64 | couple | Slop | 1 | 257,507 | 0 | 1,030 | 3,605 | 0 | 16 | 0 | 0 |
| i64 | dense | Prior | 1 | 489,905 | 0 | 34,379 | 0 | 0 | 16 | 0 | 0 |
| i64 | dense | Slop | 1 | 227,742 | 21 | 34,379 | 0 | 0 | 16 | 0 | 0 |
| i64 | steps | Prior | 8,192 | 499,702 | 0 | 0 | 0 | 0 | 65,544 | 0 | 0 |
| i64 | steps | Slop | 8,192 | 245,758 | 0 | 0 | 0 | 0 | 98,312 | 0 | 8,191 |
| i64 | patches | Prior | 2,529 | 515,511 | 0 | 858 | 0 | 838 | 20,272 | 0 | 0 |
| i64 | patches | Slop | 2,314 | 242,292 | 14,482 | 505 | 558 | 0 | 27,896 | 417 | 1,896 |
| i64 | salt | Prior | 744 | 490,939 | 0 | 31,107 | 0 | 736 | 8,968 | 0 | 0 |
| i64 | salt | Slop | 57 | 229,899 | 1,212 | 29,278 | 1,614 | 0 | 1,128 | 54 | 2 |
| i64 | spray | Prior | 11,019 | 394,548 | 0 | 105,205 | 0 | 10,540 | 98,112 | 0 | 0 |
| i64 | spray | Slop | 2,754 | 59,241 | 94,763 | 82,029 | 19,231 | 0 | 55,036 | 2,517 | 236 |
| i64 | rare | Prior | 42 | 516,045 | 0 | 8,062 | 0 | 41 | 724 | 0 | 0 |
| i64 | rare | Slop | 1 | 254,107 | 0 | 7,922 | 113 | 0 | 16 | 0 | 0 |
| i64 | twins | Prior | 11,855 | 492,029 | 0 | 8,104 | 0 | 11,818 | 96,576 | 0 | 0 |
| i64 | twins | Slop | 164 | 239,420 | 4,562 | 3,961 | 13,815 | 0 | 3,088 | 83 | 80 |
| i64 | mist | Prior | 2,907 | 458,907 | 0 | 59,407 | 0 | 2,839 | 23,892 | 0 | 0 |
| i64 | mist | Slop | 405 | 187,551 | 15,312 | 52,470 | 5,907 | 0 | 7,232 | 386 | 18 |
| i64 | shower | Prior | 34,450 | 255,263 | 0 | 145,857 | 0 | 31,378 | 492,576 | 0 | 0 |
| i64 | shower | Slop | 10,024 | 6,867 | 43,923 | 58,271 | 29,108 | 0 | 991,768 | 8,326 | 1,698 |
| i64 | triplets | Prior | 15,156 | 462,916 | 0 | 3,789 | 0 | 7,575 | 230,280 | 0 | 0 |
| i64 | triplets | Slop | 10,263 | 157,210 | 45,753 | 3,439 | 3,466 | 0 | 418,168 | 10,151 | 111 |

## Generated code

Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the batch function. The last column compares the two normalized WebKit listings.

| Width | Program | Wasm bytes | V8 bytes | Open lines | Reserved lines | WebKit code |
| --- | --- | --- | --- | --- | --- | --- |
| i32 | Prior | 1893 | 3100 | 572 | 704 | different |
| i32 | C | 458 | 516 | 59 | 115 | different |
| i32 | Zig | 470 | 500 | 57 | 130 | different |
| i32 | C recent | 1496 | 2124 | 330 | 669 | different |
| i32 | C lanes | 1760 | 2572 | 382 | 786 | different |
| i32 | C resume | 1700 | 2836 | 372 | 714 | different |
| i32 | C sparse | 1870 | 2628 | 401 | 806 | different |
| i32 | C pairs | 2008 | 2760 | 429 | 875 | different |
| i32 | Slop | 1978 | 3128 | 615 | 783 | different |
| i64 | Prior | 1845 | 3004 | 567 | 686 | different |
| i64 | C | 462 | 516 | 59 | 114 | different |
| i64 | Zig | 474 | 504 | 57 | 130 | different |
| i64 | C recent | 1503 | 2268 | 309 | 687 | different |
| i64 | C lanes | 1770 | 2780 | 401 | 786 | different |
| i64 | C resume | 1759 | 3176 | 382 | 735 | different |
| i64 | C sparse | 1923 | 2840 | 401 | 831 | different |
| i64 | C pairs | 2199 | 3208 | 510 | 980 | different |
| i64 | Slop | 2035 | 2824 | 693 | 828 | different |

## Run records

Elapsed seconds include startup, preparation and checks. Timed seconds include only recorded calls. The [observer times](history/window-pairs/elapsed.json) are relative to each run.

| Run | Rounds | Calls | Zeros | Elapsed s | Timed s | Host samples | Warnings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [i32-dual.json](history/window-pairs/i32-dual.json) | 208 | 832 | 54 | 24.622 | 1.337 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-widths.json](history/window-pairs/i32-widths.json) | 208 | 832 | 51 | 23.098 | 1.271 | 26 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-masked.json](history/window-pairs/i32-masked.json) | 208 | 832 | 20 | 24.354 | 1.505 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-active.json](history/window-pairs/i32-active.json) | 208 | 832 | 34 | 23.276 | 1.319 | 26 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-close.json](history/window-pairs/i32-close.json) | 208 | 832 | 42 | 22.906 | 1.293 | 25 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-planned.json](history/window-pairs/i32-planned.json) | 208 | 832 | 44 | 23.547 | 1.324 | 26 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-gated.json](history/window-pairs/i32-gated.json) | 208 | 832 | 34 | 23.306 | 1.280 | 26 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32-loops-open.json](history/window-pairs/i32-loops-open.json) | 1392 | 8352 | 382 | 131.615 | 16.913 | 134 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-vectors-open.json](history/window-pairs/i32-vectors-open.json) | 1392 | 8352 | 517 | 129.659 | 14.530 | 132 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32-loops-reserved.json](history/window-pairs/i32-loops-reserved.json) | 1392 | 8352 | 336 | 182.982 | 19.534 | 185 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [i32-vectors-reserved.json](history/window-pairs/i32-vectors-reserved.json) | 1392 | 8352 | 407 | 129.833 | 16.033 | 132 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [i64-dual.json](history/window-pairs/i64-dual.json) | 208 | 832 | 0 | 40.332 | 1.868 | 43 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-widths.json](history/window-pairs/i64-widths.json) | 208 | 832 | 0 | 39.614 | 1.663 | 42 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-masked.json](history/window-pairs/i64-masked.json) | 208 | 832 | 0 | 39.419 | 1.853 | 42 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-active.json](history/window-pairs/i64-active.json) | 208 | 832 | 0 | 38.842 | 1.688 | 41 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-close.json](history/window-pairs/i64-close.json) | 208 | 832 | 0 | 37.696 | 1.625 | 40 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-planned.json](history/window-pairs/i64-planned.json) | 208 | 832 | 0 | 39.109 | 1.682 | 42 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-gated.json](history/window-pairs/i64-gated.json) | 208 | 832 | 0 | 38.351 | 1.670 | 41 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64-loops-open.json](history/window-pairs/i64-loops-open.json) | 1392 | 8352 | 8 | 224.720 | 21.078 | 227 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-vectors-open.json](history/window-pairs/i64-vectors-open.json) | 1392 | 8352 | 4 | 233.881 | 21.033 | 235 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct, sampling_gap |
| [i64-loops-reserved.json](history/window-pairs/i64-loops-reserved.json) | 1392 | 8352 | 13 | 223.717 | 21.752 | 226 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64-vectors-reserved.json](history/window-pairs/i64-vectors-reserved.json) | 1392 | 8352 | 6 | 230.198 | 21.966 | 233 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |

## Medians in milliseconds

The loops group occupies the first six timing columns and the vectors group the next six. Slop B duplicates Slop. Gap gives the larger difference between copies. Zero marks any zero-duration sample in either group.

### i32 on Node v26.14.0

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | C | C resume | C sparse | C pairs | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.412 | 1.423 | 2.175 | 1.712 | 1.583 | 1.421 | 1.382 | 2.338 | 1.572 | 1.689 | 1.688 | 1.387 | 0.009 |  |
| valid | open | reverse | 1.407 | 1.418 | 2.178 | 1.727 | 1.592 | 1.411 | 1.572 | 2.530 | 1.623 | 1.809 | 1.851 | 1.472 | 0.100 |  |
| valid | reserved | forward | 1.408 | 1.446 | 2.265 | 1.724 | 1.586 | 1.401 | 1.399 | 2.370 | 1.587 | 1.729 | 1.695 | 1.391 | 0.007 |  |
| valid | reserved | reverse | 1.425 | 1.465 | 2.189 | 1.765 | 1.633 | 1.442 | 1.389 | 2.316 | 1.595 | 1.706 | 1.694 | 1.400 | 0.017 |  |
| edges | open | forward | 1.722 | 1.720 | 2.296 | 2.052 | 1.989 | 1.716 | 1.720 | 2.337 | 1.918 | 2.038 | 2.019 | 1.710 | 0.011 |  |
| edges | open | reverse | 1.732 | 1.795 | 2.286 | 2.068 | 1.968 | 1.731 | 1.734 | 2.401 | 1.952 | 2.043 | 2.027 | 1.739 | 0.005 |  |
| edges | reserved | forward | 1.750 | 1.792 | 2.284 | 2.283 | 2.161 | 1.728 | 1.792 | 2.454 | 1.981 | 2.110 | 2.121 | 1.750 | 0.042 |  |
| edges | reserved | reverse | 1.763 | 1.787 | 2.333 | 2.114 | 2.003 | 1.768 | 1.740 | 2.370 | 1.931 | 2.049 | 2.045 | 1.721 | 0.019 |  |
| scattered | open | forward | 2.554 | 2.539 | 5.747 | 2.945 | 2.915 | 2.534 | 2.528 | 5.732 | 2.912 | 2.895 | 2.895 | 2.527 | 0.020 |  |
| scattered | open | reverse | 2.543 | 2.557 | 5.731 | 2.918 | 2.934 | 2.585 | 2.597 | 5.889 | 2.979 | 2.981 | 2.928 | 2.562 | 0.042 |  |
| scattered | reserved | forward | 2.767 | 2.686 | 6.644 | 3.212 | 3.215 | 2.998 | 2.587 | 5.818 | 2.901 | 2.955 | 2.937 | 2.593 | 0.231 |  |
| scattered | reserved | reverse | 2.774 | 2.618 | 6.075 | 3.055 | 3.028 | 2.724 | 2.537 | 5.756 | 2.922 | 2.902 | 2.933 | 2.548 | 0.050 |  |
| burst | open | forward | 1.382 | 1.431 | 2.164 | 1.709 | 1.599 | 1.422 | 1.392 | 2.255 | 1.575 | 1.701 | 1.695 | 1.404 | 0.040 |  |
| burst | open | reverse | 1.392 | 1.402 | 2.160 | 1.717 | 1.604 | 1.398 | 1.504 | 2.420 | 1.605 | 1.715 | 1.758 | 1.439 | 0.066 |  |
| burst | reserved | forward | 1.394 | 1.475 | 2.170 | 1.791 | 1.782 | 1.410 | 1.399 | 2.321 | 1.614 | 1.735 | 1.741 | 1.417 | 0.018 |  |
| burst | reserved | reverse | 1.418 | 1.484 | 2.249 | 1.767 | 1.645 | 1.409 | 1.403 | 2.417 | 1.559 | 1.712 | 1.724 | 1.408 | 0.009 |  |
| invalid | open | forward | 0.408 | 0.473 | 1.129 | 0.449 | 0.468 | 0.430 | 0.412 | 1.243 | 0.442 | 0.431 | 0.432 | 0.426 | 0.022 |  |
| invalid | open | reverse | 0.422 | 0.422 | 1.155 | 0.463 | 0.465 | 0.430 | 0.434 | 1.267 | 0.460 | 0.456 | 0.437 | 0.421 | 0.013 |  |
| invalid | reserved | forward | 0.431 | 0.445 | 1.235 | 0.456 | 0.447 | 0.445 | 0.436 | 1.286 | 0.450 | 0.469 | 0.464 | 0.452 | 0.015 |  |
| invalid | reserved | reverse | 0.461 | 0.471 | 1.171 | 0.492 | 0.480 | 0.459 | 0.499 | 1.274 | 0.479 | 0.449 | 0.491 | 0.444 | 0.055 |  |
| pulse | open | forward | 1.419 | 1.449 | 2.183 | 1.738 | 1.605 | 1.419 | 1.406 | 2.351 | 1.587 | 1.713 | 1.714 | 1.411 | 0.006 |  |
| pulse | open | reverse | 1.414 | 1.443 | 2.208 | 1.735 | 1.613 | 1.408 | 1.598 | 2.703 | 1.812 | 1.933 | 1.942 | 1.589 | 0.009 |  |
| pulse | reserved | forward | 1.423 | 1.907 | 2.199 | 1.745 | 1.606 | 1.429 | 1.425 | 2.338 | 1.637 | 1.769 | 1.742 | 1.446 | 0.022 |  |
| pulse | reserved | reverse | 1.486 | 1.497 | 2.257 | 1.798 | 1.665 | 1.512 | 1.419 | 2.356 | 1.604 | 1.707 | 1.714 | 1.438 | 0.025 |  |
| sparse | open | forward | 2.557 | 2.514 | 3.067 | 2.936 | 2.936 | 2.515 | 2.492 | 3.221 | 2.891 | 2.897 | 2.902 | 2.489 | 0.042 |  |
| sparse | open | reverse | 2.527 | 2.513 | 3.094 | 2.907 | 2.928 | 2.529 | 2.833 | 3.611 | 3.318 | 3.291 | 3.360 | 2.833 | 0.002 |  |
| sparse | reserved | forward | 2.534 | 2.730 | 3.184 | 2.927 | 2.950 | 2.626 | 2.529 | 3.260 | 2.933 | 2.965 | 2.926 | 2.538 | 0.092 |  |
| sparse | reserved | reverse | 2.614 | 2.611 | 3.241 | 3.013 | 3.044 | 2.626 | 2.578 | 3.307 | 3.005 | 2.981 | 3.027 | 2.569 | 0.011 |  |
| above | open | forward | 0.419 | 0.460 | 1.139 | 0.445 | 0.450 | 0.438 | 0.409 | 1.241 | 0.441 | 0.440 | 0.435 | 0.414 | 0.020 |  |
| above | open | reverse | 0.431 | 0.443 | 1.148 | 0.449 | 0.461 | 0.429 | 0.468 | 1.458 | 0.512 | 0.488 | 0.492 | 0.461 | 0.007 |  |
| above | reserved | forward | 0.461 | 0.480 | 1.229 | 0.472 | 0.458 | 0.493 | 0.454 | 1.252 | 0.479 | 0.480 | 0.469 | 0.443 | 0.032 |  |
| above | reserved | reverse | 0.450 | 0.471 | 1.184 | 0.482 | 0.468 | 0.477 | 0.444 | 1.248 | 0.453 | 0.460 | 0.472 | 0.445 | 0.027 |  |
| intervals | open | forward | 1.658 | 1.603 | 2.170 | 1.789 | 1.824 | 1.662 | 1.674 | 2.170 | 1.808 | 1.822 | 1.794 | 1.661 | 0.013 |  |
| intervals | open | reverse | 1.667 | 1.621 | 2.184 | 1.825 | 1.845 | 1.668 | 1.673 | 2.180 | 1.898 | 1.799 | 1.767 | 1.677 | 0.004 |  |
| intervals | reserved | forward | 1.703 | 1.663 | 2.284 | 1.810 | 1.836 | 1.669 | 1.645 | 2.190 | 1.819 | 1.808 | 1.786 | 1.647 | 0.034 |  |
| intervals | reserved | reverse | 1.711 | 1.681 | 2.254 | 1.887 | 1.893 | 1.712 | 1.666 | 2.234 | 1.873 | 1.817 | 1.791 | 1.667 | 0.001 |  |
| short | open | forward | 2.091 | 2.017 | 2.231 | 2.333 | 2.324 | 2.071 | 2.083 | 2.243 | 2.325 | 2.273 | 2.265 | 2.078 | 0.020 |  |
| short | open | reverse | 2.122 | 2.058 | 2.242 | 2.297 | 2.319 | 2.095 | 2.110 | 2.245 | 2.324 | 2.289 | 2.285 | 2.145 | 0.035 |  |
| short | reserved | forward | 2.297 | 1.989 | 2.273 | 2.390 | 2.365 | 2.319 | 2.097 | 2.239 | 2.344 | 2.314 | 2.310 | 2.102 | 0.022 |  |
| short | reserved | reverse | 2.160 | 2.140 | 2.375 | 2.400 | 2.480 | 2.270 | 2.092 | 2.236 | 2.323 | 2.299 | 2.258 | 2.100 | 0.111 |  |
| irregular | open | forward | 2.876 | 2.896 | 2.943 | 3.146 | 3.075 | 2.858 | 2.863 | 3.031 | 3.067 | 3.087 | 3.086 | 2.854 | 0.018 |  |
| irregular | open | reverse | 2.878 | 2.852 | 2.938 | 3.115 | 3.106 | 2.857 | 2.883 | 3.059 | 3.064 | 3.158 | 3.148 | 2.900 | 0.021 |  |
| irregular | reserved | forward | 2.851 | 2.904 | 2.964 | 3.114 | 3.128 | 2.934 | 2.852 | 3.076 | 3.109 | 3.126 | 3.129 | 2.869 | 0.083 |  |
| irregular | reserved | reverse | 2.984 | 3.061 | 3.054 | 3.094 | 3.238 | 2.965 | 2.842 | 3.007 | 3.083 | 3.081 | 3.081 | 2.854 | 0.019 |  |
| islands | open | forward | 1.487 | 1.487 | 2.167 | 1.781 | 1.670 | 1.474 | 1.496 | 2.308 | 1.771 | 1.818 | 1.795 | 1.521 | 0.025 |  |
| islands | open | reverse | 1.481 | 1.504 | 2.183 | 1.811 | 1.672 | 1.479 | 1.496 | 2.266 | 1.708 | 1.822 | 1.784 | 1.476 | 0.021 |  |
| islands | reserved | forward | 1.490 | 1.508 | 2.502 | 1.806 | 1.696 | 1.637 | 1.479 | 2.383 | 1.655 | 1.779 | 1.786 | 1.495 | 0.148 |  |
| islands | reserved | reverse | 1.550 | 1.557 | 2.255 | 1.851 | 1.737 | 1.535 | 1.476 | 2.319 | 1.681 | 1.799 | 1.780 | 1.491 | 0.016 |  |
| switch | open | forward | 1.691 | 1.647 | 2.263 | 1.856 | 1.921 | 1.703 | 1.708 | 2.317 | 1.893 | 1.865 | 1.858 | 1.708 | 0.011 |  |
| switch | open | reverse | 1.713 | 1.661 | 2.268 | 1.869 | 1.886 | 1.712 | 1.716 | 2.269 | 1.893 | 1.887 | 1.890 | 1.704 | 0.013 |  |
| switch | reserved | forward | 1.829 | 1.672 | 2.335 | 1.977 | 1.953 | 1.763 | 1.708 | 2.260 | 1.888 | 1.891 | 1.885 | 1.690 | 0.066 |  |
| switch | reserved | reverse | 1.767 | 1.754 | 2.407 | 1.925 | 2.036 | 1.755 | 1.683 | 2.257 | 1.859 | 1.845 | 1.844 | 1.689 | 0.012 |  |
| bands | open | forward | 1.693 | 1.711 | 2.808 | 2.119 | 2.176 | 1.696 | 1.700 | 3.008 | 1.942 | 2.138 | 2.121 | 1.702 | 0.003 |  |
| bands | open | reverse | 1.705 | 1.714 | 2.843 | 2.110 | 2.134 | 1.696 | 1.730 | 3.006 | 1.955 | 2.153 | 2.180 | 1.705 | 0.025 |  |
| bands | reserved | forward | 1.695 | 1.769 | 2.826 | 2.218 | 2.155 | 1.720 | 1.679 | 2.978 | 1.920 | 2.147 | 2.118 | 1.716 | 0.037 |  |
| bands | reserved | reverse | 1.775 | 1.777 | 2.927 | 2.202 | 2.284 | 1.786 | 1.703 | 2.984 | 1.927 | 2.113 | 2.101 | 1.704 | 0.010 |  |
| drift | open | forward | 2.186 | 2.205 | 3.917 | 2.578 | 2.620 | 2.185 | 2.191 | 4.018 | 2.514 | 2.616 | 2.600 | 2.189 | 0.003 |  |
| drift | open | reverse | 2.188 | 2.197 | 3.928 | 2.596 | 2.606 | 2.190 | 2.219 | 4.055 | 2.546 | 2.604 | 2.582 | 2.231 | 0.011 |  |
| drift | reserved | forward | 2.228 | 2.230 | 4.153 | 3.319 | 2.616 | 2.224 | 2.215 | 3.991 | 2.544 | 2.607 | 2.601 | 2.201 | 0.014 |  |
| drift | reserved | reverse | 2.268 | 2.329 | 4.089 | 2.708 | 2.757 | 2.287 | 2.179 | 4.011 | 2.523 | 2.588 | 2.585 | 2.198 | 0.020 |  |
| mixedHigh | open | forward | 0.413 | 0.440 | 1.139 | 2.889 | 0.519 | 0.465 | 0.439 | 1.270 | 0.433 | 0.630 | 0.591 | 0.456 | 0.052 |  |
| mixedHigh | open | reverse | 0.462 | 0.417 | 1.136 | 2.888 | 0.522 | 0.456 | 0.468 | 1.256 | 0.425 | 0.665 | 0.597 | 0.434 | 0.034 |  |
| mixedHigh | reserved | forward | 0.453 | 0.416 | 1.278 | 3.291 | 0.535 | 0.468 | 0.466 | 1.297 | 0.462 | 0.644 | 0.608 | 0.459 | 0.015 |  |
| mixedHigh | reserved | reverse | 0.473 | 0.460 | 1.237 | 3.083 | 0.595 | 0.501 | 0.471 | 1.252 | 0.471 | 0.664 | 0.614 | 0.490 | 0.028 |  |
| rotate | open | forward | 0.456 | 0.441 | 1.144 | 2.916 | 0.524 | 0.445 | 0.442 | 1.269 | 0.437 | 0.629 | 0.585 | 0.443 | 0.011 |  |
| rotate | open | reverse | 0.437 | 0.394 | 1.133 | 2.913 | 0.527 | 0.490 | 0.445 | 1.268 | 0.444 | 0.642 | 0.575 | 0.443 | 0.053 |  |
| rotate | reserved | forward | 0.452 | 0.415 | 1.123 | 3.016 | 0.540 | 0.445 | 0.452 | 1.270 | 0.483 | 0.649 | 0.615 | 0.486 | 0.034 |  |
| rotate | reserved | reverse | 0.492 | 0.464 | 1.198 | 3.029 | 0.591 | 0.518 | 0.498 | 1.267 | 0.485 | 0.673 | 0.610 | 0.483 | 0.026 |  |
| gaps | open | forward | 0.487 | 0.413 | 1.174 | 3.654 | 3.332 | 0.474 | 0.476 | 1.344 | 0.536 | 0.709 | 0.648 | 0.482 | 0.013 |  |
| gaps | open | reverse | 0.443 | 0.405 | 1.174 | 3.640 | 3.294 | 0.446 | 0.462 | 1.290 | 0.529 | 0.665 | 0.641 | 0.446 | 0.016 |  |
| gaps | reserved | forward | 0.454 | 0.401 | 1.173 | 3.753 | 3.895 | 0.491 | 0.476 | 1.303 | 0.531 | 0.708 | 0.668 | 0.470 | 0.036 |  |
| gaps | reserved | reverse | 0.481 | 0.442 | 1.266 | 3.826 | 3.541 | 0.482 | 0.489 | 1.281 | 0.546 | 0.711 | 0.659 | 0.497 | 0.008 |  |
| couple | open | forward | 0.487 | 0.476 | 1.171 | 3.649 | 3.264 | 0.451 | 0.460 | 1.292 | 0.514 | 0.757 | 0.670 | 0.451 | 0.037 |  |
| couple | open | reverse | 0.433 | 0.450 | 1.161 | 3.636 | 3.287 | 0.440 | 0.448 | 1.287 | 0.506 | 0.753 | 0.658 | 0.468 | 0.020 |  |
| couple | reserved | forward | 0.440 | 0.457 | 1.172 | 3.984 | 3.265 | 0.454 | 0.474 | 1.287 | 0.515 | 0.767 | 0.652 | 0.469 | 0.014 |  |
| couple | reserved | reverse | 0.520 | 0.515 | 1.234 | 3.825 | 3.445 | 0.530 | 0.469 | 1.293 | 0.539 | 0.762 | 0.669 | 0.479 | 0.010 |  |
| dense | open | forward | 0.521 | 0.529 | 1.261 | 3.467 | 3.424 | 0.524 | 0.508 | 1.280 | 1.184 | 0.669 | 0.704 | 0.507 | 0.003 |  |
| dense | open | reverse | 0.517 | 0.493 | 1.212 | 3.456 | 3.436 | 0.518 | 0.512 | 1.286 | 1.195 | 0.676 | 0.721 | 0.529 | 0.016 |  |
| dense | reserved | forward | 0.532 | 0.490 | 1.226 | 3.558 | 3.436 | 0.529 | 0.537 | 1.299 | 1.219 | 0.692 | 0.752 | 0.550 | 0.013 |  |
| dense | reserved | reverse | 0.558 | 0.519 | 1.263 | 3.606 | 3.569 | 0.534 | 0.557 | 1.284 | 1.193 | 0.680 | 0.731 | 0.551 | 0.023 |  |
| steps | open | forward | 0.575 | 0.556 | 1.232 | 3.586 | 3.262 | 0.599 | 0.598 | 1.362 | 0.611 | 0.823 | 0.770 | 0.607 | 0.024 |  |
| steps | open | reverse | 0.591 | 0.553 | 1.244 | 3.595 | 3.257 | 0.578 | 0.574 | 1.391 | 0.595 | 0.830 | 0.778 | 0.596 | 0.021 |  |
| steps | reserved | forward | 0.615 | 0.626 | 1.443 | 3.684 | 3.396 | 0.592 | 0.626 | 1.400 | 0.607 | 0.841 | 0.780 | 0.606 | 0.023 |  |
| steps | reserved | reverse | 0.602 | 0.550 | 1.287 | 3.754 | 3.372 | 0.615 | 0.608 | 1.373 | 0.623 | 0.821 | 0.793 | 0.615 | 0.013 |  |
| patches | open | forward | 0.561 | 0.530 | 1.186 | 3.635 | 3.026 | 0.585 | 0.550 | 1.312 | 0.528 | 0.740 | 0.743 | 0.568 | 0.025 |  |
| patches | open | reverse | 0.573 | 0.491 | 1.208 | 3.672 | 3.026 | 0.581 | 0.564 | 1.319 | 0.519 | 0.737 | 0.767 | 0.580 | 0.016 |  |
| patches | reserved | forward | 0.592 | 0.584 | 1.261 | 3.622 | 3.014 | 0.588 | 0.596 | 1.323 | 0.530 | 0.753 | 0.757 | 0.607 | 0.011 |  |
| patches | reserved | reverse | 0.610 | 0.488 | 1.284 | 3.857 | 3.169 | 0.602 | 0.590 | 1.302 | 0.532 | 0.750 | 0.756 | 0.582 | 0.008 |  |
| salt | open | forward | 0.815 | 0.797 | 1.374 | 3.510 | 3.421 | 0.800 | 0.825 | 1.510 | 2.916 | 1.026 | 1.017 | 0.858 | 0.033 |  |
| salt | open | reverse | 0.800 | 0.851 | 1.368 | 3.491 | 3.453 | 0.799 | 0.808 | 1.490 | 2.906 | 0.995 | 1.000 | 0.838 | 0.030 |  |
| salt | reserved | forward | 0.820 | 0.793 | 1.371 | 3.629 | 3.436 | 0.815 | 0.839 | 1.513 | 2.947 | 1.009 | 0.995 | 0.836 | 0.005 |  |
| salt | reserved | reverse | 0.856 | 0.849 | 1.411 | 3.643 | 3.555 | 0.835 | 0.964 | 1.752 | 3.415 | 1.182 | 1.183 | 0.969 | 0.020 |  |
| spray | open | forward | 1.571 | 2.325 | 2.068 | 3.273 | 3.218 | 1.552 | 1.571 | 2.195 | 3.311 | 2.439 | 2.506 | 1.608 | 0.037 |  |
| spray | open | reverse | 1.592 | 2.359 | 2.082 | 3.302 | 3.274 | 1.580 | 1.576 | 2.190 | 3.281 | 2.425 | 2.500 | 1.566 | 0.012 |  |
| spray | reserved | forward | 1.556 | 2.353 | 2.087 | 3.487 | 3.294 | 1.760 | 1.596 | 2.209 | 3.299 | 2.425 | 2.473 | 1.588 | 0.204 |  |
| spray | reserved | reverse | 1.627 | 2.443 | 2.139 | 3.397 | 3.388 | 1.635 | 1.594 | 2.156 | 3.215 | 2.405 | 2.441 | 1.571 | 0.023 |  |
| rare | open | forward | 0.603 | 0.467 | 1.201 | 3.636 | 3.232 | 0.526 | 0.522 | 1.331 | 1.013 | 0.726 | 0.685 | 0.535 | 0.076 |  |
| rare | open | reverse | 0.554 | 0.491 | 1.203 | 3.641 | 3.275 | 0.551 | 0.520 | 1.319 | 1.020 | 0.713 | 0.691 | 0.519 | 0.003 |  |
| rare | reserved | forward | 0.514 | 0.482 | 1.207 | 3.711 | 3.380 | 0.530 | 0.554 | 1.331 | 1.014 | 0.737 | 0.706 | 0.556 | 0.016 |  |
| rare | reserved | reverse | 0.556 | 0.526 | 1.235 | 3.818 | 3.395 | 0.546 | 0.566 | 1.322 | 1.016 | 0.729 | 0.711 | 0.534 | 0.031 |  |
| twins | open | forward | 0.643 | 0.827 | 1.252 | 3.550 | 3.464 | 0.669 | 0.652 | 1.385 | 1.599 | 1.087 | 0.833 | 0.662 | 0.026 |  |
| twins | open | reverse | 0.653 | 0.822 | 1.269 | 3.583 | 3.459 | 0.645 | 0.659 | 1.382 | 1.595 | 1.083 | 0.826 | 0.651 | 0.008 |  |
| twins | reserved | forward | 0.663 | 0.821 | 1.278 | 3.596 | 3.581 | 0.657 | 0.669 | 1.389 | 1.612 | 1.082 | 0.837 | 0.678 | 0.009 |  |
| twins | reserved | reverse | 0.695 | 0.871 | 1.385 | 3.746 | 3.663 | 0.692 | 0.658 | 1.382 | 1.563 | 1.080 | 0.831 | 0.656 | 0.003 |  |
| mist | open | forward | 1.186 | 1.292 | 1.581 | 3.406 | 3.374 | 1.195 | 1.178 | 1.695 | 3.294 | 1.395 | 1.407 | 1.185 | 0.009 |  |
| mist | open | reverse | 1.223 | 1.318 | 1.624 | 3.422 | 3.416 | 1.212 | 1.194 | 1.732 | 3.313 | 1.405 | 1.419 | 1.191 | 0.012 |  |
| mist | reserved | forward | 1.206 | 1.311 | 1.642 | 3.492 | 3.832 | 1.178 | 1.193 | 1.749 | 3.281 | 1.401 | 1.414 | 1.192 | 0.028 |  |
| mist | reserved | reverse | 1.221 | 1.359 | 1.670 | 3.577 | 3.592 | 1.250 | 1.179 | 1.693 | 3.212 | 1.399 | 1.397 | 1.184 | 0.029 |  |
| shower | open | forward | 2.437 | 3.049 | 3.026 | 3.188 | 3.086 | 2.403 | 2.375 | 3.063 | 3.102 | 3.201 | 3.069 | 2.392 | 0.034 |  |
| shower | open | reverse | 2.398 | 3.014 | 2.996 | 3.096 | 3.097 | 2.386 | 2.426 | 3.096 | 3.108 | 3.194 | 3.066 | 2.390 | 0.036 |  |
| shower | reserved | forward | 2.448 | 3.025 | 3.117 | 3.265 | 3.300 | 2.418 | 2.376 | 3.114 | 3.073 | 3.155 | 3.068 | 2.366 | 0.030 |  |
| shower | reserved | reverse | 2.491 | 3.100 | 3.149 | 3.232 | 3.180 | 2.516 | 2.422 | 3.113 | 3.166 | 3.197 | 3.114 | 2.411 | 0.025 |  |
| triplets | open | forward | 1.391 | 1.371 | 1.301 | 3.561 | 3.493 | 1.344 | 1.333 | 1.386 | 1.665 | 1.541 | 1.530 | 1.340 | 0.047 |  |
| triplets | open | reverse | 1.376 | 1.353 | 1.289 | 3.602 | 3.502 | 1.348 | 1.357 | 1.414 | 1.692 | 1.556 | 1.558 | 1.374 | 0.028 |  |
| triplets | reserved | forward | 1.351 | 1.333 | 1.327 | 3.585 | 3.515 | 1.658 | 1.339 | 1.411 | 1.650 | 1.545 | 1.543 | 1.336 | 0.307 |  |
| triplets | reserved | reverse | 1.362 | 1.377 | 1.331 | 3.708 | 3.549 | 1.358 | 1.332 | 1.379 | 1.677 | 1.543 | 1.535 | 1.344 | 0.012 |  |

### i32 on Chromium 159.0.8154.58

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | C | C resume | C sparse | C pairs | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.450 | 1.500 | 2.200 | 1.700 | 1.800 | 1.400 | 1.400 | 2.300 | 1.800 | 1.700 | 1.800 | 1.400 | 0.050 |  |
| valid | open | reverse | 1.450 | 1.750 | 2.250 | 1.700 | 1.750 | 1.400 | 1.400 | 2.300 | 1.800 | 1.800 | 1.800 | 1.500 | 0.100 |  |
| valid | reserved | forward | 1.450 | 1.500 | 2.200 | 1.700 | 1.900 | 1.500 | 1.500 | 2.300 | 1.700 | 1.700 | 1.800 | 1.450 | 0.050 |  |
| valid | reserved | reverse | 1.400 | 1.450 | 2.150 | 1.700 | 1.800 | 1.500 | 1.450 | 2.300 | 1.700 | 1.700 | 1.750 | 1.450 | 0.100 |  |
| edges | open | forward | 1.700 | 1.750 | 2.300 | 2.050 | 2.100 | 1.700 | 1.750 | 2.400 | 2.200 | 2.100 | 2.100 | 1.700 | 0.050 |  |
| edges | open | reverse | 1.750 | 2.100 | 2.350 | 2.050 | 2.100 | 1.800 | 1.700 | 2.400 | 2.100 | 2.100 | 2.100 | 1.800 | 0.100 |  |
| edges | reserved | forward | 1.750 | 1.800 | 2.550 | 2.350 | 2.150 | 1.750 | 1.700 | 2.400 | 2.150 | 2.000 | 2.200 | 1.800 | 0.100 |  |
| edges | reserved | reverse | 1.800 | 1.850 | 2.300 | 2.100 | 2.100 | 1.800 | 1.700 | 2.300 | 2.100 | 2.050 | 2.100 | 1.700 | 0.000 |  |
| scattered | open | forward | 2.600 | 2.600 | 5.800 | 2.900 | 3.000 | 2.600 | 2.600 | 5.800 | 3.100 | 2.950 | 3.100 | 2.600 | 0.000 |  |
| scattered | open | reverse | 2.600 | 2.600 | 5.900 | 3.050 | 3.100 | 2.650 | 2.550 | 5.850 | 3.150 | 2.950 | 3.100 | 2.650 | 0.100 |  |
| scattered | reserved | forward | 2.600 | 2.850 | 6.500 | 3.000 | 3.000 | 2.600 | 2.550 | 5.700 | 3.000 | 2.950 | 3.000 | 2.600 | 0.050 |  |
| scattered | reserved | reverse | 2.650 | 2.600 | 5.900 | 3.000 | 3.000 | 2.600 | 2.600 | 5.700 | 3.000 | 2.950 | 3.000 | 2.600 | 0.050 |  |
| burst | open | forward | 1.450 | 1.450 | 2.200 | 1.700 | 1.800 | 1.400 | 1.400 | 2.350 | 1.800 | 1.700 | 1.800 | 1.500 | 0.100 |  |
| burst | open | reverse | 1.500 | 1.750 | 2.200 | 1.800 | 1.750 | 1.450 | 1.400 | 2.300 | 1.800 | 1.750 | 1.800 | 1.400 | 0.050 |  |
| burst | reserved | forward | 1.550 | 1.500 | 2.200 | 1.800 | 1.800 | 1.450 | 1.400 | 2.300 | 1.750 | 1.700 | 1.800 | 1.450 | 0.100 |  |
| burst | reserved | reverse | 1.400 | 1.500 | 2.200 | 1.700 | 1.800 | 1.500 | 1.400 | 2.300 | 1.750 | 1.750 | 1.750 | 1.400 | 0.100 |  |
| invalid | open | forward | 0.400 | 0.400 | 1.200 | 0.450 | 0.450 | 0.400 | 0.450 | 1.300 | 0.450 | 0.450 | 0.400 | 0.400 | 0.050 |  |
| invalid | open | reverse | 0.400 | 0.500 | 1.150 | 0.450 | 0.450 | 0.450 | 0.500 | 1.250 | 0.450 | 0.450 | 0.500 | 0.450 | 0.050 |  |
| invalid | reserved | forward | 0.450 | 0.500 | 1.200 | 0.500 | 0.450 | 0.450 | 0.400 | 1.200 | 0.500 | 0.450 | 0.500 | 0.500 | 0.100 |  |
| invalid | reserved | reverse | 0.400 | 0.400 | 1.100 | 0.400 | 0.500 | 0.450 | 0.450 | 1.300 | 0.400 | 0.500 | 0.450 | 0.450 | 0.050 |  |
| pulse | open | forward | 1.500 | 1.500 | 2.300 | 1.750 | 1.800 | 1.500 | 1.600 | 2.450 | 1.900 | 1.750 | 1.900 | 1.500 | 0.100 |  |
| pulse | open | reverse | 1.500 | 1.800 | 2.300 | 1.800 | 1.750 | 1.500 | 1.500 | 2.300 | 1.800 | 1.700 | 1.800 | 1.500 | 0.000 |  |
| pulse | reserved | forward | 1.500 | 1.550 | 2.200 | 1.750 | 1.800 | 1.600 | 1.400 | 2.350 | 1.800 | 1.800 | 1.750 | 1.450 | 0.100 |  |
| pulse | reserved | reverse | 1.500 | 1.550 | 2.150 | 1.750 | 1.800 | 1.400 | 1.500 | 2.300 | 1.850 | 1.700 | 1.800 | 1.450 | 0.100 |  |
| sparse | open | forward | 2.600 | 2.550 | 3.100 | 3.000 | 3.000 | 2.500 | 2.600 | 3.200 | 3.100 | 2.900 | 3.050 | 2.600 | 0.100 |  |
| sparse | open | reverse | 2.500 | 2.600 | 3.050 | 2.950 | 2.950 | 2.600 | 2.500 | 3.250 | 3.100 | 2.950 | 3.050 | 2.500 | 0.100 |  |
| sparse | reserved | forward | 3.000 | 2.550 | 3.200 | 3.050 | 2.950 | 2.550 | 2.600 | 3.200 | 3.050 | 2.900 | 3.000 | 2.550 | 0.450 |  |
| sparse | reserved | reverse | 2.550 | 2.600 | 3.050 | 2.900 | 3.000 | 2.600 | 2.600 | 3.300 | 3.150 | 3.100 | 3.100 | 2.600 | 0.050 |  |
| above | open | forward | 0.450 | 0.450 | 1.100 | 0.400 | 0.400 | 0.400 | 0.400 | 1.350 | 0.450 | 0.450 | 0.400 | 0.400 | 0.050 |  |
| above | open | reverse | 0.450 | 0.500 | 1.200 | 0.500 | 0.500 | 0.400 | 0.400 | 1.250 | 0.500 | 0.450 | 0.450 | 0.500 | 0.100 |  |
| above | reserved | forward | 0.450 | 0.500 | 1.250 | 0.500 | 0.400 | 0.450 | 0.400 | 1.300 | 0.500 | 0.500 | 0.400 | 0.500 | 0.100 |  |
| above | reserved | reverse | 0.500 | 0.500 | 1.200 | 0.500 | 0.400 | 0.400 | 0.500 | 1.350 | 0.400 | 0.400 | 0.400 | 0.400 | 0.100 |  |
| intervals | open | forward | 1.600 | 1.600 | 2.200 | 1.900 | 1.900 | 1.650 | 1.600 | 2.250 | 1.950 | 1.900 | 2.000 | 1.650 | 0.050 |  |
| intervals | open | reverse | 1.600 | 1.850 | 2.200 | 1.900 | 1.900 | 1.700 | 1.600 | 2.200 | 1.900 | 1.850 | 1.900 | 1.600 | 0.100 |  |
| intervals | reserved | forward | 1.600 | 1.650 | 2.300 | 2.100 | 1.900 | 1.550 | 1.600 | 2.200 | 1.900 | 1.800 | 1.900 | 1.600 | 0.050 |  |
| intervals | reserved | reverse | 1.600 | 1.550 | 2.200 | 1.900 | 1.850 | 1.650 | 1.700 | 2.200 | 1.950 | 1.850 | 1.900 | 1.600 | 0.100 |  |
| short | open | forward | 1.950 | 2.050 | 2.300 | 2.300 | 2.300 | 2.000 | 2.100 | 2.350 | 2.450 | 2.350 | 2.450 | 2.000 | 0.100 |  |
| short | open | reverse | 2.000 | 2.400 | 2.250 | 2.350 | 2.400 | 2.000 | 1.950 | 2.250 | 2.400 | 2.300 | 2.400 | 1.950 | 0.000 |  |
| short | reserved | forward | 2.150 | 2.050 | 2.250 | 3.050 | 2.350 | 2.100 | 1.950 | 2.250 | 2.400 | 2.300 | 2.350 | 1.950 | 0.050 |  |
| short | reserved | reverse | 2.000 | 2.100 | 2.250 | 2.400 | 2.300 | 2.000 | 2.000 | 2.350 | 2.450 | 2.300 | 2.400 | 2.000 | 0.000 |  |
| irregular | open | forward | 2.800 | 3.000 | 2.950 | 3.100 | 3.200 | 2.900 | 2.900 | 3.100 | 3.200 | 3.200 | 3.200 | 2.900 | 0.100 |  |
| irregular | open | reverse | 2.900 | 3.000 | 3.150 | 3.150 | 3.100 | 2.900 | 2.900 | 3.000 | 3.200 | 3.050 | 3.150 | 2.800 | 0.100 |  |
| irregular | reserved | forward | 2.900 | 3.200 | 2.950 | 3.300 | 3.550 | 2.900 | 2.900 | 3.100 | 3.150 | 3.150 | 3.200 | 2.800 | 0.100 |  |
| irregular | reserved | reverse | 2.900 | 2.950 | 2.950 | 3.100 | 3.100 | 2.900 | 2.900 | 3.050 | 3.250 | 3.200 | 3.200 | 3.000 | 0.100 |  |
| islands | open | forward | 1.500 | 1.500 | 2.200 | 1.800 | 1.800 | 1.500 | 1.550 | 2.350 | 1.950 | 1.850 | 1.900 | 1.600 | 0.050 |  |
| islands | open | reverse | 1.500 | 1.800 | 2.200 | 1.850 | 1.800 | 1.500 | 1.500 | 2.300 | 1.900 | 1.800 | 1.850 | 1.500 | 0.000 |  |
| islands | reserved | forward | 1.650 | 1.550 | 2.200 | 1.800 | 1.950 | 1.600 | 1.500 | 2.200 | 1.800 | 1.800 | 1.850 | 1.500 | 0.050 |  |
| islands | reserved | reverse | 1.550 | 1.600 | 2.100 | 1.800 | 1.800 | 1.500 | 1.500 | 2.350 | 1.850 | 1.800 | 1.900 | 1.500 | 0.050 |  |
| switch | open | forward | 1.600 | 1.650 | 2.250 | 1.900 | 1.900 | 1.700 | 1.600 | 2.300 | 2.100 | 1.900 | 1.950 | 1.650 | 0.100 |  |
| switch | open | reverse | 1.600 | 1.900 | 2.300 | 1.900 | 1.900 | 1.600 | 1.600 | 2.300 | 2.000 | 1.900 | 1.950 | 1.600 | 0.000 |  |
| switch | reserved | forward | 1.750 | 1.800 | 2.600 | 2.000 | 1.900 | 1.600 | 1.600 | 2.200 | 2.000 | 1.850 | 1.950 | 1.600 | 0.150 |  |
| switch | reserved | reverse | 1.600 | 1.600 | 2.300 | 1.900 | 1.900 | 1.700 | 1.650 | 2.300 | 2.000 | 1.950 | 1.900 | 1.700 | 0.100 |  |
| bands | open | forward | 1.750 | 1.750 | 2.800 | 2.050 | 2.200 | 1.750 | 1.800 | 3.100 | 2.300 | 2.150 | 2.150 | 1.800 | 0.000 |  |
| bands | open | reverse | 1.700 | 2.000 | 2.800 | 2.000 | 2.200 | 1.700 | 1.900 | 3.200 | 2.200 | 2.100 | 2.300 | 1.950 | 0.050 |  |
| bands | reserved | forward | 1.850 | 1.800 | 2.850 | 2.050 | 2.200 | 1.950 | 1.700 | 3.000 | 2.100 | 2.050 | 2.150 | 1.800 | 0.100 |  |
| bands | reserved | reverse | 1.700 | 1.800 | 2.800 | 2.100 | 2.200 | 1.750 | 1.700 | 3.000 | 2.150 | 2.000 | 2.100 | 1.700 | 0.050 |  |
| drift | open | forward | 2.200 | 2.200 | 3.900 | 2.600 | 2.700 | 2.200 | 2.350 | 4.300 | 2.900 | 2.700 | 2.800 | 2.400 | 0.050 |  |
| drift | open | reverse | 2.200 | 2.400 | 4.000 | 2.600 | 2.700 | 2.250 | 2.200 | 4.100 | 2.700 | 2.600 | 2.700 | 2.200 | 0.050 |  |
| drift | reserved | forward | 2.250 | 2.250 | 4.200 | 2.600 | 2.750 | 2.250 | 2.150 | 4.000 | 2.700 | 2.550 | 2.700 | 2.200 | 0.050 |  |
| drift | reserved | reverse | 2.200 | 2.200 | 3.850 | 2.700 | 2.700 | 2.200 | 2.250 | 4.000 | 2.650 | 2.550 | 2.700 | 2.300 | 0.050 |  |
| mixedHigh | open | forward | 0.400 | 0.400 | 1.150 | 2.900 | 0.500 | 0.400 | 0.500 | 1.400 | 0.500 | 0.750 | 0.800 | 0.500 | 0.000 |  |
| mixedHigh | open | reverse | 0.450 | 0.400 | 1.150 | 2.900 | 0.600 | 0.400 | 0.400 | 1.300 | 0.450 | 0.600 | 0.700 | 0.350 | 0.050 |  |
| mixedHigh | reserved | forward | 0.400 | 0.500 | 1.150 | 2.950 | 0.500 | 0.450 | 0.400 | 1.300 | 0.400 | 0.650 | 0.750 | 0.400 | 0.050 |  |
| mixedHigh | reserved | reverse | 0.400 | 0.400 | 1.150 | 2.900 | 0.550 | 0.500 | 0.400 | 1.200 | 0.400 | 0.650 | 0.650 | 0.500 | 0.100 |  |
| rotate | open | forward | 0.400 | 0.450 | 1.200 | 2.900 | 0.500 | 0.450 | 0.550 | 1.350 | 0.400 | 0.700 | 0.700 | 0.500 | 0.050 |  |
| rotate | open | reverse | 0.500 | 0.500 | 1.200 | 2.900 | 0.550 | 0.450 | 0.400 | 1.200 | 0.450 | 0.650 | 0.700 | 0.450 | 0.050 |  |
| rotate | reserved | forward | 0.500 | 0.400 | 1.100 | 2.900 | 0.600 | 0.500 | 0.500 | 1.250 | 0.500 | 0.650 | 0.700 | 0.450 | 0.050 |  |
| rotate | reserved | reverse | 0.500 | 0.400 | 1.200 | 3.100 | 0.500 | 0.500 | 0.400 | 1.300 | 0.400 | 0.600 | 0.700 | 0.400 | 0.000 |  |
| gaps | open | forward | 0.450 | 0.400 | 1.200 | 3.650 | 3.250 | 0.500 | 0.450 | 1.300 | 0.500 | 0.750 | 0.750 | 0.500 | 0.050 |  |
| gaps | open | reverse | 0.500 | 0.500 | 1.200 | 3.700 | 3.300 | 0.500 | 0.450 | 1.300 | 0.500 | 0.700 | 0.750 | 0.500 | 0.050 |  |
| gaps | reserved | forward | 0.500 | 0.500 | 1.100 | 3.700 | 3.300 | 0.500 | 0.500 | 1.250 | 0.600 | 0.650 | 0.750 | 0.500 | 0.000 |  |
| gaps | reserved | reverse | 0.450 | 0.400 | 1.150 | 3.700 | 3.300 | 0.450 | 0.500 | 1.300 | 0.500 | 0.700 | 0.800 | 0.500 | 0.000 |  |
| couple | open | forward | 0.450 | 0.400 | 1.200 | 3.600 | 3.300 | 0.500 | 0.500 | 1.350 | 0.550 | 0.800 | 0.900 | 0.500 | 0.050 |  |
| couple | open | reverse | 0.400 | 0.500 | 1.200 | 3.650 | 3.300 | 0.500 | 0.450 | 1.300 | 0.500 | 0.800 | 0.700 | 0.450 | 0.100 |  |
| couple | reserved | forward | 0.500 | 0.450 | 1.200 | 3.700 | 3.250 | 0.450 | 0.400 | 1.300 | 0.500 | 0.700 | 0.800 | 0.450 | 0.050 |  |
| couple | reserved | reverse | 0.500 | 0.450 | 1.250 | 3.700 | 3.300 | 0.500 | 0.500 | 1.300 | 0.550 | 0.750 | 0.800 | 0.500 | 0.000 |  |
| dense | open | forward | 0.500 | 0.500 | 1.300 | 3.500 | 3.500 | 0.500 | 0.500 | 1.300 | 1.250 | 0.700 | 0.800 | 0.600 | 0.100 |  |
| dense | open | reverse | 0.500 | 0.600 | 1.250 | 3.500 | 3.600 | 0.550 | 0.500 | 1.300 | 1.300 | 0.650 | 0.800 | 0.550 | 0.050 |  |
| dense | reserved | forward | 0.550 | 0.500 | 1.300 | 3.600 | 3.500 | 0.500 | 0.550 | 1.300 | 1.250 | 0.700 | 0.800 | 0.500 | 0.050 |  |
| dense | reserved | reverse | 0.500 | 0.500 | 1.200 | 3.550 | 3.500 | 0.550 | 0.500 | 1.300 | 1.200 | 0.650 | 0.800 | 0.500 | 0.050 |  |
| steps | open | forward | 0.500 | 0.500 | 1.200 | 3.700 | 3.250 | 0.600 | 0.500 | 1.400 | 0.600 | 0.800 | 0.850 | 0.600 | 0.100 |  |
| steps | open | reverse | 0.600 | 0.550 | 1.200 | 3.600 | 3.300 | 0.600 | 0.550 | 1.400 | 0.600 | 0.800 | 0.900 | 0.550 | 0.000 |  |
| steps | reserved | forward | 0.600 | 0.500 | 1.300 | 3.600 | 3.500 | 0.550 | 0.500 | 1.350 | 0.600 | 0.800 | 0.900 | 0.600 | 0.100 |  |
| steps | reserved | reverse | 0.600 | 0.550 | 1.300 | 3.700 | 3.300 | 0.600 | 0.600 | 1.300 | 0.600 | 0.800 | 0.900 | 0.600 | 0.000 |  |
| patches | open | forward | 0.600 | 0.550 | 1.250 | 3.600 | 3.050 | 0.550 | 0.500 | 1.350 | 0.550 | 0.800 | 0.900 | 0.550 | 0.050 |  |
| patches | open | reverse | 0.600 | 0.500 | 1.200 | 3.700 | 3.000 | 0.550 | 0.600 | 1.300 | 0.500 | 0.700 | 0.800 | 0.600 | 0.050 |  |
| patches | reserved | forward | 0.600 | 0.550 | 1.200 | 3.650 | 3.100 | 0.600 | 0.550 | 1.300 | 0.500 | 0.700 | 0.800 | 0.600 | 0.050 |  |
| patches | reserved | reverse | 0.600 | 0.500 | 1.200 | 3.600 | 3.000 | 0.600 | 0.650 | 1.300 | 0.550 | 0.750 | 0.900 | 0.600 | 0.050 |  |
| salt | open | forward | 0.850 | 0.800 | 1.400 | 3.500 | 3.400 | 0.800 | 0.900 | 1.600 | 3.150 | 1.100 | 1.150 | 0.900 | 0.050 |  |
| salt | open | reverse | 0.800 | 0.800 | 1.400 | 3.500 | 3.500 | 0.800 | 0.850 | 1.500 | 2.900 | 1.000 | 1.050 | 0.900 | 0.050 |  |
| salt | reserved | forward | 0.850 | 0.800 | 1.400 | 3.550 | 3.500 | 0.800 | 0.800 | 1.500 | 2.850 | 0.950 | 1.000 | 0.800 | 0.050 |  |
| salt | reserved | reverse | 0.850 | 0.800 | 1.400 | 3.500 | 3.400 | 0.900 | 0.850 | 1.500 | 2.900 | 1.000 | 1.050 | 0.800 | 0.050 |  |
| spray | open | forward | 1.700 | 2.400 | 2.100 | 3.300 | 3.350 | 1.700 | 1.700 | 2.200 | 3.300 | 2.400 | 2.450 | 1.650 | 0.050 |  |
| spray | open | reverse | 1.700 | 2.400 | 2.100 | 3.300 | 3.350 | 1.700 | 1.700 | 2.150 | 3.300 | 2.400 | 2.400 | 1.600 | 0.100 |  |
| spray | reserved | forward | 1.650 | 2.400 | 2.100 | 3.300 | 3.250 | 1.650 | 1.600 | 2.200 | 3.200 | 2.400 | 2.400 | 1.600 | 0.000 |  |
| spray | reserved | reverse | 1.700 | 2.400 | 2.150 | 3.300 | 3.200 | 1.700 | 1.700 | 2.200 | 3.300 | 2.500 | 2.450 | 1.700 | 0.000 |  |
| rare | open | forward | 0.600 | 0.500 | 1.200 | 3.600 | 3.300 | 0.600 | 0.550 | 1.400 | 1.150 | 0.800 | 0.950 | 0.600 | 0.050 |  |
| rare | open | reverse | 0.550 | 0.500 | 1.200 | 3.600 | 3.300 | 0.500 | 0.500 | 1.400 | 1.000 | 0.750 | 0.800 | 0.600 | 0.100 |  |
| rare | reserved | forward | 0.500 | 0.500 | 1.200 | 3.600 | 3.300 | 0.550 | 0.500 | 1.300 | 1.000 | 0.800 | 0.800 | 0.550 | 0.050 |  |
| rare | reserved | reverse | 0.550 | 0.500 | 1.250 | 3.600 | 3.300 | 0.550 | 0.550 | 1.300 | 1.000 | 0.750 | 0.800 | 0.550 | 0.000 |  |
| twins | open | forward | 0.700 | 0.850 | 1.300 | 3.650 | 3.500 | 0.700 | 0.700 | 1.400 | 1.600 | 1.100 | 0.900 | 0.700 | 0.000 |  |
| twins | open | reverse | 0.700 | 0.800 | 1.300 | 3.600 | 3.450 | 0.600 | 0.600 | 1.400 | 1.550 | 1.100 | 0.900 | 0.600 | 0.100 |  |
| twins | reserved | forward | 0.700 | 0.800 | 1.300 | 3.600 | 3.500 | 0.700 | 0.700 | 1.450 | 1.600 | 1.100 | 0.950 | 0.800 | 0.100 |  |
| twins | reserved | reverse | 0.700 | 0.850 | 1.300 | 3.650 | 3.600 | 0.750 | 0.600 | 1.400 | 1.600 | 1.050 | 0.900 | 0.650 | 0.050 |  |
| mist | open | forward | 1.300 | 1.300 | 1.600 | 3.400 | 3.400 | 1.300 | 1.200 | 1.750 | 3.350 | 1.500 | 1.600 | 1.300 | 0.100 |  |
| mist | open | reverse | 1.250 | 1.300 | 1.600 | 3.450 | 3.400 | 1.300 | 1.300 | 1.700 | 3.300 | 1.350 | 1.500 | 1.300 | 0.050 |  |
| mist | reserved | forward | 1.300 | 1.300 | 1.650 | 3.500 | 3.400 | 1.200 | 1.200 | 1.700 | 3.350 | 1.400 | 1.500 | 1.250 | 0.100 |  |
| mist | reserved | reverse | 1.300 | 1.300 | 1.700 | 3.500 | 3.500 | 1.300 | 1.200 | 1.700 | 3.300 | 1.400 | 1.450 | 1.250 | 0.050 |  |
| shower | open | forward | 2.500 | 3.100 | 3.150 | 3.200 | 3.100 | 2.500 | 2.500 | 3.200 | 3.300 | 3.300 | 3.200 | 2.500 | 0.000 |  |
| shower | open | reverse | 2.500 | 3.000 | 3.000 | 3.100 | 3.200 | 2.500 | 2.500 | 3.150 | 3.200 | 3.200 | 3.100 | 2.500 | 0.000 |  |
| shower | reserved | forward | 2.500 | 3.000 | 3.000 | 3.200 | 3.150 | 2.500 | 2.500 | 3.100 | 3.150 | 3.250 | 3.100 | 2.450 | 0.050 |  |
| shower | reserved | reverse | 2.550 | 3.200 | 3.100 | 3.250 | 3.400 | 2.650 | 2.400 | 3.000 | 3.150 | 3.200 | 3.050 | 2.400 | 0.100 |  |
| triplets | open | forward | 1.400 | 1.300 | 1.300 | 3.600 | 3.500 | 1.400 | 1.550 | 1.600 | 1.850 | 1.800 | 1.850 | 1.500 | 0.050 |  |
| triplets | open | reverse | 1.350 | 1.300 | 1.300 | 3.600 | 3.500 | 1.400 | 1.400 | 1.400 | 1.700 | 1.650 | 1.600 | 1.400 | 0.050 |  |
| triplets | reserved | forward | 1.400 | 1.350 | 1.300 | 3.600 | 3.500 | 1.400 | 1.350 | 1.400 | 1.700 | 1.500 | 1.600 | 1.400 | 0.050 |  |
| triplets | reserved | reverse | 1.500 | 1.500 | 1.350 | 3.900 | 3.850 | 1.500 | 1.400 | 1.400 | 1.700 | 1.500 | 1.600 | 1.400 | 0.000 |  |

### i32 on Firefox 162.0

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | C | C resume | C sparse | C pairs | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 4.000 | 2.500 | 6.000 | 2.000 | 2.500 | 4.000 | 4.000 | 7.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 |  |
| valid | open | reverse | 1.000 | 1.500 | 3.000 | 1.500 | 1.500 | 1.500 | 1.500 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| valid | reserved | forward | 3.000 | 3.000 | 7.000 | 2.000 | 3.000 | 3.000 | 2.000 | 6.000 | 2.000 | 3.000 | 2.500 | 1.000 | 1.000 |  |
| valid | reserved | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 1.500 | 2.000 | 1.500 | 3.000 | 1.500 | 1.000 | 1.500 | 1.500 | 0.000 | yes |
| edges | open | forward | 1.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| edges | open | reverse | 2.000 | 2.000 | 3.500 | 1.500 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| edges | reserved | forward | 1.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| edges | reserved | reverse | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 |  |
| scattered | open | forward | 3.000 | 3.000 | 6.000 | 3.500 | 4.000 | 2.500 | 3.000 | 6.000 | 3.500 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| scattered | open | reverse | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 2.500 | 2.500 | 6.000 | 4.000 | 3.000 | 3.500 | 2.000 | 0.500 |  |
| scattered | reserved | forward | 3.000 | 2.500 | 6.000 | 3.000 | 3.000 | 3.000 | 2.500 | 6.000 | 3.000 | 3.000 | 3.500 | 2.000 | 0.500 |  |
| scattered | reserved | reverse | 3.000 | 3.000 | 7.000 | 4.000 | 4.000 | 3.000 | 3.000 | 6.500 | 3.000 | 3.000 | 3.500 | 3.000 | 0.000 |  |
| burst | open | forward | 2.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.500 | 3.000 | 1.500 | 1.500 | 1.000 | 1.500 | 1.000 | yes |
| burst | open | reverse | 1.500 | 1.000 | 3.000 | 1.500 | 1.000 | 1.000 | 1.500 | 3.000 | 2.000 | 1.000 | 1.000 | 2.000 | 0.500 |  |
| burst | reserved | forward | 1.000 | 1.000 | 3.000 | 1.000 | 1.500 | 1.000 | 1.000 | 3.000 | 1.500 | 2.000 | 2.000 | 1.000 | 0.000 |  |
| burst | reserved | reverse | 1.500 | 1.500 | 3.000 | 2.000 | 1.500 | 1.000 | 1.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 1.000 |  |
| invalid | open | forward | 0.000 | 1.000 | 1.000 | 0.000 | 0.000 | 0.500 | 0.000 | 1.000 | 0.500 | 0.000 | 1.000 | 0.000 | 0.500 | yes |
| invalid | open | reverse | 0.000 | 1.000 | 2.000 | 0.000 | 0.000 | 1.000 | 1.000 | 2.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | yes |
| invalid | reserved | forward | 1.000 | 1.000 | 1.500 | 1.000 | 1.000 | 0.000 | 0.000 | 1.500 | 0.000 | 1.000 | 0.500 | 0.000 | 1.000 | yes |
| invalid | reserved | reverse | 0.500 | 0.500 | 2.000 | 0.000 | 1.000 | 0.500 | 0.000 | 1.500 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | yes |
| pulse | open | forward | 1.000 | 1.000 | 4.000 | 1.500 | 2.000 | 1.500 | 1.000 | 3.000 | 1.500 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| pulse | open | reverse | 2.000 | 1.000 | 3.000 | 1.000 | 2.000 | 1.500 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| pulse | reserved | forward | 1.000 | 1.500 | 3.000 | 1.500 | 2.000 | 1.000 | 2.000 | 3.000 | 1.500 | 1.500 | 1.500 | 1.500 | 0.500 | yes |
| pulse | reserved | reverse | 1.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 1.000 | 3.000 | 1.500 | 1.000 | 2.000 | 1.000 | 1.000 | yes |
| sparse | open | forward | 3.000 | 2.500 | 4.500 | 3.000 | 3.500 | 2.500 | 2.000 | 4.000 | 3.000 | 3.500 | 4.000 | 2.000 | 0.500 |  |
| sparse | open | reverse | 2.500 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 2.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 1.000 |  |
| sparse | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| sparse | reserved | reverse | 3.000 | 2.000 | 4.500 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 2.500 | 0.500 |  |
| above | open | forward | 1.000 | 0.500 | 2.000 | 1.000 | 0.000 | 1.000 | 0.000 | 1.000 | 0.000 | 0.500 | 0.000 | 0.000 | 0.000 | yes |
| above | open | reverse | 0.000 | 0.000 | 1.500 | 0.500 | 0.500 | 0.000 | 0.000 | 2.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| above | reserved | forward | 0.500 | 0.000 | 2.000 | 0.000 | 0.000 | 0.000 | 0.500 | 2.000 | 1.000 | 0.000 | 0.000 | 0.500 | 0.500 | yes |
| above | reserved | reverse | 0.500 | 0.000 | 2.000 | 1.000 | 0.500 | 0.000 | 0.500 | 2.000 | 1.000 | 0.500 | 1.000 | 0.500 | 0.500 | yes |
| intervals | open | forward | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | yes |
| intervals | open | reverse | 1.500 | 2.000 | 2.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 0.500 |  |
| intervals | reserved | forward | 1.500 | 1.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| intervals | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| short | open | forward | 2.000 | 2.500 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| short | open | reverse | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| short | reserved | forward | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| short | reserved | reverse | 2.000 | 2.000 | 3.000 | 3.000 | 3.500 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| irregular | open | forward | 3.000 | 3.000 | 3.500 | 3.000 | 3.500 | 3.500 | 3.000 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 0.500 |  |
| irregular | open | reverse | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.500 | 4.000 | 3.000 | 3.000 | 1.000 |  |
| irregular | reserved | forward | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 0.500 |  |
| irregular | reserved | reverse | 3.500 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 0.500 |  |
| islands | open | forward | 2.000 | 1.000 | 4.000 | 1.500 | 2.000 | 1.500 | 2.000 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 0.500 | yes |
| islands | open | reverse | 2.000 | 1.500 | 3.000 | 2.000 | 1.500 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 |  |
| islands | reserved | forward | 1.000 | 1.500 | 3.000 | 2.000 | 1.500 | 1.000 | 1.500 | 3.500 | 2.000 | 2.000 | 1.500 | 1.500 | 0.000 |  |
| islands | reserved | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 1.000 | 1.500 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |  |
| switch | open | forward | 1.000 | 2.000 | 3.000 | 2.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 1.000 | 0.500 |  |
| switch | open | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| switch | reserved | forward | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 1.000 | 2.000 | 0.500 |  |
| switch | reserved | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 1.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| bands | open | forward | 1.500 | 2.000 | 3.500 | 2.500 | 1.500 | 1.500 | 1.500 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| bands | open | reverse | 1.500 | 1.500 | 3.500 | 2.000 | 2.000 | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| bands | reserved | forward | 1.000 | 1.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| bands | reserved | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| drift | open | forward | 2.000 | 2.500 | 5.000 | 3.000 | 3.000 | 2.000 | 2.000 | 4.500 | 2.000 | 2.500 | 3.000 | 3.000 | 1.000 |  |
| drift | open | reverse | 2.000 | 3.000 | 5.000 | 3.000 | 2.500 | 3.000 | 2.000 | 5.000 | 3.000 | 3.000 | 3.000 | 2.500 | 1.000 |  |
| drift | reserved | forward | 2.000 | 2.000 | 5.000 | 2.500 | 3.000 | 2.000 | 2.000 | 5.000 | 3.000 | 3.000 | 2.500 | 3.000 | 1.000 |  |
| drift | reserved | reverse | 3.000 | 3.000 | 4.500 | 3.000 | 3.500 | 2.000 | 2.000 | 5.000 | 3.000 | 3.000 | 2.000 | 2.500 | 1.000 |  |
| mixedHigh | open | forward | 0.000 | 0.000 | 2.000 | 3.000 | 1.000 | 1.000 | 0.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| mixedHigh | open | reverse | 0.500 | 0.500 | 2.000 | 3.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.000 | yes |
| mixedHigh | reserved | forward | 1.000 | 0.000 | 2.000 | 3.000 | 0.500 | 1.000 | 0.000 | 2.000 | 0.000 | 0.000 | 1.000 | 0.500 | 0.500 | yes |
| mixedHigh | reserved | reverse | 1.000 | 0.000 | 2.000 | 3.000 | 0.000 | 1.000 | 0.500 | 1.500 | 0.500 | 1.000 | 0.500 | 1.000 | 0.500 | yes |
| rotate | open | forward | 1.000 | 0.000 | 1.500 | 3.000 | 1.000 | 1.000 | 0.000 | 2.500 | 0.000 | 1.000 | 1.000 | 0.000 | 0.000 | yes |
| rotate | open | reverse | 0.500 | 0.500 | 2.000 | 3.500 | 0.000 | 0.000 | 0.000 | 2.000 | 0.000 | 0.500 | 1.000 | 1.000 | 1.000 | yes |
| rotate | reserved | forward | 0.000 | 0.500 | 1.500 | 3.500 | 0.500 | 0.000 | 0.000 | 1.500 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 | yes |
| rotate | reserved | reverse | 1.000 | 0.500 | 2.000 | 3.000 | 0.500 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| gaps | open | forward | 1.000 | 1.000 | 1.500 | 4.000 | 4.000 | 0.500 | 1.000 | 1.500 | 0.000 | 1.000 | 0.500 | 0.500 | 0.500 | yes |
| gaps | open | reverse | 0.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| gaps | reserved | forward | 0.000 | 0.000 | 2.000 | 4.000 | 3.500 | 1.000 | 0.000 | 1.500 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| gaps | reserved | reverse | 1.000 | 0.000 | 2.000 | 5.500 | 4.000 | 1.000 | 1.000 | 2.000 | 0.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| couple | open | forward | 0.500 | 0.000 | 1.000 | 4.000 | 4.000 | 0.500 | 0.500 | 2.000 | 1.000 | 1.000 | 0.000 | 0.500 | 0.000 | yes |
| couple | open | reverse | 1.000 | 0.000 | 2.000 | 4.000 | 4.000 | 0.000 | 0.000 | 1.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| couple | reserved | forward | 1.000 | 1.000 | 1.500 | 4.000 | 4.000 | 1.000 | 0.000 | 1.500 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | yes |
| couple | reserved | reverse | 1.000 | 0.000 | 2.000 | 4.500 | 4.000 | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| dense | open | forward | 0.500 | 1.000 | 1.500 | 4.000 | 4.000 | 0.000 | 0.000 | 2.000 | 1.000 | 0.500 | 1.000 | 0.000 | 0.500 | yes |
| dense | open | reverse | 0.000 | 0.000 | 2.000 | 4.000 | 4.000 | 1.000 | 0.000 | 2.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | yes |
| dense | reserved | forward | 0.000 | 0.000 | 2.000 | 4.000 | 3.500 | 0.000 | 0.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | yes |
| dense | reserved | reverse | 1.000 | 0.500 | 2.000 | 4.000 | 4.500 | 1.000 | 1.000 | 2.000 | 1.000 | 0.500 | 0.000 | 0.000 | 1.000 | yes |
| steps | open | forward | 0.000 | 1.000 | 2.000 | 4.000 | 3.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| steps | open | reverse | 0.500 | 1.000 | 1.000 | 4.500 | 3.000 | 0.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| steps | reserved | forward | 0.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| steps | reserved | reverse | 1.000 | 1.000 | 2.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 | yes |
| patches | open | forward | 1.000 | 1.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| patches | open | reverse | 1.000 | 1.000 | 2.000 | 4.500 | 3.500 | 0.000 | 0.500 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| patches | reserved | forward | 1.000 | 0.000 | 2.000 | 4.000 | 3.500 | 0.500 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| patches | reserved | reverse | 1.000 | 0.000 | 2.000 | 5.500 | 4.000 | 0.500 | 0.500 | 2.000 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 | yes |
| salt | open | forward | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 3.500 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | open | reverse | 1.000 | 1.000 | 1.500 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 3.000 | 0.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | reserved | forward | 1.000 | 0.500 | 2.500 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 4.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | reserved | reverse | 1.000 | 1.000 | 2.500 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| spray | open | forward | 1.500 | 2.000 | 3.000 | 4.000 | 3.500 | 1.000 | 1.000 | 2.000 | 4.000 | 2.500 | 2.000 | 1.000 | 0.500 | yes |
| spray | open | reverse | 1.500 | 2.000 | 2.500 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 0.500 |  |
| spray | reserved | forward | 2.000 | 2.000 | 2.000 | 4.000 | 3.500 | 1.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.500 | 2.000 | 1.000 |  |
| spray | reserved | reverse | 2.000 | 2.500 | 3.000 | 4.000 | 4.500 | 1.500 | 2.000 | 2.500 | 4.000 | 2.500 | 2.000 | 1.000 | 1.000 |  |
| rare | open | forward | 1.000 | 0.000 | 2.000 | 4.000 | 4.000 | 0.500 | 0.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| rare | open | reverse | 0.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | yes |
| rare | reserved | forward | 0.000 | 0.500 | 1.000 | 4.000 | 3.000 | 0.500 | 0.000 | 1.500 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | yes |
| rare | reserved | reverse | 1.000 | 0.500 | 2.000 | 5.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.500 | 0.500 | 0.500 | yes |
| twins | open | forward | 0.000 | 0.500 | 2.000 | 4.000 | 4.000 | 0.500 | 0.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| twins | open | reverse | 1.000 | 1.000 | 1.500 | 5.000 | 4.000 | 0.500 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| twins | reserved | forward | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 0.500 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| twins | reserved | reverse | 1.000 | 1.000 | 2.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| mist | open | forward | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.500 | 1.000 | 2.000 | 4.000 | 1.500 | 1.000 | 1.000 | 0.500 | yes |
| mist | open | reverse | 1.500 | 1.500 | 2.000 | 4.000 | 4.000 | 1.000 | 2.000 | 2.000 | 4.000 | 1.500 | 1.000 | 1.000 | 1.000 | yes |
| mist | reserved | forward | 1.000 | 1.000 | 2.000 | 4.000 | 3.500 | 1.000 | 1.000 | 2.000 | 4.000 | 1.500 | 2.000 | 1.000 | 0.000 | yes |
| mist | reserved | reverse | 2.000 | 1.000 | 2.000 | 5.000 | 4.500 | 1.000 | 2.000 | 2.000 | 4.000 | 1.000 | 1.500 | 1.500 | 1.000 |  |
| shower | open | forward | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.500 | 3.000 | 3.000 | 2.500 | 0.500 |  |
| shower | open | reverse | 3.000 | 3.000 | 3.500 | 3.500 | 3.500 | 3.000 | 2.000 | 3.500 | 3.500 | 4.000 | 3.500 | 3.000 | 1.000 |  |
| shower | reserved | forward | 2.000 | 3.000 | 3.000 | 4.000 | 3.500 | 2.000 | 2.500 | 3.000 | 3.000 | 3.500 | 3.000 | 2.000 | 0.500 |  |
| shower | reserved | reverse | 3.000 | 3.500 | 4.000 | 4.000 | 4.500 | 2.500 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| triplets | open | forward | 2.000 | 1.000 | 1.500 | 4.000 | 4.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | yes |
| triplets | open | reverse | 1.500 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 4.000 | 4.000 | 3.500 | 2.000 | 2.500 | 4.000 | 0.500 |  |
| triplets | reserved | forward | 1.500 | 1.000 | 2.500 | 4.000 | 4.000 | 2.000 | 1.000 | 2.000 | 1.500 | 2.000 | 1.000 | 1.000 | 0.500 | yes |
| triplets | reserved | reverse | 3.500 | 3.000 | 4.000 | 12.000 | 9.500 | 4.000 | 4.000 | 5.500 | 4.000 | 4.000 | 3.000 | 2.500 | 1.500 |  |

### i32 on WebKit 27.2

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | C | C resume | C sparse | C pairs | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 2.000 | 3.000 | 1.500 | 2.000 | 2.500 | 2.000 | 3.000 | 2.000 | 1.000 | 1.000 | 2.000 | 0.500 |  |
| valid | open | reverse | 2.000 | 2.000 | 3.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 1.000 | 2.000 | 2.500 | 0.500 |  |
| valid | reserved | forward | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.500 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| valid | reserved | reverse | 3.000 | 3.500 | 5.000 | 4.000 | 3.500 | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| edges | open | forward | 2.500 | 2.000 | 3.500 | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 1.000 | 2.000 | 1.000 |  |
| edges | open | reverse | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 1.500 | 2.000 | 2.500 | 1.000 |  |
| edges | reserved | forward | 3.000 | 3.000 | 5.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 3.500 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| edges | reserved | reverse | 3.500 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.500 | 5.000 | 3.000 | 4.000 | 4.000 | 4.000 | 0.500 |  |
| scattered | open | forward | 3.000 | 3.500 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| scattered | open | reverse | 3.000 | 3.000 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| scattered | reserved | forward | 4.000 | 4.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| scattered | reserved | reverse | 4.000 | 4.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 8.000 | 5.000 | 4.500 | 4.500 | 4.000 | 0.000 |  |
| burst | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.500 | 1.500 | 2.000 | 1.000 |  |
| burst | open | reverse | 3.000 | 2.500 | 3.500 | 1.500 | 1.000 | 2.000 | 2.500 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| burst | reserved | forward | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 4.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.500 | 3.000 | 4.000 | 3.000 | 3.000 | 1.000 |  |
| invalid | open | forward | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 1.000 | 1.000 | 2.000 | 0.500 | 0.500 | 0.500 | 1.000 | 0.000 | yes |
| invalid | open | reverse | 1.000 | 0.500 | 2.000 | 1.000 | 0.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.000 | 0.000 | 1.000 | 0.000 | yes |
| invalid | reserved | forward | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| invalid | reserved | reverse | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| pulse | open | forward | 2.500 | 2.000 | 3.000 | 1.500 | 2.000 | 2.500 | 3.000 | 3.000 | 1.500 | 1.000 | 1.500 | 2.000 | 1.000 |  |
| pulse | open | reverse | 2.500 | 2.000 | 3.000 | 2.000 | 1.500 | 2.000 | 3.000 | 3.000 | 2.000 | 1.500 | 1.000 | 2.000 | 1.000 |  |
| pulse | reserved | forward | 3.000 | 3.000 | 5.000 | 3.500 | 3.500 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| pulse | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 4.000 | 3.000 | 5.000 | 3.000 | 4.000 | 3.500 | 3.000 | 1.000 |  |
| sparse | open | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 0.500 |  |
| sparse | open | reverse | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| sparse | reserved | forward | 4.500 | 5.000 | 5.500 | 5.000 | 5.500 | 4.000 | 4.000 | 6.000 | 4.500 | 5.000 | 5.000 | 4.000 | 0.500 |  |
| sparse | reserved | reverse | 4.500 | 4.000 | 6.000 | 5.500 | 5.000 | 4.500 | 4.000 | 6.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| above | open | forward | 1.000 | 1.000 | 2.000 | 0.000 | 0.500 | 1.000 | 1.000 | 2.000 | 0.500 | 0.500 | 1.000 | 0.500 | 0.500 | yes |
| above | open | reverse | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 1.000 | 1.000 | 2.000 | 0.500 | 0.500 | 1.000 | 1.000 | 0.000 | yes |
| above | reserved | forward | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| above | reserved | reverse | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| intervals | open | forward | 2.500 | 3.000 | 3.000 | 1.500 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| intervals | open | reverse | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 1.000 |  |
| intervals | reserved | forward | 3.000 | 3.500 | 4.000 | 3.500 | 3.500 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| intervals | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 0.500 |  |
| short | open | forward | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| short | open | reverse | 3.000 | 3.000 | 4.000 | 2.000 | 2.500 | 3.000 | 3.000 | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| short | reserved | forward | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 1.000 |  |
| short | reserved | reverse | 4.000 | 4.000 | 4.500 | 4.500 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 4.000 | 4.000 | 0.000 |  |
| irregular | open | forward | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 | 0.500 |  |
| irregular | open | reverse | 4.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| irregular | reserved | forward | 4.000 | 4.000 | 5.000 | 5.000 | 4.500 | 4.000 | 4.000 | 5.000 | 4.500 | 5.000 | 4.000 | 4.000 | 0.000 |  |
| irregular | reserved | reverse | 5.000 | 4.500 | 5.000 | 5.000 | 5.500 | 4.500 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.500 |  |
| islands | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 0.000 |  |
| islands | open | reverse | 3.000 | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 0.000 |  |
| islands | reserved | forward | 3.000 | 3.000 | 5.000 | 3.500 | 3.500 | 3.000 | 3.000 | 5.000 | 3.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| islands | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 5.000 | 3.500 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| switch | open | forward | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| switch | open | reverse | 2.500 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 1.500 | 2.000 | 3.000 | 0.500 |  |
| switch | reserved | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 0.000 |  |
| switch | reserved | reverse | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| bands | open | forward | 2.500 | 3.000 | 4.000 | 2.000 | 2.000 | 2.500 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 0.000 |  |
| bands | open | reverse | 2.500 | 3.000 | 4.000 | 2.000 | 2.000 | 2.500 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| bands | reserved | forward | 3.500 | 3.000 | 6.000 | 4.000 | 4.000 | 3.500 | 3.000 | 5.000 | 4.000 | 4.500 | 4.000 | 3.500 | 0.500 |  |
| bands | reserved | reverse | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 1.000 |  |
| drift | open | forward | 3.000 | 3.000 | 5.000 | 2.000 | 3.000 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 3.000 | 3.000 | 0.000 |  |
| drift | open | reverse | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| drift | reserved | forward | 4.000 | 4.000 | 7.000 | 5.000 | 5.000 | 4.000 | 4.000 | 6.500 | 4.000 | 4.000 | 4.500 | 4.000 | 0.000 |  |
| drift | reserved | reverse | 4.000 | 4.000 | 6.500 | 4.500 | 4.500 | 4.000 | 4.000 | 6.000 | 4.000 | 5.000 | 4.000 | 3.500 | 0.500 |  |
| mixedHigh | open | forward | 0.500 | 0.500 | 2.000 | 3.000 | 0.500 | 1.000 | 1.000 | 2.000 | 0.000 | 0.000 | 0.500 | 0.500 | 0.500 | yes |
| mixedHigh | open | reverse | 1.000 | 1.000 | 2.000 | 3.000 | 0.000 | 0.500 | 0.500 | 2.000 | 0.500 | 0.000 | 0.000 | 1.000 | 0.500 | yes |
| mixedHigh | reserved | forward | 0.500 | 0.000 | 3.000 | 5.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | yes |
| mixedHigh | reserved | reverse | 1.000 | 0.000 | 3.000 | 5.000 | 1.000 | 1.000 | 1.000 | 2.000 | 0.000 | 0.500 | 1.000 | 1.000 | 0.000 | yes |
| rotate | open | forward | 1.000 | 0.500 | 2.000 | 3.000 | 0.500 | 1.000 | 1.000 | 3.000 | 0.000 | 0.000 | 1.000 | 0.500 | 0.500 | yes |
| rotate | open | reverse | 1.000 | 0.500 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 2.000 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | yes |
| rotate | reserved | forward | 1.000 | 0.000 | 3.000 | 5.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| rotate | reserved | reverse | 1.000 | 0.000 | 3.000 | 5.000 | 1.000 | 1.000 | 0.500 | 2.000 | 0.000 | 0.500 | 0.000 | 1.000 | 0.500 | yes |
| gaps | open | forward | 1.000 | 0.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 2.000 | 0.500 | 1.000 | 0.000 | 1.000 | 0.000 | yes |
| gaps | open | reverse | 1.000 | 0.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 2.000 | 0.500 | 0.500 | 0.500 | 1.000 | 0.000 | yes |
| gaps | reserved | forward | 1.000 | 0.500 | 3.000 | 5.000 | 5.000 | 0.000 | 1.000 | 2.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 | yes |
| gaps | reserved | reverse | 0.500 | 1.000 | 3.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.500 | 1.000 | 0.500 | 0.500 | yes |
| couple | open | forward | 1.000 | 1.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 2.000 | 0.500 | 0.500 | 0.500 | 1.000 | 0.000 | yes |
| couple | open | reverse | 0.500 | 1.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.000 | 0.500 | 1.000 | 0.500 | yes |
| couple | reserved | forward | 1.000 | 1.000 | 3.000 | 5.000 | 4.500 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| couple | reserved | reverse | 1.000 | 1.000 | 4.000 | 5.500 | 5.000 | 1.000 | 1.000 | 3.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.000 | yes |
| dense | open | forward | 1.000 | 0.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.000 | yes |
| dense | open | reverse | 1.000 | 1.000 | 3.000 | 3.000 | 3.000 | 1.000 | 1.000 | 3.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.000 | yes |
| dense | reserved | forward | 1.000 | 0.500 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 | 3.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| dense | reserved | reverse | 0.500 | 0.000 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 | 2.500 | 2.000 | 0.500 | 1.000 | 1.000 | 0.500 | yes |
| steps | open | forward | 1.000 | 1.000 | 2.000 | 3.500 | 3.000 | 1.000 | 1.000 | 2.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.000 | yes |
| steps | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 3.500 | 1.000 | 1.000 | 2.000 | 0.000 | 0.500 | 0.500 | 1.000 | 0.000 | yes |
| steps | reserved | forward | 1.000 | 1.000 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| steps | reserved | reverse | 1.000 | 1.000 | 3.000 | 5.500 | 5.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| patches | open | forward | 0.500 | 1.000 | 2.000 | 4.000 | 3.000 | 1.000 | 0.500 | 2.000 | 0.500 | 1.000 | 0.500 | 1.000 | 0.500 | yes |
| patches | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 2.500 | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | yes |
| patches | reserved | forward | 1.000 | 1.000 | 3.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| patches | reserved | reverse | 1.000 | 1.000 | 3.000 | 5.500 | 4.500 | 1.000 | 1.000 | 2.500 | 1.000 | 0.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | open | forward | 1.000 | 1.000 | 2.000 | 3.500 | 3.000 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 |  |
| salt | open | reverse | 1.000 | 1.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | reserved | forward | 1.000 | 1.000 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 | 3.000 | 4.500 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| salt | reserved | reverse | 1.000 | 1.000 | 3.000 | 5.000 | 5.000 | 1.500 | 1.000 | 3.000 | 4.000 | 1.000 | 1.000 | 1.000 | 0.500 | yes |
| spray | open | forward | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 0.000 |  |
| spray | open | reverse | 2.000 | 3.000 | 3.000 | 4.000 | 3.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| spray | reserved | forward | 2.000 | 3.000 | 4.000 | 5.000 | 6.000 | 2.000 | 2.000 | 3.000 | 5.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| spray | reserved | reverse | 2.000 | 3.000 | 4.000 | 5.000 | 5.000 | 2.000 | 2.000 | 3.000 | 5.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| rare | open | forward | 1.000 | 0.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 0.500 | 1.000 | 0.000 | yes |
| rare | open | reverse | 1.000 | 1.000 | 2.000 | 3.000 | 3.000 | 1.000 | 0.500 | 2.000 | 1.000 | 0.000 | 0.000 | 1.000 | 0.500 | yes |
| rare | reserved | forward | 1.000 | 0.000 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| rare | reserved | reverse | 1.000 | 0.500 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 | 2.500 | 2.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| twins | open | forward | 1.000 | 1.000 | 2.500 | 4.000 | 3.500 | 1.000 | 1.000 | 2.500 | 1.500 | 1.000 | 0.500 | 1.000 | 0.000 | yes |
| twins | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 1.000 | 1.000 | 0.500 | 0.500 | yes |
| twins | reserved | forward | 1.000 | 1.000 | 3.000 | 5.000 | 5.000 | 1.000 | 1.000 | 2.000 | 2.500 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| twins | reserved | reverse | 1.000 | 1.000 | 3.000 | 5.500 | 5.000 | 1.000 | 1.000 | 3.000 | 2.500 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| mist | open | forward | 2.000 | 1.000 | 2.500 | 3.500 | 4.000 | 2.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.500 | 2.000 | 1.000 |  |
| mist | open | reverse | 2.000 | 1.000 | 3.000 | 3.000 | 3.500 | 1.000 | 1.000 | 2.000 | 3.500 | 1.000 | 1.000 | 2.000 | 1.000 |  |
| mist | reserved | forward | 2.000 | 1.500 | 3.000 | 5.000 | 5.000 | 2.000 | 1.000 | 3.000 | 5.000 | 2.000 | 1.500 | 1.000 | 0.000 |  |
| mist | reserved | reverse | 1.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.000 | 3.000 | 5.000 | 1.000 | 1.500 | 1.000 | 1.000 |  |
| shower | open | forward | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| shower | open | reverse | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| shower | reserved | forward | 3.000 | 4.000 | 4.500 | 5.000 | 5.000 | 3.500 | 3.000 | 4.000 | 5.000 | 4.500 | 4.000 | 3.000 | 0.500 |  |
| shower | reserved | reverse | 3.000 | 4.500 | 5.000 | 5.000 | 5.000 | 3.000 | 3.000 | 4.500 | 5.500 | 5.000 | 5.000 | 3.500 | 0.500 |  |
| triplets | open | forward | 1.500 | 2.000 | 2.000 | 4.000 | 3.500 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 0.500 |  |
| triplets | open | reverse | 2.000 | 2.000 | 2.000 | 4.000 | 3.500 | 1.500 | 2.000 | 2.500 | 2.000 | 1.000 | 2.000 | 2.000 | 0.500 |  |
| triplets | reserved | forward | 2.000 | 2.000 | 3.000 | 6.000 | 5.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 0.000 |  |
| triplets | reserved | reverse | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.500 | 2.500 | 2.000 | 2.000 | 1.000 | 1.000 |  |

### i64 on Node v26.14.0

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | C | C resume | C sparse | C pairs | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.760 | 1.701 | 2.525 | 2.066 | 2.041 | 1.754 | 1.861 | 2.533 | 2.044 | 2.221 | 2.047 | 1.911 | 0.049 |  |
| valid | open | reverse | 1.847 | 1.818 | 2.561 | 2.088 | 2.148 | 1.853 | 1.775 | 2.462 | 2.035 | 2.025 | 2.003 | 1.792 | 0.017 |  |
| valid | reserved | forward | 2.042 | 1.866 | 2.540 | 2.336 | 2.140 | 1.942 | 1.866 | 2.518 | 2.098 | 2.084 | 2.163 | 1.792 | 0.100 |  |
| valid | reserved | reverse | 1.687 | 1.636 | 2.360 | 1.980 | 1.939 | 1.708 | 1.889 | 2.630 | 2.117 | 2.277 | 2.157 | 1.884 | 0.021 |  |
| edges | open | forward | 1.966 | 1.905 | 2.488 | 2.246 | 2.354 | 1.939 | 2.018 | 2.674 | 2.334 | 2.485 | 2.371 | 2.025 | 0.026 |  |
| edges | open | reverse | 2.341 | 2.216 | 2.729 | 2.613 | 2.488 | 2.298 | 2.030 | 2.709 | 2.316 | 2.312 | 2.405 | 2.055 | 0.043 |  |
| edges | reserved | forward | 2.067 | 1.967 | 2.524 | 2.388 | 2.523 | 2.026 | 2.027 | 2.662 | 2.353 | 2.482 | 2.413 | 2.033 | 0.041 |  |
| edges | reserved | reverse | 2.006 | 1.944 | 2.433 | 2.286 | 2.217 | 1.962 | 2.090 | 2.908 | 2.651 | 2.668 | 2.750 | 2.223 | 0.132 |  |
| scattered | open | forward | 2.765 | 2.608 | 5.790 | 3.033 | 3.066 | 2.588 | 2.766 | 5.883 | 3.078 | 3.191 | 3.084 | 2.688 | 0.176 |  |
| scattered | open | reverse | 2.694 | 2.703 | 6.036 | 3.139 | 3.101 | 2.738 | 2.760 | 5.981 | 3.103 | 3.164 | 3.135 | 2.712 | 0.049 |  |
| scattered | reserved | forward | 2.699 | 2.642 | 6.057 | 3.275 | 3.345 | 2.748 | 2.603 | 5.884 | 3.070 | 3.150 | 3.024 | 2.691 | 0.089 |  |
| scattered | reserved | reverse | 2.598 | 2.613 | 5.667 | 3.063 | 3.053 | 2.593 | 2.776 | 5.917 | 3.094 | 3.203 | 3.260 | 2.826 | 0.050 |  |
| burst | open | forward | 1.704 | 1.657 | 2.479 | 1.968 | 1.928 | 1.705 | 1.767 | 2.413 | 1.990 | 1.984 | 2.047 | 1.806 | 0.039 |  |
| burst | open | reverse | 1.893 | 1.902 | 2.540 | 2.145 | 2.054 | 1.955 | 1.746 | 2.438 | 2.009 | 2.019 | 1.959 | 1.730 | 0.063 |  |
| burst | reserved | forward | 1.906 | 1.807 | 2.648 | 2.011 | 2.125 | 1.809 | 1.719 | 2.440 | 1.938 | 1.970 | 1.927 | 1.708 | 0.097 |  |
| burst | reserved | reverse | 1.750 | 1.633 | 2.400 | 1.978 | 1.993 | 1.725 | 1.764 | 2.450 | 2.187 | 2.069 | 2.103 | 1.926 | 0.162 |  |
| invalid | open | forward | 1.174 | 1.250 | 1.485 | 1.150 | 1.118 | 1.180 | 1.368 | 1.628 | 1.341 | 1.339 | 1.412 | 1.373 | 0.007 |  |
| invalid | open | reverse | 1.581 | 1.657 | 1.890 | 1.527 | 1.743 | 1.735 | 1.248 | 1.604 | 1.212 | 1.260 | 1.311 | 1.192 | 0.154 |  |
| invalid | reserved | forward | 1.346 | 1.383 | 1.620 | 1.405 | 1.333 | 1.392 | 1.230 | 1.559 | 1.270 | 1.270 | 1.245 | 1.263 | 0.046 |  |
| invalid | reserved | reverse | 1.268 | 1.205 | 1.552 | 1.261 | 1.202 | 1.316 | 1.538 | 1.947 | 1.646 | 1.638 | 1.603 | 1.555 | 0.048 |  |
| pulse | open | forward | 1.706 | 1.713 | 2.393 | 1.949 | 2.002 | 1.794 | 1.793 | 2.530 | 2.037 | 2.046 | 2.096 | 1.904 | 0.111 |  |
| pulse | open | reverse | 2.030 | 1.979 | 2.616 | 2.279 | 2.276 | 2.063 | 1.805 | 2.407 | 1.996 | 2.028 | 2.047 | 1.760 | 0.046 |  |
| pulse | reserved | forward | 1.869 | 1.882 | 2.724 | 2.008 | 2.126 | 1.868 | 1.762 | 2.501 | 1.989 | 2.014 | 2.038 | 1.783 | 0.021 |  |
| pulse | reserved | reverse | 1.702 | 1.613 | 2.372 | 1.909 | 1.983 | 1.769 | 1.844 | 2.547 | 2.065 | 2.186 | 2.079 | 1.935 | 0.091 |  |
| sparse | open | forward | 2.554 | 2.584 | 3.204 | 3.048 | 3.061 | 2.554 | 2.644 | 3.194 | 2.973 | 3.256 | 3.117 | 2.595 | 0.050 |  |
| sparse | open | reverse | 2.713 | 2.724 | 3.271 | 3.141 | 3.133 | 2.754 | 2.788 | 3.338 | 3.171 | 3.470 | 3.323 | 2.981 | 0.193 |  |
| sparse | reserved | forward | 2.787 | 2.740 | 3.417 | 3.330 | 3.231 | 2.777 | 2.705 | 3.276 | 3.103 | 3.153 | 3.131 | 2.659 | 0.047 |  |
| sparse | reserved | reverse | 2.521 | 2.572 | 3.166 | 3.020 | 3.018 | 2.556 | 2.747 | 3.400 | 3.184 | 3.231 | 3.242 | 2.598 | 0.149 |  |
| above | open | forward | 1.117 | 1.207 | 1.506 | 1.147 | 1.108 | 1.149 | 1.387 | 1.662 | 1.436 | 1.388 | 1.399 | 1.366 | 0.032 |  |
| above | open | reverse | 1.667 | 1.741 | 1.826 | 1.580 | 1.574 | 1.768 | 1.243 | 1.616 | 1.274 | 1.346 | 1.305 | 1.262 | 0.101 |  |
| above | reserved | forward | 1.357 | 1.400 | 1.627 | 1.368 | 1.416 | 1.344 | 1.164 | 1.561 | 1.233 | 1.197 | 1.227 | 1.102 | 0.062 |  |
| above | reserved | reverse | 1.038 | 1.052 | 1.441 | 1.153 | 1.193 | 1.071 | 1.451 | 1.806 | 1.454 | 1.480 | 1.483 | 1.438 | 0.033 |  |
| intervals | open | forward | 1.875 | 1.856 | 2.204 | 1.891 | 1.963 | 1.858 | 1.971 | 2.415 | 2.088 | 2.074 | 2.064 | 2.017 | 0.046 |  |
| intervals | open | reverse | 2.059 | 2.049 | 2.332 | 2.149 | 2.122 | 1.971 | 1.905 | 2.350 | 1.991 | 1.982 | 1.972 | 1.882 | 0.088 |  |
| intervals | reserved | forward | 1.930 | 2.009 | 2.403 | 2.205 | 2.198 | 2.153 | 1.864 | 2.371 | 1.964 | 1.998 | 1.974 | 1.903 | 0.223 |  |
| intervals | reserved | reverse | 1.837 | 1.798 | 2.162 | 1.949 | 1.948 | 1.819 | 1.994 | 2.451 | 2.079 | 2.078 | 2.077 | 2.032 | 0.038 |  |
| short | open | forward | 2.206 | 2.116 | 2.371 | 2.479 | 2.445 | 2.199 | 2.140 | 2.477 | 2.321 | 2.476 | 2.379 | 2.104 | 0.036 |  |
| short | open | reverse | 2.257 | 2.222 | 2.442 | 2.468 | 2.523 | 2.263 | 2.026 | 2.371 | 2.265 | 2.326 | 2.295 | 2.022 | 0.006 |  |
| short | reserved | forward | 2.281 | 2.214 | 2.399 | 2.402 | 2.438 | 2.322 | 2.133 | 2.406 | 2.331 | 2.358 | 2.418 | 2.195 | 0.063 |  |
| short | reserved | reverse | 2.064 | 2.036 | 2.256 | 2.320 | 2.379 | 2.074 | 2.225 | 2.700 | 2.544 | 2.533 | 2.630 | 2.262 | 0.037 |  |
| irregular | open | forward | 2.972 | 3.013 | 3.388 | 3.123 | 3.146 | 2.964 | 3.102 | 3.188 | 3.236 | 3.403 | 3.323 | 3.068 | 0.034 |  |
| irregular | open | reverse | 3.141 | 3.163 | 3.296 | 3.352 | 3.279 | 3.076 | 3.014 | 3.160 | 3.208 | 3.256 | 3.264 | 3.031 | 0.065 |  |
| irregular | reserved | forward | 3.373 | 3.208 | 3.321 | 3.309 | 3.536 | 3.184 | 3.006 | 3.157 | 3.305 | 3.373 | 3.396 | 3.017 | 0.189 |  |
| irregular | reserved | reverse | 2.999 | 3.004 | 2.997 | 3.165 | 3.187 | 2.989 | 3.053 | 3.403 | 3.470 | 3.325 | 3.468 | 3.076 | 0.023 |  |
| islands | open | forward | 1.863 | 1.859 | 2.531 | 2.229 | 2.000 | 1.849 | 1.813 | 2.497 | 2.015 | 2.080 | 2.122 | 1.816 | 0.013 |  |
| islands | open | reverse | 1.966 | 1.900 | 2.507 | 2.165 | 2.225 | 1.991 | 1.760 | 2.372 | 1.965 | 2.005 | 1.956 | 1.765 | 0.025 |  |
| islands | reserved | forward | 1.955 | 1.971 | 2.626 | 2.277 | 2.203 | 1.969 | 1.752 | 2.458 | 2.049 | 2.033 | 2.037 | 1.822 | 0.070 |  |
| islands | reserved | reverse | 1.743 | 1.671 | 2.388 | 2.011 | 1.991 | 1.773 | 1.910 | 2.644 | 2.166 | 2.204 | 2.367 | 1.949 | 0.040 |  |
| switch | open | forward | 2.148 | 2.162 | 2.540 | 2.230 | 2.364 | 2.214 | 1.905 | 2.495 | 2.092 | 2.177 | 2.072 | 1.976 | 0.071 |  |
| switch | open | reverse | 2.054 | 2.114 | 2.404 | 2.159 | 2.208 | 2.033 | 1.902 | 2.388 | 1.991 | 2.127 | 2.009 | 1.852 | 0.050 |  |
| switch | reserved | forward | 2.112 | 2.160 | 2.520 | 2.194 | 2.247 | 2.086 | 1.930 | 2.448 | 2.128 | 2.218 | 2.079 | 1.940 | 0.026 |  |
| switch | reserved | reverse | 1.896 | 2.059 | 2.327 | 2.062 | 2.029 | 1.898 | 2.069 | 2.484 | 2.192 | 2.398 | 2.091 | 2.042 | 0.027 |  |
| bands | open | forward | 1.905 | 1.853 | 2.981 | 2.288 | 2.255 | 1.931 | 2.022 | 3.137 | 2.502 | 2.429 | 2.420 | 2.058 | 0.036 |  |
| bands | open | reverse | 2.074 | 2.078 | 3.134 | 2.434 | 2.421 | 2.102 | 2.001 | 3.059 | 2.382 | 2.399 | 2.370 | 2.008 | 0.028 |  |
| bands | reserved | forward | 2.263 | 2.155 | 3.759 | 2.612 | 2.424 | 2.133 | 2.134 | 3.102 | 2.350 | 2.415 | 2.430 | 2.042 | 0.130 |  |
| bands | reserved | reverse | 1.978 | 1.848 | 3.018 | 2.320 | 2.278 | 1.957 | 2.023 | 3.121 | 2.360 | 2.295 | 2.340 | 2.014 | 0.021 |  |
| drift | open | forward | 2.811 | 2.679 | 4.872 | 3.265 | 3.284 | 2.779 | 2.628 | 4.835 | 3.197 | 3.096 | 3.201 | 2.798 | 0.170 |  |
| drift | open | reverse | 2.491 | 2.456 | 4.156 | 2.869 | 2.900 | 2.521 | 2.361 | 4.034 | 2.758 | 2.790 | 2.780 | 2.352 | 0.029 |  |
| drift | reserved | forward | 2.419 | 2.363 | 4.438 | 3.144 | 2.980 | 2.384 | 2.347 | 4.138 | 2.750 | 2.776 | 2.750 | 2.387 | 0.039 |  |
| drift | reserved | reverse | 2.300 | 2.289 | 3.993 | 2.738 | 2.711 | 2.309 | 2.502 | 4.350 | 2.937 | 2.936 | 3.076 | 2.499 | 0.009 |  |
| mixedHigh | open | forward | 1.192 | 1.180 | 1.520 | 3.105 | 1.296 | 1.258 | 1.424 | 1.691 | 2.077 | 2.077 | 2.437 | 1.431 | 0.066 |  |
| mixedHigh | open | reverse | 1.616 | 1.529 | 1.756 | 3.092 | 1.518 | 1.588 | 1.387 | 1.674 | 2.010 | 1.998 | 2.307 | 1.381 | 0.028 |  |
| mixedHigh | reserved | forward | 1.452 | 1.378 | 1.589 | 3.024 | 1.415 | 1.425 | 1.322 | 1.611 | 1.979 | 1.951 | 2.242 | 1.245 | 0.077 |  |
| mixedHigh | reserved | reverse | 1.266 | 1.139 | 1.469 | 3.053 | 1.338 | 1.256 | 1.241 | 1.594 | 2.034 | 1.994 | 2.264 | 1.315 | 0.074 |  |
| rotate | open | forward | 1.262 | 1.231 | 1.703 | 3.235 | 1.402 | 1.342 | 1.509 | 1.843 | 2.088 | 2.138 | 2.516 | 1.466 | 0.080 |  |
| rotate | open | reverse | 1.595 | 1.507 | 1.819 | 3.288 | 1.637 | 1.516 | 1.319 | 1.595 | 1.955 | 1.959 | 2.211 | 1.240 | 0.080 |  |
| rotate | reserved | forward | 1.278 | 1.195 | 1.519 | 3.036 | 1.338 | 1.318 | 1.195 | 1.564 | 1.927 | 1.938 | 2.287 | 1.198 | 0.040 |  |
| rotate | reserved | reverse | 1.250 | 1.138 | 1.463 | 3.056 | 1.282 | 1.101 | 1.352 | 1.660 | 2.042 | 2.024 | 2.345 | 1.367 | 0.149 |  |
| gaps | open | forward | 1.184 | 1.162 | 1.532 | 3.836 | 3.519 | 1.185 | 1.574 | 1.696 | 2.306 | 2.267 | 2.560 | 1.452 | 0.122 |  |
| gaps | open | reverse | 1.553 | 1.436 | 1.871 | 3.751 | 3.528 | 1.626 | 1.447 | 1.669 | 2.191 | 2.213 | 2.554 | 1.543 | 0.096 |  |
| gaps | reserved | forward | 1.323 | 1.161 | 1.640 | 3.860 | 3.620 | 1.368 | 1.353 | 1.634 | 2.108 | 2.045 | 2.403 | 1.335 | 0.045 |  |
| gaps | reserved | reverse | 1.265 | 1.258 | 1.529 | 3.748 | 3.422 | 1.256 | 1.562 | 1.662 | 2.188 | 2.174 | 2.380 | 1.461 | 0.101 |  |
| couple | open | forward | 1.226 | 1.179 | 1.465 | 3.756 | 3.694 | 1.298 | 1.582 | 1.775 | 2.153 | 2.141 | 2.462 | 1.636 | 0.072 |  |
| couple | open | reverse | 1.649 | 1.369 | 1.681 | 3.824 | 3.550 | 1.570 | 1.624 | 1.744 | 2.286 | 2.209 | 2.546 | 1.361 | 0.263 |  |
| couple | reserved | forward | 1.345 | 1.410 | 1.592 | 3.820 | 3.621 | 1.343 | 1.275 | 1.607 | 2.004 | 2.050 | 2.309 | 1.296 | 0.021 |  |
| couple | reserved | reverse | 1.323 | 1.298 | 1.583 | 3.713 | 3.519 | 1.357 | 1.569 | 1.688 | 2.167 | 2.116 | 2.399 | 1.430 | 0.139 |  |
| dense | open | forward | 1.712 | 1.403 | 1.668 | 4.060 | 4.194 | 1.685 | 2.045 | 1.791 | 2.655 | 2.293 | 2.979 | 1.832 | 0.213 |  |
| dense | open | reverse | 2.237 | 1.595 | 1.818 | 3.682 | 3.599 | 2.083 | 1.582 | 1.624 | 2.462 | 2.180 | 2.897 | 1.573 | 0.154 |  |
| dense | reserved | forward | 1.726 | 1.396 | 1.595 | 3.628 | 3.935 | 1.664 | 1.604 | 1.652 | 2.549 | 2.256 | 3.010 | 1.601 | 0.062 |  |
| dense | reserved | reverse | 1.628 | 1.230 | 1.641 | 3.526 | 3.537 | 1.676 | 1.640 | 1.671 | 2.420 | 2.207 | 2.899 | 1.648 | 0.049 |  |
| steps | open | forward | 1.404 | 1.166 | 1.676 | 4.003 | 3.628 | 1.385 | 1.757 | 1.932 | 2.306 | 2.365 | 2.531 | 1.641 | 0.116 |  |
| steps | open | reverse | 1.739 | 1.572 | 1.903 | 3.835 | 3.579 | 1.668 | 1.374 | 1.808 | 2.201 | 2.230 | 2.477 | 1.397 | 0.070 |  |
| steps | reserved | forward | 1.425 | 1.429 | 1.642 | 4.036 | 3.871 | 1.446 | 1.371 | 1.699 | 2.123 | 2.139 | 2.376 | 1.346 | 0.025 |  |
| steps | reserved | reverse | 1.351 | 1.292 | 1.563 | 3.689 | 3.440 | 1.362 | 1.383 | 1.712 | 2.081 | 2.104 | 2.384 | 1.493 | 0.110 |  |
| patches | open | forward | 1.273 | 1.240 | 1.591 | 4.067 | 3.582 | 1.352 | 1.603 | 1.758 | 2.192 | 2.126 | 2.486 | 1.539 | 0.078 |  |
| patches | open | reverse | 1.686 | 1.612 | 1.843 | 3.880 | 3.484 | 1.688 | 1.387 | 1.650 | 2.069 | 2.019 | 2.579 | 1.506 | 0.118 |  |
| patches | reserved | forward | 1.458 | 1.359 | 1.601 | 3.839 | 3.358 | 1.392 | 1.410 | 1.626 | 2.053 | 2.086 | 2.446 | 1.388 | 0.066 |  |
| patches | reserved | reverse | 1.384 | 1.315 | 1.533 | 3.803 | 3.270 | 1.356 | 1.424 | 1.684 | 2.059 | 2.033 | 2.384 | 1.422 | 0.027 |  |
| salt | open | forward | 1.646 | 1.525 | 1.982 | 4.091 | 3.671 | 1.649 | 1.673 | 1.897 | 3.289 | 2.440 | 2.747 | 1.730 | 0.057 |  |
| salt | open | reverse | 1.604 | 1.514 | 1.753 | 3.664 | 3.580 | 1.586 | 1.436 | 1.734 | 3.170 | 2.284 | 2.687 | 1.454 | 0.019 |  |
| salt | reserved | forward | 1.530 | 1.434 | 1.705 | 3.733 | 3.676 | 1.569 | 1.444 | 1.804 | 3.261 | 2.343 | 2.787 | 1.462 | 0.039 |  |
| salt | reserved | reverse | 1.470 | 1.479 | 1.717 | 3.597 | 3.544 | 1.493 | 1.631 | 1.978 | 3.626 | 2.567 | 2.968 | 1.676 | 0.045 |  |
| spray | open | forward | 2.245 | 2.610 | 2.491 | 3.432 | 3.596 | 2.191 | 2.174 | 2.556 | 3.524 | 3.645 | 4.390 | 2.147 | 0.054 |  |
| spray | open | reverse | 2.309 | 2.647 | 2.370 | 3.366 | 3.409 | 2.277 | 2.058 | 2.399 | 3.377 | 3.531 | 4.275 | 2.060 | 0.032 |  |
| spray | reserved | forward | 2.123 | 2.612 | 2.361 | 3.545 | 3.415 | 2.103 | 2.135 | 2.485 | 3.524 | 3.661 | 4.362 | 2.131 | 0.020 |  |
| spray | reserved | reverse | 2.084 | 2.567 | 2.376 | 3.355 | 3.336 | 2.075 | 2.180 | 2.477 | 3.422 | 3.555 | 4.294 | 2.203 | 0.023 |  |
| rare | open | forward | 1.320 | 1.192 | 1.513 | 3.966 | 3.460 | 1.341 | 1.398 | 1.651 | 2.372 | 2.107 | 2.442 | 1.385 | 0.021 |  |
| rare | open | reverse | 1.364 | 1.439 | 1.626 | 3.888 | 3.546 | 1.429 | 1.337 | 1.677 | 2.496 | 2.048 | 2.510 | 1.499 | 0.163 |  |
| rare | reserved | forward | 1.461 | 1.358 | 1.643 | 3.805 | 3.517 | 1.386 | 1.344 | 1.766 | 2.507 | 2.254 | 2.557 | 1.397 | 0.075 |  |
| rare | reserved | reverse | 1.332 | 1.272 | 1.556 | 3.727 | 3.418 | 1.387 | 1.548 | 1.961 | 2.660 | 2.416 | 2.700 | 1.579 | 0.055 |  |
| twins | open | forward | 1.392 | 1.452 | 1.644 | 3.873 | 4.039 | 1.424 | 1.481 | 1.790 | 2.667 | 2.417 | 2.635 | 1.462 | 0.031 |  |
| twins | open | reverse | 1.521 | 1.511 | 1.639 | 3.739 | 3.640 | 1.394 | 1.473 | 1.719 | 2.586 | 2.354 | 2.551 | 1.462 | 0.126 |  |
| twins | reserved | forward | 1.566 | 1.537 | 1.663 | 3.767 | 3.665 | 1.515 | 1.327 | 1.706 | 2.583 | 2.338 | 2.575 | 1.420 | 0.092 |  |
| twins | reserved | reverse | 1.345 | 1.393 | 1.628 | 3.720 | 3.654 | 1.359 | 1.432 | 1.814 | 2.684 | 2.369 | 2.616 | 1.411 | 0.021 |  |
| mist | open | forward | 1.832 | 1.799 | 1.960 | 3.489 | 3.573 | 1.775 | 1.960 | 2.075 | 3.593 | 2.815 | 3.155 | 1.843 | 0.118 |  |
| mist | open | reverse | 1.815 | 1.907 | 1.978 | 3.580 | 3.539 | 1.881 | 1.974 | 2.147 | 3.531 | 2.996 | 3.328 | 2.065 | 0.091 |  |
| mist | reserved | forward | 1.870 | 1.809 | 1.958 | 3.643 | 3.619 | 1.896 | 1.847 | 2.003 | 3.462 | 2.755 | 3.299 | 1.837 | 0.026 |  |
| mist | reserved | reverse | 1.744 | 1.763 | 1.872 | 3.447 | 3.477 | 1.715 | 1.983 | 2.139 | 3.534 | 2.764 | 3.170 | 1.928 | 0.055 |  |
| shower | open | forward | 2.725 | 4.334 | 3.419 | 3.506 | 3.428 | 2.816 | 2.780 | 3.537 | 3.362 | 5.340 | 4.360 | 2.766 | 0.090 |  |
| shower | open | reverse | 2.881 | 4.263 | 3.259 | 3.356 | 3.507 | 2.760 | 3.036 | 3.644 | 3.407 | 5.527 | 4.384 | 2.902 | 0.134 |  |
| shower | reserved | forward | 2.745 | 4.152 | 3.258 | 3.227 | 3.247 | 2.746 | 2.829 | 3.579 | 3.496 | 5.550 | 4.358 | 2.836 | 0.007 |  |
| shower | reserved | reverse | 2.735 | 4.072 | 3.270 | 3.246 | 3.182 | 2.775 | 2.735 | 3.491 | 3.461 | 5.221 | 4.551 | 3.074 | 0.339 |  |
| triplets | open | forward | 1.998 | 1.723 | 1.765 | 4.154 | 4.006 | 2.126 | 2.084 | 1.865 | 2.748 | 2.631 | 3.217 | 2.017 | 0.127 |  |
| triplets | open | reverse | 2.050 | 1.942 | 1.993 | 4.491 | 3.879 | 2.164 | 1.903 | 1.716 | 2.647 | 2.454 | 3.055 | 1.854 | 0.113 |  |
| triplets | reserved | forward | 1.995 | 1.656 | 1.636 | 3.693 | 3.750 | 1.935 | 1.955 | 1.698 | 2.631 | 2.420 | 2.973 | 1.937 | 0.060 |  |
| triplets | reserved | reverse | 1.948 | 1.654 | 1.597 | 3.769 | 3.667 | 1.902 | 1.892 | 1.765 | 2.749 | 2.491 | 3.200 | 2.010 | 0.117 |  |

### i64 on Chromium 159.0.8154.58

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | C | C resume | C sparse | C pairs | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 1.750 | 1.800 | 2.500 | 2.100 | 2.050 | 1.700 | 1.700 | 2.350 | 1.950 | 2.050 | 2.050 | 1.750 | 0.050 |  |
| valid | open | reverse | 1.850 | 1.800 | 2.500 | 2.300 | 2.150 | 1.800 | 1.700 | 2.550 | 2.000 | 2.000 | 2.050 | 1.650 | 0.050 |  |
| valid | reserved | forward | 1.700 | 1.700 | 2.400 | 2.100 | 2.100 | 1.700 | 1.600 | 2.400 | 1.850 | 1.950 | 2.000 | 1.700 | 0.100 |  |
| valid | reserved | reverse | 1.700 | 1.700 | 2.400 | 2.150 | 1.900 | 1.600 | 1.800 | 2.500 | 1.950 | 2.000 | 2.000 | 1.700 | 0.100 |  |
| edges | open | forward | 2.250 | 2.300 | 2.600 | 2.600 | 2.600 | 2.200 | 1.950 | 2.650 | 2.300 | 2.400 | 2.400 | 2.000 | 0.050 |  |
| edges | open | reverse | 2.100 | 2.150 | 2.650 | 2.700 | 2.450 | 2.000 | 1.950 | 2.800 | 2.550 | 2.600 | 2.500 | 2.050 | 0.100 |  |
| edges | reserved | forward | 1.950 | 2.050 | 2.550 | 2.500 | 2.500 | 2.000 | 2.150 | 2.650 | 2.400 | 2.400 | 2.400 | 2.050 | 0.100 |  |
| edges | reserved | reverse | 2.000 | 2.150 | 2.500 | 2.550 | 2.400 | 2.050 | 2.100 | 2.800 | 2.350 | 2.350 | 2.400 | 2.050 | 0.050 |  |
| scattered | open | forward | 2.600 | 2.600 | 5.800 | 3.100 | 3.100 | 2.650 | 2.800 | 5.900 | 3.200 | 3.250 | 3.250 | 2.700 | 0.100 |  |
| scattered | open | reverse | 2.600 | 2.650 | 5.800 | 3.200 | 3.150 | 2.650 | 2.800 | 5.950 | 3.100 | 3.200 | 3.200 | 2.900 | 0.100 |  |
| scattered | reserved | forward | 2.700 | 2.650 | 6.250 | 3.200 | 3.200 | 2.650 | 2.700 | 6.300 | 3.350 | 3.250 | 3.200 | 2.800 | 0.100 |  |
| scattered | reserved | reverse | 2.700 | 2.600 | 5.800 | 3.100 | 3.150 | 2.650 | 2.800 | 6.000 | 3.200 | 3.250 | 3.200 | 2.700 | 0.100 |  |
| burst | open | forward | 1.650 | 1.700 | 2.400 | 2.050 | 2.000 | 1.600 | 1.800 | 2.600 | 2.150 | 2.150 | 2.150 | 1.850 | 0.050 |  |
| burst | open | reverse | 1.700 | 1.750 | 2.400 | 2.100 | 2.000 | 1.700 | 1.700 | 2.500 | 2.000 | 2.000 | 2.050 | 1.650 | 0.050 |  |
| burst | reserved | forward | 1.650 | 1.600 | 2.500 | 2.100 | 2.100 | 1.700 | 1.600 | 2.450 | 2.000 | 1.950 | 2.050 | 1.700 | 0.100 |  |
| burst | reserved | reverse | 1.850 | 1.700 | 2.500 | 2.100 | 2.050 | 1.850 | 2.000 | 2.950 | 2.400 | 2.350 | 2.400 | 2.000 | 0.000 |  |
| invalid | open | forward | 1.400 | 1.250 | 1.550 | 1.400 | 1.300 | 1.350 | 1.400 | 1.700 | 1.400 | 1.350 | 1.550 | 1.350 | 0.050 |  |
| invalid | open | reverse | 1.300 | 1.300 | 1.650 | 1.450 | 1.450 | 1.400 | 1.100 | 1.550 | 1.200 | 1.150 | 1.150 | 1.100 | 0.100 |  |
| invalid | reserved | forward | 1.200 | 1.300 | 1.600 | 1.250 | 1.350 | 1.300 | 1.100 | 1.600 | 1.050 | 1.100 | 1.100 | 1.100 | 0.100 |  |
| invalid | reserved | reverse | 1.350 | 1.450 | 1.700 | 1.500 | 1.400 | 1.450 | 1.500 | 1.750 | 1.600 | 1.550 | 1.550 | 1.550 | 0.100 |  |
| pulse | open | forward | 1.850 | 1.900 | 2.700 | 2.350 | 2.250 | 1.900 | 1.850 | 2.500 | 2.100 | 2.050 | 2.050 | 1.700 | 0.150 |  |
| pulse | open | reverse | 1.750 | 1.800 | 2.400 | 2.150 | 1.950 | 1.700 | 1.750 | 2.600 | 1.950 | 2.000 | 2.000 | 1.700 | 0.050 |  |
| pulse | reserved | forward | 1.750 | 1.950 | 2.800 | 2.400 | 2.000 | 1.750 | 1.700 | 2.400 | 2.000 | 2.050 | 1.950 | 1.650 | 0.050 |  |
| pulse | reserved | reverse | 1.800 | 1.800 | 2.450 | 2.200 | 2.050 | 1.750 | 1.900 | 2.750 | 2.000 | 2.400 | 2.350 | 1.900 | 0.050 |  |
| sparse | open | forward | 2.750 | 2.850 | 3.350 | 3.600 | 3.450 | 2.800 | 2.500 | 3.250 | 3.150 | 3.100 | 3.050 | 2.550 | 0.050 |  |
| sparse | open | reverse | 2.800 | 2.700 | 3.300 | 3.250 | 3.150 | 2.750 | 2.700 | 3.350 | 3.450 | 3.400 | 3.400 | 2.750 | 0.050 |  |
| sparse | reserved | forward | 2.600 | 2.500 | 3.200 | 3.200 | 3.200 | 2.650 | 2.650 | 3.400 | 3.250 | 3.300 | 3.200 | 2.500 | 0.150 |  |
| sparse | reserved | reverse | 2.700 | 2.600 | 3.200 | 3.250 | 3.200 | 2.650 | 2.800 | 3.500 | 3.400 | 3.300 | 3.350 | 2.800 | 0.050 |  |
| above | open | forward | 1.200 | 1.200 | 1.450 | 1.150 | 1.200 | 1.150 | 1.350 | 1.700 | 1.500 | 1.450 | 1.450 | 1.450 | 0.100 |  |
| above | open | reverse | 1.450 | 1.550 | 1.800 | 1.550 | 1.550 | 1.650 | 1.200 | 1.550 | 1.200 | 1.200 | 1.250 | 1.200 | 0.200 |  |
| above | reserved | forward | 1.400 | 1.300 | 1.500 | 1.300 | 1.350 | 1.400 | 1.300 | 1.600 | 1.200 | 1.200 | 1.200 | 1.250 | 0.050 |  |
| above | reserved | reverse | 1.450 | 1.400 | 1.650 | 1.450 | 1.500 | 1.450 | 1.500 | 1.800 | 1.500 | 1.550 | 1.550 | 1.400 | 0.100 |  |
| intervals | open | forward | 1.850 | 2.050 | 2.200 | 2.200 | 2.250 | 1.900 | 1.800 | 2.400 | 2.000 | 2.050 | 2.100 | 1.850 | 0.050 |  |
| intervals | open | reverse | 2.050 | 2.100 | 2.300 | 2.350 | 2.300 | 2.000 | 1.850 | 2.500 | 2.250 | 2.200 | 2.100 | 1.900 | 0.050 |  |
| intervals | reserved | forward | 1.850 | 1.850 | 2.250 | 2.200 | 2.100 | 1.850 | 1.900 | 2.450 | 2.200 | 2.200 | 2.100 | 1.900 | 0.000 |  |
| intervals | reserved | reverse | 1.900 | 1.900 | 2.350 | 2.100 | 2.100 | 1.950 | 2.250 | 2.700 | 2.250 | 2.350 | 2.250 | 2.200 | 0.050 |  |
| short | open | forward | 2.150 | 2.250 | 2.500 | 2.700 | 2.550 | 2.100 | 2.000 | 2.400 | 2.400 | 2.400 | 2.400 | 2.000 | 0.050 |  |
| short | open | reverse | 2.000 | 2.100 | 2.350 | 2.400 | 2.500 | 2.000 | 2.100 | 2.550 | 2.700 | 2.550 | 2.450 | 2.150 | 0.050 |  |
| short | reserved | forward | 2.000 | 2.200 | 2.300 | 2.500 | 2.450 | 2.050 | 2.250 | 2.600 | 2.650 | 2.800 | 2.700 | 2.300 | 0.050 |  |
| short | reserved | reverse | 2.150 | 2.200 | 2.400 | 2.600 | 2.600 | 2.050 | 2.200 | 2.550 | 2.600 | 2.650 | 2.650 | 2.200 | 0.100 |  |
| irregular | open | forward | 3.500 | 3.450 | 3.400 | 3.750 | 3.750 | 3.350 | 3.100 | 3.300 | 3.350 | 3.400 | 3.450 | 3.050 | 0.150 |  |
| irregular | open | reverse | 3.150 | 3.150 | 3.050 | 3.300 | 3.250 | 3.200 | 3.250 | 3.250 | 3.450 | 3.450 | 3.550 | 3.300 | 0.050 |  |
| irregular | reserved | forward | 2.950 | 3.000 | 3.100 | 3.300 | 3.300 | 3.000 | 3.100 | 3.150 | 3.300 | 3.550 | 3.250 | 3.000 | 0.100 |  |
| irregular | reserved | reverse | 3.450 | 3.450 | 3.450 | 3.800 | 3.800 | 3.450 | 3.050 | 3.350 | 3.400 | 3.450 | 3.400 | 3.100 | 0.050 |  |
| islands | open | forward | 1.700 | 1.950 | 2.500 | 2.250 | 2.200 | 1.800 | 1.800 | 2.500 | 2.150 | 2.150 | 2.100 | 1.700 | 0.100 |  |
| islands | open | reverse | 1.750 | 1.900 | 2.450 | 2.150 | 2.100 | 1.850 | 1.700 | 2.500 | 2.100 | 2.200 | 2.150 | 1.700 | 0.100 |  |
| islands | reserved | forward | 1.700 | 1.700 | 2.400 | 2.150 | 2.100 | 1.750 | 1.850 | 2.500 | 2.050 | 2.000 | 2.100 | 1.700 | 0.150 |  |
| islands | reserved | reverse | 1.700 | 1.750 | 2.500 | 2.150 | 2.000 | 1.800 | 2.000 | 2.650 | 2.350 | 2.300 | 2.200 | 2.100 | 0.100 |  |
| switch | open | forward | 2.000 | 2.200 | 2.600 | 2.400 | 2.350 | 2.000 | 1.950 | 2.500 | 2.200 | 2.300 | 2.150 | 2.000 | 0.050 |  |
| switch | open | reverse | 2.000 | 2.150 | 2.350 | 2.200 | 2.250 | 1.950 | 1.900 | 2.550 | 2.150 | 2.250 | 2.150 | 1.900 | 0.050 |  |
| switch | reserved | forward | 1.750 | 2.000 | 2.300 | 2.150 | 2.100 | 1.850 | 1.900 | 2.500 | 2.300 | 2.200 | 2.150 | 1.900 | 0.100 |  |
| switch | reserved | reverse | 1.950 | 2.200 | 2.650 | 2.300 | 2.250 | 2.300 | 2.250 | 2.750 | 2.450 | 2.500 | 2.350 | 2.200 | 0.350 |  |
| bands | open | forward | 2.150 | 2.250 | 3.400 | 2.500 | 2.550 | 2.100 | 2.000 | 3.450 | 2.500 | 2.500 | 2.450 | 2.000 | 0.050 |  |
| bands | open | reverse | 2.000 | 2.050 | 3.100 | 2.450 | 2.350 | 1.950 | 1.900 | 3.050 | 2.400 | 2.500 | 2.500 | 2.000 | 0.100 |  |
| bands | reserved | forward | 2.300 | 2.250 | 3.200 | 2.550 | 2.400 | 2.050 | 2.000 | 3.100 | 2.400 | 2.300 | 2.300 | 2.000 | 0.250 |  |
| bands | reserved | reverse | 1.950 | 2.100 | 3.150 | 2.450 | 2.450 | 1.900 | 2.150 | 3.300 | 2.700 | 2.700 | 2.700 | 2.200 | 0.050 |  |
| drift | open | forward | 2.400 | 2.400 | 4.250 | 2.900 | 2.750 | 2.350 | 2.600 | 4.400 | 3.100 | 3.050 | 3.100 | 2.700 | 0.100 |  |
| drift | open | reverse | 2.500 | 2.400 | 4.400 | 2.950 | 2.950 | 2.600 | 2.550 | 4.500 | 3.100 | 3.300 | 3.100 | 2.600 | 0.100 |  |
| drift | reserved | forward | 2.300 | 2.400 | 4.200 | 2.850 | 2.800 | 2.400 | 2.350 | 4.100 | 2.850 | 2.800 | 2.900 | 2.300 | 0.100 |  |
| drift | reserved | reverse | 2.300 | 2.350 | 4.100 | 2.800 | 2.800 | 2.400 | 2.450 | 4.050 | 3.000 | 2.950 | 3.050 | 2.500 | 0.100 |  |
| mixedHigh | open | forward | 1.300 | 1.550 | 1.750 | 3.250 | 1.500 | 1.350 | 1.350 | 1.700 | 1.900 | 2.050 | 2.350 | 1.400 | 0.050 |  |
| mixedHigh | open | reverse | 1.400 | 1.500 | 1.600 | 3.150 | 1.450 | 1.500 | 1.300 | 1.700 | 2.050 | 2.150 | 2.500 | 1.250 | 0.100 |  |
| mixedHigh | reserved | forward | 1.300 | 1.550 | 1.700 | 3.200 | 1.700 | 1.500 | 1.400 | 1.600 | 1.950 | 2.000 | 2.350 | 1.350 | 0.200 |  |
| mixedHigh | reserved | reverse | 1.300 | 1.200 | 1.600 | 3.100 | 1.400 | 1.250 | 1.350 | 1.700 | 1.900 | 2.100 | 2.400 | 1.300 | 0.050 |  |
| rotate | open | forward | 1.300 | 1.450 | 1.550 | 3.150 | 1.350 | 1.400 | 1.500 | 1.800 | 2.100 | 2.150 | 2.700 | 1.650 | 0.150 |  |
| rotate | open | reverse | 1.450 | 1.400 | 1.500 | 3.100 | 1.500 | 1.450 | 1.250 | 1.600 | 1.900 | 2.100 | 2.350 | 1.250 | 0.000 |  |
| rotate | reserved | forward | 1.450 | 1.400 | 1.650 | 3.200 | 1.550 | 1.350 | 1.300 | 1.700 | 1.950 | 2.100 | 2.300 | 1.300 | 0.100 |  |
| rotate | reserved | reverse | 1.400 | 1.400 | 1.550 | 3.100 | 1.450 | 1.300 | 1.350 | 1.650 | 1.950 | 2.000 | 2.350 | 1.350 | 0.100 |  |
| gaps | open | forward | 1.250 | 1.250 | 1.650 | 3.900 | 3.500 | 1.350 | 1.500 | 1.600 | 2.000 | 2.050 | 2.400 | 1.400 | 0.100 |  |
| gaps | open | reverse | 1.400 | 1.500 | 1.600 | 3.850 | 3.750 | 1.450 | 1.150 | 1.650 | 2.000 | 2.050 | 2.350 | 1.300 | 0.150 |  |
| gaps | reserved | forward | 1.200 | 1.350 | 1.500 | 3.850 | 3.600 | 1.250 | 1.450 | 1.950 | 2.250 | 2.250 | 2.800 | 1.450 | 0.050 |  |
| gaps | reserved | reverse | 1.300 | 1.250 | 1.500 | 3.700 | 3.400 | 1.300 | 1.600 | 1.750 | 2.100 | 2.200 | 2.550 | 1.500 | 0.100 |  |
| couple | open | forward | 1.200 | 1.200 | 1.600 | 3.850 | 3.500 | 1.250 | 1.500 | 1.750 | 2.000 | 2.200 | 2.450 | 1.500 | 0.050 |  |
| couple | open | reverse | 1.500 | 1.450 | 1.650 | 3.800 | 3.650 | 1.500 | 1.250 | 1.650 | 1.950 | 2.200 | 2.550 | 1.300 | 0.050 |  |
| couple | reserved | forward | 1.300 | 1.300 | 1.550 | 3.800 | 3.600 | 1.400 | 1.450 | 1.750 | 2.000 | 2.150 | 2.400 | 1.300 | 0.150 |  |
| couple | reserved | reverse | 1.400 | 1.350 | 1.500 | 3.800 | 3.400 | 1.400 | 1.500 | 1.750 | 2.000 | 2.200 | 2.550 | 1.600 | 0.100 |  |
| dense | open | forward | 1.800 | 1.350 | 1.650 | 4.200 | 4.250 | 1.800 | 1.850 | 1.650 | 2.300 | 2.300 | 3.150 | 1.850 | 0.000 |  |
| dense | open | reverse | 1.800 | 1.400 | 1.600 | 3.650 | 3.650 | 1.700 | 1.550 | 1.650 | 2.500 | 2.550 | 2.900 | 1.550 | 0.100 |  |
| dense | reserved | forward | 1.600 | 1.400 | 1.550 | 3.700 | 3.600 | 1.600 | 1.800 | 1.750 | 2.550 | 2.800 | 3.200 | 1.800 | 0.000 |  |
| dense | reserved | reverse | 1.750 | 1.350 | 1.500 | 3.550 | 3.500 | 1.650 | 1.900 | 1.700 | 2.400 | 2.700 | 3.250 | 1.800 | 0.100 |  |
| steps | open | forward | 1.500 | 1.250 | 1.650 | 3.900 | 3.500 | 1.350 | 1.400 | 1.750 | 2.000 | 2.200 | 2.400 | 1.500 | 0.150 |  |
| steps | open | reverse | 1.400 | 1.400 | 1.600 | 3.700 | 3.450 | 1.400 | 1.300 | 1.700 | 2.000 | 2.250 | 2.450 | 1.350 | 0.050 |  |
| steps | reserved | forward | 1.450 | 1.400 | 1.650 | 3.950 | 3.700 | 1.500 | 1.450 | 1.900 | 2.350 | 2.450 | 2.850 | 1.600 | 0.150 |  |
| steps | reserved | reverse | 1.300 | 1.350 | 1.600 | 3.750 | 3.450 | 1.300 | 1.550 | 1.850 | 2.100 | 2.300 | 2.500 | 1.600 | 0.050 |  |
| patches | open | forward | 1.300 | 1.250 | 1.600 | 3.850 | 3.400 | 1.300 | 1.600 | 1.750 | 2.150 | 2.150 | 2.700 | 1.600 | 0.000 |  |
| patches | open | reverse | 1.400 | 1.300 | 1.600 | 3.750 | 3.400 | 1.400 | 1.200 | 1.600 | 1.950 | 2.050 | 2.500 | 1.250 | 0.050 |  |
| patches | reserved | forward | 1.500 | 1.350 | 1.700 | 3.900 | 3.400 | 1.500 | 1.400 | 1.700 | 1.950 | 2.100 | 2.400 | 1.450 | 0.050 |  |
| patches | reserved | reverse | 1.300 | 1.400 | 1.500 | 3.750 | 3.250 | 1.450 | 1.500 | 1.800 | 2.100 | 2.100 | 2.550 | 1.500 | 0.150 |  |
| salt | open | forward | 1.500 | 1.600 | 1.750 | 3.900 | 3.650 | 1.500 | 1.550 | 1.850 | 3.350 | 2.400 | 2.800 | 1.700 | 0.150 |  |
| salt | open | reverse | 1.450 | 1.500 | 1.700 | 3.600 | 3.650 | 1.550 | 1.450 | 1.750 | 3.200 | 2.300 | 2.650 | 1.500 | 0.100 |  |
| salt | reserved | forward | 1.700 | 1.650 | 1.850 | 3.800 | 3.700 | 1.600 | 1.650 | 2.000 | 3.500 | 2.550 | 2.950 | 1.700 | 0.100 |  |
| salt | reserved | reverse | 1.600 | 1.600 | 1.750 | 3.650 | 3.650 | 1.800 | 1.600 | 1.800 | 3.150 | 2.400 | 2.750 | 1.600 | 0.200 |  |
| spray | open | forward | 2.150 | 2.700 | 2.400 | 3.600 | 3.650 | 2.250 | 2.400 | 2.750 | 3.950 | 3.850 | 4.950 | 2.500 | 0.100 |  |
| spray | open | reverse | 2.350 | 2.600 | 2.500 | 3.450 | 3.400 | 2.200 | 2.150 | 2.450 | 3.450 | 3.500 | 4.400 | 2.050 | 0.150 |  |
| spray | reserved | forward | 2.500 | 2.900 | 2.600 | 3.850 | 3.650 | 2.350 | 2.150 | 2.550 | 3.650 | 3.900 | 4.700 | 2.350 | 0.200 |  |
| spray | reserved | reverse | 2.200 | 2.650 | 2.400 | 3.500 | 3.550 | 2.150 | 2.150 | 2.650 | 3.500 | 3.600 | 4.300 | 2.200 | 0.050 |  |
| rare | open | forward | 1.350 | 1.300 | 1.650 | 4.250 | 3.850 | 1.400 | 1.500 | 1.900 | 2.450 | 2.300 | 2.700 | 1.700 | 0.200 |  |
| rare | open | reverse | 1.400 | 1.500 | 1.600 | 3.700 | 3.650 | 1.450 | 1.200 | 1.600 | 2.100 | 2.050 | 2.350 | 1.200 | 0.050 |  |
| rare | reserved | forward | 1.400 | 1.500 | 1.600 | 3.850 | 3.600 | 1.350 | 1.500 | 1.900 | 2.300 | 2.100 | 2.650 | 1.500 | 0.050 |  |
| rare | reserved | reverse | 1.500 | 1.450 | 1.650 | 3.750 | 3.600 | 1.400 | 1.400 | 1.650 | 2.100 | 2.150 | 2.450 | 1.400 | 0.100 |  |
| twins | open | forward | 1.450 | 1.550 | 1.650 | 4.000 | 4.000 | 1.500 | 1.600 | 1.900 | 2.550 | 2.550 | 2.650 | 1.600 | 0.050 |  |
| twins | open | reverse | 1.500 | 1.550 | 1.700 | 4.050 | 3.900 | 1.600 | 1.500 | 1.900 | 2.600 | 2.500 | 2.650 | 1.550 | 0.100 |  |
| twins | reserved | forward | 1.450 | 1.500 | 1.750 | 3.900 | 3.800 | 1.650 | 1.500 | 1.750 | 2.400 | 2.300 | 2.650 | 1.600 | 0.200 |  |
| twins | reserved | reverse | 1.500 | 1.600 | 1.700 | 3.750 | 3.650 | 1.500 | 1.550 | 2.000 | 2.700 | 2.750 | 2.800 | 1.700 | 0.150 |  |
| mist | open | forward | 1.950 | 2.000 | 2.050 | 3.900 | 3.950 | 1.900 | 1.950 | 2.250 | 3.700 | 2.900 | 3.500 | 1.950 | 0.050 |  |
| mist | open | reverse | 2.100 | 2.050 | 2.200 | 4.300 | 4.250 | 2.000 | 1.850 | 2.000 | 3.500 | 2.800 | 3.250 | 1.850 | 0.100 |  |
| mist | reserved | forward | 1.900 | 1.850 | 2.050 | 3.500 | 3.550 | 1.900 | 1.900 | 2.100 | 3.450 | 2.700 | 3.150 | 1.850 | 0.050 |  |
| mist | reserved | reverse | 1.950 | 1.950 | 2.100 | 3.600 | 3.600 | 1.950 | 1.950 | 2.100 | 3.700 | 2.800 | 3.250 | 1.900 | 0.050 |  |
| shower | open | forward | 3.250 | 5.050 | 3.900 | 4.000 | 4.050 | 3.250 | 2.750 | 3.450 | 3.400 | 5.100 | 4.350 | 2.700 | 0.050 |  |
| shower | open | reverse | 2.700 | 4.150 | 3.200 | 3.300 | 3.300 | 2.800 | 2.750 | 3.400 | 3.400 | 5.100 | 4.300 | 2.750 | 0.100 |  |
| shower | reserved | forward | 2.750 | 4.200 | 3.250 | 3.300 | 3.300 | 2.850 | 2.800 | 3.400 | 3.400 | 5.150 | 4.450 | 2.750 | 0.100 |  |
| shower | reserved | reverse | 2.700 | 4.100 | 3.300 | 3.200 | 3.300 | 2.700 | 3.000 | 3.600 | 3.550 | 5.500 | 4.450 | 2.850 | 0.150 |  |
| triplets | open | forward | 2.050 | 1.750 | 1.750 | 4.350 | 4.200 | 2.150 | 1.950 | 1.800 | 2.650 | 2.500 | 3.100 | 2.150 | 0.200 |  |
| triplets | open | reverse | 2.100 | 1.850 | 1.650 | 3.950 | 3.650 | 2.100 | 2.050 | 1.850 | 2.550 | 2.400 | 3.150 | 1.950 | 0.100 |  |
| triplets | reserved | forward | 2.100 | 1.800 | 1.750 | 3.700 | 3.650 | 2.050 | 2.300 | 2.000 | 3.100 | 3.000 | 3.650 | 2.350 | 0.050 |  |
| triplets | reserved | reverse | 1.900 | 1.650 | 1.600 | 3.650 | 3.700 | 1.950 | 2.000 | 1.800 | 2.450 | 2.500 | 3.100 | 2.000 | 0.050 |  |

### i64 on Firefox 162.0

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | C | C resume | C sparse | C pairs | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 3.000 | 2.000 | 6.000 | 3.500 | 3.000 | 2.000 | 5.000 | 5.000 | 2.500 | 3.500 | 3.500 | 3.500 | 1.500 |  |
| valid | open | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 | yes |
| valid | reserved | forward | 2.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| valid | reserved | reverse | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| edges | open | forward | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| edges | open | reverse | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 2.000 | 2.500 | 3.000 | 2.000 | 1.000 |  |
| edges | reserved | forward | 2.000 | 2.000 | 3.500 | 2.500 | 2.000 | 2.000 | 1.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| edges | reserved | reverse | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 3.000 | 2.500 | 0.500 |  |
| scattered | open | forward | 2.500 | 2.500 | 7.000 | 3.500 | 3.000 | 2.500 | 2.000 | 7.000 | 4.000 | 4.000 | 3.500 | 3.000 | 1.000 |  |
| scattered | open | reverse | 3.000 | 2.000 | 7.000 | 3.000 | 4.000 | 3.000 | 3.000 | 6.500 | 4.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| scattered | reserved | forward | 3.000 | 3.000 | 7.000 | 3.500 | 4.000 | 2.500 | 2.500 | 7.500 | 4.000 | 4.000 | 3.000 | 3.000 | 0.500 |  |
| scattered | reserved | reverse | 2.000 | 3.000 | 7.000 | 3.000 | 3.500 | 2.000 | 3.000 | 7.000 | 4.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| burst | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.500 | 2.000 | 0.000 |  |
| burst | open | reverse | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 0.500 |  |
| burst | reserved | forward | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 | yes |
| burst | reserved | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 1.500 | 2.000 | 1.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 | yes |
| invalid | open | forward | 1.000 | 1.000 | 2.000 | 1.000 | 1.500 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | yes |
| invalid | open | reverse | 1.000 | 1.000 | 2.000 | 1.500 | 1.000 | 1.500 | 1.000 | 2.000 | 1.000 | 1.500 | 1.000 | 1.000 | 0.500 | yes |
| invalid | reserved | forward | 1.000 | 1.500 | 2.000 | 2.000 | 1.500 | 1.500 | 1.000 | 2.000 | 1.000 | 1.500 | 1.000 | 1.000 | 0.500 |  |
| invalid | reserved | reverse | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 | 0.000 | yes |
| pulse | open | forward | 1.500 | 2.000 | 3.500 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| pulse | open | reverse | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| pulse | reserved | forward | 2.000 | 2.000 | 3.500 | 2.000 | 1.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| pulse | reserved | reverse | 2.000 | 2.000 | 4.000 | 2.000 | 1.500 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| sparse | open | forward | 3.000 | 2.500 | 4.000 | 3.500 | 3.000 | 2.500 | 2.500 | 4.000 | 4.000 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| sparse | open | reverse | 2.000 | 3.000 | 3.500 | 3.500 | 4.000 | 2.000 | 2.000 | 5.000 | 4.000 | 4.000 | 3.500 | 3.000 | 1.000 |  |
| sparse | reserved | forward | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 5.000 | 3.500 | 4.000 | 3.500 | 2.500 | 0.500 |  |
| sparse | reserved | reverse | 2.000 | 2.000 | 4.000 | 3.500 | 4.000 | 3.000 | 2.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 1.000 |  |
| above | open | forward | 1.000 | 1.000 | 2.000 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 | 1.500 | 1.000 | 1.000 | 0.000 | yes |
| above | open | reverse | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 0.500 |  |
| above | reserved | forward | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | yes |
| above | reserved | reverse | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | yes |
| intervals | open | forward | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 1.500 | 6.000 | 2.000 | 2.000 | 2.500 | 2.000 | 0.500 |  |
| intervals | open | reverse | 1.500 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 6.500 | 2.000 | 2.000 | 3.000 | 1.500 | 0.500 |  |
| intervals | reserved | forward | 1.000 | 2.000 | 3.000 | 2.000 | 2.500 | 2.000 | 2.000 | 6.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| intervals | reserved | reverse | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 1.500 | 2.000 | 6.000 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| short | open | forward | 2.500 | 2.000 | 3.500 | 2.000 | 2.500 | 2.500 | 2.000 | 8.500 | 2.500 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| short | open | reverse | 3.000 | 2.000 | 3.000 | 3.000 | 2.500 | 2.500 | 2.000 | 10.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| short | reserved | forward | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 8.000 | 2.500 | 2.000 | 2.500 | 2.000 | 0.000 |  |
| short | reserved | reverse | 2.500 | 2.000 | 3.500 | 2.000 | 2.500 | 2.000 | 2.000 | 9.500 | 2.500 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| irregular | open | forward | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 6.000 | 4.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| irregular | open | reverse | 2.500 | 3.000 | 3.500 | 3.500 | 4.000 | 3.000 | 3.000 | 6.000 | 4.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| irregular | reserved | forward | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 5.500 | 3.500 | 3.500 | 4.000 | 3.000 | 0.500 |  |
| irregular | reserved | reverse | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 6.000 | 4.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| islands | open | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| islands | open | reverse | 2.000 | 1.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| islands | reserved | forward | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| islands | reserved | reverse | 2.000 | 2.000 | 3.500 | 2.500 | 2.000 | 1.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| switch | open | forward | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 6.000 | 2.000 | 2.500 | 3.000 | 2.000 | 0.000 |  |
| switch | open | reverse | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 6.500 | 2.000 | 3.000 | 2.500 | 2.000 | 0.000 |  |
| switch | reserved | forward | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 6.000 | 2.500 | 3.000 | 2.500 | 2.000 | 0.000 |  |
| switch | reserved | reverse | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 6.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| bands | open | forward | 2.500 | 2.500 | 4.500 | 3.000 | 2.000 | 2.000 | 2.000 | 4.500 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| bands | open | reverse | 2.000 | 2.000 | 3.500 | 3.000 | 3.000 | 2.000 | 2.000 | 4.500 | 3.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| bands | reserved | forward | 2.000 | 2.000 | 4.000 | 2.500 | 2.000 | 2.000 | 2.000 | 4.000 | 2.500 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| bands | reserved | reverse | 1.500 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.500 | 2.500 | 2.500 | 0.500 |  |
| drift | open | forward | 3.000 | 2.500 | 5.500 | 3.500 | 3.500 | 3.000 | 2.500 | 5.000 | 3.000 | 4.000 | 3.000 | 3.000 | 0.500 |  |
| drift | open | reverse | 2.500 | 3.000 | 6.000 | 3.000 | 3.500 | 2.500 | 3.000 | 5.500 | 3.500 | 3.500 | 4.000 | 3.500 | 0.500 |  |
| drift | reserved | forward | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 2.000 | 2.000 | 5.000 | 3.500 | 3.000 | 3.000 | 3.000 | 1.000 |  |
| drift | reserved | reverse | 2.000 | 2.500 | 5.000 | 3.500 | 3.000 | 2.000 | 2.500 | 5.000 | 3.000 | 2.500 | 3.000 | 2.000 | 0.500 |  |
| mixedHigh | open | forward | 1.500 | 1.500 | 2.000 | 4.000 | 1.000 | 2.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.500 | 1.500 | 0.500 |  |
| mixedHigh | open | reverse | 1.000 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.500 | 2.000 | 2.500 | 2.000 | 3.000 | 2.000 | 0.500 | yes |
| mixedHigh | reserved | forward | 1.500 | 2.000 | 1.500 | 4.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 0.000 | yes |
| mixedHigh | reserved | reverse | 1.500 | 1.000 | 2.000 | 3.000 | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 0.500 | yes |
| rotate | open | forward | 2.000 | 1.500 | 2.000 | 3.500 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 0.500 |  |
| rotate | open | reverse | 1.500 | 1.500 | 2.000 | 3.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| rotate | reserved | forward | 1.000 | 2.000 | 2.000 | 2.500 | 1.000 | 1.500 | 1.500 | 2.500 | 2.000 | 2.000 | 2.500 | 1.500 | 0.500 | yes |
| rotate | reserved | reverse | 1.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.500 | 3.000 | 1.000 | 0.500 | yes |
| gaps | open | forward | 2.000 | 2.000 | 2.000 | 4.000 | 4.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| gaps | open | reverse | 1.500 | 1.500 | 2.000 | 5.000 | 4.500 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 1.500 | 0.500 |  |
| gaps | reserved | forward | 1.000 | 1.000 | 2.000 | 4.500 | 4.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 1.000 | yes |
| gaps | reserved | reverse | 1.000 | 1.000 | 1.500 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 | 0.000 |  |
| couple | open | forward | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.500 | 2.000 | 0.000 | yes |
| couple | open | reverse | 2.000 | 1.000 | 2.000 | 5.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 1.500 | 0.500 | yes |
| couple | reserved | forward | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.500 | 1.000 |  |
| couple | reserved | reverse | 2.000 | 1.500 | 2.000 | 5.000 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| dense | open | forward | 2.000 | 2.000 | 2.000 | 4.500 | 4.500 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.500 | 2.000 | 0.000 |  |
| dense | open | reverse | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 0.500 | yes |
| dense | reserved | forward | 2.000 | 1.500 | 2.500 | 4.000 | 3.500 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 0.500 | yes |
| dense | reserved | reverse | 2.000 | 1.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 | 0.000 |  |
| steps | open | forward | 1.500 | 1.000 | 2.000 | 5.000 | 4.500 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 0.500 |  |
| steps | open | reverse | 2.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 2.000 | 0.500 |  |
| steps | reserved | forward | 1.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.500 | 1.500 | 2.500 | 2.000 | 2.000 | 2.500 | 1.000 | 0.500 |  |
| steps | reserved | reverse | 2.000 | 1.500 | 2.000 | 4.500 | 4.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| patches | open | forward | 2.000 | 1.000 | 2.000 | 5.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 2.000 | 0.000 |  |
| patches | open | reverse | 1.500 | 1.500 | 2.500 | 4.500 | 4.000 | 1.000 | 1.500 | 2.500 | 3.000 | 3.000 | 2.500 | 1.500 | 0.500 |  |
| patches | reserved | forward | 1.000 | 1.000 | 2.000 | 5.000 | 4.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 | 1.000 |  |
| patches | reserved | reverse | 1.500 | 1.500 | 2.000 | 4.500 | 4.000 | 1.000 | 1.000 | 2.000 | 2.500 | 2.000 | 2.500 | 1.500 | 0.500 |  |
| salt | open | forward | 2.000 | 2.000 | 2.000 | 4.500 | 4.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.500 | 3.000 | 2.000 | 0.000 | yes |
| salt | open | reverse | 1.000 | 2.000 | 2.000 | 4.500 | 4.000 | 2.000 | 2.000 | 3.000 | 4.500 | 3.000 | 3.500 | 2.000 | 1.000 | yes |
| salt | reserved | forward | 2.000 | 1.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.000 | 2.000 | 3.500 | 2.000 | 3.000 | 1.500 | 1.000 | yes |
| salt | reserved | reverse | 1.500 | 1.000 | 2.000 | 4.000 | 3.500 | 1.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.500 | 1.500 | 0.500 | yes |
| spray | open | forward | 2.000 | 3.000 | 3.000 | 4.000 | 4.000 | 2.000 | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 2.500 | 0.500 |  |
| spray | open | reverse | 2.000 | 2.500 | 3.000 | 4.000 | 4.000 | 2.000 | 3.000 | 4.000 | 5.000 | 4.000 | 5.000 | 3.000 | 0.000 |  |
| spray | reserved | forward | 2.000 | 2.500 | 3.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 5.000 | 3.500 | 5.000 | 2.000 | 0.000 |  |
| spray | reserved | reverse | 2.000 | 3.000 | 2.500 | 4.000 | 3.500 | 2.000 | 2.000 | 3.000 | 4.000 | 4.000 | 4.000 | 2.000 | 0.000 |  |
| rare | open | forward | 1.500 | 1.000 | 2.000 | 5.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 0.500 |  |
| rare | open | reverse | 1.000 | 1.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.500 | 2.000 | 3.000 | 2.500 | 3.000 | 2.000 | 1.000 |  |
| rare | reserved | forward | 2.000 | 2.000 | 2.000 | 4.000 | 3.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 1.000 | 1.000 |  |
| rare | reserved | reverse | 1.000 | 2.000 | 2.000 | 4.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 |  |
| twins | open | forward | 2.000 | 1.500 | 2.000 | 5.000 | 4.000 | 2.000 | 1.500 | 2.000 | 3.000 | 2.500 | 3.000 | 1.500 | 0.000 |  |
| twins | open | reverse | 2.000 | 2.000 | 2.000 | 4.500 | 4.000 | 1.500 | 1.000 | 2.000 | 3.000 | 2.500 | 3.000 | 1.500 | 0.500 | yes |
| twins | reserved | forward | 1.000 | 1.500 | 2.000 | 4.000 | 4.500 | 1.000 | 1.000 | 2.000 | 3.000 | 2.000 | 2.500 | 1.000 | 0.000 | yes |
| twins | reserved | reverse | 1.000 | 1.500 | 2.000 | 4.000 | 4.500 | 1.500 | 1.500 | 2.000 | 2.500 | 2.000 | 2.500 | 1.500 | 0.500 |  |
| mist | open | forward | 2.000 | 2.000 | 2.500 | 5.000 | 4.000 | 2.000 | 3.000 | 3.000 | 4.500 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| mist | open | reverse | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 5.000 | 3.000 | 4.000 | 2.000 | 0.000 |  |
| mist | reserved | forward | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.500 | 1.000 | 2.500 | 4.000 | 3.000 | 3.500 | 1.500 | 0.500 |  |
| mist | reserved | reverse | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.500 | 2.000 | 2.500 | 4.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| shower | open | forward | 3.000 | 4.500 | 5.000 | 5.000 | 4.000 | 3.000 | 3.500 | 5.000 | 4.500 | 6.500 | 5.000 | 3.000 | 0.500 |  |
| shower | open | reverse | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 4.500 | 4.500 | 6.500 | 5.500 | 3.000 | 0.500 |  |
| shower | reserved | forward | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 | 3.000 | 0.000 |  |
| shower | reserved | reverse | 3.000 | 4.000 | 4.000 | 3.500 | 3.500 | 2.500 | 3.000 | 3.500 | 3.500 | 5.000 | 4.500 | 3.000 | 0.500 |  |
| triplets | open | forward | 2.000 | 2.000 | 2.000 | 4.500 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 2.000 | 0.000 |  |
| triplets | open | reverse | 2.500 | 2.000 | 3.000 | 7.500 | 7.500 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 4.500 | 3.000 | 0.500 |  |
| triplets | reserved | forward | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.500 | 3.000 | 2.000 | 0.000 |  |
| triplets | reserved | reverse | 2.000 | 2.000 | 5.500 | 8.000 | 5.000 | 2.000 | 3.500 | 2.500 | 4.500 | 4.000 | 5.500 | 2.500 | 1.000 |  |

### i64 on WebKit 27.2

| Input | Layout | Order | Slop | Prior | Zig | C recent | C lanes | Slop B | Slop | C | C resume | C sparse | C pairs | Slop B | Gap | Zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid | open | forward | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.500 | 0.000 |  |
| valid | open | reverse | 3.000 | 3.000 | 3.500 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| valid | reserved | forward | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 5.000 | 3.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| valid | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| edges | open | forward | 2.500 | 3.000 | 3.500 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| edges | open | reverse | 3.000 | 2.500 | 3.500 | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| edges | reserved | forward | 4.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.500 | 5.000 | 4.000 | 4.000 | 4.000 | 3.500 | 1.000 |  |
| edges | reserved | reverse | 3.000 | 3.500 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.500 | 4.000 | 3.000 | 0.000 |  |
| scattered | open | forward | 4.000 | 4.000 | 8.000 | 3.000 | 3.000 | 3.500 | 4.000 | 6.000 | 3.500 | 3.000 | 3.500 | 3.500 | 0.500 |  |
| scattered | open | reverse | 4.000 | 3.000 | 7.000 | 3.000 | 3.000 | 3.500 | 4.000 | 7.000 | 3.000 | 3.000 | 3.500 | 4.000 | 0.500 |  |
| scattered | reserved | forward | 4.500 | 5.000 | 8.000 | 5.000 | 5.500 | 5.000 | 4.000 | 8.000 | 5.000 | 5.000 | 5.000 | 5.000 | 1.000 |  |
| scattered | reserved | reverse | 4.500 | 4.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.500 |  |
| burst | open | forward | 3.000 | 2.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 1.000 |  |
| burst | open | reverse | 2.500 | 2.500 | 4.000 | 2.000 | 2.000 | 2.500 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.500 | 0.500 |  |
| burst | reserved | forward | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 3.000 | 3.000 | 5.000 | 3.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| burst | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| invalid | open | forward | 2.000 | 2.000 | 2.500 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 | 2.000 | 0.500 |  |
| invalid | open | reverse | 2.000 | 2.000 | 3.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 2.000 | 0.000 |  |
| invalid | reserved | forward | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| invalid | reserved | reverse | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |  |
| pulse | open | forward | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| pulse | open | reverse | 3.000 | 3.000 | 4.000 | 2.000 | 2.500 | 3.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 |  |
| pulse | reserved | forward | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 0.000 |  |
| pulse | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| sparse | open | forward | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 | 5.000 | 3.500 | 3.500 | 3.000 | 4.000 | 0.500 |  |
| sparse | open | reverse | 4.000 | 3.000 | 4.500 | 4.000 | 3.500 | 4.000 | 3.000 | 5.000 | 3.500 | 3.000 | 3.000 | 4.000 | 1.000 |  |
| sparse | reserved | forward | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 4.000 | 4.500 | 6.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.500 |  |
| sparse | reserved | reverse | 4.000 | 4.000 | 6.000 | 5.000 | 4.500 | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| above | open | forward | 1.500 | 2.000 | 3.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 1.000 | 2.000 | 0.500 |  |
| above | open | reverse | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.500 | 1.000 | 1.500 | 0.500 |  |
| above | reserved | forward | 1.500 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| above | reserved | reverse | 1.000 | 2.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 0.500 |  |
| intervals | open | forward | 2.500 | 2.500 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 | 3.000 | 0.500 |  |
| intervals | open | reverse | 3.000 | 3.000 | 4.000 | 2.500 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 3.000 | 0.000 |  |
| intervals | reserved | forward | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.500 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| intervals | reserved | reverse | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| short | open | forward | 3.500 | 3.000 | 3.000 | 2.000 | 2.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 0.000 |  |
| short | open | reverse | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 3.000 | 0.000 |  |
| short | reserved | forward | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 0.000 |  |
| short | reserved | reverse | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 0.500 |  |
| irregular | open | forward | 4.000 | 3.500 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 0.000 |  |
| irregular | open | reverse | 4.000 | 3.000 | 4.000 | 3.000 | 3.500 | 4.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.500 | 4.000 | 1.000 |  |
| irregular | reserved | forward | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.000 |  |
| irregular | reserved | reverse | 4.500 | 4.000 | 4.500 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 0.500 |  |
| islands | open | forward | 2.500 | 3.000 | 3.500 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 2.000 | 3.000 | 2.000 | 3.000 | 0.500 |  |
| islands | open | reverse | 2.000 | 3.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| islands | reserved | forward | 3.000 | 3.000 | 5.000 | 4.000 | 3.500 | 3.000 | 3.500 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 0.500 |  |
| islands | reserved | reverse | 3.000 | 3.000 | 5.000 | 4.500 | 4.000 | 3.000 | 3.000 | 5.000 | 3.000 | 4.000 | 4.000 | 3.000 | 0.000 |  |
| switch | open | forward | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| switch | open | reverse | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| switch | reserved | forward | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.500 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 0.500 |  |
| switch | reserved | reverse | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 0.000 |  |
| bands | open | forward | 3.000 | 3.000 | 4.500 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 0.000 |  |
| bands | open | reverse | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.500 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 0.500 |  |
| bands | reserved | forward | 3.500 | 3.500 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.500 | 0.500 |  |
| bands | reserved | reverse | 3.000 | 4.000 | 6.000 | 4.000 | 4.000 | 3.500 | 3.000 | 5.000 | 4.000 | 4.500 | 4.000 | 3.000 | 0.500 |  |
| drift | open | forward | 4.000 | 3.000 | 6.000 | 3.000 | 3.000 | 4.000 | 3.000 | 5.000 | 2.500 | 3.000 | 3.000 | 3.000 | 0.000 |  |
| drift | open | reverse | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.500 | 0.500 |  |
| drift | reserved | forward | 4.000 | 3.500 | 7.000 | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 5.000 | 5.000 | 4.500 | 4.000 | 0.000 |  |
| drift | reserved | reverse | 4.000 | 4.000 | 6.500 | 5.000 | 4.500 | 4.000 | 3.500 | 6.000 | 5.000 | 4.000 | 4.500 | 4.000 | 0.500 |  |
| mixedHigh | open | forward | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 0.500 |  |
| mixedHigh | open | reverse | 2.000 | 2.000 | 2.000 | 3.000 | 1.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.500 | 1.500 | 0.000 |  |
| mixedHigh | reserved | forward | 2.000 | 1.500 | 2.500 | 5.000 | 1.500 | 1.000 | 2.000 | 2.500 | 2.000 | 2.500 | 3.000 | 1.500 | 1.000 |  |
| mixedHigh | reserved | reverse | 1.000 | 1.000 | 2.000 | 5.000 | 1.500 | 1.500 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 |  |
| rotate | open | forward | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 1.000 |  |
| rotate | open | reverse | 1.000 | 2.000 | 2.500 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 | 0.500 |  |
| rotate | reserved | forward | 2.000 | 1.000 | 2.500 | 5.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.000 |  |
| rotate | reserved | reverse | 2.000 | 1.500 | 2.000 | 5.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 1.500 | 1.000 |  |
| gaps | open | forward | 1.000 | 2.000 | 2.500 | 4.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 2.000 | 1.000 |  |
| gaps | open | reverse | 1.500 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 0.500 |  |
| gaps | reserved | forward | 1.000 | 1.000 | 2.500 | 5.000 | 5.000 | 1.500 | 1.500 | 2.500 | 2.000 | 2.500 | 3.000 | 2.000 | 0.500 |  |
| gaps | reserved | reverse | 1.000 | 1.000 | 2.000 | 5.000 | 5.000 | 1.000 | 1.000 | 3.000 | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 |  |
| couple | open | forward | 2.000 | 2.000 | 2.000 | 4.000 | 3.500 | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.500 | 1.000 | 0.500 |  |
| couple | open | reverse | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| couple | reserved | forward | 2.000 | 2.000 | 2.500 | 6.000 | 5.000 | 2.000 | 1.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 1.000 |  |
| couple | reserved | reverse | 1.500 | 1.500 | 2.000 | 4.500 | 4.500 | 1.000 | 1.000 | 2.500 | 2.000 | 2.000 | 2.000 | 1.500 | 0.500 |  |
| dense | open | forward | 2.000 | 2.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 2.000 | 0.000 |  |
| dense | open | reverse | 2.000 | 2.000 | 2.500 | 4.000 | 4.000 | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| dense | reserved | forward | 2.000 | 2.000 | 3.000 | 5.500 | 5.500 | 2.000 | 1.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| dense | reserved | reverse | 2.000 | 2.000 | 3.000 | 4.500 | 4.500 | 1.500 | 2.000 | 3.000 | 3.000 | 2.500 | 3.000 | 2.000 | 0.500 |  |
| steps | open | forward | 2.000 | 2.000 | 2.000 | 3.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 1.500 | 0.500 |  |
| steps | open | reverse | 2.000 | 2.000 | 3.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 0.000 |  |
| steps | reserved | forward | 1.500 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 3.000 | 2.000 | 0.500 |  |
| steps | reserved | reverse | 1.500 | 1.000 | 2.000 | 5.000 | 4.500 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 2.000 | 0.000 |  |
| patches | open | forward | 2.000 | 1.500 | 2.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 0.000 |  |
| patches | open | reverse | 1.500 | 2.000 | 3.000 | 3.500 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 1.000 |  |
| patches | reserved | forward | 1.000 | 2.000 | 3.000 | 5.000 | 4.000 | 1.500 | 1.000 | 3.000 | 2.500 | 2.000 | 2.500 | 2.000 | 1.000 |  |
| patches | reserved | reverse | 2.000 | 2.000 | 2.500 | 5.000 | 4.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.500 | 2.500 | 1.000 | 0.500 |  |
| salt | open | forward | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| salt | open | reverse | 2.000 | 2.000 | 2.000 | 3.500 | 3.500 | 2.000 | 2.000 | 2.500 | 3.000 | 2.500 | 3.000 | 2.000 | 0.000 |  |
| salt | reserved | forward | 2.000 | 2.000 | 2.500 | 5.000 | 5.000 | 2.000 | 2.000 | 3.000 | 4.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| salt | reserved | reverse | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 1.500 | 2.000 | 3.000 | 4.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| spray | open | forward | 2.500 | 2.500 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.500 | 3.000 | 0.500 |  |
| spray | open | reverse | 2.500 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 4.500 | 3.000 | 0.500 |  |
| spray | reserved | forward | 2.000 | 3.000 | 3.500 | 5.000 | 5.000 | 3.000 | 3.000 | 3.000 | 5.000 | 4.500 | 5.000 | 3.000 | 1.000 |  |
| spray | reserved | reverse | 2.000 | 3.000 | 3.000 | 5.000 | 5.000 | 2.500 | 3.000 | 3.000 | 5.000 | 4.000 | 5.000 | 3.000 | 0.500 |  |
| rare | open | forward | 1.500 | 2.000 | 3.000 | 4.000 | 4.000 | 1.500 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 0.500 |  |
| rare | open | reverse | 1.500 | 2.000 | 2.000 | 3.500 | 3.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 2.500 | 2.000 | 0.500 |  |
| rare | reserved | forward | 1.000 | 2.000 | 2.500 | 5.000 | 4.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.000 | 2.000 | 1.000 |  |
| rare | reserved | reverse | 1.000 | 2.000 | 3.000 | 5.000 | 4.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 | 2.000 | 1.500 | 1.000 |  |
| twins | open | forward | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 1.500 | 2.500 | 3.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| twins | open | reverse | 1.500 | 2.000 | 2.000 | 3.500 | 3.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| twins | reserved | forward | 2.000 | 2.000 | 2.500 | 5.000 | 5.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| twins | reserved | reverse | 2.000 | 2.000 | 2.000 | 5.000 | 5.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| mist | open | forward | 2.000 | 2.000 | 3.000 | 3.000 | 3.500 | 2.000 | 3.000 | 2.000 | 4.000 | 3.000 | 3.000 | 2.000 | 1.000 |  |
| mist | open | reverse | 2.000 | 2.000 | 3.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.500 | 4.000 | 3.000 | 4.000 | 2.000 | 0.000 |  |
| mist | reserved | forward | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.500 | 3.000 | 4.000 | 3.000 | 4.000 | 2.000 | 0.500 |  |
| mist | reserved | reverse | 2.000 | 2.000 | 3.000 | 5.000 | 4.500 | 2.000 | 2.000 | 3.000 | 5.000 | 3.000 | 3.000 | 2.000 | 0.000 |  |
| shower | open | forward | 3.000 | 4.500 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 5.500 | 5.000 | 3.000 | 0.000 |  |
| shower | open | reverse | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 | 6.000 | 4.500 | 4.000 | 0.000 |  |
| shower | reserved | forward | 3.000 | 5.000 | 4.500 | 5.000 | 5.000 | 3.500 | 4.000 | 4.000 | 5.000 | 6.000 | 6.000 | 4.000 | 0.500 |  |
| shower | reserved | reverse | 3.500 | 4.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 5.000 | 6.000 | 5.000 | 4.000 | 0.500 |  |
| triplets | open | forward | 2.500 | 2.000 | 3.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| triplets | open | reverse | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| triplets | reserved | forward | 2.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 0.500 |  |
| triplets | reserved | reverse | 3.000 | 2.000 | 3.000 | 5.000 | 5.000 | 2.500 | 2.500 | 2.500 | 3.000 | 3.000 | 3.000 | 2.500 | 0.500 |  |
