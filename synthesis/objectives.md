# Program by objective

Start with the rule that must hold. Add a score only when several answers are acceptable. Search is an explicit offline operation. A regular `metallang build` never explores alternatives.

| Starting point | Command | What the result means |
| --- | --- | --- |
| A precise answer for every input | `solve` | A checked implementation of an external spec |
| A few examples and an exact rule | `refine` | A genetic program repaired using proof failures |
| A working implementation | `improve` | The incumbent or a strictly cheaper verified alternative |
| A hypothesis about a function | `laws` | A set of replayable laws and individual failed conjectures |
| A bounded design space | `design` | Best feasible visited index and a Pareto frontier |
| A reproducible workload | `benchmark` | A table of checked native batch timings |

Run from a Linux x86-64 checkout with `make metallang metallang-cross solver`, Python 3.10 or newer and `qemu-aarch64-static` or `qemu-aarch64` on PATH. The solver is Z3. ARM execution is emulated. Use a fresh output directory for each command. All the examples below write Metal Lang data and source files.

## Synthesize a function

```sh
./metallang synth solve examples/specs/median.kn -o build/middle
./metallang build build/middle/winner.kn --spec examples/specs/median.kn -o build/middle/run
build/middle/run 9 1 4
```

The [specification](../examples/specs/median.kn) says that the answer lies between each pair of readings. It never calls `median`. Metal Lang can reject a plausible expression with a concrete input, then use that input to rule out later expressions. `run.kn` records which trial failed, the inputs and the forbidden output.

For a partially written program, mark integer holes `h0` through `h7`. A sketch is input to synthesis. Its holes must be filled before compiling.

```metallang
fn main(x) = clamp(x,h0,h1)
```

```sh
./metallang synth solve examples/specs/clamp.kn \
  --sketch examples/synthesis/design/clamp.kn -o build/bounds
```

Without a sketch the generator tries a small grammar over one to three integer inputs. The solver sees the compiler's SMT expression, boundary probes, prior counterexamples and blocked assignments. It can propose an unsafe expression. The ordinary compiler must separately establish arithmetic safety, the original relation and uniqueness for all signed inputs. The grammar, solver timeout and budget limit what can be found. Exhaustion leaves the proposals and a failing verdict. It does not prove impossibility.

## Let the genetic program repair itself

```sh
./metallang synth refine examples/synthesis/design/abs.kn \
  --spec examples/synthesis/design/abs.spec.kn \
  --policy examples/synthesis/design/tuned.kn --budget 64 -o build/repair
```

Two positive examples make the identity function look perfect. The checker can refute it with `-1`. Metal Lang asks the unchanged rule for a permitted answer, adds the new row and scores the previous genes again. The next round can learn absolute value. Read `rounds`, `refuted` and the per-round `genesN.kn` files to see the change.

The attempt budget is shared across one to 64 rounds, four by default. Each round needs at least two proposals. An exact proof stops the run early. The [KGP1 profile](README.md) limits training inputs and outputs to ±1,000,000. An out-of-domain counterexample, ambiguous spec or unknown proof cannot publish a winner. Use `--loss FILE` for a custom row loss and `--holdout FILE` for a final check with no development inputs. The holdout cannot repair a candidate. Reserve fresh cases if you change the design after reading the results.

To find additional properties, run `./metallang synth laws build/repair/winner.kn -o build/properties`. Each `trialN.kn` is a conjecture from a small library for functions of one to three arguments. Only properties that pass separately and together appear in `laws.kn`. Replay them with `./metallang check build/repair/winner.kn --strict --laws build/properties/laws.kn`. In the report, `present` uses bits 0, 1 and 2 for model values x, y and z. A missing value has no evidentiary meaning. A true property can still be too weak to specify a program.

## Improve a verified program

```sh
./metallang synth decode examples/synthesis/seed.kn -o build/original.kn
./metallang synth improve build/original.kn --spec examples/synthesis/distance.spec.kn \
  --holdout examples/synthesis/distance.test.kn --goal bytes --budget 32 -o build/small
```

The budget counts distinct sources including the original, up to 256. Use `--proposal FILE` repeatedly to submit an agent's alternatives. The compiler checks every proposed program against the same captured rule. The optimizer explores equivalent spellings, bindings, arithmetic idioms and optional KGP1 renderings. The original token list remains available for further breeding. Optimized source can lose register identities.

