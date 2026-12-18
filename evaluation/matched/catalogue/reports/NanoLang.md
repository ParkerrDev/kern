# NanoLang port

## Toolchain

- NanoLang nanoc 5.1.0, https://github.com/jordanhubbard/nanolang at
  `3f036c2f61bed457e939874ca584982aa602e441`, Apache-2.0.
- `tools/NanoLang/bin/nanoc` is the stage-1 C reference compiler (`bin/nanoc_c`),
  sha256 `15bc46467bd846c3d9193f7973da1d59a72ab760c700919c17af0ff42716d865`.
  The self-hosted stage 2 did not build (binutils version gate, see triage).
- Module: `evaluation/matched/catalogue/nanolang.py` (slug `nanolang`, KEY `nanolang`).

## Build and launch

```
cd <build folder>
NANO_MODULE_PATH=$AGENT_TOOLS/NanoLang NANO_CFLAGS=-O2 $AGENT_TOOLS/NanoLang/bin/nanoc suite.nano -o suite
./suite k input...
```

nanoc type-checks, runs the shadow tests (here only those of the imported
`modules/std/env.nano`), emits C and calls `cc`. The build takes about 8 s and
leaves `obj/` in the build folder. RUN_ENV is empty.

## Execution route and optimisation

NanoLang has a tree-walking interpreter (`bin/nano`), a NanoISA VM and the
nanoc native compiler. The README and performance guide present nanoc (native
via C) as the production route, so the port uses it.

nanoc passes no `-O` flag to `cc`, so its generated C is built at `-O0`. (The
self-hosted product compiler defaults to `-O1`, per
`docs/DARWIN_SELFHOST_STACK_BOUNDARY.md`, but it does not build here.) The
docs say what to use for performance: `docs/PERFORMANCE.md` ("Is the C
compiler optimizing? Use -O2 or -O3", "Let the C compiler do its job. Use -O2
or -O3") and `userguide/part4_advanced/24_performance.md` ("Compiling generated
C with `-O2`/`-O3`?"). The headline benchmark in `docs/PERFORMANCE.md`
compares compiled NanoLang with "C (gcc -O2)", and the module manifest example
in `docs/MODULE_SYSTEM.md` sets `"cflags": ["-O2"]`. `NANO_CFLAGS` is the
compiler's documented way to add flags to that `cc` call. I chose `-O2`: the
first of the two recommended levels and the level the project's own C
comparison uses. `--verbose` confirms that `-O2` reaches `cc`. Nothing else
is added; `-fwrapv` is not set, because nanoc does not set it.

## Results

- `check nanolang`: 0 failing launches, 15360 answers checked, slowest launch
  0.02 s (edit).
- `check nanolang --extra`: 0 failing launches, 18580 answers checked, slowest
  launch 0.06 s (trades).

## Departures from the shared conventions, and choices

- Layout follows the official examples and the self-hosted compiler sources
  (no formatter exists; the design review lists one as future work): 4-space
  indent, prefix operators, `let name: int = ...` with type annotations (2851
  annotated against 30 unannotated in `src_nano`), `let mut` only for names that are set again,
  `set x expr`. An `else` holding one `if` stays nested (`} else {` then
  `if`), as in 663 places in `src_nano` against 38 uses of `else if`. Only one
  kernel has such a chain.
- `and`/`or` are binary prefix forms; chains of three or more nest to the
  right, `(and a (and b c))`, as in the examples. nanoc emits C `&&`/`||`, so
  they short-circuit and no rewriting was needed.
- Unary minus is written `-x` (canonical style guide), not `(- 0 x)`.
- Strings are C strings and `str_length` is `strlen`, so the length is bound
  once as `vlength` at the top of every string kernel (the C convention).
- Bytes are read with `char_at`, the documented string byte accessor. Its
  runtime runs `strnlen` on every call, so each byte read costs O(length).
  That is the language's own implementation and is kept as is.
- The table is `let mut vtable: array<int> = (array_new 257 0)`, written with
  `(array_set vtable i v)` and read with `(at vtable i)`. `docs/ARRAY_SAFETY.md`
  says `array_set` on an immutable binding is a compile error, so the binding
  is `mut` (nanoc 5.1.0 in fact accepts it without `mut`, see below).
- No shadow tests on the kernels, `run` or `main`. The project's policy asks
  for a shadow on every function, but the compiler only warns ("Function 'q0'
  is missing a shadow test"), `main` is exempt, and the shadows would be test
  code, which no other entry carries. Shadows would also add tokens that are not
  part of the program.
- argv comes from the standard library: `module "modules/std/env.nano" as env`,
  `(env.argc)` and `(env.argv i)`. Those wrap `extern` calls inside the stdlib,
  which is ordinary NanoLang usage, not FFI in the port. The canonical style
  guide prefers `module ... as` to the legacy `from ... import` used in older
  examples. Integers are parsed with the builtin `string_to_int` (`strtoll`).
- Dispatch is a `run(k, a)` function with one `if (== k i) { return (qi ...) }`
  per task, then `return 0`. Answers print with `println` (stdout is line
  buffered by the runtime's own `setvbuf`).

## Compiler issues found (none block the study)

- `char_at` past the end of a string prints `Error: Index N out of bounds` to
  stderr and returns 0 instead of trapping. No fixture or extra input reads
  out of range (I checked every string tree in Python over the fixtures), so
  no launch is affected. Reproduction: `./suite 60 abc` prints the error twice
  and then 99.
- `array_set` on a non-`mut` array binding compiles, contrary to
  `docs/ARRAY_SAFETY.md` (scratch file `work/NanoLang/t2.nano`).

## For a reviewer to double-check

- The choice of `-O2` over `-O3` (both recommended; `-O2` is the level of the
  project's own C comparison) and the decision to leave shadows out.
- Signed overflow is plain C arithmetic without `-fwrapv`, so at `-O2` it is
  undefined behaviour. The study keeps all values within signed 64 bits, so it
  does not arise here.
- `/` and `%` go through `nano_rt_idiv`/`nano_rt_imod`, which truncate like C
  and return 0 on division by zero.
