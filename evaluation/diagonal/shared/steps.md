# Reusing a frame value after a strict comparison

At 4,096 field inputs the new compiler reduced paired median time by
43.3% and 43.0% for the seven-local edit program, and by 37.0% and
36.0% for the eight-local program. Both programs finished sooner
than their previous builds in all 48 blocks of both sessions at this
size on all three pools. The six-local program still had a lower
median than either one, and both compact C and Go led all three
Metal programs at this size.

## Emitted code and checks

The [seven-local loop](half.kn) keeps the previous table cell on the
stack. On optimized Linux x86-64 the old compiler loaded it for
`if old < diag`, branched at file offset `0x41b`, then loaded the
same cell again for `diag = old + 1;`. The new [matcher](../../../src/task_registers.s)
keeps the first load and comparison. An LEA at `0x41b` computes the
candidate without disturbing flags. CMOVGE at `0x41f` restores the
original diagonal if the comparison failed.

The matcher checks the full condition and single assignment, including
the same frame displacement, comparison and write register, step of one
and overflow branch to the task error stub. Signed strict comparison
proves that a selected increment fits. The symmetric decrement uses
the opposite strict comparison. An unselected candidate may wrap
without affecting the result. The existing [lower and upper theorems](../../../proofs/LoopRegisters.lean)
model these operations. The [emitter checks](../../../tests/loop_registers.py)
exercise 588 signed cases across all six destinations, verify source
rows and check rejection of unsafe substitutions. These are local
checks of the rule and its implementation.

The [eight-local program](inline.kn) also changed. It still spills
the column counter. Both executables shrank by 15 bytes to 1,663 and
1,694 bytes respectively. The [six-local control](slots.kn) stayed
byte identical at 1,646 bytes. All three use the same recurrence.
The seven-local and six-local sources use 224 tokens, the eight-local
and compact C sources 226, Go 186 and striped C 454. See the
[source checks](test_inline.py) and [earlier comparison](slots.md).

## Paired time ratios

Each cell gives the session medians of new time divided by control
time within a block. Below one favors the new compiler. Prior uses the
same source built with e230cecd. Six uses the unchanged six-local
program. C and Go use their compact programs.

### Seven locals

| Condition | Prior | Six | C | Go |
| --- | ---: | ---: | ---: | ---: |
| build | 0.965 / 0.953 | 0.983 / 0.984 | 0.008 / 0.008 | 0.003 / 0.003 |
| empty | 0.992 / 0.973 | 0.953 / 1.006 | 0.513 / 0.510 | 0.237 / 0.236 |
| single | 0.984 / 0.997 | 1.000 / 1.002 | 0.512 / 0.515 | 0.238 / 0.239 |
| field256 | 0.617 / 0.611 | 1.009 / 1.022 | 1.197 / 1.193 | 0.641 / 0.660 |
| field4096 | 0.567 / 0.570 | 1.037 / 1.045 | 1.964 / 1.928 | 1.352 / 1.374 |
| fresh256 | 0.655 / 0.655 | 1.021 / 1.032 | 1.040 / 1.054 | 0.540 / 0.554 |
| fresh4096 | 0.584 / 0.590 | 1.026 / 1.059 | 1.860 / 1.916 | 1.270 / 1.301 |
| long256 | 0.523 / 0.516 | 1.016 / 1.013 | 1.778 / 1.780 | 1.199 / 1.190 |
| long4096 | 0.504 / 0.505 | 1.025 / 1.029 | 2.067 / 2.049 | 1.481 / 1.461 |

### Eight locals

| Condition | Prior | Six | C | Go |
| --- | ---: | ---: | ---: | ---: |
| build | 0.975 / 0.939 | 1.021 / 1.005 | 0.008 / 0.008 | 0.003 / 0.003 |
| empty | 1.020 / 0.980 | 0.987 / 1.005 | 0.510 / 0.517 | 0.237 / 0.236 |
| single | 0.997 / 0.999 | 1.020 / 0.995 | 0.522 / 0.513 | 0.241 / 0.238 |
| field256 | 0.663 / 0.681 | 1.181 / 1.229 | 1.413 / 1.425 | 0.760 / 0.803 |
| field4096 | 0.630 / 0.640 | 1.257 / 1.256 | 2.342 / 2.363 | 1.620 / 1.649 |
| fresh256 | 0.696 / 0.701 | 1.186 / 1.171 | 1.196 / 1.195 | 0.620 / 0.630 |
| fresh4096 | 0.661 / 0.672 | 1.227 / 1.232 | 2.238 / 2.243 | 1.541 / 1.517 |
| long256 | 0.575 / 0.571 | 1.261 / 1.253 | 2.206 / 2.213 | 1.473 / 1.469 |
| long4096 | 0.565 / 0.557 | 1.260 / 1.252 | 2.535 / 2.512 | 1.839 / 1.793 |

At 256 inputs, 573 of 576 paired observations favored the new compiler
against the previous one across the two programs and three pools.
For empty launches and single inputs the ranges between the 17th and
32nd ordered ratios included one in both sessions. Build ratios also
crossed parity in at least one session for each program.

Both sessions recorded CPU and I/O pressure and increasing CPU throttle
counts. The first also recorded memory pressure and GPU throttling.
These are two layouts of one recurrence on development inputs on
one host. Independent evaluation and results on other tasks remain open.

## Reproduction

Use the [field environment](../../field/README.md). Build the
previous compiler separately at e230cecd and place it at
`build/prior`. The [runner](cost.py) reuses the three pools and
[measurement procedure](cost.md#design-and-replay) with eight entries,
one warmup and 48 blocks per condition. Every entry occupied each
position six times and followed every other entry six times. The
summary also prints comparisons with [striped C](../stripes/stripe.c),
the 17th and 32nd ordered ratios and counts below parity. Keep the
local host traces private and use new output paths.

```sh
make metal metal-cross build/metalfmt build/kern-frame
export GOMAXPROCS=1 GOFLAGS=-p=1
python3 tests/loop_registers.py
.venv/bin/python -m unittest evaluation.diagonal.shared.test_inline evaluation.diagonal.shared.test_cost evaluation.arguments.test_loops
.venv/bin/python -m evaluation.diagonal.shared.cost --steps
for i in 1 2; do
  nice -n 15 taskset -c 8,10 .venv/bin/python -m evaluation.diagonal.shared.cost --steps --prior build/prior --session "$i" --cpu 10 "build/steps$i.json.gz"
done
```
