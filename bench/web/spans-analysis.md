# What changed in the renderer

The [earlier study](README.md#constant-span-results) includes two pairs of modules. The older Kern and AssemblyScript loops compute the color for every column. The current implementations use the last computed color to finish long rows. All measurements use the same [shader](../../docs/web/ripples.kn) or an independent implementation of its formula.

## Declared interfaces

REA 6.9.0 with WABT 1.0.42 validated seven distinct modules from the [timed builds](spans-panorama-forward.json). None imported host functions or memory. C and C++ produced identical bytes. The IDs refer to the original local inspections. Use the SHA-256 column to match a fresh build.

| Module | Bytes | Exports | SHA-256 | Inspection ID |
| --- | ---: | ---: | --- | --- |
| Kern SIMD | 2148 | 4 | `97d75ececcdce207f6af9e9a7ca94067a2ff60b2477481f79cfe65652886d876` | `ev_c3494b49bce3b8bab8d98fedce4cb43a67deb8297a53b9e212bb1459b68748a4` |
| 2ecd748 | 2006 | 4 | `246a1ee9b25b91491b2d3643bf8313d9acd544046e35d22a7c17fc0fb55cd6de` | `ev_990d649b14fa1ff5dee262b3807157b7f1b9e55e2edcefcca8108b9bf8b1df4a` |
| C | 3247 | 2 | `60fb8e4b94df57599480854c5c2599a670bea39679afd2188a4aecd3ee615e9d` | `ev_4543232c3e1ed5321aff644586ea1fd5610e521bd839879cdd05abd62dd0bae3` |
| Rust | 2741 | 2 | `bb640ab91159d90ba9843ebab5066dfb3d15f4badd883e0a0060c94fe729e5c1` | `ev_49ac1abc738835656e870b98e5a48d6f1320b35ea59acacbcae9720a79dd2e2c` |
| Zig | 3397 | 2 | `3e6c278375dfb089e532c38422ed861d848b4545daa1087cd1caafec9c28acf1` | `ev_ec9038e5440bb11401cd46d3ad03ab564c9c0300cd47b7e9dae61b792a0c8ee2` |
| AssemblyScript | 2019 | 2 | `7da304ac6d2e44307a6d5604b084dd56c1d7e37a7aca7b41824af84028d6c455` | `ev_4d2d8fbbf89fc19ff09ccf3701a8b4e14bd39ae191d36fa550ecca3dc7e196a6` |
| Column AS | 1681 | 2 | `fec685f3938cbfdbdf1bf1049a8ad1b9810161ddcd401711df9ca85bb511391f` | `ev_5b6f938fa372a7cd305e63b33da72361712b0c072ccee250b287d92fc28d090d` |

REA compared both imports and exports within each pair. It found four unchanged entries in Kern (`main`, `memory`, `map`, `render`) and two in AssemblyScript (`memory`, `frame`). Both comparisons reported zero additions, removals, changes or unknowns. These are static declarations. The [frame harness](pixels.js) checks actual outputs separately.

- Kern comparison `ev_36e5885c7a7b2d6fa5f65a8faa47d0dee47521f39089daf90e1a7a1a32fb7fab`
- AssemblyScript comparison `ev_d6317eab519a04a955c1d710c3e1ccfb3952df511746f2812b84b4839952e849`

## Instructions

In Kern, Wasm byte offset `0x7a0` selects lane 3 of the final group. The loop stores the broadcast color at `0x7c7`, `0x7cf`, `0x7d7` and `0x7df`. The last store at `0x817` ends exactly on the row boundary. In [AssemblyScript](spans.ts), the first corresponding extraction occurs at `0x327` and the four stores at `0x342` through `0x35a`. Offsets refer to the original Wasm files.

In the captured optimized x86-64 code, V8 and WebKit both store four vectors with displacements of 0, 16, 32 and 48 bytes in the main fill loop. In V8, Kern and AssemblyScript use `vpextrd`, `vmovd` and `vpshufd` to copy lane 3 across the vector. The [C](spans.c) and [Zig](spans.zig) compiler assembly uses an `i8x16.shuffle` of bytes 12 through 15, repeated four times. V8 emits a single `vpshufd` with immediate 255 for that broadcast. This setup occurs once per filled row. The [Rust implementation](../rust/examples/spans.rs) uses a checked split and slice fill. Its Wasm includes a vector store in the fill loop at `0x663`.

For the 960 × 400 case, Kern skips the fill. In the V8 dump, the cached loop in both Kern builds uses two vector loads, two unsigned saturating subtractions and a single packed store per group. The new width check (`cmp rax,0x404`) occurs after the loop branch. WebKit's cached loops also retain the same vector arithmetic sequence. This narrows the search for the small regressions on that shape. The captures do not show additional color arithmetic in that loop.

The instruction dumps establish what each compiler emitted in separate diagnostic runs. They cannot establish the exact tier executing in each timed block or attribute a timing difference to one instruction. Firefox machine code and other host architectures remain unexamined here.

## Reproduce

Run `python3 bench/web/pixels.py --build` and `python3 bench/web/columns_webkit.py --spans` from the repository root with the [benchmark prerequisites](README.md). Inspect the Wasm files, `.dis` offsets, compiler assembly where available, V8 `.asm` and WebKit `.webkit.asm` files in `build/web-bench/spans/`. WebKit needs a build with optimized disassembly enabled.

To repeat an interface check, run `REA_WABT_BIN_DIRECTORY=/usr/bin rea inspect-wasm-artifact FILE --json` for each file with the appropriate WABT location. Save the two complete records under the keys `left` and `right` in one JSON object, set `scope` to `both`, then run `rea compare-wasm-interfaces INPUT.json --json`. No Wasm execution is needed for this static comparison.

## Compiled paired lanes

In the [current benchmark](README.md#paired-lane-results), all six new binaries contain a standard byte swizzle and a signed halfword dot product. The [Kern compiler](../../src/wasm_lanes.s) packs both column values in one word. Its cache uses a single output row and permits widths up to 32,768. The hand-written peers use the same limit. The [pilot](#pairing-the-two-ring-calculations) used the earlier limit so that the number of direct rows stayed fixed across variants.

| Implementation | Swizzle offset | Dot offset |
| --- | ---: | ---: |
| Kern | `0x646` | `0x64a` |
| [AssemblyScript](lanes.ts) | `0x2c3` | `0x2d7` |
| [Zig](lanes.zig) | `0x339` | `0x34f` |
| [Rust](../rust/examples/lanes.rs) | `0x434` | `0x448` |

The offsets refer to the [timed binaries](lanes-scene-forward.json). In Zig's Wasm assembly two consecutive groups use separate loads, swizzles and dot products. In the x86-64 V8 dump, Kern's cached loop keeps the mask, table and weights in vector registers. In the inspected AssemblyScript loop V8 loads the mask and weight constants inside the loop. Both use `vpaddusb`, `vpshufb` and `vpmaddwd`.

WebKit favored AssemblyScript on the three cached sizes. The WebKit optimizing compilation of Kern reconstructs the color bound of eight inside the group loop. A separate on-stack replacement compilation keeps the bound in a register but reads the table and mask from stack slots. In the corresponding AssemblyScript loops all three values are in registers. These separate captures suggest that reducing live vectors is worth testing. They cannot establish which code ran during each measurement. The 48,000-pixel case bypasses this loop, so the captures do not explain its regression. Firefox machine code remains unexamined.

Use `python3 bench/web/pixels.py --build` and `python3 bench/web/columns_webkit.py --lanes` with the [benchmark tools](README.md). Inspect `build/web-bench/lanes/` for the Wasm files, disassembly, compiler assembly where available and the two engine dumps. The WebKit diagnostic needs a build that supports optimized disassembly.

## Pairing the two ring calculations

This [probe](lane_probe.py) changes the [Wasm from 7f138ba](history/7f138ba/ripples-simd.wat) directly. It keeps the frame guard, two reserved rows, direct path and scalar tail. The [samples](lane-probe.json) are separate from the compiler comparisons. Median milliseconds per 960 × 400 frame pool seven blocks of 180 calls in each order after three warmups per order.

| Engine | Original | Order | Split | Compact | Table | Original copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Node | 0.18651 | 0.18236 | 0.15725 | 0.11871 | 0.10729 | 0.18656 |
| Chromium | 0.18917 | 0.18389 | 0.16111 | 0.12056 | 0.10833 | 0.19278 |
| Firefox | 0.18889 | 0.18333 | 0.16111 | 0.12222 | 0.11111 | 0.18889 |
| WebKit | 0.21111 | 0.20000 | 0.25833 | 0.17778 | 0.16667 | 0.21389 |

**Order** finishes the first ring before loading the second column. **Split** keeps the two loads and combines their values in the inner loop. It regressed on WebKit. **Compact** instead combines the columns at cache setup. Each word stores 14 low bits of the first value and the second value shifted left by 15. The row uses the same representation. Adding two 14-bit fields cannot carry into bit 15. Shifting the sum right by nine and masking both halfwords with 31 gives the original nine-bit and ten-bit quotients modulo 32. The two rings use the same 16-bit arithmetic and a signed dot product with weights two and one.

**Table** also advances each ring by four before masking. Its unsigned byte indices select `0,1,2,3,4,3,2,1` followed by zeros. Standard `i8x16.swizzle` returns zero for indices above 15. The high byte of each halfword selects byte zero, which is also zero. The weighted sum is unchanged. All six modules passed the [frame checks](pixels.js). The host recorded CPU and I/O pressure and throttling. The measurements compare just this shader, without other languages.

Run `python3 bench/web/lane_probe.py` to rebuild and validate the modules and print their hashes. Add `--cpu N` with an available CPU number for the two timing orders. Compare `build/web-bench/lane-probe/probe.json` with the published samples. Host logs stay local.

## Compiled quotients

The [7f138ba comparison](README.md#cached-quotient-results) uses the compiler's general rule in [wasm_simd.s](../../src/wasm_simd.s). It keeps the original row value available to other expressions by putting the scaled row in the old sum's slot. The cached loop can use two independent divisions. A shared column or intermediate, a negative summand, an inexact reciprocal or insufficient lane width prevents replacement. An offset outside the mask bound stays after the quotient. The [tests](../../tests/wasm.mjs) exercise both paths and compare the full output with scalar execution.

REA 6.9.0 with WABT validated the new Kern, Rust, Zig, C and AssemblyScript modules and the previous Kern module with zero imports. Both Kern builds export four entries. Each peer exports two. C++ matched C byte for byte. Use the module hashes in the [timing record](quotients-scene-forward.json) to identify the files.

At Wasm offsets `0x5fc` and `0x631`, Kern shifts the two sums by ten and nine. The only remaining vector multiply in the cached loop, at `0x678`, converts the combined intensity to a color. The direct path still multiplies by the reciprocal at `0x739`. The ten-bit shift appears at `0x444` in [Rust](../rust/examples/packed.rs) and `0x2d4` in [AssemblyScript](packed.ts). Rust's compiler assembly loads the second vector after doubling the first ring. Kern loads both at the start.

In separate x86-64 V8 and WebKit captures the Kern cached loop has two vector shifts, two unsigned saturating subtractions and one `vpmulld`. The earlier version has three shifts and two multiplies. In the captured WebKit on-stack replacement loop, Kern loads a row stride from the stack and computes the ten-bit branch first. AssemblyScript computes the nine-bit branch first and uses scaled indexing to find the second vector. Both materialize shift counts in registers. The differences suggest experiments with scheduling and addressing. The captures cannot identify a cause for the WebKit gap or explain Firefox's timings. We have not captured Firefox machine code.

Rebuild with `python3 bench/web/pixels.py --build` and capture WebKit separately with `python3 bench/web/columns_webkit.py --quotients`. Inspect `build/web-bench/quotients/` for Wasm, disassembly, compiler assembly where available, V8 and WebKit dumps. The [pilot](#moving-division-out-of-the-cached-loop) below remains separate from the timed compiler comparison.

## Moving division out of the cached loop

The [quotient probe](quotient_probe.py) edits the [70e2a38 Wasm text](history/70e2a38/ripples-simd.wat) for one shader. The original cached loop adds two squared distances, shifts right by 8, multiplies by 2731 and shifts right by 13. It then subtracts the phase and keeps five bits. The probe leaves the direct loop and scalar tail alone.

For a squared distance `t = 768q + r` with `0 <= r < 768`, store `P(t) = t + 256q = 1024q + r`. Now `(P(x) + P(y) + 256) >> 10` gives the quotient of `x + y` by 768. The two remainders plus 256 reach 1024 exactly when their sum reaches 768, and cannot reach 2048. The shader clamps coordinates, so each squared distance is at most 848². The existing reciprocal sequence is exact here. If `n = t >> 8`, then `n <= 2809` and `2731n / 8192 = n/3 + n/24576`. The extra term is less than one third, too small to change the integer quotient.

The `scaled` variant packs each column once and adds the bias to the packed row. The `fold` variant also subtracts `phase << 10` from that row. Unsigned wrap changes the shifted result by a multiple of 2²², which leaves the low five bits intact. The `base` and `copy` modules are byte identical.

The [pilot samples](quotient-probe.json) cover resident 960 × 400 frames on Node, Chromium, Firefox and WebKit. After three warmup rounds, each order retained seven shuffled blocks of 180 calls per module. The [harness](pixels.js) checked the final pixel buffer after each block. Both variants had lower medians than both controls in each engine and order. CPU pressure and throttling were observed. These exploratory timings do not establish a compiler speedup or a lead over another language.

Run `python3 bench/web/quotient_probe.py` to reassemble, validate and match all four binary hashes. Add `--cpu N` with an available CPU number to rerun the two orders using the [benchmark prerequisites](README.md). The new samples go to `build/web-bench/quotient/probe.json`. Keep host observation logs local.

## How many groups to process at once

The [loop probe](loop_probe.py) starts with [15bc956](history/15bc956/ripples-simd.wat). Assembling it must reproduce the published 2,161 bytes with SHA-256 `60b2d0252f9582c48e7cda5d2adc6e79b9297808f47e2bf95f419c8c24a914dc`. Base and Copy instantiate those bytes separately. Prefix charges only the computed columns against the cache limit. Last also reads the final row from that cache, loading each vector before overwriting it. Split puts the cached rows, including the final row, in a separate loop. Pair, Four and Eight expand that loop with fixed byte offsets. Leftover groups still run one at a time.

The [scene](loop-probe-scene.json) uses 960 × 400 and 180 frames per block. The [panorama](loop-probe-panorama.json) uses 48,000 × 8 and 600 frames. Each cell is the median in milliseconds per frame across seven measured blocks in each order. The [driver](pixels.js) checks each block's final output and unused memory after timing, including three warmup blocks per order. All variants use the same scalar tails and direct fallback.

| Frame | Runtime | Base | Prefix | Last | Split | Pair | Four | Eight | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.10856 | 0.10937 | 0.10940 | 0.10858 | 0.10957 | 0.11052 | 0.11129 | 0.10969 |
| scene | chromium | 0.11250 | 0.11139 | 0.11028 | 0.11611 | 0.11389 | 0.11694 | 0.11278 | 0.11222 |
| scene | firefox | 0.11111 | 0.11111 | 0.11111 | 0.10556 | 0.11111 | 0.10833 | 0.11111 | 0.11111 |
| scene | webkit | 0.16667 | 0.16667 | 0.16667 | 0.16667 | 0.13333 | 0.13056 | 0.13333 | 0.16667 |
| panorama | node | 0.04867 | 0.04486 | 0.04445 | 0.04402 | 0.04395 | 0.04395 | 0.04427 | 0.04974 |
| panorama | chromium | 0.04900 | 0.04600 | 0.04458 | 0.04425 | 0.04392 | 0.04425 | 0.04433 | 0.04875 |
| panorama | firefox | 0.05000 | 0.04583 | 0.04333 | 0.04500 | 0.04500 | 0.04500 | 0.04333 | 0.05000 |
| panorama | webkit | 0.05750 | 0.04833 | 0.04667 | 0.04667 | 0.04583 | 0.04667 | 0.04667 | 0.05667 |

For the scene in WebKit, changing the row boundaries alone left the pooled median unchanged. Expanding to four groups reduced it by 21.7%. That variant was 1.8% slower in Node and 4.0% slower in Chromium. Eight groups cost more code and did not improve the WebKit median. In the panorama even the simple Prefix variant reduced all four medians. The gap between the two identical Node instances there was 2.2%. CPU and I/O pressure and increased throttle counters limit the precision of these local timings.

Run `python3 bench/web/loop_probe.py --cpu 27` and again with `--panorama`, substituting an available CPU. Results go to `build/web-bench/loop-probe/`. Run [check_loop_probe.py](check_loop_probe.py) with Python from the repository root to reassemble the variants and check both published records, including their schedules, source hashes and output counts. These probes compare Kern variants only.

## Four vectors and the last row

The [compiler](../../src/wasm_lanes.s) produces the exact bytes of Four in the [probe](#how-many-groups-to-process-at-once) for this shader. One row is available as scratch space because every load at a given offset precedes the store to that same offset. Across earlier rows the output ends before the cache. On the final row the output cursor equals the cache cursor. The [bounds proof](../../proofs/WasmChunks.lean) covers these byte offsets for groups of four and one. A long expression with more than eight active mixed nodes keeps the single-vector loop.

The new module is 2,738 bytes, up 577. The V8 optimized code grew from 6,860 to 9,492 bytes. The [C and C++](loops.c), [AssemblyScript](loops.ts) and [Zig](loops.zig) sources load four groups in order before continuing with any leftover vectors. [Rust](../rust/examples/loops.rs) uses fixed-size chunks for the first rows and consumes the final row in place one group at a time. These are independent implementations of the same formula. The harness retains all 15 prior peer builds and includes setup, scratch writes and full output in each timed call.

REA validated the six distinct modules below with zero imports. C and C++ shared one binary. The [raw record](loops-scene-forward.json) maps names to full SHA-256 digests. The inspection IDs are from separate local static checks.

| Binary | Exports | Inspection ID |
| --- | ---: | --- |
| Kern SIMD | 4 | `ev_c7009f036364faff24d8d0fd276d75d23c407aa50b74eb8395cb7522b57ca65c` |
| 15bc956 | 4 | `ev_12aa51bb57d0b8ab5512b36e6b8a89793789712ff441e5b5312bf9ae5be5eb35` |
| C and C++ | 2 | `ev_41fdabe8e17ab16b46d447faad22cfd420001d3ec396c557cbacf5bde97ca575` |
| Rust | 2 | `ev_ba69fff440dc850f267b657eb1ac74c5c43fcd328bf700ff91ed444eda24156b` |
| Zig | 2 | `ev_ac246c3062f79e16e5383c665fb670672b4d75171a73841669b9629894c7fe57` |
| AssemblyScript | 2 | `ev_e1d128363cfeeaf6a948c4456e6add57a7e9aef1f0b7e1cb96c17f68fe1c134a` |

Kern's Wasm has four dot products at `0x645`, `0x687`, `0x6c9` and `0x70b` plus the remainder at `0x773`. AssemblyScript has the same pattern starting at `0x2d1`. The compiler assembly and Wasm for C, C++ and Zig each contain five dot products. Rust contains ten. In V8's optimized x86-64 code, Kern keeps the mask, table and weights in vector registers. AssemblyScript materializes the mask and weights with a move to a general register, a transfer to a vector register and a broadcast using `vpunpcklqdq`. Both use `vpaddusb` and `vpshufb` before the dot product.

WebKit's optimizing compiler kept the table, mask, weights and intensity cap in vector registers across the four groups in both captured Kern loops. The earlier compile rebuilt the cap with four instructions per group and one earlier on-stack replacement compile reloaded two vectors from the stack. AssemblyScript also kept its constants in registers. Both new loops set up the shift count of nine separately for each group. One Kern compile still loaded a scalar bound from the stack after each 64-byte step. That is a difference to investigate. These dumps do not explain the entire 2,400 × 160 gap.

Run `python3 bench/web/pixels.py --build` and `python3 bench/web/columns_webkit.py --loops` to inspect the output under `build/web-bench/loops/`. The [static inspection commands](#reproduce) work on these files too. The machine code captures come from separate runs. They do not establish which tier ran during each timed block. Firefox code and other CPU architectures remain unexamined here.

The [loop bound follow-up](loop-bounds.md) tests the scalar bound, an alternate fixed-point shift and longer fills against two identical instances.

## A scalar build that the solver declined

The first long-expression test multiplied a pixel value by successive odd numbers and XORed each product with the row. Both the archived 15bc956 compiler and the four-vector build stopped with `E38 solver returned unknown or malformed evidence` for the scalar and SIMD commands on this host. This happens before a frame can be compared. The solver outcome can depend on the machine and its load. No timing or correctness result for this input is included.

```sh
cat > build/loop-failure.kn <<'KERN'
fn main(x,y,t) = { let a=clamp(x,0,95); let b=clamp(y,0,95); let phase=clamp(t,-2147483648,2147483647); let u=bit((a*a+b*b)/16+phase,31); let v=bit(((a+7)*(a+7)+(b+3)*(b+3))/32,31); let i=max(0,4-min(u,32-u)); let j=max(0,4-min(32-v,v)); bxor(bxor((bxor((bxor((bxor((bxor((bxor((bxor((bxor((bxor((2*i+j)*3,b))*5,b))*7,b))*9,b))*11,b))*13,b))*15,b))*17,b))*19,b),0) }
KERN
./kern build build/loop-failure.kn --target wasm32 --batch -o build/fail-scalar.wasm
./kern build build/loop-failure.kn --target wasm32 --batch --simd -o build/fail-vector.wasm
```

The [long-expression regression test](../../tests/wasm.mjs) uses nine masked row values instead. That checks the limit on code growth with an expression that compiles on this machine. It leaves the solver checks in place.
