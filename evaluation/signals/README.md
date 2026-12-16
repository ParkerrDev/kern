# Adjacent digit signals

At 4,096 inputs per launch the [variation program](variation/candidate.kn)
beat both GCC loops and both Go loops in both sessions by median paired
time. A separate comparison against [explicit SSE2](variation/sse2.c)
also favored Metal in 22 of 24 blocks. The [smoothing program](smoothing/candidate.kn)
improved over the previous Metal loop, but matched GCC still led in
both sessions. These are two source experiments at ced9151d on the
original [field](../field) digit inputs. The [renewal](../renewal)
sources provide the controls. Its fresh cases are correctness checks
only in this study.

All tables show session one / two. Build, empty launch and one input
are median wall microseconds per command. Both batch sizes use median
wall microseconds per input, including launch and output. Bytes count
the executable alone. Tokens count complete files with o200k_base,
excluding libraries, tests, proofs and development effort.

## Variation

Summing absolute changes between digits is equivalent to comparing
the original bytes at offsets 0 and 1 for n−1 positions. The ASCII
offset cancels. Shorter than two bytes contributes zero. The Metal
program uses the existing checked [sadbytes](../../docs/tasks.md)
operation. The x86-64 runtime checks both slices, accumulates groups
of 16 with PSADBW and finishes the tail one byte at a time.
[C](variation/candidate.c) uses standard abs on unsigned byte
differences. GCC generated packed word subtractions and wider sums.
[Go](variation/candidate.go) takes the absolute value before addition.

| File | Tokens | Bytes | Build | Empty | One | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| candidate.c | 116 | 16024 | 37769 / 36791 | 264 / 291 | 327 / 328 | 1.207 / 1.241 | 0.206 / 0.229 |
| candidate.go | 92 | 2392966 | 85237 / 91314 | 498 / 576 | 644 / 573 | 2.108 / 2.430 | 0.300 / 0.297 |
| candidate.kn | 89 | 1510 | 222 / 227 | 136 / 144 | 174 / 165 | 0.656 / 0.782 | 0.168 / 0.181 |
| control.c | 151 | 16024 | 28386 / 29142 | 270 / 291 | 333 / 285 | 1.176 / 1.340 | 0.199 / 0.215 |
| control.go | 120 | 2393062 | 84967 / 85223 | 500 / 575 | 649 / 584 | 2.040 / 2.425 | 0.294 / 0.288 |
| control.kn | 140 | 1469 | 244 / 248 | 141 / 145 | 174 / 167 | 0.733 / 0.815 | 0.226 / 0.245 |

Metal saved 51 source tokens and added 41 executable bytes. At 256
the new Metal loop beat the control in 22 of 24 blocks with median
paired ratios of 0.908 and 0.891. At 4,096 it won all 24 against the
Metal control, all 24 against the new C program and 22 against the
original C program. Ratios against the Metal control were 0.776 and
0.758. The second through eleventh observations were 0.734 to 0.806
and 0.728 to 0.873. Single-input timings were noisy. In the second
session even the penultimate ordered ratio exceeded nine.

### Explicit SSE2 comparison

The second experiment replaces the Go control with a C program using
the same packed sum of absolute differences as Metal. Two unaligned
loads stay within the original string and a scalar loop finishes the
last partial group. The other five images are identical to the first
experiment. Compare within these new sessions.

| File | Tokens | Bytes | Build | Empty | One | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| candidate.c | 116 | 16024 | 38257 / 37548 | 297 / 267 | 307 / 262 | 1.301 / 1.198 | 0.192 / 0.191 |
| candidate.go | 92 | 2392966 | 88345 / 87447 | 560 / 559 | 570 / 526 | 2.475 / 2.198 | 0.277 / 0.288 |
| candidate.kn | 89 | 1510 | 246 / 237 | 152 / 138 | 162 / 141 | 0.772 / 0.647 | 0.157 / 0.158 |
| control.c | 151 | 16024 | 27439 / 30263 | 302 / 257 | 306 / 274 | 1.378 / 1.219 | 0.194 / 0.201 |
| control.kn | 140 | 1469 | 239 / 244 | 153 / 136 | 161 / 132 | 0.876 / 0.778 | 0.203 / 0.209 |
| sse2.c | 263 | 16016 | 48406 / 45537 | 297 / 260 | 307 / 262 | 1.308 / 1.217 | 0.184 / 0.189 |

