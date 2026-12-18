# SEMAPRAX port

## Toolchain

- SEMAPRAX 0.10.1 release `semaprax-v0.10.1-x86_64-unknown-linux-gnu.tar.gz`
  (SHA256SUMS checked at triage), built from wavect/semaprax
  `d3fa1dab70a5e900e6b0c8e69c17ae3a0f51c4cd` (`semaprax version`,
  `release-manifest.json`). License Apache-2.0.
- `TOOL = "semaprax"` (the symlink in `tools/SEMAPRAX/`), sha256
  `ce3cee67e90292109ec66a1ce7dd1fed2d8b98192ca08d4b045c066bc9cd8f59`.
- The source clone failed at triage (about 500 MB). Everything below comes from
  the binary's own reference (`help language all`, `help all`, `help language
  author:*`, the generated template files) and from the C runtime text
  embedded in the binary.

## Where the 16-argument limit comes from

- The native C runtime that every SEMAPRAX command links defines
  `#define SPX_COMMAND_ARGUMENT_LIMIT_V1 UINT32_C(16)` and
  `SPX_LANGUAGE_COMMAND_RAW_ARGUMENT_LIMIT_V1 SPX_COMMAND_ARGUMENT_LIMIT_V1`,
  and `main` refuses `argc - 1 > 16` before the program runs. The same bound
  is in the Web/npm adapters (`"input_bounds":{"max_args":16,"cumulative_bytes":65536}`).
