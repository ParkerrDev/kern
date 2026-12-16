# Checked byte comparisons without a stack temporary

At 4,096 inputs the new compiler reduced median time for the six-local
edit program by 5.7% and 6.2% across two sessions. The procedure forms
of bigrams and run length also improved. Inline run length cost 1.6%
and 1.2% more. Its 14th to 27th ordered ratios included parity in
both sessions. Six of ten layouts had lower medians in both sessions,
five with both ranges below one. These are **four tasks**, with three
layouts of edit distance accounting for three of those five results.

GCC still led on all ten at 4,096 inputs. Metal led Go on four.
At 256 inputs Metal led GCC on eight and Go on all ten. These counts
require a lower paired median in both sessions.

## Code and checks

When the right operand of equality or inequality is a checked byte
read through a promoted index, optimized x86-64 can leave the left
value in RAX and load the byte into ECX. This removes a push, move
and pop, saving five bytes per match. The [emitter](../../src/task_expr.s)
matches the entire right operand, verifies that the guard and load
use the same live index and checks the destination of the failure
branch. It relocates the branch by one byte and leaves the comparison
at full width. A broader pilot interfered with the vector path for
ordered comparisons in pairs. Restricting the rule to equality and
inequality restored the previous pairs image.

The [local proof](../../proofs/CheckedChoice.lean) models a checked
byte read followed by comparison and the relocated failure address.
It assumes the load and guard have the intended meaning. The
[emitter checks](../../tests/checked_choice.py) test both operators
across ten index registers, 280 answers, 60 invalid indices and
short-circuit behavior. The [program replay](test_bytes_eq.py)
checks all ten layouts in both modes on native x86-64 and emulated
AArch64, with individual inputs, totals and length rejection.

## Same source on both compilers

The first three programs [inline the solver](loops.md). The matching
`_proc` programs [keep it separate](forms.md). The [runs variant](../centers/runs/short.kn)
expands palindromes around maximal runs. The last three use
[six, seven and eight locals](../diagonal/shared/steps.md) respectively.
Full source token counts use o200k_base. The ceiling uses each
matched C program. The [shorter division-based C program](../centers/centers.c)
takes 160 tokens, below all three palindrome layouts here.

Ratios divide new elapsed time by control time within each block
and show the two session medians. Below one favors new Metal. The
baseline compiler is 31a390a8. All Metal executables shrank by five
bytes except runs, which shrank by ten. The compiler grew eight bytes.

| Layout | Metal tokens | C tokens | Go tokens | Metal bytes | Prior 256 | Prior 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| run_length | 152 | 170 | 139 | 1493 | 0.999 / 0.947 | 1.016 / 1.012 |
| palindromes | 163 | 173 | 143 | 1596 | 0.994 / 1.015 | 0.997 / 1.000 |
| bigrams | 154 | 169 | 139 | 1583 | 1.003 / 1.023 | 0.992 / 1.010 |
| run_length_proc | 162 | 170 | 139 | 1471 | 0.998 / 0.996 | 0.976 / 0.964 |
| palindromes_proc | 173 | 173 | 143 | 1561 | 0.994 / 1.004 | 1.003 / 1.005 |
| bigrams_proc | 164 | 169 | 139 | 1560 | 0.994 / 0.985 | 0.956 / 0.949 |
| runs | 163 | 170 | 136 | 1658 | 0.986 / 0.986 | 0.986 / 0.978 |
| slots | 224 | 226 | 186 | 1641 | 0.994 / 0.965 | 0.943 / 0.938 |
| half | 224 | 226 | 186 | 1658 | 0.966 / 0.970 | 0.959 / 0.946 |
| inline | 226 | 226 | 186 | 1689 | 0.952 / 0.970 | 0.943 / 0.943 |

## Peer comparisons

