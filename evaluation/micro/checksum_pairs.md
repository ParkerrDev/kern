# Two words per x86-64 checksum iteration

Metal retired fewer user instructions in all seven builds and all seven launches. **Elapsed time is unresolved for all 14 jobs.** This compares two versions of Metal on one machine. It establishes no ranking against another language.

The [map column change](map_column.md) grew the executable. Every launch checks the whole image except its four-byte trailer, so even requests that skip the new code pay for its bytes. The previous [loop](checksum.md) spent six instructions per 16 bytes on CPUs with SSE4.2. The [paired loop](../../src/native.s) uses two dependent CRC32 instructions, one add and one branch. It still has a serial dependency. Moving the seed before the feature test lets both paths share it. On the hardware path the carry from the feature test supplies the extra subtraction in SBB. The fallback retains the bitwise algorithm.

For a checked length of n bytes the hardware path saves one instruction at entry and two per complete pair. A remainder of 8 to 15 bytes costs 21 extra instructions because eight byte iterations replace one word iteration. The net saving is `1 + 2 * (n // 16) - 21 * (n % 16 >= 8)`. Lengths 8 through 15 lose 20 instructions, 152 through 159 lose two, and 168 through 175 tie. Every length from 176 onward saves instructions.

Both measured cross compilers were 466,512 bytes. In all seven programs only the same 62-byte verifier region and the trailer could differ. QEMU single stepping counted 4,875 to 3,293 startup instructions for the scalar map and 5,109 to 3,445 for the batch map using empty requests. The corresponding savings of 1,582 and 1,664 match the formula. Whole-process counters below include the I/O runtime.

The [Lean model](../../proofs/Checksum.lean) proves the initial offset, carry test, both word addresses, tail conversion, termination test and byte progress assuming machine arithmetic and ordered endpoints. It does not prove the CRC instruction itself. [Guarded tests](../../tests/tails.py) compare 1,028 inputs against a bitwise reference on the host and on QEMU with SSE4.2 enabled and disabled. Startup tests cover valid and damaged images for all 16 remainders.

## Measurements

The [collector](checksum_pairs.py) builds the same sources with the previous and new cross compilers. Chain 0 is an identity function. Other sizes use the [dependency generator](../builds/scale.py) with argument -1, traversing every function. The [scalar map](kernels.kn) runs input 64 and the [batch map](bulk.py) runs tag-last from the [writer study](map_writer.py). Each timed compilation starts without an output file. Every build must reproduce its reference bytes, and every timed launch must return the full expected reply without diagnostics.

The [raw data](history/checksum_pairs.json) preserves the original label Slop for Metal. The archive contains 5,292 process times in nanoseconds, including 252 warmups. Each of two seeds schedules three warmup blocks followed by 60 measured blocks. Each block shuffles the 14 jobs. Each job runs all six orders of Metal, Prior and a byte-identical copy of Metal ten times per schedule. Filenames remain fixed across seeds. Whole-process time includes startup and exit. Input staging and reply checks are outside the interval. All timed programs use warm files and the same working directory per job.

The [replay](checksum_pair_results.py) computes geometric means of paired time ratios, Metal divided by Prior. Brackets show 95% percentile bootstrap intervals with Bonferroni adjustment across 28 comparisons per schedule, including duplicates. There are 10,000 draws, so each extreme tail depends on about nine draws. The analysis assumes independent blocks. Both schedules and both execution-order medians per schedule must agree. A separation of the duplicate in both schedules vetoes that job. No duplicate separated. Open means unresolved.

Instruction columns are ranges over four separate Linux perf readings per program, alternating forward and reverse order, with 168 measurements in total. Only the unmultiplexed user counter was accepted. A reduction requires both candidate ranges to overlap and lie below the prior range. These counts are descriptive.