- It applies to the single-file route ("SEMAPRAX single-file command accepts
  at most 16 arguments", exit 2) and to Project commands too: the built
  study binary runs with 16 arguments and fails with 17 ("SEMAPRAX language
  command failed", exit 2). No manifest key, build flag, entry signature or
  argv-as-list API changes it; `args_len`/`arg_utf8` read the same vector.
- Reproduction: `probe/SEMAPRAX/probe_native 0 1 ... 16` (17 arguments),
  output saved in `probe/SEMAPRAX/argv17.txt`.

## The documented route: a stdin command project

The language documents commands that read stdin: Project profiles with
`[command] input = "argv-utf8+stdin-stream.v1"` and the starter
`semaprax new <dir> --template stdin-stream-text` (`help language cli`,
`help language projects`). Single-file programs cannot read stdin
(`stdin_read` in a single file fails the native build with SPX-B103,
"command I/O operation requires the native language-command profile"). So the
module sets `INPUT = "stdin"` and builds a Project:

- `semaprax.toml`: exactly the `project-scaffold --template stdin-stream-text`
  manifest (profile `language-command-io.stream-text.v1`, the four command
  capabilities), with sources `app.spx`, `tests.spx` and the required
  one-module test list. `semaprax new --template stdin-stream-text` itself
  fails in this release ("cannot write staged project: the requested
  inventory or name is invalid", whatever the name), so I used
  `project-scaffold`, which renders the same template.
- The command opens the stdin stream, appends each 4096-byte chunk to one
  String (`string_from_utf8`), takes k from the first line, and runs
  `run(k, line)` (a `match` on k) on every later line. Answers are gathered
  in one String and written once with `stdout_write`, because direct writes
  inside loops are refused (SPX-T269). Numeric inputs are parsed by
  `string_to_i64`, the language's own parser.

## Build and launch

- Module: `evaluation/matched/catalogue/semaprax.py`, `LAUNCH = ["./suite"]`,
  `ARTIFACT = "suite"`, `INPUT = "stdin"`, `RUN_ENV = {}`.
- Build, in the build folder: `semaprax fmt app.spx --check`, `semaprax check .`,
  `semaprax build --manifest-path semaprax.toml --target native --output suite`.
  The native build is the documented route for commands (interpreted
  Project runs have no stdin command adapter). It emits C11 and runs
  `clang -std=c11 -O2 -Wall -Wextra -Werror -Wno-tautological-compare`
  (logged with a PATH wrapper); I pass no flags. Takes 4 to 10 s.
- Launch: `./suite`, stdin = k then the inputs, one per line.

## Check results

- `check semaprax`: 0 failing launches, 15360 answers checked, slowest
  launch 0.02 s (edit).
- `check semaprax --extra`: 0 failing launches, 18580 answers checked,
  slowest launch 0.02 s (edit; an earlier run gave 0.11 s).

## Departures from the shared conventions, and why

1. **Input on stdin** (above): argv is capped at 16 arguments in every native
   route, and the stdin command project is the documented way to take more.
2. **No `return` inside loops.** Single files accept `return`/`break` inside
   loops (lexical exits, "qualification pending"), but every Project refuses
   them with SPX-G410 "lexical composition requires retained typed program
   authority", in every command profile and in a plain calculator project too;
   the generated AGENTS.md states "There is no `return`, `break` ...". So an
   early return inside a loop is written with flags, mechanically:
   `let mut done = false; let mut answer = 0;` at the top; the return becomes
   `answer = x; done = true;`; every loop holding one tests `!done && ...`
   first (so its own test is not evaluated once done, as in C); the
   statements after it in its block run in `else { ... }` of a guard or in
   `if !done { ... }` otherwise; after the loop the function's value is
   `if done { answer } else { rest }`. 12 kernels: prime, depth, identifier,
   ipv4, equilibrium, period, border, jumps, first_pair, find_wild, pangram,
   walk. Top-level guards outside loops stay `return`s in spirit: they are
   written as `if c { x } else { rest }`, which is the form `semaprax fmt`
   rewrites them to.
3. **Scratch table.** Command helpers cannot return a `Vec` (SPX-H006 "stream
   text helper requires an explicit admitted signature/effect closure", in
   every command profile), so there is no shared `zeros` helper: each kernel
   builds its `Vec<i64>` in place, `vec_with_capacity<i64>(257usize)` and a
   `vec_push` loop of zeros, the documented build idiom. Reads are
   `vec_get<i64>(vtable, usize_from_i64(i))`; writes are the documented
   functional update `vtable = vec_set<i64>(vtable, usize_from_i64(i), x);`.
4. **Staged table operands.** `vec_set` consumes the table, so a written value
   that reads the table is bound to `let cell = ...;` first (SPX-O101
   otherwise). The checker also refuses a `vec_set` inside a loop whose index
   or value reads the input string (SPX-H006 "cleanup plan: renewal changed
   unrelated cleanup initialization history"), although binding the same
   expression to a `let` first is accepted; so such operands are bound to
   `slot`/`cell` as well. Applied by rule to every table write that reads the
   table or the input: insertion, select_k, max_degree, partition, mode,
   collisions (`cell`), reach (`slot`).
5. **No compound assignment** (SPX-P201): `x += y` is `x = x + y`, with the
   right operand parenthesised when needed.
6. **Layout** is exactly `semaprax fmt` output (the emitter's text is
   unchanged by fmt; the Project check rejects non-canonical source with
   SPX-G170). fmt puts every `if` statement, with everything inside it
   (nested loops included), on one line, and keeps `while` bodies at
   function and loop level on their own lines.
7. Kernels take `vs: string` (owned) or `vn: i64`; bytes are
   `string_byte_at(vs, i)` and the length `string_len(vs)`, a stored header
   field (`spx_string_length_v10` returns `header->len`), so it stays inline.
   `&&`/`||` short-circuit, `/` and `%` truncate, and i64 overflow traps
   (checked by small programs in `work/SEMAPRAX/s2`).

## Compiler bugs and limits found (reproductions in `probe/SEMAPRAX/`)

- `project-exit/`: a calculator project whose `core.spx` has a loop with
  `if vn % vp == 0 { return 0; }`; `semaprax check .` gives SPX-G410. The
  same function verifies and runs as a single file.
- `vec-set-input/repro.spx`: `vtable = vec_set<i64>(vtable,
  usize_from_i64(string_byte_at(vs, vi)), 1);` in a loop gives SPX-H006;
  binding the index with `let` first verifies. Looks like a checker bug.
- `semaprax new <dir> --template stdin-stream-text` (and `stdin-stream-data`)
  fails to write the project in 0.10.1; `project-scaffold` works.
- `probe_native` with 17 arguments: the 16-argument cap.

## For a reviewer

- The flag translation of in-loop returns (departure 2) adds a `!done` test
  per iteration and per guarded remainder; it is the only control-flow
  change and is forced by the Project route. Single files keep real
  `return`s, but single files cannot take 161 inputs.
- `number` maps a non-numeric line to 0 (the `Option::None` arm); every
  numeric fixture parses, so it is never taken.
- Token counts include the manifest and the small `tests.spx` module, both
  required by the Project format.
