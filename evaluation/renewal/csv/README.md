# Counting CSV fields with a signed separator

[Metal](fast.kn), [C](fast.c) and [Go](fast.go) use the same loop.
Start the separator at comma (44) and negate it on each double quote.
The current input byte is unsigned, so it can never equal the negative
separator inside quotes. Each match adds one field. Two consecutive
quotes toggle twice with no intervening comma. Each iteration reads
the input byte once. In the optimized x86-64 Metal image the quote
test branches and the comma test adds a Boolean to the running count.

The task covers one nonempty, well-formed ASCII record per argument,
up to 256 bytes. An empty field is allowed, including before the first
comma and after the last. A zero-length argument falls outside the
field generator. The programs count it as one field while Python's
CSV reader gives zero. The benchmark does not validate malformed CSV.

[CsvSeparator](../../../proofs/CsvSeparator.lean) proves equivalence to
the original quote flag for nonnegative bytes, including the separator
state transition and the count bound of 257. The proof assumes the old
recurrence. The [independent check](check.py) compares each executable
with Python's CSV reader on 1,718 inputs including all nonempty records
of one to four fields drawn from six field spellings. The
[tests](test_csv.py) replay the proof and the corpus in batches on
x86-64 and emulated AArch64 in both Metal modes. They also check maps
and rejection of 257-byte inputs.

## Original field schedule

Base uses the unchanged [renewal](../README.md) programs. Fast names
the signed variant on each toolchain. Each pair gives sessions one
and two. Build uses milliseconds with warm caches. Empty and single
give microseconds per launch. Batch values give microseconds per input
including launch and output. Bytes cover executable files. Tokens
count whole formatted sources with o200k_base and exclude development
and verification work.

| Program | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base.kn | 155 | 1474 | 0.2490 / 0.2478 | 159.0355 / 145.4575 | 157.8175 / 142.5080 | 0.9182 / 0.8181 | 0.2864 / 0.2430 |
| base.c | 163 | 16016 | 27.9687 / 25.2599 | 304.1960 / 276.9410 | 300.5990 / 271.5165 | 1.4363 / 1.2439 | 0.2631 / 0.2206 |
| base.go | 134 | 2393094 | 88.7650 / 85.0954 | 600.9165 / 546.7900 | 625.7610 / 540.0090 | 2.6241 / 2.3600 | 0.3473 / 0.2975 |
| fast.kn | 146 | 1416 | 0.2713 / 0.2438 | 154.8910 / 150.6410 | 158.8900 / 139.7405 | 0.8612 / 0.7495 | 0.2443 / 0.2054 |
| fast.c | 159 | 16016 | 28.0233 / 25.8500 | 298.0325 / 273.0090 | 318.9640 / 272.5485 | 1.4352 / 1.2642 | 0.2554 / 0.2208 |
| fast.go | 123 | 2392942 | 93.5241 / 84.2025 | 572.8055 / 541.4015 | 617.5180 / 537.1765 | 2.7548 / 2.1864 | 0.3516 / 0.2899 |

## Additional paired batches

The [runner](run.py) shuffles six workloads per block. Fresh uses 40
renewal records of 1 to 106 bytes. Plain and mixed each use 40 distinct
256-byte records. Plain omits quotes. Mixed includes quoted commas and
doubled quotes. Every block shuffles repeated records. Each program
takes each position eight times per workload per session. Each ordered
pair of distinct programs also occurs eight times as neighbors.

Each entry gives the median of 48 within-block ratios of signed Metal
time to the named control. Below one favors signed Metal. Baseline C
and Go are included because the signed variant can slow a peer down.

| Pool | Inputs | Base Metal | Base GCC | Base Go | Signed GCC | Signed Go |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fresh | 256 | 0.9580 / 0.9604 | 0.5970 / 0.6056 | 0.3239 / 0.3257 | 0.6090 / 0.6090 | 0.3175 / 0.3198 |
| fresh | 4,096 | 0.8856 / 0.8782 | 0.9072 / 0.9195 | 0.6749 / 0.6786 | 0.9394 / 0.9497 | 0.6821 / 0.6849 |
| plain | 256 | 0.6802 / 0.6803 | 0.6507 / 0.6663 | 0.3272 / 0.3195 | 0.6499 / 0.6559 | 0.3465 / 0.3544 |
| plain | 4,096 | 0.5015 / 0.5071 | 0.9808 / 1.0142 | 0.7036 / 0.7198 | 0.9726 / 0.9880 | 0.7576 / 0.7424 |
| mixed | 256 | 0.8617 / 0.8610 | 0.7623 / 0.7610 | 0.4368 / 0.4364 | 0.7442 / 0.7363 | 0.4671 / 0.4729 |
| mixed | 4,096 | 0.8516 / 0.8314 | 1.2854 / 1.2905 | 1.2337 / 1.2467 | 1.1612 / 1.1323 | 1.3128 / 1.2767 |

At 4,096 fresh records, signed Metal beat base Metal in 90 of 96
blocks and matched GCC in 77 of 96. Against matched GCC the 17th
and 32nd ordered ratios were 0.910 to 0.962 and 0.930 to 0.977.
The plain comparison remains unresolved because the second session
spanned parity. For mixed records, matched GCC won 93 of 96 blocks
and matched Go won 95. The base GCC loop won all 96. At 256 inputs
signed Metal had the lower median against all five controls in every
pool in both sessions.

[Session one](run1.json.gz) and [session two](run2.json.gz) both
recorded CPU and I/O pressure, rising CPU throttle counters and GPU
throttling. Treat the ranges as descriptive. A pilot on the fresh
records informed the choice of the signed variant. All sessions
share one host. The original six-language results stay frozen and
independent scoring remains open.

## Replay

Use Metal at 9aa9dab2 with the [field toolchains](../../field#host-and-replay).
The original schedule has six builds, twelve empty launches, 24
single inputs and twelve launches per batch size per program. Both
schedules exclude one warmup per phase or workload. The [summary](summary.py)
prints every ratio, its range and the number of lower times. Use fresh
output paths and keep host traces private.

```sh
make metal metal-cross build/metalfmt
export GOMAXPROCS=1 GOFLAGS=-p=1
.venv/bin/python -m unittest evaluation.renewal.csv.test_csv
.venv/bin/python -m evaluation.renewal.csv.check
.venv/bin/python -m evaluation.renewal.csv.summary
for i in 1 2; do
  nice -n 15 .venv/bin/python -m evaluation.renewal.csv.run --cpu 10 --session "$i" "build/csv$i.json.gz"
done
```
