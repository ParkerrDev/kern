# Short prefixes and lookahead in x86-64 byte comparisons

**This patch was rejected.** It improved on Metal Lang 4e96a44 in 35 of 304 comparisons and regressed in two. The other 267 remain unresolved. Both regressions occurred in new inputs with seven early differences between misses. All 240 earlier inputs would have missed these failures.

The candidate beat all three external programs on 220 inputs. At least one was faster than the candidate on 37, all in the new set. The other 47 comparisons remain open. Two earlier losses to Clang turned into wins. The third remains open.

The measured comparison program grew by 200 bytes. The released loop is unchanged. These measurements come from one shared laptop. Independent replication and acceptance remain open.

## Why a short prefix can matter on long records

The [previous run](spread.md) lost three comparisons to Clang. Each used the same 769-byte records with an 832-byte stride. One alternated differences between offsets zero and 16. The others mixed early differences with an equal record every 23 rows or a late difference every 33 rows.

The [C loop](window_comparisons.py) calls `memcmp` for each pair of records. GCC calls it at 0x13e8 and Clang at 0x154b. The Rust program traverses zipped, strided windows and calls it at 0x19f4f. All three use the same libc. On the measurement host `memcmp` resolves to `__memcmp_avx2_movbe` at offset 0x176160. With these lengths the loads at 0x17616e and 0x176172 compare the first 32 bytes. The first mask can decide the order immediately.

The host reports a 64-byte cache line. Relative to its load base, the Clang executable places its two buffers at 0x6040c0 and 0x7040c0. After the 87-byte start, the first 32 bytes fit within one line per input, at offsets 23 through 54. Metal Lang's [runtime](../../native/task/runtime.s) places the buffers 16 and 1,048,592 bytes above a page boundary. The same records start at offset 39 within a line. When the first 16 bytes agree, the previous helper's next 16-byte load can span offsets 55 through 70. The new path can decide the order after loading just 55 through 62. Every row repeats the same alignment.

A diagnostic build that moved the buffers by 48 bytes helped on the two-position input. Other offsets made some cases slower. The study retains the original source and buffer placement for every program. The pilots were short selection runs. They cannot distinguish cache effects from instruction changes or quantify individual contributions.

## What changed

The [measured patch](history/locality/measured.patch) changes the optimized x86-64 strided comparison loop. Apply it to the [released source](../../src/task_repeat.s). The [validation patch](history/locality/validation.patch) includes the candidate register contract, proofs and tests. Offsets refer to the prepared Metal Lang program in the [receipts](history/locality/receipts.json).

* **Sampling.** At 0x25a1 lengths 128 through 1024 are eligible. The first 32 answers populate a 64-bit mask of 16-byte bins. At least 12 differences and 257 remaining records are required. Full reverse scans are still limited to 768 bytes.
* **First 24 bytes.** At 0x2671 samples confined to the first 32 bytes can enter a shorter loop. It tests the first byte and then uses an SSE2 mask at 0x2841. On equality it reverses two eight-byte words at 0x285c and 0x285f for unsigned comparison. If those words match it retries the entire current record with the ordered helper. There is no AVX requirement on this path.
* **Wide retries.** A sample with all four bins of the first 64 bytes occupied and none later can use the AVX2 prefix scan. On a matching prefix above width 768 the helper resolves that record before any store. At 0x287e the countdown restarts at 41 before the common decrement. A second miss with fewer than eight decisive heads switches to the helper for the rest of the batch. The shorter widths retain the [previous retry rule](spread.md).
* **Lookahead.** At 0x273d the loop checks the position eight strides ahead against the final permitted start. Only then can the two `prefetcht0` hints issue. They provide no result bytes. Each output store precedes the actual loads for the next record, including overlapping buffers.

In pilots, continuing the reverse scan on wider inputs could cost about 31% extra after early differences changed to a mixture of early and widely distributed differences. Requesting additional cache lines also hurt some cases. The measured version limits lookahead to each future record's first byte and avoids the wide reverse scan.

