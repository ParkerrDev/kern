# Reusing the result of a checked comparison

For a statement such as `if table[j-1]+1 < best {best = table[j-1]+1;}`,
the optimized x86-64 task compiler can keep the first result in RAX and
conditionally move it into the destination. The initial arithmetic, array
bounds and error edges stay in place. This leaves the edit program at
1,791 bytes, down from 1,857 with the same source.

The recognizer checks both complete expressions, every trap target,
the comparison and the single register write. A register read can be
followed by checked small constant steps and indexed word reads. These
have no intervening writes or calls. Other forms keep their branches.
CheckedChoice.lean models deterministic checked reads, arithmetic and
the four comparisons. It does not verify x86 decoding or register allocation.

## Edit distance

Median wall time per argument in microseconds, including launch and I/O.
The final column gives the median of 12 within-block Metal ratios with
the third and tenth ordered ratios in parentheses.

| Inputs | Session | Prior | Candidate | GCC | Pomarlang | Candidate / prior |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 256 | 1 | 6.213 | 3.172 | 2.042 | 3.326 | 0.509 (0.505 to 0.518) |
| 256 | 2 | 7.111 | 3.654 | 2.389 | 3.909 | 0.508 (0.501 to 0.522) |
| 4,096 | 1 | 5.404 | 2.532 | 0.951 | 2.073 | 0.468 (0.455 to 0.482) |
| 4,096 | 2 | 6.342 | 2.922 | 1.111 | 2.424 | 0.461 (0.453 to 0.472) |

Edit improved in all 48 paired blocks. It still lost to GCC at both
sizes and Pomarlang at 4,096. CPU pressure and throttling were observed
in both sessions. The order statistics describe variation over shared
fixtures and one host. They would give 96.1% coverage for a continuous
median under independent, identically distributed sampling.

## Other programs

The compiler changed 12 of 48 Metal binaries. In the larger runs, 11 of
those 12 had lower paired median elapsed time in both sessions. Common
substring ratios were 0.961 and 0.974. Longest increasing subsequence
was close to flat at 1.002 and 0.992. Pairs and palindromes used identical
Metal executables as controls. Neither loss to GCC was addressed.
This is an exploratory study selected on binary changes. It cannot
support a claim about all programs. It does not measure build time,
startup alone, source length or the cost of producing a correct program.

## Replay

Use Linux x86-64, GCC 16.2, Pomarlang 0.1.0 and Clang 23.1.5. Build
Metal at b307d127 in a separate checkout and set PRIOR to its absolute
path. The preview sessions used that compiler and an isolated build
with choice reuse. The candidate binaries were checked again after
integrating the compound assignment release. Compiler hashes can
differ across integrations. Check executable hashes in the reports
before comparing runs.

From the repository root, with an available P-core and the tools on PATH, run

```sh
make metal
lean -j1 -DwarningAsError=true proofs/CheckedChoice.lean
python3 tests/checked_choice.py
python3 -m unittest evaluation.choice.test_reports
python3 -m evaluation.choice.summary evaluation/choice/preview1.json evaluation/choice/preview2.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 1 build/choice1.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 2 build/choice2.json
```

The runner rebuilds both Metal versions for every task and checks the
40-input totals. For timed tasks it builds GCC and Pomarlang and tests
all 40 individual answers for every entry. It reuses the field schedules
for blocks 0 through 11, with block -1 as a warmup. Every four blocks
balance order and immediate neighbours within each size. The runner
checks every timed answer. Each session has 1,344 measured launches plus
112 warmups. Keep raw host and process observations local.

## Counting byte comparisons

A separate pass uses SSE2 for a checked loop that counts bytes matching
a comparison against a fixed pivot at the exclusive index limit. It
checks both storage extents before entering. After full groups of 16, a
masked load ending at the limit counts only the remaining suffix. The
scalar path handles short spans and failed guards. If adding the total
would overflow, it restarts the scalar loop with both registers unchanged.
ByteCount.lean checks the predicate arithmetic, suffix lanes and bounds
on partial counts. The machine-code matcher is covered by differential
tests, including signed overflow and invalid indices.

