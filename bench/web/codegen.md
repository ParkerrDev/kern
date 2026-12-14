# What changed in the Wasm backend

[Measurements](README.md#same-run-comparison-with-the-previous-compiler) · [V8 instruction counts](v8.json) · [Previous binaries as Wasm text](history/0f89b78)

We compared the source, normalized Wasm binaries, disassembly and optimized x86-64 code of the six implementations. The most useful result came from a case where **every language emitted the same Wasm**. WebKit still spent time on a divide that V8 could eliminate. Emitting the cheaper arithmetic directly let both engines use it.

## Linking stream modules

The earlier [fixed](history/a1c4c40/count.json) and [rotating](history/a1c4c40/count-offsets.json) measurements used the compiler at `a1c4c40`. The signed remainder, clamp and counter changes described below were already present. All 15 normalized count drivers match [the next run](history/fa835b3) byte for byte. The [next study](history/9a71f46) changed how each driver obtained its memory. The [repeat](README.md#repeating-the-same-byte-counters) measures variability. The full stream modules changed.

The old compiler emitted read, write and copy routines for every stream. The [linker](../../src/wasm_stream.s) now records each call site and emits only the referenced helpers. It writes the shortest unsigned LEB encoding of each resolved function index. This removes the unused copy routine from the line counter. Paint uses all three routines but also benefits from shorter calls and simpler control flow.

For a comparison used immediately by an `if`, the old sequence widened the i32 result to i64 and then wrapped it to i32. The compiler now branches directly on the i32. Inverted guards use `i32.eqz`. A final return can leave the result on the stack for the function end. [Lean](../../proofs/WasmChunks.lean) checks the arithmetic. [Generated module tests](../../tests/wasm_stream.mjs) cover nested calls, function index zero and the transition between one and two encoded bytes.

For the [linker comparison](history/9a71f46/footprint.json), the 12 modules went from 372 functions to 363. Raw Wasm fell by 3,060 bytes. Compressing each module separately with gzip level 9 saved 586 bytes in total. The offline zip includes host scripts, examples and tests as well, and went from 232,037 to 230,958 bytes.

In [the same comparison under V8](history/9a71f46/sdk-v8.json), the total fell from 460,532 to 458,248 bytes. Three entries grew. For example, in the normalization module the exported `step` inlined `main` in both builds. The new trace also shows `main` inlining `chunk` inside `step`. This module went from 2,808 to 3,120 native bytes. With Wasm inlining disabled it went from 2,148 to 1,860 bytes. Both single-use UTF-8 modules also grew only with inlining enabled. These sizes exclude metadata and runtime allocations. They cannot predict throughput or resident memory.

## Searching for byte sequences

The [previous streaming converter](history/f4e7df9/normalize.kn) searches for CR followed by LF. In [C and C++](normalize.c) and [Zig](normalize.zig), two overlapping vector loads compare 16 bytes with CR and their successors with LF. A bit mask identifies every matching position. Both programs consume all the matches in a mask before loading again. Clang emitted identical Wasm for C and C++.

Kern applies that idea to [`findbytes`](../../tools/wasm_ops.py) for arbitrary byte sequences. Both slices are checked first. An empty pattern returns the starting position. A group needs 16 legal starts, so even the final byte of the second load is within the slice. [V8 on x86-64](normalize-v8.json) emitted these instructions for the endpoint test with inlining disabled.

```asm
vpcmpeqb xmm2,xmm2,xmm0
vpcmpeqb xmm3,xmm3,xmm1
vpand xmm2,xmm2,xmm3
vpmovmskb r14,xmm2
```

For a nonzero mask, `tzcntl` selects the earliest candidate. One or two bytes need no more comparisons. For longer patterns a mismatch in the interior clears that bit and retries the next candidate. The scalar tail handles the remaining starts. Two-byte patterns use unaligned 16-bit loads there. The [Lean model](../../proofs/WasmChunks.lean) covers the load bounds, endpoint and interior rule, and chunk state. The [generated program checks](../../tests/wasm_findbytes.mjs) exercise the emitted code separately.

The general helper returns one position per call. That converter copies the span before each CRLF, then resumes at the LF. After two consecutive spans shorter than eight bytes it compacts the rest in place to avoid repeated writes. This improves on the previous Kern implementation, but the [previous dense trial](history/f4e7df9/normalize-forward.json) favored the [Rust state machine](../rust/examples/normalize.rs) in Node and Chromium. [AssemblyScript](normalize.ts) copies whole vectors with no CR and led both on LF input. That scalar build cost 1,511 bytes.

### Two-byte patterns

The first [SIMD implementation](history/c43dc7b/normalize.wat) used the same loop for all pattern widths. Each group added the distance to the last byte to the current address. In the new two-byte loop that distance is always one. The second `v128.load` encodes it as a constant offset. V8 used the same base and index in both loads, with a displacement of one on the second. The loop tests four groups in order. Each nonzero mask leaves the loop immediately, so a later match cannot hide an earlier one. Fewer than 64 legal starts use the existing search.

In development, checking 64 first bytes before testing pairs helped LF but increased CRLF time in both Node trials. A first-byte hit made the second pass repeat work. The selected loop checks both bytes together. The [Lean bounds](../../proofs/WasmChunks.lean) include the 65th byte needed by the final load. The test suite places matches across three full groups of 64, overlaps the pattern with its input and truncates the slice just before a possible match.

The [pair search module](history/f4e7df9/normalize-v8.json) grew from 1,712 to 1,915 bytes and from 906 to 950 bytes gzipped. With inlining disabled V8 emitted three copies of the four mask tests plus one general test. Optimized instruction bytes grew from 4,508 to 5,260. This is a code size cost even if a program searches only for longer patterns. All other SDK modules stayed byte-identical.

## Compacting adjacent matches

[Clang](normalize.c) lowered the pair loop to overlapping `v128.load` instructions, a mask, `i32.ctz` and a `memory.copy` per match. V8 selected `vpmovmskb` and `tzcntl` on x86-64. [AssemblyScript](normalize.ts) copied vectors with no CR immediately. The [Rust implementation](../rust/examples/normalize.rs) carried the previous CR, used scalar loads and checked the output iterator before a store. In Kern's previous dense loop the optimized code still checked both cursors against 65,536 and checked that each stored value fit a byte.

The [new converter](../../examples/normalize.kn) uses `dropbefore` once per chunk. The [Wasm helper](../../tools/wasm_ops.py) checks the slice and both byte keys at full width. The scalar path skips eight-byte groups without the first key. The SIMD path skips groups of 64 positions without a matching pair. It then handles 16 positions at a time while at least 17 bytes remain. Each mask bit identifies the first byte of a pair to remove. The test reads the original successor even if it is also removed.

For each half, eight mask bits select eight shuffle indices from a 2 KiB table. The first indices point to retained bytes in order. The upper half adds eight to each index. One `i8x16.swizzle` packs both halves. A store writes eight bytes and advances by eight minus the population count. The next store overwrites padding. Both stores end before the next unread byte, even when neither half retains anything. The scalar tail keeps the final byte, then `memory.fill` clears any remaining padding. The [linker](../../src/wasm_stream.s) adds one table after task lists only when a SIMD module uses this operation.

In the [V8 run](normalize-v8.json) with inlining disabled, these x86-64 instructions appeared in the compaction path. Address calculations are omitted.

```asm
vpmovmskb rcx,xmm3
vpshufb xmm2,xmm2,xmm15
vmovlps [r11+rax*1],xmm2
popcntl rax,rdi
vmovhps [r11+r15*1],xmm2
popcntl rax,rcx
```

The SIMD module grew from 1,915 to 3,361 bytes (950 to 1,241 gzipped). The optimized instruction region without inlining fell from 5,260 to 3,676 bytes. The scalar module fell from 1,511 to 1,032 bytes. [Lean](../../proofs/WasmChunks.lean) checks the group boundary rule, the lengths, store bounds, control offsets and the relation to CRLF conversion. [Tests](../../tests/wasm_dropbefore.mjs) check the emitted controls and outputs. The model does not prove the generated machine code.

## Returning an input slice

The [AssemblyScript converter](normalize.ts) led the [previous Node LF comparison](history/d008075/normalize-forward.json). Its Wasm tested vectors for CR and stored blocks containing no CR directly into the destination. In the optimized x86-64 loop V8 used `vmovdqu`, `vpcmpeqb`, `vpmovmskb` and a conditional vector store. The [previous Kern module](history/d008075/normalize.wat) left an unchanged prefix in place, then used `memory.copy` for the output. The SDK copied those bytes again so callers could keep the result across steps.

The [linker](../../src/wasm_stream.s) checks the recorded boundaries of the last adapter call, the literal zero and the final return. Only a direct chunk ending with a write and an unconditional zero return can receive the extra entry. A later mutation, a nested return or a computed status prevents this optimization. The ordinary `step` wrapper still requests a fixed output address. A nonempty `stepSlice` instead sets the input cursor to the direct input base. In either case a read sees zero available bytes. At EOF both wrappers select fixed output, even if `main` calls `chunk`.

The [final write helper](../../tools/wasm_ops.py) checks descriptor, slice and quota at full width. It forwards the source address only when its base equals the offered input cursor and the output cursor still equals the storage end. Otherwise it executes the checked copy. The [V8 dump](normalize-v8.json) records optimized instruction sizes. In the no-inlining run, function 8 compared the two addresses and tested both flags. A taken branch at offset `0x79` jumped to `0xf5`, skipping the copy call at `0xcf`. The output cursor and remaining quota still advance by the same count.

The [SDK](../../docs/web/chunks.mjs) validates the packed offset and count, then copies the selected range from a cached view of linear memory. [Tests](../../tests/wasm_chunks.mjs) check output ownership, raw entry interleaving, untouched fixed output, earlier writes, mutation, invalid ranges and malformed replies. [Lean](../../proofs/WasmChunks.lean) proves the region bounds and the arithmetic behind the packed result. The proofs cover the model. Compiler lowering and engine behavior are tested separately.

Both converter modules grew 94 bytes. SIMD grew from 3,361 to 3,455 bytes, or 1,241 to 1,312 bytes gzipped. Its V8 instruction region with inlining disabled grew from 3,676 to 3,912 bytes. The other 12 Wasm files in the SDK remained byte-identical.

## Signed remainder

[The Kern source](remainder.kn) computes `x % 32`. [C and C++](kernels.c), [Rust](../rust/src/lib.rs), [Zig](kernels.zig) and [AssemblyScript](kernels.ts) all produced the same [41-byte module](history/0f89b78/remainder.wat) as the previous compiler. A timing lead between those six copies cannot identify a better implementation.

JavaScriptCore's optimizing compiler in Linux WebKit 27.2 inlined the original operation into the common measurement loop. These instructions are from the recorded loop, with addresses omitted. The divisor register holds 32.

```asm
mov %rcx, %rax
cqo
idiv %r8
shl $0x5, %rax
sub %rax, %rcx
```

The [new emitter](../../src/wasm.s) evaluates the dividend once. For a positive literal `d = 2^k`, it adds a bias of `d - 1` only to negative dividends. The quotient is an arithmetic right shift of the adjusted value. The remainder masks the low bits and subtracts the bias. Without that correction, `-1 % 32` would incorrectly return 31. The new WebKit loop contains these instructions.

```asm
mov %rdx, %rsi
sar $0x3f, %rsi
shr $0x3b, %rsi
add %rsi, %rdx
and $0x1f, %edx
sub %rsi, %rdx
```

The new leaf costs 55 bytes. Node's V8 already emitted the same 40-byte instruction region for both versions, including padding. Firefox and WebKit each ran the new version faster in 45 of 45 paired rounds. Their median times fell 77.0% and 74.1%. Node and Chromium took 0.1% and 1.5% longer by median. We did not capture Firefox native instructions.

[Lean](../../proofs/WasmSigned.lean) proves the word operations for every signed 64-bit input and `1 ≤ k ≤ 62`. Division by one has a separate path. Other divisors retain the existing rules. [SIMD lowering](../../src/wasm_simd.s) now accepts arithmetic right shifts for both lanes. [Differential tests](../../tests/wasm.mjs) check the emitted scalar and batch programs against JavaScript BigInt.

## Clamping pixel coordinates

C, C++ and Zig shared one pixel binary. [The ripple function](../../docs/web/ripples.kn) clamps five inputs to the interval from 0 through 1023. The original upper comparison waited for the lower clamp to finish. The [stack scheduler](../../src/wasm_stack.s) now emits two comparisons that both read the original input. Here is V8's output for the simpler bound of 100. The first selects the endpoint. The second keeps the input if its unsigned value is below the bound.

```asm
4885c0     testq rax,rax
480f4fda   cmovgq rbx,rdx
4883f864   cmpq rax,0x64
480f42d8   cmovcq rbx,rax
```

The rule requires a zero lower bound, a positive constant upper bound and no other use of the intermediate result. The SIMD path keeps its signed comparisons. The [second theorem](../../proofs/WasmSigned.lean) proves this selection rule for every positive signed upper bound.

| Pixel function | Wasm bytes | Node TurboFan instruction bytes |
| --- | ---: | ---: |
| Previous Kern | 292 | 340 |
| Current Kern | 282 | 324 |
| C, C++ and Zig | 293 | 344 |
| Rust | 295 | 336 |
| AssemblyScript | 302 | 400 |

The [first trial](paired.json) had a 14.8% higher Node pixel median with the change. The [second](paired2.json) and [third](paired3.json) trials reversed that result. Pooling all 45 blocks per version gave a 3.8% lower Node median. Chromium and Firefox improved 4.6% and 3.7%. WebKit tied. Its generated code can grow even when the Wasm shrinks. These are isolated pixel calls inside a shared loop. See [complete frames](README.md#frame-compute-time-in-milliseconds) for the renderer.

## Counting bytes

[Clang's aligned implementation](count.c) uses four vector accumulators. The [Kern implementation](../../tools/wasm_ops.py) already did that. The V8 dump showed that Kern folded load offsets into the addressing mode where Clang's output had extra address calculations. For example, here are two parts of the first 128-byte group, using Intel operand order.

```asm
; C aligned
458d7c2440     leal r15,[r12+0x40]
c4a17a6f2c3e   vmovdqu xmm5,[rsi+r15*1]

; Kern SIMD
c5fa6f6c3e40   vmovdqu xmm5,[rsi+rdi*1+0x40]
c5d174e8       vpcmpeqb xmm5,xmm5,xmm0
c5e9fcd5       vpaddb xmm2,xmm2,xmm5
```

[AssemblyScript](count.ts) and [Zig](count.zig) have a short loop that turns each vector comparison into a bit mask and counts its set bits. [Rust](../rust/src/lib.rs) sums matches over a slice. Small Kern inputs paid for a bulk loop entry and a combined bounds test. Kern now checks start and length separately, skips the bulk loop below 256 bytes and processes four vectors at a time before the final full vectors and masked tail. The key check and both slice checks remain. [Lean](../../proofs/WasmCount.lean) covers the arithmetic of loop entry, four adjacent loads and the existing count invariants.

The isolated SIMD driver grew from 590 to 699 bytes. V8's helper instruction region grew from 1,712 to 2,384 bytes. The median time for 524,288 calls on 64-byte inputs fell between 5.2% and 14.3% across the four runtimes. Larger inputs often tied. In the [old six-language comparison](history/fa835b3/count-offsets.json), three engines still had a faster peer on 64 bytes. The memory control below explains why we reran this comparison.

The common driver adapts three i32 arguments to Kern's checked helper, which takes five i64 arguments including the capacity and start. The C helper already uses three i32 arguments. The adapter and the JavaScript call remain inside the timer. The [file study](files.js) also pays for copying input, per-chunk calls and returning output. No claim about file throughput follows from a faster in-memory loop.

## Short fields with a known width

[The record program](record.kn) counts a variable key at a variable start over 64 bytes. The previous compiler loaded five arguments and called the same 624-byte helper used by a long scan. The [new path](../../src/wasm_stream.s) recognizes a complete literal operand between 16 and 128 bytes. It checks that the declared capacity covers it. The last legal start is then capacity minus length. The program checks the unsigned 64-bit start against this limit and the unsigned key against 255 before narrowing the address. A negative argument fails the unsigned test. A partial final vector reads the last 16 bytes and discards previously counted lanes.

The [proofs](../../proofs/WasmCount.lean) establish the equivalent guard and load bounds, the number of overlapping lanes to skip and the count bound. The [stream tests](../../tests/wasm_fixed.mjs) cover every width in this interval, both neighbors, unaligned starts, wide arguments, nested expressions and reborrows. These checks do not formally verify the parser or machine code.

The [V8 diagnostic](records-v8.json) exercised the [batch caller](records.wat) separately from timing. V8 declined to inline the old helper into this loop. With the new compiler, V8 inlined the 116-byte probe. The optimized caller grew from 232 to 324 native bytes and contains four comparisons, masks and population counts. For example, the first group in this x86-64 trace ends with the following instructions.

```asm
c5f974c1    vpcmpeqb xmm0,xmm0,xmm1
c579d7c8    vpmovmskb r9,xmm0
f3450fb8c9  popcntl r9,r9
```

Clang and Zig emitted 63-byte fixed probes. The first two loads were in opposite order. V8 emitted 12 static groups in their unrolled callers. Each row still consumes only four vectors. These counts are specific to this V8 build, caller and warmup. The [six-language timings](README.md#calling-a-counter-from-javascript-or-wasm) show remaining losses. In particular, passing one row per JavaScript call still cost more than the fastest peer on this fixed-width test in all four runtimes. Multiple inline sites can also increase total module size when another site still requires the general helper.

## Reducing the cost of long scans

In the [previous counter](history/9a71f46/count.wat), four byte accumulators shared a reduction. Before their combined count could exceed 255, the loop stopped, widened the lanes, extracted four scalar totals and started again. With eight vectors per iteration, that happened every 31 iterations or 3,968 bytes.

The [current generator](../../tools/wasm_ops.py) subtracts the all-ones comparison mask to count a match. It combines the accumulators in pairs. Each pair sees four vectors per iteration, so it can handle 63 iterations or 8,064 bytes before widening. A byte holds at most 252 hits. After unsigned widening and addition, each 16-bit lane is at most 1,008, small enough to widen as a signed value. The loop accumulates four 32-bit lanes and extracts their totals once at the end of the bulk scan.

On this x86-64 machine V8 emitted two `vpmaddubsw` instructions, then `vpaddw` and `vpmaddwd`. The branch back to the loop precedes the first scalar extraction. Here is the end of that sequence, with absolute addresses omitted.

```asm
c4c169f512       vpmaddwd xmm2,xmm2,[r10]
c5e9fec0         vpaddd xmm0,xmm2,xmm0
442bc2           subl r8,rdx
4181f800010000   cmpl r8,0x100
0f8373fdffff     jnc loop
c5f97ec2         vmovd rdx,xmm0
```

The short loop also returns immediately after counting a final complete group of four vectors. It retains the 256-byte threshold and all bounds checks. The [proofs](../../proofs/WasmCount.lean) cover the arithmetic, and [the tests](../../tests/wasm_stream.mjs) compare 98,304 slice counts against independent prefix sums. The full SDK counter and line-count modules each grew eight bytes. V8's optimized helper grew from [2,384 bytes](history/9a71f46/v8.json) to [2,404](v8.json).

The [matched study](count_pair.py) assembles the previous driver from archived text, verifies its hash and gives both drivers the same memory. The [fresh](README.md#paired-counters-with-0-prior-memories) and [occupied](README.md#paired-counters-with-8-prior-memories) runs measure the complete change. They cannot assign separate speedups to widening, deferred extraction or the early return. The [swap test](count_control.py) adds two identical-copy controls in Firefox and WebKit. The original six-language study retains its 248-vector C and C++ controls.

## Matching the Clang algorithm

[This C and C++ implementation](count_matched.c) uses the same thresholds, accumulator pairs, deferred extraction and handling of partial vectors as Kern. Clang produced byte-identical drivers in the two modes. The [matched study](README.md#matched-reduction-in-kern-and-clang) keeps both copies to measure timing variation. For example, Firefox measured 6 and 7 ms per block at 4,093 bytes for identical code. Even a whole millisecond can be noise here.

The [V8 traces](v8.json) show two `vpmaddubsw` instructions followed by `vpaddw` and `vpmaddwd` in both Kern and Clang. The optimized function bodies contained 32 `vpsubb` instructions in Kern and 24 in Clang. Those are static counts after loop unrolling. Each 128-byte iteration in Wasm uses eight. The matched Kern driver occupied 720 Wasm bytes and its optimized helper occupied 2,404 native bytes. Clang used 1,037 and 2,968 respectively. AssemblyScript's simpler loop used 175 and 552.

At 64 bytes the bulk reduction never runs. V8 emits four loads, comparisons, bit masks and population counts for Kern's first complete group. The call also pays for converting arguments to the internal five-word interface and checking the key, start and length. Clang and AssemblyScript take three 32-bit arguments directly. The measurements include all of these differences and cannot assign a separate cost to each. The [boundary checks](count_edges.mjs) include full matches, no matches and patterned input at the end of linear memory.

## Memory allocation in WebKit

The [control study](README.md#does-allocation-order-matter) uses the same Wasm in every layout. [WebKit's allocator](https://github.com/WebKit/WebKit/blob/main/Source/JavaScriptCore/wasm/WasmMemory.cpp) can use an address reservation and signals for a bounds fault or fall back to explicit comparisons. In WebKit 27.2 on this x86-64 host, retaining eight earlier memories changed the optimized instructions. Both modes still enforce Wasm bounds. The program's own slice checks also stay in place.

The [probe](allocation_probe.py) compiles the exact measured drivers in separate browsers. Each call scans 32,768 bytes with alternating matching and absent keys. The probe checks 15,000 answers for each driver and allocation condition. With no prior memory, the first vector in the Kern inner loop starts with these instructions.

```asm
mov %esi, %r11d
vmovupsx (%r14,%r11,1), %xmm7
vpcmpeqb %xmm0, %xmm7, %xmm7
vpsubb %xmm7, %xmm4, %xmm4
```

With eight live allocations the same load has an explicit comparison and branch. The disassembler prints AT&T operand order. The branch target is shown symbolically.

```asm
mov %esi, %r11d
add $0xf, %r11
cmp %r15, %r11
jnb exit
mov %esi, %r11d
vmovupsx (%r14,%r11,1), %xmm7
```

One iteration processes 128 bytes. JavaScriptCore added eight memory comparisons and increased the static loop body from 28 to 60 instructions for Kern and from 35 to 67 for aligned C. Instruction count alone cannot establish elapsed time. The [timed study](allocation.json) runs without tracing. Its first and last groups change places in the reversed case. The common runs use a single memory, and `occupied` allocates it after the eight prior memories.

Run `python3 bench/web/allocation_probe.py` after `count.py` to write the loops and full diagnostic logs to `build/web-bench/codegen`. The driver checksums and WebKit version must match the control. An unfamiliar optimizer dump fails the extraction.

## Reproduce the inspection

Build the [scalar and counter suites](README.md#reproduce) first. Run these from the repository root with the matching compiler versions and Playwright installed.

```sh
python3 bench/web/codegen.py --webkit
git show a1c4c40:docs/downloads/kern-web.zip > build/previous.zip
python3 bench/web/footprint.py --previous build/previous.zip --native
cmp bench/web/sdk-v8.json build/web-bench/codegen/sdk-v8.json
python3 bench/web/paired.py --engines node chromium firefox webkit
python3 bench/web/count_pair.py
python3 bench/web/report.py --rebuilt
```

[codegen.py](codegen.py) checks the binary hashes, writes WABT text and byte disassembly, then dumps function zero under Node with TurboFan forced. The count figures cover the helper alone. The Wasm byte totals include the adapter. Look in `build/web-bench/codegen` for `.wat`, `.dis`, `.asm` and `v8.json`. The optional WebKit trace includes the inlined loops. Diagnostic runs with tracing enabled are excluded from timings. Browser tiering and the machine's instruction set can change the generated code.

[footprint.py](footprint.py) verifies both archives, compiles every function eagerly under TurboFan and checks each index appears once. It records [the totals](sdk-v8.json) and keeps the disassembly and inlining decisions in the `a1c4c40` and `current` subdirectories. The comparison command assumes the same Node version and instruction set.

[paired.py](paired.py) reassembles the previous functions from text and checks their SHA-256 values against the archived trials. It compares both versions in shuffled blocks using the same reference calculations. The scalar trial covers 32,768 input rows per function and 768 passes per block. The count trial rotates all 16 starting offsets and checks every returned count. The [report](report.py) validates three recorded trials and compares the exact driver and function identities. The trials used logical CPU 2 on the same laptop. All three reported CPU pressure and rising throttle counters. We kept all measured rounds, including outliers and equal timer readings.
