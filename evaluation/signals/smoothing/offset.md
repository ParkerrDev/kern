# Reusing a checked index in smoothing

On 4,096 strings of 256 digits each, the new x86-64 compiler reduced
median paired time by 5.7% and 5.1% against 07c8694c. It beat that
compiler in 83 of 96 blocks. GCC won all 96. On the shorter field and
fresh inputs at 4,096, the intervals against GCC include parity in
both sessions. Metal beat Go in all 576 additional blocks.

## What changed

In [shared.kn](shared.kn), a successful read of data[i] bounds i
before the multiplication by i minus one. The optimized compiler now
uses a single LEA into RCX for the right operand. A live unsigned
bound of at most 2^29 makes a signed byte displacement safe. The
[arithmetic proof](../../../proofs/CheckedChoice.lean) assumes the
bound holds. The emitter still has to recognize the complete operand,
check the overflow target and track the current value of the register.
The [regressions](../../../tests/checked_choice.py) exercise all ten
registers, reassignment, joins, division by zero and outer overflow.
The multiplication and total update keep their overflow checks.

The shorter operand also lets the backward branch fit a short jump.
Together they save 18 bytes. GCC keeps the running total in RBP across
the inner loop and reads directly from argv. Metal still copies the
argument and updates task storage on each iteration. This comparison
does not isolate those costs. The change left all 48 original field
programs and their compact and renewal variants byte identical.

## Original schedule

Each pair gives sessions one and two. These are median microseconds
per command for warm-cache builds, empty launches and single inputs,
then microseconds per input including launch and output. Tokens count
complete formatted files with o200k_base, excluding development and
verification. Both Metal builds use the same source, below the C
ceiling but above Go. Sizes are executable bytes.

| Image | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fast.c | 155 | 16048 | 28934.697 / 27295.429 | 355.667 / 304.423 | 338.705 / 313.166 | 1.319 / 1.293 | 0.230 / 0.214 |
| fast.go | 138 | 2393401 | 96587.394 / 91575.490 | 672.189 / 632.588 | 682.312 / 631.899 | 2.669 / 2.502 | 0.385 / 0.364 |
| fast.kn | 153 | 1466 | 280.180 / 277.279 | 174.494 / 162.630 | 172.558 / 158.417 | 0.789 / 0.782 | 0.239 / 0.218 |
| prior.kn | 153 | 1484 | 281.848 / 280.229 | 179.367 / 166.707 | 166.026 / 162.117 | 0.794 / 0.801 | 0.238 / 0.225 |

## Additional balanced blocks

Each cell gives the median within-block ratio of new Metal time to
the named baseline for each session. Below one favors new Metal.
Each session used 48 blocks per row, with each tool in each position
12 times. Each pool has 40 inputs. Long uses seeded 256-digit strings.
The runner shuffles repeated inputs and the six workloads per block.

| Pool | Inputs | Prior Metal | GCC | Go |
| --- | ---: | ---: | ---: | ---: |
| Field | 256 | 1.010 / 0.985 | 0.604 / 0.597 | 0.303 / 0.304 |
| Fresh | 256 | 0.987 / 0.988 | 0.607 / 0.607 | 0.314 / 0.310 |
| Long | 256 | 0.971 / 0.959 | 0.740 / 0.750 | 0.366 / 0.366 |
| Field | 4,096 | 0.978 / 0.979 | 0.995 / 0.989 | 0.620 / 0.622 |
| Fresh | 4,096 | 0.974 / 0.992 | 1.021 / 0.989 | 0.604 / 0.612 |
| Long | 4,096 | 0.943 / 0.949 | 1.395 / 1.394 | 0.694 / 0.698 |

For long inputs at 4,096 the 17th and 32nd ordered ratios against
prior Metal were 0.921 to 0.962 and 0.915 to 0.957. Treat these as
descriptive ranges. Both [first](offset1.json) and [second](offset2.json)
sessions recorded CPU and I/O pressure and rising throttle counters.
The second also recorded memory pressure. This is one task on one host.
Independent scoring remains open.

## Replay

Build the prior compiler at 07c8694c in a separate checkout and set
PRIOR to its absolute path. Use the [field toolchains](../../field#host-and-replay)
and this study's compiler. Each session excludes one warmup per phase
and workload. The original schedule includes eight builds, twelve empty
launches, 24 single runs and twelve launches at each batch size per tool.
The separate image check validates 2,002 individual cases per executable.
Keep host traces private and use fresh output paths.

```sh
make metal metal-cross build/kern-frame
python3 tests/checked_choice.py
.venv/bin/python -m unittest evaluation.signals.smoothing.test_offset
.venv/bin/python -m evaluation.signals.smoothing.offset_summary
export GOMAXPROCS=1 GOFLAGS=-p=1
.venv/bin/python -m evaluation.signals.smoothing.offset_check --prior "$PRIOR"
for i in 1 2; do
  nice -n 15 .venv/bin/python -m evaluation.signals.smoothing.offset --cpu 10 --session "$i" --prior "$PRIOR" "build/offset$i.json"
done
```
