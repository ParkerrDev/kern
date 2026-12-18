# Lumen port

Module: `evaluation/matched/catalogue/lumen.py` (slug `lumen`, KEY `lumen`).

This is the retry of a triage exclusion. The triage excluded Lumen for three
reasons: no argv, a polluted stdout, and no byte value of a character. The
stdin channel covers the first. The other two both have documented routes in
the pinned 0.6.3 binary, so this is a port, not an exclusion. The stdout route
is the judgment call a reviewer should look at first (see departure 1).

## Toolchain

- Source: https://github.com/alliecatowo/lumen, release `v0.6.3`, tag commit `067f11c874add6221fb0cdc20b77aed22e811b1d` (lightweight tag, read with `gh api repos/alliecatowo/lumen/git/ref/tags/v0.6.3`). MIT.
- The binary is the prebuilt `lumen-linux-x64.tar.gz` from triage. `tools/Lumen/lumen` has sha256 `05f7e7810812015472c626a50be0921788ce5c227af32027a13041144613b652`. `lumen --version` prints `lumen 0.6.3`.
- The source clone in `src/alliecatowo_lumen` is `main` at `89d81013dc5486bd66ba0b5023007c123350de19`, which is later than the tag. Its VM can index Bytes values, but the 0.6.3 binary returns null for that (see the strings section), so the source only served as a guide. Every claim below was checked against the binary.
- Route: the register VM, launched through `lumen test` (see departure 1).

## Build and launch

- Build: `lumen check suite.lm` (type check only, since the VM compiles the source on each launch).
- LAUNCH: `["{tools}/lumen", "test", "suite.lm"]`, RUN_ENV `{}`, ARTIFACT `suite.lm`, INPUT `"stdin"`.
- The suite is one file of 1754 lines: kernels `q0` to `q95`, helpers `number` and `bytes_of`, dispatch cells `run0` to `run3` and `run`, and the driver cell `test_main`.

## Check results

