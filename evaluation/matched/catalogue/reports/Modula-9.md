# Modula-9 port

Module: `evaluation/matched/catalogue/modula9.py` (NAME `Modula-9`, KEY `modula9`).

## Toolchain

- m9c 0.31.0 from https://github.com/atverm/m9c at
  `9a353ca452aec21087426df66050c447d0d92803` (GPL-3.0-or-later; the runtime and
  library linked into programs carry the Classpath exception, so LICENSE is
  `GPL-3.0-or-later WITH Classpath-exception-2.0`, the SPDX line of `runtime/m9rt.h`).
- TOOL `out/m9c`, sha256 `ef3c7ec3c4160f60f4a489977709f4dc7b26f6bb9dfdf79301bba7ec1e5d9de7`.
- Transpiles to C11 and calls `cc`.

## Build and launch

- Build (inside the build folder):
  `M9LIBRARY=<tools>/corpus M9RUNTIME=<tools>/runtime <tools>/out/m9c --make -o suite Suite.m9`
  `--make` compiles the imported Io, Text and DynStr beside the program, then
  m9c links with its own defaults (`-O2 -flto`, nothing after `--`). These are
  the flags the m9c help text describes as its release defaults; no hand flags.
  About 3 s.
- Launch: `suite k a1 a2 ...`. RUN_ENV is empty.

## Check results

- `check modula9`: 0 failing launches, 15360 answers checked.
- `check modula9 --extra`: 0 failing launches, 18580 answers checked.
- Slowest launch: the checker prints 0.00 s; timed by hand, the slowest is
  `edit` at about 2.6 ms.

## How the tree maps to M9

- Kernels `q0`..`q95`, generated from `emit.body(task)`; parameters `vn: I64`
  or `RO vs: STR`, locals `v<name> : I64`, all in one `VAR` block (M9 declares
  locals at the procedure head).
- `while` -> `WHILE ... DO ... END`, `if/elif/else` -> `IF/ELSIF/ELSE ... END`,
  `return` -> `RETURN` (also early, inside loops). `x op= e` -> `x := x op e`.
- `//` -> `DIV`, `%` -> `MOD` (both truncate in M9), `!=` -> `#`, `and`/`or` ->
  `AND`/`OR` (short-circuit; in M9 relations bind tighter than AND, AND tighter
  than OR, report section 10 note 1). Parentheses only where M9 precedence needs them.
- `s[i]` -> `I64 (Text.BAt (vs, i))` (the corpus idiom, 217 uses); `len(s)` ->
  `Text.BLen (vs)` inlined at each use, because BLen is documented O(1)
  (`LEN (OCTETS (u))`). `LEN`/`s[i]` are refused on a string by the language.
- Integers are I64 with M9's always-on overflow trap and array bounds checks
  (no switch exists to disable them).

## Departures from the shared conventions

1. `table = [0] * 257` is not emitted as a statement. The table is a local
   `vtable : ARRAY 257 OF I64`, and M9 defines frame storage to start at zero
   (report section 4.3); the generated C is `m9_arr_257_int64_t vtable = {0};`,
   so it is zeroed on every call, as the tree requires. The tree's table
   statement is always at the top level of the kernel (index 0 or 1).
2. Dispatch is a procedure `Answer (k, a)` with a `CASE k OF` over 96 arms,
   called per input; numeric tasks parse with the library's `Io.ParseI64`.
   Arguments come from `Io.Arg (pool, i)` (copied into a module POOL), output
   from `Io.WriteI64` plus `Io.WriteLine ('')` (buffered).
3. Layout: m9c ships a formatter, `m9fmt` (corpus/M9fmt.m9, built with
   `m9c --make -o m9fmt M9fmt.m9`; not built into the tools folder, I built it
   in a scratch folder). The emitted `Suite.m9` is byte-identical to m9fmt's
   output (`m9fmt --check` answers 0). Consequences: CASE arms put the RETURN
   on its own line, `RAISES` wraps, the module comment sits directly above the
   import. `IMPORT Io, Text ;` is one line because m9fmt inserts a blank line
   between two separate IMPORT lines; the combined form is common in the corpus
   (338 files).

## Compiler bugs found

None.

## For a reviewer

- The probe-era note said `STR` arguments are UTF; `--make` compiles the
  library with `--utf-str` on its own. The program itself is compiled with no
  extra flags.
- Every arithmetic operation is a checked helper call (`m9_add_i64` etc.) and
  every subscript goes through `m9_at` with a bounds check: that is the
  language's semantics, not a debug mode.
