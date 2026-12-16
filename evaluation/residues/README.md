# Remainders in Josephus and digit decoding

These are source experiments on the two 4,096-input tasks where Pomarlang
beat Metal in both [renewal](../renewal/README.md) sessions. Each peer
gets the same algorithm change. The compiler and frozen studies stay
unchanged. No language ranking or independent evaluation follows from
these two selected tasks.

## Results

At 4,096 inputs, replacing variable remainder with subtraction cut
Metal's Josephus time by about 80% in both sessions. GCC still took
about half as long with subtraction. In a fresh comparison against
subtraction, skipping ring sizes saved another 84% in each session.
Do not multiply the ratios across experiments. Against the same jump
algorithm Metal took 1.246 and 1.215 times GCC's time and 1.156 and
1.107 times Pomarlang's. At 256 inputs the GCC ratios were 0.655
and 0.650. Launch cost matters even at that size.

On decoding, Metal saved 8.0% and 6.6% at 4,096 inputs. Its ratios to
Pomarlang were 0.979 and 0.983 but only 11 and 10 of 16 blocks favored
Metal. The second-smallest to second-largest ratios spanned parity in
both sessions (0.889 to 1.047 and 0.920 to 1.029). GCC retained the lower
median in both sessions. These are paired medians within blocks. The
spreads describe observed variation, without a confidence guarantee.

### How the alternatives work

* Josephus returns the zero-based survivor, removing every seventh
  member from rings of size 1 through 5,000. At size i the old survivor
  is at most i minus two. Adding seven takes at most three subtractions
  to reduce, and at most one from size six onward.
* For the jump version, track the difference d between seven times the
  ring size and the survivor. Between wraps both terms increase by seven.
  The next wrap occurs at the first size with 6 times that size at least
  d, so add the ceiling of d divided by six to d. Repeat until d exceeds
  six times the requested size. Starting at one handles the smallest
  rings, including repeated wraps. The answer is seven times n minus d.
  This uses no table or fixture constants.
* For ASCII digit strings of length 0 through 256, retain the previous
  byte with zero as the initial sentinel. A pair starts with 1, or
  with 2 followed by a digit at most 6. The sum of two reduced counts
  is below twice 1,000,003. One conditional subtraction suffices.
  This experiment changes both the predecessor handling and reduction.

[ResidueLoops.lean](../../proofs/ResidueLoops.lean) proves the ring step,
jump recurrence, intermediate bounds, pair test and modular reduction.
It models arithmetic, without verifying the machine code or parser.
In the x86-64 jump builds Metal uses div at file offset 0x2b9 on the
small positive path, with a signed fallback at 0x2c5. GCC and Pomarlang
via Clang multiply by 0x2aaaaaaaaaaaaaab (imul at virtual addresses
0x10eb and 0x25fd in local rebuilds). That suggests testing checked
division by a positive constant. The comparison does not isolate its cost.

### Session medians

Each cell lists session one then two. Build, empty launch and single input
are microseconds per process. The last two columns are microseconds per
input including launch. Bytes count the executable, excluding external
libraries. Tokens count complete source using o200k_base with tiktoken
0.14.0. All three new Metal programs are below matched C and above Go.
These counts do not measure tokens spent developing a solution.

#### Josephus, remainder to subtraction

| Form | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
|---|---:|---:|---:|---:|---:|---:|---:|
| old.kn | 114 | 1794 | 222 / 245 | 136 / 152 | 165 / 152 | 10.014 / 8.753 | 8.230 / 8.043 |
| old.c | 117 | 16024 | 23365 / 26306 | 263 / 296 | 308 / 287 | 12.717 / 11.222 | 10.015 / 10.138 |
| old.go | 100 | 2395428 | 82563 / 84122 | 503 / 547 | 605 / 557 | 14.116 / 12.232 | 10.199 / 10.112 |
| old.pmr | 110 | 17856 | 345118 / 352820 | 293 / 323 | 350 / 332 | 10.592 / 9.359 | 8.092 / 8.190 |
| new.kn | 114 | 1803 | 228 / 242 | 135 / 142 | 156 / 152 | 2.504 / 2.466 | 1.681 / 1.639 |
| new.c | 115 | 16024 | 23962 / 24776 | 265 / 284 | 296 / 287 | 2.020 / 1.841 | 0.837 / 0.822 |
| new.go | 99 | 2395444 | 83260 / 85673 | 501 / 543 | 595 / 554 | 3.428 / 2.930 | 1.089 / 1.077 |
| new.pmr | 108 | 17792 | 340998 / 349636 | 292 / 325 | 334 / 313 | 2.684 / 2.467 | 1.310 / 1.268 |

#### Decode, remainder to conditional reduction

