# Fewer instructions for x86-64 startup and sealing

Metal Lang used fewer user instructions for all seven builds and all seven whole-program runs in this local comparison. On the 100,000-function chain the process used about **18.5% fewer instructions**. Building it used about **0.022% fewer**. All seven executables kept their original sizes. **No elapsed-time comparison resolved in both schedules.** This study compares two Metal Lang revisions and grants no acceptance or cross-language credit.

## From emitted bytes to cost

The [map writer study](map_writer.md) found 76 extra instructions on every unrelated input after adding 152 bytes to the executable. The old [startup verifier](../../src/native.s) checks the complete image except the trailing checksum. Its hardware loop runs a CRC32C instruction, advances the cursor, decrements a counter and branches. The compiler uses the same loop when sealing the output and auditing a file. Neither C nor Rust comparison binaries from the map study perform this Metal Lang integrity check. Removing verification would change the contract.

On a CPU with SSE4.2 the new loop maintains a single offset from the fixed end. Before the add it holds the unsigned 64-bit representation of minus one minus the remaining length. Adding eight sets carry exactly when fewer than eight bytes remain. Otherwise the word at the end address plus the new offset minus seven is in range. After carry, subtracting seven gives the negative byte count. Incrementing the offset after each byte terminates at zero. The cursor is restored to the end. The portable bitwise fallback and the CPU dispatch are unchanged.

With W complete words and T remaining bytes, the hardware path saves W + 2T - 2 instructions. In particular, buffers shorter than two bytes incur overhead or break even. For a one-byte buffer the model predicts a tie. Empty input costs two extra instructions. A prototype using a separate register grew the code by one byte per copy. Reusing the cursor keeps all three copies at their original size, including the two placed in generated code. The measured x86-64 programs differ only within a 41-byte span of the verifier and the trailing checksum. This change leaves the serial dependency between CRC operations in place.

The [six Lean proofs](../../proofs/Checksum.lean) cover initialization, carry, word and byte addresses, progress and conversion to the tail offset. They assume ordered endpoints, the stated unsigned arithmetic and faithful machine instructions. They do not establish CRC polynomial equivalence or machine-code correctness. The [guarded comparison](../../tests/checksum.c) links the actual compiler routine and checks both page boundaries with a read-only page, using an independent bitwise reference. The [tests](../../tests/tails.py) run 1,028 cases each natively and under QEMU with SSE4.2 on and off. They also test execution and rejection of damaged files across all eight tail lengths.

## Measurements

The [collector](checksum.py) builds the same sources with the previous and new cross compilers. Chain 0 is an identity function. Other sizes use the [dependency generator](../builds/scale.py) with argument -1, traversing every function. An initial one-run instruction pilot used the identity and the 1,000, 10,000 and 100,000 function chains. The 8,191-function input and both map programs were held out of that pilot. The [scalar map](kernels.kn) runs input 64 and the [batch map](bulk.py) runs tag-last from the [writer study](map_writer.py). Each timed compilation starts without an output file. Every build must reproduce its reference bytes, and every timed launch must return the full expected reply without diagnostics.

The [raw data](history/checksum.json) retains the collector hash from measurement. Replay restores its one extra trailing newline before checking that hash. The archive contains 5,292 process times in nanoseconds, including 252 warmups. Each of two seeds schedules three warmup blocks followed by 60 measured blocks. Each block shuffles the 14 jobs. Each job runs all six orders of Metal Lang, Prior and a byte-identical copy of Metal Lang ten times per schedule. Filenames remain fixed across seeds. Whole-process time includes startup and exit. Input staging and reply checks are outside the interval. All timed programs use warm files and the same working directory per job.

The [replay](checksum_results.py) computes geometric means of paired time ratios, Metal Lang divided by Prior. Brackets show 95% percentile bootstrap intervals with Bonferroni adjustment across 28 comparisons per schedule, including duplicates. There are 10,000 draws, so each extreme tail depends on about nine draws. The analysis assumes independent blocks. Both schedules and both execution-order medians per schedule must agree. A separation of the duplicate in both schedules vetoes that job. No duplicate separated. Open means unresolved.

Instruction columns are ranges over four separate Linux perf readings per program, alternating forward and reverse order, with 168 measurements in total. Only the unmultiplexed user counter was accepted. A reduction requires both candidate ranges to overlap and lie below the prior range. These counts are descriptive.

