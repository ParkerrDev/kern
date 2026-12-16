# One row calculation for four SIMD lanes

**Metal Lang reduced median time by 3.4% to 14.3% on the 160 × 2,400 frame** against the previous SDK. On that frame the new build led the fastest of five other compiler outputs in seven of eight comparisons and tied once. A hand-edited AssemblyScript module still won four of those eight comparisons.

Across all six sizes, four engines and two SIMD modes, Metal Lang led the fastest source build 27 times, tied nine times and trailed 12 times. Including the hand-edited module changes the counts to 11 leads, 13 ties and 24 losses. These are local results for one shader on a machine under load.

## What changed

In the [ripple shader](../../docs/web/ripples.kn), four horizontally adjacent pixels have different x coordinates but the same y coordinate. Previously each row started by filling a vector with y. Metal Lang evaluated two vertical squares and a reciprocal multiplication in all four lanes. It then packed two halfwords together. Every lane held the same result.

The [compiler](../../src/wasm_lanes.s) can now evaluate these expressions with scalar i32 operations, pack the word and broadcast it once. The cached loop still adds two halfwords per pixel and uses the same SIMD intensity and color operations. The [probe](tiles.md) also tried limiting the size of the copies used for repeated rows. Those changes remain experimental.

The new path requires a paired lookup whose result reaches the color through a chain with no other row-dependent operands. The compiler accepts at most 24 scalar intermediates and limits the arithmetic to addition, subtraction, multiplication, bitwise operations and previously checked shifts. It follows aliases to the original local. Operands shared within the calculation can reuse that local. Operations needing other code, such as a comparison with a variable limit, keep the vector path.

A separate check can remove a vertical minimum on either vector path. If a loop computes rows 0 through 95, the bound in `min(y,b)` must be at least 95 for every one of those rows. Knowing only that it never exceeds 95 would permit an incorrect result for a smaller bound. A wide uniform or width below four still takes the scalar pixel path. Both paths check the entire output capacity before the first write.

The [Lean model](../../proofs/WasmChunks.lean) proves that lane-wise binary operations on uniform words have the same result as evaluating lane zero. It also proves the interval condition for dropping a minimum. The [division proofs](../../proofs/WasmDivision.lean) cover packed quotients and paired halfwords. These are arithmetic models. The [compiler tests](../../tests/wasm.mjs) check actual generated code against scalar pixels with aliases, shifted phases, signed limits, unequal clamps, a separate use of the row in the final color and expressions on both sides of the local limit.

## Against the previous SDK

The controls use the unmodified portable and relaxed binaries from [bd3e111](repeated.md). Each cell compares the medians from 36 measured blocks. Stable means that all four orders separately gave the same outcome as the pooled median. Within copy spread means the absolute gap was no larger than the difference between two instances of the new Metal Lang bytes.

| Frames | SIMD | Faster | Equal | Slower | Stable | Within copy spread |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| short | portable | 4 | 0 | 0 | 4 | 0 |
| strip | portable | 2 | 2 | 0 | 1 | 3 |
| tall | portable | 4 | 0 | 0 | 3 | 0 |
| scene | portable | 2 | 2 | 0 | 2 | 2 |
| wide | portable | 1 | 2 | 1 | 0 | 4 |
| first | portable | 2 | 1 | 1 | 0 | 2 |
| All | portable | 15 | 7 | 2 | 10 | 11 |
| short | relaxed | 3 | 1 | 0 | 3 | 1 |
| strip | relaxed | 2 | 1 | 1 | 2 | 3 |
| tall | relaxed | 4 | 0 | 0 | 3 | 0 |
| scene | relaxed | 2 | 2 | 0 | 2 | 2 |
| wide | relaxed | 0 | 2 | 2 | 1 | 3 |
| first | relaxed | 2 | 1 | 1 | 0 | 2 |
| All | relaxed | 13 | 7 | 4 | 11 | 11 |

The new build was faster in 28 comparisons, tied in 14 and slower in six. Only 21 of the 48 outcomes held in all four orders. In 22 cases the gap was within the spread between identical instances.

On the 8 × 1,024 frame Metal Lang won 260 of 288 paired blocks against the prior SDK. The longest strip has just as many computed rows but spends much of its time copying output. In relaxed mode on Node the new module won 29 of 36 paired blocks there, yet its pooled median was 1.0% slower. The gap was smaller than the difference between two instances of the same bytes.

