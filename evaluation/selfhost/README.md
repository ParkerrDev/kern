# Metal Lang improving Metal Lang

Metal Lang can propose a program, ask the existing compiler to disprove it, repair it with the counterexample and compare verified alternatives. A separate experiment applies the same process to the search engine and a compiler decision. Ordinary builds never start a search or install a winner.

[Try the commands](../../synthesis/objectives.md) · [Read the measurements](evidence/summary.kn) · [Replay the checks](#replay)

## What changed on a real program

The [distance rule](../../examples/synthesis/distance.spec.kn) fixes the answer for every pair of signed 64-bit inputs. Each objective tried 32 distinct sources, including the incumbent and an intentionally wrong operator. The wrong program failed with E34. Thirty-one passed. Each selected result ran against six reserved examples on x86-64 and emulated AArch64.

| Complete Metal Lang source | o200k_base | x86-64 bytes | AArch64 bytes |
| --- | ---: | ---: | ---: |
| [Original two-instruction genome](../../examples/synthesis/seed.kn) | 102 | 825 | 1,028 |
| [Smallest combined binaries](evidence/bytes/winner.kn) | 46 | 736 | 888 |
| [Shortest source](evidence/tokens/winner.kn) | 42 | 737 | 892 |

Counts include the final newline and full ELF startup code. Sharing the difference in a binding saved executable bytes. Repeating the subtraction saved tokens. The [40 paired native batches](evidence/benchmark/run.kn) each included one million calls with answer checks. Median batch times were 6.744 ms for the incumbent and 5.961 ms for the size winner. These figures include the harness and process startup.

A second route [solved the rule directly](evidence/solve/run.kn) after three counterexamples. Metal Lang [proved symmetry, zero on the diagonal and nonnegativity](evidence/laws/laws.kn) and retained three false conjectures in the [trial ledger](evidence/laws/run.kn). The [genetic repair example](evidence/refine/run.kn) learned absolute value in two rounds of 16 attempts. Its first candidate had zero training error and failed the exact rule on -1.

## Did search get better?

[The outer search](tune.py) evaluated 15 choices of tournament pressure, immigration, crossover, repeated mutation and initialization on six functions with eight seeds. Metal Lang selected the highest exact count and broke ties with effort. An unsuccessful trial paid the full attempt budget. Selection consumed 1,080,000 proposals. The [frozen result](evidence/tuning/policy.kn) adds a short deterministic sweep of single instructions and changes sampling frequencies.

The following 192 tests used eight different functions and seeds 901 through 924. Each method spent 1,500 attempts per test. An independent scalar evaluator had to agree with every training and reserved row. This is finite test coverage. These functions are small integer tasks with related operators.

| Exact results out of 24 | Default | Tuned | Random |
| --- | ---: | ---: | ---: |
| Absolute sum | 16 | 21 | 15 |
| Clipped difference | 14 | 11 | 9 |
| Squared sum | 18 | 19 | 16 |
| Range of three inputs | 0 | 0 | 0 |
| Minimum of a product and a third input | 16 | 19 | 0 |
| Sign of a sum | 15 | 22 | 16 |
| Maximum of a difference and a third input | 16 | 23 | 2 |
| Sum of squares | 4 | 4 | 1 |
| **Total out of 192** | **99** | **119** | **59** |

The tuned policy gained 46 cases and lost 26. It regressed on clipped difference and still failed every range trial. Only the attempt budget was equal. The default scored 237,771 candidates, the tuned version scored 239,117 and random scored 274,226. Duplicates consumed the remaining attempts. [All trials and discovery costs](evidence/tuning/results.kn) are retained. Do not infer that the tuned policy wins on a new application. Try `--policy examples/synthesis/design/tuned.kn` and retain the default as a control.

## Optimizing the engine

[The specializer](../../synthesis/policy.py) combines four optional changes. A Metal Lang program packs operand counts from the encoding declaration. Another transformation caches initial column offsets, another exits completed opcode branches early and the last specializes the row evaluator to absolute loss. An incompatible metric must fail before search. Policy files contain six integers giving flags, parent draw, immigration interval, crossover draw, repeated mutation draw and initialization. The policy affects the checkpoint fingerprint.

[The experiment](engine.py) checked all 65,536 instruction words and compared complete search archives at all eight input widths on both CPU backends for all 16 combinations. Every pair had to agree. Earlier exploratory runs with only the first three changes showed no dependable speed benefit. An initial size-constrained timing run retained the incumbent. The final experiment included the absolute-loss specialization and evaluated a separate held-out workload.

| Engine | x86-64 bytes | AArch64 bytes | Paired native runtime ratio | Descriptive 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Default | 17,963 | 25,356 | 1.000 | Reference |
| [Smallest eligible engine, flags 9](evidence/specialization/size.kn) | 17,319 | 24,448 | 0.904 | 0.893 to 0.912 |
| [Training timing winner, flags 14](evidence/specialization/policy.kn) | 17,671 | 24,912 | 0.906 | 0.899 to 0.915 |

Both specialized engines support absolute loss only. For all metrics, flags 1 alone reduced sizes to 17,883 and 25,208 bytes. Use `--policy examples/synthesis/design/compact.kn` for flags 9. Omit the flag to restore the original engine.

The [training objective](evidence/specialization/objective.kn) rejected any increase in either executable size. Training used 16 measured blocks of 30,000 attempts on ten distance rows. Timing winners varied across runs. Validation used 40 balanced pairs per finalist with 60,000 attempts on 125 range rows. Each pair received the same seed and had to emit identical archives. Timings include startup, request and report. The median of per-pair elapsed-time ratios uses 5,000 deterministic paired bootstrap resamples. These intervals are descriptive, without adjustments for multiple comparisons, host drift or selection. Compiler timing intervals crossed 1 for both finalists. Median observed peak RSS was 524 KiB for flags 9 and its control. No general compile speed or memory improvement is established. [All measured blocks](evidence/specialization/results.kn) are retained.

The recorded run used Linux x86-64 on an Intel Core i9-14900HX, logical CPU 10. The observer recorded 48 samples, CPU pressure above 5% and a rising throttle counter. Energy counters were missing or restricted, wall power was unavailable, GPU and process visibility were partial and short jobs may have escaped sampling. No energy saving is claimed. Private process traces stay outside the repository.

## How much is self-hosted?

The [experimental selection pass](select.kn) decides which comparisons can use a conditional move, which arms to exchange and what condition to emit. An [independent exhaustive mapping](select.spec.kn) checks the arithmetic. The ordinary compiler builds the decision program. Its 64 outputs drive an experimental compiler built from the assembly sources. That compiler rebuilds the decision program and produces another compiler. [Both stages matched byte for byte](evidence/bootstrap/results.kn). Sixty emitted programs matched the original compiler, including the synthesis engine. A wrong condition offset failed the external spec. The parser, verifier, assembly lowering and bootstrap harness remain separate trusted components. This establishes a fixed point for one decision, with no general proof of compiler correctness.

## Language, data and geometry

- [Literal mining](language.py) found 15 occurrences of 1,000,000 across three training programs. A proposed `1m` spelling reduced the total for three different generated functions from 234 to 222 tokens in both measured tokenizers. Expansion had to restore the exact original bytes before verification. This small, related corpus provides insufficient evidence for a language change. The spelling remains experimental. Existing comparison, median and clamp rewrites reduced three other fixtures from 56 to 36 tokens. [Read the two-tokenizer study](evidence/language/results.kn). Source length cannot measure provider billing, repair effort or agent productivity.
- [The layout objective](../../examples/synthesis/design/packing.kn) chose three-bit residuals and a 64-bit base. [The materializer](artifacts.py) packed eight readings into 11 bytes against 64 for the original i64 payload, read the bytes back, emitted a decoder and checked its output for every signed index. The schema and decoder are excluded from both payload sizes.
- [The geometry objective](../../examples/synthesis/design/panel.kn) chose a five-unit extrusion with volume 360. The generated solid has eight vertices and twelve faces. Both targets replayed the height at every vertex. The checks cover the stated geometry and clearance. They make no prediction of structural strength.

## Replay

Use the prerequisites in [Program by objective](../../synthesis/objectives.md), a C compiler and `tiktoken==0.14.0` in the checkout virtual environment. Choose an allowed CPU on the measurement host. The checked-in sample was collected from revision `f51bd8f`. The audit and evidence files were added afterward. Compiler hashes can differ when debug sections contain a different build path.

```sh
make metallang metallang-cross solver
uv pip install --python .venv/bin/python tiktoken==0.14.0
make synth-test
python3 -B -m evaluation.selfhost.audit
python3 -B -m evaluation.observe run --cpu 10 -o build/study.host.json \
  -- .venv/bin/python -B -m evaluation.selfhost build/study
python3 -B -m evaluation.observe report build/study.host.json
python3 -B -m evaluation.selfhost.audit build/study
```

The [audit](audit.py) replays winner certificates and laws, checks coverage and budgets for every policy trial, reconstructs the recorded decision, recomputes timing intervals and runs [Metal Lang laws over the summary](audit.kn). A deliberately corrupted token result must fail. The audit tests these particular recorded claims. A change in winners, task outcomes or measurements warrants a new review. A full replay regenerates the trials, executables and intermediate sources. No formal evaluation scores or release permissions follow from these development measurements.