| Job | Prior instructions | Slop instructions | Copy instructions | First time ratio | Second time ratio | Time |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| build/batch | 329,917 to 329,918 | 328,308 to 328,309 | 328,308 to 328,309 | 0.992 [0.858, 1.145] | 1.009 [0.976, 1.044] | open |
| build/chain0 | 4,492 to 4,493 | 4,421 to 4,422 | 4,421 | 0.943 [0.814, 1.043] | 0.973 [0.888, 1.041] | open |
| build/chain1000 | 8,862,654 to 8,862,655 | 8,860,432 to 8,860,435 | 8,860,432 to 8,860,434 | 1.008 [0.980, 1.067] | 1.004 [0.930, 1.105] | open |
| build/chain10000 | 93,443,940 to 93,443,946 | 93,422,425 to 93,422,430 | 93,422,426 to 93,422,429 | 0.994 [0.978, 1.009] | 1.000 [0.953, 1.039] | open |
| build/chain100000 | 982,620,653 to 982,620,670 | 982,406,141 to 982,406,150 | 982,406,132 to 982,406,258 | 0.992 [0.968, 1.018] | 1.003 [0.983, 1.024] | open |
| build/chain8191 | 76,588,581 to 76,588,583 | 76,570,939 to 76,570,944 | 76,570,939 to 76,570,944 | 0.987 [0.966, 1.005] | 0.994 [0.949, 1.027] | open |
| build/scalar | 369,832 to 369,833 | 368,260 to 368,261 | 368,260 to 368,261 | 0.998 [0.973, 1.022] | 1.005 [0.926, 1.106] | open |
| run/batch | 6,552,242 to 6,552,244 | 6,550,624 to 6,550,626 | 6,550,623 to 6,550,626 | 1.020 [0.945, 1.143] | 0.983 [0.929, 1.014] | open |
| run/chain0 | 364 | 293 | 293 | 1.153 [0.999, 1.435] | 1.058 [0.836, 1.360] | open |
| run/chain1000 | 11,986 | 9,765 | 9,765 | 0.979 [0.802, 1.201] | 1.023 [0.858, 1.206] | open |
| run/chain10000 | 116,456 to 116,457 | 94,941 to 94,942 | 94,940 to 94,942 | 1.094 [0.890, 1.380] | 0.892 [0.705, 1.059] | open |
| run/chain100000 | 1,161,288 to 1,161,292 | 946,770 to 946,775 | 946,774 to 946,775 | 0.961 [0.866, 1.019] | 1.019 [0.981, 1.086] | open |
| run/chain8191 | 95,462 to 95,463 | 77,822 to 77,824 | 77,822 to 77,824 | 0.998 [0.812, 1.236] | 1.031 [0.939, 1.229] | open |
| run/scalar | 69,069,848 to 69,069,850 | 69,068,263 to 69,068,267 | 69,068,265 to 69,068,268 | 0.994 [0.963, 1.020] | 0.987 [0.948, 1.010] | open |

The [single-step check](checksum_results.py) uses an empty request to isolate startup in the same map executables. It counted 6,336 versus 4,764 instructions on scalar startup and 6,484 versus 4,875 on batch startup. The reductions of 1,572 and 1,609 agree with the loop model. The native full map runs saved 1,581 to 1,587 and 1,616 to 1,620 instructions respectively. The additional difference is unexplained and excluded from the loop claim.

Both timing runs and the separate counter pass used logical CPU 10 on AC power in the performance profile. Local verification overlapped on CPU 6. The three captures recorded 27, 26 and 6 host observations. Median system CPU use ranged from 11.3% to 11.6% and RAM use from 37.1% to 37.6%. All had CPU pressure and increasing throttle counters. Energy counters were absent or restricted, GPU and process coverage was partial, short processes could escape observation and no wall meter was available. No measured blocks were discarded. Memory, power, native Arm performance and independent replication remain open.

## Reproduction

Use the revision introducing this study. From the repository root, replay the raw data and the [independent checks](test_checksum.py) with Python. Use Linux x86-64, GNU binutils and QEMU user emulation for the build and trace checks. Set `prior` and `work` to new absolute directories on disk.

```sh
python3 -m evaluation.micro.checksum_results
python3 -m unittest evaluation.micro.test_checksum
mkdir "$prior"
git archive 768c390 src native Makefile | tar -C "$prior" -xf -
make -j1 -C "$prior" slop-cross
make -j1 slop-cross
python3 -m evaluation.micro.checksum_results --prior "$prior/slop-cross" --candidate "$PWD/slop-cross" --work "$work"
```

The build comparison strips compiler debug records that include the build directory. All emitted programs must match in full. To collect new measurements, use a fresh work directory and append `--collect 10` to the last command, choosing an available CPU and leaving another for the observer. The user account needs permission for perf instruction counters. Host traces stay local. Replay a new run with `--report "$work/measurements.json"`.
