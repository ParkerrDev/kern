# Fresh inputs for 48 command-line programs

[Design](design.md) · [Program costs](programs.csv) · [Task comparisons](pairs.csv) · [Mean and median costs](costs.csv) · [Family analysis](summary.csv) · [Direct register comparisons](direct.md) · [Checked arithmetic updates](updates.md) · [Checked byte accumulation](accumulate.md) · [CSV field counting](csv/README.md) · [Conditional updates](flags.md)

## Results

On this host Metal had lower paired costs on all 48 tasks against each
peer in both sessions for builds, empty launches, one input and 256
inputs. All 48 Metal executables were smaller than each peer's.
At 4,096 inputs GCC was faster on seven tasks and Pomarlang on three.

Arithmetic means across tasks follow. Build uses milliseconds. Empty
and one input use microseconds per launch. Both batch columns use
microseconds per input. Bytes and o200k_base tokens cover the executable
and complete source file respectively.

| Language | Build | Empty | One | 256 | 4,096 | Bytes | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Metal | 0.236 | 145.6 | 144.8 | 0.999 | 0.442 | 1,764 | 152.8 |
| C | 27.172 | 282.4 | 279.3 | 1.631 | 0.579 | 16,030 | 161.9 |
| Go | 87.835 | 551.3 | 540.2 | 2.716 | 0.670 | 2,393,787 | 131.8 |
| Kova | 11.041 | 281.2 | 277.9 | 2.065 | 0.987 | 179,704 | 201.3 |
| Pomarlang | 361.592 | 320.4 | 317.6 | 1.952 | 0.738 | 18,064 | 161.5 |
| Zed | 45.733 | 339.0 | 335.1 | 5.597 | 4.303 | 255,340 | 223.3 |

Metal used fewer o200k_base tokens on every task than both the matched C
source and the [original C source](../../docs/program-costs.csv). The
smallest margins were two and three tokens respectively. The matched C
comparison also held for cl100k_base and p50k_base. Go was shorter on
all 48 matched tasks with o200k_base and cl100k_base. With p50k_base,
Metal was shorter on 38, longer on nine and tied on one. Against
Pomarlang the primary count gave 31 shorter, 14 longer and three ties.

### Where 4,096 inputs changed the ordering

The ratio is Metal time divided by peer time, aggregated geometrically.
The interval is a descriptive 95% family bootstrap. The last column
restricts the count to the 32 tasks without a change of algorithm.

| Peer | Metal faster | Peer faster | Reversed | Ratio | Interval | Metal faster out of 32 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| C | 38 | 7 | 3 | 0.905 | 0.855 to 0.956 | 28 |
| Go | 48 | 0 | 0 | 0.664 | 0.622 to 0.710 | 32 |
| Kova | 48 | 0 | 0 | 0.573 | 0.462 to 0.701 | 32 |
| Pomarlang | 45 | 3 | 0 | 0.702 | 0.592 to 0.816 | 30 |
| Zed | 48 | 0 | 0 | 0.233 | 0.155 to 0.333 | 32 |

GCC led on edit distance (1.559), palindromes (1.391), smoothing
(1.147), Collatz (1.116), variation (1.094), balanced intervals (1.089)
and CSV fields (1.023). Zeros, equilibrium and bigrams reversed between
sessions. Pomarlang led on decode (1.064), palindromes (1.048) and
Josephus (1.039). The Go result for edit distance was close, with ratios
of 0.992 and 0.976. Inputs, sources and host conditions differ from the
original field. These results cannot isolate a compiler speedup.

Both sessions ran on Linux x86-64, Core i9-14900HX, logical CPU 10,
nice 15. Both recorded CPU, memory and I/O pressure and rising CPU
throttle counters. No host acceptance test ran. Every build of a given
program within a session had the same digest. Across sessions only
Pomarlang changed digests, on all 48 tasks. The answers still matched.
The [Metal replay](check.py) checks all measured native image hashes,
map emission and 16,320 outputs across two modes and two targets,
including emulated Arm64. Arm64 timings remain open.

## What changed

The [original field](../field) stays frozen. This follow-up keeps its
48 tasks, eight families, six languages and independent Python answers.
Each task gets 40 new inputs. None occurs in that task's original list.
The [generator](cases.py) uses new seeds, lengths and alphabets. For
example, strings can draw from two, four or eight letters. The tasks
and programming styles were already familiar during optimization.
These are fresh cases on known problems, without independent scoring.