On the wide frame the relaxed Node build was 0.9% slower and lost 32 of 36 blocks. That regression held in all four orders. The portable WebKit median rose 2.9%, within the copy spread. At 960 × 400, the Node and Chromium medians fell by 1.1% to 1.5% in both modes. Firefox and WebKit tied their respective controls.

## Against the other compilers

The [builder](broadcast.py) recompiles the [same sources](repeated.py) for C, C++, Rust, Zig and AssemblyScript. Every peer must reproduce its prior Wasm hash. Hoisted AS uses a hand-edited AssemblyScript module and has its own row. C and C++ have identical bytes in each mode and remain separate instances. The fastest source compares Metal Lang with the lowest median among the five peer compiler outputs.

| SIMD | Peer | Slop faster | Equal | Slop slower |
| --- | --- | ---: | ---: | ---: |
| portable | Fastest source | 12 | 5 | 7 |
| portable | Hoisted AS | 7 | 7 | 10 |
| portable | Fastest including hoisted AS | 2 | 7 | 15 |
| relaxed | Fastest source | 15 | 4 | 5 |
| relaxed | Hoisted AS | 13 | 6 | 5 |
| relaxed | Fastest including hoisted AS | 9 | 6 | 9 |

| SIMD | Same result in all four orders | Gap no larger than copy spread |
| --- | --- | ---: |
| portable | 12 | 7 |
| relaxed | 14 | 7 |

At 8 × 1,024 Rust was faster in portable mode in Node and Chromium. Relaxed Metal Lang led Rust in Node and trailed it in Chromium. Zig led in Firefox's relaxed mode. WebKit favored Metal Lang in both. On the 374 × 1,025 frame Metal Lang failed to beat the fastest implementation including Hoisted AS in any of the eight comparisons, with one tie and seven losses.

## Portable SIMD

Time is in milliseconds per frame. Paired counts always give the number of blocks in which Metal Lang was faster, equal or slower, in that order. The comparison uses the full precision of each observation before rounding for display.

| Frame | Engine | Prior | Slop | Time change | Paired | Stable | Within copy spread |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| short | node | 0.005461 | 0.005327 | -2.5% | 31/0/5 | yes | no |
| short | chromium | 0.005542 | 0.005383 | -2.9% | 30/0/6 | yes | no |
| short | firefox | 0.005859 | 0.004883 | -16.7% | 36/0/0 | yes | no |
| short | webkit | 0.007080 | 0.004761 | -32.8% | 36/0/0 | yes | no |
| strip | node | 0.048433 | 0.048171 | -0.5% | 24/0/12 | no | no |
| strip | chromium | 0.048125 | 0.048125 | under 0.001% faster | 20/5/11 | no | yes |
| strip | firefox | 0.050000 | 0.050000 | equal | 15/18/3 | yes | yes |
| strip | webkit | 0.050000 | 0.050000 | equal | 25/8/3 | no | yes |
| tall | node | 0.063882 | 0.060835 | -4.8% | 34/0/2 | yes | no |
| tall | chromium | 0.061667 | 0.058958 | -4.4% | 36/0/0 | yes | no |
| tall | firefox | 0.062500 | 0.058333 | -6.7% | 26/8/2 | yes | no |
| tall | webkit | 0.075000 | 0.070833 | -5.6% | 22/9/5 | no | no |
| scene | node | 0.072869 | 0.071976 | -1.2% | 35/0/1 | yes | no |
| scene | chromium | 0.072917 | 0.072083 | -1.1% | 34/1/1 | yes | no |
| scene | firefox | 0.075000 | 0.075000 | equal | 18/13/5 | no | yes |
| scene | webkit | 0.104167 | 0.104167 | equal | 12/6/18 | no | yes |
| wide | node | 0.055204 | 0.055071 | -0.2% | 15/0/21 | no | yes |
| wide | chromium | 0.054167 | 0.054167 | equal | 13/4/19 | no | yes |
| wide | firefox | 0.054167 | 0.054167 | equal | 12/12/12 | no | yes |
| wide | webkit | 0.070833 | 0.072917 | +2.9% | 17/1/18 | no | yes |
| first | node | 0.093845 | 0.093403 | -0.5% | 21/0/15 | no | no |
| first | chromium | 0.094375 | 0.093750 | -0.7% | 17/1/18 | no | yes |
| first | firefox | 0.095833 | 0.095833 | equal | 19/12/5 | no | yes |
| first | webkit | 0.114583 | 0.116667 | +1.8% | 18/0/18 | no | no |

