# Comparing 24-byte prefixes with one equality mask

**Metal Lang took less time than Metal Lang 4e96a44 on 58 of 304 record comparisons.** The other 246 remain unresolved. Both regressions from the [rejected experiment](locality.md) now favor this revision. They took 11.0% to 17.7% less time than the released compiler across the two schedules. The prepared comparison program grew from 13,990 to 14,190 bytes.

Metal Lang beat the GCC C, Clang C and Rust programs together on 227 inputs. At least one beat Metal Lang on 19. The other 58 inputs have at least one open comparison and no established loss. The 19 include a loss to Clang on `769-runs` and 18 losses among the 64 matched layouts.

These inputs guided development. The machine was shared, with CPU pressure and rising throttle counters in every capture. A result for these programs on this laptop cannot establish a language ranking. Independent replication and acceptance remain open.

## What the binaries show

In the [C and Rust sources](window_comparisons.py), both C builds compare each record with `memcmp` and Rust compares strided slices. GCC, Clang and Rust call `memcmp` at offsets 0x13e8, 0x154b and 0x19f4f respectively. The three programs match the binaries in the [earlier layout experiment](locality.md). On this host glibc selected `__memcmp_avx2_movbe` at 0x176160. Its first two loads at 0x17616e and 0x176172 form one mask for 32 bytes. A single test at 0x17617c can send any difference in those bytes straight to the result.

The [rejected Metal Lang patch](history/locality/measured.patch) checked the first byte, compared 16 bytes and branched again before checking the next eight. That worked well for predictable differences at offsets 0 and 16. With random differences across 24 bytes, the second decision depended on which side of byte 16 the difference fell. The rejected version lost to at least one external program on all 16 such layouts. It also gave up on wide prefixes if fewer than eight early differences separated two matching prefixes. That happened in both regressions against prior Metal Lang.

## What the revised loop does

