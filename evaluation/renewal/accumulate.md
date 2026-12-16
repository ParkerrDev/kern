# Checked byte accumulation

The optimized x86-64 compiler can add or subtract one checked byte
directly in a signed local register. It recognizes the complete update,
including a matching index and both branches to the terminal task
failure path. It reads the old index before changing the register,
including when the index and destination coincide. The bounds check
moves four bytes earlier and the overflow check moves eight bytes
earlier. Both land at the original handler. The destination loses
its prior range fact after the update.

[ByteOffset](../../proofs/ByteOffset.lean) checks the relative branch
arithmetic. [Native tests](../../tests/byte_offset.py) exercise all
100 index and destination pairs with both signs, inspect the two
branch targets and check failure behavior. These checks leave the
emitter and machine execution in the trusted base.

The [window program](../digits/window/fast.kn) maintains a running
five-digit sum. [Smoothing](accumulator.kn) holds its subtotal in a
local. Adding the current byte to the preceding byte forms a pair.
Adding the prior pair gives weights 1, 2, 1. The first iteration has
weight zero. The Metal program reads the current byte again to seed
the next pair. [C](../signals/smoothing/candidate.c) and
[Go](../signals/smoothing/candidate.go) keep that byte in a temporary.
Both Metal compilers receive the same source. This isolates the
compiler change from the separate [shared total study](../signals/smoothing/offset.md).

## Field schedule

Each cell pairs sessions one and two from the [first](accumulate1.json.gz)
and [second](accumulate2.json.gz) archives. Times are wall medians.
Builds use milliseconds with warm caches. Empty and single use
microseconds per command. Batch columns use microseconds per input
including startup and output. Tokens measure complete formatted files
with o200k_base, excluding development, tests and proof work. Both
programs fit the original field C budgets as well as the paired C
budgets. Go uses fewer tokens on both.

| Task | Tool | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| window | Prior | 147 | 1451 | 0.248 / 0.263 | 139.869 / 142.720 | 138.925 / 143.268 | 0.712 / 0.747 | 0.186 / 0.187 |
| window | Metal | 147 | 1440 | 0.251 / 0.242 | 140.639 / 140.662 | 145.107 / 140.995 | 0.708 / 0.703 | 0.181 / 0.181 |
| window | GCC | 160 | 16016 | 26.710 / 26.962 | 269.415 / 269.248 | 267.972 / 271.719 | 1.192 / 1.198 | 0.191 / 0.198 |
| window | Go | 126 | 2393062 | 88.612 / 88.445 | 535.351 / 552.462 | 515.534 / 530.786 | 2.231 / 2.331 | 0.272 / 0.276 |
| smoothing | Prior | 153 | 1484 | 0.237 / 0.246 | 139.088 / 143.275 | 140.071 / 142.047 | 0.806 / 0.731 | 0.234 / 0.221 |
| smoothing | Metal | 153 | 1473 | 0.236 / 0.239 | 135.100 / 144.022 | 140.375 / 139.160 | 0.799 / 0.722 | 0.227 / 0.214 |
| smoothing | GCC | 171 | 16016 | 24.677 / 25.186 | 269.281 / 268.270 | 272.315 / 271.608 | 1.291 / 1.191 | 0.240 / 0.208 |
| smoothing | Go | 152 | 2393246 | 85.217 / 87.738 | 530.729 / 558.495 | 531.146 / 545.880 | 2.582 / 2.347 | 0.350 / 0.321 |

## Paired batches

Each ratio divides new Metal time by the baseline in the same block
before taking the median across 48 blocks. Lower than one favors Metal.
Fresh uses the renewal inputs. Long uses 40 seeded strings of 256
digits, shuffled and repeated. Each tool runs in each position twelve
times per row and session.

| Task | Pool | Inputs | Prior | GCC | Go |
| --- | --- | ---: | ---: | ---: | ---: |
| window | Fresh | 256 | 0.9989 / 0.9872 | 0.6038 / 0.5906 | 0.3044 / 0.3044 |
| window | Fresh | 4,096 | 0.9709 / 0.9847 | 0.9457 / 0.9380 | 0.6434 / 0.6319 |
| window | Long | 256 | 0.9672 / 0.9648 | 0.6887 / 0.6803 | 0.3654 / 0.3773 |
| window | Long | 4,096 | 0.9405 / 0.9221 | 1.1497 / 1.1581 | 0.9468 / 0.9582 |
| smoothing | Fresh | 256 | 0.9904 / 0.9808 | 0.6063 / 0.6023 | 0.3083 / 0.3154 |
| smoothing | Fresh | 4,096 | 0.9849 / 0.9969 | 0.9861 / 0.9949 | 0.6685 / 0.6858 |
| smoothing | Long | 256 | 0.9769 / 0.9747 | 0.7387 / 0.7243 | 0.3902 / 0.3926 |
| smoothing | Long | 4,096 | 0.9561 / 0.9594 | 1.3416 / 1.3014 | 1.0183 / 1.0097 |

At 4,096 full-length inputs Metal beat the prior compiler in 81 of
96 window blocks and 80 of 96 smoothing blocks. The 17th and 32nd
ordered ratios against prior Metal were 0.918 to 0.956 and 0.895 to
0.952 for window, 0.944 to 0.964 and 0.932 to 0.984 for smoothing.
GCC still won 89 and 96 blocks respectively. Go had the lower median
on long smoothing in both sessions, with both ranges crossing parity.
On the shorter fresh inputs at 4,096 the window comparisons favor Metal
against GCC but smoothing remains unresolved.

These are descriptive comparisons. Both sessions recorded CPU and I/O
pressure, rising throttle counters and GPU throttling. Both ran on one
host. The programs were selected after an exploratory pilot. An earlier
rewrite of general byte operands slowed binary decoding in both pilots
and was discarded. The narrower change saved 11 bytes on each measured
program. Among 144 field, compact and renewal builds only the renewal
window image changed. Independent acceptance remains open.

## Replay

Use the [field toolchains](../field#host-and-replay) and a separate
build of dfc5b8d5 as PRIOR. Its compiler is identical to a58e4c14.
The five field phases include eight builds, twelve empty launches,
24 single inputs and twelve launches at each batch size per image.
Each phase and additional workload excludes one warmup block.
Keep the host sidecars private and use fresh output locations.

```sh
make metal metal-cross build/kern-frame build/metalfmt
python3 tests/byte_offset.py
.venv/bin/python -m unittest evaluation.renewal.test_direct
.venv/bin/python -m evaluation.renewal.direct_summary --study accumulate
for i in 1 2; do
  nice -n 15 .venv/bin/python -m evaluation.renewal.direct --study accumulate --cpu 10 --prior "$PRIOR" --session "$i" "build/accumulate$i.json.gz"
done
```
