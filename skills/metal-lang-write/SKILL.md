---
name: metal-lang-write
description: Write, check, debug or prove a program in Metal (.metl, .pig or .kn), including exact output specs, laws, checked arithmetic, data tables and I/O tasks. Use metal-lang-port for migrating existing software and metal-lang-improve for compiler changes.
---

# Write a Metal program

Use `.metl` for new programs and rules. Keep the existing filenames in projects that use `.mlang`, `.kn` or `.pig`.

**Use [`$metal-lang-improve`](../metal-lang-improve/SKILL.md) alongside this skill from the start.** Load it once per project. If installed alone, read `skills/metal-lang-improve/SKILL.md` in the trusted Metal checkout. Keep the product working on its pinned compiler while you collect slow checks, repeated workarounds and missing capabilities. As soon as a Metal problem is reproducible, test the smallest general fix separately and rerun the product tests. Follow the companion's privacy, duplicate and permission checks for automatic upstream reporting. Before delivery, account for each finding. Skip reporting when there is no verified finding.

Freeze the expected result. Replay counterexamples and turn each failure into a regression test. Use the companion's [repair and measurement steps](../metal-lang-improve/SKILL.md#repair-and-measurement) whenever diagnostics repeat or you make a performance claim. Report what passed, failed, remains uncertain or has never run. Keep the evidence local unless reviewed for publication.

Start with the behavior the caller needs. Keep the rule that judges the answer independent of the code that computes it.

## Use the project's compiler

Find the project's pinned Metal checkout. For a new project without one, clone `https://github.com/ParkerrDev/metal-lang.git` at `master` into a separate directory. From its root, record `git rev-parse HEAD` and `git status --short`. Check `docs/language.md`, `examples/` and the Makefile there before using a feature. Resolve version differences in favor of the project's pin.

Build with `make metal` on x86-64 Linux with GNU Make and binutils. Run commands there with absolute paths for files in another project. A Windows, macOS or Arm output target does not imply a native compiler there.

## Evolve a small function

If the pinned checkout includes `synthesis/README.md`, use `./metal synth search TRAIN --holdout TEST --spec RULE -o NEW_DIR` for bounded integer functions. Freeze the loss, seed, budget and independent rule first. Use native Metal tables with the target in the last column or pure sample functions as in `examples/synthesis/profile.kn`. Prefer Metal declarations for agent-authored data, program tokens, reports and proofs. Keep external encodings at import and export boundaries. Reserve disjoint inputs for the last check. Keep them out of tuning. Use `--loss FILE` for a pure Metal `fn loss(predicted,expected)`.

On revisions with `synthesis/objectives.md`, use `./metal synth solve SPEC -o NEW_DIR` to solve a contract directly, or `refine TRAIN --spec SPEC` to give failed proofs back to genetic search. Use `design FILE` for a finite objective in Metal, `laws PROGRAM` to discover properties and `improve PROGRAM --spec SPEC` to compare verified renderings. Give each command a new output directory. Keep the original genome when optimizing deployment code. Only a separate spec can certify the intended answer.

Read `run.kn` for the first mismatch and the proof verdict. An exact sample fit alone proves nothing beyond those rows. Resume with `--resume DIR/checkpoint.kn` and a larger cumulative budget on the same training protocol. Inspect the candidate with `./metal synth decode DIR/tokens.kn`. Keep the original specification. Never relax it or enable approximate acceptance just to get a published program.

## Prove a first result

This example uses two different descriptions of a cap. The implementation selects a value. The specification describes three disjoint input regions.

```sh
set -eu
make metal
d=$(mktemp -d build/write.XXXXXX)
printf 'fn main(x) = min(max(x,0),100)\n' > "$d/cap.kn"
cat > "$d/rule.kn" <<'KN'
spec(x) = (x < 0 && out == 0) ||
          (0 <= x <= 100 && out == x) ||
          (x > 100 && out == 100)
KN
./metal --json check "$d/cap.kn" --spec "$d/rule.kn" --order --no-solver
./metal --json build "$d/cap.kn" --spec "$d/rule.kn" --order --no-solver -o "$d/cap"
test "$("$d/cap" 145)" = 100
test "$("$d/cap" -7)" = 0
```

For a real change, save the spec and regression cases beside the project tests before editing the implementation. Try an off-by-one mutant in a temporary file and require the intended rejection. Keep user-owned specs fixed. Report a conflict if a requirement needs revision.

