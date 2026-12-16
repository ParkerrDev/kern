# Matched command-line programs

[Results](https://metal-lang.org/leaderboard#matched) · [Languages](https://metal-lang.org/leaderboard#directory) · [Overall CSV](../../docs/matched-overall.csv) · [Study design](expanded.md) · [Raw trials](../../docs/matched-runs) · [Generated sources](../../docs/matched-sources.zip)

The question is how long a new process takes to answer a fixed batch on one host. Startup and loading code can dominate this test. A service, warmed-up interpreter, numerical library or parallel application needs a different experiment.

## Refresh both pages

Run from the repository root. With the normal Metal development environment, **make site** reads the local evidence, generates the Metal homepage and the Language Index, and updates the asset hashes. It does no timing. The [publisher](../leaderboard/publish.py) calls [report.py](report.py) after the earlier studies. It also updates the three homepage highlights from the underlying measurements. Rebuilds use the archived data and generated programs, so readers can verify the publication without installing every toolchain.

```sh
make site
make site-check
```

To collect a new edition 2 result, choose an available logical CPU on a Linux x86-64 measurement host. The following command uses CPU 2 as an example. It builds the compiler, collects both sessions, imports the complete archive, then refreshes both sites. The run directory under build is unique. Publication to a live server remains a separate release step.

```sh
python3 -m evaluation.matched.refresh --cpu 2
```

The [original build plans](build.py) and [additional toolchains](toolchains.py) specify commands and flags. Use GCC and G++, Metal, Go, the JDK and Kotlin, .NET 10, DMD, Dart, Swift, Node with native TypeScript support, Python 3, PHP, Lua, Ruby, Perl, Lean with leanc and Rust with Cargo. Cache the locked Rust dependency before the offline release build. The expanded field also uses the [ZeroLang 0.3.4 compiler](https://github.com/vercel-labs/zerolang/releases/tag/v0.3.4), [Blood’s bawk](https://github.com/anomalyco/blood/tree/5a34411bb54248d821159028fedd37de91f726ec), GNU Awk, Zig, Rscript, GHC with dynamic libraries, Nim, GFortran, Clang with libobjc, Tcl, Bash, Free Pascal, .NET with F# and Visual Basic, native OCaml, SBCL, Guile with guild, Vala, GNAT, Crystal, Kova, Pomarlang and Scala. Set `SCALA_LIB` to the Scala library jar matching scalac. The Kova formatter must reproduce the checked source. Put the command line tools on PATH.

The shipped archive records actual versions, commands, digests and host conditions. Use the recorded Metal revision and matching toolchains to replay the same compiler comparison. A newer checkout produces a new observation.

To move results between machines, copy only the completed trial.json.gz. The local observer's raw process logs stay private. Import by content, with no filename, date or selection edits.

```sh
python3 -m evaluation.matched.report --import-run path/to/trial.json.gz
make site
make site-check
```

Every archive must match the frozen edition's script hashes, source digests, fixture digests, task order, implementation set, warmups, blocks and answer digests. Both pages use the latest validated UTC finish in the highest supported edition. A late upload of an older edition cannot reduce coverage. Every older archive is still checked, linked and kept separate. Never merge runs from different hosts into a single ranking. A change to the frozen generator, task frame or study design calls for a new edition with its own validator. A digest check establishes consistency with these inputs. It cannot authenticate a collector or detect forged timing values.

## What counts as equivalent work

The [generator](emit.py) imports all 48 earlier C kernels and 48 additional [programs](programs.py) into one restricted expression and control-flow representation. The [additional emitters](ports.py) share that representation. Each of the 42 implementations runs all 96 functions in the same order within the common driver layout. Commands select a function by its zero-based position in [the manifest](cases.py). The launch receives 160 ASCII arguments and returns one decimal result per line. All versions receive the same input order within a block. Each answer is checked against the reference, including warmups. No per-language library algorithm replacements, precomputed results or problem-specific flags.

The driver, integer types, safety checks, dispatch, memory layout, parsing and runtime are language-specific. C++ compiles the C source. Node runs both JavaScript and TypeScript. TypeScript includes function annotations. The measurement includes loading the .ts file without a separate type-checking step. Lean uses native code via leanc. Rust keeps bounded loops and checked operations. Results apply to the fixed input domain. Equal outputs alone cannot prove algorithm identity. Inspect the [generated files](../../docs/matched-sources.zip) and the generator together.

[Overall CSV](../../docs/matched-overall.csv) lists all implementations by typical elapsed time with versions, family ratios, simultaneous intervals, sign counts, raw and adjusted p-values, session estimates and sensitivity to leaving out one family. Exact ties share a rank. A rank describes the observed order. Only contrasts with C receive a statistical test.

[Per-program CSV](../../docs/matched.csv) includes elapsed ms, CPU ms, peak RSS in KiB and function tokens. [Whole-file CSV](../../docs/matched-source.csv) includes every function, argument parsing, dispatch and output once. The function counts exclude that shared driver. Neither count includes libraries, build manifests, prompts or retries. The [token audit](tokens.py) uses tiktoken 0.14.0 with o200k_base, cl100k_base and p50k_base. Compare equivalent work with C as the ceiling, Go as a comparison and Python as optional parity. Generated code length depends on emitter formatting. These descriptive counts carry no independent acceptance status.

The [directory](catalog.py) starts with the named language and markup responses in the [2026 Stack Overflow table](https://survey.stackoverflow.co/2026/technology/data) and additional languages. It discovers measured entries from published studies. Listing a language gives it no score. The explorer keeps earlier clamp, six-language, proof, utility, external and mixed-algorithm results separate. New Blood CSVs in supported schemas are picked up during publication.

## Compiler and interpreter coverage

- **ZeroLang** uses its archived 0.3.4 compiler, imports the generated source as a graph, then builds with the release-fast profile. The original clamp pilot used the tiny profile. The [newer machine-code format](https://github.com/vercel-labs/zerolang/tree/524114901c1ae7628edc167533516a704f263918) requires a separate comparison.
- **Blood (bawk)** runs the same AWK file as GNU Awk. Both rows report the source cost of that file. The released interpreter is written in Blood. These timings say nothing about compiling the kernels as native Blood. Blood utility measurements remain in the explorer.
- **Bend** has verified proof, clamp and source measurements. It lacks a verified implementation of the full matched driver and receives no overall rank.

## Statistical scope

The [analysis](analysis.py) follows the [original design](design.md) with the [expanded field](expanded.md). The study has 32,256 timed launches and 5,160,960 checked timed outputs. Only 24 families enter the sign tests. Two session medians are averaged per program. The descriptive cost is the median across family geometric means. For the primary comparison, form ratios to C within each task first, take their geometric mean per family, then use the median of those 24 ratios. The two summaries need not divide to the same number. The test counts families, even though each session contains thousands of launches.

- Blocks shuffle the execution order and reverse each measured order in the next block. See [NIST on randomized blocks](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm).
- Exact two-sided sign tests omit ties. Holm correction controls the family-wise error rate across the 41 elapsed comparisons under the test assumptions. The median intervals use binomial order statistics with Bonferroni correction. Report a direction only if the adjusted test, interval and both session estimates agree. See [R's adjustment methods](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html).
- With 24 independent families and no ties, 21 wins meet the strictest two-sided cutoff. Exact power is about 26% at an 80% chance of a family win and 79% at a 90% chance. The study can miss moderate effects. Filters, source, CPU and memory are descriptive. Repeated editions do not share one multiplicity correction.
- For planning, search independent family counts from 1 through 200 at the same strictest cutoff. At a true 80% chance of a family win and no ties, 45 families is the first design to exceed 80% power. It needs 34 signs in one direction and has 82.6% power. Exact power can fall as sample size rises because the critical sign count changes in steps. This calculation covers the sign test alone. It gives no power guarantee for the extra decision criteria. Future studies must fix the frame before collecting any timings.
- The team chose these short integer and ASCII tasks. Related algorithms and common startup costs can correlate families. One build per language on a shared machine leaves build and host variation unresolved. The intervals are conditional on the family model. They cannot certify selection without bias or predict arbitrary workloads. See [Kalibera and Jones on performance uncertainty](https://www.cs.kent.ac.uk/pubs/2012/3233/content.pdf).

## Independent arithmetic check

The optional R replay reads the raw elapsed measurements and reconstructs the paired comparisons using base R, including binom.test and p.adjust. It checks the overall CSV against the raw measurements, including all 42 ranks, 41 decisions, sign counts and 369 numerical estimates. This is a second calculation on the same evidence. The [independent contract](../README.md) still governs acceptance.

```sh
python3 -m evaluation.matched.replay
.venv/bin/python -m evaluation.matched.tokens --check
python3 -m unittest evaluation.matched.test_report
```
