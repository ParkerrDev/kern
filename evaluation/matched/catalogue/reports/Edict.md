# Edict: not ported (fixed 64 KiB heap)

## Toolchain

- Edict (edict-lang 1.23.3), https://github.com/Sowiedu/Edict, commit
  e5ba51ad9bf670a60163a3f83ec2e95b13062920, MIT.
- Built by the triage in `tools/Edict/edict/` (`npm ci --ignore-scripts`, `npx tsc`),
  run on Node 26.14.0. Programs are JSON ASTs compiled to WebAssembly by the
  library API (`check` then `compile` then `runDirect`); there is no CLI.

## Result

The port stops before a catalogue module, as PORTING.md directs: no module was
written in the repo (`evaluation/matched/catalogue/edict.py` does not exist) and no
check was run. The study cannot run because of the
memory model, not because of the work needed to emit the trees.

1. **The heap is the initial memory and never grows.** `compile()` declares memory
   as `(initial = max(1, string-table pages), max = maxMemoryPages)`. Neither the
   WASM-side bump allocator (`compile-ir-data.ts`, `closures.ts`) nor the host
   allocator (`allocateHeap` in `builtins/host-helpers.ts`) ever calls
   `memory.grow`. They throw `execution_oom` when the bump pointer passes the
   current size. So a program with a small string table gets one 64 KiB page in
   total, whatever `maxMemoryPages` says. FEATURE_SPEC.md says "Heap size
   configurable via `RunLimits.maxMemoryMb`" (default 1 MB) and `CompileOptions`
   documents `maxMemoryPages` "Default: 16 (= 1MB)". Neither has any effect. This
   is a toolchain bug.
2. **Nothing is ever freed.** Every `substring` (8 bytes), `int64ToString`,
   `string_concat` and every `array_set` (a full 257-slot copy, 1,032 bytes) stays
   allocated until the process ends. `__heap_reset` exists, but only the host can
   call it.
3. **Edict has no way to read a byte without allocating.** There is no char-code
   builtin, so byte i is `string_indexOf(<ASCII table literal>, substring(s, i, i + 1))`,
   which costs 8 heap bytes per read. `string_indexOf` has no start index, so even
   splitting the `args()` JSON string costs at least 8 bytes per JSON byte.

Minimal reproduction: `probe/Edict/heap/repro.mjs` (output in `out.txt`). One
8-byte allocation per step runs out at step ~8,000 (64 KiB). The point is the
same with `maxMemoryPages` 16 and 65536, and `limitInfo.maxMemoryMb` reports 0:

```
heap maxMemoryPages=16: last output "8000", error=execution_oom, limitInfo={"maxMemoryMb":0}
heap maxMemoryPages=65536: last output "8000", error=execution_oom, limitInfo={"maxMemoryMb":0}
```

`probe/Edict/heap/need.py` (output in `need.txt`) runs every shared tree on its
160 fixture inputs and counts byte reads and table writes. With the cheapest
possible Edict representation (8 bytes per read, 1,032 per table write, plus
reading the argument list and printing the answers), **only 24 of the 96 launches
fit in 64 KiB**. Those are the 12 original numeric programs and clock_time, ipv4,
isbn, ones, trailing, mirror, lower_bound, varint, catalan, choose, residue and
inverse. The other 72 need from about 70 KB (adler, roughly 32 KB of reads plus
the argument list) to 480 MB (partition: 465,672 table writes). They would all fit
under the 4 GiB WASM32 ceiling if memory grew, so the blocker is item 1. Since
any failing launch invalidates a collection run, an Edict entry cannot be valid.

Ideas I rejected:
- Padding the program with a large string literal to raise the initial page count
  is a hack, and it would distort the token count.
- Growing `memory` from the launcher, or running each input in a fresh instance,
  goes beyond Edict's documented run API and changes the driver contract. A fresh
  instance per input still fails anyway: one 128-byte edit input needs about
  17 MB.

## Other findings (for a future attempt, should the heap ever grow)

- **No loops and no tail calls.** Every loop must be recursion. The repro's
  `depth` case overflows the V8 stack between 10,000 and 20,000 frames ("Runtime
  error: Maximum call stack size exceeded", exit 1). On the fixtures the longest
  single loop is 5,000 steps (fibonacci, josephus), so a direct-style lowering
  (each loop a function returning its outputs, as in `functional.py`) stays
  under that. A continuation-passing lowering (as in `aver.py`) would nest
  sequential and inner loops and could overflow.
- **`and`/`or` evaluate both sides** (`i32.and`/`i32.or` in
  `compile-ir-scalars.ts`). Under rule 4 they need the `if` form wherever the
  right operand reads a byte (a call), divides or takes a remainder.
- **Int is i32.** All tree scalars would be `Int64`, and literals need an explicit
  `{"kind":"basic","name":"Int64"}` type. Arrays are i32 only (`array_get` and
  `array_set` are host functions on 32-bit slots, and an out-of-range `array_get`
  silently returns 0), so table slots would go through `int64ToInt`/`intToInt64`.
  Some table values may not fit in 32 bits; I did not check this.
- **No string-to-integer builtin**, so the decimal parse would be hand-written.
  `args()` returns a JSON-encoded string, not a list.
- The canonical layout is 4-space `JSON.stringify` output: 25 of the 41 examples
  match `json.dumps(indent=4)` exactly. Every node needs a unique `id`.
- Triage notes a codegen bug: an `if` branch holding a `print` followed by a call
  fails WASM validation, and binding the `print` with `let` works around it.
  I did not re-test it.

## Files

- `probe/Edict/heap/repro.mjs`, `out.txt`: heap and recursion-depth reproductions.
- `probe/Edict/heap/need.py`, `need.txt`: per-task allocation and loop-depth counts.
- No catalogue module was written. The triage launcher `tools/Edict/run.mjs` is
  unchanged.
