# Fitting the edit loop into six registers

The six-local Metal program uses 224 tokens, two fewer than compact C.
At 4,096 field inputs it took 48.8% and 48.9% less time than the previous
compact Metal program. Across all three pools at this size it finished
sooner in 287 of 288 paired blocks. Compact C and Go still finished
sooner by median on every pool at 4,096 inputs.

## Same recurrence, fewer locals

The [previous compact program](inline.kn) needs eight locals. The
[seven-local version](half.kn) recomputes the midpoint in the row
loop and uses the final row counter in the result. The [six-local
version](slots.kn) also moves the argument counter to zero-initialized
task storage and increments it before reading each argument. Both
changes leave the distance recurrence and byte limit intact.

| Program | Complete source tokens | Linux x86-64 bytes |
| --- | ---: | ---: |
| [slots.kn](slots.kn) | 224 | 1,646 |
| [half.kn](half.kn) | 224 | 1,678 |
| [inline.kn](inline.kn) | 226 | 1,709 |
| [inline.c](inline.c) | 226 | 16,128 |
| [inline.go](inline.go) | 186 | 2,394,286 |
| [stripe.c](../stripes/stripe.c) | 454 | 16,160 |

Counts use o200k_base. Metal, compact C and Go use their respective
formatters. The [striped C](../stripes/stripe.c) program uses a
different algorithm and is included as a faster control.

The [argument loop classifier](../../../src/task_registers.s) on
121f37e0 can keep six locals in registers across calls. In the
original image the column and saved cell are in the frame. With
seven locals only the saved cell remains there. At file offset
`0x41b` that image branches around the increment when the saved
cell is at least the diagonal. With six locals the column is in
RDI and the saved cell in RSI. The two minima compile to conditional
moves at `0x415` and `0x41f`. The comparison of two bytes still
reloads the left byte in every column. This comparison measures the
combined source changes, including the new argument guard.

The [loop proofs](../../../proofs/EditSlots.lean) check the argument
guard given a valid position and signed argument count, bound each
row advance, and show that the exit counter recovers the midpoint
including lengths zero and one. The [first-row model](../../../proofs/FirstRow.lean)
covers initialization and the shifted cell recurrence. Neither model
proves the whole executable. [Native checks](test_inline.py) exercise
5,501 cases per variant in both modes on x86-64 and emulated AArch64,
as individual outputs and totals. They also check empty launches,
oversize rejection and byte identity with source maps enabled.

## Paired elapsed time

Each entry divides six-local time by the named control within each
block, then takes the median separately for each session. Below one
favors the six-local program.

| Condition | Seven locals | Eight locals | Compact C | Compact Go | Striped C |
| --- | ---: | ---: | ---: | ---: | ---: |
| build | 1.0000 / 0.9846 | 0.9976 / 0.9962 | 0.0083 / 0.0081 | 0.0029 / 0.0029 | 0.0055 / 0.0053 |
| empty | 0.9950 / 0.9968 | 0.9822 / 0.9997 | 0.5178 / 0.5117 | 0.2359 / 0.2400 | 0.5016 / 0.5115 |
| single | 0.9952 / 0.9776 | 0.9869 / 0.9752 | 0.5253 / 0.5246 | 0.2438 / 0.2470 | 0.5163 / 0.5203 |
| field256 | 0.6001 / 0.5991 | 0.5557 / 0.5532 | 1.1477 / 1.1519 | 0.6606 / 0.6475 | 1.7460 / 1.6953 |
| field4096 | 0.5561 / 0.5465 | 0.5120 / 0.5108 | 1.9190 / 1.8901 | 1.3324 / 1.3220 | 6.0137 / 5.9877 |
| fresh256 | 0.6397 / 0.6308 | 0.5918 / 0.5865 | 1.0187 / 1.0177 | 0.5497 / 0.5435 | 1.3235 / 1.3168 |
| fresh4096 | 0.5620 / 0.5629 | 0.5421 / 0.5463 | 1.8234 / 1.8292 | 1.2333 / 1.2448 | 4.3824 / 4.4367 |
| long256 | 0.5084 / 0.5140 | 0.4505 / 0.4576 | 1.7756 / 1.7757 | 1.1847 / 1.1789 | 6.3719 / 6.4525 |
| long4096 | 0.5020 / 0.4969 | 0.4475 / 0.4441 | 1.9664 / 1.9974 | 1.4349 / 1.4420 | 13.5965 / 13.7369 |

For 4,096 field inputs the 17th to 32nd ordered ratios against the
eight-local program were 0.505 to 0.523 and 0.503 to 0.521. For builds,
empty launches and single inputs those ranges included parity in both
sessions. Against compact C on 256 fresh inputs the corresponding
ranges also included parity. These are descriptive order statistics.

Both sessions recorded CPU and I/O pressure, increasing CPU throttle
counts and GPU throttling. The pools reuse development inputs on one
host. Independent evaluation remains open.

## Replay

Both sessions used the [compact study protocol](cost.md#design-and-replay)
with the six programs above, rebuilt on 121f37e0. The earlier
compact timings used a different compiler. Each condition has one
warmup and 48 measured blocks per session. Every executable occupied
each position eight times and followed every other executable eight
times. All six used identical arguments in each block. Each measured
build had to reproduce its reference binary and every run had to
print the expected sum. The [runner](cost.py) prints the median,
17th and 32nd ordered ratios and number below parity. Use new
output paths and keep host traces private.

```sh
make metal metal-cross build/metalfmt build/kern-frame
export GOMAXPROCS=1 GOFLAGS=-p=1
.venv/bin/python -m unittest evaluation.diagonal.shared.test_inline evaluation.diagonal.shared.test_cost
.venv/bin/python -m evaluation.diagonal.shared.cost --slots
for i in 1 2; do
  nice -n 15 taskset -c 8,10 .venv/bin/python -m evaluation.diagonal.shared.cost --slots --session "$i" --cpu 10 "build/slots$i.json.gz"
done
```