- Use `--spec FILE` when every input has exactly one valid signed result. Use `spec(args) = ...` with `out` and independent math. It implies strict checking. A range alone can leave multiple valid outputs.
- Use `--strict --laws FILE` instead for relationships between calls, such as `law stable(x) = main(main(x)) == main(x)`. Use `never` for impossible states. Check `docs/law-coverage.md` for gaps. Laws only establish their stated properties.
- Put `req` and `ens` on helpers. Satisfy each precondition at the call site. Use `prove` for intermediate facts and an invariant for a loop. See `examples/clamp.kn` and `examples/sum.kn`. Distinguish any assumed axioms from proved facts.

## Choose the smallest supported representation

- Put helpers before callers. Ordinary functions cannot recurse. Return the last expression. Avoid shadowing, unused bindings and implicit Boolean conversions. Use `int(predicate)`, exhaustive enum matches and explicit `else` branches.
- For a browser, worker or Node, read [Metal for the web](../../docs/web.md). Build pure functions with `--target wasm32` and keep the separate spec. Add `--batch` for arrays or pixels. Check BigInt results against native output, including odd and empty batches.
- For byte input, text or floating-point tasks use `--target wasm32 --io --stream` with `loadMetalStream` or `createMetalStreamWorker`. Set a tight output limit. Check both `status` and `fault`. Failed calls discard output. Keep browser APIs in the host. Try `--simd` for eligible batch kernels and stream operations, check tails and invalid slices, and measure both builds on the intended engine.
- For a File, Blob or response body, use `runStream(input, {inputLimit, outputLimit})`. Metal collects all input before execution. To transfer an entire disposable Uint8Array to a browser worker use `runTransferred`. This detaches every view of its buffer. Use `run` when the caller still needs the bytes.
- For large files or early output, add `--chunks` and use `loadMetalChunks` or `createMetalChunkWorker` from `metal.mjs`. Use `proc chunk(n)` with `buf input[N]` for direct access. A reader-style `proc chunk()` must consume each full input. Flush at EOF in `proc main()`. Test empty input, split records, output bounds and failure after an earlier write.
- A pure executable takes 0 to 32 unrestricted i64 arguments and returns one i64. Decimal arguments outside the domain or bad arity exit 64. Check stdout including the newline, stderr and exit status.
- Runtime arithmetic must fit signed words. Proof arithmetic uses mathematical integers. Guard division against zero and the minimum i64 divided by negative one, including remainder. Division truncates toward zero. Check bounds before indexing, as in `0 <= i < len(prices)`.
- Use local move-only arrays for bounded working data. For immutable integers use `list prices { 8 12 14 }` or the rectangular `table` in `examples/rates.kn`. A caret repeats the previous row's value in the same column. Index a column as `rates_fee[i]`.
- If the checkout includes `examples/totals.kn`, build it to confirm native `query` support for filtering, grouping and summing integer columns. For richer data, persistent tables or geometry, check the separate experimental frontend in `forms/README.md`.
- For effects, put checked pure helpers before a final `task` with `proc main()`. Follow `docs/tasks.md` and `examples/argument.kn`. Check and build with `--io`. Add at most one of `--workers` and `--net`. Network modules need a separate host, as in `make lfetch`. Test short reads, errors, limits and exit codes. External spec and strict law modes do not cover tasks.
- Inside a task, write a small numeric procedure on one line in a `short { }` block: `zeros(a) b=a c=0 while b>0 {b/=5 c+=b} c`. Parameters and locals are the letters `a`, `b`, `c` in order, a new local must take the lowest free letter, and the last expression is the result. Use `metal expand FILE` to read the ordinary `proc` it stands for. See the short procedures section of `docs/tasks.md`.

## Close the check loop

Read newline-delimited JSON from stderr. On failure, inspect `code`, `line` and any `model`. Replay a model as a regression case. E30 points to overflow, E31 to zero division, E34 to a forbidden answer and E69 to an alternative allowed answer. For E69, inspect the spec with its owner.

`--order` handles a subset of proofs. E47 with `--no-solver` means an obligation remains open. Use `make solver` with uv if needed and repeat without `--no-solver` for solver diagnostics. Never remove the spec or laws to obtain a passing build.

Keep the successful check flags on the build. Use a fresh output path and stop on a nonzero exit, since an old executable can survive a failed build. Run boundary and rejection tests. Report the revision, files, commands, guarantees and any untested effects.
