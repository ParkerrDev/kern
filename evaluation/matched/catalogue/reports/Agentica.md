# Agentica port

## Toolchain

- Agentica 0.46.0, the official prebuilt release `agentica-0.46.0-linux-x86_64.tar.gz`
  (SHA-256 verified against the release's SHA256SUMS during triage), matching the
  source clone at commit `828448284c1994424aef65d6fb2901e803e8de24`.
- License: Apache-2.0 WITH LLVM-exception.
- Tool: `tools/Agentica/dist/bin/agentica`,
  sha256 `622dee95b840a912de50a8424f0264a395418b8f5bcf85db5ce2d8f0870db479`.
- Module: `evaluation/matched/catalogue/agentica.py` (NAME `Agentica`, KEY `agentica`).

## Build and launch

```
agentica fmt --check suite.agc            # the build fails if the layout is not fmt's
agentica compile suite.agc -o suite.agcb  # bytecode
launch: <tools>/dist/bin/agentica run -- suite.agcb <k> <inputs...>
```

ARTIFACT is `suite.agcb`. RUN_ENV is empty. Every Agentica program runs on the
bytecode VM (there is no native route). `compile -o` then `run --` is the route the
VM guide (`site/content/vm.md`) documents; it avoids the `_build/` cache and its
source hashing on every launch. The JIT is on by default (`--jit on`) and is left
at its default, as are the scheduler count and GC settings. No flags are added.

## Check results

- `check agentica`: 0 failing launches, 15360 answers checked, slowest launch 0.04 s
  (partition). An earlier run of the same program reported 0.08 s.
- `check agentica --extra`: 0 failing launches, 18580 answers checked, slowest
  launch 0.04 s (partition).
- Build takes well under a second.

## How the trees map

- Each tree maps statement for statement: `while`, `if`/`elsif`/`else`, `return`
  (also as an early exit inside loops), compound assignment (`+=` and the others,
  which the language has), `/` and `%` (documented as truncating, C semantics).
- `and`/`or` are the language's own short-circuit operators (05-syntax.md:
  "`and` and `or` short-circuit"), so no rewriting was needed.
- Int is signed 64-bit and traps on overflow (`RUNTIME-INTEGER-OVERFLOW`), the
  default and only behaviour; nothing was switched off.
- Names: `vn`, `vs`, `vtable` and the other tree variables keep the `v` prefix;
  kernels are `q0`..`q95` in TASKS order. The one emitter temporary is `bytes`.
- Variable scope is per block in Agentica. A scan of all 96 trees found that every
  variable is first assigned directly in the block that contains all its uses, so
  no declaration had to be hoisted.

## Departures from the shared conventions

1. **Scratch table.** Agentica values are immutable and there is no mutable array
   or index assignment (05-syntax.md: "no assignment to fields or indexes").
   `table = [0] * 257` becomes `vtable = List.repeat(0, 257)`, a read is
   `vtable[i]` and a write is the documented functional update
   `vtable = vtable.set(i, v)` (a persistent vector, O(log32 n) per the List
   page). `table[i] += x` becomes `vtable = vtable.set(i, vtable[i] + x)`.
2. **String bytes.** A String has no index (`CHECK-NOT-INDEXABLE`); the documented
   byte read is `s.bytes[i]`. `String.bytes` encodes and copies, so a kernel that
   reads bytes binds `bytes = vs.bytes` once at its top (as the Hale port binds a
   byte view) and indexes `bytes[i]`.
3. **String length.** `vs.bytesize` reads the stored UTF-8 byte count in O(1)
   (`vm/strings.c`, `builtin_bytesize`), so `len(s)` stays inline at each use.
4. **Layout follows `agentica fmt`** exactly, which the build checks with
   `fmt --check`. That means: a final `return v` is written as the bare value `v`
   (also in each branch of a last `if` with an `else`); an `if c` holding only one
   `return` and no `else` becomes the guard `return x if c` when it fits in 119
   columns; fmt's clarifying parentheses are kept (`and` inside `or`, a comparison
   inside a comparison, and mixed `*`, `/`, `%` such as `(a * b) % m`); and a blank
   line follows the multi-line `case` in `main`. These are the formatter's choices,
   ported from `compiler/format/layout.agc` (`clarify?`, `guard_shaped?`,
   `tail_values`); the semantics are unchanged.
5. **Driver.** `System.args()` gives the arguments after the file; `k` and numeric
   inputs use the language's `String.to_i!`. Dispatch is a `case k` with 96 arms
   (the style guide's choice for three or more branches on one value) and each
   answer is printed with `puts`.

## Compiler bugs

None found. `agentica check` and `agentica lint` both pass on the generated suite.

## For a reviewer

- The persistent-vector table update allocates on every write; that is the
  language's only way to change a list, not an emitter choice.
- `agentica compile` leaves a `_build/` folder (its check cache) in the build
  folder; the launch does not use it.
- The JIT is the VM's default on x86-64. If the board wants interpreter-only
  numbers, that would be `--jit off`, which is not the default and was not used.
