# With port

Module: `evaluation/matched/catalogue/with_lang.py` (slug `with_lang`, since `with` is a Python keyword; NAME `With`, KEY `with`).

## Toolchain

- With v0.16.1, prebuilt `with-linux-x86_64` release binary at `tools/With/bin/with`, sha256 `d51020c53ce0a03872aa80632bf2fef03c0a213089528ee190ef1df71429b6e0` (matches the release's .sha256 asset).
- REVISION `b36a3ae3ea6869178ef517621d63dc1edc2a6e4b`: the commit tag `v0.16.1` points to (GitHub API). The triage's source clone is `main` at `6404ded6...`, which is newer than the release. I used it only for docs.
- License MIT. Native code generation through LLVM. The executable links glibc dynamically.

## Build and launch

- Build: `XDG_CACHE_HOME=<tools>/cache <tools>/bin/with build suite.with --release -o suite`, run in the build folder. `--release` is documented as "at least -O2, no debug info" (docs/toolchain/with-build.md). `XDG_CACHE_HOME` only keeps the compiler's clang-resource and sysroot cache under `tools/With/cache`, as in the triage. The build takes about 1.5 s and gives no warnings. It leaves `out/tmp/with_runtime` in the build folder.
- Launch: `<build>/suite k inputs...`, with RUN_ENV `{}`.
- Overflow: the default `--overflow=panic` is unchanged and `--release` keeps it. I checked that `3037000500 * 3037000500` panics in a release build (exit 134).

## Check results

- `check with_lang`: 0 failing launches, 15360 answers checked, slowest launch 0.00s (fibonacci).
- `check with_lang --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.00s (clock_time).
- So every launch takes under 5 ms, far below the 20 s limit.

## How the trees map

The mapping is one statement for each tree statement. Loops stay as `while`, every early exit stays a `return`, and there is no reordering or hoisting.

- Integers: `i64` through literal inference (`var va = 1` is i64). The table is `var vtable = [0; 257]` (i64 elements). `//` becomes `/` and `%` stays `%`; both truncate.
- Bindings: a name is declared where it is first assigned, as in the C kernels. It is `var` when the tree stores to it more than once and `let` otherwise.
- Augmented assignments stay augmented (`+=`, `-=`, `*=`, `/=`).
- Parentheses: only where With's precedence (docs/spec/030_grammar.md) would regroup the tree, not the C kernels' full parenthesization. `as` binds tighter than `*`, which I checked empirically.
- `len(s)` becomes `vs.len()`, inline at each use. A `&str` (StrView) stores its length, so the call is O(1) (lib/std/string.with). There is no `vlength`.
- `s[i]` becomes `vs[i] as i64`. This departs from C: a byte read is `u8`, and `u8 - u8` panics below zero ("integer overflow: u8 subtraction wrapped below zero", checked). The widening cast is the documented conversion and is needed for the trees' byte differences.
- The final top-level `return e` is written as the trailing expression `e`, following the idiomatic guide's "Don't Return What's Implied". Early returns stay `return`.
- Driver: `args()`, `argv[1] as i64`, and `a as i64` for numeric inputs. These are the language's own text-to-integer casts. Dispatch is `fn answer(k, a)`, a `match k` with 96 arms plus `_ => unreachable()`, and then `for i in 2 .. argv.len(): print(answer(k, argv[i]))`. Output goes through `print` with no extra buffering.

## Layout: `with fmt` fixpoint

The emitted `suite.with` is exactly what `with fmt suite.with` returns. I verified this by diffing the output; it is not part of the build. v0.16.1's formatter is token-level and has several spacing quirks. I followed it exactly, because the guide asks for formatter output. None of the quirks changes a token count.

- Unary `&` and `-` are spaced like binary operators: `vs: & str`, `return - 1`, `- vv`.
- `..` is spaced: `2 .. argv.len()`.
- It drops the blank line after a function whose last line ends in a number literal, so some functions follow each other with no blank line.
- It joins a one-statement block onto its header line (`if c: return x`, `while c: vj += 1`) when the line fits in 100 columns, and splits it when it doesn't. The emitter applies the same 100-column rule.

## Departures from shared conventions

1. `vs[i] as i64` casts on every byte read (see above).
2. Trailing expression in place of the final `return` (language idiom).
3. Guards: the idiomatic guide (main branch) recommends `if c then return x`. The v0.16.1 parser rejects it with "expected ':' or '{' to introduce body", so guards use the colon form `if c: return x`, which the guide's colon rule also allows.
4. Odd-looking spacing that follows the formatter (see above).

## Compiler and formatter bugs found (reproductions in probe/With/)

- `probe/With/then-guard.with`: `if vs.len() > 1 then return 5` fails to parse in v0.16.1, although the idiomatic guide recommends this form. It may be fixed on main; I did not check.
- `probe/With/fmt-quirks.with`: `with fmt` prints `& str`, `- 1` and `2 .. 4`, and drops the blank line after `fn one(...): 1`.

## For a reviewer

- Check that `with fmt` is still a fixpoint if the emitter changes: generate `suite.with`, run `with fmt suite.with`, and diff.
- `let vsize = vs.len()` is `isize`, mixed with `i64` elsewhere. With accepts the mix without a cast, and on x86_64 both are 64-bit.
- `vtable[...]` and `vs[...]` indexing is bounds-checked by the language (default safety). I left it as shipped.
