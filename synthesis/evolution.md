# Learn a search policy, then prove a program

Three commands support different jobs. `profile` measures the original KGP1 engine. `learn` tests eight strategies for editing typed expressions and returns a small policy file. `evolve` uses a policy to search for a pure integer function. The final judge is a separate Metal Lang specification.

## Run a proved example

Use Linux x86-64 with Python 3.10 or newer and a compiler installed with the solver. From a checkout use fresh paths.

```sh
make metallang solver
ex=examples/synthesis
./metallang synth profile "$ex/distance.train.kn" -o build/profile.kn
./metallang synth learn "$ex/evolve/development" --budget 256 --seed 581 --seeds 3 -o build/lesson
./metallang synth evolve "$ex/distance.train.kn" --spec "$ex/distance.spec.kn" \
  --policy build/lesson/policy.kn --holdout "$ex/distance.test.kn" -o build/proved-distance
build/proved-distance/winner -8 5
```

The answer is 13. Distance is in the teaching set. This demonstrates the workflow. The [transfer experiment](../evaluation/breeding/transfer.md) uses different functions and seeds. You can also supply the [saved policy](../examples/synthesis/evolve/learned.kn) directly.

## Tell the engine what it can change

A sketch is an input to `synth evolve --sketch`. The ordinary compiler accepts the completed program. A sketch contains a single `fn main` declaration. Keep fixed expressions outside named holes. Each occurrence of a repeated name refers to the same expression. An integer cannot fill a Boolean hole.

```metallang
fn main(x,y,z) = if ?condition:bool { y } else { z }
```

```sh
ex=examples/synthesis/evolve
./metallang synth evolve "$ex/development/negative.train.kn" \
  --spec "$ex/development/negative.spec.kn" --sketch "$ex/choose.kn" -o build/condition
build/condition/winner -1 20 30
```

This prints 20. With no sketch the whole expression is editable. Use a sketch to specify exactly where saturation occurs. For example, [the square sketch](../examples/synthesis/evolve/square_gap.kn) reuses one expression twice and saturates the final product.

| Syntax | Result |
| --- | --- |
| `?name:i64`, `?name:bool` | Typed hole, up to eight distinct names |
| `add(a,b)`, `sub(a,b)`, `mul(a,b)` | Checked arithmetic |
| `min(a,b)`, `max(a,b)`, `abs(a)`, `neg(a)` | Integer expression |
| `sat(a)` | Clamp to ±1,000,000 |
| `gt(a,b)`, `eq(a,b)` | Boolean expression |
| `if p { a } else { b }`, `choose(p,a,b)` | Select an integer with a Boolean condition |

The [operation declarations](graph.py) supply the argument types, result types, source forms and range calculations. They generate the native Metal Lang evaluator and swap laws. The compiler checks those laws before search uses commutative operand ordering. No associative reordering is assumed. For example, saturating the first addition of 1,000,000 + 1 - 1 can change the answer. Graph sharing emits a local binding once. A mutation can replace a single live use without changing its siblings.

The entry function accepts one to eight signed integers. It returns zero if any input is outside ±1,000,000. Its spec must hold for all signed inputs. Examples and literals are bounded to ±1,000,000. Intermediates have a conservative interval within ±4,000,000,000,000. A valid expression can still be excluded by an imprecise interval. Each graph has at most 24 distinct nodes including leaves and 128 expanded occurrences. Sketches allow up to 128 lexical tokens. Effectful code, unrestricted syntax, loops and raw instructions are outside this grammar.

## What changes after a failure

