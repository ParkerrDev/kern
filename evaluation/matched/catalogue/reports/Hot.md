# Hot port

Module: `evaluation/matched/catalogue/hot.py` (slug `hot`, KEY `hot`).

## Toolchain

- Hot 3.0.24, prebuilt release tarball `hot_3.0.24_linux_x86_64.tar.gz` from
  hot-dev/hot (binary reports commit 991d0cd, the clone HEAD).
- REVISION 991d0cd1815b7c63dfe5cf63d575187247f4cbad, Apache-2.0.
- TOOL `tools/Hot/hot`, sha256 ee6cce8e39c02436aa344d4824ea9be6994d584cdfb3285daa479ff6f27fec40.

## Build and launch

- Build: `hot fmt --check suite.hot` (Hot has no separate compile step for a file).
- Launch: `{tools}/hot run suite.hot` in the build folder. This is the documented
  way to run a single file; it compiles to bytecode and runs on the VM with the
  JIT enabled by default (no flags changed).
- INPUT = "env": `hot run FILE` passes no program arguments and hot-std has no
  stdin reader, so the driver reads `MATCHED_ARGS` with `::hot::env/get`, splits
  on `\n` and drops the empty last field (`butlast`). Numeric inputs are parsed
  with `Int(a)`; each answer is printed with core `println`.

## Check results

- `check hot`: 0 failing launches, 15360 answers checked, slowest launch 2.77 s
  (edit); a rerun after adding LAUNCH, with other agents loading the host, gave
  5.33 s (edit).
- `check hot --extra`: 0 failing launches, 18580 answers checked, slowest
  launch 2.42 s (edit).

## Departures from the shared conventions, and why

- No loops: each `while` is a `fn cond` helper (`q<k>l<n>`) whose first arm runs
  the body and calls itself, and whose default arm returns. Hot eliminates
  only self tail calls (mutual calls hit "recursion limit 4096"), so a loop
  function cannot continue into the rest of the block as Aver's port does.
  It returns to its caller (the functional.py scheme): one value when a single
  variable is live after the loop, else a Map of the live values (punned,
  `{va, vb}`), or `{early: answer}` when a `return` inside the loop fired. The
  caller unpacks the Map into the same names and checks `is-some(r.early)`.
- No mutation: assignment is a new binding of the same `v` name (Hot's
  shadowing). `if test: x = value` becomes `x if(test, value, x)` (`if` is lazy).
  Other `if`s are `if(t, a, b)` when both arms are one expression, else a `cond`
  flow. As in functional.py, the rest of the block is copied into both arms (a
  join function is not possible because it would break self tail calls), which
  makes the source larger (about 54 KB, 2565 lines).
- `and()`/`or()` short-circuit when called directly (hot-std bool.hot), so they
  are kept as is.
- `//` is `Int(div(a, b))`: `div` returns the exact 256-bit Dec quotient and
  `Int` truncates, which is C's division (Hot has no integer-division function;
  the codebase uses `Int(div(...))` and `floor(div(...))`). `%` is `mod`, which is
  documented as C's truncated remainder. Unary minus on a non-constant is
  `sub(0, x)` (Hot has no negation function or prefix minus).
- The string becomes `Bytes(vs)` once per call (rebinding `vs`). `length` on
  Bytes is O(1) and inlined; byte reads give Ints.
- Brackets accept only a bare name or a literal. A read with a computed index
  uses core `get(coll, i)`. A table write with a computed index first binds the
  index to a temporary (`i<n>`), as the docs prescribe.
- The table is `map(range(257), (i) { 0 })`, written by deep-path assignment
  `vtable[i] value`. That builds an updated copy each time (measured: cost grows
  with Vec size), which is the language's semantics; it dominates the slowest
  kernels (edit).
- Parameters carry type annotations (`Int`, `Bytes`, `Vec`; results `Int`,
  `Vec` or `Map`), as in Hot's examples. Annotations are checked on each call.
- Layout: 4-space indent and one-line arms as in the official examples.
  `hot fmt` only normalizes blank lines between top-level forms; the emitted
  text passes `hot fmt --check`.
- Dispatch: `answer fn (k: Int, a: Str)` with a `match k` over integer literals,
  default arm `0`.

## Compiler bugs

None found.

## For a reviewer

- `hot run` keeps a unit-AST cache in `~/.cache/hot` when HOME is set. The
  check runs without HOME; collection keeps os.environ. Measured launch times
  were the same either way (about 0.09 s for a small batch), but the
  environments differ.
- `hot run` also loads every other `.hot` file in the file's folder, so the
  build folder must contain only `suite.hot` (it does).
- `hot run` prints the value of a file's last expression unless it is null; the
  driver ends with `for-each`, which returns null.
- Check the rest-duplication into `cond` arms against the functional.py
  precedent, and whether the per-call type checks on Vec are acceptable.
