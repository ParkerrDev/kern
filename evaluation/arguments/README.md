# Unaligned argument scanning on 48 programs

See the [source comparison](forms.md) for separate timings with the shorter CLI forms.

The new x86-64 adapter reads 16 bytes at the current address when the
whole block fits the buffer capacity and the current readable 4 KiB
page. It checks one byte at a time near the end of the page or the
capacity. This removes the initial walk to a 16-byte boundary. The
original copy starts only after finding the first zero within capacity.
All 48 executables shrank by four bytes.

At 4,096 inputs, paired elapsed time fell on 47 and 43 of 48 tasks.
The geometric mean of per-task ratios fell by 2.4% and 2.3%. The
arithmetic mean was slightly worse in session two. A few expensive
tasks can outweigh many small gains. Both sessions recorded CPU
pressure and throttling. Session one also recorded I/O pressure.

## Comparison with the previous compiler

Each row shows both sessions. A win means the median within-block
ratio was below one. The intervals resample eight whole task families.

| Phase | Wins out of 48 | Ratio and 95% interval, session one | Session two |
| --- | ---: | ---: | ---: |
| Build | 33 / 33 | 0.980 (0.960 to 1.006) | 0.973 (0.956 to 0.989) |
| Empty launch | 20 / 25 | 1.003 (0.998 to 1.008) | 1.003 (0.998 to 1.008) |
| Single | 26 / 21 | 1.000 (0.997 to 1.002) | 1.002 (0.998 to 1.006) |
| 256 inputs | 32 / 36 | 0.994 (0.989 to 0.998) | 0.987 (0.983 to 0.991) |
| 4,096 inputs | 47 / 43 | 0.976 (0.971 to 0.981) | 0.977 (0.971 to 0.983) |

The scanner executes only when a program asks for an argument. The
empty launch and build results give context. Compiler paths differed
in length, so small build differences are especially hard to attribute.

## Arithmetic means of task medians

| Phase | Prior Metal | Metal | GCC | Go |
| --- | ---: | ---: | ---: | ---: |
| Warm build (ms) | 0.243 / 0.239 | 0.239 / 0.233 | 27.57 / 27.45 | 86.28 / 85.93 |
| Empty launch (µs) | 142.0 / 141.0 | 142.1 / 141.1 | 278.3 / 275.3 | 531.2 / 532.9 |
| Single (µs) | 141.8 / 143.1 | 142.0 / 142.9 | 274.0 / 276.0 | 516.3 / 528.6 |
| 256 inputs (µs each) | 1.198 / 1.208 | 1.195 / 1.193 | 1.610 / 1.597 | 2.631 / 2.640 |
| 4,096 inputs (µs each) | 0.6423 / 0.6498 | 0.6365 / 0.6501 | 0.5619 / 0.5753 | 0.6828 / 0.6974 |

Metal beat GCC and Go on all 48 paired build, empty and single medians
in each session. At 256 inputs it beat GCC on 44 and Go on 48. The
four GCC losses were Fibonacci, common substring, increasing subsequence
and edit distance. At 4,096 inputs Metal beat GCC on 27 and Go on 42.
GCC still had a lower arithmetic mean across all tasks at this size.

The programs are unchanged from the [field study](../field/README.md).
The full-source o200k_base averages remain 186.33 tokens for Metal,
166.48 for C and 137.23 for Go. Metal exceeds C on all 48. These are
source counts, independent of the effort to produce correct solutions.

## Scope and replay

The prior compiler is cd7c1dd5. The measured candidate includes the
scanner change on that revision. Integrating the scanner on 9bed2111
reproduced all 48 measured Metal executables byte for byte. The reports
pin compiler and program hashes. The field study uses a different compiler, scheduling and host
window. Its frozen timings stay separate. These results are exploratory.

Each session has 12,288 retained measurements and 960 warmups.
All four entries run once per block, with each position and ordered
neighbour balanced every four blocks. A single pinned worker runs
four fresh-output warm-cache builds, 12 empty launches, 24 single
inputs and 12 blocks at each batch size per program. Every executable
must pass all 40 individual fixtures before timing its launches. Every
rebuild must match the initial hash and answer the combined fixtures.
The runner checks all timed replies. The negative block is excluded.
Go uses one worker, a warm cache and trimmed paths.

For each comparison, take the log of the task's median paired ratio
and average over all tasks, then exponentiate. The percentile intervals
use 10,000 resamples of eight families with replacement. For the
two-sided sign-flip test, flip each whole family's average log ratio,
enumerating all 256 sign patterns. Holm correction covers 15 comparisons
per session. None reached 0.05 after adjustment. With eight families
the smallest possible first adjusted value is 0.117. Repeated launches
are not independent programs. No acceptance run was performed.

Build the previous compiler separately and set PRIOR to its absolute
path. Use GCC 16.2, Go 1.26.11 and an available x86-64 Linux P-core.
Run from the repository root and keep raw process and host traces private.

```sh
make metal metal-cross build/kern-stream build/kern-frame
PYTHONPATH=. python3 tests/arg_scan.py
python3 -m unittest evaluation.arguments.test_reports
python3 -m evaluation.arguments.summary
python3 -m evaluation.arguments.summary --tasks
nice -n 15 python3 -m evaluation.arguments.run --cpu 10 --prior "$PRIOR" --session 1 build/scan1.json.gz
nice -n 15 python3 -m evaluation.arguments.run --cpu 10 --prior "$PRIOR" --session 2 build/scan2.json.gz
```