The prior build is 4669ae43. Only pairs changed among the 48 executables.
The new executable grew from 1,447 to 1,723 bytes. Common, edit, lis,
palindromes and water were unchanged controls. The new path reduced
paired elapsed time in every measured pairs block and had lower median
times than GCC and Pomarlang at both sizes in these sessions. This is
one program. It leaves the other sustained losses open.

| Inputs | Session | Prior | Candidate | GCC | Pomarlang | Candidate / prior |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 256 | 1 | 1.627 | 0.828 | 1.417 | 2.965 | 0.506 (0.489 to 0.523) |
| 256 | 2 | 1.589 | 0.806 | 1.407 | 2.915 | 0.507 (0.493 to 0.526) |
| 4,096 | 1 | 1.074 | 0.281 | 0.399 | 1.657 | 0.260 (0.253 to 0.267) |
| 4,096 | 2 | 1.043 | 0.276 | 0.383 | 1.620 | 0.266 (0.261 to 0.272) |

Units and paired summaries follow the edit study above. Both sessions
recorded pressure and throttling. Each contains 576 measured launches
and 48 warmups. The final compiler added an early guard for a missing
bound register. All 48 output hashes were checked against the timed build.

Set PRIOR to the compiler at 4669ae43 and run

```sh
lean -j1 -DwarningAsError=true proofs/ByteCount.lean
python3 tests/byte_count.py
python3 -m evaluation.choice.summary evaluation/choice/counts1.json evaluation/choice/counts2.json
nice -n 15 python3 -m evaluation.choice.run --counts --cpu 10 --prior "$PRIOR" --session 1 build/counts1.json
nice -n 15 python3 -m evaluation.choice.run --counts --cpu 10 --prior "$PRIOR" --session 2 build/counts2.json
```

## Signed literal remainders

The x86-64 optimizer now tries one subtraction for a checked sum with
a small positive literal divisor. An unsigned comparison accepts the
answer for inputs from zero through twice the divisor minus one.
Otherwise it divides the original input. The other new path uses
reciprocal multiplication to recover the signed quotient. Existing
power-of-two and mask paths take precedence.

Five of 48 programs changed against 82caf4de. All prior executable
hashes match the [argument study](../arguments/README.md). Each cell
below gives the median paired candidate/prior time for sessions one
and two. Each median uses 12 blocks. The two controls had identical
Metal binaries. The compiler grew by 104 bytes.

| Task | Bytes before | Bytes after | 256 inputs | 4,096 inputs |
| --- | ---: | ---: | ---: | ---: |
| decode | 1,665 | 1,645 | 0.963 / 0.981 | 0.920 / 0.912 |
| fibonacci | 1,827 | 1,789 | 0.278 / 0.272 | 0.208 / 0.206 |
| luhn | 1,560 | 1,540 | 1.002 / 0.993 | 0.995 / 0.980 |
| modpower | 1,954 | 1,914 | 0.945 / 0.943 | 0.834 / 0.814 |
| reverse | 1,891 | 1,871 | 0.982 / 0.986 | 0.974 / 0.968 |
| pairs | 1,719 | 1,719 | 1.008 / 1.006 | 0.985 / 0.994 |
| palindromes | 1,577 | 1,577 | 0.989 / 1.000 | 0.992 / 0.999 |

Fibonacci improved in all 48 paired blocks. At 4,096 inputs its
medians were 1.161 and 1.157 µs per input, including launch and I/O.
GCC took 4.343 and 4.378, Pomarlang 4.637 and 4.658. Modular powers
also beat both peers at both sizes in these sessions. At 4,096 inputs,
decode remained slower than Pomarlang and Luhn slower than GCC.
The unchanged palindrome control still lost to both.

Both sessions recorded CPU pressure and throttling. Each contains 672
measured launches and 56 warmups. The tasks were selected by binary
change and the two controls were fixed in advance. This comparison
does not estimate a whole-suite gain or measure Go, compiler speed,
standalone startup or token cost. The field sources are unchanged.

Set PRIOR to the compiler at 82caf4de and run

