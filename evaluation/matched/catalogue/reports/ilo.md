# ilo port

Module: `evaluation/matched/catalogue/ilo.py` (slug `ilo`, KEY `ilo`, NAME `ilo`).

This is a retry. Triage excluded ilo because its CLI binds arguments one to one to `main`'s parameters. The study now has a stdin channel, and ilo reads stdin (`rdinl`), so the port uses INPUT = "stdin", the same treatment Goth and Tacit got.

## Toolchain

- Source: https://github.com/ilo-lang/ilo at `d3562422114a5824f96ccd474f64391b79ff4674` (main, 2026-10-03), MIT. This is the binary triage built and left in `tools/ilo/`. I did not rebuild or update it.
- VERSION `26.5.0`: what `ilo --version` prints and the version in Cargo.toml. The commit is newer than the last release tag `v26.5` (2026-05-24). Its CHANGELOG has an "Unreleased" section on top of 26.5.
- TOOL `ilo`, sha256 `0004b4bcd901ce3dd5ab26b984d9765d37c71661f6913aa84926acb70b2016b6`.
- Route: the bytecode register VM, which is the default engine. SPEC.md ("Default engine") calls the VM "the default execution path" and "the right default" for most workloads. The Cranelift JIT is opt-in (`--jit`), for long-running hot loops.
- AOT: I checked again with this toolchain. `ilo build suite.ilo -o suite-aot` still fails with `AOT compile error: unsupported opcode 110`. Opcode 110 is `OP_LST` (`src/vm/mod.rs`), the list update `lst`. The Cranelift AOT backend has no lowering for it (`src/vm/compile_cranelift.rs:4519`). `lst` is the only documented list update, and the scratch table needs one, so AOT cannot build the suite. The minimal reproduction is `work/ilo/aot-lst.ilo` (`main>n;xs=rep 3 0;xs=lst xs 1 5;at xs 1`). It prints 5 on the VM and fails `ilo build` at instruction 8. The run route is therefore the documented default, `ilo run`. SPEC.md lists the AOT artifact format as experimental.

## Build and launch

- Build: `ilo check suite.ilo` (the verifier), then `ilo suite.ilo --dense`. The build checks that every kernel equals its formatter line (see 7).
- LAUNCH: `["{tools}/ilo", "run", "--no-hints", "suite.ilo"]`, RUN_ENV `{}`, ARTIFACT `suite.ilo`.
- INPUT `"stdin"`: k, then each input, as newline-terminated lines. ilo parses and verifies the source and compiles it to bytecode on every launch.

## Check results

