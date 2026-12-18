# Tacit port

## Toolchain

- Tacit 0.7.10, prebuilt release `tacit-0.7.10-x86_64-unknown-linux-gnu`
  (LLVM 19 statically linked, `cc` used for linking), from
  https://github.com/weetster/tacit.
- Tag `v0.7.10` is the annotated tag object `30972823b8819a2b509a505ac1e5ba1a9f7e1425`,
  which points at commit `316414ebc2a44dce7b8c6cc4974542a8e7de337f` (checked with
  `gh api`). That commit is also the `git_rev` in the release's
  `share/tacit/toolchain-release.json`. REVISION is that commit. Note: the
  source clone in `src/weetster_tacit` is at `9d9c584`, not the tag; I read it
  only for primitive types and codegen behaviour.
- TOOL `tools/Tacit/bin/tacit`, sha256 `3a26a5e805256989ca4cbd6fb71400c1fdc7b9fd96ff4f20b374161286fbcdb2`.
- License MIT OR Apache-2.0.

## Module

`evaluation/matched/catalogue/tacit.py` (NAME Tacit, KEY tacit, ARTIFACT suite,
LAUNCH `["./suite"]`, RUN_ENV empty, INPUT `"stdin"`).

- Build: `tacit compile suite.taca -o suite` in the build folder, 0.1 to 2 s.
  There are no optimisation flags: `tacit compile` is the only documented route
  to a native executable, and its codegen always runs LLVM at
  `OptimizationLevel::None` (crates/tacit-codegen/src/compile.rs). The build
  works offline with an empty environment (checked under `unshare -rn`,
  `env -i PATH=/usr/bin:/bin HOME=/nonexistent`). The binary links only libc.
- Launch: `<build>/tacit/suite`, with k and the inputs as newline-terminated
  lines on stdin.

## Why stdin

Tacit-Lite has no argument vector by design. The primer (section
"Input/Output Discipline") says portable programs read stdin and should not
assume a process argument vector; the only I/O primitives are `@read`,
`@stdin-slurp`, `@write` and `@exit`. There is no environment reader either.
So the module uses `INPUT = "stdin"`.

## Check results

- `check tacit`: 0 failing launches, 15360 answers checked, slowest launch 0.01 s (edit).
- `check tacit --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.01 s (common).
- Source: one 1603-line file, `suite.taca` (sha256 `0f6ce7e5...898c83b`).
  Every kernel was also type-checked alone with `tacit check`.

## How the tree maps, and where it departs from the shared conventions

- **Program shape.** A Tacit program is one expression. Each kernel is a
  `let qK = lambda vn. ... in` binding, and the driver comes after them.
  (Package `unit`s are the alternative, but they are hash-addressed canonical
  `.tac` files with no hand authoring.) Source is the authoring view (`.taca`).
  ADR 0051 makes this the text Tacit itself token-counts.
- **Loops.** A `while` becomes `@loop init (lambda state. if test then ...
  @loop-step next else @loop-exit state)`. The primer and ADR 0093 say this is
  the only bounded-stack iteration. `rec` recursion pushes a frame on every
  call, with no TCO guarantee. The loop state is the variables the body changes
  that are live at the loop head (`functional.py`'s `live`/`writes`). One such
  variable gives an Int state named after it (`let vi = @loop vi (lambda vi.
  ...)`). Several give a record `{vi: .., vx: ..}` named `sN`, read as `sN.vx`.
  Read-only variables, the buffer and the table are captured by the direct
  loop callback.
- **Early return inside a loop.** Tacit has no non-local exit. The state
  record also carries `done` and `answer`. A `return` is
  `@loop-exit {done: 1, answer: x, <current vars>}`, and the code after the
  loop is `if sN.done then sN.answer else <rest>`. An exit from an inner loop
  is passed on to the outer loop's exit the same way.
- **Assignment** is a new `let` of the same `v` name (shadowing). An `if`
  without a `return` is bound to the live variables it changes: one name, a
  record `jN`, or `let _ =` when it only writes the table. An `if` with a
  `return` carries the rest of the block into both branches, as the AILANG
  and ll-lang ports do. This copies a small tail twice in two kernels only:
  `ipv4` and `jumps`, where the copied part is `i += 1` and the loop step.
- **and/or.** Tacit has no boolean operators at all (lexer keywords are only
  let/lambda/rec/if/then/else/match/with/in/unit/module). Every `a and b` is
  `if a then b else @eq 1 0` and `a or b` is `if a then @eq 1 1 else b`. These
  short-circuit exactly like C. The `True`/`False` constructors type-check but
  codegen rejects them ("ctor in expression position"), so I used
  `@eq 1 0`/`@eq 1 1`, the corpus references' own spelling.
- **Strings.** Input bytes live in a byte buffer (`Buf`), which has no length.
  For each input, the driver copies the line into a scratch buffer `arg`
  (`@buf-copy`) and calls `qK arg len`. A string kernel is
  `lambda vs. lambda vlength.`, so `len(s)` is the O(1) parameter `vlength`,
  inlined at each use. `s[i]` is `@buf-get vs i`. A buffer parameter is only
  accepted on an annotated `let` helper. The primer documents this shape;
  unannotated and `rec`-member buffer parameters fail in codegen. So string
  kernels carry `: Buf -> Int -> Int / {effects}`, with the effects derived
  from the tree: Alloc+Div+Mut for the table, Div for loops and `//`/`%`.
  Numeric kernels need no annotation. The copy runs for every input, numeric
  tasks too, which costs a few bytes per input.