```sh
make metal metal-cross build/kern-frame
PYTHONPATH=. python3 tests/literal_remainder.py
python3 -m unittest evaluation.choice.test_reports
python3 -m evaluation.choice.summary evaluation/choice/remainder1.json evaluation/choice/remainder2.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 1 build/remainder1.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 2 build/remainder2.json
```

## Byte arithmetic

The optimized x86-64 compiler omits the overflow branch when the left
operand is a byte and the right is a signed 8-bit literal in a sum,
difference or product. The largest product magnitude is 32,640.
For a checked register-indexed byte plus or minus such a literal on
the right of another operation, it can preserve the left value in RAX
and compute the right value in RCX. The bounds branch moves one byte
earlier. Its displacement increases by one to keep the same target.

The [proof](../../proofs/ByteOffset.lean) covers the arithmetic,
relocation and operand failures under the model's assumptions.
[Tests](../../tests/byte_offset.py) check the machine code, maps, outer
overflow and invalid indices. A broader pilot also rewrote unmodified
byte operands. That interfered with the vector comparison loop in
pairs. The released matcher requires the literal operation. The pairs
and palindromes controls have identical binaries before and after.

All 48 prior binaries match the preceding remainder study. Six
executables shrank by a total of 74 bytes. The compiler grew by 48
bytes. Each timing cell gives two sessions of median paired ratios
against c1872819, using 12 blocks per size per session.

| Task | Bytes saved | 256 inputs | 4,096 inputs |
| --- | ---: | ---: | ---: |
| balanced | 11 | 0.946 / 0.927 | 0.887 / 0.890 |
| clock_time | 12 | 0.974 / 1.000 | 0.999 / 0.996 |
| equilibrium | 17 | 1.065 / 0.990 | 0.964 / 0.993 |
| luhn | 6 | 1.034 / 0.983 | 0.983 / 1.004 |
| maxsum | 11 | 1.010 / 1.004 | 0.989 / 1.009 |
| window | 17 | 0.966 / 1.001 | 0.966 / 0.961 |
| pairs | 0 | 0.995 / 0.982 | 0.994 / 0.995 |
| palindromes | 0 | 1.022 / 0.993 | 1.005 / 1.000 |

At 4,096 inputs, balanced improved in all 24 blocks. It still took
0.743 and 0.859 µs per input versus 0.438 and 0.496 for GCC and
0.625 and 0.715 for Pomarlang. Window improved in 22 of 24 large
blocks but still lost to GCC. The short maxsum runs were slightly
slower in both sessions. CPU pressure and throttling affected both
sessions, with I/O pressure in the first. These selected tasks and
controls give 768 measured launches and 64 warmups per session.
Sources were unchanged. The study measures neither Go nor build
time, standalone startup or token cost.

Set PRIOR to the compiler at c1872819 and run

```sh
make metal metal-cross build/kern-frame
PYTHONPATH=. python3 tests/byte_offset.py
python3 -m unittest evaluation.choice.test_reports
python3 -m evaluation.choice.summary evaluation/choice/byteoffset1.json evaluation/choice/byteoffset2.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 1 build/byteoffset1.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 2 build/byteoffset2.json
```

## Checked index offsets

A read such as `table[j - 1]` originally tested overflow of the
subtraction and then compared the result to capacity as an unsigned
word. When the final operation adds or subtracts a signed 8-bit
literal, even a wrapped result cannot pass that comparison. The
compiler now uses the existing unsigned guard for both failures on
eligible x86-64 reads. It requires the signed operation, the literal
encoding and the original overflow edge to the same error stub.

The [proof](../../proofs/CheckedChoice.lean) covers offsets from
−128 through 128, capacities through 2^29 and the subsequent checked
steps. The [tests](../../tests/checked_choice.py) exercise both signed
limits, all 256 signed byte literals, comparison reuse, intermediate
overflow and the order of observable effects. Stores still need both
checks because the right operand can have effects between them.

A broader pilot changed direct byte reads like `data[j - 1]` and
slowed the bigram comparison loop. The final version keeps the old
encoding for compact unit steps on byte indices. It accepts those
steps for words and can fold a literal offset on a computed index.
All earlier checked operations remain in place.

