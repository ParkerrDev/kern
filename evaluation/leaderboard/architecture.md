# What Metal can learn from Pomarlang, Kova and Zed

**Start with repeated checks in short loops.** In the [seven-voter experiment](../quorum), the Metal task reads the same array element twice when moving it one slot. A fixed sequence of insertions reduced elapsed time in 35 of 36 pairs but tripled executable size. Reusing a checked load is a smaller change worth trying first.

These notes distinguish source inspection from tests of the Linux x86-64 binaries. The [Language Index](README.md) measures the submitted programs. It cannot separate the cost of an algorithm from a particular compiler, runtime or operating system.

## Where the time went

The [Metal loop](../quorum/decisions.metl) and [Pomarlang loop](../quorum/decisions.pmr) both insert seven values and return the middle one. The saved executables match the [first report](../quorum/results.json) and [repeat](../quorum/repeat.json). The following offsets apply only to those binaries.

* In Metal, the comparison loads `acks[j-1]` at file offset `0x2de`. On a shift, the body repeats the subtraction, overflow test, array check and load at `0x2f8` through `0x311`. It then checks the destination separately. Even `acks[3]` still has a capacity check at `0x368`.
* In Pomarlang built through Clang, `p_decisions_main` reads seven 32-bit words at fixed displacements between virtual addresses `0x1f0f` and `0x2053`. Branches select where to insert each word. The outer loop advances by 28 bytes. The final code shows what the combined toolchain produced. It does not identify which pass caused the speed difference.