The candidate extends the [Lean model](../../proofs/ByteOrder.lean). It covers the word comparison, sample counter, lookahead bounds and retry interval under the stated assumptions. The patched [guarded helper tests](../../tests/slices.c) check every possible first mismatch for each width from 128 through 1024. The patched [differential tests](../../tests/optimized.py) exercise the limits, aliasing and retries on x86-64 and emulated AArch64. These checks do not prove the machine code correct or predict timing.

The translated instruction blocks matched the bytes of the prepared program for all 64 new inputs and the three earlier losses on three QEMU profiles. Each profile took the 24-byte path on all 16 packed cases and on `769-pair`. On `qemu64,avx=off` and `max,avx2=off` the remaining cases stayed on the helper. On `max`, at widths 865 and 1024, a gap of seven early differences led back to the helper for the remainder. A gap of eight kept the prefix loop active. All 201 replies matched. These traces check path selection only.

## Results

Each entry counts **faster / open / slower** outcomes for the candidate, labeled Metal Lang in the results. Open means the two schedules and their uncertainty intervals do not establish a direction. Field cases use identical binaries for both Metal Lang builds and are shown separately.

| Inputs | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 40 / 8 / 0 | 41 / 7 / 0 | 41 / 7 / 0 |
| Batches | 0 / 16 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 15 / 1 / 0 |
| Uneven | 0 / 32 / 0 | 31 / 1 / 0 | 30 / 2 / 0 | 32 / 0 / 0 |
| Earlier distributions | 0 / 32 / 0 | 31 / 1 / 0 | 29 / 3 / 0 | 32 / 0 / 0 |
| Wider records | 11 / 37 / 0 | 47 / 1 / 0 | 47 / 1 / 0 | 48 / 0 / 0 |
| Changing positions | 16 / 48 / 0 | 59 / 5 / 0 | 54 / 10 / 0 | 59 / 5 / 0 |
| Matched offsets | 8 / 54 / 2 | 16 / 21 / 27 | 15 / 21 / 28 | 21 / 27 / 16 |
| **All comparison cases** | 35 / 267 / 2 | 239 / 38 / 27 | 231 / 45 / 28 | 248 / 40 / 16 |
| Fields, process | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields, prepared | 0 / 16 / 0 | 15 / 1 / 0 | 16 / 0 / 0 | 15 / 1 / 0 |
| All cases | 35 / 299 / 2 | 270 / 39 / 27 | 263 / 45 / 28 | 279 / 41 / 16 |

### What changed on the 240 earlier inputs

Metal Lang beat the previous build in 27 cases. The other 213 remain open. Metal Lang was faster than all three external programs on 213 inputs, a separate count. At least one external comparison remained open on the other 27. No external program established a win on these 240 inputs.

* With an equal record every 23 rows, Metal Lang took 24.0% and 22.9% less time than the earlier Metal Lang and 11.1% and 9.0% less than Clang. With one late difference every 33 rows it took 26.3% less than the earlier Metal Lang in both schedules and 11.7% and 9.7% less than Clang.
* With alternating differences at bytes 0 and 16, Metal Lang took 26.1% and 25.7% less time than its earlier build. Against Clang both intervals still include one. At width 663 this pattern remains unresolved against both the previous build and Clang.
* On `769-runs` both point estimates favor Clang. The decision remains open. At width 663 with occasional equal records, the change helped against earlier Metal Lang but the first interval against Clang includes one.

The [earlier study](spread.md) recorded 171 wins against all three external programs. Of those, 170 repeated and `47-last` reopened against GCC and Clang. Of the 43 additional wins, only 12 have a measured improvement against Metal Lang in this run. For the other 31, the paired comparison with prior Metal Lang is unresolved. Conditions and precision change across runs. The difference in win totals cannot measure the effect of the patch.

### Matching record sequences at different starting offsets

The [new generator](offset_records.py) was written after the candidate was frozen. The performance questions came from the pilots. No outside evaluator selected the inputs. Each width and pattern runs at starting offsets 0, 9, 29 and 51. The two input sequences, byte positions, row count and expected answers stay fixed across these four runs. Strides are multiples of 64 with an unused gap after every record. The 64 results describe 16 related groups.

* **Packed** chooses a random difference in the first 24 bytes.
* **Near** and **spaced** start with 48 random differences in the first 64 bytes. Then a late difference alternates with an equal record, separated by seven or eight decisive heads respectively. These probe either side of the wide retry threshold.
* **Quiet** starts with 96 early differences. Three of every four subsequent records are equal. The remaining differences are in the first 64 bytes.