### Median time for each build

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short | node | 0.005327 | 0.006440 | 0.006431 | 0.005202 | 0.005684 | 0.006358 | 0.005340 | 0.005322 |
| short | chromium | 0.005383 | 0.006470 | 0.006470 | 0.005151 | 0.005957 | 0.005957 | 0.005811 | 0.005371 |
| short | firefox | 0.004883 | 0.005615 | 0.005371 | 0.005371 | 0.004883 | 0.004883 | 0.004639 | 0.004883 |
| short | webkit | 0.004761 | 0.006226 | 0.006348 | 0.005371 | 0.006348 | 0.006348 | 0.006348 | 0.004883 |
| strip | node | 0.048171 | 0.049599 | 0.050112 | 0.048449 | 0.048879 | 0.049629 | 0.047877 | 0.048261 |
| strip | chromium | 0.048125 | 0.049167 | 0.049375 | 0.047917 | 0.048750 | 0.048333 | 0.048333 | 0.048333 |
| strip | firefox | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 |
| strip | webkit | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 |
| tall | node | 0.060835 | 0.070700 | 0.070655 | 0.071101 | 0.069792 | 0.100427 | 0.060118 | 0.061287 |
| tall | chromium | 0.058958 | 0.067917 | 0.067500 | 0.067917 | 0.067917 | 0.068333 | 0.057917 | 0.059167 |
| tall | firefox | 0.058333 | 0.062500 | 0.062500 | 0.066667 | 0.062500 | 0.062500 | 0.058333 | 0.058333 |
| tall | webkit | 0.070833 | 0.072917 | 0.072917 | 0.070833 | 0.075000 | 0.075000 | 0.075000 | 0.070833 |
| scene | node | 0.071976 | 0.097864 | 0.097870 | 0.099078 | 0.096397 | 0.166556 | 0.071510 | 0.072027 |
| scene | chromium | 0.072083 | 0.097500 | 0.097500 | 0.098750 | 0.096250 | 0.100417 | 0.071667 | 0.072083 |
| scene | firefox | 0.075000 | 0.079167 | 0.079167 | 0.083333 | 0.079167 | 0.075000 | 0.075000 | 0.070833 |
| scene | webkit | 0.104167 | 0.112500 | 0.112500 | 0.106250 | 0.112500 | 0.102083 | 0.108333 | 0.104167 |
| wide | node | 0.055071 | 0.067750 | 0.068107 | 0.068326 | 0.068303 | 0.096805 | 0.055828 | 0.055712 |
| wide | chromium | 0.054167 | 0.065417 | 0.065833 | 0.067917 | 0.065000 | 0.066458 | 0.054167 | 0.054583 |
| wide | firefox | 0.054167 | 0.058333 | 0.058333 | 0.058333 | 0.058333 | 0.056250 | 0.054167 | 0.054167 |
| wide | webkit | 0.072917 | 0.072917 | 0.070833 | 0.087500 | 0.072917 | 0.068750 | 0.066667 | 0.077083 |
| first | node | 0.093403 | 0.114537 | 0.114925 | 0.112912 | 0.111874 | 0.184516 | 0.086073 | 0.093725 |
| first | chromium | 0.093750 | 0.114375 | 0.114375 | 0.111042 | 0.110208 | 0.118125 | 0.086458 | 0.094583 |
| first | firefox | 0.095833 | 0.091667 | 0.091667 | 0.100000 | 0.091667 | 0.091667 | 0.087500 | 0.095833 |
| first | webkit | 0.116667 | 0.120833 | 0.122917 | 0.114583 | 0.118750 | 0.116667 | 0.116667 | 0.116667 |

### Paired blocks against each build