| Form | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
|---|---:|---:|---:|---:|---:|---:|---:|
| old.kn | 197 | 1634 | 216 / 222 | 131 / 137 | 133 / 138 | 0.777 / 0.852 | 0.293 / 0.236 |
| old.c | 208 | 16016 | 31810 / 32400 | 262 / 277 | 259 / 269 | 1.202 / 1.357 | 0.299 / 0.241 |
| old.go | 176 | 2392961 | 83157 / 85385 | 509 / 507 | 473 / 514 | 2.047 / 2.520 | 0.410 / 0.333 |
| old.pmr | 205 | 17616 | 342391 / 338619 | 293 / 302 | 292 / 298 | 1.310 / 1.471 | 0.270 / 0.226 |
| new.kn | 200 | 1516 | 224 / 226 | 134 / 137 | 132 / 137 | 0.742 / 0.826 | 0.270 / 0.220 |
| new.c | 203 | 16016 | 26321 / 26261 | 261 / 261 | 259 / 263 | 1.163 / 1.278 | 0.249 / 0.206 |
| new.go | 173 | 2393118 | 85393 / 86886 | 511 / 505 | 470 / 503 | 1.989 / 2.322 | 0.334 / 0.277 |
| new.pmr | 203 | 17616 | 338352 / 334164 | 294 / 307 | 291 / 300 | 1.303 / 1.437 | 0.273 / 0.224 |

#### Josephus, subtraction to jumps

| Form | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
|---|---:|---:|---:|---:|---:|---:|---:|
| old.kn | 114 | 1803 | 254 / 218 | 136 / 134 | 134 / 139 | 2.274 / 2.222 | 1.704 / 1.672 |
| old.c | 115 | 16024 | 27208 / 24540 | 263 / 257 | 261 / 261 | 1.815 / 1.805 | 0.837 / 0.843 |
| old.go | 99 | 2395444 | 89421 / 83878 | 482 / 513 | 468 / 477 | 2.885 / 2.816 | 1.112 / 1.081 |
| old.pmr | 108 | 17792 | 418695 / 371232 | 291 / 288 | 290 / 292 | 2.449 / 2.435 | 1.319 / 1.290 |
| new.kn | 116 | 1855 | 243 / 216 | 135 / 130 | 136 / 139 | 0.769 / 0.746 | 0.273 / 0.261 |
| new.c | 118 | 16024 | 28167 / 24900 | 261 / 255 | 262 / 263 | 1.173 / 1.155 | 0.216 / 0.213 |
| new.go | 105 | 2395420 | 94028 / 84524 | 473 / 473 | 468 / 471 | 2.142 / 2.036 | 0.341 / 0.320 |
| new.pmr | 107 | 17872 | 393774 / 358709 | 288 / 287 | 290 / 291 | 1.305 / 1.291 | 0.235 / 0.238 |

## Replay

The first comparison used 38b99b95 and the second f7c1c66d, with an
identical Metal compiler. The JSON records pin source, commands, tool
versions, inputs, timer and all 4,080 observations including warmups.
Use a Linux x86-64 build with metal, kern, metal-cross and build/metalfmt,
Lean and qemu-aarch64-static. For peer replay use GCC 16.2.1, Go 1.26.11
and Pomarlang 0.1.0 with Clang on PATH. From the repository root run

```sh
python3 -m unittest evaluation.residues.test_residues
python3 -m evaluation.residues.summary
python3 -m evaluation.residues.replay
```

The tests compare individual instrumented Metal results and normal totals
on both backends in both modes, including all ring sizes and 1,895 digit
cases. The ring recurrence is cross-checked against direct elimination on
the original and fresh fixtures. Peer replay checks expanded inputs in
groups of 47. Metal, C and Go images reproduced across sessions.
Pomarlang embeds the source path and its hashes changed between sessions.
Two fresh builds in distinct directories reproduced identical .text for
each Pomarlang program. This does not establish the archived images were
byte-identical. The timed runners separately verify each final executable
on all 80 fixtures per task and check every timed response.

For new sessions choose a free CPU and fresh private output directory.
Keep host logs and process samples private. The timer records wall time
with installed caches warm and each build destination cleared. One warmup
per phase and program is excluded. Eight programs rotate through balanced
positions. Each session has eight measured builds, 16 empty launches,
24 single inputs and 16 blocks at each batch size. The 40 fresh renewal
inputs are reused and shuffled, so repeated launches are not independent
program samples.

```sh
out=$(mktemp -d)
for runner in run follow; do
  for session in 1 2; do
    nice -n 15 python3 -m evaluation.residues.$runner --cpu 10 \
      --session "$session" "$out/$runner$session.json"
  done
done
```

All sessions flagged CPU pressure, throttling and I/O pressure. The second
initial session also flagged memory pressure. In both jump sessions the
observer shared the measured CPU. Acceptance was not run. Treat these
as local diagnostics. The two comparisons have separate paired controls.