The [measured change](history/short_masks/measured.patch) affects optimized x86-64 comparisons of strided records. See the [compiler](../../src/task_repeat.s) and [register contract](../../native/task/abi.md#byte-comparison). All offsets below refer to the measured executable in the [receipts](history/short_masks/receipts.json).

* At 0x25a1 the sampler admits widths from 128 through 1024 bytes. It uses the first 32 actual results to locate differences in 16-byte bins. Inline scans require at least 12 unequal records and at least 257 remaining records. Full reverse scans still stop at 768 bytes.
* When all sampled differences fall within the first 32 bytes, the short loop tests 24 bytes with SSE2. At 0x283e it loads 16 bytes from each input, then eight from each at 0x2844. The second pair of loads clears both high halves, so the top eight lanes always compare equal. At 0x285e the loop combines the masks, increments the 32-bit result and checks for zero. On zero the ordinary ordered helper retries the same record and finishes the batch. Otherwise the lowest set bit selects the first differing byte below offset 24. This path needs no AVX support.
* Four occupied bins in the first 64 bytes and none later can select the AVX2 prefix path. At 0x2887 a matching prefix through width 768 uses the [previous full retry](spread.md). At larger widths the helper resolves this record before the store. At 0x287d the counter restarts at 35 and the common decrement leaves 34. A second miss before two successful prefixes leaves the rest of the batch to the helper.
* At 0x273d each inline scan checks the start eight strides ahead against the last permitted start. Only then can it hint the first byte of each future input with `prefetcht0`. A hint supplies no result bytes. The store of the current answer still precedes the loads for the next record, including when the inputs and output overlap.

Short pilots guided the choices. Replacing the shorter records' full retries with calls to the helper made runs of alternating early and late differences about 48% slower in one 129-byte pilot. Using a single 32-byte AVX2 compare instead of the two smaller loads also gave up some gains on predictable differences. These were exploratory medians. The measurements below compare the combined patch against the released compiler. They cannot isolate any one instruction's effect.

The [Lean model](../../proofs/ByteOrder.lean) checks the padded mask, sample counter, lookahead bounds and two-result delay. The [guarded helper tests](../../tests/slices.c) exercise every first mismatch from width 128 through 1024. The [differential tests](../../tests/optimized.py) cover widths 127 through 1025, both sides of the retry thresholds, and a store that changes a later comparison. These are local proofs and executable checks. A proof of the entire machine program remains open.

Translated QEMU blocks matched the program bytes for the 64 matched layouts and three earlier losses to Clang on three profiles. The 16 packed layouts and `769-pair` entered the short loop on all three. On `qemu64,avx=off` and `max,avx2=off` the other cases used the ordered helper. On `max`, at widths 865 and 1024, both seven and eight early differences kept the prefix loop active after a retry. The mostly equal inputs returned to the helper. All 201 replies matched. These traces check path selection only.

## Results

Each cell counts **faster / open / slower** results for the candidate, labeled Metal Lang below. Open means the two schedules, intervals and launch orders did not establish a direction. The 32 field controls use identical binaries for the two Metal Lang builds.

| Inputs | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 43 / 5 / 0 | 42 / 6 / 0 | 44 / 4 / 0 |
| Batches | 0 / 16 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 15 / 1 / 0 |
| Uneven | 0 / 32 / 0 | 32 / 0 / 0 | 31 / 1 / 0 | 32 / 0 / 0 |
| Earlier distributions | 0 / 32 / 0 | 29 / 3 / 0 | 29 / 3 / 0 | 32 / 0 / 0 |
| Wider records | 12 / 36 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 45 / 3 / 0 |
| Changing positions | 15 / 49 / 0 | 57 / 7 / 0 | 55 / 8 / 1 | 56 / 8 / 0 |
| Matched offsets | 31 / 33 / 0 | 27 / 28 / 9 | 25 / 24 / 15 | 33 / 30 / 1 |
| **All comparison cases** | 58 / 246 / 0 | 251 / 44 / 9 | 245 / 43 / 16 | 257 / 46 / 1 |
| Fields, process | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields, prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 13 / 3 / 0 |
| All cases | 58 / 278 / 0 | 283 / 44 / 9 | 277 / 43 / 16 | 286 / 49 / 1 |

Of the 240 inputs from the [original comparison](spread.md), Metal Lang was faster than prior Metal Lang on 27 and unresolved on 213. It beat all three external programs on 212, lost to Clang on one and left 27 open.

Across all 304 inputs, 18 of the [rejected patch's 37 external losses](locality.md) persisted. Thirteen became unresolved and six now favor Metal Lang against all three programs. All 19 that left the loss column improved in a paired comparison against the released compiler. Eight earlier wins also reopened and one unresolved comparison became a loss. The two experiments used the same release control. They did not time the two candidates against each other, so the changes in verdicts cannot measure a speedup between them.

### What happened at width 769

The [original comparison](spread.md) lost three cases to Clang at this width. They share an 832-byte stride and start at offset 87.

* **One equal record in 23.** Metal Lang took 26.2% and 26.8% less time than its prior build, and 11.5% and 12.7% less than Clang.
* **One late difference in 33.** Metal Lang took 27.0% and 26.9% less time than its prior build, and 12.3% and 10.9% less than Clang.
* **Differences alternating between offsets zero and 16.** Metal Lang took 25.7% and 26.0% less time than its prior build. Both intervals against Clang include one. The comparison with Clang remains open.

In a fourth case, `769-runs`, Metal Lang took 6.6% and 8.9% more time than Clang. Against prior Metal Lang the estimates also went in the wrong direction, by 3.7% and 5.0%. The first interval against prior Metal Lang includes one, so that comparison remains open.

This [input](switch_records.py) alternates groups of 57 early and 57 late differences. The first late difference used a single retry. The very next record also had a late difference. At that point Metal Lang left the inline scan permanently, even though early differences would return. A QEMU execution trace of the measured image counted 1,202 ordinary iterations out of 1,260. At width 768 the full scan remained available and the same pattern never entered that loop. These two widths differ in layout as well as control flow. The trace identifies the fallback and does not quantify its cost.

### Matching record sequences at different starting offsets

The [generator](offset_records.py) repeats all 64 layouts from the [rejected experiment](locality.md). These inputs guided the revision. No outside evaluator selected them. Each width and pattern runs at starting offsets 0, 9, 29 and 51. The two input sequences, byte positions, row count and expected answers stay fixed across these four runs. Strides are multiples of 64 with an unused gap after every record. The 64 results describe 16 related groups.

* **Packed** chooses a random difference in the first 24 bytes.
* **Near** and **spaced** start with 48 random differences in the first 64 bytes. Then a late difference alternates with an equal record, separated by seven or eight decisive heads respectively. These straddled the retry threshold of the rejected patch. Both now exceed the two-result delay.
* **Quiet** starts with 96 early differences. Three of every four subsequent records are equal. The remaining differences are in the first 64 bytes.

| Matched group | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| 211 packed | 3 / 1 / 0 | 3 / 1 / 0 | 3 / 0 / 1 | 4 / 0 / 0 |
| 211 near | 0 / 4 / 0 | 0 / 1 / 3 | 0 / 1 / 3 | 0 / 4 / 0 |
| 211 spaced | 0 / 4 / 0 | 1 / 3 / 0 | 2 / 1 / 1 | 4 / 0 / 0 |
| 211 quiet | 0 / 4 / 0 | 3 / 1 / 0 | 2 / 2 / 0 | 4 / 0 / 0 |
| 723 packed | 4 / 0 / 0 | 1 / 3 / 0 | 1 / 2 / 1 | 1 / 3 / 0 |
| 723 near | 0 / 4 / 0 | 1 / 0 / 3 | 1 / 0 / 3 | 1 / 2 / 1 |
| 723 spaced | 0 / 4 / 0 | 1 / 0 / 3 | 1 / 0 / 3 | 1 / 3 / 0 |
| 723 quiet | 0 / 4 / 0 | 0 / 4 / 0 | 1 / 3 / 0 | 0 / 4 / 0 |
| 865 packed | 4 / 0 / 0 | 1 / 3 / 0 | 1 / 2 / 1 | 1 / 3 / 0 |
| 865 near | 4 / 0 / 0 | 4 / 0 / 0 | 3 / 1 / 0 | 4 / 0 / 0 |
| 865 spaced | 4 / 0 / 0 | 4 / 0 / 0 | 3 / 1 / 0 | 4 / 0 / 0 |
| 865 quiet | 0 / 4 / 0 | 1 / 3 / 0 | 1 / 3 / 0 | 0 / 4 / 0 |
| 1024 packed | 4 / 0 / 0 | 1 / 3 / 0 | 1 / 2 / 1 | 1 / 3 / 0 |
| 1024 near | 4 / 0 / 0 | 2 / 2 / 0 | 2 / 1 / 1 | 4 / 0 / 0 |
| 1024 spaced | 4 / 0 / 0 | 4 / 0 / 0 | 3 / 1 / 0 | 4 / 0 / 0 |
| 1024 quiet | 0 / 4 / 0 | 0 / 4 / 0 | 0 / 4 / 0 | 0 / 4 / 0 |

Across the 64 layouts Metal Lang beat all three external programs on 15. At least one was faster than Metal Lang on 18. The other 31 remain open. Against the previous Metal Lang, 31 improved, 33 remain open and none regressed.

* **Seven early differences.** The two earlier regressions both improved. With 865-byte records at offset 0 the candidate took 16.3% and 17.7% less time than the released compiler. With 1024-byte records at offset 51 it took 11.8% and 11.0% less. The first remains open against Clang, the second against GCC. The candidate improved against the previous Metal Lang in all eight wide layouts here and all eight with a gap of eight.
* **Packed differences.** The candidate improved in 15 of 16 cases against prior Metal Lang. Their point estimates span 9.4% to 36.9% less time. All four remaining external losses on this pattern were against Clang at offset 29. Metal Lang's buffers start at 16 modulo 64, so the loaded bytes span positions 45 through 68 across a cache line. Clang's buffers begin at 0 modulo 64, placing the first 32 bytes at positions 29 through 60. This difference is consistent with an alignment cost. The binaries also differ in instructions, and the study cannot assign causality.
* **Remaining losses.** Nine layouts with a gap of seven and five with a gap of eight lost to at least one external program. Thirteen of these 14 use widths 211 or 723, where a matching prefix still leads to a full scan. All 16 mostly equal cases remain open against prior Metal Lang.

### Time ratios

Each cell gives the geometric mean of Metal Lang time divided by control time and the simultaneous interval for that schedule. Values below one favor Metal Lang. This table contains the three earlier losses to Clang, both previous regressions, selected examples and every established loss in this experiment. Decisions use unrounded values.

| Study | Input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | --- |
| edges | 47-last | Prior Slop | 0.9963 [0.9566, 1.0336] | 0.9895 [0.9570, 1.0197] |
| edges | 47-last | GCC | 0.8898 [0.8583, 0.9212] | 0.8920 [0.8627, 0.9172] |
| edges | 47-last | Clang | 0.9020 [0.8692, 0.9353] | 0.9229 [0.8988, 0.9434] |
| switches | 129-pair | Prior Slop | 1.0070 [0.9640, 1.0590] | 0.9952 [0.9692, 1.0353] |
| switches | 129-pair | Clang | 0.8896 [0.8471, 0.9345] | 0.8754 [0.8369, 0.9160] |
| switches | 350-pair | Prior Slop | 0.7723 [0.7341, 0.8063] | 0.7823 [0.7493, 0.8130] |
| switches | 350-pair | Clang | 0.7082 [0.6843, 0.7343] | 0.7027 [0.6663, 0.7378] |
| switches | 407-pair | Prior Slop | 0.8606 [0.8152, 0.8997] | 0.8545 [0.8094, 0.8913] |
| switches | 407-pair | Clang | 0.7780 [0.7362, 0.8171] | 0.7799 [0.7526, 0.8091] |
| switches | 552-pair | Prior Slop | 0.9256 [0.8898, 0.9715] | 0.8997 [0.8635, 0.9360] |
| switches | 552-pair | Clang | 0.8655 [0.8298, 0.9097] | 0.8516 [0.8229, 0.8794] |
| switches | 663-equal | Prior Slop | 0.9146 [0.8873, 0.9404] | 0.9082 [0.8398, 0.9627] |
| switches | 663-equal | Clang | 0.9417 [0.9047, 0.9761] | 0.9736 [0.9220, 1.0231] |
| switches | 663-pair | Prior Slop | 1.0078 [0.9534, 1.0651] | 1.0090 [0.9583, 1.0608] |
| switches | 663-pair | Clang | 0.9684 [0.9054, 1.0292] | 0.9819 [0.9335, 1.0341] |
| switches | 769-equal | Prior Slop | 0.7380 [0.6959, 0.7687] | 0.7319 [0.6978, 0.7613] |
| switches | 769-equal | Clang | 0.8847 [0.8534, 0.9150] | 0.8729 [0.8285, 0.9108] |
| switches | 769-outlier | Prior Slop | 0.7304 [0.7109, 0.7510] | 0.7315 [0.6989, 0.7676] |
| switches | 769-outlier | Clang | 0.8775 [0.8475, 0.9082] | 0.8907 [0.8504, 0.9347] |
| switches | 769-pair | Prior Slop | 0.7425 [0.7102, 0.7753] | 0.7404 [0.6922, 0.7881] |
| switches | 769-pair | Clang | 0.9478 [0.8817, 1.0052] | 0.9774 [0.9008, 1.0538] |
| switches | 769-runs | Prior Slop | 1.0372 [0.9871, 1.0876] | 1.0503 [1.0142, 1.0993] |
| switches | 769-runs | Clang | 1.0655 [1.0293, 1.1134] | 1.0886 [1.0331, 1.1881] |
| offsets | 1024-near-0 | Clang | 1.0735 [1.0214, 1.1389] | 1.0762 [1.0314, 1.1303] |
| offsets | 1024-near-51 | Prior Slop | 0.8817 [0.8470, 0.9164] | 0.8901 [0.8541, 0.9404] |
| offsets | 1024-near-51 | GCC | 0.9463 [0.9130, 0.9840] | 0.9582 [0.9134, 1.0118] |
| offsets | 1024-near-51 | Clang | 0.8152 [0.7836, 0.8476] | 0.8275 [0.7926, 0.8730] |
| offsets | 1024-packed-29 | Clang | 1.1857 [1.0975, 1.2847] | 1.1795 [1.1073, 1.2531] |
| offsets | 211-near-0 | GCC | 1.0848 [1.0550, 1.1160] | 1.1048 [1.0693, 1.1428] |
| offsets | 211-near-0 | Clang | 1.1833 [1.1461, 1.2204] | 1.2177 [1.1633, 1.2684] |
| offsets | 211-near-29 | Clang | 1.1480 [1.1050, 1.1934] | 1.1542 [1.1147, 1.1992] |
| offsets | 211-near-51 | GCC | 1.0741 [1.0416, 1.1056] | 1.0960 [1.0669, 1.1264] |
| offsets | 211-near-9 | GCC | 1.1294 [1.0891, 1.1636] | 1.1551 [1.1056, 1.2045] |
| offsets | 211-near-9 | Clang | 1.1464 [1.1217, 1.1761] | 1.1658 [1.1259, 1.2103] |
| offsets | 211-packed-0 | Prior Slop | 0.6559 [0.6341, 0.6799] | 0.6517 [0.6225, 0.6760] |
| offsets | 211-packed-0 | Clang | 0.9115 [0.8081, 0.9717] | 0.9386 [0.8975, 0.9784] |
| offsets | 211-packed-29 | Prior Slop | 0.9443 [0.9079, 0.9849] | 0.9648 [0.9269, 1.0214] |
| offsets | 211-packed-29 | GCC | 0.7760 [0.7440, 0.8147] | 0.8068 [0.7752, 0.8447] |
| offsets | 211-packed-29 | Clang | 1.4422 [1.3881, 1.5064] | 1.4268 [1.3437, 1.5109] |
| offsets | 211-packed-51 | Prior Slop | 0.6389 [0.6098, 0.6706] | 0.6644 [0.6274, 0.7033] |
| offsets | 211-packed-51 | GCC | 0.9180 [0.8695, 0.9764] | 0.9537 [0.9030, 1.0104] |
| offsets | 211-packed-51 | Clang | 0.5206 [0.4944, 0.5513] | 0.5442 [0.5062, 0.5829] |
| offsets | 211-spaced-0 | Clang | 1.0480 [1.0246, 1.0725] | 1.0672 [1.0412, 1.0985] |
| offsets | 723-near-0 | Prior Slop | 0.9816 [0.9455, 1.0131] | 0.9795 [0.9479, 1.0137] |
| offsets | 723-near-0 | GCC | 1.1312 [1.0769, 1.1763] | 1.1600 [1.1080, 1.2121] |
| offsets | 723-near-0 | Clang | 1.2656 [1.2262, 1.3090] | 1.2847 [1.2327, 1.3402] |
| offsets | 723-near-0 | Rust | 1.0414 [1.0100, 1.0722] | 1.0545 [1.0189, 1.0949] |
| offsets | 723-near-29 | Clang | 1.1040 [1.0472, 1.1735] | 1.1070 [1.0584, 1.1584] |
| offsets | 723-near-51 | GCC | 1.1109 [1.0569, 1.1641] | 1.1288 [1.0864, 1.1706] |
| offsets | 723-near-9 | GCC | 1.1448 [1.0870, 1.2062] | 1.1477 [1.1053, 1.1876] |
| offsets | 723-near-9 | Clang | 1.1352 [1.0961, 1.1911] | 1.1620 [1.1276, 1.1986] |
| offsets | 723-packed-29 | Clang | 1.2020 [1.1208, 1.2753] | 1.2420 [1.1746, 1.3168] |
| offsets | 723-spaced-0 | GCC | 1.0956 [1.0366, 1.1474] | 1.1280 [1.0693, 1.1738] |
| offsets | 723-spaced-0 | Clang | 1.2479 [1.2101, 1.2903] | 1.2631 [1.2154, 1.3120] |
| offsets | 723-spaced-29 | Clang | 1.0892 [1.0380, 1.1442] | 1.1057 [1.0489, 1.1649] |
| offsets | 723-spaced-51 | GCC | 1.1203 [1.0692, 1.1677] | 1.1316 [1.0936, 1.1719] |
| offsets | 723-spaced-9 | GCC | 1.1058 [1.0643, 1.1502] | 1.1531 [1.1034, 1.2155] |
| offsets | 723-spaced-9 | Clang | 1.1211 [1.0730, 1.1689] | 1.1667 [1.1157, 1.2269] |
| offsets | 865-near-0 | Prior Slop | 0.8370 [0.8092, 0.8704] | 0.8233 [0.7939, 0.8534] |
| offsets | 865-near-0 | Clang | 0.9831 [0.9445, 1.0235] | 0.9823 [0.9407, 1.0237] |
| offsets | 865-near-29 | Prior Slop | 0.8499 [0.8203, 0.8879] | 0.8295 [0.7939, 0.8694] |
| offsets | 865-near-29 | Clang | 0.9232 [0.8836, 0.9680] | 0.9300 [0.8886, 0.9801] |
| offsets | 865-packed-29 | Prior Slop | 0.8602 [0.8272, 0.8928] | 0.8866 [0.8315, 0.9440] |
| offsets | 865-packed-29 | Clang | 1.1698 [1.1163, 1.2366] | 1.2406 [1.1588, 1.3392] |
| offsets | 865-quiet-29 | Prior Slop | 1.0068 [0.9772, 1.0349] | 1.0221 [0.9932, 1.0523] |
| offsets | 865-quiet-29 | Clang | 0.9801 [0.9527, 1.0067] | 1.0029 [0.9700, 1.0382] |
| offsets | 865-spaced-29 | Prior Slop | 0.8188 [0.7831, 0.8532] | 0.8004 [0.7674, 0.8278] |
| offsets | 865-spaced-29 | Clang | 0.8984 [0.8542, 0.9412] | 0.8912 [0.8419, 0.9292] |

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

The comparison program grew by 200 bytes. The stripped cross-compiler grew by 192 bytes. The stripped native compiler remained the same file size despite 200 additional bytes in the text measurement. The prepared GCC C, Clang C and Rust comparison programs were 16,712, 16,736 and 526,920 bytes. File sizes exclude shared libraries. These three link libc dynamically. Metal Lang has no dynamic section. Compiler sizes use GNU `size` and `objcopy --strip-all` on the study builds. The integrated compiler reproduced all three timed Metal Lang programs byte for byte. Compilation speed, peak memory and energy remain unmeasured here.

## Measurement conditions

* Both schedules include 48 [moving windows](argument_windows.py), 16 [batches](argument_records.py), 32 [uneven widths](pair_edges.py), 32 [earlier distributions](group_records.py), 48 [wider inputs](range_records.py), 64 [changing positions](switch_records.py), 64 [matched offsets](offset_records.py) and 16 [field inputs](four_fields.py) in two modes. The archived labels `Kern` and `Prior` denote Metal Lang with the patch and Metal Lang 4e96a44. The external controls use GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0. [Tests](test_pairs.py) verify continuity of executables, inputs and replies. An independent byte loop checks the positions, order bytes and untouched gaps. Tests also compare the two sequences and replies across each set of four offsets. [Field probes](field_checks.py) add 128 requests per executable and mode.
* The [timer](measure.py) checked all 806,400 measured replies and 16,800 warmups. Each case used two schedules of five warmup blocks and 240 measured blocks. Each permutation of the five programs occurs twice after warmup. Prepared timing starts after input loading and includes synchronization. Whole-program timing includes startup, I/O and exit.
* The [estimator](two_fields.py) takes the outer limits of two simultaneous 95% bootstrap intervals. One resamples individual blocks, the other groups of six. Both intervals and both launch-order medians must agree on a direction in both schedules. The correction covers cases and peers within one study and schedule. It does not cover selection across studies, versions or pilots.
* The Core i9-14900HX ran on AC in the performance profile. Timed processes ran at low priority on CPU 10. The observer ran on CPU 6 alongside correctness work during part of the study. Across [1,102 sensor readings](history/short_masks/hosts.json) in 16 captures, per-capture medians ranged from 8.9% to 23.1% for system CPU use, 93 to 95 °C for package temperature and 39.5% to 45.0% for RAM use. CPU 10 had 100% median utilization in every capture. The busier SSD ranged from 0.4% to 9.3% active. The other SSD and discrete GPU had zero median activity.
* All 16 captures reported CPU pressure above 5% and rising throttle counters. I/O pressure exceeded 5% in 7 captures. The one-second observer used 2.92% to 3.82% of a core and saw minimum clock steps of 26 to 36 ns. Sampling can miss short processes. Access to processes was partial. Integrated GPU utilization, full energy measurements and wall power were unavailable. Private process traces remain on the measurement host.

## Evidence and replay

The [windows](history/short_masks/windows.json), [batches](history/short_masks/records.json), [uneven widths](history/short_masks/edges.json), [earlier distributions](history/short_masks/groups.json), [wider records](history/short_masks/ranges.json), [changes of position](history/short_masks/switches.json), [matched offsets](history/short_masks/offsets.json) and [fields](history/short_masks/fields.json) include all measured comparisons. Individual timings and warmups are available for [windows, batches and fields](history/short_masks/samples.xz), [uneven widths](history/short_masks/edges.xz), [earlier distributions](history/short_masks/groups.xz), [wider records](history/short_masks/ranges.xz), [changes of position](history/short_masks/switches.xz) and [matched offsets](history/short_masks/offsets.xz). The [receipts](history/short_masks/receipts.json) bind the sample hashes and executable sizes. Recompute expected replies, schedules, ratios, intervals and verdicts with Python, NumPy and the [offline replay](pair_replay.py).

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay --short-masks
python3 -B -m unittest evaluation.micro.test_pairs
```

For a new capture, start from the revision introducing this report on Linux x86-64. Set `CPU` to a logical CPU and leave another for observation. Use disk-backed storage. The study used nice level 15, idle I/O priority and CPU affinity 6,10 with CPU 10 selected for timing. Use available CPUs on the replication host. Compiler debug information can include absolute paths. Compare the produced programs and source changes.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/short_masks.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 4e96a44 | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/short_masks/measured.patch
git archive HEAD evaluation/micro/pair_replay.py evaluation/micro/offset_records.py | tar -xf - -C "$d/current"
make -j1 -C "$d/prior" slop slop-cross
make -j1 -C "$d/current" slop slop-cross
cd "$d/current"
out="$PWD/build/run"
prior="$d/prior/slop-cross"
python3 -B -m evaluation.micro.argument_windows "$out/windows-run" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.offset_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.switch_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.range_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.argument_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.field_checks "$out/fields"
python3 -B -m evaluation.micro.pair_edges "$out" --collect "$CPU"
python3 -B -m evaluation.micro.group_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.pair_replay --short-masks --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --short-masks --hosts "$out" > "$out/export/hosts.json"
```

To inspect one decision in the prepared program after capture, run the following in the study directory with Bash and QEMU for x86-64. Substitute another width and pattern in the packet call to repeat a case. The two `G` bytes admit the calculation and acknowledge its completion. In the translated blocks, subtract the ELF load base before checking offsets.

```sh
python3 -B - <<'PY'
from pathlib import Path
from evaluation.micro.switch_records import packet
item,reply = packet(769,"runs")
Path("build/input").write_bytes(item.packet)
Path("build/expected").write_bytes(reply)
PY
printf GG >build/go
env -i LC_ALL=C "$(command -v qemu-x86_64-static)" -cpu max -d exec,nochain,in_asm -D build/blocks.log \
    "$out/windows-run/prepared/Kern/program" byte_compare \
    <build/input >build/actual 3<build/go 4>build/markers
cmp build/expected build/actual
printf RD | cmp - build/markers
```

For the measured binary and this QEMU trace format, count the returns to the ordinary loop. The first translated block starts at the entry point. For `769-runs`, 32 samples, 26 inline outputs (including one retry) and 1,202 ordinary iterations account for all 1,260 answers.

```sh
python3 -B - "$out/windows-run/prepared/Kern/program" <<'PY'
from pathlib import Path
import re, struct, sys
from collections import Counter
log = Path("build/blocks.log").read_text().lower()
entry = struct.unpack_from("<Q", Path(sys.argv[1]).read_bytes(), 24)[0]
base = int(re.search(r"0x([0-9a-f]+):", log)[1], 16) - entry
visits = Counter(int(x, 16) - base for x in re.findall(
    r"trace \d+: .*?\[[0-9a-f]+/([0-9a-f]+)/", log))
print(visits[0x2563])
PY
```