| Frame | Engine | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short | node | 36/0/0 | 36/0/0 | 8/0/28 | 35/0/1 | 36/0/0 | 27/0/9 | 15/0/21 |
| short | chromium | 35/0/1 | 35/0/1 | 3/0/33 | 34/1/1 | 36/0/0 | 33/0/3 | 15/2/19 |
| short | firefox | 35/0/1 | 35/0/1 | 34/1/1 | 9/17/10 | 8/10/18 | 1/4/31 | 9/12/15 |
| short | webkit | 36/0/0 | 36/0/0 | 21/13/2 | 36/0/0 | 36/0/0 | 20/0/16 | 18/0/18 |
| strip | node | 32/0/4 | 34/0/2 | 20/0/16 | 31/0/5 | 34/0/2 | 20/0/16 | 16/0/20 |
| strip | chromium | 35/0/1 | 35/0/1 | 17/3/16 | 30/2/4 | 23/3/10 | 27/1/8 | 19/6/11 |
| strip | firefox | 12/19/5 | 12/18/6 | 10/21/5 | 7/20/9 | 9/16/11 | 13/10/13 | 7/19/10 |
| strip | webkit | 15/18/3 | 18/15/3 | 14/19/3 | 15/18/3 | 16/15/5 | 12/21/3 | 11/20/5 |
| tall | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 3/0/33 | 19/0/17 |
| tall | chromium | 36/0/0 | 36/0/0 | 35/0/1 | 36/0/0 | 36/0/0 | 5/1/30 | 18/6/12 |
| tall | firefox | 24/11/1 | 26/9/1 | 34/2/0 | 23/12/1 | 23/11/2 | 11/15/10 | 9/20/7 |
| tall | webkit | 14/20/2 | 17/15/4 | 11/21/4 | 18/13/5 | 15/14/7 | 19/0/17 | 18/2/16 |
| scene | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 4/0/32 | 22/0/14 |
| scene | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 5/3/28 | 20/3/13 |
| scene | firefox | 34/2/0 | 33/3/0 | 35/1/0 | 30/5/1 | 19/15/2 | 8/22/6 | 7/19/10 |
| scene | webkit | 18/4/14 | 19/2/15 | 16/3/17 | 18/1/17 | 9/11/16 | 18/0/18 | 18/1/17 |
| wide | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 23/0/13 | 24/0/12 |
| wide | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 15/8/13 | 17/5/14 |
| wide | firefox | 27/5/4 | 23/7/6 | 29/5/2 | 26/5/5 | 17/15/4 | 22/8/6 | 11/13/12 |
| wide | webkit | 6/14/16 | 3/13/20 | 36/0/0 | 5/19/12 | 2/13/21 | 13/6/17 | 18/1/17 |
| first | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 2/0/34 | 21/0/15 |
| first | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 35/0/1 | 36/0/0 | 0/0/36 | 22/2/12 |
| first | firefox | 8/5/23 | 6/11/19 | 26/8/2 | 7/7/22 | 5/12/19 | 0/5/31 | 13/11/12 |
| first | webkit | 18/13/5 | 26/6/4 | 8/14/14 | 19/6/11 | 12/16/8 | 18/1/17 | 17/1/18 |

## Relaxed SIMD

| Frame | Engine | Prior | Slop | Time change | Paired | Stable | Within copy spread |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| short | node | 0.005241 | 0.004804 | -8.3% | 34/0/2 | yes | no |
| short | chromium | 0.005408 | 0.004834 | -10.6% | 36/0/0 | yes | no |
| short | firefox | 0.005371 | 0.005371 | equal | 21/12/3 | no | yes |
| short | webkit | 0.006348 | 0.004761 | -25.0% | 36/0/0 | yes | no |
| strip | node | 0.047756 | 0.048218 | +1.0% | 29/0/7 | no | yes |
| strip | chromium | 0.048333 | 0.047083 | -2.6% | 30/2/4 | yes | no |
| strip | firefox | 0.050000 | 0.050000 | equal | 15/14/7 | yes | yes |
| strip | webkit | 0.050000 | 0.047917 | -4.2% | 20/15/1 | no | yes |
| tall | node | 0.056940 | 0.054838 | -3.7% | 33/0/3 | yes | no |
| tall | chromium | 0.055208 | 0.053333 | -3.4% | 35/0/1 | yes | no |
| tall | firefox | 0.058333 | 0.050000 | -14.3% | 26/8/2 | no | no |
| tall | webkit | 0.075000 | 0.070833 | -5.6% | 27/9/0 | yes | no |
| scene | node | 0.057400 | 0.056523 | -1.5% | 35/0/1 | yes | no |
| scene | chromium | 0.057500 | 0.056667 | -1.4% | 31/2/3 | yes | no |
| scene | firefox | 0.058333 | 0.058333 | equal | 15/14/7 | no | yes |
| scene | webkit | 0.108333 | 0.108333 | equal | 15/17/4 | no | yes |
| wide | node | 0.048779 | 0.049238 | +0.9% | 4/0/32 | yes | no |
| wide | chromium | 0.047500 | 0.047917 | +0.9% | 6/5/25 | no | yes |
| wide | firefox | 0.045833 | 0.045833 | equal | 14/10/12 | no | yes |
| wide | webkit | 0.070833 | 0.070833 | equal | 15/9/12 | no | yes |
| first | node | 0.079963 | 0.079334 | -0.8% | 25/0/11 | no | no |
| first | chromium | 0.078750 | 0.079375 | +0.8% | 21/2/13 | no | no |
| first | firefox | 0.083333 | 0.081250 | -2.5% | 16/10/10 | no | yes |
| first | webkit | 0.116667 | 0.116667 | equal | 13/8/15 | no | yes |