| Goal | Quantity minimized |
| --- | --- |
| `bytes` | Sum of full x86-64 and AArch64 executable sizes in bytes |
| `source` | Source bytes including whitespace |
| `tokens` | Exact `o200k_base` count of the complete ASCII file |
| `custom` | `rank(x86,arm,source,tokens)` among candidates where `eligible(...)` returns 1 |

Token and custom goals require `tiktoken==0.14.0`, installed for example with `uv pip install --python .venv/bin/python tiktoken==0.14.0`. An installed tool can take `--tokenizer /absolute/path/to/python`. This is a trusted interpreter. Cache the tokenizer vocabulary ahead of offline measurements. A missing tokenizer fails a token objective. Unmeasured token counts are `-1` for other goals. A [sample ranker](../examples/synthesis/design/rank.kn) combines size, tokens and a hard deployment limit. Supply `--goal custom --rank examples/synthesis/design/rank.kn`.

Trial zero is the incumbent. A tie preserves it. Methods 0 through 3 mean incumbent, external proposal, KGP1 lowering and local rewrite. Scores include only proved, compiled candidates. A Pareto point has no eligible competitor at least as good on every measured axis and better on one. Read both targets separately before deploying. The winner also runs on boundary inputs on both targets. With `--holdout` it must pass the supplied answers. Failed final checks stop publication. Never run an arbitrary proposal file as a task.

## Write a finite objective in Metal Lang

```metallang
fn count() = 64
fn feasible(i) = int(i>12)
fn cost(i) = if 0<=i<64 { (i-23)*(i-23) } else { -1 }
```

```sh
./metallang synth design examples/synthesis/design/packing.kn -o build/layout
./metallang synth design examples/synthesis/design/panel.kn -o build/panel
./metallang synth design examples/synthesis/design/panel.kn \
  --method genetic --seed 7 --budget 128 -o build/bred
```

An index from zero to `count()-1` can identify a table row, encoded parameters or a shape. `feasible` returns 0 or 1. The engine minimizes `cost` and breaks ties with optional `secondary`. Optional `value(i)` labels each trial with a meaningful integer. Each function is a checked pure Metal Lang function with unrestricted inputs. The [native runner](design.kn) can be appended to such an objective in another Metal Lang build. Its request is three little-endian unsigned 64-bit words giving method, budget and positive seed.

Method 0 enumerates, 1 breeds a population of up to 16 indices, and 2 samples randomly. The domain can contain up to 2³⁰ indices. The budget allows 1 to 4,096 evaluations, default 256. Only `exhaustive==1` establishes that every index was visited. A better domain or an omitted physical constraint can change the answer. The [panel](../examples/synthesis/design/panel.kn) models volume and clearance only.

## Measure the result

```sh
./metallang synth benchmark build/original.kn --against build/small/winner.kn \
  --spec examples/synthesis/distance.spec.kn --cases examples/synthesis/distance.train.kn \
  --budget 100000 --blocks 40 -o build/times
```

Metal Lang checks both implementations and each expected answer on both targets. The timed x86-64 batch calls a pure function once per row per repetition inside a fixed task. This includes process startup, looping, answer checks and output. It differs from timing a standalone function in isolation. Use 1 to 256 cases, at most 100 million calls per block and an even block count from 2 to 100. One warmup per program precedes the measured blocks. Execution order alternates. Reported nanoseconds are elapsed clock units. Inspect raw paired samples, host load and uncertainty before making a speed claim.

## Trust and replay

Use the [self-improvement study](../evaluation/selfhost/README.md) for host observation, policy selection, raw measurements and the independent compiler bootstrap. Python coordinates files, proposals, compiler calls and timing. The GA, design evaluation, user objectives and experimental compiler decision run in Metal Lang. Compiler, solver, operating system and measurement harness remain trusted. Source-level proofs do not prove every emitted instruction or task implementation. An output hash identifies bytes and cannot authenticate their author.

The command publishes into a new directory after validation. Treat only a successful exit and a passing verdict as a result. Diagnostic codes in trial tables are numeric Metal Lang errors. Codes 997, 998 and 999 denote a failed cross-build, unexpected checker response and timeout. Preserve the original toolchain, requirements, full report and failing trials. No experiment updates a compiler, promotes a syntax change, modifies a judge or pushes a release.