| Layout | GCC 256 | Go 256 | GCC 4,096 | Go 4,096 |
| --- | ---: | ---: | ---: | ---: |
| run_length | 0.632 / 0.625 | 0.314 / 0.313 | 1.045 / 1.048 | 0.659 / 0.652 |
| palindromes | 0.733 / 0.736 | 0.393 / 0.399 | 1.462 / 1.492 | 1.021 / 1.020 |
| bigrams | 0.778 / 0.788 | 0.435 / 0.433 | 1.381 / 1.395 | 0.973 / 0.971 |
| run_length_proc | 0.635 / 0.635 | 0.311 / 0.313 | 1.069 / 1.060 | 0.672 / 0.656 |
| palindromes_proc | 0.733 / 0.737 | 0.388 / 0.397 | 1.464 / 1.451 | 1.005 / 1.013 |
| bigrams_proc | 0.800 / 0.784 | 0.442 / 0.450 | 1.491 / 1.478 | 1.026 / 1.043 |
| runs | 0.649 / 0.642 | 0.340 / 0.343 | 1.120 / 1.146 | 0.760 / 0.782 |
| slots | 0.991 / 0.978 | 0.544 / 0.519 | 1.720 / 1.716 | 1.189 / 1.172 |
| half | 1.006 / 1.012 | 0.547 / 0.547 | 1.798 / 1.800 | 1.228 / 1.218 |
| inline | 1.149 / 1.140 | 0.623 / 0.605 | 2.104 / 2.090 | 1.439 / 1.425 |

## Build and launch

Across the ten layouts and two sessions, paired median build time
was 0.77% to 0.94% of GCC and 0.25% to 0.29% of Go. Empty launches
took 49.9% to 52.5% of GCC and 23.7% to 25.8% of Go. Single inputs
took 50.1% to 53.8% of GCC and 24.5% to 26.7% of Go. Comparisons
with the previous Metal compiler varied by session and layout.

| Layout | Prior build | Prior empty | Prior single |
| --- | ---: | ---: | ---: |
| run_length | 0.986 / 1.004 | 1.016 / 0.978 | 0.997 / 0.963 |
| palindromes | 1.002 / 1.039 | 1.009 / 1.028 | 0.993 / 1.052 |
| bigrams | 0.994 / 1.035 | 0.986 / 1.025 | 1.016 / 1.013 |
| run_length_proc | 0.900 / 0.995 | 0.989 / 0.994 | 1.014 / 1.020 |
| palindromes_proc | 0.933 / 1.005 | 0.978 / 1.025 | 0.988 / 1.003 |
| bigrams_proc | 0.938 / 1.012 | 0.987 / 1.018 | 0.993 / 1.015 |
| runs | 0.987 / 0.943 | 1.007 / 1.012 | 1.022 / 0.985 |
| slots | 0.912 / 0.987 | 1.025 / 0.978 | 1.025 / 1.028 |
| half | 0.973 / 0.994 | 0.995 / 0.989 | 1.014 / 0.928 |
| inline | 0.997 / 1.026 | 1.007 / 0.987 | 1.011 / 0.988 |

## Replay

The [runner](bytes_eq.py) uses the [field toolchains](../field/README.md)
and [renewal inputs](../renewal/cases.py). After one warmup per
condition it measures eight builds, 24 empty launches, 24 single
inputs and 40 blocks at each batch size per session. Each entry
occupies every position and follows each other entry equally often.
Executable removal is outside build timing. Compiler caches stay
warm. Builds must reproduce the reference image and print the right
answer when run. Execution times include process creation and output.

Both sessions recorded CPU and I/O pressure, rising CPU throttle
counts and GPU throttling on the same development host. The order
statistics describe dispersion. They do not establish independent
performance or generalize to unrelated programs.

Build the prior compiler separately at 31a390a8 and copy it to
`build/prior`. The summary prints the median, two order statistics
and count below one. Use new paths and keep host traces private.

```sh
make metal metal-cross build/metalfmt build/kern-frame
python3 tests/checked_choice.py
.venv/bin/python -m unittest evaluation.arguments.test_bytes_eq
.venv/bin/python -m evaluation.arguments.bytes_eq
for i in 1 2; do
  nice -n 15 taskset -c 8,10 .venv/bin/python -m evaluation.arguments.bytes_eq --session "$i" --cpu 10 --prior build/prior "build/bytes_eq$i.json.gz"
done
```