[Expanding the insertions in Metal](../quorum/unroll.py) tests one consequence of that observation. It changes control flow, addressing and register use together. It does not isolate any one cost or change the compiler. [Results and controls](../quorum#fixed-trip-experiment) include the slower pair and the cost in bytes.

## Pomarlang 0.1.0

**One frontend serves several tools.** The [driver][p-driver] loads imports, orders modules and checks the program before generation. The default native path can emit objects directly. Release and WebAssembly use generated C. The [generator][p-gen] prunes unreachable functions, computes effects for release C, then estimates work from syntax node counts before dividing it among workers. A small program can stay on one worker. The Linux archive has a separate `pomar-lsp` beside `pomar` and `rt.o`. The [server][p-lsp] uses the compiler through a binding.

**Reuse syntax conservatively.** The [cache][p-cache] alternates two scratch regions. An unchanged path, source, module position and parse mode can qualify for reuse. Absolute indices into token, number and node tables must also line up to reuse a tree. If they moved, the loader can reuse tokens and parse again. Files that depend on external syntax or build configuration are excluded. For Metal, start with an editor cache in front of [symbols and diagnostics](../../docs/language.md#definitions-and-types). Mutate a law, target, import order or authority flag with unchanged source text and compare every response to a fresh invocation. Never treat a parse hit as proof of a law.

**Separate allocation, aliasing and bounds.** The [checker][p-alloc] requires callers to mark operations that acquire memory from the OS. [Range tracking][p-ranges] rejects a conjunction if a subexpression could invalidate the facts it just recorded. A bound tied to a collection length needs the right collection. [Alias inference][p-effects] distinguishes overlapping fields and unknown callers. Metal can make the reason for a retained check observable, for example a write through another name or an unknown call. A bare claim that a loop is safe is too coarse.

**Keep browser authority visible.** The [Wasm checker][p-ffi] restricts values crossing the boundary. The [demo host][p-host] provides environment functions and the [WebGL2 adapter][p-gl] makes typed views over the current memory buffer. Metal already handles growth and aliasing in the [browser SDK](../../docs/web/library.mjs). A useful next test would enumerate imports for every demo, run with each required capability absent and test a new frame after memory growth. A pixel-only example should need no file or network imports.

## Kova 0.1.0

**Verify the edit while the original evidence still exists.** Kova's [pipeline][k-route] specializes checked bodies, plans reachable code, lowers it to a typed graph, selects instructions, allocates registers and emits target fragments. The [simplifier][k-simplify] presents a proposed jump and the evidence for removing its check to a [verifier][k-verify]. [Bounds replay][k-bounds] confirms that the entered side of each comparison dominates the use. It reasons about the current value. Incrementing a counter requires fresh evidence. [Pass checks][k-pass] can also run after each change in verification builds. Graph consistency alone does not prove equivalence of the emitted machine code.

Metal's [task index code](../../src/task_index.s) already remembers bounds on direct local reads and drops facts at joins. Extend one narrow case first. Keep the checked value of `acks[j-1]` on the successful comparison edge, identified by buffer, index version and element width. Kill it on a possible alias write, call, join or index change. The destination still needs its own bound. Preserve the first failing operation, including evaluation of a store's right-hand side. Compare the baseline and optimized binaries on both native targets, with negative indices, ties, a mutated buffer, a skipped read and a failing right-hand side. Measure code bytes and build time alongside runtime.

**Give an agent one fix it can check.** Kova represents [diagnostics][k-diag] as data. Its [driver][k-fixes] rechecks tentative edits in an overlay and can leave an edit as advice if it causes a new error. In a local probe, `return s + "?"` produced `string-join` at the operator. Applying only that code replaced the expression with interpolation. A fresh check passed and the executable printed `ready?`. Metal already emits [JSON errors](../../src/diagnostics.s). Add the byte range, original text digest and replacement to one unambiguous diagnostic. Recheck the same laws and permissions before offering it. Count repairs that introduce another error, change a law or fail on a second application.

**Make the cost of reuse measurable.** The [standard library index][k-std] records where bodies can be skipped. The [body store][k-store] has counters for hits, misses, dropped entries, verification failures and written bytes. The [development fragment cache][k-cache] also restores referenced constants. For Metal, compare a cold build, a one-body edit, a changed law and a no-op build. Report bytes retained and invalidated dependencies. Validate cached artifacts against a clean build before relying on the timings.

## Kova Raft 0.1.0

[MajorityConfig][raft-majority] uses seven stack slots through seven voters and a list above that. A missing acknowledgement leaves a zero. An empty set returns the maximum index so an empty half does not constrain a joint configuration. With seven voters, four acknowledgements suffice. Direct Kova and library Kova use the same executable. The latter includes voter lookup, optional handling and scratch setup. This measures the entire API path, with no evidence that heap allocation explains the difference at seven.

The [RawNode interface][raft-node] separates input events, pending work and confirmation. In synchronous mode the host calls `advance` after handling `Ready`. Asynchronous storage returns response messages instead. The [data-driven cases][raft-cases] separate majority and joint decisions. Two useful controls for Metal are six, seven and eight voters around the storage threshold, and an event replay that delays persistence. Check that a reply cannot precede the write it depends on. A quorum microbenchmark alone says nothing about election safety or replication latency.

## Zed

The [design index][z-design] links the grammar, prelude and executable corpus. Zed expresses a loop as a current tuple and simultaneous next values. In Euclid's algorithm, the next divisor and remainder both read the old pair. A dependency graph can expose independence without guessing whether a prior assignment meant the old value or the new one. Metal can try this internally on a recognized loop while keeping sequential source semantics. A swap and a sequential overwrite must produce different results.

In the [benchmark program](program.zed), the Rust bootstrap compiler rejected a bare `a mod b` inside `while b > 0` with `E_UNHANDLED_FAILURE`. The diagnostic distinguished a local handler from adding a possible failure to the function's interface. We used `else #divByZero -> 0` on the unreachable path. All five jobs matched the oracle for all nine seeds, and all nine truncated streams failed as expected. A useful Metal diagnostic would tell users when a proposed fix changes the caller's obligations.

* The [staging model][z-change] distinguishes compile-time values, initialization, loop depth, changing inputs and transient work. The [effect analysis][z-effects] treats reading, writing and repeatable writes separately. A repeatable write may tolerate a retry but skipping it can still change the result. Test that moving a computation out of a zero-trip loop cannot add a failed read or arithmetic trap.
* [Interval propagation][z-range] joins branch results and tracks when exact arithmetic fits a machine word. The [Zed implementation][z-pure] handles all four endpoint products for signed multiplication. For Metal, prove each intermediate operation fits, including mixed-sign products. Never reuse a rule for an exact integer where checked signed overflow is observable.
* A [fold plan][z-fold] records the operation and carrier, and distinguishes exact reassociation from a specified floating-point tree. Metal's checked integers also need care. Adding one to the largest signed word and then subtracting one traps even though the final mathematical sum fits. Require a bound on every intermediate result before changing grouping. Replay the same reduction with different worker counts.
* The [reuse pass][z-reuse] separates the decision to reuse storage from the check of that decision. Returning the original array on an error path may keep it live across a write. A useful Metal test changes only the last use of a buffer and checks that its earlier contents survive whenever the alias remains live.

[p-driver]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/src/main.c#L1784-L1807
[p-gen]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/src/gen/program.c#L863-L905
[p-lsp]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/tools/lsp/lsp.pmr#L85-L87
[p-cache]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/src/parse_cache.h#L57-L163
[p-alloc]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/src/check/places.c#L12-L17
[p-ranges]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/src/gen/ranges.c#L150-L212
[p-effects]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/src/gen/effects.c#L449-L505
[p-ffi]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/src/main.c#L577-L615
[p-host]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/website/wasm/pomar.js#L336-L349
[p-gl]: https://github.com/bbodi/pomarlang/blob/b5e8c70a259827bb003e21376a3d7a2b9f443c7a/website/wasm/webgl.mjs#L58-L93
[k-route]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/core/build.zig#L612-L666
[k-simplify]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/core/opt/simplify.zig#L1216-L1231
[k-verify]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/core/verify.zig#L309-L355
[k-bounds]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/core/bounds.zig#L82-L110
[k-pass]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/core/opt/pipeline.zig#L1-L30
[k-diag]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/diag.zig
[k-fixes]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/driver/fixes.zig#L67-L84
[k-std]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/std_index.zig
[k-store]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/body_store.zig#L1-L37
[k-cache]: https://github.com/kovalang-org/kova/blob/4a37c149686522e5671fa9883149cfcd32652129/src/core/fragment_cache.zig
[raft-majority]: https://github.com/kovalang-org/raft/blob/a411f60b3f94867a30a831dd49ee006108e6f8cf/src/quorum/majority.kova#L106-L140
[raft-node]: https://github.com/kovalang-org/raft/blob/a411f60b3f94867a30a831dd49ee006108e6f8cf/src/rawnode.kova#L113-L170
[raft-cases]: https://github.com/kovalang-org/raft/blob/a411f60b3f94867a30a831dd49ee006108e6f8cf/src/quorum/datadriven.test.kova#L28-L54
[z-design]: https://github.com/ZedPL/zedc/blob/422ef46805446bece9b76e9cb7b4e18400b52357/design/README.md
[z-change]: https://github.com/ZedPL/zedc/blob/422ef46805446bece9b76e9cb7b4e18400b52357/crates/zed-stage/src/reactive/model.rs#L12-L26
[z-effects]: https://github.com/ZedPL/zedc/blob/422ef46805446bece9b76e9cb7b4e18400b52357/zed/selfhost/check/effects.zed
[z-range]: https://github.com/ZedPL/zedc/blob/422ef46805446bece9b76e9cb7b4e18400b52357/crates/zed-opt/src/int_interval_prop.rs
[z-pure]: https://github.com/ZedPL/zedc/blob/422ef46805446bece9b76e9cb7b4e18400b52357/zed/selfhost/opt/int_interval_prop.zed#L25-L64
[z-fold]: https://github.com/ZedPL/zedc/blob/422ef46805446bece9b76e9cb7b4e18400b52357/zed/selfhost/opt/fold_plan.zed
[z-reuse]: https://github.com/ZedPL/zedc/blob/422ef46805446bece9b76e9cb7b4e18400b52357/crates/zed-opt/src/reuse.rs
