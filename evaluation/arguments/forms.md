# Shorter source forms across 48 programs

The shorter Metal programs had lower paired build, empty launch and
single-input times than GCC and Go on all 48 tasks in both sessions.
At 256 inputs the same three tasks lost to GCC in both sessions.
They were common substring, longest increasing subsequence and edit
distance. All 48 beat Go at that size.

At 4,096 inputs Metal beat GCC twice on 28 tasks and lost twice on
17. Three changed order. Against Go it won twice on 43 and lost twice
on five. Edit distance remained the largest GCC loss at 2.68 and
2.62 times its elapsed time. Balanced, palindromes, common substring,
longest increasing subsequence and coins lost to both peers twice.

Fibonacci alone reverses the arithmetic mean comparison with GCC.
Metal took 1.166 and 1.192 µs per input on Fibonacci versus 4.407
and 4.401 for GCC. Leaving out this one task after inspecting the data
gives means of 0.577 and 0.531 for Metal versus 0.530 and 0.487 for
GCC on the other 47. The full results below retain every task.

Shortening the source reduced every Metal executable's size. It did
not give a consistent runtime gain. At 4,096 inputs the shorter form
was faster on 15 tasks in the first session and 25 in the second.

## Arithmetic means of task medians

Each cell lists the first and second sessions. Launch and I/O are
included at both batch sizes. Builds use warm caches and fresh outputs.

| Phase | Original Metal | Shorter Metal | GCC | Go |
| --- | ---: | ---: | ---: | ---: |
| Build (ms) | 0.2495 / 0.2315 | 0.2468 / 0.2275 | 28.96 / 27.57 | 88.04 / 85.59 |
| Empty launch (µs) | 149.00 / 143.88 | 148.27 / 144.85 | 289.74 / 280.56 | 549.82 / 538.18 |
| One input (µs) | 148.00 / 141.69 | 148.45 / 141.28 | 289.63 / 275.61 | 539.47 / 520.79 |
| 256 inputs (µs each) | 1.1759 / 1.1138 | 1.1754 / 1.1196 | 1.7100 / 1.6386 | 2.7682 / 2.6474 |
| 4,096 inputs (µs each) | 0.5792 / 0.5448 | 0.5888 / 0.5446 | 0.6111 / 0.5687 | 0.7382 / 0.6902 |

## Paired comparisons

A win means the shorter Metal program had a median paired time ratio
below one. Each task contributes once. The last two columns show the
geometric mean ratio to the original Metal program with 95% family
bootstrap intervals. Ratios above one favor the original.

| Phase | Wins vs original | Wins vs GCC | Wins vs Go | Ratio in session one | Ratio in session two |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build | 25 / 34 | 48 / 48 | 48 / 48 | 0.991 (0.968 to 1.012) | 0.987 (0.976 to 0.996) |
| Empty launch | 27 / 26 | 48 / 48 | 48 / 48 | 0.998 (0.991 to 1.005) | 0.997 (0.991 to 1.005) |
| One input | 21 / 24 | 48 / 48 | 48 / 48 | 1.003 (0.998 to 1.007) | 1.002 (0.998 to 1.006) |
| 256 inputs | 23 / 26 | 45 / 45 | 48 / 48 | 0.999 (0.996 to 1.003) | 1.001 (0.997 to 1.005) |
| 4,096 inputs | 15 / 25 | 30 / 29 | 43 / 43 | 1.007 (1.004 to 1.009) | 0.999 (0.996 to 1.002) |

Both main sessions recorded CPU and I/O pressure and throttling. The
first also recorded memory pressure. In two earlier runs, pinning the
whole process put the sampler on the benchmark core. Those runs are
retained separately as `shared1` and `shared2`. They used the same
binaries and schedules and recorded CPU and I/O pressure and throttling.
At 4,096 inputs the shorter forms beat GCC on 29 and 32 tasks and Go
on 43 in each. The main sessions let the sampler use other cores.

## Source controls and timing

The compiler at 954a8d1c is identical to the one at 905a94ab. This
comparison changes the Metal source with the compiler fixed. Each task
has four entries. The reports call the original Metal program `prior`,
the shorter one `metal`, the C program `gcc` and the Go program `go`.
The original 48 Metal executables match the [byte arithmetic
study](../choice/README.md#byte-arithmetic) byte for byte.

The shorter versions use compound assignments, pass the result of
`arg` straight to the solver or use `arg.i64` for numeric input, and
print the total with `say(total);`. They keep the same solver,
iteration order, buffer capacity and command-line input contract.
For example, `x = x * y % d` stays unchanged because `x *= y % d`
would group the operations differently. All 48 shorter sources pass
the formatter. The 13 numeric executables each shrank by two bytes.
The other 35 each shrank by eleven. Every executable changed, so all
timings here are new. Source length and total work to reach a correct
solution are separate questions.

Each session uses the [argument schedule](README.md#scope-and-replay),
including validation of all 40 fixtures per program and every timed
reply. The two Metal builds use the same compiler path and equal-length
source and output paths. Each session retains 12,288 measurements
after 960 warmups. The geometric ratios average log median paired
ratios across tasks. The intervals resample eight families. The
two-sided family sign tests use Holm correction over 15 comparisons
within each session. Eight families give only 256 sign patterns.
The smallest possible first adjusted value is 0.117. Treat these as
exploratory measurements from a single host.

## Replay

Use this runner with the compiler from 954a8d1c, GCC 16.2.1 and Go 1.26.11 on x86-64 Linux.
The runner pins the measured worker and excludes its core from the
sampler when available. Keep the raw host and process traces private.

```sh
# Build metal and build/metalfmt at the reference revision first.
python3 -m unittest evaluation.arguments.test_reports
python3 -m evaluation.arguments.summary --compact
python3 -m evaluation.arguments.summary --compact --tasks
python3 -m evaluation.arguments.summary --shared
nice -n 15 python3 -m evaluation.arguments.run --compact --cpu 10 --session 1 build/forms1.json.gz
nice -n 15 python3 -m evaluation.arguments.run --compact --cpu 10 --session 2 build/forms2.json.gz
```

To inspect one formatted source, pass a task name to the same generator
used for the timed builds.

```sh
python3 -c 'from evaluation.arguments.run import compact; print(compact("fibonacci"), end="")'
```