- **Table.** `@i64-alloc 257`, the Int-valued compatibility vector that the
  corpus references use, read with `@i64-get` and written with `@i64-set`. The
  newer `i64vec` returns fixed-width `i64`, which `@add` and friends reject
  (operator-overload-failure), and it has no `i64` division. Allocations are
  not zeroed (they are alloca), so `[0]*257` is followed by a `@loop` that
  zeroes 257 slots. Faber and Intent fill their tables with a loop the same
  way.
- **Arithmetic.** Int is 64-bit and `@add`/`@sub`/`@mul` wrap. `@div`/`@mod`
  truncate like C (primer: `@mod -3 2` is `-1`). Unary minus of a constant is
  a negative literal (`-1`). Of a name it is `@sub 0 x`, because there is no
  negation primitive.
- **Driver.** `@stdin-slurp` reads into a 1 MiB stack buffer; it loops `read`
  until EOF. The largest stdin in the study is about 9 KB. k and the numeric
  inputs are parsed with `@parse-i64`. Dispatch is a `match k with | 0 => ...`
  inside a `@loop` over the lines. Each answer is `@fmt-i64` plus
  `@write 1 out w` and `@write 1 "\n" 1` (the primer's output idiom, so two
  syscalls per answer, unbuffered). The program ends in `0`.
- **Layout.** There is no formatter. `tacit render` only views canonical `.tac`
  files and nests every `let` one level deeper, a layout no example uses. So I
  followed the primer and the repository's corpus references:
  - flat `let ... in` chains, indented two spaces;
  - a compound `then` branch in parentheses, with continuation lines aligned
    one space in;
  - guard-style `if c then x else` followed by the rest on the next lines;
  - a one-line `if` when it fits in 100 columns;
  - records written `{f: v}`.

## Toolchain limitations found (reproductions in `probe/Tacit/`)

- `ctor-bool.taca`: `True` in expression position passes `tacit check`, but
  `tacit compile` fails with "codegen does not yet support ctor in expression
  position".
- `buf-param-rec.taca` and `buf-param-let.taca`: a `Buf` parameter on a
  `rec` member, or on an unannotated `let` lambda, passes the checker but
  codegen fails with "buffer argument must be a variable referencing a byte
  buffer binding". The annotated `let f: Buf -> Int -> Int / {...}` form
  works.
- `i64vec-int.taca`: `@add (@i64vec-get t 0) 1` is rejected by the checker
  (by design: typed vectors hold `i64`). That is why the table uses `@i64-alloc`.
- From triage: `@fmt-i64` of the minimum i64 prints only `-`. No fixture
  produces that value.

None of these blocked the port.

## For a reviewer to double-check

- Is the compatibility `@i64-alloc` (Int-valued, as in the corpus) the right
  table choice over `i64vec`?
- Is the explicit zeroing loop acceptable? It adds 257 stores per call for
  table kernels.
- The string kernels take `vlength` as a parameter where C computes `strlen`.
- Early-exit records repeat every state field at each `@loop-step` and
  `@loop-exit`. This is token-heavy, but `@loop`'s state and result must have
  one type.
- The codegen is unoptimised (LLVM O0) with no way to change it, and launches
  are still about 10 ms or less.