| Matched group | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| 211 packed | 0 / 4 / 0 | 1 / 0 / 3 | 1 / 0 / 3 | 1 / 0 / 3 |
| 211 near | 0 / 4 / 0 | 0 / 1 / 3 | 0 / 1 / 3 | 1 / 3 / 0 |
| 211 spaced | 0 / 4 / 0 | 1 / 3 / 0 | 1 / 2 / 1 | 4 / 0 / 0 |
| 211 quiet | 0 / 4 / 0 | 3 / 1 / 0 | 2 / 2 / 0 | 4 / 0 / 0 |
| 723 packed | 0 / 4 / 0 | 0 / 1 / 3 | 1 / 0 / 3 | 0 / 1 / 3 |
| 723 near | 0 / 4 / 0 | 1 / 0 / 3 | 0 / 1 / 3 | 1 / 2 / 1 |
| 723 spaced | 0 / 4 / 0 | 1 / 0 / 3 | 1 / 0 / 3 | 1 / 1 / 2 |
| 723 quiet | 0 / 4 / 0 | 0 / 4 / 0 | 1 / 3 / 0 | 0 / 4 / 0 |
| 865 packed | 0 / 4 / 0 | 0 / 1 / 3 | 0 / 1 / 3 | 0 / 1 / 3 |
| 865 near | 0 / 3 / 1 | 0 / 1 / 3 | 1 / 0 / 3 | 1 / 3 / 0 |
| 865 spaced | 4 / 0 / 0 | 4 / 0 / 0 | 3 / 1 / 0 | 4 / 0 / 0 |
| 865 quiet | 0 / 4 / 0 | 0 / 4 / 0 | 1 / 3 / 0 | 0 / 4 / 0 |
| 1024 packed | 0 / 4 / 0 | 1 / 0 / 3 | 1 / 0 / 3 | 0 / 1 / 3 |
| 1024 near | 0 / 3 / 1 | 0 / 1 / 3 | 0 / 1 / 3 | 0 / 3 / 1 |
| 1024 spaced | 4 / 0 / 0 | 4 / 0 / 0 | 2 / 2 / 0 | 4 / 0 / 0 |
| 1024 quiet | 0 / 4 / 0 | 0 / 4 / 0 | 0 / 4 / 0 | 0 / 4 / 0 |

On these 64 layouts the candidate beat all three external programs on seven, lost to at least one on 37 and left 20 open. The 37 losses cover all 16 packed layouts, all 16 near layouts and five spaced layouts. The controls do not agree on a single best placement. At width 211 with packed differences and offset 29, Clang beat Metal Lang and Metal Lang beat GCC. At offset 51 both comparisons reversed.

The two regressions against earlier Metal Lang were `865-near-0` (6.2% and 4.5% more time) and `1024-near-51` (6.9% and 5.8% more). At both widths the point estimates favored prior Metal Lang for all four near layouts. By contrast all eight spaced layouts at those widths favored the candidate in both schedules with intervals below one. These are different input sequences. The traces show the change in path, but the timings cannot separate the cost of the retry from the changed frequency of late differences and equal records.

A useful next test is to resume the prefix loop sooner after a miss and compare both halves of a short prefix without branching on the first mask. Packed differences can land on either side of byte 16. Alternating between two fixed positions in the earlier study had hidden that cost.

### Time ratios

Each cell gives the geometric mean of Metal Lang time divided by control time and the simultaneous interval for that schedule. Values below one favor Metal Lang. This table contains all three earlier losses, selected examples and every established loss in this experiment. Decisions use unrounded values.

