# Omega (CathedralOS) port

Module: `evaluation/matched/catalogue/omega_cathedral.py` (NAME `OmegaCathedral`,
DISPLAY `Omega (CathedralOS)`, KEY `omc`). This is not Drake Stapleton's Omega
(`evaluation/matched/omega.py`).

## Toolchain

- Prebuilt release v0.1.0-alpha.6, x86_64-unknown-linux-gnu, from
  https://github.com/CathedralOS/Omega (tag commit
  1f637f429c3828bdaf7a2cb21bbcc8a3630395e7, checked with `git ls-remote`).
  License MIT OR Apache-2.0.
- TOOL `omega-0.1.0-alpha.6-x86_64-unknown-linux-gnu/bin/omega` under
  `tools/OmegaCathedral/`, sha256
  045581b3bb25e8c7664cb45569d70153428a64cb47bc145f4e5000db12a9dfcb. The binary
  finds its bundled library through `../lib/omega`, so the whole extracted
  folder is the installation.

## Build and launch

- Files: `main.omg` (helpers, 96 kernels, driver) and `build.omg` (bundled
  `system` dependency, grants StandardOutput and ProcessArguments, binds
  `linux_x86_64::ProgramEntry` to `start`).
- Build: `OMEGA_CACHE_DIR=<build folder>/cache omega build --offline build.omg`
  (about 2 to 3 s). The cache stays in the build folder; nothing is written to
  `~/.cache/CathedralOS`.
- Launch: `build/omega-program k a1 a2 ...` (static ELF, no libc). RUN_ENV is
  empty. ARTIFACT is `build/omega-program`.
- Release route: `omega build` is the documented way to publish a native
  program; `omega run` interprets Psi instead. The default build runs the
  compiler's own native optimization stage (`SelectedInstructions ->
  OptimizedInstructions`, seen with `--stats`). Optional named optimizations are
  enabled only by name in build.omg (`builder.optimizations.enable`), the spec
  says no default or build mode enables them, and no bundled sample selects
  any, so none are selected here. No extra flags.
- The build prints many "unused machine" warnings for library code on stderr;
  the program itself prints nothing on stderr.

## Check results

- `check omega_cathedral`: 0 failing launches, 15360 answers checked, slowest
  launch 0.01 s (edit).
- `check omega_cathedral --extra`: 0 failing launches, 18580 answers checked,
  slowest launch 0.01 s (edit).
- The generated `main.omg` and `build.omg` pass `omega source format --check`
  unchanged (the emitter produces formatter output).

## Departures from the shared conventions, and why

1. Loops. Omega has no loop statement; repetition is a tail call to a machine.
   Each kernel declares `data Q<k>` with the tree's variables (`vn`, `vi`,
   `vtable`, ...), creates it with `mutable st: Q<k>;` and passes it by
   `@mutable` reference to nested machines, the style the bundled samples use
   for stateful algorithms (for example `samples/programs/arithmetic/prime_sieve`).
   Variables are therefore spelled `st.vi`, and the string is the parameter `vs`.
   Each `while` is a nested machine `w<n>` whose body is
   `transition test { true -> {body; w<n>(...)}, false -> {code after the loop} }`.
   An `if` containing a loop or a return becomes a `transition`; when both of
   its arms fall through into more code, that code becomes one nested machine
   `j<n>` called from both arms, so no statement is duplicated. An `if` with no
   loop or return stays a statement-level `match cond { true -> {...}, false -> {...} };`.
   Control flow, early exits and operation order are those of the tree.
2. Termination. The loops have no ranking the checker could verify, so every
   machine that can reach a cycle declares `terminates?`, the documented opt-out
   (spec `wiki/spec/language/termination.md`). The emitter computes this per
   machine from the call graph, and `crashes? Trap` the same way.
3. Integers are `i64`. Omega's default (Exact) arithmetic must be proved not to
   overflow at compile time, which is impossible for these kernels, so every
   `+ - * // %` uses the Trapping operator (`+!`, `-!`, `*!`, `/!`, `%!`): exact
   result or a trap on overflow, zero divisor or `MIN / -1`. Quotient and
   remainder truncate as in C. This is the checked analogue of the Rust port.
   A trap halts with SIGILL (exit 132), which the check would report; none occurs.
4. Unary minus: a negated constant is written as the literal (`-1`); `-v` is
   `0 -! st.vv`.
5. Indexing must be proved in bounds and has no runtime fallback, so the
   prelude has three small helpers that check and `crash Trap` otherwise:
   `byte(vs, i)` (byte as i64), `slot(i)` (ensures `0 <= result < 257`, used
   as `st.vtable[slot(i)]` for reads and writes) and `length(vs)`.
6. String length: `s.length` is O(1), so it is inlined. As a direct comparison
   operand it is `vs.length` (Omega compares mixed signed and unsigned integers
   exactly); inside arithmetic it is `length(vs)`, a trapping u64 to i64
   conversion from core's `numeric_conversion`.
7. `table = [0] * 257` emits no statement: the table is a field of the
   zero-initialized record, and every such assignment in the trees is a
   top-level statement run once per call.
8. Driver. Arguments come from the system package's
   `ProcessArgumentReader::read_argument` into a 4096-byte buffer per argument.
   The library's only integer parser (`|arguments|::parse_u64`) parses named
   `--name=value` options, not positional ones, and there is no integer
   formatter, so the driver parses decimal digits by hand (trapping arithmetic)
   and formats answers by hand (with sign). Each answer is written with
   `Console::write_line` (one write per line, no buffering). Dispatch is a
   96-arm `transition k`.
9. `&&` and `||` short-circuit natively, so they are kept as is.

## Compiler bugs

None found by this port; the first generated program compiled and passed. The
triage notes (`omega packages update --offline` fails in alpha.6) do not affect
`omega build --offline` with only the bundled `system` package.

## For a reviewer

- The record-and-`@mutable` style puts every variable in memory behind one
  reference; that is the language's idiom, not a tuning choice, but it is the
  main structural difference from the C kernels.
- The helpers `byte`, `slot`, `length` are calls the optimizer may or may not
  inline; they stand in for bounds checks that the language demands.
- `DISPLAY` is an extra attribute beyond the catalogue interface, for the
  board name, since NAME must equal the tools folder.
- A trap dumps core under systemd-coredump; none happens in the check runs.