1. The driver chooses a legal graph edit. A compiled [Metal Lang worker](vector.kn) evaluates new columns. Exact graph matches skip scoring within the current dataset. Previously seen output vectors count as aliases. Different graphs with identical samples can still compete.
2. Candidates compete by total absolute error, then distinct node count. The archive keeps alternatives by root operator and node count. Every exact training fit considered for publication gets an independent proof. With `--full` the engine keeps spending the budget to find a smaller proved graph.
3. Intermediate range obligations are checked once per distinct subgraph within that run. New obligations go to Metal Lang. Every finalist still faces the full spec. A [compiler session](../docs/session.md) can reuse identical solver work between check and build. Extra `--laws FILE` must independently pass strict checking.
4. If the spec produces E34, its counterexample supplies the input. The correct answer comes from the separate spec. The driver appends this row, extends cached columns, rescores every occupied cell and resets dataset-specific diversity and operator rewards. It tries alternate saturation placement. An out-of-domain witness, unresolved obligation, ambiguous spec or exhausted refinement limit can end the search. Up to 32 counterexamples can be recorded.
5. The executable runs on the final training data. Only then are optional held-out rows considered. Overlap with any development row is invalid. A disagreement prevents publication. Reuse a prior accepted directory with `--fragment DIR`. The driver reconstructs and checks the graph against its saved source and spec before admitting it. Every composition must prove its new contract. Supply up to 16 fragments of the same input width.

The result contains the captured inputs, candidate sources, `run.kn` and per-proposal tables in `history/`. Only accepted runs publish `winner.kn`, `winner` and `graph.kn`. A failed gate exits nonzero. Invalid inputs or tool failures can stop before an output directory exists. The graph format is versioned separately from KGP1. It supports shared expressions and checked arithmetic that KGP1 cannot always represent.

## Read the measurements

Graph search accepts 1 to 20,000 proposals. The limit also requires budget times (initial samples + 32) to be at most 5,000,000. Seeds are positive signed 64-bit integers. For the original KGP1 profiler, [see its measurements](../evaluation/breeding/README.md). Its numbered variants are separate from graph policies.

- In `evolution`, attempts equal invalid edits plus exact duplicates plus scored proposals. Evaluated equals novel plus alias. Counts restart their comparison history on new data. Archive rescoring is separate.
- `cell_hits` counts complete column cache lookups served. `computed` counts newly materialized scalar values including leaves. `evicted` counts cache evictions. `obligations` and `reused` count subgraph checks. `proofs` counts finalist checks. The `checks` table gives proposal, diagnostic code, session reuse and elapsed nanoseconds. Zero is success.
- The eight operator IDs are seed, enumeration, wrap, substitution, crossover, branch, arithmetic change and fragment. The label records the requested edit. A type-specific fallback can choose an atom instead. `entered` includes both new and improved cells. `ancestors` counts the final proved graph and its unique proposal ancestors by operator.
- History rows give parent and donor IDs, sample count, loss and elapsed nanoseconds. Zero identifies no parent. Outcome codes 0 through 4 mean invalid, duplicate, scored without admission, admitted and new leader. Loss -1 means unscored. The per-edit clock excludes proofs. The search clock includes checks and feedback but excludes worker compilation, final replay and reporting. The transfer test also records whole CLI time.

## What the engine can learn

Put matching `NAME.train.kn` and `NAME.spec.kn` files in a directory. Add optional `NAME.sketch.kn` and `NAME.laws.kn`. The tuner ignores test files. Use 1 to 16 tasks, 1 to 8 seeds and a cap of 1 to 4,096 proposals for each combination. It evaluates all combinations of three choices.

| Value | Enabled behavior |
| --- | --- |
| 1 | Enumerate small typed expressions and seed an affine candidate from two distinct one-input examples |
| 2 | Bias operator selection by its last 32 rewards while reserving one in four draws for uniform exploration |
| 4 | Prefer checked intermediate arithmetic and saturate a wide final result in unconstrained search |

Without a supplied policy, evolution uses control 0. Fixed sketch structure takes precedence. Local rewards give four points for a new leader, two for admission and one for novel behavior. The outer decision uses verified completions, then total attempts charging every failure the full cap, then fewer winning nodes, then the lowest policy number. A generated pure Metal Lang selector ranks the actual scores. Python checks the same decision separately. Zero verified completions produce no policy.

The policy is two integers in a Metal Lang list, version and settings. It has no authority to modify the compiler, tests or verifier. Supply it explicitly to reuse it. An operator rewarded on one task can lose elsewhere. Keep test tasks out of tuning and measure the entire cost per verified program, including failures and training.
