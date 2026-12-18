# Prove port

Module: `evaluation/matched/catalogue/prove.py` (slug `prove`). It is not yet listed in
`catalogue/__init__.py` `MODULES` (I was told not to edit that file).

## Toolchain

- Prove 1.3.2, the release wheel `prove-1.3.2-py3-none-any.whl` from
  code.botwork.se/Botwork/prove (SHA256SUMS checked by triage), installed in
  `tools/Prove/venv` (Python 3.14.10) with the tree-sitter-prove grammar from the same tag.
  Tag `v1.3.2` is commit `206904ce59630856c4d945a126da3f5e0ca34884` (`REVISION`).
- `LICENSE = "Apache-2.0"`: the compiler (prove-py, the wheel) is Apache-2.0. The language,
  spec and `.prv` source are under the Prove Source License v1.1 (quoted below).
- `TOOL = "venv/bin/prove"`, DIGEST `b1e4aa2197891d8309bbca4da9b8bc94a61756aa9179d243ee181e86c79d690b`.
  It is a pip entry script, so `build` also checks that `prove --version` prints
  `prove, version 1.3.2`.
- C compiler: the system gcc 16.2.1 (Prove picks gcc first). ccache is not installed, so the
  build's default `ccache = true` has no effect here.

## Route

Prove transpiles to C and links a native binary. The documented build is `proof build`, the
release's native CLI. That binary cannot start here: it embeds a Python linked against a CI
path (`/opt/hostedtoolcache/Python/3.11.18`) and dies with `init_fs_encoding` before doing
anything. Its build is Python anyway (it prints "...building in python" and calls
`_build_runner.run_build`, which calls the same `builder.build_project`), so the port runs the
wheel's own `prove build`, which calls `build_project` directly. The only difference is that
`proof build` runs mutation testing after linking (a report; it does not change the binary).

- Files: `prove.toml` (byte for byte what `prove new suite` writes, all defaults) and
  `main.prv` (module `Main`: header with 18 record types, 128 loop helpers, 96 kernels,
  the dispatcher and the driver; 2,819 lines).
- Build: `venv/bin/prove build .` in the build folder. Defaults: `[optimize] enabled`, so gcc
  gets `-O2 -flto -s -ffunction-sections -fdata-sections -Wl,--gc-sections
  -fno-strict-aliasing` and `-DPROVE_RELEASE`, which elides the runtime's bounds and division-by-zero checks. That is the
  shipped release configuration; nothing is switched on or off by hand. No PGO (default off).
- `build` then checks that `prove build` did not rewrite `main.prv` (it formats in place).
- Launch: `LAUNCH = ["./dist/suite"]`, `ARTIFACT = "dist/suite"`, no RUN_ENV. Build takes 1.4 to
  2.6 s.

## Check results

- `check prove`: 0 failing launches, 15,360 answers checked, slowest launch 0.00 s (partition).
- `check prove --extra`: 0 failing launches, 18,580 answers checked, slowest launch 0.00 s
  (partition or fibonacci, depending on the run). Every launch is under 5 ms.
- All 128 loop helpers became C `while (1)` loops (128 in the generated C), so no kernel
  recurses on the stack.

## How the trees are lowered (departures from shared conventions)

