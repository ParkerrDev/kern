# Quod port

Module: `evaluation/matched/catalogue/quod.py` (slug `quod`, KEY `quod`).

## Toolchain

- Quod 1.4.0, official release `quod-1.4.0-linux-x64.tar.gz` (the self-hosted compiler, built natively, with z3 4.12.1 beside it).
- Tag v1.4.0 is commit `f8bcbc4026d5d563da5513deef38f1c37bef30c7`. The triage record names the source clone's HEAD `bd1c409`, which is a later commit. REVISION uses the tag.
- TOOL `quod-1.4.0-linux-x64/quod`, sha256 `8a7bdcb1f39647800f806b6486b51854cda9a35296a59ebf93279435eb91d039`.
- Rust host: rustc and cargo 1.99.0 (system), no crates.

## Build and launch

```
quod build suite.quod --target rust --runtime-checks -o .   # proves with z3, then writes suite.rs, strings.rs, console.rs, option.rs
cargo build --release --offline                              # main.rs + the generated modules
cp target/release/suite suite; rm -rf target
```

LAUNCH is `["./suite"]`. The launch is a native binary. No proof runs at launch.

A build takes about 305 s, nearly all of it the default 300 s proof budget.

## Check results

- `check quod`: 0 failing launches, 15360 answers checked, slowest launch 0.23 s (partition).
- `check quod --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.11 s (partition).

## Why this route, and the opt-out

Quod requires `invariant` and `decreases` on every loop. The emitter produces them mechanically:

- Every loop gets `invariant true`.
- The measure is read off the guard. It is the distance between the two sides of the first ordering comparison (`b - a` for `a < b` or `a <= b`, `a - b` for `a > b` or `a >= b`, with `- 0` dropped).
- For an `==` or `!=` guard (only trailing and inverse), the measure is the guard variable that the body steps. It is written `vx` when the body divides or subtracts, and `-vx` when the body counts up.

The whole suite cannot be proved:

- collatz has no known termination measure.
- trailing (n = 0) and inverse (n a multiple of 1009) do not terminate on every int.
- Many reads are indexed by input content (`table[s[i] - 48]`, `s[i + 1]` in loops that step by 2).

A full check with `--budget 0` took 21.5 min: 82 kernels had failing obligations (136 index bounds, 33 slice bounds, 10 divisors, 13 measures). Only 14 kernels proved, and the driver proved.

Quod documents no assumed or unchecked measure, and no `assume`:

- `quod run`, the evaluator, refuses any program that is not fully proved. Its options give no way around that (`--skip-proofs` is refused outside `build`).
- `quod run` also always writes a notice on stderr when it reuses a cached proof ("was verified earlier"). That would fail the empty-stderr rule even for a proved program.

The documented opt-out is `quod build --runtime-checks`: it builds even if some proofs fail, and turns their contracts into run-time assertions. It is used uniformly for the whole program. The generated targets (Python, C#, Rust) are libraries with no entry point. Quod's own compiler, a whole program in Quod, ships the same way: `quod build --target rust`, then a small hand-written `bin/quod/main.rs` that gives the program its arguments and capabilities, then `cargo build --release` (selfhost/rust/README.md). The port does the same with a 9-line `main.rs`. It collects argv into `Seq<Seq<char>>` and calls the generated `suite::main(&args, &console::Console::new())`. All parsing, dispatch and printing are Quod. I chose Rust over the default Python target for two reasons: it is the documented route of a standalone Quod executable, and its `int` is the default `--int 64` (a checked 64-bit int that panics on overflow). In the evaluator and in Python, `int` is unbounded.

## Departures from shared conventions

- **Host shim in Rust (rule 9).** `main.rs` (9 lines) and a minimal `Cargo.toml` (default release profile, no extra flags) are not Quod. They are counted in `files()` and so in tokens. The shim exists because the only Quod-native runner refuses unproved programs. It is the same host pattern Quod's own binary uses.
- **Run-time checks that come with the opt-out.**
  - Quod checks at run time the functions that are not proved, and everything that relies on them.
  - Because some kernels never prove, `run` and `main` are always in that set, and so are the functions they call (`strings.is_int`, `parse_int`, `int_to_string`, `join`, `console.say`).
  - The generated code therefore re-evaluates their postconditions. For example, `join` and `int_to_string` are computed twice, and `parse_int` re-checks `is_int`.
  - In the kernels themselves, the only checks are the `invariant true` lines, which are `if !(true) { panic!(..) }` and compile to nothing.
  - This cost belongs to the language's opt-out, not to the port.
- **Default 300 s proof budget.** The full proof does not fit the 15 min build limit. With the default budget, about half the obligations are left "not attempted". The generated code is the same either way: in both builds all kernels, `zeros`, `run` and `main` are runtime-checked. The only extra checks are the no-op `invariant true` ones in the 14 kernels that would otherwise prove. I checked that the suite's only run-time checks are loop invariants (256 `true`, 2 in `zeros`, 2 for `1 <= i` in `main`).
- **Scratch table.** It is a `seq<int>` (Quod has no mutable array), made per call by a `zeros(257)` helper that pushes zeros. Pushing is in place in the Rust target. A write is Quod's functional update `vtable = vtable[..i] + [x] + vtable[i + 1..]`, which copies 257 elements in the Rust target. In reach, the one write with a computed index binds it once (`let at = ...;`) instead of evaluating it twice.
- **Strings.** A string is `seq<char>` (`Vec<char>` in Rust). A byte is `code(vs[i])`, and `len(vs)` is O(1) and inlined.
- **Division.** `/` and `%` are Euclidean. The fixtures agree with C, and both checks pass.
- **Number parsing.** The driver uses `number(a) = if strings.is_int(a) { strings.parse_int(a) } else { 0 }`. `parse_int` requires `is_int`, so the guard is the language's way to call it.
- **Output.** Answers are collected and written with one `console.say(c, strings.join(out, "\n"))`, because `say` flushes on every call.
- **Layout.** There is no formatter (`quod parse` prints a normalised form that rewrites `string` to `seq<char>` and drops imports), so the layout follows the official examples: 2-space indent, clauses on their own lines and `{` alone after them, no compound assignment, `else if`, and a final expression for the last return.

## Compiler bugs

None found.

## For a reviewer

- Decide whether the Rust shim and `--runtime-checks` are acceptable for this entry. The alternative is to record Quod as unable to run the study: the evaluator only runs fully proved programs, and termination of collatz, trailing and inverse cannot be proved without changing the algorithms or adding input preconditions.
- The measures for collatz (`vx - 1`) and inverse (`-vx`) are honest descriptions of the loop's motion, but they are not proved. Quod does not check `decreases` at run time.
- Build time (about 5 min) depends on the proof budget, which is wall-clock based. A slower host leaves more obligations unattempted, but as shown above that does not change the program's behaviour.
- Scratch files are in `<workspace>/work/Quod/`. `b1/check.json` holds the full `--budget 0` diagnostics. `gen/col.quod` is a 30-line program that `quod check` rejects for its collatz measure, which shows that `quod run` would refuse it.
