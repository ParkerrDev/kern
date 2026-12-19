# Matched command-line programs

[Results](https://metal-lang.org/leaderboard#matched) · [Languages](https://metal-lang.org/index-archive#directory) · [Overall CSV](../../docs/matched-overall.csv) · [Study design](expanded.md) · [Raw trials](../../docs/matched-runs) · [Generated sources](../../docs/matched-sources.zip)

The Language Index combines time, peak memory and source length for the same programs. The original timing study measures how long a new process takes to answer a fixed batch on one host. Startup and loading code can dominate this test. A service, warmed-up interpreter, numerical library or parallel application needs a different experiment.

The [research page](https://metal-lang.org/research) separates the ranked programs from the word-pair controls, earlier mixed race, utility replays and synthesis experiments. The [status page](https://metal-lang.org/status) counts independent acceptance runs from the contract ledger. A local index score cannot change that count.

## Sort the leaderboard

Choose **Index score**, **Speed**, **Startup**, **CPU time**, **Memory** or **Tokens**. Select the same column again to reverse it. The sort menu also lets you choose a tokenizer. On a phone use the arrow beside the menu. The best measurement keeps rank 1 in either direction, even when you filter by name. Select an implementation for its three component scores and the overall elapsed comparison with C. Use the arrows at the end of a row for a head-to-head comparison.

[Speed](https://metal-lang.org/leaderboard?costType=elapsed) measures elapsed time for 160 inputs including launch. [Startup](https://metal-lang.org/leaderboard?costType=startup) is a separate short command on the same builds. It launches the driver, runs the zeros function on one input (`123`), checks for `28` and a newline, and waits for exit. Each of two sessions has a warmup and 20 timed launches per implementation. Each randomized order is followed by its reverse. We average the two session medians. The 1,800 timed launches are descriptive. They carry no additional index weight and use the same fixed input for every program filter.

## Run on your machine

Use a terminal in a writable folder with curl and Python 3.10 or newer. The [installer](../../docs/bench.py) downloads the [runner](../../docs/bench-kit.zip), verifies SHA-256 before extraction and runs in a temporary user directory. No administrator access, repository checkout, package manager, service or upload is needed.

```sh
curl -fsSL https://metal-lang.org/bench.py | python3 -I -
```

On Linux x86-64, including compatible WSL2 systems, the [native kit](../../docs/bench-linux.zip) runs C, Metal, Go, ZeroLang, Alien, Omega, Fire, Gig and Blood’s bawk. The default command needs no Alien, Omega, Fire or Gig installation. It includes the measured Alien, Omega and Fire executables. The Gig executable has its debug paths removed with `objcopy --strip-debug`. The packager compares loadable code and data before and after stripping, and records both executable hashes. Gig requires AVX. The Go 1.26.11 executable was rebuilt from the same source with `go build -trimpath -o suite Suite.go` to remove local paths. The archive contains the tool and source hashes, build flags and license notices. Blood’s release targets x86-64-v3. The runner skips Gig without AVX, bawk without AVX2 and Fire without glibc 2.34. Use glibc 2.38 or newer for a compiler-free run. Older glibc systems need GCC for C or the timer. Other Linux architectures and macOS use the C and Python versions and require a C compiler available as `gcc`. macOS runs without CPU affinity. The exact memory reading needs Linux x86-64, and other systems report `ru_maxrss`. These runs describe their own machine and selected field only.

The default keeps all 96 programs, 160 inputs per invocation, two sessions, one warmup and four measured blocks. It filters each published permutation to the selected entries, preserving order and reversals. Every launch checks all output bytes. The fresh `language-index-*` directory holds a versioned run record, raw rows, JSON summaries and an overall CSV. Check for a finish time and a complete CSV before using a result. No subset is eligible for import.

Append `--list` for names, `--cpu 2` for an allowed Linux logical CPU, or `--add Python JavaScript` to include installed tools. With the remaining toolchains listed below on Linux x86-64, run all 84 with this command. Append `--check` to verify every build and startup without collecting timings.

```sh
curl -fsSL https://metal-lang.org/bench.py | python3 -I - --all
```

Full mode uses the original collector and host observation, compiles Go without `-trimpath`, and writes a complete `trial.json.gz` plus `startup.json.gz` for validation. It stops if a toolchain is missing or an answer differs. Native Metal, ZeroLang, Alien, Omega, Fire, Gig and bawk are already included. The bundled Metal compiler revision is recorded in the native manifest. To evaluate a new compiler, use the checkout workflow below.

For correctness alone, append `--check`. The [checker](correctness.py) runs each selected implementation on additional inputs from all 96 generators. It prefixes each random seed with `audit-v1/`, removes duplicates and removes every input used in that program's timing run. It compares the complete output with the reference and saves inputs and per-program output hashes. These are fresh examples within the public input distribution. They test agreement, without proving algorithm equivalence or generality.

To see how much process size matters, run the separate 24-program check. Add `--all` with the full toolchains.

```sh
curl -fsSL https://metal-lang.org/bench.py | python3 -I - --volume
```

## Language Index v1

The [leaderboard](https://metal-lang.org/leaderboard) and local runner share [one scoring function](score.py). Inspired by the category weighting in the [Artificial Analysis Intelligence Index](https://artificialanalysis.ai/methodology/intelligence-benchmarking#artificial-analysis-intelligence-index), this index gives each category one third of the score. The weights and C reference are choices for this suite. They were introduced after collecting the trials.

1. Check every output. For each program, average the two session medians for each measured cost. Count the generated function with each tokenizer.
2. Convert each cost to points using `100 * C_cost / (C_cost + entry_cost)` on the same program. Lower costs earn more points. C scores 50, half its cost earns 66.67 and double earns 33.33. Adding another entry cannot change a score on the same data.
3. **Time** averages elapsed and CPU points. **Memory** uses peak resident memory points. **Source** averages the points for the three tokenizers. Take the arithmetic mean of these three categories, then of programs within each family, then of the 24 families. Keep full precision until display.
4. Rank higher scores first. Ties at two decimal places share a rank and leave a gap. Every cost and its reference must be positive and available. A missing component leaves the entry unranked.

Since [edition 8](edition8.md#memory) peak memory comes from a second launch of every trial that is not timed. It stops the program at exit and reads the kernel’s exact high-water mark. Earlier editions used `ru_maxrss` from the timer, which includes the launcher’s own half megabyte and is rounded by up to 256 KiB on this host, so every small static program read about 520 KiB. Peak RSS includes startup and loaded runtime libraries. Static and dynamic linking can make small programs look different even when the algorithm uses the same storage. The [ranking without memory](https://metal-lang.org/leaderboard?scenario=omit_memory#stability) gives time and tokens half the weight each.

The index describes resource use on these programs. It cannot establish the best language for other tasks, safety, readability or developer productivity. The CSV records the best and worst rank when each family in turn is omitted, keeping the eligible field fixed. This measures sensitivity to the chosen workloads. Only elapsed time has statistical tests and confidence intervals. Local runs use their own C measurements and ranks.

## Refresh both pages

Run from the repository root. With the normal Metal development environment, **make site** reads the local evidence, generates the Metal homepage and the Language Index, and updates the asset hashes. It does no timing. The [publisher](../leaderboard/publish.py) calls [report.py](report.py) after the earlier studies. It also updates the three homepage highlights from the underlying measurements. Rebuilds use the archived data and generated programs, so readers can verify the publication without installing every toolchain.

```sh
make site
make site-check
```

On refresh, the site checks the native timer and packaged tools against the selected edition. It rebuilds the packaged Metal program from the generated source when its digest changes, then checks the executable against the measured build before updating the installer. The Go package keeps its documented path-stripped build. An incompatible tool or program stops publication.

To collect a new edition 8 result, choose an available logical CPU on a Linux x86-64 measurement host. The following command uses CPU 2 as an example. Allow a second logical CPU for the host monitor. The command builds the compiler, collects both sessions, runs startup, correctness and batch-size checks, packages the new Alien, Gig, Fire and Omega binaries, imports the archives and refreshes both sites. The run directory under build is unique. Publication to a live server remains a separate release step.

```sh
python3 -m evaluation.matched.refresh --cpu 2
```

The [original build plans](build.py) and [additional toolchains](toolchains.py) specify commands and flags. Use GCC and G++, Metal, Go, the JDK and Kotlin, .NET 10, DMD, Dart, Swift, Node with native TypeScript support, Python 3, PHP, Lua, Ruby, Perl, Lean with leanc and Rust with Cargo. Cache the locked Rust dependency before the offline release build. The expanded field also uses the [ZeroLang 0.3.4 compiler](https://github.com/vercel-labs/zerolang/releases/tag/v0.3.4), [Blood’s bawk](https://github.com/anomalyco/blood/tree/5a34411bb54248d821159028fedd37de91f726ec), GNU Awk, Zig, Rscript, GHC with dynamic libraries, Nim, GFortran, Clang with libobjc, Tcl, Bash, Free Pascal, .NET with F# and Visual Basic, native OCaml, SBCL, Guile with guild, Vala, GNAT, Crystal, Kova, Pomarlang and Scala. Set `SCALA_LIB` to the Scala library jar matching scalac. The Kova formatter must reproduce the checked source. Put the command line tools on PATH.

For source builds of [Alien](https://github.com/alienlang/alien) and [Gig](https://gig-lang.org/), follow the [pinned checkout instructions](edition3.md). [Fire](https://firelang.si/) uses its [released compiler kit](edition4.md#rebuild-fire). [Omega](https://www.aienos.com/) uses its [released compiler](edition5.md#rebuild-omega) and [Koru](https://korulang.org/) builds from a [pinned commit](edition5.md#rebuild-koru). The 36 languages from the [agentlanguages.dev](https://agentlanguages.dev/) catalogue each have a [module](catalogue/) that names its pinned toolchain, build and launch. Put each toolchain in `$AGENT_TOOLS/<name>/` as its module and the [edition notes](edition6.md) describe, then check it with `python3 -m evaluation.matched.catalogue.check <module>`. Export `ALIEN_ROOT`, `GIG_ROOT`, `FIRE_ROOT`, `OMEGA_ROOT`, `KORU_ROOT`, `KORU_ZIG` and `AGENT_TOOLS` before collection. If collecting manually, package the verified builds from your own run with `python3 -m evaluation.matched.kit /path/to/run` before importing it. This requires GNU objcopy. Ordinary site refreshes use the checked archive and never run the downloaded compilers.

The shipped archive records actual versions, commands, digests and host conditions. Use the recorded Metal revision and matching toolchains to replay the same compiler comparison. A newer checkout produces a new observation.

To move results between machines, copy the completed `trial.json.gz`, `startup.json.gz`, `correctness.json.gz` and `volume.json.gz` together. The [startup collector](startup.py) binds the measurements to the main archive digest, meter, CPU, host model and environment. If a companion is absent, the page omits that section. The site never borrows a previous run’s times. The local observer's raw process logs stay private. Import by content, with no filename, date or selection edits.

```sh
python3 -m evaluation.matched.report --import-run path/to/trial.json.gz
make site
make site-check
```

Every archive must match the frozen edition's script hashes, source digests, fixture digests, task order, implementation set, warmups, blocks and answer digests. Both pages use the latest validated UTC finish in the highest supported edition. A late upload of an older edition cannot reduce coverage. Every older archive is still checked, linked and kept separate. Never merge runs from different hosts into a single ranking. A change to the frozen generator, task frame or study design calls for a new edition with its own validator. A digest check establishes consistency with these inputs. It cannot authenticate a collector or detect forged timing values.

## What counts as equivalent work

The [generator](emit.py) imports all 48 earlier C kernels and 48 additional [programs](programs.py) into one restricted expression and control-flow representation. The [additional emitters](ports.py) share that representation. [Alien, Gig](functional.py), [Fire](fire.py) and [Koru](koru.py) express loops as tail calls. [Omega](omega.py) keeps loops and splits conditions that need a short circuit. Each [catalogue module](catalogue/) emits its language from the same trees under [one set of rules](edition6.md#how-the-field-was-chosen). Each kernel’s token count includes its loop helpers and any table allocation. The complete source total also includes shared utilities such as Gig’s checked table accessors. Each of the 84 implementations runs all 96 functions in the same order within the common driver layout. Commands select a function by its zero-based position in [the manifest](cases.py). The launch receives 160 ASCII arguments and returns one decimal result per line. Goth, ilo, LLMLang, Lumen, SEMAPRAX and Tacit cannot read process arguments, so they receive the same list on standard input. Hot receives it in the `MATCHED_ARGS` environment variable. All versions receive the same input order within a block. Each answer is checked against the reference, including warmups. No per-language library algorithm replacements, precomputed results or problem-specific flags.

The driver, integer types, safety checks, dispatch, memory layout, parsing and runtime are language-specific. C++ compiles the C source. Node runs both JavaScript and TypeScript. TypeScript includes function annotations. The measurement includes loading the .ts file without a separate type-checking step. Lean uses native code via leanc. Rust keeps bounded loops and checked operations. Results apply to the fixed input domain. Equal outputs alone cannot prove algorithm identity. Inspect the [generated files](../../docs/matched-sources.zip) and the generator together.

[Overall CSV](../../docs/matched-overall.csv) lists implementations by index score with category scores, omission ranks, versions and elapsed ranks. Family ratios, simultaneous intervals, sign counts, p-values, session estimates and ratio sensitivity in this file refer to elapsed time versus C.

[Per-program CSV](../../docs/matched.csv) includes elapsed ms, CPU ms, peak RSS in KiB and function tokens. [Whole-file CSV](../../docs/matched-source.csv) includes every function, argument parsing, dispatch and output once. The function counts exclude that shared driver. Neither count includes libraries, build manifests, prompts or retries. The [token audit](tokens.py) uses tiktoken 0.14.0 with o200k_base, cl100k_base and p50k_base. Compare equivalent work with C as the ceiling, Go as a comparison and Python as optional parity. Generated code length depends on emitter formatting. These descriptive counts carry no independent acceptance status.

The [directory](catalog.py) starts with the named language and markup responses in the [2026 Stack Overflow table](https://survey.stackoverflow.co/2026/technology/data) and additional languages. It discovers measured entries from published studies. Listing a language gives it no score. The explorer keeps earlier clamp, six-language, proof, utility, external and mixed-algorithm results separate. New Blood CSVs in supported schemas are picked up during publication.

## Compiler and interpreter coverage

- **Metal** uses short procedures, a form the language gained after edition 7 in response to its source result, and a driver that writes its output once. Overflow, division by zero and a bad index still stop the program. The [edition notes](edition8.md#metal) say what changed and why. Editions 1 to 7 keep the port they measured.
- **ZeroLang** uses its archived 0.3.4 compiler, imports the generated source as a graph, then builds with the release-fast profile. The original clamp pilot used the tiny profile. The [newer machine-code format](https://github.com/vercel-labs/zerolang/tree/524114901c1ae7628edc167533516a704f263918) requires a separate comparison.
- **Blood (bawk)** runs the same AWK file as GNU Awk. Both rows report the source cost of that file. The released interpreter is written in Blood. These timings say nothing about compiling the kernels as native Blood. Blood utility measurements remain in the explorer.
- **Fire** runs in the system dialect, which its own compiler uses. Checked Fire cannot read process arguments. The system dialect skips the proof pass, so the results say nothing about Fire’s contracts. The [edition notes](edition4.md#which-fire-this-measures) describe the port.
- **Omega** runs the strict OM-2 profile. Signed overflow, division by zero and out-of-range indexes stop the program, and every loop keeps Omega’s default bound. Its `and` and `or` evaluate both sides, so the emitter splits conditions where C would skip a read or a division. The [edition notes](edition5.md#which-omega-this-measures) describe the port.
- **Koru** compiles through Zig 0.15.2 in ReleaseFast, the mode its own benchmarks use. Two one-line Zig procs read the process arguments, because `std/args` stops at 64. A koruc 0.1.7 label bug rules out equality tests inside `if` expressions, so those conditions use `if` arms. The [edition notes](edition5.md#which-koru-this-measures) describe the port and the build target.
- **Catalogue languages** follow the documented release mode of each toolchain. Their [edition notes](edition6.md) list every departure, shim and input channel, and name every catalogue entry that was not measured with its reason.
- **Rattle** runs its Rust dialect, the documented route for code without contracts. The build proves all 96 programs memory safe with no written proof, then compiles them at O3 through Rattle’s verified backend. Overflow, division by zero and a bad index stop the program. The compiler was bootstrapped from source, because the project publishes no binary. The [edition notes](edition7.md#rattle) describe the port and the rebuild.
- **Bend** has verified proof, clamp and source measurements. It lacks a verified implementation of the full matched driver and receives no overall rank.

## How sensitive is the ranking?

[Rank checks](https://metal-lang.org/leaderboard#stability) · [All ranks](../../docs/matched-sensitivity.csv) · [Calculation](robustness.py)

The official score stays fixed. Recalculate all scores once per session using that session's C baseline. Then use both sessions to recalculate with each category omitted in turn, splitting the weight equally between the remaining two. Finally, give all programs equal weight instead of all families equal weight. Apply the same rounding and ties in every comparison. These alternatives illustrate choices about priorities. They do not give confidence limits for a rank.

[Batch sizes](https://metal-lang.org/leaderboard#volume) · [Collector](volume.py) · [Independent calculation](volume.R)

The batch check uses the same retained builds and meter as the full run. Select one program per family by the lowest SHA-256 of `volume-v1/{family}/{task}` using UTF-8. Repeat that program's 40 fixtures four or 32 times, shuffling identically across implementations at each size. In each of two sessions run one warmup and two timed blocks per size. Pair the sizes for each entry. Reverse the order of the 45 entries and the order of sizes within each pair in the second timed block. During edition 2, the first collection hit a 20-second timeout on Bash partition during warmup. We discarded the entire attempt and started both sessions again with 180 seconds per invocation for everyone. The host log flagged the next run because the monitoring process shared the benchmark CPU. We rejected both sessions, started the monitor before pinning the runner and repeated the full schedule on separate cores. The importer rejects shared placement.

Across both sessions there are 4,320 warmups and 8,640 timed launches. Check every answer. For each size, average each program's two session medians, divide by the number of inputs and report the median microseconds per input across 24 programs. The savings can include initialization, parsing and runtime effects. Repeated inputs add no independent families. This descriptive check has no effect on the score or paired tests.

To add both checks to a retained Linux build, run these before importing it. The second path must exist and receives host diagnostics. Keep those local.

```sh
python3 -m evaluation.matched.correctness path/to/build
python3 -m evaluation.matched.volume path/to/build path/to/build
python3 -m evaluation.matched.report --import-run path/to/build/trial.json.gz
```

Only companions bound to the displayed run's digest appear on the site. Import validates their schedules or case lists and all expected output hashes. Local `--volume` and `--check` runs save standalone results.

## Statistical scope

The [Pareto frontier](https://metal-lang.org/leaderboard#pareto) uses the full edition. An entry is dominated when another has equal or lower cost on both selected axes and strictly lower cost on at least one. Missing values never win. Logarithmic axes affect placement only.

[Head to head](https://metal-lang.org/leaderboard#compare) is an exploratory reanalysis of the same raw trials. It compares all 990 unordered pairs, with a separate Holm family, simultaneous 95% intervals and both-session agreement. The pair estimate uses the median log ratio, transformed back to a multiplier. For 24 families this gives the geometric mean of the two middle ratios. Swapping the two programs always gives the reciprocal, including for the session estimates. This replaces separate arithmetic medians in each direction, which were asymmetric. The original planned tests against C retain the prespecified arithmetic median and their smaller comparison family. Ratios in the cost table divide the two absolute summaries. Neither these contrasts nor the frontier change the prespecified comparisons to C.

The [analysis](analysis.py) follows the [original design](design.md) with the [edition 7 field](edition7.md) and the [edition 8 changes](edition8.md). The study has 64,512 timed launches and 10,321,920 checked timed outputs. Only 24 families enter the sign tests. Two session medians are averaged per program. The descriptive cost is the median across family geometric means. For the primary comparison, form ratios to C within each task first, take their geometric mean per family, then use the median of those 24 ratios. The two summaries need not divide to the same number. The test counts families, even though each session contains thousands of launches.

- Blocks shuffle the execution order and reverse each measured order in the next block. See [NIST on randomized blocks](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm).
- Exact two-sided sign tests omit ties. Holm correction controls the family-wise error rate across the 83 elapsed comparisons under the test assumptions. The median intervals use binomial order statistics with Bonferroni correction. Report a direction only if the adjusted test, interval and both session estimates agree. See [R's adjustment methods](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html).
- With 24 independent families and no ties, 21 wins meet the strictest two-sided cutoff. Exact power is about 26% at an 80% chance of a family win and 79% at a 90% chance. The study can miss moderate effects. Filters, source, CPU and memory are descriptive. Repeated editions do not share one multiplicity correction.
- For planning, search independent family counts from 1 through 200 at the same strictest cutoff. At a true 80% chance of a family win and no ties, 45 families is the first design to exceed 80% power. It needs 34 signs in one direction and has 82.6% power. Exact power can fall as sample size rises because the critical sign count changes in steps. This calculation covers the sign test alone. It gives no power guarantee for the extra decision criteria. Future studies must fix the frame before collecting any timings.
- The team chose these short integer and ASCII tasks. Related algorithms and common startup costs can correlate families. One build per language on a shared machine leaves build and host variation unresolved. The intervals are conditional on the family model. They cannot certify selection without bias or predict arbitrary workloads. See [Kalibera and Jones on performance uncertainty](https://www.cs.kent.ac.uk/pubs/2012/3233/content.pdf).

## Independent arithmetic check

The optional R replay rebuilds the index, all three category scores, ranks and omission ranges from the raw trials and audited token counts. It reconstructs the paired elapsed comparisons using base R, including binom.test and p.adjust. It also verifies session ranks, alternative weightings, batch-size estimates when available and all startup medians independently and verifies the overall CSV against the raw measurements, including all 84 ranks, 83 decisions, sign counts and 747 numerical estimates. It also checks all 3,486 exploratory pairs, including medians for both orientations. This is a second calculation on the same evidence. The [independent contract](../README.md) still governs acceptance.

```sh
python3 -m evaluation.matched.replay
.venv/bin/python -m evaluation.matched.tokens --check
python3 -m unittest evaluation.matched.test_report
```
