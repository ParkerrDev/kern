# AILANG port

Module: `evaluation/matched/catalogue/ailang.py` (slug `ailang`).

## Toolchain

- Source: https://github.com/sunholo-data/ailang, commit
  `898853dc94477a657b6712d80dd0add049f5ac16` (dev branch, the day after tag
  v1.0.2; `ailang version` prints `dev`). VERSION is recorded as `1.0.2+898853d`.
- License: Apache-2.0.
- Binary: `tools/AILANG/ailang`, built by triage with
  `go build -o .../tools/AILANG/ailang ./cmd/ailang` (Go 1.26.11),
  sha256 `d87d85a1f5e0558181630cab23fdb278086807253877ea4d16e2042c0b67b8c4`.

## Build and launch

Files: `suite.ail` (96 kernels, their loop helpers and the driver) and a
four-line `ailang.toml` package manifest.

Build (inside the build folder):

```
ailang fmt --check suite.ail
ailang check --strict-bytecode suite.ail
```

Launch:

```
ailang run --caps IO,Env --bytecode <folder>/suite.ail -- <k> <inputs...>
```

There is no ahead-of-time artifact: every launch parses, type checks and
compiles the file to bytecode, then runs it on the VM (ARTIFACT is the source).

### Why `--bytecode` (rule 7)

AILANG ships two engines in one binary: the reference tree evaluator (the
default of `ailang run`, described as the specification oracle) and the
bytecode VM (`--bytecode`). The bytecode VM guide (`docs/docs/guides/bytecode-vm.md`)
says the VM is "much faster on compute-heavy code" and that both are covered by
the 1.0 output guarantee. The Go interop guide (`docs/docs/guides/go-interop.md`)
names `ailang run --bytecode` as the way a host runs an AILANG program as a
child process (with `--strict-bytecode` only "in CI"), and the docs' production
example (Stapledon's Voyage) runs that way. The matched study is exactly
"another process launches the program", so the launch uses `--bytecode`.
`--strict-bytecode` is used at build time (`check`) to prove nothing falls
back to the evaluator; a `--strict-bytecode` run gives the same answers.
Note: the docs mark the `--bytecode` flag spelling as Experimental in the 1.x
stability promise. On a 100 KB adler input the VM launch took 0.35 s against
0.91 s on the evaluator. `--release` only erases the Debug effect, which the
program does not use, so it is not passed.

## Check results

- `check ailang`: 0 failing launches, 15360 answers checked, slowest launch
  1.74 s (partition); a rerun under load from other agents gave 2.38 s.
- `check ailang --extra`: 0 failing launches, 18580 answers checked, slowest
  launch 1.79 s (partition).

## Departures from the shared conventions

1. No loops (rule 1 idiom). Each `while` becomes a top-level tail-recursive
   helper `qKlN(...)` whose parameters are the variables live into the loop
   (the same liveness lowering as `functional.py`, whose `live` and `writes`
   it imports). It returns the loop outputs read later, as a tuple when more
   than one. A loop that can `return` returns `(Option[int], outputs...)`:
   `Some(answer)` is the early exit, `None` the normal one, and the caller
   `match`es on it. In the early-exit tuple the other outputs are dummies
   (`0`, or the current `vtable`).
2. No mutation. Every assignment is a shadowing `let`, so the tree names stay
   `vn`, `vs`, `vi`, `vtable` throughout. An `if` without a `return` is a
   let-bound `if` expression yielding the variables it changes and that are
   read later (a branch ending in `let vx = E` with value `vx` is written as
   `E`). An `if` that contains a `return` becomes a final `if` expression
   with the rest of the block in the non-returning branch. In two kernels
   (ipv4, jumps) neither branch always returns, so the short continuation
   (`let vi = vi + 1` and the recursive call) appears in both branches.
3. Scratch table: `A.make(257, 0)`, reads `A.get`, writes `A.set` (the
   documented functional update, which copies all 257 slots per write; the
   docs suggest `updateMany` for batched writes, but batching would reorder
   the tree, so it is not used).
4. Strings: AILANG strings have no byte indexing and `std/string.length`
   counts code points in O(n). Each string kernel rebinds `vs` once to
   `A.fromList(toInts(fromString(vs)))` (UTF-8 bytes as an `Array[int]`, via a
   list), then uses `A.get(vs, i)` and the O(1) `A.length(vs)` inline (rule 5).
5. `&&` and `||` are short-circuit in AILANG (documented desugaring to `if`),
   so they are used directly (rule 4). `/` and `%` truncate like Go and C;
   `int` is signed 64-bit and wraps.
6. Driver: `getArgs()` (needs the `Env` effect, hence `--caps IO,Env`),
   `stringToInt` (returns `Option[int]`, `None` maps to 0), a 96-arm
   `match k`, and `println(show(...))` per answer in a tail-recursive walk of
   the argument list.
7. `ailang.toml` (name, version, edition only) is in `files()`, so it is
   part of the counted source. Reason: the collector resolves `suite.ail` to
   an absolute path, and AILANG's MOD010 check derives the expected module
   name from the file path given (`/a/b/suite.ail` must declare
   `module a/b/suite`). Inside a package the manifest's layout decides, so
   `module suite` is accepted. The alternatives (`--relax-modules`,
   `AILANG_RELAX_MODULES=1`) print a warning on stderr.
8. Each launch reads and rewrites the language's default compile cache in
   `<folder>/.ailang/cache/compile/` (a 199 KB `manifest.json` plus per-module
   entries). This is AILANG's default (`AILANG_NO_CACHE=1` would turn it off)
   and is left on. The first launch in a fresh folder fills it; the build's
   `check` does not warm the key the launch uses.
9. Layout: exactly `ailang fmt` output (two-space indent, `;` only before a
   statement that does not start with a statement keyword or identifier,
   `= if ...` bodies moved to an indented line when the first line would pass
   120 columns, minimal parentheses by AILANG precedence). The build runs
   `ailang fmt --check`. Functions are `pure func`, the documented marker for
   effect-free functions.

## Compiler bugs found

None. One usability trap (not a bug in the documented sense): `ailang run
/abs/path/file.ail` outside a package fails MOD010 unless the module is named
after the absolute path, because `CanonicalModuleID` just strips the leading
`/`. Reproduction: any module `module suite` run by absolute path from a folder
with no `ailang.toml` (see `internal/pipeline/pipeline_module.go`,
`validateModulePath`).

## For a reviewer

- The `--bytecode` choice: the evaluator is the default and the "reference";
  the VM is the documented route for child-process hosts. If the board wants
  the default engine instead, drop `--bytecode` from the launch (all answers
  are the same; it is about 2.5x slower on the heavy inputs).
- fmt keeps nested bare `if a then if b then X else {...} else ...` chains
  (q23l1, ipv4) as written; they parse unambiguously and pass `fmt --check`.
- The early-exit dummy values (`0`, `vtable`) are never read.
- Scratch work: `<workspace>/work/AILANG/` (`gen.sh`
  regenerates the suite and diffs it against `ailang fmt`).