### Median time for each build

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short | node | 0.004804 | 0.006432 | 0.006427 | 0.004928 | 0.005844 | 0.006672 | 0.005059 | 0.004805 |
| short | chromium | 0.004834 | 0.006995 | 0.007068 | 0.004687 | 0.005713 | 0.005908 | 0.005444 | 0.004858 |
| short | firefox | 0.005371 | 0.005127 | 0.005371 | 0.005371 | 0.004639 | 0.005371 | 0.005371 | 0.005371 |
| short | webkit | 0.004761 | 0.006714 | 0.006836 | 0.005493 | 0.005493 | 0.006592 | 0.006348 | 0.004639 |
| strip | node | 0.048218 | 0.049938 | 0.049843 | 0.047490 | 0.048882 | 0.050444 | 0.048507 | 0.047332 |
| strip | chromium | 0.047083 | 0.049375 | 0.049583 | 0.046667 | 0.048125 | 0.048750 | 0.048125 | 0.046667 |
| strip | firefox | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 |
| strip | webkit | 0.047917 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.045833 |
| tall | node | 0.054838 | 0.069292 | 0.067813 | 0.069851 | 0.068558 | 0.120666 | 0.053589 | 0.054372 |
| tall | chromium | 0.053333 | 0.066458 | 0.066875 | 0.067500 | 0.066875 | 0.066250 | 0.051667 | 0.052917 |
| tall | firefox | 0.050000 | 0.058333 | 0.058333 | 0.062500 | 0.058333 | 0.058333 | 0.054167 | 0.054167 |
| tall | webkit | 0.070833 | 0.075000 | 0.075000 | 0.075000 | 0.075000 | 0.075000 | 0.075000 | 0.070833 |
| scene | node | 0.056523 | 0.098577 | 0.098611 | 0.099210 | 0.097713 | 0.213120 | 0.056832 | 0.056539 |
| scene | chromium | 0.056667 | 0.097500 | 0.097500 | 0.100833 | 0.097500 | 0.095833 | 0.056667 | 0.056667 |
| scene | firefox | 0.058333 | 0.070833 | 0.066667 | 0.075000 | 0.075000 | 0.070833 | 0.058333 | 0.058333 |
| scene | webkit | 0.108333 | 0.108333 | 0.112500 | 0.108333 | 0.112500 | 0.108333 | 0.108333 | 0.108333 |
| wide | node | 0.049238 | 0.068604 | 0.068386 | 0.068743 | 0.068195 | 0.116467 | 0.050076 | 0.049021 |
| wide | chromium | 0.047917 | 0.065625 | 0.065833 | 0.067292 | 0.065833 | 0.063958 | 0.048333 | 0.048542 |
| wide | firefox | 0.045833 | 0.054167 | 0.054167 | 0.058333 | 0.054167 | 0.054167 | 0.050000 | 0.045833 |
| wide | webkit | 0.070833 | 0.070833 | 0.075000 | 0.079167 | 0.075000 | 0.070833 | 0.070833 | 0.070833 |
| first | node | 0.079334 | 0.114383 | 0.113566 | 0.111777 | 0.110931 | 0.226014 | 0.073131 | 0.078799 |
| first | chromium | 0.079375 | 0.113958 | 0.113750 | 0.111042 | 0.111667 | 0.110625 | 0.072500 | 0.079583 |
| first | firefox | 0.081250 | 0.079167 | 0.079167 | 0.095833 | 0.083333 | 0.083333 | 0.070833 | 0.079167 |
| first | webkit | 0.116667 | 0.120833 | 0.125000 | 0.120833 | 0.120833 | 0.116667 | 0.118750 | 0.116667 |