- `check ilo`: 0 failing launches, 15360 answers checked, slowest launch 0.26 s (partition). A second run while the host was busy gave 0.57 s.
- `check ilo --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.27 s (partition). The busy rerun gave 0.58 s.
- No program fails because of f64 numbers. No fixture, extra input or answer passes 2^53. The largest numeric input is 99999999. The longest string is 256 bytes.

## Departures from the shared conventions

1. **Input on stdin, not argv.** `ilo FILE a b` binds each argument to one declared parameter of the entry function (fixed arity, `ILO-R004 main: expected 2 args, got 4`). A first argument shaped like an identifier is also taken as a function name. There is no argv builtin. The driver reads stdin with `rdinl!!()` (a list of lines, newlines stripped, empty lines kept), parses k with `num!!`, and prints `answer k a` for each later line with `prnt`. `main>_` returns nil, so ilo's automatic echo of the return value prints nothing.
2. **Numbers.** `n` is the only number type, an f64. This is ilo's default and only numeric semantics. `+ - *` and comparisons are float operations. `%` is `mod`, documented as C-style (the sign follows the dividend). `//` is `flr /a b`, the floor of the float quotient. ilo has no integer division or truncation builtin: `flr` is what the triage notes and the examples use. Floor and C truncation differ only for a negative quotient, and no fixture has one. Integers are exact to 2^53, and nothing here goes past that. Numeric inputs are parsed with `num`, the language's own number parser.
3. **Bytes of the string.** ilo has no byte read. `at s i` returns the i-th character as text, and `ord` gives its code point, so byte i is `ord at vs i` (the same as a byte for ASCII). `at` on text walks the characters (`chars().nth(i)` in `char_at_signed`), so each read costs O(i). Clank reads `str.ord(str.get(vs, i))` the same way. With strings of at most 256 bytes this stays cheap. `len` on text is the byte length, `s.len()`, O(1), so it is inlined (rule 5). The kernels take the text itself: the driver does no conversion.
4. **The table.** `table = [0] * 257` is `vtable=rep 257 0`. SPEC.md recommends `rep` for "constant tables" (`zeros` exists but is not in the spec). Lists are immutable. A write is `vtable=lst vtable i v`, the canonical list-set builtin, which returns a new list. The VM copies all 257 slots on every write, even when the list has a single reference. A read is `at vtable i`.
5. **Control flow.** `while` is `wh test{...}`. `if` is the braced conditional `test{...}`, and an `if`/`else` is the ternary form `test{...}{...}`. Assignments inside either branch update the enclosing variables, and I checked this. A lone `if test: return e` at a kernel's top level is the braceless guard `test e`, the documented early return. When `e` renders as a call (`len`, `at`, `mod`, `flr`), the parser rejects a braceless guard (ILO-P016), so it is `test{ret e}`. Inside loops and branches it is always `test{ret e}`. The spec says to use `ret` inside loops, and a braceless guard at the end of a block draws the verifier warning ILO-T047 on stderr. The final top-level `return` is the body's last expression, and every other `return` is `ret e`. Augmented assignments are spelled out (`vx=+vx 1`), because `+=` is list append in ilo.
6. **Short-circuit.** `&` and `|` short-circuit (SPEC.md operator table). I checked this with an out-of-range `at` on the right-hand side. Nothing was rewritten. A chain of three is right-nested, `&a &b c`.
7. **Layout.** The canonical layout is the dense format: `ilo FILE --dense` prints one line per function with operators glued to their first operand. SPEC.md calls it canonical, and `--expanded` is only for review. The emitter writes exactly that format. The build compares every kernel line with the formatter's output. The dense formatter is not round-trip safe: in three places its output does not parse, so the emitter departs from it as little as it can, and the build's comparison ignores only those spaces and parentheses:
   - `8 - x` after an operand (q14 `tabs`, q50 `isbn`). The formatter prints `+vcol -8 mod vcol 8`, and the lexer then reads `-8` as a negative literal (ILO-P003/T008). The emitter writes `- 8`, the spacing SPEC.md documents for subtracting from a literal.
   - A subtraction whose left operand is another subtraction (q77 `delta`). The formatter prints `--*vv 19 *2 vd 1`, and `--` starts a comment. `- -*vv ...` is rejected as an ambiguous double minus (ILO-P021). The emitter writes `-(-*vv 19 *2 vd) 1`.
   - The numeric dispatch arms. The formatter prints `0:q0 num!! a`, which is a parse error (`expected ;, got !!`) in every form I tried. The driver keeps `0:q0 (num!! a)`. The driver is not one of the checked kernels.
   A negative literal right after `=`, `;`, `{` or `-` is split by the lexer into a negation. The emitter writes it the way the formatter prints it (`- 1`), and unary minus on a name is `- vv`.
8. **Hints.** After a successful run, ilo scans the source and prints style hints on stderr, such as `-+a b c parses as (a+b)-c`. That reading is exactly what the tree means. The launch passes the documented `--no-hints` flag (`-nh`, "Suppress idiomatic hints"). It changes no execution. It only skips the scan that runs after the program.
9. **Names.** The tree names with the `v` prefix are all valid ilo identifiers, and none is a builtin. Kernels are `q0` to `q95`. The dispatcher is `answer`, because `run` is a builtin and the parser rejects it as a function name.

## Bugs found

- `ilo build` (AOT) has no `OP_LST`, so it cannot compile any program that updates a list (`work/ilo/aot-lst.ilo`).
- The dense formatter emits code its own parser rejects. Reproduction: `work/ilo/fmt-roundtrip.ilo` (it parses and verifies). Its formatted output is `work/ilo/fmt-roundtrip.dense.ilo`, which fails `ilo check`:
  - `(a + (8 - b))` becomes `+a -8 b`.
  - `((a - b) - c)` becomes `--a b c`, a comment.
  - `-(-*a 19 *2 b) 1` becomes `--*a 19 *2 b 1`.
  - `?k{1:f1 (num!! a) 1 2;_:0}` becomes `?k{1:f1 num!! a 1 2;_:0}`.
  This contradicts SPEC.md's claim that `dense(parse(dense(parse(src)))) == dense(parse(src))`.
- Hints go to stderr even after a clean run (see 8), so stderr is empty only with `--no-hints`.
- No wrong answer and no VM miscompilation was found.

## For a reviewer

- Whether `--no-hints` in LAUNCH is acceptable. The alternative is to wrap the `-+`, `+-`, `*/` and `/*` pairs in parentheses only to silence an advisory. These pairs appear in 13 kernels.
- The three formatter departures in 7, and whether `- 8 x` and `-(...)` are the right minimal spellings.
- `//` as `flr /a b`: floor, not truncation. This is correct for every fixture, because none has a negative quotient.
- The `at`-based byte read is O(i) per access. This is ilo's own cost, not a port choice. The kernels read the text directly, like Clank.