| Study | Input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | --- |
| edges | 47-last | Prior Slop | 1.0345 [0.9788, 1.1463] | 1.0031 [0.9752, 1.0355] |
| edges | 47-last | GCC | 0.9166 [0.8659, 1.0221] | 0.8868 [0.8585, 0.9204] |
| edges | 47-last | Clang | 0.9353 [0.8797, 1.0488] | 0.9137 [0.8790, 0.9496] |
| switches | 129-pair | Prior Slop | 0.9290 [0.8903, 0.9721] | 0.9118 [0.8806, 0.9457] |
| switches | 129-pair | Clang | 0.8128 [0.7735, 0.8529] | 0.8144 [0.7871, 0.8461] |
| switches | 350-pair | Prior Slop | 0.7582 [0.7245, 0.7995] | 0.7520 [0.7014, 0.8068] |
| switches | 350-pair | Clang | 0.6649 [0.6310, 0.7031] | 0.6927 [0.6585, 0.7357] |
| switches | 407-pair | Prior Slop | 0.7346 [0.6928, 0.7803] | 0.7571 [0.7272, 0.7882] |
| switches | 407-pair | Clang | 0.6700 [0.6397, 0.7087] | 0.6804 [0.6523, 0.7061] |
| switches | 552-pair | Prior Slop | 0.8154 [0.7874, 0.8481] | 0.8225 [0.7902, 0.8573] |
| switches | 552-pair | Clang | 0.7442 [0.7098, 0.7792] | 0.7529 [0.7106, 0.7970] |
| switches | 663-equal | Prior Slop | 0.9368 [0.9016, 0.9852] | 0.9198 [0.8880, 0.9522] |
| switches | 663-equal | Clang | 0.9534 [0.8964, 1.0128] | 0.9607 [0.9203, 0.9963] |
| switches | 663-pair | Prior Slop | 0.9663 [0.9042, 1.0201] | 1.0044 [0.9471, 1.0682] |
| switches | 663-pair | Clang | 0.9304 [0.8774, 0.9865] | 0.9717 [0.9122, 1.0396] |
| switches | 769-equal | Prior Slop | 0.7601 [0.7240, 0.7924] | 0.7707 [0.7434, 0.8096] |
| switches | 769-equal | Clang | 0.8890 [0.8448, 0.9245] | 0.9097 [0.8675, 0.9639] |
| switches | 769-outlier | Prior Slop | 0.7375 [0.7073, 0.7765] | 0.7373 [0.6995, 0.7755] |
| switches | 769-outlier | Clang | 0.8831 [0.8413, 0.9406] | 0.9029 [0.8622, 0.9467] |
| switches | 769-pair | Prior Slop | 0.7385 [0.7054, 0.7733] | 0.7425 [0.7064, 0.7832] |
| switches | 769-pair | Clang | 0.9377 [0.8595, 1.0095] | 0.9838 [0.9143, 1.0535] |
| switches | 769-runs | Prior Slop | 1.0054 [0.9642, 1.0404] | 1.0324 [0.9859, 1.0719] |
| switches | 769-runs | Clang | 1.0276 [0.9929, 1.0598] | 1.0375 [0.9679, 1.0845] |
| offsets | 1024-near-0 | GCC | 1.1292 [1.0874, 1.1746] | 1.1201 [1.0521, 1.1669] |
| offsets | 1024-near-0 | Clang | 1.3035 [1.2622, 1.3463] | 1.2791 [1.2283, 1.3257] |
| offsets | 1024-near-29 | Clang | 1.1363 [1.0756, 1.1896] | 1.1355 [1.0849, 1.1794] |
| offsets | 1024-near-51 | Prior Slop | 1.0694 [1.0165, 1.1303] | 1.0582 [1.0245, 1.1048] |
| offsets | 1024-near-51 | GCC | 1.1322 [1.0628, 1.1967] | 1.1340 [1.0769, 1.1929] |
| offsets | 1024-near-9 | GCC | 1.1270 [1.0793, 1.1721] | 1.1482 [1.0937, 1.2040] |
| offsets | 1024-near-9 | Clang | 1.1394 [1.0994, 1.1790] | 1.1557 [1.1138, 1.2043] |
| offsets | 1024-near-9 | Rust | 1.0381 [1.0073, 1.0698] | 1.0506 [1.0069, 1.0988] |
| offsets | 1024-packed-0 | GCC | 1.2093 [1.1239, 1.3073] | 1.2290 [1.1536, 1.3134] |
| offsets | 1024-packed-0 | Clang | 1.2503 [1.1679, 1.3335] | 1.2421 [1.1780, 1.3153] |
| offsets | 1024-packed-0 | Rust | 1.2554 [1.1662, 1.3528] | 1.2588 [1.1892, 1.3383] |
| offsets | 1024-packed-29 | Clang | 1.2810 [1.1574, 1.3738] | 1.2853 [1.2139, 1.3613] |
| offsets | 1024-packed-51 | GCC | 1.2125 [1.1383, 1.2874] | 1.2402 [1.1481, 1.3422] |
| offsets | 1024-packed-51 | Rust | 1.2628 [1.2000, 1.3302] | 1.2793 [1.2097, 1.3669] |
| offsets | 1024-packed-9 | GCC | 1.2462 [1.1629, 1.3342] | 1.2021 [1.1277, 1.2751] |
| offsets | 1024-packed-9 | Clang | 1.2602 [1.1713, 1.3437] | 1.2151 [1.1451, 1.2872] |
| offsets | 1024-packed-9 | Rust | 1.2756 [1.1931, 1.3647] | 1.2226 [1.1634, 1.2887] |
| offsets | 211-near-0 | GCC | 1.1044 [1.0481, 1.1765] | 1.1192 [1.0759, 1.1650] |
| offsets | 211-near-0 | Clang | 1.2256 [1.1792, 1.2928] | 1.1942 [1.1345, 1.2531] |
| offsets | 211-near-29 | Clang | 1.1486 [1.1040, 1.1937] | 1.1668 [1.1249, 1.2107] |
| offsets | 211-near-51 | GCC | 1.0946 [1.0597, 1.1343] | 1.0900 [1.0420, 1.1328] |
| offsets | 211-near-9 | GCC | 1.1367 [1.1012, 1.1721] | 1.1400 [1.0843, 1.1857] |
| offsets | 211-near-9 | Clang | 1.1680 [1.1360, 1.2041] | 1.1448 [1.0899, 1.1910] |
| offsets | 211-packed-0 | GCC | 1.4049 [1.3474, 1.4637] | 1.4072 [1.3403, 1.4766] |
| offsets | 211-packed-0 | Clang | 1.4354 [1.3775, 1.4994] | 1.4383 [1.3623, 1.5143] |
| offsets | 211-packed-0 | Rust | 1.2707 [1.2181, 1.3146] | 1.2839 [1.2333, 1.3398] |
| offsets | 211-packed-29 | Prior Slop | 0.9628 [0.9272, 0.9966] | 0.9714 [0.9349, 1.0129] |
| offsets | 211-packed-29 | GCC | 0.8120 [0.7723, 0.8455] | 0.8148 [0.7866, 0.8444] |
| offsets | 211-packed-29 | Clang | 1.4589 [1.4034, 1.5118] | 1.4817 [1.4198, 1.5428] |
| offsets | 211-packed-51 | Prior Slop | 0.9706 [0.9212, 1.0095] | 1.0061 [0.9763, 1.0407] |
| offsets | 211-packed-51 | GCC | 1.3810 [1.3180, 1.4410] | 1.4228 [1.3594, 1.4955] |
| offsets | 211-packed-51 | Clang | 0.8108 [0.7841, 0.8385] | 0.8171 [0.7781, 0.8605] |
| offsets | 211-packed-51 | Rust | 1.2665 [1.1983, 1.3213] | 1.2923 [1.2370, 1.3516] |
| offsets | 211-packed-9 | GCC | 1.4183 [1.3545, 1.4845] | 1.4209 [1.3410, 1.5012] |
| offsets | 211-packed-9 | Clang | 1.4404 [1.3808, 1.5035] | 1.4603 [1.4000, 1.5218] |
| offsets | 211-packed-9 | Rust | 1.2773 [1.2258, 1.3338] | 1.2831 [1.2250, 1.3414] |
| offsets | 211-spaced-0 | Clang | 1.0709 [1.0328, 1.1086] | 1.0704 [1.0251, 1.1232] |
| offsets | 723-near-0 | GCC | 1.1681 [1.1142, 1.2413] | 1.1508 [1.1116, 1.1920] |
| offsets | 723-near-0 | Clang | 1.2874 [1.2228, 1.3627] | 1.2756 [1.2046, 1.3262] |
| offsets | 723-near-29 | Clang | 1.1042 [1.0575, 1.1538] | 1.1225 [1.0808, 1.1683] |
| offsets | 723-near-51 | GCC | 1.1565 [1.1003, 1.2233] | 1.1622 [1.1044, 1.2276] |
| offsets | 723-near-51 | Rust | 1.0670 [1.0234, 1.1200] | 1.0554 [1.0101, 1.1035] |
| offsets | 723-near-9 | GCC | 1.1315 [1.0205, 1.1915] | 1.1491 [1.1022, 1.1937] |
| offsets | 723-near-9 | Clang | 1.1155 [1.0123, 1.1842] | 1.1598 [1.1155, 1.2056] |
| offsets | 723-packed-0 | GCC | 1.3218 [1.1783, 1.5122] | 1.3330 [1.2425, 1.4312] |
| offsets | 723-packed-0 | Clang | 1.3138 [1.2150, 1.4888] | 1.3385 [1.2539, 1.4315] |
| offsets | 723-packed-0 | Rust | 1.3172 [1.2261, 1.4863] | 1.3141 [1.2410, 1.3973] |
| offsets | 723-packed-29 | Clang | 1.3367 [1.2638, 1.4078] | 1.3942 [1.3143, 1.4775] |
| offsets | 723-packed-51 | GCC | 1.3116 [1.2419, 1.3807] | 1.3154 [1.2405, 1.3789] |
| offsets | 723-packed-51 | Rust | 1.2870 [1.2181, 1.3560] | 1.2998 [1.2288, 1.3655] |
| offsets | 723-packed-9 | GCC | 1.3138 [1.2043, 1.4103] | 1.3573 [1.2809, 1.4381] |
| offsets | 723-packed-9 | Clang | 1.3329 [1.2560, 1.4118] | 1.3699 [1.2975, 1.4503] |
| offsets | 723-packed-9 | Rust | 1.3005 [1.2199, 1.3858] | 1.3261 [1.2564, 1.4042] |
| offsets | 723-spaced-0 | GCC | 1.1440 [1.0957, 1.1899] | 1.1560 [1.1145, 1.2008] |
| offsets | 723-spaced-0 | Clang | 1.2863 [1.2315, 1.3401] | 1.2716 [1.1808, 1.3414] |
| offsets | 723-spaced-0 | Rust | 1.0395 [1.0058, 1.0730] | 1.0538 [1.0177, 1.0918] |
| offsets | 723-spaced-29 | Clang | 1.1112 [1.0599, 1.1622] | 1.0940 [1.0459, 1.1441] |
| offsets | 723-spaced-51 | GCC | 1.1358 [1.0884, 1.1828] | 1.1302 [1.0283, 1.1949] |
| offsets | 723-spaced-51 | Rust | 1.0451 [1.0034, 1.0788] | 1.0523 [1.0075, 1.1013] |
| offsets | 723-spaced-9 | GCC | 1.1376 [1.0929, 1.1878] | 1.1284 [1.0816, 1.1717] |
| offsets | 723-spaced-9 | Clang | 1.1391 [1.0770, 1.1995] | 1.1448 [1.0973, 1.1877] |
| offsets | 865-near-0 | Prior Slop | 1.0619 [1.0237, 1.1124] | 1.0446 [1.0096, 1.0782] |
| offsets | 865-near-0 | GCC | 1.1272 [1.0783, 1.1813] | 1.1207 [1.0813, 1.1616] |
| offsets | 865-near-0 | Clang | 1.2581 [1.2074, 1.3156] | 1.2515 [1.1942, 1.2990] |
| offsets | 865-near-29 | Prior Slop | 1.0504 [1.0170, 1.0858] | 1.0222 [0.9718, 1.0724] |
| offsets | 865-near-29 | Clang | 1.1660 [1.1190, 1.2144] | 1.1622 [1.1162, 1.2193] |
| offsets | 865-near-51 | GCC | 1.1202 [1.0677, 1.1775] | 1.1205 [1.0662, 1.1723] |
| offsets | 865-near-9 | GCC | 1.1118 [1.0649, 1.1706] | 1.1333 [1.0894, 1.1825] |
| offsets | 865-near-9 | Clang | 1.1135 [1.0702, 1.1703] | 1.1196 [1.0724, 1.1656] |
| offsets | 865-packed-0 | GCC | 1.2619 [1.2011, 1.3304] | 1.2527 [1.1577, 1.3372] |
| offsets | 865-packed-0 | Clang | 1.2674 [1.1821, 1.3420] | 1.2855 [1.2090, 1.3607] |
| offsets | 865-packed-0 | Rust | 1.2666 [1.1968, 1.3361] | 1.2887 [1.2170, 1.3624] |
| offsets | 865-packed-29 | Prior Slop | 0.9691 [0.9200, 1.0342] | 0.9396 [0.9054, 0.9757] |
| offsets | 865-packed-29 | Clang | 1.2968 [1.2185, 1.3912] | 1.3017 [1.2365, 1.3793] |
| offsets | 865-packed-51 | GCC | 1.3043 [1.2294, 1.3984] | 1.2728 [1.2066, 1.3403] |
| offsets | 865-packed-51 | Rust | 1.3183 [1.2310, 1.4076] | 1.2938 [1.2352, 1.3510] |
| offsets | 865-packed-9 | GCC | 1.2818 [1.1924, 1.3896] | 1.2633 [1.1715, 1.3373] |
| offsets | 865-packed-9 | Clang | 1.3239 [1.2383, 1.4297] | 1.2793 [1.1879, 1.3582] |
| offsets | 865-packed-9 | Rust | 1.3050 [1.2134, 1.4102] | 1.2773 [1.2099, 1.3566] |
| offsets | 865-quiet-29 | Prior Slop | 1.0286 [0.9874, 1.0674] | 1.0162 [0.9775, 1.0634] |
| offsets | 865-quiet-29 | Clang | 1.0054 [0.9681, 1.0440] | 1.0045 [0.9674, 1.0472] |
| offsets | 865-spaced-29 | Prior Slop | 0.8182 [0.7701, 0.8604] | 0.8202 [0.7844, 0.8545] |
| offsets | 865-spaced-29 | Clang | 0.9274 [0.8833, 0.9704] | 0.9268 [0.8934, 0.9638] |

