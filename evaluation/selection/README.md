# Selection over fixed-width records

On this Linux x86-64 host, four rows at a time reduced full-stream elapsed
time on all 12 programs in both sessions. These programs deliberately
exercise one compiler path. They share scaffolding and operations. They
cannot estimate performance across application families.

| Metal / comparator | Session one | Session two |
| --- | ---: | ---: |
| Previous Metal | 0.627 (0.608 to 0.647) | 0.647 (0.622 to 0.669) |
| Clang C | 0.684 (0.664 to 0.705) | 0.685 (0.656 to 0.714) |
| Go | 0.427 (0.405 to 0.448) | 0.431 (0.408 to 0.453) |

Each entry is a geometric mean of 12 ratios of per-program median wall
times. Parentheses give descriptive 95% percentile intervals from 10,000
resamples of whole programs. Shared code and host effects limit their
interpretation. Both sessions recorded CPU pressure, throttling and I/O
pressure. Acceptance was not run.

| Mean of program medians, first / second session (ms) | Previous Metal | Metal | Clang C | Go |
| --- | ---: | ---: | ---: | ---: |
| Warm build | 0.267 / 0.260 | 0.269 / 0.253 | 38.44 / 36.31 | 89.59 / 83.90 |
| Empty launch | 0.162 / 0.144 | 0.162 / 0.143 | 0.310 / 0.275 | 0.612 / 0.557 |
| Full stream | 0.702 / 0.715 | 0.440 / 0.461 | 0.642 / 0.676 | 1.014 / 1.056 |

The compiler change shows no consistent build or startup benefit. Mean
executable size grew from 1,453 to 1,769 bytes. C was stripped, Go used
its default symbols. Metal source was identical across compilers. Complete
sources averaged 213.50 Metal, 357.08 C and 259.92 Go tokens using
o200k_base. Metal was below C on all 12 generated pairs. This comparison
depends on the specific helpers, endian conversions, formatting and I/O
loops. Shorter equivalent formulations may exist. Source length says
nothing about the tokens spent reaching a working solution.

## Protocol

Each task reads complete blocks of 8,192 little-endian records until EOF.
Each record holds two to eight unsigned words. Each reply contains one
word per record. A short final block fails after all previous replies.
The oracle checks every output byte, including unsigned extremes and all
Boolean inputs in the first records. Only regular input and output files
were timed. Interrupted syscalls and failed writes were outside the study.

Each session uses one pinned CPU, four fresh-output warm-cache builds,
12 empty launches and 12 full launches per entry. The second reverses
program and block order and uses a new seed. A balanced four-entry order
rotates positions and neighbours. Build times include compiler startup,
linking and any tool cache hits, including the Go build cache. Empty
launch measures fork through exit on EOF. Full runs include launch, I/O
and 131,072 records. A separate perf run counts user instructions. The
timer also records process CPU and peak RSS as reported by wait4. See
run.py for flags and the two JSON files for hashes, versions and raw rows.

## Safety and scope

The optimized x86-64 task compiler checks the complete emitted loop and
callee before changing the loop entry. It requires contiguous loads,
in-range disjoint spans, a unit increment and a pure expression composed
of word selections. It rejects unknown instructions or uninitialized
locals. Nonzero starts and CPUs without SSE4.1 take the scalar path.
One to four final scalar iterations restore the exact loop temporaries.
SelectionRows.lean proves the abstract unsigned lane model, offsets and
iteration bounds. The decoder, machine instructions and dispatch still
rely on implementation review and differential tests.

For the separate seven-voter protocol in ../quorum, user instructions
fell from 9.70 million to 2.25 million, versus 4.16 million for Pomarlang.
The Metal executable grew from 1,763 to 2,609 bytes. Median paired elapsed
ratios were 0.683 and 0.687 against the prior compiler and 0.623 and 0.613
against Pomarlang. Both sessions recorded CPU pressure and throttling.

## Reproduction

Build the prior compiler from 9d585813 in a separate directory. Set PRIOR
to its absolute path. Use Python with tiktoken 0.14.0, clang-format 23,
Clang 23, GCC 16, Go 1.26.11, perf with user counters and Pomarlang as
in ../quorum. Run from the repository root on an available P-core.
Keep the host and process observations private.

```sh
make metal
lean -j1 -DwarningAsError=true proofs/SelectionRows.lean
python3 -m unittest evaluation.selection.test_rows evaluation.selection.test_records evaluation.quorum.test_quorum
python3 -m evaluation.selection.summary
nice -n 15 python3 -m evaluation.selection.run --cpu 10 --prior "$PRIOR" build/selection.json
nice -n 15 python3 -m evaluation.selection.run --cpu 10 --prior "$PRIOR" --reverse build/selection-repeat.json
nice -n 15 python3 -m evaluation.quorum.paired --cpu 10 --prior "$PRIOR" --operands --baseline fields build/rows.json
nice -n 15 python3 -m evaluation.quorum.paired --cpu 10 --prior "$PRIOR" --operands --baseline fields --reverse build/rows-repeat.json
nice -n 15 python3 -m evaluation.quorum.instructions --cpu 10 --prior "$PRIOR" --rows build/row-counts.json
```
