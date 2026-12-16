# Shorter x86-64 masks in optimized Metal Lang tasks

Five of six utility binaries shrank when built with `--opt`. The sixth stayed the same size. None of the six paired compiler timings established a speed change. These are local size and build measurements. Application runtime remains unmeasured for this compiler change.

## From the placement expression to machine code

The [window placement experiment](window_padding_results.md) uses `bit(start,48)`. With the input already in RAX, Metal Lang used six bytes, `48 25 30 00 00 00`. GCC 16.2.1 and Clang 23.1.5 both encoded the mask in three bytes, `83 e0 30`, when compiling the equivalent C expression at `-O3`. Both compilers also used zero-extending moves for 255 and 65535. This inspection compares individual instructions. Argument registers and the surrounding code differ.

A write to EAX clears the high half of RAX. This preserves the result when the original mask clears those bits. An immediate byte in an AND instruction is sign extended. An 8-bit encoding of 128 would keep unwanted bits. The [emitter](../../src/task_word.s) requires the complete saved-left and literal-right sequence after type checking. It preserves the existing single-bit test path and only changes optimized x86-64 tasks.

| Literal carried by the original signed 32-bit immediate | Instruction | Bytes |
| --- | --- | ---: |
| 0 | `xor eax,eax` | 2 |
| 1 through 127 | `and eax,imm8` | 3 |
| 255 or 65535 | `movzx eax,al` or `movzx eax,ax` | 3 |
| Other positives through 2147483647 | `and eax,imm32` | 5 |
| -128 through -1 | `and rax,imm8` | 4 |
| Other negatives | `and rax,imm32` | 6 |

The [six Lean theorems](../../proofs/MaskImmediate.lean) prove the 64-bit values for the selected encodings. They do not prove the matcher or preservation of observable effects. The [execution checks](../../tests/literal_masks.py) cover negative values, high bits, mask boundaries and calls that emit a byte. A zero mask must still evaluate the left expression once and must propagate division, overflow and shift failures. The tests compare the frame, default and optimized profiles and check the mask next to the function epilogue.

## Executable bytes

The [size comparison](mask_sizes.py) compiled each utility with both compilers, with and without `--opt`, and audited every image. All six binaries matched byte for byte without optimization. The table compares optimized builds for all six utilities regardless of their usual Makefile settings.

| Utility | Original bytes | Adjusted bytes | Change |
| --- | ---: | ---: | ---: |
| lgrep | 126,699 | 126,587 | -112 |
| ljson | 59,431 | 59,419 | -12 |
| lfields | 35,396 | 35,388 | -8 |
| lls | 16,716 | 16,696 | -20 |
| lfind | 47,064 | 47,064 | 0 |
| ldu | 14,320 | 14,316 | -4 |

Instruction savings do not guarantee file savings. In the padded Metal Lang program the shorter instruction left the file at 14,506 bytes. All 200 packets from the placement run returned the same replies before and after the compiler change. The original program without the placement change remained byte-identical. The published timings still refer to the original pinned binaries.

The compiler grew from 406,104 to 406,136 bytes in the same directory. The `.text` section grew from 218,718 to 218,850 bytes. Debug paths affect file size. These compiler costs are separate from application sizes.

## Compiler time

The [runner](mask_builds.py) timed a fresh compiler process for each optimized build. The timer includes launch, parsing, code emission, writing a new executable and exit. It excludes removing the previous output and checking the new executable digest. Each schedule used four warmups and 240 measured pairs per utility, shuffled across utilities. Each compiler went first 120 times per utility per measured schedule. All 5,856 outputs matched the corresponding preflight hash.

Each ratio is the geometric mean of adjusted time divided by original time. Limits use the existing [paired estimator](two_fields.py) with simultaneous 95% intervals over the six utilities within each schedule. Both order medians and both schedules' intervals must agree strictly on direction. Open results include ties and are insufficient to establish equivalence.

| Utility | Adjusted / original, schedule 1 | Schedule 2 | Decision |
| --- | ---: | ---: | --- |
| lgrep | 0.9920 [0.9478, 1.0309] | 0.9969 [0.9811, 1.0098] | open |
| ljson | 1.0121 [0.9720, 1.0570] | 0.9943 [0.9770, 1.0061] | open |
| lfields | 1.0111 [0.9722, 1.0515] | 0.9942 [0.9751, 1.0079] | open |
| lls | 1.0137 [0.9699, 1.0647] | 1.0014 [0.9752, 1.0276] | open |
| lfind | 0.9849 [0.9497, 1.0153] | 1.0019 [0.9867, 1.0174] | open |
| ldu | 0.9865 [0.9389, 1.0328] | 0.9931 [0.9611, 1.0197] | open |

Both schedules ran on CPU 10 with CPU 6 observing, AC power, the performance profile and low priority. The observer took nine and eight samples. Both schedules reported CPU pressure and increases in throttling counters. Other verification tasks ran during collection. The [archive](history/mask_builds.xz) includes the paired observations, order, tool and source hashes, host ranges and missing counters. This comparison carries no independent acceptance score.

## Reproduce

Replay or inspect the archived comparison with Python and NumPy.

```sh
python3 -B -m evaluation.micro.mask_builds
python3 -B -m unittest evaluation.micro.test_mask_builds
make -j1 metallang build/kern-frame
PYTHONPATH=.:tests python3 -B tests/literal_masks.py
```

For a fresh run, use the revision containing this change and the earlier compiler from `8c45bc9`. Use the same assembler and linker on Linux x86-64, choose an allowed CPU for `CPU` and leave a second CPU for the observer. The runner checks compiler hashes after removing debug information and times the unstripped files.

```sh
set -eu
work=$(mktemp -d "$HOME/.cache/masks.XXXXXXXX")
mkdir "$work/original" "$work/tmp"
export TMPDIR="$work/tmp" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
git archive 8c45bc9 | tar -C "$work/original" -xf -
make -C "$work/original" -j1 slop
make -j1 slop
python3 -B -m evaluation.micro.mask_sizes "$work/original/slop" ./slop
python3 -B -m evaluation.micro.mask_builds --collect "$work/run" "$work/original/slop" ./slop --cpu "$CPU"
```
