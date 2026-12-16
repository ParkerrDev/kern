# Can Metal Lang improve its own optimizer?

**Yes, within a bounded search. Keep the first learned rule.** It proved 56 of 64 runs across two suites, up from 23 with the previous [graph policy](../../synthesis/evolution.md). By round three the optimizer had improved its development score again, but proved only 49 of those 64 runs. The [promotion check](gate.kn) rejected the later rule.

All numbers below refer to small, pure integer functions. Each suite has eight functions and four seeds per function. A proof covers the signed input domain in the supplied specification. Repeating a proof with four seeds measures search reliability on that function.

## Try the result

From the repository root on Linux x86-64, build Metal Lang and install the solver. Use a new output directory for each command.

```sh
make metallang solver
python3 -B -m evaluation.recursive apply examples/synthesis/distance.train.kn \
  --spec examples/synthesis/distance.spec.kn \
  --policy evaluation/recursive/evidence/first.kn -o build/distance-recursive
build/distance-recursive/winner -9 4
```

The answer is 13. Substitute your own training table and independent specification for a function with one to three inputs. The last column holds the expected output. Inputs and outputs of examples must fit ±1,000,000. The generated program returns zero if any input is outside that range. The default limit is 128 proposals. A failed search does not publish a winner. The command leaves ordinary builds and the default search policy alone.

## How the loop closes

1. **Programs.** Start with graph policy 5 from the [earlier study](../breeding/transfer.md). The search builds typed expressions, evaluates examples, mutates existing programs and calls Metal Lang to prove finalists. A failed proof can provide another example.
2. **Search language.** Mine single-input operations from proved graphs. Squaring a value, taking its magnitude and negating it can become one search step on a larger expression. The compiler still sees ordinary Metal Lang. Every composition needs its own proof.
3. **Optimizer.** A compiled Metal Lang function ranks proposals using three numbers. They count missing inputs, distinct operations and repeated input uses. Lower scores go first. The same function ranks candidate rewrites of itself. Seven challengers compete with the incumbent. A [Metal Lang tournament](../../synthesis/learn.py) and a separate calculation must agree. A change that loses any previously proved development case is ineligible.
4. **Compiler.** Each selected optimizer searches for an index into a real x86 instruction selection table. The [bootstrap](compiler.py) checks all 64 entries, rejects collisions between different answers and generates a private compiler with a 32-byte table. That compiler regenerates the table. Both compiler builds must be byte-identical and match the original compiler on 61 program builds. The new compiler builds the next optimizer. Its output must match the original compiler's bytes.
5. **Independent decision.** Freeze policy files before evaluation. For each proved result, repeat the proof and build with the reference compiler and the experimental compiler. Compare the x86-64 outputs byte for byte. Build again for AArch64. Replay both architectures against an independent reference on withheld and boundary inputs. A separate Metal Lang program and Python must agree before a recommendation is written.

The original compiler and solver, task definitions, budget, observation code and promotion check stay outside the search. Python orchestrates the experiment, constructs graphs and emits assembly from fixed templates. The experiment changes the vocabulary available to synthesis and a single compiler component. It does not rewrite the surface syntax, proof kernel, runtime or arbitrary compiler passes.

## What improved

| Method | Transfer | Confirmation | Combined | Proposals | Evaluated |
| --- | ---: | ---: | ---: | ---: | ---: |
| Existing graph policy 5 | 13/32 | 10/32 | 23/64 | 7,037 | 6,393 |
| First learned rule | 32/32 | 24/32 | **56/64** | **2,368** | **2,247** |
| Three rounds, fixed mutation order | 28/32 | 20/32 | 48/64 | 3,284 | 3,059 |
| Three rounds, recursive order | 29/32 | 20/32 | 49/64 | 3,953 | 3,662 |

The first rule gives priority to expressions that use all the inputs. It combines that order with three learned operations. It gained 33 runs and lost none against policy 5. It missed all four seeds on each of two confirmation functions, `x-z*y` and `x*x+y*y`.

The third rule scores missing inputs plus repeated uses minus operation count. It also dropped negation from its vocabulary. Its development cost fell from 248 to 223 proposals with all 15 cases proved. It lost seven runs on negated maximum and negated minimum relative to round one. The fixed-order control also evolves rules, but evaluates the first seven untried mutations in generator order. The recursive search proved one more run overall than that control, spent 669 more proposals and lost cases that the control solved. These data do not establish a general benefit from deeper recursion.

The final rule alone proved 25/32 transfer runs. Its vocabulary alone proved 14/32. The combination proved 29/32. These two ablations cover round three only. Each method has the same proposal cap. The original policy consumes the seed stream lazily. Reordering evaluates structural features on an entire list before scoring proposals. That preparation is separate in the `planned` column.

## What it cost

The first tournament charged 6,062 development proposals, including losing policies. Adding that to 2,368 gives 8,430, more than the baseline's 7,037. All three recursive tournaments together charged 15,308. Each failure pays the full cap. The fixed-order control shares round one. Training also rebuilds compilers and runs checks.

Across both test batches, policy 5 took 1.58 seconds and the first learned policy took 2.49 seconds. Training both paths plus the compiler stages took 25.76 seconds. Test batch times include rule compilation, search, proof and training replay, excluding the later independent audit. The observer took 67 samples and recorded CPU pressure, increasing CPU throttling counters and GPU throttling. These are single runs in fixed order. No speed or energy claim follows.

The alternative table occupies half as many bytes. Both linked experimental compilers measured 221,608 bytes. Their output passed all 61 comparisons at each of four compiler stages. Across all methods, the audit rebuilt 215 successful trials and replayed 5,711 additional cases on each architecture. ARM used QEMU.

## Reproduce the study

Use Python 3.11 or later, GNU binutils, Clang, the repository solver and `qemu-aarch64-static`. Keep input files stable throughout the run. Only the experimental compiler is rebuilt inside the output directory.

```sh
make metallang metallang-cross solver
python3 -B -m unittest tests.recursive
python3 -B -m evaluation.observe run -o build/recursion.host.json -- \
  python3 -B -m evaluation.recursive study -o build/recursion
```

[Transfer results](evidence/transfer.kn) · [Confirmation results](evidence/confirmation.kn) · [Task definitions](tasks.py) · [Recommended policy](evidence/first.kn) · [Rejected candidate](evidence/recursive.kn)

Method IDs 0 through 5 mean policy 5, first round, fixed order, final priority only, final vocabulary only and final recursive policy. The confirmation set was added after observing the first transfer regression. No ranker or mutation strategy was changed between the two sets. Both sets now participate in the release decision. Future optimization needs fresh tests.

The study writes `recommended.kn` only when the first round beats the original policy on both suites. A later policy also has to beat the first and fixed-order policies on each suite. A win requires retaining every prior proof and either proving more cases or using fewer charged proposals with identical coverage. Inspect the recommendations before using them. Host traces can contain process details and should stay private.