## Size and scope

| Bytes | Slop 4e96a44 | Measured patch |
| --- | ---: | ---: |
| Prepared comparison program | 13,990 | 14,190 |
| Whole field program | 12,756 | 12,756 |
| Prepared field program | 13,062 | 13,062 |
| Native compiler text | 236,497 | 236,697 |
| Cross-compiler text | 271,872 | 272,064 |
| Stripped native compiler | 242,680 | 242,680 |
| Stripped cross-compiler | 277,008 | 277,200 |

The comparison program grew by 200 bytes. The stripped cross-compiler grew by 192 bytes. The stripped native compiler remained the same file size despite 200 additional bytes in the text measurement. The prepared GCC C, Clang C and Rust comparison programs were 16,712, 16,736 and 526,920 bytes. File sizes exclude shared libraries. These three link libc dynamically. Metal Lang has no dynamic section. Compiler sizes use GNU `size` and `objcopy --strip-all` on the study builds. A build with the patch on revision 09f4fc0 reproduced all three timed Metal Lang programs byte for byte. Compilation speed, peak memory and energy remain unmeasured here.

## Measurement conditions

* Both schedules include 48 [moving windows](argument_windows.py), 16 [batches](argument_records.py), 32 [uneven widths](pair_edges.py), 32 [earlier distributions](group_records.py), 48 [wider inputs](range_records.py), 64 [changing positions](switch_records.py), 64 [matched offsets](offset_records.py) and 16 [field inputs](four_fields.py) in two modes. The archived labels `Kern` and `Prior` denote Metal Lang with the patch and Metal Lang 4e96a44. The external controls use GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0. [Tests](test_pairs.py) verify continuity of executables, inputs and replies. An independent byte loop checks the positions, order bytes and untouched gaps. Tests also compare the two sequences and replies across each set of four offsets. [Field probes](field_checks.py) add 128 requests per executable and mode.
* The [timer](measure.py) checked all 806,400 measured replies and 16,800 warmups. Each case used two schedules of five warmup blocks and 240 measured blocks. Each permutation of the five programs occurs twice after warmup. Prepared timing starts after input loading and includes synchronization. Whole-program timing includes startup, I/O and exit.
* The [estimator](two_fields.py) takes the outer limits of two simultaneous 95% bootstrap intervals. One resamples individual blocks, the other groups of six. Both intervals and both launch-order medians must agree on a direction in both schedules. The correction covers cases and peers within one study and schedule. It does not cover selection across studies, versions or pilots.
* The Core i9-14900HX ran on AC in the performance profile. Timed processes ran at low priority on CPU 10. The observer ran on CPU 6 alongside correctness work during part of the study. Across [1,114 sensor readings](history/locality/hosts.json) in 16 captures, per-capture medians ranged from 8.2% to 22.9% for system CPU use, 93 to 95 °C for package temperature and 38.6% to 44.9% for RAM use. CPU 10 had 100% median utilization in every capture. The busier SSD ranged from 0.5% to 13.1% active. The other SSD and discrete GPU had zero median activity.
* All 16 captures reported CPU pressure above 5% and rising throttle counters. I/O pressure exceeded 5% in 9 captures. The one-second observer used 2.86% to 3.93% of a core and saw minimum clock steps of 26 to 44 ns. Sampling can miss short processes. Access to processes was partial. Integrated GPU utilization, full energy measurements and wall power were unavailable. Private process traces remain on the measurement host.

