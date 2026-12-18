# LLMLang port

## Toolchain

- llmlang 0.5.0 (`llmlang --version`), clone of paulprogrammer/llmlang at
  `75222b0b2d5286dff5d3a60c2b921a0d7237624e`, LLVM 23.1.7 (system libLLVM).
- License: GPLv3 with the llmlang Runtime Exception. LICENSE does not say
  "only" or "or later", so the module records
  `GPL-3.0 WITH AdditionRef-llmlang-runtime-exception`.
- `TOOL = "llmlang"`, sha256 `74fde75f91fe527eeb186b700aa0f4fe6cd19eff274c7a27ad6caeb4a3611cba`.
- `tools/LLMLang/` now holds more than the compiler. llm-clang, the documented
  driver, looks for the runtime next to itself, so I copied these from the
  same clone with `cp -a`, which keeps the timestamps:
  `llm-clang`, `src/runtime/`, `lib/`, `target/runtime/` (the C runtime
  objects and `libllm_rt.a`) and
  `target/components/rust/bytes+db+http+join+json+memory+tasks/` (the Rust
  component archive the triage build made). Because the timestamps match,
  llm-clang rebuilds nothing, never calls cargo, and links offline in about
  0.6 s. The folder is 12 MB.

## Build and launch

- Module: `evaluation/matched/catalogue/llmlang.py`, `INPUT = "stdin"`.
- Build, in the build folder:
  `PATH=<tools>:$PATH <tools>/llm-clang suite.llm -o suite`. This runs
  `llmlang` at its fixed `default<O3>` pipeline for `--cpu native`, the
  default. It then links the runtime archive and the component archive, and
  copies `libllm_opencl.so` into the folder, where the runtime dlopens it.
  No extra flags.
- Launch: `suite`. Its stdin gets k and then the inputs, one per line.

## Check results

- `check llmlang`: 0 failing launches, 15360 answers, slowest launch 0.04 s (common).
- `check llmlang --extra`: 0 failing launches, 18580 answers, slowest launch
  0.04 s (common; an earlier run gave 0.05 s for pairs).

## Departures from the shared conventions, and why

1. **Input on stdin.** llmlang has no argv: no argc/argv reaches `main`
   anywhere in the compiler or runtime. `( 0` reads one line from fd 0 and
   returns null at EOF, which is the documented Read operator, so stdin is
   used, not env. Lines are limited to 4095 bytes; inputs are at most 256.
2. **Loops.** There is no loop construct. Each `while` becomes a recursive
   function `qNwK` that takes the variables still live. Its exit branch
   carries the rest of the block, which is the spec's canonical loop
   (LLM_SPEC section 8, and how the probe's `adl` ends). So every helper
   returns the kernel's answer, and an early `return` is just that value.
   This avoids returning several values, which would need a shape instance
   allocated at every loop exit. Integer-only helpers compile to loops.
   Helpers that take the `bytes` input cannot be tail calls, because
   llmlang refcounts and drops a string argument after the call. They
   recurse instead, at most about 8.5k frames deep in this field. A test
   in work/LLMLang ran 100k frames of such a helper without trouble.
3. **No mutable locals.** A reassignment is a new `L` binding of the same `v`
   name.
   - An `if` without `return` that changes one live variable becomes
     `L vx ? test a b`.
   - One that changes none (only table writes) becomes `. ? test S... 0`.
   - Any other `if` (one with a `return`, or one that changes two or more
     live variables: root, totient, factors, water, lower_bound, makespan,
     debounce) carries the rest of the block into both branches, as the
     functional emitter does.
4. **Table.** `# Tab v` and `L vtable N Tab 257`. Shape storage starts zeroed
   (CHANGELOG, "Shape storage starts zeroed"; `llm_alloc` zeroes), so there
   is no fill loop. Reads are `G $ vtable v i` and writes `S $ vtable v i x`.
   S writes in place, and helpers borrow the instance (`vtable:Tab`).
5. **and/or.** llmlang has only bitwise `&`, `|`, which its own tests use on
   0/1 flags. They evaluate both sides. Every BoolOp operand in the trees is
   a comparison or a BoolOp, so the results are 0/1. Applied mechanically:
   an operand after the first that contains a subscript, call, `//` or `%`
   becomes `? a b 0` (and) or `? a 1 b` (or). The others keep `&` and `|`.
6. **Missing comparisons.** There is no `!=`, `<=` or `>=`, and `>` is the
   move token, so greater-than is `gt` (and `lt` is used for symmetry).
   When an `if` or `while` tests a negated comparison, the emitter tests the
   opposite one and swaps the branches. As a value, the comparison becomes
   `? c 0 1`.
7. **Remainder.** There is no `%` operator (`%` is money). The prelude
   defines `: rem a:int b:int - $ a * / $ a $ b $ b`, the idiom from the
   triage notes, as a function so that each operand runs once. `/` is
   `sdiv` (it truncates) and i64 wraps, so this matches C.
8. **Strings.** The input is converted once in the driver with
   `@1 from_str` to `bytes`, because `at` only reads `bytes`. Byte i is
   `@2 at $ vs i`. `@1 len $ vs` is O(1) (a stored length), so it stays
   inline. Numbers and k are parsed with `I num int`.
9. **Typed parameters.** Every helper parameter is typed (`:int`, `:bytes`,
   `:Tab`). The triage notes and spec 3e recommend this; it keeps ownership
   inference from treating ints as pointers.
10. **Layout.** There is no formatter. I followed the repository's tests:
    four-space bodies, `L` and `.` chains at one level, `?` branches four
    deeper. The 96-way dispatch in `run` is a flat `?` ladder rather than
    96 levels of nesting.
11. **Output.** `) 1 sc str x "\n"` is one write(2) per answer. That is the
    language's own way to print, with no extra buffering.

## Compiler behaviour worth knowing (no bugs found)

- **Implicit parallelism hoisting is on by default.** The default is
  `--parallel 50`, which is documented. In smoothing (q29), the left operand
  of `(...) // 4` crosses the threshold, so every iteration `llm_fork`s it
  onto a worker thread and joins, two levels deep. The answers are correct.
  It costs time and is the language's documented default, so it is left
  on. No other kernel forks (2 `llm_fork` in the whole IR).
- A branch-dependent move of a string (`> vs` on one branch only) is E009, so
  moving the input into each recursive step (which would make the calls
  tail calls) is impossible; borrowing with `$` is the only form that
  compiles.
- I found no compiler bugs. Every program passed on the first build.

## For a reviewer to double-check

- Whether shipping the prebuilt runtime and Rust component archive in
  `tools/LLMLang/` is acceptable. llm-clang would otherwise rebuild them:
  the C runtime with clang, and the components with cargo, which needs the
  crates in `~/.cargo`.
- The `&`/`|` choice for and/or (point 5) and the branch swap for negated
  tests (point 6).
- The rest-of-block duplication into both branches for the seven tasks
  listed in point 3, which inflates their token counts a little.