- **No loops.** Prove has none (docs/lambdas.md: "Prove has no `for`, `while`, or loop
  constructs"; iteration that does not fit map/filter/reduce is recursion with `terminates`).
  Each `while` is a helper `q<k>l<n>` that does `match test` / `true =>` body ending in a self
  call / `_ =>` exit, as in the release's own primes benchmark. The optimizer turns those tail
  calls into loops (docs/compiler.md, TCO needs a `terminates` annotation). The lowering
  follows `functional.py`: a loop's parameters are the live variables, and it returns the one
  variable the code after it reads, or a record `Q<k>l<n>` when there are several or the loop
  can `return` early (fields `done` and `answer`, checked with `match r.done` after the call).
  18 loops need a record.
- **`terminates`.** The compiler requires a measure on every recursive function (E366) but does
  not check it (checker.py only tests that it is present; optimizer.py only needs it for TCO).
  The emitter reads it off the loop test mechanically: `b - a` for `a < b` or `a <= b`,
  `a - b` for `a > b` or `a >= b` (just `a` when `b` is 0), otherwise the first variable the test
  reads. For loops like collatz it is not a true measure; nothing depends on it at run time.
- **Ifs.** `if` is `match test` with `true` and `_` arms and the code after it copied into both
  arms (as in `functional.py`). An `if` whose branches each assign the same one variable once
  (including the one-armed guarded assignment) is a binding to a `match` expression instead.
- **No mutation of scalars.** Each assignment is a new immutable binding: `vi`, then `vi1`,
  `vi2` (names are unique per function scope; sibling arms may reuse one).
- **Table.** `Array<Integer>:[Mutable]` from `array(257, 0)`, `get` to read and `set` to write
  in place (docs/types.md: "On `Array<T>`, `Mutable` switches from copy-on-write to in-place
  mutation"). Writes rebind the result, `vtable1 as Array<Integer>:[Mutable] = set(vtable, ...)`,
  as the docs and the primes example do. A loop returns the table when it is its only result
  (as `mark_composites` does in the docs). When a loop needs a record, the table is left out of
  the record, because 1.3.2 miscompiles array fields (bug 3 below); the caller keeps using its
  own binding, which is the same in-place array. This affects one loop (`insertion`).
- **`%` and the formatter.** `prove build` reformats the source in place and its formatter has
  no precedence for `%`, so it turns `(a + b) % m` into `a + b % m`, which then parses as
  `a + (b % m)` (bug 1). The emitter binds any `%` operand that would need parentheses to a
  temporary `t`, `t1`, ... first: 18 temporaries in 12 programs (adler, fletcher, fibonacci,
  josephus, luhn, binary, rotation, isbn, area, partition, polynomial, caesar). Where such an
  operand sits under `&&`/`||` the emitter only allows it if it cannot fault (no indexing,
  division or call); that holds for all of them (`rotation`'s `i + j` is the only one under `&&`).
- **Strings.** `s[i]` is `code(at(vs, i))` (Character.at plus Types.code, an O(1) byte read) and
  `len(s)` is `length(vs)`, which returns the stored length, so it stays inline (rule 5).
- **Short-circuit.** `&&` and `||` are emitted as C `&&`/`||`, so all operands stay inline
  (rule 4 needs no rewrite).
- **Integers.** `Integer` is `int64_t` with plain C `+ - *` (no wrap or trap flag), `/` and `%`
  are C's truncating operators. All fixtures pass.
- **Verbs.** Pure functions use `derives` unless they allocate or take the table, then
  `creates`. This is what the checker asks for: with these choices it reports no I438, I439 or
  I440 verb hints. The checker's allocation test counts calls to `creates` functions, and the
  stdlib's `length`, `code` and `at` are `creates`, so most string kernels are `creates`.
  Memoization (pure functions with two or more call sites and no `terminates`) applies to no
  kernel: each is called once, from the dispatcher.
- **No doc comments.** `///` comments are optional in 1.3.2 (building without them gives no
  diagnostic) and most official examples have none, so the source has none. The module has
  the one-line `narrative` that the checker expects.
- **Layout.** The emitter reproduces the formatter (90 columns, signature splitting, `=`
  wrapping, single-statement arms inline when they fit, the final line-folding pass at
  `&&`/`||`/`,`/space). The build fails if the file changes. One line stays over 90 columns
  (`bigrams`), because the formatter cannot shorten it either.
- **Driver.** `main` reads `process()`, parses k with `integer(get(args, 1))!` and calls
  `answers`, an `outputs` function that recurses over the remaining arguments, printing
  `string(run(k, a)!)` with `console` (stdio, buffered). `run` is a `transforms` function that
  dispatches with `match k`; numeric programs get `integer(a)!`, Prove's own parser (strtoll).
  The probe's `map(..., |a| ...)` with a failable call does not compile in 1.3.2 (bug 5).
- **Record types** must live in the module block, so they are in the file header, not in the
  kernel texts returned by `kernels()`.

## Compiler bugs found (reproductions in `probe/Prove/bugs/`, see its README.md)

1. `mod-format`: the formatter (`formatter.py` `_PRECEDENCE`) gives `%` precedence 0 and
   never parenthesizes its operands, so `prove build` rewrites `(a + b) % m` to `a + b % m`
   and the program prints 9 instead of 2. Already noted by triage, which saw it at HEAD too.
2. `tco-nested-match`: `Optimizer._expr_calls` does not descend into a `match` statement that
   follows a binding inside the arm of a `match` that is an arm's only statement (the parser
   wraps that one as `ExprStmt(MatchExpr)`). `_calls_self` then misses the self call and TCO is
   skipped although the call is in tail position; the repro overflows the stack at depth 10^7.
   In the suite this hit `depth` and `walk`; the if/else-assignment rule above removes that
   shape, and a dev check confirmed all 128 helpers get TCO.
3. `match-record-c`: in that shape, with TCO skipped, the C emitter writes
   `Prove_Walk _tmp = /* match */;` for a match whose arms end in matches, and gcc rejects it.
4. `record-array-field`: a record field `Array<Integer>:[Mutable]` becomes `int64_t` in the C
   struct, so gcc rejects the constructor and the field read.
5. `lambda-failable`: `map(args, |a| string(twice(a)!))` emits a lambda that does `return 1;`
   from a `void *` function; gcc rejects it.

## License (Prove Source License v1.1, `src/botwork_prove/LICENSE`)

The sections that bear on writing, running and publishing this port, quoted exactly:

- 1: "Permission is hereby granted, free of charge, to any person obtaining a copy of this
  software, associated documentation files, binary representations, and companion artifacts
  (collectively, the "Software"), to deal in the Software without restriction, including
  without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense,
  and/or sell copies of the Software, and to permit persons to whom the Software is furnished
  to do so, subject to the conditions below."
- 2: "The above copyright notice and this permission notice shall be included in all copies or
  substantial portions of the Software."
- 3 (preamble): "The restrictions in this Section are subject to the express permissions in
  Section 5. Uses outside those permissions remain prohibited as stated below."
- 3.1: "The Software and any modifications, derivatives, compiled outputs, or artifacts
  generated from it may not be used, in whole or in part, for the purpose of training,
  improving, fine-tuning, distilling, or otherwise developing machine learning models,
  artificial intelligence systems, neural networks, large language models, code generation
  tools, natural language processing systems, or any similar algorithmic systems
  (collectively, "AI Systems")."
- 3.2: "The Software may not be included in, indexed by, or used to construct any dataset,
  corpus, database, vector store, embedding index, or retrieval system intended for use by or
  in connection with AI Systems. This includes but is not limited to training datasets,
  evaluation benchmarks, retrieval-augmented generation (RAG) knowledge bases, and code search
  indices used to inform AI-generated output."
- 3.3: "AI Systems may not be used to generate synthetic data, code, documentation, or any
  other artifacts derived from, modeled on, or informed by the Software."
- 3.5: "Any person who redistributes the Software or derivative works thereof must include
  these AI and Machine Learning Restrictions (Section 3 in its entirety), together with the
  permissions in Section 5 in their entirety, as enforceable provisions in any license,
  contract, or terms of service governing such redistribution."
- 5.1: "Using AI tools as part of a development workflow to write, review, or debug Prove
  source code, provided the Prove source code itself is not used to train those AI tools."
- 5.3: "Academic research analyzing the Software's design, including publication of findings,
  provided such research does not involve training AI Systems on the Software."
- 5.4(d), last sentence: "This exception grants no rights in third-party code or data, does not
  change separately licensed subprojects, and does not impose this License on independently
  authored user projects merely because they use the Prove Toolchain."

What the text covers here, without going further: an AI tool wrote this Prove source to
benchmark the language, which is the activity 5.1 names, and Section 3 is "subject to" it.
No Prove code was used for training or to build a dataset. 3.2 names "evaluation benchmarks"
among datasets "intended for use by or in connection with AI Systems", and 3.5 attaches
conditions to redistributing "the Software or derivative works thereof". Whether the published
`main.prv` is "the Software" or a derivative, or an "independently authored user project" in
5.4(d)'s words, and whether the study's published sources count as such a dataset, is not
settled by the text; the maintainers should decide before the Prove source is published with
the study. The compiler wheel itself is Apache-2.0, and the build copies its C runtime into the
build folder only.

## For a reviewer to double-check

- The route: the wheel's `prove build` instead of the release's broken `proof build` (same
  `build_project`; mutation testing skipped, which does not change the binary).
- The table left out of records (one loop, `insertion`): correct only because `Mutable` arrays
  are updated in place, which the docs state and the passing checks confirm.
- The `%` temporaries (bug 1) and the if/else-to-`match` rule chosen partly to avoid bug 2.
- The `terminates` measures are mechanical and unchecked by the compiler.
- Release mode elides bounds and division checks (`PROVE_RELEASE`); that is the default build.
- The license question above for publishing the `.prv` source.