Metal uses the checked optimized backend at 48ec0354. Its compact entry
points nest the argument read, use checked compound assignment and print
the total with one integer line operation. The ordinary numeric entries
use a zero-initialized task total. Each command starts a new process.
The same argument capacity, parsing and one-line answer are required.
The palindrome version uses the shorter line operation as well.

For 16 tasks we selected matched algorithms for Metal, C and Go from
earlier source experiments before measuring new inputs. The other 32
use the compact Metal field program and original C and Go sources.

| Tasks | Matched source choice |
| --- | --- |
| Longest equal, increasing and alternating runs | [Carry the previous value](../streaks) |
| Five-digit window and smoothing | [Keep a single ASCII offset or previous pair sum](../digits) |
| Luhn and Collatz | [Pair digits or count two steps on the odd path in a helper](../digits) |
| Balanced intervals and coins | [Prefix histogram and closed form](../arithmetic) |
| Palindromes | [Step through centers](../centers) |
| Common substring, period and border | [Slice search with single-byte filters for period and border](../slices) |
| Bigrams | [Last argument position per byte pair](../slices#one-pass-over-adjacent-byte-pairs) |
| Increasing subsequence | [Ten-bit set of attainable tails](../tails) |
| Edit distance | [Store distances relative to the column](../diagonal) |

Kova, Pomarlang and Zed retain their field programs on all 48 tasks.
Their comparisons on those 16 include algorithm differences. The
selection favors documented variants with prior evidence and a C source
budget. It cannot establish the fastest possible implementation in any
language. In particular, the four-byte period and border filters cost
more Metal tokens than the original C loops. The stamp algorithm reserves
512 KiB of extra working storage. Executable bytes exclude dynamic
dependencies and need not reflect resident memory.

## Reading the evidence

Each session uses a fresh build directory per task and a fresh output
directory per build. Every build runs once on the 40 inputs together.
The last build additionally runs on each input separately. Every timed
reply is checked. The meter captures wall and CPU time, peak RSS, page
faults and involuntary context switches. File hashes and sizes replace
the numeric reply on build rows. Block −1 is excluded warmup. The two
archives retain all 40,896 rows including 2,880 warmups. Detailed process
observations stay private.

Build costs use milliseconds with installed caches warm. Startup includes
an empty invocation that prints zero. Single, startup and batch costs use
microseconds, with the batches divided by 256 or 4,096. These include
launch, input processing and output. No subtraction estimates solver
time. Source costs count the full passing file with tiktoken 0.14.0.
They exclude libraries, prompts, generation, tests, proof text and repairs.
Total tokens spent to complete a task remain a separate question.

Each task contributes equally. The time ratio in each session is the
median of Metal divided by the peer within each block. The combined
ratio is the geometric mean of those two ratios. A win or loss requires
the same strict ordering in both sessions. A tie in either is listed
as a tie, and opposite strict orderings as a reversal. File comparisons
use the last build in each session. The [analysis](report.py) also
reports arithmetic means of the two task medians. A few expensive
programs can move these means differently from the paired ratios.

The intervals resample eight whole families with replacement 10,000
times. They are descriptive, pointwise intervals conditional on the
sample. The sensitivity test flips whole family log ratios over all
256 sign patterns. The smallest attainable two-sided p-value is
0.0078125. With 30 Holm-adjusted tests the smallest possible adjusted
value is 0.234375. No corrected test can establish a 0.05 result here.

## Reproduction

Use Linux x86-64, the [field toolchains](../field#host-and-replay), the
three Python tokenizers in the project environment, and qemu-aarch64-static
for the Arm64 replay. The archived commands and compiler versions are
in [session one](run1.json.gz) and [session two](run2.json.gz).
The [runner](run.py) uses the field release switches and adds trimmed
paths to Go. It fixes Go and Rayon worker counts to one.

From the repository root these checks need no new timings. The export
command writes complete standalone programs and answer lists into a new
directory, verifying every hash against both archives.

```sh
.venv/bin/python -m evaluation.renewal.report
.venv/bin/python -m unittest evaluation.renewal.test_renewal
.venv/bin/python -m evaluation.renewal.export build/renewal-sources
```

For executable replay, use the measured compiler, cross compiler and
formatter built at 48ec0354 with the study files. For fresh measurement
choose an available core and new paths. Keep observation traces private.

```sh
make kern metal metal-cross build/metalfmt
.venv/bin/python -m evaluation.renewal.check --images
for session in 1 2; do
  nice -n 15 .venv/bin/python -m evaluation.renewal.run --cpu 10 --session "$session" "build/renewal$session.json.gz"
done
```

To regenerate the four CSV files, use a disposable export with the two
archives in this directory and run the report module with `--write`.
A different compiler requires its own measurement and digest.
