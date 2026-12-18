# Goth port

Module: `evaluation/matched/catalogue/goth.py` (slug `goth`, KEY `goth`).

## Toolchain

- Source: https://github.com/sigilante/goth at `125bae73a504ea18b1ba784aaa05d86debb10c77`, MIT.
- VERSION `0.2.0`, the crate version at that commit (CHANGELOG 0.2.0). `goth --version` prints `goth 0.1.0`, a string hard-coded in the clap attribute of goth-cli.
- TOOL `goth` (the release build from triage), sha256 `0dc77da3d66a0405df51ed488074b7d70a54664edd06534a5787f2e76c31313f`.
- Route: the tree-walking interpreter. The README marks the LLVM/MLIR compiler (`gothic`) as shelved and not built by the current tree, so the interpreter is the only documented way to run a program.

## Build and launch

- Build: `goth --parse-only suite.goth` (a parse check, since the interpreter reads the source on every launch).
- LAUNCH: `["{tools}/goth", "suite.goth"]`, RUN_ENV `{}`, ARTIFACT `suite.goth`.
- INPUT `"stdin"`: k and each input as newline-terminated lines.

## Check results

- `check goth`: 0 failing launches, 15360 answers checked, slowest launch 7.06 s (partition).
- `check goth --extra`: 0 failing launches, 18580 answers checked, slowest launch 11.63 s (partition).
- The host load average was 16 to 20 (other agents) during these runs. Under heavier load an earlier run of the same program took 13.15 s for partition (plain) and 15.16 s (extra). partition and edit are the slow ones, and they are the closest to the 20 s limit. Collection on a quiet core should be faster, but watch this.

## Departures from the shared conventions

1. **Input on stdin, not argv.** `goth FILE a b c` applies each argument to one curried parameter of `main` (the arity comes from main's signature), so main cannot take k plus N inputs. I checked this in `goth-cli/src/main.rs`, `run_module_with_main`. Arguments are also retyped by their text (Int, Float, Bool, String). So INPUT = "stdin". `readLine` strips the newline and returns "" both for an empty line and at end of input, so it cannot find the end of the input list. The driver therefore reads all of stdin with `readFile "/dev/stdin"` and splits it with `lines`, which keeps empty lines and drops only the final newline. No fixture is empty today, but this way the driver is exact anyway.
2. **Names and De Bruijn indices.** Goth function parameters and lambda arguments have no names: they are only indices (`₀` is the last argument, and each `let` or `λ→` in between shifts them). A `let` does carry a name, and the resolver (`goth-parse/src/resolve.rs`) turns references to that name into indices. stdlib/list.goth uses this, for example `let n = ... in drop n ₀`. So:
   - every tree assignment is a `let` named with the shared prefix (`let vi = ... in`, `let vtable = ... in`). A reassignment shadows the old name, and the value is read by name;
   - every function parameter (the kernel's `n`/`s`, and the live variables a loop or join function receives) is read by its index. The emitter tracks the binding depth and computes each index. Indices past 9 use the documented ASCII form `_k`. This happens 5 times in the whole suite, all in `edit` (largest is `_13`).
   - Kernel functions are `q0` to `q95`. Loop and join helpers are `qKlN` and `qKjN`.
3. **Loops.** Goth has no loops. Each `while` becomes a function that calls itself in tail position, and its `else` arm runs the rest of the block. The code after an `if` whose two branches both fall through moves into a join function, unless it is a single expression. This is the same lowering as Vera and Aver. Every function returns the kernel's answer, so `return` is just the value. The interpreter trampolines tail calls (`eval_tail`/`apply` in goth-eval), so loop depth is unbounded. A lone guarded assignment becomes `let vx = if t then v else vx in`.
4. **The table.** It is created with the documented fill literal `[257; 0]`. Tensors are immutable and Goth has no element update, so a write calls a shared helper `updateAt i v t`. It has the name and signature of stdlib/list.goth's `updateAt`, but its body is `take ₂ ₀ ⊕ [₁] ⊕ drop (₂ + 1) ₀`. That is the native slicing that stdlib's `rotateLeft` uses (with take/drop/⧺), and it builds a new 257-slot tensor on every write. stdlib's own body, `iota (len ₀) ↦ λ→ if ₀ = ₃ then ₂ else ₁[₀]`, calls a lambda 257 times per write. With it the answers are still correct, but edit takes 68.8 s and partition 78.0 s (measured with `work/Goth/mapvariant.py`), so the study cannot run. Both bodies do O(257) work per write and change no kernel. A reviewer should still decide whether the slicing body is acceptable as "the language's functional update". The stdlib is not shipped with the interpreter, so the helper has to live in the program either way.
5. **Strings.** The driver passes `bytes a` (a tensor of byte values), and the kernel reads `s[i]` and `len s` directly. Both are O(1), so `len` is inlined.
6. **Integers.** Goth's `I64` is an i128 at run time, the documented default. It has no wrap and no trap at 64 bits. `/` and `%` truncate, as in C. No fixture leaves 64 bits.
7. **Short-circuit.** `∧` and `∨` short-circuit in the evaluator (`eval_binop`), so nothing was rewritten.
8. **Layout.** Goth has no formatter. The layout follows the official examples (examples/tco, examples/algorithms, LANGUAGE.md): `╭─ name : T → ... → I64` / `╰─ body`, `let x = v in` chains on their own lines, `if t then x` with `else` below it when the `then` arm is one line, and otherwise `then`/`else` arms under the `if`, with continuation lines indented 5 columns. `let x =` is used rather than `←` because the examples use `=` (572 uses, none of `←`).
9. **Dispatch.** `match k { 0 → q0 (parseInt ₀); ... _ → 0 }`. The parser needs the `;` after each arm. Without it, the arm body juxtaposes with the next arm's literal and the parse fails. Numeric inputs go through `parseInt`, the language's own parser.

## Bugs and quirks found

- Runtime and load errors print `Error: ...` on stderr but exit 0 (already noted in triage). The checker catches these through stderr.
- `readLine` cannot tell an empty line from end of input (see 1).
- `goth --version` reports 0.1.0 while the crates are 0.2.0.
- No miscompilation or wrong answer was found.

## For a reviewer

- Whether the `take`/`⊕`/`drop` body of `updateAt` is fair (see 4). The stdlib body is correct but about 4 times slower, which puts edit and partition over the time limit.
- The headroom on partition and edit under load (7 to 15 s against a 20 s limit).
- Whether reading stdin through `readFile "/dev/stdin"` is acceptable. The alternative, a `readLine` loop that stops at the first empty line, would be wrong for an empty input.
