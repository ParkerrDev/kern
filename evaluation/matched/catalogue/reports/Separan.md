# Separan port

Status: blocked on the production route. 92 of 96 programs pass. 3 hit the native
CLI's fixed 1,000,000 statement limit and 1 gives a wrong answer because of a
runtime bug. Neither can be fixed in the port.

## Toolchain

- Separan 1.1.2, https://github.com/mocchii2/Separan, commit
  `abf3600e9785ddba2d60224218961d9a5949ff4c`, Apache-2.0.
- Tool: `tools/Separan/separan`, the native C CLI. It was built by the triage
  with the Makefile's linux-tarball command (`gcc -O2 -std=c11`).
  sha256 `5233bc21e9d30a99ab524cd1cab8fc46cf7676127c7b4e962b5a5ee6f72f6f96`.
- Route: the README presents the native C CLI as the release download and
  calls the Python package the "developer-oriented reference runtime", so the
  native CLI is the production route. The man page (`docs/separan.1`) and
  `main.c` have no option or environment variable that changes the statement
  limit. The limit is hard-coded in `separan_runtime.c`
  (`if (++r->steps > 1000000)` in `execute_body`).

## Module

`evaluation/matched/catalogue/separan.py`, slug `separan`, KEY `separan`,
ARTIFACT `suite.sep`, LAUNCH `["{tools}/separan", "suite.sep"]`, no RUN_ENV.

- Build: `separan --check suite.sep` (a syntax and label check; the CLI
  interprets the file at launch).
- Launch: `{tools}/separan suite.sep K INPUTS...`

## Check results (production route, stock CLI)

Without `--extra`: 4 failing launches, 15360 answers checked, slowest launch
8.78 s (partition, a capped launch). With `--extra`: 5 failing launches, 18580
answers checked, slowest 9.48 s (partition, capped). The host was shared with
other agents. A quieter earlier run measured 3.90 s for the same slowest launch.

| Program | Failure | Statements one launch needs | Over the limit by |
|---|---|---|---|
| q6 fibonacci | E100 execution limit exceeded | 1,201,124 | 201,124 (1.20x) |
| q47 edit | E100 execution limit exceeded | 1,994,856 | 994,856 (1.99x) |
| q80 partition | E100 execution limit exceeded | 1,016,464 | 16,464 (1.016x) |
| q92 threshold | wrong answer (runtime bug, below) | 25,464 | (under) |

The statement counts come from a measurement-only copy of the C sources in
`work/Separan/diag/`. That copy lifts the limit and prints the count at exit.
It was used only to measure and is not part of the port. Without the limit
the three capped launches finish in 0.41 s (fibonacci), 3.70 s (edit) and
3.79 s (partition), so the 20 s timeout is not the problem. The `--extra`
inputs for these three stay under the limit (at most 323,413 statements). The
next largest main launches are common at 673,128 statements, josephus at
602,628 and pairs at 577,676.

The emitter's table fill counts toward the limit: 259 statements a call
(`vtable = []`, the `for`, 257 `list_append`). For partition that is 41,440
of its 1,016,464 statements. A 257-zero list literal would bring partition
under the limit, but it would pad the token count and is not the language's
idiom, so I did not use it. fibonacci uses no table and edit would still need
about 1.95M statements, so both fail whichever idiom is used.

Python reference route, for the record (`tools/Separan/venv/bin/separan`, one
main launch each): fibonacci 5.0 s, partition 178.3 s, edit 103.7 s, all
correct. threshold is correct there too. That route has no limit, but it is
far past the 20 s timeout on partition and edit.

## Runtime bugs found

1. **Negative zero from `bytes_get` arithmetic** (makes threshold wrong).
   `bytes_get` returns a number without the exact-integer flag, so arithmetic
   on it runs in doubles. `-2 * 0` then gives `-0`, which prints as `-0`,
   compares `< 0` as true and `== 0` as false. Repro:
   `probe/Separan/negzero.sep`. The native CLI prints `-2, -0, true, false`.
   The Python reference prints `-2, 0, false, true`. threshold computes
   `(s[i] - 53) * (s[i - 1] - 53) < 0`, which counts every zero product with
   a negative factor. Failing inputs: `53960584` gives 5 (want 3) and
   `7801781808027455` gives 10 (want 9).
2. **SEP-local labels checked across the whole file.** `spec/sep-local-labels.md`
   says the same number may be reused in another `SEP`. The native CLI
   collects the numbers for all SEPs into one array (`validate_generic_labels`
   is called with shared `generic_numbers` and `generic_count`) and reports
   `E100 duplicate SEP-local label`. The Python reference accepts the reuse.
   Workaround: the numbers run on through the file (`:_1_` .. `:_243_`).
   This changes only label numbers, not structure.
3. The statement limit itself is documented nowhere. Repro:
   `probe/Separan/cap.sep` (a 1,000,000-iteration loop).

## Departures from the shared conventions

- Labels: Separan requires a label on every block. The emitter uses the
  documented SEP-local form `:_N_`, numbered file-wide because of bug 2.
- Layout matches `separan --format` exactly. The generated `suite.sep` is
  byte-identical to the formatter's output.
- String input: strings have no byte read. The driver passes each string input
  as `bytes_from_string(a, encoding = "ascii")`, and kernels read
  `bytes_get(vs, i)`. Bytes cannot be indexed with `[]`.
- `vlength = length(vs)` is bound once at the top of every string kernel.
  Every variable read in the native runtime clones the value (`evaluate_inner`
  returns `clone_value(b->value)`), so `length(vs)` is O(n).
- Table: there is no sized list constructor (`[0] * 257` is E201). The table
  is `vtable = []` plus a `for slot in number_range(257)` loop of
  `list_append(vtable, 0)`, the same push-loop idiom as Faber and Intent.
- Compound assignment works only on names (`vtable[i] += x` is a parse error),
  so table updates become `vtable[i] = vtable[i] op x`.
- Integers are arbitrary precision, the language default. `//` and `%` floor.
  Every fixture that passed agrees with C, and the checker reported no
  sign-rule mismatch.
- `&&` and `||` short-circuit natively, so no rewrites were needed.
- Driver: `command_args()`, `number()` for numeric inputs, a `for` over
  `slice(args, 1, length(args))`, and an `if`/`elseif` chain on k.

## For the reviewer

- Confirm the route choice: native CLI as production, Python as reference.
- The diag build exists only to measure statement counts. Nothing in the port
  uses it.
- Slowest launch times are noisy on this shared host (3.9 to 9.5 s for the
  same capped partition launch). Uncapped, every program finished in 3.8 s or
  less in the diag measurement.