## Evidence and replay

The [windows](history/locality/windows.json), [batches](history/locality/records.json), [uneven widths](history/locality/edges.json), [earlier distributions](history/locality/groups.json), [wider records](history/locality/ranges.json), [changes of position](history/locality/switches.json), [matched offsets](history/locality/offsets.json) and [fields](history/locality/fields.json) include all measured comparisons. Individual timings and warmups are available for [windows, batches and fields](history/locality/samples.xz), [uneven widths](history/locality/edges.xz), [earlier distributions](history/locality/groups.xz), [wider records](history/locality/ranges.xz), [changes of position](history/locality/switches.xz) and [matched offsets](history/locality/offsets.xz). The [receipts](history/locality/receipts.json) bind the sample hashes and executable sizes. Recompute expected replies, schedules, ratios, intervals and verdicts with Python, NumPy and the [offline replay](pair_replay.py).

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay --locality
python3 -B -m unittest evaluation.micro.test_pairs
```

For a new capture, start from the revision introducing this report on Linux x86-64. Set `CPU` to a logical CPU and leave another for observation. Use disk-backed storage. The study used nice level 15, idle I/O priority and CPU affinity 6,10 with CPU 10 selected for timing. Use available CPUs on the replication host. Compiler debug information can include absolute paths. Compare the produced programs and source changes.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/locality.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 4e96a44 | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/locality/measured.patch
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/locality/validation.patch
git archive HEAD evaluation/micro/pair_replay.py evaluation/micro/offset_records.py | tar -xf - -C "$d/current"
make -j1 -C "$d/prior" slop slop-cross
make -j1 -C "$d/current" slop slop-cross
cd "$d/current"
out="$PWD/build/run"
prior="$d/prior/slop-cross"
python3 -B -m evaluation.micro.argument_windows "$out/windows-run" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.switch_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.range_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.argument_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.field_checks "$out/fields"
python3 -B -m evaluation.micro.pair_edges "$out" --collect "$CPU"
python3 -B -m evaluation.micro.group_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.offset_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.pair_replay --locality --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --locality --hosts "$out" > "$out/export/hosts.json"
```

To inspect one decision in the prepared program after capture, run the following in the study directory with Bash and QEMU for x86-64. Substitute another width, pattern and starting offset in the packet call to repeat a case. The two `G` bytes admit the calculation and acknowledge its completion. In the translated blocks, subtract the ELF load base before checking offsets.

```sh
python3 -B - <<'PY'
from pathlib import Path
from evaluation.micro.offset_records import packet
item,reply = packet(865,"near",29)
Path("build/input").write_bytes(item.packet)
Path("build/expected").write_bytes(reply)
PY
printf GG >build/go
env -i LC_ALL=C "$(command -v qemu-x86_64-static)" -cpu max -d in_asm -D build/blocks.log \
    "$out/windows-run/prepared/Kern/program" byte_compare \
    <build/input >build/actual 3<build/go 4>build/markers
cmp build/expected build/actual
printf RD | cmp - build/markers
```
