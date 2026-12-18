# ll-lang port

## Toolchain

- ll-lang 1.2.2: the official prebuilt `lllc-linux-x64.tar.gz` from the v1.2.2
  release (SHA-256 checked against `bootstrap/lllc-bootstrap.lock.json` during triage).
  Tag v1.2.2 is commit `a174718d341a9b2d668d762f1be664a95503c84a` (REVISION). The
  source clone used for reading docs is at `0db8a62d485584561da2162d2b126374cc413cc7`.
- License: Apache-2.0.
- Tool: `tools/ll-lang/lllc`, sha256
  `aad026b020c48f3e1db1237ceb896b297ed659f3b7890435320dfffeb40d0fc6`.
- Added to the tools folder: `tools/ll-lang/stdlib/src/Maybe.lll`, fetched from tag
  v1.2.2 (identical to the clone's copy), sha256
  `34a1699e1d858f47a3adddb610025041f4f3c3967f83945567d04fb7f5353f59`. The release
  tarball ships no stdlib, and lllc needs this source to resolve `import Std.Maybe`.
  `build` checks the digest before using it.
- Module: `evaluation/matched/catalogue/lllang.py` (NAME `ll-lang`, KEY `lllang`).

## Build and launch

```
LL_STDLIB_PATH=<tools>/stdlib/src lllc build Suite.lll
    # writes Prelude.fs, Maybe.fs, Suite.fs and its own Suite.fsproj
(Suite.fsproj is then rewritten with the F# entry's project)
/usr/share/dotnet/dotnet build -c Release -o out --nologo -p:UseSharedCompilation=false -p:NuGetAudit=false
launch: <release>/dotnet10/usr/share/dotnet/dotnet out/Suite.dll <k> <inputs...>
```

ARTIFACT is `out/Suite.dll`. RUN_ENV is empty. The project is `build.PROJECT`
(net10.0) with `<RootNamespace>Suite</RootNamespace>`, exactly as `toolchains.files`
makes it for the F# entry, except that it lists three Compile items (Prelude.fs,
Maybe.fs, Suite.fs, the order lllc emits) instead of one. The `dotnet build` flags
are taken from `toolchains.NET`. The launch uses the same private .NET 10 runtime
path and `dotnet out/Suite.dll` form as the F# entry. lllc's own generated fsproj
(which adds `LangVersion preview`) is discarded. lllc itself is the
self-contained release binary. Build takes 3 to 8 s.

Note: the private `dotnet10` folder holds only the 10.0.14 runtime and no SDK
(`dotnet --list-sdks` prints none), so, like the Calor entry, the build runs on the
system SDK, now 11.0.101, which pulls FSharp.Core 11.0.102. The F# entry's existing
build (`built5/fs`) was made with SDK 10.0.114 and FSharp.Core 10.0.114. If that
entry is rebuilt today it gets the same SDK as this one; if it is not, the two F#
builds differ in F# compiler and FSharp.Core version.

## Check results

- `check lllang`: 0 failing launches, 15360 answers checked, slowest launch 0.77 s
  (partition). A second run under load reported 1.42 s (partition).
- `check lllang --extra`: 0 failing launches, 18580 answers checked, slowest launch
  0.75 s (partition); a second run 0.84 s.

## How the trees map

ll-lang has no loops, no mutation, no boolean `and`/`or`, no remainder operator and
no array. The emitter (functional.py's live-variable lowering, reused via
`functional.live` and `functional.writes`) does this:

- `while` becomes a self tail-recursive top-level function `qNwK` over the
  variables the loop needs (sorted), which returns the variables live after the
  loop: one Int directly, several as a tuple bound with `let (va, vb) = ...`. A
  loop containing an early `return` returns a leading `Maybe`
  (`(Some answer, 0, ...)` or `(None, va, ...)`), and the caller `match`es it. The
  F# compiler turns the self tail calls into loops (a 10^7-iteration kernel runs
  in 53 ms with no stack growth).
- Reassignment is a new layout binding of the same name (`vx = vx + 1`), which
  ll-lang and F# allow as shadowing. Tree names keep the `v` prefix; kernels are
  `q0`..`q95`; emitter temporaries are `qNwK`, `cK` (boolean tests) and `rK`
  (early answers).
- An `if` without a `return` inside becomes an if-expression bound to the variables
  it changes (`vv =` / `if c` / `getAt vtable vj + 1` / `else vv`). An `if` with a
  `return` inside carries the rest of the block into both branches; in 2 trees
  (ipv4, jumps) this duplicates the loop's `vi = vi + 1` and recursive call.
