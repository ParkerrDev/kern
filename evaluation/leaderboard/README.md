# Language Index five-job archive

The [matched study](../matched/README.md) supplies the current comparison on both sites. This directory retains the earlier scores and builds the explorer.

[Open the leaderboard](https://metal-lang.org/leaderboard) · [First run](results.json) · [Repeat](repeat.json) · [Scoring code](../../docs/index-math.js) · [Experiment](run.py) · [Compiler architecture notes](architecture.md)

For averages across distinct programs, use the [48-program study](../field). It measures build time, startup, one-input run time, batch time and source length across six languages. Its results stand separately from this index.

The Metal project maintains this index and supplies one entry. The index measures these programs on five short, single-CPU command-line jobs. The raw reports use the compiler’s internal name, Kern.

**December 16, 2026.** With balanced weights, Metal, Pomarlang, C and Kova took the first four places in both 14-language runs. Zed placed ninth both times. Each run has its own baselines. A ratio of index scores does not measure speedup.

| Program | Index | Repeat | Run time | Startup | Peak RSS | Source tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Metal](candidate.kn) | 90.6 | 90.6 | 0.312 ms | 0.154 ms | 768 KiB | 512 |
| [Pomarlang](program.pmr) | 22.4 | 22.6 | 2.081 ms | 0.331 ms | 2,384 KiB | 682 |
| [C](program.c) | 19.7 | 19.6 | 3.004 ms | 0.299 ms | 2,776 KiB | 368 |
| [Kova](program.kova) | 17.7 | 17.7 | 3.346 ms | 0.318 ms | 2,108 KiB | 641 |
| [Zed](program.zed) | 8.4 | 8.2 | 8.822 ms | 0.333 ms | 6,000 KiB | 775 |

The table shows selected entries. The time, memory and token columns show the first run. Run time is the geometric mean of the four job medians below, each including launch.

Pomarlang, Kova and Zed use the same sieve that skips multiples of two and three and the same 32 KiB stream blocks as optimized Metal. Their source calls the language's standard operations. Metal uses its byte-difference primitive, and the compiler can recognize and specialize the recurrence and GCD loops. These results describe these implementations on short, structured jobs. See the [C controls](#give-c-the-same-optimizations) for alternative algorithms.

