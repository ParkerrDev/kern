# Matched command-line programs

[Results](https://metal-lang.org/leaderboard#matched) · [Languages](https://metal-lang.org/leaderboard#directory) · [Study design](design.md) · [Raw trials](../../docs/matched-runs) · [Generated sources](../../docs/matched-sources.zip)

The question is how long a new process takes to answer a fixed batch on one host. Startup and loading code can dominate this test. A service, warmed-up interpreter, numerical library or parallel application needs a different experiment.

## Refresh both pages

Run from the repository root. With the normal Metal development environment, **make site** reads the local evidence, generates the Metal homepage and the Language Index, and updates the asset hashes. It does no timing. The [publisher](../leaderboard/publish.py) calls [report.py](report.py) after the earlier studies. It also updates the three homepage highlights from the underlying measurements. Rebuilds work without the 19 benchmark toolchains.

```sh
make site
make site-check
```

To collect a new edition 1 result, choose an available logical CPU on a Linux x86-64 measurement host. The following command uses CPU 2 as an example. It builds the compiler, collects both sessions, imports the complete archive, then refreshes both sites. The run directory under build is unique. Publication to a live server remains a separate release step.

```sh
python3 -m evaluation.matched.refresh --cpu 2
```

The [build plans](build.py) specify commands and flags. Use GCC and G++, Metal, Go, the JDK and Kotlin, .NET 10, DMD, Dart, Swift, Node with native TypeScript support, Python 3, PHP, Lua, Ruby, Perl, Lean with leanc and Rust with Cargo. Cache the locked Rust dependency before the offline release build. The shipped archive records actual versions, commands, digests and host conditions. Use the recorded Metal revision and matching toolchains to replay the same compiler comparison. A newer checkout produces a new observation.

To move results between machines, copy only the completed trial.json.gz. The local observer's raw process logs stay private. Import by content, with no filename, date or selection edits.

```sh
python3 -m evaluation.matched.report --import-run path/to/trial.json.gz
make site
make site-check
```

Every archive must match the frozen edition's script hashes, source digests, fixture digests, task order, implementation set, warmups, blocks and answer digests. The latest validated UTC finish supplies both pages. Every older archive is still checked, linked and kept separate. Never merge runs from different hosts into a single ranking. A change to the frozen generator, task frame or study design calls for a new edition with its own validator. A digest check establishes consistency with these inputs. It cannot authenticate a collector or detect forged timing values.

## What counts as equivalent work

The [generator](emit.py) imports all 48 earlier C kernels and 48 additional [programs](programs.py) into one restricted expression and control-flow representation. Each of the 19 backends emits all 96 functions in the same order. Commands select a function by its zero-based position in [the manifest](cases.py). The launch receives 160 ASCII arguments and returns one decimal result per line. All versions receive the same input order within a block. Each answer is checked against the reference, including warmups. No per-language library algorithm replacements, precomputed results or problem-specific flags.

The driver, integer types, safety checks, dispatch, memory layout, parsing and runtime are language-specific. C++ compiles the C source. Node runs the same JavaScript-compatible code as .js and .ts. The TypeScript result includes Node's handling of the extension, without a separate type-checking step. Lean uses native code via leanc. Rust keeps bounded loops and checked operations. Results apply to the fixed input domain. Equal outputs alone cannot prove algorithm identity. Inspect the [generated files](../../docs/matched-sources.zip) and the generator together.

[Per-program CSV](../../docs/matched.csv) includes elapsed ms, CPU ms, peak RSS in KiB and function tokens. [Whole-file CSV](../../docs/matched-source.csv) includes every function, argument parsing, dispatch and output once. The function counts exclude that shared driver. Neither count includes libraries, build manifests, prompts or retries. The [token audit](tokens.py) uses tiktoken 0.14.0 with o200k_base, cl100k_base and p50k_base. Compare equivalent work with C as the ceiling, Go as a comparison and Python as optional parity. Generated code length depends on emitter formatting. These descriptive counts carry no independent acceptance status.

The [directory](catalog.py) starts with the named language and markup responses in the [2026 Stack Overflow table](https://survey.stackoverflow.co/2026/technology/data) and additional languages. It discovers measured entries from published studies. Listing a language gives it no score. The explorer keeps earlier clamp, six-language, proof, utility, external and mixed-algorithm results separate. New Blood CSVs in supported schemas are picked up during publication. [Blood's released tools](https://github.com/anomalyco/blood/tree/5a34411bb54248d821159028fedd37de91f726ec), the [ZeroLang machine-code format](https://github.com/vercel-labs/zerolang/tree/524114901c1ae7628edc167533516a704f263918) and Bend's proof checker do not have validated implementations of this complete driver. The historical ZeroLang clamp pilot used 0.3.4.

## Statistical scope

The [analysis](analysis.py) follows the [fixed design](design.md). Two session medians are averaged per program. The descriptive cost is the median across family geometric means. For the primary comparison, form ratios to C within each task first, take their geometric mean per family, then use the median of those 24 ratios. The two summaries need not divide to the same number. The test counts families, even though each session contains thousands of launches.

- Blocks shuffle the execution order and reverse each measured order in the next block. See [NIST on randomized blocks](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm).
- Exact two-sided sign tests omit ties. Holm correction controls the family-wise error rate across the 18 elapsed comparisons under the test assumptions. The median intervals use binomial order statistics with Bonferroni correction. Report a direction only if the adjusted test, interval and both session estimates agree. See [R's adjustment methods](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html).
- With 24 independent families and no ties, 20 wins meet the strictest two-sided cutoff. Exact power is about 46% at an 80% chance of a family win and 91% at a 90% chance. The study can miss moderate effects. Filters, source, CPU and memory are descriptive. Repeated editions do not share one multiplicity correction.
- The team chose these short integer and ASCII tasks. Related algorithms and common startup costs can correlate families. One build per language on a shared machine leaves build and host variation unresolved. The intervals are conditional on the family model. They cannot certify selection without bias or predict arbitrary workloads. See [Kalibera and Jones on performance uncertainty](https://www.cs.kent.ac.uk/pubs/2012/3233/content.pdf).

## Independent arithmetic check

The optional R replay reads the raw elapsed measurements and reconstructs the paired comparisons using base R, including binom.test and p.adjust. It checks 162 published values. This is a second calculation on the same evidence. The [independent contract](../README.md) still governs acceptance.

```sh
python3 -m evaluation.matched.replay
.venv/bin/python -m evaluation.matched.tokens --check
python3 -m unittest evaluation.matched.test_report
```