### Paired blocks against each build

| Frame | Engine | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short | node | 36/0/0 | 36/0/0 | 32/0/4 | 36/0/0 | 36/0/0 | 34/0/2 | 20/0/16 |
| short | chromium | 36/0/0 | 36/0/0 | 5/0/31 | 36/0/0 | 36/0/0 | 36/0/0 | 15/5/16 |
| short | firefox | 9/10/17 | 7/19/10 | 10/16/10 | 3/3/30 | 20/14/2 | 20/12/4 | 10/12/14 |
| short | webkit | 36/0/0 | 36/0/0 | 36/0/0 | 35/1/0 | 36/0/0 | 36/0/0 | 18/0/18 |
| strip | node | 35/0/1 | 34/0/2 | 25/0/11 | 32/0/4 | 34/0/2 | 27/0/9 | 16/0/20 |
| strip | chromium | 35/1/0 | 35/1/0 | 11/7/18 | 33/1/2 | 33/1/2 | 28/1/7 | 12/9/15 |
| strip | firefox | 13/15/8 | 10/17/9 | 10/18/8 | 8/17/11 | 8/15/13 | 14/12/10 | 13/10/13 |
| strip | webkit | 22/12/2 | 19/16/1 | 12/21/3 | 15/14/7 | 19/14/3 | 16/17/3 | 7/19/10 |
| tall | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 6/0/30 | 11/0/25 |
| tall | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 5/0/31 | 14/4/18 |
| tall | firefox | 29/6/1 | 28/7/1 | 35/0/1 | 31/4/1 | 35/1/0 | 31/4/1 | 15/14/7 |
| tall | webkit | 18/16/2 | 19/14/3 | 15/18/3 | 18/15/3 | 12/21/3 | 14/15/7 | 10/21/5 |
| scene | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 33/0/3 | 18/0/18 |
| scene | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 18/4/14 | 15/10/11 |
| scene | firefox | 34/1/1 | 34/1/1 | 35/0/1 | 35/0/1 | 35/0/1 | 11/16/9 | 12/13/11 |
| scene | webkit | 17/13/6 | 26/9/1 | 10/17/9 | 20/9/7 | 10/17/9 | 8/14/14 | 9/17/10 |
| wide | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 27/0/9 | 13/0/23 |
| wide | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 22/7/7 | 19/4/13 |
| wide | firefox | 23/9/4 | 23/10/3 | 32/0/4 | 30/2/4 | 28/4/4 | 17/9/10 | 11/11/14 |
| wide | webkit | 7/25/4 | 27/9/0 | 36/0/0 | 19/8/9 | 14/10/12 | 6/18/12 | 14/15/7 |
| first | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 3/0/33 | 18/0/18 |
| first | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 3/0/33 | 10/5/21 |
| first | firefox | 3/14/19 | 6/11/19 | 35/0/1 | 24/11/1 | 19/11/6 | 0/2/34 | 10/11/15 |
| first | webkit | 20/12/4 | 34/1/1 | 25/9/2 | 17/4/15 | 17/4/15 | 15/11/10 | 18/3/15 |

## Generated code

The portable Rust source calculates the vertical terms separately from its cache. Its Wasm compiler assembly and V8 optimized code show scalar squares and two broadcasts in the row loop. In Metal Lang's previous cached loop V8 used a signed vector minimum and three `vpmulld` instructions. In the new code it uses three `imull` instructions, combines the halves with `orl` and broadcasts the result with `vmovd` and `vpshufd`. WebKit also lowered the reciprocal multiply to a scalar multiply by 2,731. The new Metal Lang loop still moves the frame center and phase from vector registers to integer registers on each row in the V8 capture. The [probe](tiles.md) extracted them outside the loop.