- `a and b` is `if a` / `b` / `else false`; `a or b` is `if a` / `true` /
  `else b` (the stdlib's own form, e.g. `Std.Math.betweenInt` and the Lexer). The
  block is bound to a temporary `cK` just before the `if` or loop test that uses
  it, so the right operand runs only when C would run it. ll-lang has no boolean
  operator at all (`a && b` is a type error, E001), so rule 4's conditional form
  applies to every `and`/`or`, faulting or not.
- `a % b` is `rem a b` with `rem(a Int)(b Int) = a - a / b * b` (the docs' own
  mod idiom, e.g. `x == (x / 2 * 2)`), evaluated once per operand. Int is int64,
  `/` truncates, and arithmetic is unchecked (F#'s default wraps), the language's
  documented behaviour; nothing was switched off.
- Unary minus is `0 - x` (ll-lang has no negative literal or prefix minus; the
  stdlib writes `0 - 1`).
- `table = [0] * 257` is `zeros 257`, an immutable `List[Int]`; `table[i]` is
  `getAt vtable i` and `table[i] = v` is `vtable = setAt vtable i v`. Both helpers
  walk the list (O(i)); `setAt` rebuilds the prefix. This is the language's
  functional update: ll-lang has no array and no list-update function. The prelude
  does document `listAt`, but in the F# backend it is
  `List.length` plus `List.item` (O(n) on every read, wrapped in a Maybe), so the
  suite uses the plain recursive `getAt` that pairs with `setAt`. Std.Map (a
  red-black tree) was considered; it needs one more stdlib import and costs about
  2000 node allocations just to fill 257 zeros on every call.
- `s[i]` is `byteAt vs i`, the one character of `strSlice s i 1` through
  `strChars` and `charToInt` (O(1)); ll-lang has no indexed character read.
  `len(s)` is `strLen vs` (O(1), `String.Length`), inlined at each use.
- Layout: ll-lang has no formatter, so the source follows the user guide's examples:
  two-space indent, `else x` on one line, `else if` chains, `match` arms as
  `| pat -> expr` with multi-line bodies indented under the arm.

## Driver

`main` matches `getArgs` (a `List[Str]`, the program name already dropped), parses
k and numeric inputs with `num(a Str) = maybeWithDefault 0 (strToInt a)` (the
documented `strToInt`, `Int64.TryParse` in the F# prelude), dispatches with
`match k | 0 -> q0 (num a) | ...` and prints each answer with
`printfn (intToStr ...)` (Console.WriteLine, unbuffered beyond .NET's own stdout
handling).

## Departures from the shared conventions

- The program imports `Std.Maybe`. That import is what makes lllc emit its
  import-mode prelude, which defines the documented `strToInt`,
  `maybeWithDefault`, `Some`/`None`. Without it the single-file prelude lacks
  them (see bugs). The import adds Prelude.fs and Maybe.fs to the build;
  Maybe.fs also carries Std.Maybe's own self-test value, which is compiled but
  never evaluated (stdout matches exactly).
- Three Compile items instead of one in the F# entry's project (above).
- The build runs on the system .NET SDK 11.0.101, not a private .NET 10 SDK,
  because none exists (above).
- lllc drops ll-lang's parameter type annotations when it emits F#. F# infers
  every type (int64 from the `0L`-style literals), and all the functions land in
  `let rec ... and ...` groups.

## Compiler bugs and gaps found

1. Single-file F# prelude gap. `lllc build` type-checks `strToInt`,
   `maybeWithDefault` and `listAt`, but the F# prelude it inlines in single-file
   mode does not define them, so the F# does not compile. Reproduction:
   `probe/ll-lang/prelude-gap.lll`. The import-mode `Prelude.fs` has them.
2. Without `import Std.Maybe`, `Some` and `None` are unbound (E002), although the
   docs present Maybe as a core type.
3. The release tarball has no stdlib, so any `import Std.*` needs the stdlib source
   and `LL_STDLIB_PATH`. Without that, the import silently resolves nothing and
   names are unbound.
4. `lllc build X.lll` overwrites an existing `X.fsproj` in import mode. In
   single-file mode it suggests `dotnet build X.fs`, which does not work.
5. Docs name `strToChars`; the compiler's builtin is `strChars`.

## For a reviewer

- The table cost is O(index) per read and write: this is the price of ll-lang's
  list-only data model, not of the port. The slowest launch is under 1.5 s.
- Check that the Std.Maybe import, used to reach the documented `strToInt`, is
  acceptable, rather than hand-parsing digits in a single-file build.
- The SDK and FSharp.Core version difference from the existing F# entry build is
  noted above.