The original quorum shift matcher expected a separate overflow
branch at each source read. Updating its reference preserved the
whole-body check and emitted identical seven-voter loop and middle
executables. This integration followed timing. All 48 field binaries
were rebuilt and matched the measured hashes.

Three of 48 executables changed against 585afa0f. Coins shrank by 30
bytes, edit by 12 and window by six. The compiler grew by 80 bytes.
Pairs and palindromes are unchanged controls. The table shows the
median of 12 paired elapsed time ratios and the number below one.
Each cell lists the two sessions in order.

| Task | 256 inputs | Faster blocks | 4,096 inputs | Faster blocks |
| --- | ---: | ---: | ---: | ---: |
| coins | 0.959 / 0.976 | 10 / 10 | 0.908 / 0.894 | 12 / 12 |
| edit | 0.924 / 0.905 | 11 / 11 | 0.907 / 0.904 | 12 / 12 |
| window | 1.007 / 1.002 | 5 / 5 | 0.998 / 0.971 | 7 / 9 |
| pairs | 0.998 / 0.989 | 7 / 6 | 0.996 / 0.993 | 8 / 7 |
| palindromes | 1.016 / 1.018 | 4 / 5 | 1.013 / 0.999 | 3 / 6 |

At 4,096 inputs edit took 2.254 and 2.126 µs per input. GCC took
0.955 and 0.887 and Pomarlang 2.067 and 1.896. Coins took 0.309 and
0.297 against GCC at 0.238 and 0.230 and Pomarlang at 0.364 and
0.362. Window had slightly higher paired times at 256 inputs. Both
sessions recorded CPU pressure and throttling. Each has 480 measured
launches and 40 warmups. These selected programs do not establish
a speedup for the whole field. Source and token counts are unchanged.

Build the prior compiler at 585afa0f and set PRIOR to its absolute path.

```sh
make metal metal-cross build/kern-frame
PYTHONPATH=. python3 tests/checked_choice.py
python3 -m unittest evaluation.choice.test_reports
python3 -m evaluation.choice.summary evaluation/choice/index1.json evaluation/choice/index2.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 1 build/index1.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 2 build/index2.json
```

## Bounds across a single conditional assignment

An index checked before an if can still be valid after it. Save the six
entry bounds on the compiler stack. Restore them only when a local
assignment spans the entire emitted arm and there is no else. Discard
the destination bound on both outcomes. A condition can call a procedure
or change array contents, but cannot rebind another caller local. No
array value is cached. Neither path can introduce a new bound at the join.

The edit loop keeps its read guard and drops a redundant 13-byte column
check before the store. Six other binaries lose a six-byte overflow branch
on a unit step. The remaining 41 field binaries are identical. On this
build the compiler file grows by 16 bytes. The Lean entryBound theorem
models both outcomes for distinct slots. The differential tests include
index writes, narrower arrays, nested arms and else paths on native
x86-64 and emulated Arm64.

The table shows paired median new/prior wall ratios and faster blocks
out of 12, session one then two. The last two programs are unchanged
controls. Each session includes 864 measured launches and 72 warmups.
The summary also reports the third and tenth ordered ratios.

| Task | 256 inputs | Faster blocks | 4,096 inputs | Faster blocks |
| --- | ---: | ---: | ---: | ---: |
| balanced | 0.992 / 0.973 | 7 / 11 | 0.973 / 0.953 | 10 / 11 |
| edit | 0.961 / 0.965 | 9 / 9 | 0.953 / 0.959 | 10 / 12 |
| lis | 1.004 / 1.009 | 6 / 5 | 1.007 / 1.008 | 4 / 4 |
| maxsum | 0.985 / 1.016 | 9 / 4 | 0.974 / 0.953 | 9 / 10 |
| nonadjacent | 0.983 / 0.979 | 8 / 8 | 0.981 / 1.019 | 10 / 4 |
| rise | 0.996 / 1.008 | 7 / 4 | 0.984 / 0.978 | 10 / 7 |
| window | 0.952 / 0.999 | 10 / 6 | 1.007 / 0.978 | 6 / 7 |
| pairs | 0.968 / 0.997 | 7 / 7 | 0.988 / 1.034 | 7 / 4 |
| palindromes | 0.994 / 0.981 | 7 / 8 | 1.011 / 1.015 | 4 / 4 |

