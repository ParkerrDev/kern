# Signed differences at the stripe boundary

For 4,096 long inputs, [delta.kn](delta.kn) reduced median paired
time by 2.86% and 2.82% against [seed.kn](seed.kn). It won 39 and
34 of 48 blocks. Against [stripe.c](../stripe.c) it won only 23
blocks in each session. **The sustained GCC comparison remains open.**

## What changed

Each stripe exports two bits per column. Subtracting them as unsigned
words and interpreting the result as signed gives exactly the required
change in score. In particular, zero minus one becomes all ones, which
represents negative one. The score addition remains checked.
[EdgeDelta](../../../../proofs/EdgeDelta.lean) proves this for both
projected bits and verifies the operand swap in the update to `a`.
The [shared mask proof](README.md) still applies. These are local
identities, with compiler behavior checked separately by replay.

Declaring the column index before the two masks puts it in RDI instead
of RBX in the measured x86-64 image. The loop ends with an increment,
comparison and conditional jump. The successful byte load bounds the
index, so its increment fits. The earlier image used checked addition
and returned to the top guard. The timings measure the combined changes.

| Complete program | o200k_base tokens | Executable bytes |
| --- | ---: | ---: |
| seed.kn | 449 | 2,001 |
| delta.kn | 449 | 1,955 |
| difference | 450 | 1,955 |
| split | 454 | 1,949 |
| stripe.c | 454 | 16,160 |
| stripe.go | 374 | 2,394,565 |

The [runner](delta.py) generates two additional Metal controls.
Difference retains the original operand order. Split assigns the
shifted boundary separately before combining it with the complement.
Neither resolved the long GCC comparison in both sessions. Delta
keeps the prior token count. It fits the striped C budget, but the
[compact C solution](../../shared/inline.c) takes only 226 tokens.
These counts measure source alone. Build and startup were not timed here.

## Whole-launch time

Each cell gives the median of delta time divided by control time
within each block, first session then second. Below one favors delta.

| Pool | Inputs | seed.kn | stripe.c | stripe.go |
| --- | ---: | ---: | ---: | ---: |
| field | 4,096 | 0.9803 / 1.0060 | 0.9414 / 0.9226 | 0.6525 / 0.6395 |
| field | 256 | 1.0060 / 1.0062 | 0.6082 / 0.6194 | 0.3149 / 0.3098 |
| fresh | 4,096 | 1.0040 / 0.9896 | 0.9376 / 0.9150 | 0.6453 / 0.6350 |
| fresh | 256 | 1.0012 / 1.0015 | 0.6068 / 0.5988 | 0.2983 / 0.3079 |
| long | 4,096 | 0.9714 / 0.9718 | 1.0030 / 1.0025 | 0.8244 / 0.8166 |
| long | 256 | 0.9846 / 0.9826 | 0.7379 / 0.7337 | 0.4287 / 0.4180 |

For 4,096 long inputs, the 17th through 32nd ordered ratios were
0.9434 to 0.9835 and 0.9596 to 0.9852 against seed, versus 0.9901
to 1.0153 and 0.9892 to 1.0189 against GCC. For every other pool
and size the ranges against seed included one in both sessions.

Both sessions used the same [pools and shuffle](../tables.py) as the
earlier study. Only the long pool needs two stripes. After warmup,
each program occupied each position eight times and followed every
other program eight times per pool and size. Every measured total was
checked. Archives retain wall nanoseconds in launch order. Both sessions
recorded CPU and I/O pressure, rising CPU throttle counters and GPU
throttling. Development used these pools. Repeated blocks on one host
cannot establish an independent result.

## Replay

Use revision `8a34a6e4` for the compiler, the [field environment](../../../field/README.md),
GCC 16.2, Go 1.26.11, Lean and QEMU. Exact binary hashes require the
measured toolchains. The test checks all six aggregate programs and
the timer, then checks 2,426 individual distances per Metal variant
in both modes on x86-64 and emulated Arm64, including map stability
and a separate oversized argument rejection. The summary prints the
median, both order statistics and win count. Use new output paths
and keep host sidecars private.

```sh
make metal metal-cross build/metalfmt build/kern-frame
.venv/bin/python -m unittest evaluation.diagonal.stripes.seed.test_delta
.venv/bin/python -m evaluation.diagonal.stripes.seed.delta
for i in 1 2; do
  nice -n 15 .venv/bin/python -m evaluation.diagonal.stripes.seed.delta --session "$i" --cpu 10 "build/delta$i.json.gz"
done
```