- `check lumen`: 0 failing launches, 15360 answers checked, slowest launch 0.06 s (edit).
- `check lumen --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.06 s (edit).

## The two blockers, rechecked

### Clean stdout

`lumen run FILE` has no quiet flag (`lumen run --help`: `--cell`, `--trace-dir`, `--allow-unstable`, `--jit-threshold`, `--no-jit`). In `rust/lumen-cli/src/bin/lumen.rs` (`cmd_run`), `println!` always writes `Compiling FILE` and `Running main` before the program runs, and a blank line, main's value and `Finished in ...` after it, all with ANSI colour codes. `lumen build` has only `wasm`, which builds the compiler's own `rust/lumen-wasm` crate with wasm-pack, not a user program. `lumen emit` writes LIR JSON, and no shipped command runs LIR JSON. Evidence, `probe/Lumen/banner.lm`:

```
$ printf '7\n' | lumen run banner.lm | od -c
0000000 033   [   1   ;   3   2   m               C   o   m   p   i   l
0000020   i   n   g 033   [   0   m     033   [   1   m   b   a   n   n
0000040   e   r   .   l   m 033   [   0   m  \n 033   [   1   ;   3   2
0000060   m                       R   u   n   n   i   n   g 033   [   0
0000100   m     033   [   3   6   m   m   a   i   n 033   [   0   m  \n
0000120   7  \n  \n   n   u   l   l  \n 033   [   3   2   m 342 234 223
0000140 033   [   0   m       F   i   n   i   s   h   e   d       i   n
0000160       0   .   0   0   s  \n
```

Calling `exit(0)` at the end of main removes the trailing three lines but not the two leading ones. So `lumen run` cannot give exact stdout.

`lumen test FILE` (in `lumen --help`: "Run tests by discovering test_* cells") is different. `rust/lumen-cli/src/test_cmd.rs` compiles the file and runs each `test_*` cell, and only afterwards prints `Running N tests`, the results and a summary. Nothing reaches stdout before the cells run. A test cell that ends with the `exit` builtin (listed by `lumen lang-ref`: "Exit | 85 | Exit the process with a status code") leaves only its own output:

```
$ printf '7\n' | lumen test banner.lm | od -c
0000000   7  \n
```

`print` is `println!` on Rust's line-buffered stdout, so every answer is written before `exit` ends the process.

### A byte value of a character

The 0.6.3 builtins have no `ord`, `char_code` or code point function (`lumen lang-ref`, and the intrinsic table in `rust/lumen-runtime/src/vm/vm/intrinsics.rs`). `chars(s)` gives 1-character strings. `bytes_from_ascii(s)` gives a Bytes value, but indexing it gives null in 0.6.3, and `to_list` rejects Bytes. `hex_encode(s)` (documented in `docs/api/builtins.md`) does expose the bytes: it formats every byte of the string as two hex digits. Evidence, `probe/Lumen/bytes_index.lm`:

```
$ lumen test bytes_index.lm
3          # bytes_len(bytes_from_ascii("Az~"))
null       # b[0]
417a7e     # hex_encode("Az~")
65         # 16 * index_of(digits, "4") + index_of(digits, "1")
```

The driver's `bytes_of(a)` turns each input into a `list[Int]` of byte values this way, once per input and before the kernel runs. This matches Goth's `bytes a` and AICore's `bytes.from_string`. The kernels index that list in O(1).

## Departures from the shared conventions

1. **Launch through `lumen test`, with `exit`.** This is the main judgment call. The production route `lumen run` wraps stdout in status lines, so the driver is the cell `test_main` and the launch is `lumen test suite.lm`. The cell reads k and the inputs from stdin (`split(read_stdin(), "\n")`, without trimming, so an empty input survives), prints each answer and calls `exit(0)` before the test runner prints its report. Both commands appear in `lumen --help` and the toolchain is unpatched. Still, running the benchmark as a "test" and leaving the process before the report is unusual, and a reviewer may decide that it is not a fair route.
   - The test runner creates `VM::new()` without `enable_jit`, while `lumen run` turns on the tiered JIT by default. I measured both on the same suite, renamed to `main` for `lumen run`, with 160 inputs, best of 3: edit 0.105 s (test) against 0.105 s (run) and 0.101 s (run --no-jit); partition 0.071 against 0.080 and 0.071; lis 0.067 against 0.074 and 0.067; inversions 0.024 against 0.032 and 0.024. The JIT made nothing faster here, so the route costs Lumen no speed.
   - I checked that `lumen run` gives the same answers. For all 96 tasks, the stdout of `lumen run` between its banner lines equals the stdout of `lumen test`.
2. **Input on stdin.** `lumen run FILE x` fails with clap's "unexpected argument", and `lumen test` takes no program arguments either. So INPUT = "stdin", as the triage found. `get_env` also works, but stdin is the documented reader (`read_stdin`).
3. **Short-circuit.** Lumen's `and` and `or` evaluate both operands (`probe/Lumen/eager_and.lm`: `false and boom()` calls boom, and `false and xs[5] == 1` fails with an out-of-bounds error). Following rule 4, an operator whose right operand could fault (index, division, remainder or call, including `len`) becomes a conditional, and the other operators stay `and`/`or`. That is 27 of the 43 operators, in 21 kernels. The documented conditional expression `if c then a else b` always returns null in 0.6.3 (`probe/Lumen/if_expression.lm`), and `when` does too. So the conditional form is a `match` on the Bool: `a and b` becomes `match a / true -> b / false -> false / end`, and `a or b` becomes `match a / true -> true / false -> b / end`. A `match` used bare inside another expression also loses its value (`probe/Lumen/nested_match.lm`), so a nested one is put in parentheses. That happens 4 times: once each in words_ascii and bigrams, and twice in decode. With the parentheses the answers are right and only the chosen arm is evaluated, which I checked with a side-effecting call.
4. **Division.** The tree's `//` truncates like C, so it becomes Lumen's Int `/`, which truncates (`-7 / 2` is `-3`). Lumen's own `//` floors. Lumen's `%` is Euclidean (`-7 % 2` is `1`, `7 % -2` is `1`), unlike C, but no fixture has a negative operand there, and both checks pass.
5. **Table.** `let mut vtable = [0 for _ in 0..257]`, a documented list comprehension. Writes use index assignment (`vtable[i] = x`, `vtable[i] += 1`), which runs in O(1): 3 million writes took 0.2 s.
6. **Strings.** A kernel takes `vs: list[Int]` (see the byte section). `len(vs)` is O(1) on a list, so it is inlined.
7. **Names and mutability.** Tree variables keep the `v` prefix. A variable is declared with `let` where it is first assigned, and with `let mut` when the tree assigns it more than once. Augmented assignments stay compound (`+=`, `%=`, `/=` for `//=`). The emitter fails if a variable is read outside the block that declared it, and no tree does that.
8. **Dispatch.** A single 96-arm `match k` does not compile. Lumen 0.6.3 does not reuse registers across arms, and the cell runs out of its 255 registers ("Register allocation error ... exceeded maximum of 255 registers even with recycling (0 temps were reused) ... Consider breaking it into smaller helper cells", `probe/Lumen/registers.lm`). The limit in my tests was between 24 and 32 arms. So the dispatch is four 24-arm cells `run0` to `run3`, and `run` selects one with `match k / 24`. I first wrote `run` as an `if` chain of `return run0(k, a)`, but that compiles to `TailCall` and the VM panics with "index out of bounds" (`probe/Lumen/tailcall.lm`; `tailcall_let.lm` binds the call with `let` first and prints 12). A `match` arm compiles to a plain `Call`, and `lumen emit` shows no `TailCall` anywhere in the suite.
9. **Integers.** Int is signed 64-bit and overflow traps ("integer overflow in addition", also under the test runner), the default behaviour. Numbers are parsed with the language's own `parse_int` (`unwrap_or(parse_int(a), 0)`).
10. **Layout.** The emitter's output is exactly what `lumen fmt` prints, checked by formatting the generated suite and diffing it. The only difference was the final newline, which `lumen fmt` drops, so the module ends the file without one.

## Compiler and VM bugs found (0.6.3)

All of these reproduce in `probe/Lumen/`, and each file's header gives the command and the output:

- `if_expression.lm`: `if ... then ... else` as an expression always yields null. In `lumen emit`, the branches load register 6, but the result is then moved from register 0, which holds nil. `when` behaves the same way.
- `nested_match.lm`: a bare `match` expression used as an arm value of another `match` yields null. In parentheses it works.
- `tailcall.lm`: `return f(...)` inside an `if` compiles to `TailCall`. When the callee needs more registers than the caller, the VM panics with "index out of bounds: the len is 32 but the index is 32" (exit 101).
- `registers.lm`: registers are not reused across match arms, so a 96-arm match cannot compile.
- `eager_and.lm`: `and` and `or` evaluate both operands. This may be intended, but the docs do not say so.
- `bytes_index.lm`: indexing a Bytes value gives null in 0.6.3. Main at `89d81013` has code for it.

## For a reviewer

- Whether `lumen test` plus `exit(0)` is an acceptable route (departure 1). If it is not, Lumen goes back to the exclusion list for the reason in `excluded.json`: `lumen run` cannot produce clean stdout. `probe/Lumen/banner.lm` shows both behaviours.
- Whether reading bytes through `hex_encode` in the driver is a fair stand-in for byte access.
- The `match` forms for faulting `and`/`or` (27 operators) add tokens compared with `and`/`or`, as rule 4 requires. The parentheses around 4 nested matches exist only because of the compiler bug.
