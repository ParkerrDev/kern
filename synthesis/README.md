# Program and geometry synthesis in Metal Lang

[Synthesize 3D geometry](geometry.md) with `metallang synth shape`. Search for a wing planform, fit a body around a required space or supply your own Metal Lang mesh generator and simulator.

Start with examples of what a function should return. Metal Lang searches for a short sequence of instructions that computes the answer. The winner is a pure `.kn` file, a compact token stream and a standalone native executable.

Already have a contract or a working program? [Solve a spec, feed counterexamples back into search, optimize a function or benchmark a design](objectives.md). The [self-improvement study](../evaluation/selfhost/README.md) applies these commands to Metal Lang itself.

Use [typed graph synthesis](evolution.md) to measure repeated work, train an operator policy, fill typed holes and reuse proved fragments. The original KGP1 commands remain available below.

## Try it

Use a Linux x86-64 checkout with `python3` 3.10 or newer on PATH, GNU Make, binutils and the solver installed by `make solver`. From the checkout root, run the following commands.

```sh
make metallang solver
./metallang synth search examples/synthesis/distance.train.kn \
  --holdout examples/synthesis/distance.test.kn \
  --spec examples/synthesis/distance.spec.kn \
  --seed 1 --budget 10000 -o build/distance-run
build/distance-run/winner -8 5
cat build/distance-run/tokens.kn
```

The executable prints `13`. The search found a subtraction followed by an absolute value. These two tokens are the complete body of the [bounded distance function](../examples/synthesis/distance.spec.kn).

```metallang
list kgp1 { 2 12424 32768 }
```

The first number is the input count. Each following number is an instruction. The compiler accepts this list as ordinary Metal Lang data. Decode it to a function, recover the tokens and use the list to seed another search.

```sh
./metallang synth decode examples/synthesis/seed.kn -o build/decoded.kn
./metallang synth encode build/decoded.kn -o build/roundtrip.kn
cmp examples/synthesis/seed.kn build/roundtrip.kn
./metallang synth search examples/synthesis/distance.train.kn \
  --start build/roundtrip.kn --budget 100 --spec examples/synthesis/distance.spec.kn \
  -o build/seeded
```

`encode` accepts a token list or the exact function form printed by `decode`, including its final newline. Use a token list for manual edits. The search vocabulary excludes arbitrary expressions, effectful tasks, loops, proofs and geometry declarations. Those remain available to describe the problem or check the result.

## Give the search a goal

Use a [Metal Lang table](../forms/table.md). Each row contains inputs followed by the expected result. The compiler reads the names, signed integers and repeated values. A caret repeats the value directly above it.

```metallang
table samples {
  x y distance
  -9 4 13
  ^ 0 9
  5 -2 7
}
```

Each split accepts 1 to 4,096 unique input tuples with 1 to 8 inputs and one output. Values range from -1,000,000 through 1,000,000. For more than 256 rows, use multiple tables with the same columns. Overlapping training and test inputs are rejected.

### Compute examples from geometry

A [second input](../examples/synthesis/profile.kn) defines a polygon, extrudes a solid, traces the outline, queries the height and proves two properties. Its pure functions `inputCount()`, `sampleCount()` and `sample(i,j)` supply a matrix. The final column, `j==inputCount()`, gives the expected result. This is also a way to expose data from a query or a mathematical model.

```sh
./metallang synth search examples/synthesis/profile.kn \
  --holdout examples/synthesis/distance.test.kn \
  --spec examples/synthesis/distance.spec.kn -o build/shape-run
cat build/shape-run/run.kn examples/synthesis/audit.kn > build/audit-run.kn
./metallang build build/audit-run.kn -o build/audit-run
build/audit-run
```

The final program reads the report and prints the number of live tokens. Its [laws](../examples/synthesis/audit.kn) check proposal accounting, the recorded proof status and the absence of sample errors. These laws check the recorded fields. The original proof obligation still comes from the independent spec.

### Choose a metric