Both Metal Lang modules shrank by 49 Wasm bytes. Compressed sizes rose. Portable grew from 1,354 to 1,394 bytes with gzip and relaxed grew from 1,364 to 1,408. The SDK zip, including the updated guide and offline demo, grew from 313,313 to 313,523 bytes. V8's optimized functions shrank by 340 bytes in portable mode and 388 in relaxed mode. The [size captures](history/broadcast/tiers.json) cover defined functions in runs separate from timing. Optimized byte counts include cold paths and cannot establish why a particular run was faster.

| Build | Wasm bytes | V8 Liftoff bytes | V8 TurboFan bytes |
| --- | ---: | ---: | ---: |
| Slop portable | 2617 | 6796 | 8980 |
| C portable | 4193 | 9360 | 16260 |
| C++ portable | 4193 | 9360 | 16260 |
| Rust portable | 4003 | 9224 | 9476 |
| Zig portable | 3876 | 9336 | 10624 |
| AssemblyScript portable | 2496 | 4452 | 6984 |
| Slop relaxed | 2630 | 6828 | 8948 |
| C relaxed | 4220 | 9408 | 16388 |
| C++ relaxed | 4220 | 9408 | 16388 |
| Rust relaxed | 4015 | 9268 | 9540 |
| Zig relaxed | 3903 | 9384 | 10752 |
| AssemblyScript relaxed | 2523 | 4528 | 7176 |
| Hoisted portable | 2251 | 4452 | 7508 |
| Hoisted relaxed | 2278 | 4488 | 7636 |
| Prior portable | 2666 | 6904 | 9320 |
| Prior relaxed | 2679 | 6940 | 9336 |

## Limits and reproduction

| Frame | Width | Height | Rows computed | Rows copied | Calls per block |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Short](history/broadcast/short.json) | 8 | 1,024 | 1,024 | 0 | 4,096 |
| [Strip](history/broadcast/strip.json) | 8 | 48,000 | 1,024 | 46,976 | 240 |
| [Tall](history/broadcast/tall.json) | 160 | 2,400 | 1,024 | 1,376 | 240 |
| [Scene](history/broadcast/scene.json) | 960 | 400 | 400 | 0 | 240 |
| [Wide](history/broadcast/wide.json) | 2,400 | 160 | 160 | 0 | 240 |
| [First](history/broadcast/first.json) | 374 | 1,025 | 1,024 | 1 | 240 |

Each block includes all 18 instances. The [driver](pixels.js) with [extra checks](repeated.py) verifies 20 boundary frames and two oversized requests per instance before timing. It varies inputs between blocks, verifies the final output against an independent scalar calculation and checks unused memory outside the timed calls. Four schedules cross creation order with both directions of a seeded shuffle. Each uses three warmup and nine measured blocks. The six sizes and four engines give 864 measured blocks. The first observations for two sizes are reported separately below.

Tests used CPU 27 of one Linux x86-64 host with Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. All six runs recorded CPU pressure and throttling. All except Strip also recorded I/O pressure. Separate compiler checks ran on CPU 26 during part of Strip. Browser timer resolution limits small differences. Each timed block includes entry calls and rendering into resident memory. Compilation, presentation, other devices and other shaders remain unmeasured here. Independent acceptance has not run.