The [compact Metal driver](compact.kn) uses 325 source tokens against C’s 368 and Go’s 347 on o200k_base. It uses a larger buffer. See [the separate source comparison](../../docs/tokens.md#five-jobs-in-one-program) for all three tokenizers and the formatting check. The index still uses the timed driver.

The [seven-voter quorum study](../quorum) calls the Kova Raft library and compares it with three direct implementations. Pomarlang led that study. It and the [22-program word race](../distance#full-field) are outside the index score.

Both 14-language runs recorded CPU pressure and an increase in the throttle count. The first also recorded I/O pressure. Monitoring had partial process and GPU coverage, with no wall power meter or independent replication. No acceptance test ran.

### Earlier runs

The earlier December 16 field had 13 entries, before we added Zed. The optimized Metal program scored [90.6](thirteen/results.json) and [90.6](thirteen/repeat.json). The [original Metal source](program.kn) scored [59.9](standard/results.json) and [60.5](standard/repeat.json). Every other program stayed fixed across these two editions. All four runs recorded CPU pressure, rising throttle counts and GPU throttling.

The film shows the [December 15 optimized run](https://metal-lang.org/leaderboard?run=dec15). The [optimized](2026-12-15/results.json) and [original](2026-12-15/standard/results.json) December 15 editions include 11 languages. The [December 13 archive](2026-12-13/results.json) and its [repeat](2026-12-13/repeat.json) predate host monitoring. Select a date on the leaderboard to inspect the original trials and repeats.

## What counts

| Measured cost | Procedure |
| --- | --- |
| Recurrence | Multiply by 48,271 modulo 2,147,483,647 three million times |
| Euclid | Sum 150,000 greatest common divisors |
| Prime sieve | Count primes through 1,000,000 plus the seed |
| Byte stream | Read 1 MiB and sum absolute differences from the preceding byte, starting with the seed |
| Startup | Parse arguments, print the seed and exit |
| Memory | Largest of the five median process peak RSS readings, in KiB |
| Source tokens | Entire program under `o200k_base`, including error handling, excluding libraries and build files |

Each cost has weight one by default. Divide the lowest cost in each column by each entry's cost. The score is 100 times the weighted geometric mean of these ratios. An ideal entry scores 100. Each of four run times gets a vote. Their displayed geometric mean and CPU times get no additional vote. A search never changes the field. The first five costs all include launch, so these weights favor fast startup.

There are 14 complete entries. C and C++ use the same source compiled in different modes. The [Rust program](../../bench/rust/src/bin/leaderboard.rs) uses checked operations. The Metal program uses the optimized task backend. Source style, data layout, library choices and default VM behavior can affect the order.

## Audit the published data

Run from the repository root. These checks need only Python 3.10+ and Node.js 18+.

```sh
python3 evaluation/leaderboard/publish.py --check
node tests/leaderboard.cjs
```

[The publisher](publish.py) verifies the program and timer hashes, checks the expected blocks and rebuilds the catalog in memory. To refresh the site after reviewing new data, run the same command without `--check`. The static page also opens directly from [docs/leaderboard.html](../../docs/leaderboard.html).

[The record](results.json) includes the host, versions, compiler switches, input digests, expected outputs, binary hashes and all 1,190 observations in execution order. The first 140 observations are warmups. Retained blocks 0 through 14 contain one fresh process for every combination of program and task. Task IDs follow `tasks`. The seed is `block % 9 + 1` using Python's remainder operation.

### Repeat the experiment

Use x86-64 Linux with Python 3.11+, GNU Make and binutils, GCC, G++, Go, a JDK, Node.js, Lua, Python, Ruby, Rust with Cargo, Swift, Clang, [Pomarlang 0.1.0](https://github.com/bbodi/pomarlang/releases/tag/v0.1.0), [Kova 0.1.0](https://github.com/kovalang-org/kova/releases/tag/v0.1.0) and uv. The commands in [run.py](run.py) list the exact executables. Select an available logical CPU in place of 10 if necessary.

The release archives for Linux x86-64 had these SHA-256 digests. Put the extracted compiler directories on `PATH` and keep their runtime files alongside them. Pomar uses Clang 23.1.5 for its release build. Kova reports commit `4a37c1496865`.

```text
96cd995aacfdd1e53de5069f284fba05a75d5c14d2ae2598486f530dab203a99  pomar-0.1.0-linux-x64.tar.gz
928e51ceffde6ccf3f7a0015b07b2a4116a025ce17b0aef202ecbd9fcaf01205  kova-linux-x86_64.tar.gz
```

The 14-language field also needs Zed. We built the Rust bootstrap compiler with Rust 1.99.0 and used the default Cranelift backend. The flags follow the [Zed benchmark manifest](https://github.com/ZedPL/zed-benchmarks/blob/cdbe3412e617ba146d9e516edf03a0289a4cd065/manifest.json). Keep the sources available to the compiler. Run these commands from the Metal checkout with Rust 1.99.0 installed.

```sh
zed=$(mktemp -d)
git clone https://github.com/ZedPL/zedc.git "$zed/zedc"
git clone https://github.com/ZedPL/libzed.git "$zed/libzed"
git -C "$zed/zedc" checkout --detach 422ef46805446bece9b76e9cb7b4e18400b52357
git -C "$zed/libzed" checkout --detach 3a20507dfeea1633b44c6b2b5fdb009c6e1df8b1
export ZED_LIBZED_DIR="$zed/libzed" RUSTUP_TOOLCHAIN=1.99.0
(cd "$zed/zedc" && CARGO_TARGET_DIR="$zed/target" cargo build --release --locked -p zedc -j 2)
export PATH="$zed/target/release:$PATH"
```

From the repository root, build [the measured compiler](https://github.com/ParkerrDev/metal-lang/tree/2e0ef238f6e917f1f2b92259716647fc9d82693b) in an empty directory and add the benchmark drivers from this checkout. Run the optimized program twice. Omit `--with-zed` for the 13-language field. Also omit `--candidate` for the original source. Use fresh output names.

```sh
work=$(mktemp -d)
rev=2e0ef238f6e917f1f2b92259716647fc9d82693b
git archive "$rev" | tar -x -C "$work"
git archive HEAD evaluation/leaderboard | tar -x -C "$work"
cd "$work"
make kern
sha256sum kern
for run in sample repeat; do
  nice -n 15 uv run --no-project --with tiktoken==0.14.0 python evaluation/leaderboard/run.py --cpu 10 --keep-artifacts --candidate --with-zed "build/$run.json"
done
```

Outside a Git checkout the runner records the compiler digest as its version. Compare `kern_sha256` before comparing builds. Debug paths can affect binary hashes. The first run may download Cargo dependencies and tokenizer data. Report new samples separately with the host, flags and any changes. Never merge blocks across sessions.

The [host observer](../observe/README.md) records local conditions around each job. Keep the private `.host.json` files and compressed process traces local. The published reports include their summary and the host report digest.

### Keep the measured files

Add `--keep-artifacts` to retain the actual files for inspection. For
`build/repeat.json` the runner creates `build/repeat.json.artifacts/`.
Each filename is a SHA-256 digest. Look up `entries[name].artifact_sha256`
in the report to find the native executable, Java class or script.
`kern_sha256` identifies the compiler and `meter_sha256` identifies the
timer executable. Keep this directory local alongside the report.

The runner checks every artifact again after the final timed block, even
when retention is off. With retention on, it writes one private copy per
distinct digest and refuses to reuse an existing directory. A fresh build
can contain different metadata even for identical instructions. Compare
the retained files directly when investigating that difference. Shared
libraries and interpreters are outside this archive.

### Run a longer test of the optimized program

Run a separate development comparison with the same field, flags, shuffle, inputs, timer and output oracle. Keep the historical files unchanged.

```sh
nice -n 15 uv run --no-project --with tiktoken==0.14.0 python evaluation/leaderboard/run.py --candidate --cpu 10 --rounds 63 build/candidate.json
python3 -m evaluation.observe compare build/candidate.json --peer all > build/candidate-pairs.json
python3 -m evaluation.observe report build/candidate.json.host.json
```

The [candidate](candidate.kn) starts Euclid with the larger operand and
performs all three million recurrence steps. For the sieve, count 2 and 3
separately, then keep only positive integers one away from a multiple of
six. Slot zero represents 1 and is excluded from the count. Every other
candidate `q` uses slot `floor(q/3)`. Each prime marks two progressions
of multiples, starting with its square and its product with the next
candidate. Adding six to the multiplier advances either slot by twice
the prime. This requires 333,337 slots at the maximum public limit.

The stream reads 32 KiB at a time, looping on short reads. Slot zero
holds the seed for the first block and the final byte of the previous
block thereafter. Each [sadbytes](../../native/task/abi.md#absolute-byte-differences)
call includes exactly one difference across the block boundary. The
[same buffer](candidate.kn) serves both jobs in separate processes.

These changes combine a different program with compiler improvements. To isolate the compiler, run the same command without `--candidate` on each revision with a fresh output name. The comparison covers the supplied implementations. Inspect `entries.Kern.source` and the compiler digest in each record.

### Give C the same optimizations

Add `--controls` to include [tuned C](matched.c) compiled separately by GCC and Clang at `-O3`. Both builds use the same reduction identity with a branch hint, the original Euclid operand order with 32-bit unsigned division, the same sieve skipping multiples of two and three and the same 32 KiB blocks with SSE2 absolute byte differences. The public inputs fit these widths. Kern keeps its dynamic guards. The C code uses libc for the command line and I/O. Both programs still pay for process creation, parsing and output.

Add `--binary-gcd` with `--controls` to retain the division builds and include 32-bit and 64-bit binary GCD under both compilers. Each binary implementation strips powers of two and counts trailing zeros on the unsigned difference while selecting its magnitude. With `--opt`, x86-64 Kern recognizes the complete three-register loop `while b!=0 { t=a%b; a=b; b=t; }`. It keeps signed checks for nonpositive inputs. For positive inputs it uses binary GCD, first reducing the larger operand once by division when it is at least 64 times the smaller. All entries compute the same 150,000 GCDs. They need not execute the same sequence of divisions.

```sh
nice -n 15 uv run --no-project --with tiktoken==0.14.0 python evaluation/leaderboard/run.py --candidate --controls --binary-gcd --cpu 2 --rounds 63 build/expanded.json
python3 -m evaluation.observe compare build/expanded.json --peer all > build/expanded-pairs.json
```

The command above measures 19 implementations of 13 languages. Omitting `--binary-gcd` leaves 15 implementations. It changes the shuffle, so compare programs within the same run. Keep all controls in the comparison family, including slower builds. The publisher rejects the expanded field. The controls test whether matching the algorithms narrows a gap. They do not establish an upper limit on C performance.

### Compare strided recurrence on AVX2

On an AVX2 host, add `--strided` to the command above to include two
additional C builds. Both use `-O3 -mavx2 -DSTRIDED -DBINARY_GCD=32`.
The processor flag applies to the whole program. Kern's x86-64 binary
checks CPU and operating system support at run time. The ordinary C
builds, scalar recurrence and both widths of binary GCD remain in the field.

The [C controls](matched.c) and [Kern vector path](../../docs/tasks.md#interleaved-modular-multiplication)
evaluate all three million positions in 32 interleaved sequences. Each
checks the last 31 adjacent transitions. Kern can leave up to 63 scalar
iterations. C knows the stride for this workload fits the folded range
and can use complete blocks through the end.

The local comparison of 21 implementations covers 300 paired costs across
the 20 peers, five tasks and three metrics. It uses 30,000 resamples so the
two-sided Bonferroni tails have more than one draw each. The extreme
percentiles are still imprecise. Fields up to 250 costs keep 10,000 draws.
These local measurements are excluded from the published standings.

### Compare periodic GCD on x86-64

Include `--periodic` with `--controls --binary-gcd --strided` on an AVX2
host to compare 25 implementations of 13 languages. This adds four
[GCC and Clang builds](matched.c). Both compilers use `-O3 -DGCD_RANGE=8`
for SSE2 and `-O3 -DSTRIDED -mavx2 -DGCD_RANGE=16` for AVX2. The latter
options affect the whole executable, including recurrence. All earlier
entries stay in the field. This gives 360 local paired comparisons with
30,000 resamples. Very few draws determine the extremes of each interval.

All entries evaluate the GCD for each of the 150,000 inputs. The periodic
controls and the [Kern optimization](../../docs/tasks.md#sums-of-greatest-common-divisors)
factor 360360 into 117, 88 and 35. The small tables contain the GCD with
each factor for all residues. A running position per table advances by
one vector width. The controls use the known trip count and seed range.
Kern checks the range and CPU at run time and leaves a scalar tail.

For the same 512-block reduction used by Kern, add `--batched` to the
periodic comparison. This keeps all 25 entries and adds GCC and Clang
with `-O3 -DSTRIDED -mavx2 -DGCD_RANGE=16 -DGCD_BATCH`. These controls add
pairs in 32-bit lanes for up to 512 blocks before widening. Each still
processes every term. The expanded field has 390 paired comparisons.
It remains a local development experiment.

## Why a result can mislead

- **Correctness.** The runner checks exit status and exact output against a separate Python calculation, including modular exponentiation and bulk prime marking. A failed job aborts the run. A passing sample says nothing about inputs beyond these fixtures. The [SPEC run rules](https://www.spec.org/cpu2017/Docs/runrules.html) and [Are We Fast Yet?](https://github.com/smarr/are-we-fast-yet) illustrate why validation and equivalent work matter.
- **Timing boundaries.** [The timer](../distance/measure.c) starts before fork and ends after wait. It also records user plus system CPU and the kernel's approximate peak RSS. Files are cached. Every VM restarts. This does not measure [steady-state JIT performance](https://arxiv.org/abs/1602.00602), server [tail latency](https://research.google/pubs/the-tail-at-scale/) or energy per job.
- **Noise.** One seeded shuffle per block changes the execution order. The CPU is shared with other jobs. Affinity and medians cannot remove all effects of contention, clock changes or [binary layout](https://web.eecs.umich.edu/~weimerw/2022-481F/readings/producing-wrong-data.pdf). Each run covers one build per entry on one host. [Kalibera and Jones](https://kar.kent.ac.uk/33611/) discuss variation across levels.
- **Uncertainty.** Each paired interval resamples the same block indices for both programs 3,000 times and takes percentiles of their median time ratio. Rank ranges use 1,000 resamples of whole blocks across all tasks and programs, keeping source lengths fixed. These are descriptive, conditional ranges. They offer no simultaneous guarantee across all comparisons. Vary the weights to test sensitivity to the [choice of ratios and aggregation](https://cgi.cse.unsw.edu.au/~cs9242/19/papers/Fleming_Wallace_86.pdf).
- **Coverage.** The explorer keeps partial studies, compilation, CLI, proof and tokenizer results separate. A missing observation has no numeric value. [plb2.csv](plb2.csv) transcribes the elapsed seconds in [attractivechaos/plb2 at 1181b3b](https://github.com/attractivechaos/plb2/blob/1181b3b83fea52ee85a66548845f8bf92e33fb67/README.md#table) under CC0. Those Apple M1 timings never affect Linux rankings. Short source files alone say little about agent retries or correct solutions per dollar.

For a correction, include a minimal program, exact flags and versions, complete observations including failures and a reproducible input. Keep private project data out of public reports.