Metal/SSE2 C ratios were 0.555 and 0.512 at 256, then 0.854 and
0.850 at 4,096. At 4,096 the second through eleventh observations
were 0.789 to 1.051 and 0.778 to 0.933. The first range crosses
parity. These measurements include argument handling and launch.
They cannot establish which reduction alone costs less.

## Smoothing

The [previous loop](../digits/smoothing/fast.kn) reads two adjacent
bytes per iteration. The new loop carries the last byte and last pair
sum. It reads one new byte and adds the previous and current pair sums
to form the three weights 1, 2, 1. The first iteration has weight zero.
For empty input Metal reads a valid buffer slot whose value is never
used. [C](smoothing/candidate.c) can read the terminator and
[Go](smoothing/candidate.go) checks the length before indexing.

| File | Tokens | Bytes | Build | Empty | One | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| candidate.c | 171 | 16024 | 24005 / 24503 | 263 / 274 | 264 / 285 | 1.216 / 1.288 | 0.196 / 0.193 |
| candidate.go | 152 | 2393262 | 85415 / 88916 | 505 / 496 | 493 / 512 | 2.176 / 2.233 | 0.287 / 0.265 |
| candidate.kn | 161 | 1494 | 235 / 229 | 138 / 142 | 136 / 140 | 0.722 / 0.732 | 0.212 / 0.195 |
| control.c | 158 | 16024 | 24771 / 24894 | 260 / 277 | 263 / 282 | 1.205 / 1.224 | 0.209 / 0.194 |
| control.go | 126 | 2393126 | 84754 / 83937 | 481 / 508 | 491 / 512 | 2.206 / 2.256 | 0.282 / 0.264 |
| control.kn | 148 | 1514 | 224 / 227 | 129 / 144 | 137 / 147 | 0.755 / 0.750 | 0.223 / 0.210 |

The new program is 20 bytes smaller but costs 13 more source tokens.
Its 161 tokens fit the matched 171-token C program and exceed both
the 158-token C control and the [original 155-token C program](../field/programs/smoothing/main.c).
Two [later versions](smoothing) fit the original budget at 153 and 142 tokens.

At 256 the paired ratios against the Metal control were 1.002 and
0.973. At 4,096 they were 0.925 and 0.919, with 22 wins out of 24.
The second through eleventh observations were 0.875 to 0.960 and
0.872 to 0.990. Against matched GCC at 4,096 the ratios were 1.027
and 1.005 with seven wins out of 24. Against control GCC the ordering
reversed. Both Go programs took longer in all 24 large blocks.

## Verification and replay

The [Lean model](../../proofs/AdjacentSignals.lean) proves the
adjacent-slice identity, the slice bounds and the smoothing recurrence
over mathematical integers. [DigitLoops](../../proofs/DigitLoops.lean)
covers the digit bounds. These proofs do not certify emitted instructions.
The [replay](check.py) compares all 13 measured image hashes and checks
1,962 individual answers per image. The [tests](test_signals.py) cover
all digit strings through length three, both fixture sets, three patterns
at every length through 256, grouped answers and 257-byte rejection for
Metal. They check both modes and targets, including emulated Arm64,
and verify map emission preserves the executable.

Use the [field tools](../field#host-and-replay), the measured compiler
built at ced9151d and the study files from this change. Both the
[first](session1.json) and [second](session2.json) sessions, and
both SSE2 sessions ([one](vector1.json), [two](vector2.json)), use the
[balanced schedule](../arithmetic/run.py). Exclude one warmup per phase,
then take six warm-cache builds, 12 empty launches, 24 single inputs
and 12 blocks per batch size. Ratios use the median within-block Metal
time divided by the comparator time. Order statistics describe repeated
launches. No independent acceptance test ran. All sessions recorded
CPU pressure and rising throttle counters. The first ordinary session
and second SSE2 session also recorded I/O pressure.

Choose a free logical core and new paths. Keep host traces private.

```sh
make metal metal-cross build/metalfmt
.venv/bin/python -m unittest evaluation.signals.test_signals
.venv/bin/python -m evaluation.signals.summary
GOMAXPROCS=1 GOFLAGS=-p=1 .venv/bin/python -m evaluation.signals.check
for study in run vector; do
  for i in 1 2; do
    nice -n 15 .venv/bin/python -m "evaluation.signals.$study" --cpu 10 --session "$i" "build/signals-$study$i.json"
  done
done
```
