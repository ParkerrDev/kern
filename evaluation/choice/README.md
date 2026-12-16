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