At 4,096 inputs edit used 2.121 and 2.072 µs per argument, behind GCC
at 0.891 and 0.902 and Pomarlang at 1.940 and 1.963. Edit improved in
22 of 24 paired blocks and balanced in 21. The paired LIS medians were
slightly higher at both sizes. The 4,096-input nonadjacent and window
ratios changed direction between sessions. Both sessions recorded CPU
and I/O pressure and throttling. The first recorded memory pressure too.
The controls moved by comparable amounts to several small changes.
These are local observations on selected workloads. Source costs are
unchanged. Build time, standalone startup and Go were not measured here.

Use the prior compiler from 5f53693d and set PRIOR to its absolute path.
The cross checks require qemu-aarch64-static.

```sh
make metal metal-cross build/kern-frame
PYTHONPATH=. python3 tests/checked_choice.py
python3 -m unittest evaluation.choice.test_reports
python3 -m evaluation.choice.summary evaluation/choice/entry1.json evaluation/choice/entry2.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 1 build/entry1.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 2 build/entry2.json
```

## Testing a power-of-two remainder for zero

For signed x86-64 task expressions such as `x % 8 != 0`, the optimized
compiler can test the low bits directly. This works for either sign of
the dividend and either sign of a literal divisor with magnitude 2^k,
1 through 31 for k. A tag records the end offset of the complete
18-byte bias, mask and correction sequence. Only an immediate equality
or inequality comparison against zero at that offset consumes the tag.
The dividend executes exactly once. Other comparisons retain the signed
remainder. Zero and minus one divisors keep their traps.

The [zeroMask theorem](../../proofs/LiteralRemainder.lean) relates
truncating remainder to the low 32 bits for both signs. The [tests](../../tests/literal_remainder.py)
cover 6,400 comparisons per profile including k = 32 as a fallback,
nonzero literals, negative residues, nested expressions and the signed
limits. They also check that an earlier output survives a failing
dividend or divisor.

Only Collatz and Luhn changed across the 48 frozen sources. Both lost
17 bytes. The compiler grew 56 bytes. Ratios below are median within-block
new/prior wall times with launch and I/O. Each session has 12 measured
blocks per task and size, 384 timed launches plus 32 warmups. Pairs and
palindromes are unchanged controls. The raw files retain every block.

| Task | 256 inputs | Faster blocks | 4,096 inputs | Faster blocks |
| --- | ---: | ---: | ---: | ---: |
| collatz | 0.903 / 0.900 | 11 / 11 | 0.767 / 0.771 | 12 / 12 |
| luhn | 0.974 / 1.007 | 8 / 5 | 0.977 / 0.953 | 8 / 9 |
| pairs | 0.996 / 0.982 | 8 / 8 | 0.998 / 1.010 | 6 / 5 |
| palindromes | 1.000 / 0.978 | 6 / 7 | 1.005 / 0.985 | 6 / 6 |

For Collatz at 4,096 inputs the third through tenth ordered ratios
spanned 0.744 to 0.779 and 0.756 to 0.800. Metal took 0.268 and 0.199
µs per input against GCC at 0.240 and 0.178 and Pomarlang at 0.294
and 0.219. Luhn took 0.228 and 0.198 against GCC at 0.218 and 0.199
and Pomarlang at 0.247 and 0.213. The smaller Luhn results are mixed.
Both sessions recorded CPU pressure and throttling, with I/O pressure
in the second. These two tasks give limited evidence about runtime.
Build time, standalone startup and Go were not measured. Source costs
are unchanged.

Build the prior compiler at 8bdc7171 and set PRIOR to its absolute path.

```sh
make metal build/kern-frame
PYTHONPATH=. python3 tests/literal_remainder.py
python3 -m unittest evaluation.choice.test_reports
python3 -m evaluation.choice.summary evaluation/choice/zero1.json evaluation/choice/zero2.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 1 build/zero1.json
nice -n 15 python3 -m evaluation.choice.run --cpu 10 --prior "$PRIOR" --session 2 build/zero2.json
```