| Option | Meaning |
| --- | --- |
| `--metric absolute` | Minimize the sum of absolute errors. Default. |
| `--metric squared` | Minimize the sum of squared errors. |
| `--metric mismatch` | Count incorrect rows, regardless of error size. |
| `--loss FILE` | Compile a pure Metal Lang `fn loss(predicted,expected)` into the native search loop. Each call must return an integer from 0 through 10¹⁵. |
| `--length N` | Limit the body to 1 through 24 tokens. Defaults to 12. The identity always takes zero tokens. |
| `--seed N` | Nonzero unsigned 64-bit initial state. Defaults to 1. |
| `--budget N` | Total proposals, including the identity, warm start and skipped duplicates. Defaults to 10,000. Maximum 10 million. |
| `--random` | Use independent random immigrants after the seeds. Useful as a baseline. |
| `--approximate` | Explicitly permit mismatched example rows. A supplied spec must still pass. |

For an asymmetric objective, [this loss](../examples/synthesis/penalty.kn) charges twice as much for underestimates. The loss file is trusted source. Metal Lang checks it separately with I/O disabled before building the task. A negative or oversized loss during evaluation stops the run.

```sh
./metallang synth search examples/synthesis/distance.train.kn \
  --loss examples/synthesis/penalty.kn -o build/penalty
```

## Decide what to accept

1. The [Metal Lang engine](engine.kn) scores candidates using training rows alone. It keeps the lowest total loss, then the fewest live tokens. Exact ties retain the earlier winner.
2. The [driver](cli.py) decodes the winner, checks the inverse encoding, compiles it and runs the executable on every training and held-out row. Its answers must agree with the token machine. The recorded training loss must reproduce.
3. By default every answer must match the label, even if a custom loss returns zero for a wrong answer. A supplied `--spec` triggers a second build. It must pass Metal Lang's specification checks and produce identical executable bytes.
4. The new run directory contains `run.kn` and `checkpoint.kn`. On acceptance it also contains `winner.kn`, `tokens.kn` and `winner`. A sample or specification rejection exits nonzero and withholds all three winner files. Invalid requests and failed tool invocations can stop before a report exists.

Standard output is a complete Metal Lang source file identical to `run.kn`. The `result` table gives acceptance, sample accuracy, proof status, permission to approximate, archive size and executable bytes. For `proof`, 1 means passed, 0 means failed, and -1 means no spec was supplied. The `train` and optional `holdout` tables record total loss and mismatch count. A `train_miss` or `holdout_miss` list gives the first failing tuple, expected value and actual value.

Counts and settings live in `counters` and `protocol`. Metric codes 0 through 3 mean absolute, squared, mismatch and custom. Unsigned state uses high and low 32-bit words. Digests are eight big-endian 32-bit words. A proof covers the emitted pure function under the supplied rule. The task implementation, compiler and hardware have separate trust assumptions.

Freeze the rule and test data before search. Using failures on the held-out rows to choose the next seed or objective turns them into development data. Get fresh cases before claiming generalization.

## Resume a run

```sh
./metallang synth search examples/synthesis/distance.train.kn --budget 1000 \
  --approximate -o build/first
./metallang synth search examples/synthesis/distance.train.kn --budget 10000 \
  --resume build/first/checkpoint.kn --spec examples/synthesis/distance.spec.kn \
  -o build/continued
```

The budget is cumulative. Checkpoints are written at the end of a run. Run in stages to limit lost work on interruption. Keep the same engine, compiler bytes, training rows and order, loss, seed, mode and maximum length. Every archived genome is re-evaluated before breeding resumes. The checksum detects accidental changes. It cannot authenticate a checkpoint from another party. For a different objective, use `--start` with a previous `tokens.kn` and score it afresh.

## How evolution works

The population is a MAP-Elites archive. Each cell retains the best program for one length and final opcode. Length preserves small building blocks. The last opcode keeps alternative ways to combine results available for later breeding. The identity occupies its own cell.

The engine chooses parents from the best program, uniformly sampled cells and two-way tournaments. It copies parents into scratch storage before editing them. Operators can insert or delete an instruction, change one operand, perturb a constant, attach a new expression to a live result or combine a prefix and suffix from two parents. One in eight proposals injects a fresh random program after initialization. A seeded xorshift64 generator makes the draw order reproducible.

A backwards pass follows reads from the result register and drops unreachable instructions. An exact match to the current occupant skips evaluation. The engine decodes each remaining instruction once for a whole column of examples. Destination writes create a new column, so an instruction can safely read the register it replaces. The engine never compiles or executes arbitrary mutated machine code.

## Packing instruction words