| Job | Prior instructions | Metal instructions | Copy instructions | First time ratio | Second time ratio | Time |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| build/batch | 285,644 to 285,647 | 283,980 to 283,981 | 283,981 | 0.986 [0.876, 1.087] | 0.986 [0.955, 1.016] | open |
| build/chain0 | 4,194 to 4,195 | 4,150 to 4,151 | 4,150 to 4,151 | 1.016 [0.944, 1.164] | 1.003 [0.955, 1.049] | open |
| build/chain1000 | 8,545,823 to 8,545,827 | 8,543,637 to 8,543,638 | 8,543,636 to 8,543,640 | 1.008 [0.979, 1.056] | 1.021 [0.999, 1.047] | open |
| build/chain10000 | 90,093,030 to 90,093,035 | 90,071,520 to 90,071,521 | 90,071,521 to 90,071,526 | 0.999 [0.973, 1.030] | 0.996 [0.974, 1.013] | open |
| build/chain100000 | 947,488,749 to 947,488,758 | 947,274,232 to 947,274,268 | 947,274,234 to 947,274,242 | 0.985 [0.939, 1.020] | 1.002 [0.986, 1.020] | open |
| build/chain8191 | 73,842,132 to 73,842,136 | 73,824,500 to 73,824,504 | 73,824,502 to 73,824,506 | 1.000 [0.988, 1.012] | 1.004 [0.986, 1.023] | open |
| build/scalar | 321,208 to 321,210 | 319,626 to 319,628 | 319,626 to 319,628 | 1.009 [0.948, 1.137] | 1.007 [0.981, 1.036] | open |
| run/batch | 3,737,947 to 3,737,948 | 3,736,274 to 3,736,276 | 3,736,274 to 3,736,275 | 1.000 [0.965, 1.035] | 0.982 [0.949, 1.029] | open |
| run/chain0 | 293 | 249 | 249 | 0.983 [0.772, 1.271] | 0.931 [0.772, 1.031] | open |
| run/chain1000 | 9,765 | 7,577 | 7,577 | 0.986 [0.723, 1.283] | 1.011 [0.765, 1.311] | open |
| run/chain10000 | 94,940 to 94,941 | 73,429 to 73,431 | 73,430 to 73,431 | 1.007 [0.818, 1.216] | 0.994 [0.787, 1.216] | open |
| run/chain100000 | 946,774 to 946,776 | 732,253 to 732,258 | 732,252 to 732,258 | 0.994 [0.951, 1.025] | 0.998 [0.958, 1.035] | open |
| run/chain8191 | 77,822 to 77,824 | 60,191 to 60,193 | 60,191 | 0.898 [0.714, 1.037] | 0.952 [0.814, 1.028] | open |
| run/scalar | 39,535,020 to 39,535,023 | 39,533,431 to 39,533,434 | 39,533,431 to 39,533,433 | 1.004 [0.977, 1.028] | 0.992 [0.961, 1.020] | open |

CPU 10 ran on AC power with the performance profile. The two schedules and counter pass recorded 25, 24 and 7 host samples. Median CPU use was 11.0%, 9.1% and 14.0%, with RAM use near 38%. CPU throttle counters increased throughout. Both timing schedules observed GPU throttling and the first also reported I/O pressure. Process and GPU coverage were partial. Energy counters and wall power were unavailable. These samples cannot rule out interference.

## Reproduction

Use the revision introducing this study. Set `prior`, `candidate` and `work` to three new absolute directories on disk. Both compilers use the measured base so later CLI changes do not enter the comparison. Linux x86-64, GNU binutils and QEMU user emulation are required for tracing.

```sh
python3 -m evaluation.micro.checksum_pair_results
python3 -m unittest evaluation.micro.test_checksum_pairs
mkdir "$prior" "$candidate"
git archive 9022638 src native Makefile | tar -C "$prior" -xf -
git archive 9022638 src native Makefile | tar -C "$candidate" -xf -
cp src/native.s src/crc.inc "$candidate/src/"
make -j1 -C "$prior" metallang-cross
make -j1 -C "$candidate" metallang-cross
python3 -m evaluation.micro.checksum_pair_results --prior "$prior/metallang-cross" --candidate "$candidate/metallang-cross" --work "$work"
```

The replay strips compiler debug records containing build paths and checks complete program bytes. For fresh timings, use a new work directory and append `--collect 10` to the last command with an available CPU, another CPU for observation and permission to read perf counters. Replay that run with `--report "$work/measurements.json"`.
