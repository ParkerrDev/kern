# One mask for both edit updates

See [the boundary difference follow-up](delta.md) for the two-stripe case.

At 4,096 inputs the revised [Metal program](seed.kn) took 4.5% to
6.0% less time than [stripe.kn](../stripe.kn) across three input
pools and two sessions. It beat both GCC loops on field and fresh
inputs. On long inputs the original GCC loop still led. Metal time
was 1.0185 and 1.0363 times its time, winning 11 of 48 blocks in
each session. The comparison with the revised GCC loop was unresolved.

## Why a single mask works

A bit in the equality mask marks a matching byte. The original
[striped recurrence](../README.md) uses two masks. One joins the
matches with the downward difference from the previous stripe. The
other joins the matches with the negative differences along the top
of the row. We can use the union for both.

* Adding a negative top bit cannot affect the addition carry because
  the positive top bit is then clear. The two output bits on that
  edge are already determined.
* Adding a downward bit to the second mask cannot change the opposite
  edge. The upward bit is clear, and the downward bit already forces
  the positive output.

[SharedSeed](../../../../proofs/SharedSeed.lean) checks the carry and
all four outputs against the old formulas for every legal bit
combination. It also proves that the low six bits of the absolute
column index select the local bit in either stripe. The earlier
[proof](../../../../proofs/StripeDistance.lean) covers the cell
recurrence and stripe limits. Neither proof verifies machine code
or the whole packed loop.

The [C](seed.c), [Go](seed.go) and Metal versions also compute the
stripe end once before building each mask. Metal reuses that end
as the initial score and keeps the CLI total in global storage.
C and Go retain their separate boundary initialization and final sum.
The timing measures these changes together. The new Metal image is
43 bytes smaller. Its 449 tokens are fewer than either striped C
version, but exceed the 281 tokens of [shared C](../../shared/test.c)
and the 389 tokens of revised Go. The task-wide C ceiling remains open.

## Field schedule

Each pair gives wall medians from [session one](run1.json.gz) and
[session two](run2.json.gz) on 8aa73976. Build is warm-cache
milliseconds. Empty and single are microseconds per command. Batch
columns give microseconds per input including launch and output.
Tokens count complete formatted sources with o200k_base, excluding
development, proofs and tests. Bytes cover executables alone.

| Program | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| stripe.kn | 453 | 2044 | 0.3170 / 0.2532 | 171.8065 / 142.3390 | 186.9520 / 142.0720 | 0.8858 / 0.8046 | 0.3300 / 0.2888 |
| stripe.c | 454 | 16160 | 46.8634 / 44.5553 | 333.4830 / 267.9500 | 359.1705 / 272.7720 | 1.4501 / 1.3023 | 0.3279 / 0.2913 |
| stripe.go | 374 | 2394565 | 90.7954 / 92.2087 | 674.9820 / 542.4305 | 703.5620 / 561.4500 | 2.6202 / 2.3234 | 0.4532 / 0.3974 |
| seed.kn | 449 | 2001 | 0.2794 / 0.2806 | 170.8175 / 141.0225 | 188.9250 / 144.4045 | 0.8949 / 0.7996 | 0.2997 / 0.2643 |
| seed.c | 467 | 16152 | 52.5398 / 46.0210 | 336.6720 / 276.8030 | 356.1475 / 273.5415 | 1.4511 / 1.3025 | 0.3428 / 0.2931 |
| seed.go | 389 | 2394517 | 97.8798 / 85.9816 | 653.3020 / 561.9540 | 716.9795 / 532.2305 | 2.7130 / 2.4070 | 0.4678 / 0.3938 |

## Paired batches

Each entry is the median ratio of seed.kn to the named program
within a block. Below one favors seed.kn. The [input pools](../tables.py)
use the original field fixtures, the renewal cases and a long set
of 130 to 256 bytes requiring two stripes. Each launch repeats and
shuffles one pool. These are the same pools used for development.

| Pool | Inputs | stripe.kn | stripe.c | seed.c | stripe.go | seed.go |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| field | 4,096 | 0.9545 / 0.9408 | 0.9288 / 0.9280 | 0.9287 / 0.9048 | 0.6797 / 0.6770 | 0.6606 / 0.6571 |
| field | 256 | 0.9893 / 0.9906 | 0.6203 / 0.6171 | 0.6213 / 0.6209 | 0.3294 / 0.3310 | 0.3261 / 0.3298 |
| fresh | 4,096 | 0.9469 / 0.9397 | 0.9325 / 0.9218 | 0.9276 / 0.9236 | 0.6553 / 0.6437 | 0.6621 / 0.6563 |
| fresh | 256 | 0.9866 / 0.9903 | 0.6142 / 0.6094 | 0.6143 / 0.6055 | 0.3164 / 0.3157 | 0.3279 / 0.3184 |
| long | 4,096 | 0.9399 / 0.9450 | 1.0185 / 1.0363 | 0.9959 / 1.0040 | 0.8427 / 0.8468 | 0.8400 / 0.8396 |
| long | 256 | 0.9576 / 0.9636 | 0.7551 / 0.7449 | 0.7458 / 0.7363 | 0.4469 / 0.4533 | 0.4531 / 0.4520 |

Each pool and size has 48 retained blocks per session. Each program
occupies each position eight times and follows each other program
eight times. At 256 inputs the 17th to 32nd ordered ratio ranges
against stripe.kn include one for both shorter pools in both sessions.
The long pool favored seed.kn at both sizes. The summary prints the
ranges and counts. Both sessions recorded CPU and I/O pressure,
increased CPU throttle counters and GPU throttling. Repeated local
launches on one host do not establish independent acceptance.

## Reproduction

Use the [field environment](../../../field/README.md), GCC 16.2,
Go 1.26.11, Lean and QEMU. The [test](test_seed.py) replays the
kernel proof, source hashes, token counts, input totals and order.
It checks 2,426 individual distances and grouped totals per build,
including high bytes, all lengths through 256, stripe boundaries and
a separate 257-byte rejection. Metal runs in both profiles on
x86-64 and emulated Arm64. The measured executable hashes require
the original toolchains. Use fresh output paths and keep host
sidecars private.

```sh
make metal metal-cross build/metalfmt build/kern-frame
.venv/bin/python -m unittest evaluation.diagonal.stripes.seed.test_seed
.venv/bin/python -m evaluation.diagonal.stripes.seed.summary
for i in 1 2; do
  nice -n 15 .venv/bin/python -m evaluation.diagonal.stripes.seed.run --session "$i" --cpu 10 "build/seed$i.json.gz"
done
```