Use `./metallang synth encode examples/synthesis/seed.kn --binary -o build/seed.kgp` for packed storage. Both `decode` and `--start` also accept the packed form. The [field laws](../examples/synthesis/word.laws.kn) check that replacing the operands leaves the upper seven bits intact and vice versa. `make synth-test` checks the actual `joinWord` helper with Metal Lang's local bitwise checker.

The six-byte header consists of ASCII `KGP1`, one byte for input count and one byte for instruction count. Each following instruction occupies one little-endian unsigned 16-bit word. The [codec](encoding.py) rejects unsupported headers, trailing bytes, wrong sizes, dead instructions and nonzero unused operands.

```text
15       12 11     9 8      6 5      3 2      0
   opcode      dst       a        b        c
```

Eight registers start with input `i % inputs` in register `i`. Return register 0. Unused operands are zero, except for the literal whose low nine bits encode a value plus 256. Each arithmetic result saturates at ±1,000,000. A standalone call with any input outside that domain returns zero.

| Code | Result | Code | Result |
| --- | --- | --- | --- |
| 0 | Copy a | 8 | Absolute value of a |
| 1 | Literal from -256 through 255 | 9 | Negate a |
| 2 | a + b | 10 | 1 if a > b, else 0 |
| 3 | a minus b | 11 | 1 if a equals b, else 0 |
| 4 | a times b | 12 | b if a is nonzero, else c |
| 5 | a / b, truncated toward zero | 13 | Square a |
| 6 | Minimum of a and b | 14 | Remainder with the sign of a |
| 7 | Maximum of a and b | 15 | Sign of a |

Division and remainder by zero return zero. Even a product of two bounded values fits in a signed 64-bit intermediate. The register index of each written value remains visible in the emitted source so the inverse encoding preserves aliases.

## Replay existing floating-point programs

```sh
./metallang synth replay examples/synthesis/replay.kn
```

The [example](../examples/synthesis/replay.kn) runs two programs on two rows. The profile list gives one length per program. The optional `genes` table contains contiguous instructions with columns `op dst a b c`, each a signed 32-bit integer. An empty program returns the first seeded register. Use 1 to 64 programs. The `inputs` table supplies up to 256 rows and 64 columns. An optional `list scale { 100 }` divides all inputs by 100. The output shows decimal values in comments followed by a `binary64` table. Each signed integer carries the exact 64 bits of one result.

The [profile tables](legacy.py) preserve different operation orders, input policies, constants and limits. [Native replay](legacy.kn) tracks precision per register. `trading` and `classify` use eight registers and up to 64 instructions. `classify` expects 18 inputs and promotes comparison results to binary64. `physics` and `policy` use up to 48 instructions, with eight and twelve registers respectively. Some math functions use bounded series approximations. Expect rounding differences around transcendental operations.

Floating-point support currently covers evaluation of existing programs. New evolution targets KGP1. The old floating-point search checkpoints, domain-specific scoring, ensemble training and neural model trainers remain separate.

## Check and measure

```sh
make synth-test
python3 -m evaluation.synthesis -o build/search.kn
./metallang check build/search.kn --no-solver
cat build/search.kn examples/synthesis/summary.kn > build/summary.kn
./metallang build build/summary.kn -o build/summary
build/summary 0
build/summary 1
```

The [summary](../examples/synthesis/summary.kn) queries the default benchmark tables and checks for twelve runs per method with equal proposal totals per task. Its executable counts exact sample fits for genetic search (0) and random search (1). Changing the suite or seed count requires matching changes to those laws.

The [tests](../tests/synthesis.py) use an independent scalar evaluator, the native engine, emulated AArch64 and compiled programs. They require `qemu-aarch64-static` and a solver. An optional [fixture checker](../tests/synthesis_vectors.py) accepts external vector blocks with `profile` and `cases`. Each case contains `prog` and binary64 bit patterns in `x` and `y`. Programs free of transcendental operations must match exactly. The others must have absolute error divided by `max(1,abs(expected))` below 0.001.

The [search suite](../evaluation/synthesis.py) alternates genetic and random search across nine small public functions. Each gets 10,000 proposals per seed, using seeds 101 through 112 by default. It records every attempt count, actual evaluation count, sample failure count and winner length. Compare successes with the same budgets. The suite is a development check, with no claim about general program synthesis or wall-clock speed. Keep [host observations](../evaluation/observe) local.
