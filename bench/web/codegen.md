# What changed in the Wasm backend

[Measurements](README.md#same-run-comparison-with-the-previous-compiler) · [V8 instruction counts](v8.json) · [Previous binaries as Wasm text](history/0f89b78)

We compared the source, normalized Wasm binaries, disassembly and optimized x86-64 code of the six implementations. The most useful result came from a case where **every language emitted the same Wasm**. WebKit still spent time on a divide that V8 could eliminate. Emitting the cheaper arithmetic directly let both engines use it.

## Linking stream modules

The earlier [fixed](history/a1c4c40/count.json) and [rotating](history/a1c4c40/count-offsets.json) measurements used the compiler at `a1c4c40`. The signed remainder, clamp and counter changes described below were already present. All 15 normalized count drivers match [the next run](history/fa835b3) byte for byte. The latest run changes how each driver obtains its memory. The [repeat](README.md#repeating-the-same-byte-counters) measures variability. The full stream modules changed.

The old compiler emitted read, write and copy routines for every stream. The [linker](../../src/wasm_stream.s) now records each call site and emits only the referenced helpers. It writes the shortest unsigned LEB encoding of each resolved function index. This removes the unused copy routine from the line counter. Paint uses all three routines but also benefits from shorter calls and simpler control flow.

For a comparison used immediately by an `if`, the old sequence widened the i32 result to i64 and then wrapped it to i32. The compiler now branches directly on the i32. Inverted guards use `i32.eqz`. A final return can leave the result on the stack for the function end. [Lean](../../proofs/WasmChunks.lean) checks the arithmetic. [Generated module tests](../../tests/wasm_stream.mjs) cover nested calls, function index zero and the transition between one and two encoded bytes.

Across both [SDK archives](footprint.json), the 12 modules went from 372 functions to 363. Raw Wasm fell by 3,060 bytes. Compressing each module separately with gzip level 9 saved 586 bytes in total. The offline zip includes host scripts, examples and tests as well, and went from 232,037 to 230,958 bytes.

In [V8's optimized instruction regions](README.md#machine-code-in-the-sdk), the total fell from 460,532 to 458,248 bytes. Three entries grew. For example, in the normalization module the exported `step` inlined `main` in both builds. The new trace also shows `main` inlining `chunk` inside `step`. This module went from 2,808 to 3,120 native bytes. With Wasm inlining disabled it went from 2,148 to 1,860 bytes. Both single-use UTF-8 modules also grew only with inlining enabled. These sizes exclude metadata and runtime allocations. They cannot predict throughput or resident memory.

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

## Memory allocation in WebKit

The [control study](README.md#does-allocation-order-matter) uses the same Wasm in every layout. [WebKit's allocator](https://github.com/WebKit/WebKit/blob/main/Source/JavaScriptCore/wasm/WasmMemory.cpp) can use an address reservation and signals for a bounds fault or fall back to explicit comparisons. In WebKit 27.2 on this x86-64 host, retaining eight earlier memories changed the optimized instructions. Both modes still enforce Wasm bounds. The program's own slice checks also stay in place.

The [probe](allocation_probe.py) compiles the exact measured drivers in separate browsers. Each call scans 32,768 bytes with alternating matching and absent keys. The probe checks 15,000 answers for each driver and allocation condition. With no prior memory, the first vector in the Kern inner loop starts with these instructions.

```asm
mov %esi, %r11d
vmovupsx (%r14,%r11,1), %xmm6
vpcmpeqb %xmm0, %xmm6, %xmm6
vpaddb %xmm6, %xmm2, %xmm2
```

With eight live allocations the same load has an explicit comparison and branch. The disassembler prints AT&T operand order. The branch target is shown symbolically.

```asm
mov %esi, %r11d
add $0xf, %r11
cmp %r15, %r11
jnb exit
mov %esi, %r11d
vmovupsx (%r14,%r11,1), %xmm6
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
python3 bench/web/report.py --rebuilt
```

[codegen.py](codegen.py) checks the binary hashes, writes WABT text and byte disassembly, then dumps function zero under Node with TurboFan forced. The count figures cover the helper alone. The Wasm byte totals include the adapter. Look in `build/web-bench/codegen` for `.wat`, `.dis`, `.asm` and `v8.json`. The optional WebKit trace includes the inlined loops. Diagnostic runs with tracing enabled are excluded from timings. Browser tiering and the machine's instruction set can change the generated code.

[footprint.py](footprint.py) verifies both archives, compiles every function eagerly under TurboFan and checks each index appears once. It records [the totals](sdk-v8.json) and keeps the disassembly and inlining decisions in the `a1c4c40` and `current` subdirectories. The comparison command assumes the same Node version and instruction set.

[paired.py](paired.py) reassembles the previous functions from text and checks their SHA-256 values against the archived trials. It compares both versions in shuffled blocks using the same reference calculations. The scalar trial covers 32,768 input rows per function and 768 passes per block. The count trial rotates all 16 starting offsets and checks every returned count. The [report](report.py) validates three recorded trials and compares the exact driver and function identities. The trials used logical CPU 2 on the same laptop. All three reported CPU pressure and rising throttle counters. We kept all measured rounds, including outliers and equal timer readings.