Use the [web tools](README.md#reproduce) at this report's commit. Select an available CPU and a new output directory. Generated source and compiler assembly stay in `build/web-bench/repeated`. Wasm, disassembly, both V8 tiers and optimized WebKit code stay in `build/web-bench/broadcast`.

```sh
make -j1 slop
mkdir -p build
git show 581ba1a:docs/downloads/slop-web.zip > build/previous-frames.zip
git show 5379aca:docs/downloads/slop-web.zip > build/stack-reference.zip
git show 8a276e7:docs/downloads/slop-web.zip > build/radii-reference.zip
git show bd3e111:docs/downloads/slop-web.zip > build/repeated-reference.zip
python3 bench/web/broadcast_report.py
python3 bench/web/test_broadcast.py
python3 bench/web/halfwords_codegen.py --broadcast
cmp build/web-bench/broadcast/tiers.json bench/web/history/broadcast/tiers.json
python3 bench/web/broadcast.py --cpu 27 --output build/broadcast-trial
python3 bench/web/broadcast_report.py --input build/broadcast-trial
```

### Initial observations for Wide and First

The timing driver records source hashes after each frame size. Three parameter names in an assembler macro changed during the original run, after compilation. The [initial Wide](history/broadcast/initial/wide.json) and [initial First](history/broadcast/initial/first.json) files recorded that intermediate source. All 18 Wasm hashes stayed identical. The two source versions also produced byte-identical Metal Lang and cross-compiler executables locally.

The main tables use new runs of both sizes after restoring the original spelling, so all six records have the same source hashes. The 288 original blocks remain separate. These are their median milliseconds per frame. The [checker](broadcast_report.py) verifies both sets, including the recorded source difference.

| Frame | Engine | SIMD | Prior | Slop | Fastest source | Hoisted AS | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| wide | node | portable | 0.052949 | 0.053169 | 0.065155 | 0.053244 | 0.053203 |
| wide | node | relaxed | 0.046645 | 0.047257 | 0.065417 | 0.047795 | 0.047256 |
| wide | chromium | portable | 0.053750 | 0.053750 | 0.065000 | 0.053750 | 0.053750 |
| wide | chromium | relaxed | 0.047500 | 0.047917 | 0.063750 | 0.047917 | 0.047500 |
| wide | firefox | portable | 0.054167 | 0.054167 | 0.054167 | 0.054167 | 0.054167 |
| wide | firefox | relaxed | 0.045833 | 0.045833 | 0.050000 | 0.050000 | 0.045833 |
| wide | webkit | portable | 0.070833 | 0.075000 | 0.070833 | 0.066667 | 0.075000 |
| wide | webkit | relaxed | 0.072917 | 0.070833 | 0.070833 | 0.070833 | 0.070833 |
| first | node | portable | 0.089504 | 0.089261 | 0.106482 | 0.082002 | 0.089779 |
| first | node | relaxed | 0.075912 | 0.075722 | 0.105771 | 0.068947 | 0.076063 |
| first | chromium | portable | 0.089167 | 0.089583 | 0.105833 | 0.082500 | 0.090000 |
| first | chromium | relaxed | 0.075625 | 0.075000 | 0.104583 | 0.069583 | 0.075417 |
| first | firefox | portable | 0.091667 | 0.091667 | 0.087500 | 0.087500 | 0.091667 |
| first | firefox | relaxed | 0.079167 | 0.079167 | 0.075000 | 0.070833 | 0.079167 |
| first | webkit | portable | 0.116667 | 0.116667 | 0.112500 | 0.116667 | 0.116667 |
| first | webkit | relaxed | 0.116667 | 0.116667 | 0.116667 | 0.116667 | 0.116667 |

The wide portable WebKit median was 5.9% slower than the previous SDK in the first run and 2.9% slower in the repeat. Relaxed WebKit went from 2.9% faster to a tie. The first observation on the 374 × 1,025 frame also had one tie and seven losses against the fastest implementation including the hand-edited control.

The [diff](history/broadcast/initial/parameters.diff) reconstructs the intermediate file in the build directory. To check its hash and compare compiler bytes without changing the checkout, run the following from the repository root.

```sh
make -j1 metallang metallang-cross
study=$(mktemp -d build/row-compare.XXXXXXXX)
cp -R src "$study/"
ln -s "$PWD/native" "$study/native"
mkdir "$study/build"
cp build/arm-templates.bin "$study/build/"
cp bench/web/history/broadcast/initial/parameters.diff "$study/"
(
  cd "$study"
  for version in original renamed
  do
    if test "$version" = renamed
    then
      patch -s -p1 < parameters.diff
    fi
    sha256sum src/wasm_simd.s
    as --64 -g src/kern.s -o host.o
    ld -z noexecstack host.o -o "$version"
    as --64 -g --defsym ENABLE_ARM=1 src/kern.s -o cross.o
    ld -z noexecstack cross.o -o "$version-cross"
  done
  cmp original renamed
  cmp original-cross renamed-cross
)
```

### A separate compilation limit

An attempt to test the local limit with [25 nested XOR operations](row-limit.kn) returned `E38 solver returned unknown or malformed evidence` under concurrent load. An isolated replay succeeded and the resulting module passed `wasm-validate`. The failure was intermittent. This input was never a timed competitor. The automated boundary tests use additions to reach 24 and 25 intermediates without relying on that solver result.

```sh
./metallang build bench/web/row-limit.kn --target wasm32 --batch -o build/row-limit.wasm
```
