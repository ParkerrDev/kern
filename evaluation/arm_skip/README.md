# Counting instructions for column searches on Arm64

The [AArch64 helper](../../native/task/arm.s) locates a byte after
skipping a specified number of matches. The previous loop inspected
one byte per iteration. Metal now counts matches in groups of 64 and
16 bytes before selecting a position in a mask. See the
[algorithm and proof limits](../../docs/fields.md#arm64-column-search).

The [25 cases](counts.csv) count guest instructions inside that helper.
The new version executed fewer instructions in 19 cases, more in four
and the same number in two. Counts include validation and return.
They exclude the caller, runtime startup, input and output.

| Search | Bytes | Previous | New |
| --- | ---: | ---: | ---: |
| Start of column 64 | 220 | 1,437 | 154 |
| Start of column 97 | 338 | 2,211 | 154 |
| Start of column 257 | 1,127 | 7,271 | 419 |
| Miss with 57 matches to skip | 4,096 | 24,589 | 1,303 |
| Last of 4,096 matches | 4,096 | 32,777 | 1,409 |
| First byte matches | 1,024 | 17 | 31 |
| Second byte matches after one skip | 1,024 | 25 | 40 |
| Last byte matches | 15 | 101 | 103 |
| Only byte matches | 1 | 17 | 19 |

The empty slice and a skip equal to the length each took 13 instructions
in both builds. A positive skip smaller than the length still has to
check where the matches occur. The helper grew from 100 to 336 bytes.
The complete Arm64 executable grew from 56,936 to 57,172 bytes.

## Scope

The column cases use the first row of each [previous study input](../cli/sparse_fields.py)
with its final newline removed. Each lookup starts at offset 13 and
skips the column number minus two matches. The separate end-to-end
check runs the original 12 commands over 113 rows each, then nine
more projections, sums and filters over widths 73, 129 and 513.
All 42 invocations across both binaries matched the Python oracle's
complete output hashes and line counts under the Cortex-A53 CPU model.

These cases informed the implementation. An earlier version cleared
one bit for every skipped match after the group loop. It used 390
instructions to select the last byte of a full 64-hit block and 29
for a first-byte hit. Counting each remaining vector with a positive
skip reduced the former to 149 and raised the latter to 31. The
[archived counts](counts.csv) compare the published versions only.

QEMU reports guest instructions. Loads, branches and vector reductions
can cost different numbers of cycles on real hardware. This local,
unscored check measures neither latency nor energy. The host observer
reported I/O pressure and an increase in a CPU throttling counter during
the short trace run. Native Arm64 timing and a matched Blood comparison
on that platform remain open.

## Reproduce

Use this study's revision on Linux with the [cross-build tools](../../native/aarch64/README.md),
LLD, Python and QEMU. This run used qemu-aarch64-static 11.1.4 with raw
`OBJD-T` translation logs. A build that disassembles to text will fail
the encoding check.

```sh
base=09f6aec31fcd485b1d4d09c33910fb51e5653308
f=build/arm-skip-base
mkdir -p "$f"
git archive "$base" Makefile src native utilities/lfields.kn | tar -xf - -C "$f"
make -j1 -C "$f" build/lfields.arm
make -j1 build/lfields.arm
python3 -B -m evaluation.arm_skip.count "$f/build/lfields.arm" build/lfields.arm
python3 -B -m unittest evaluation.arm_skip.test_count
```

The [driver](count.py) pins each ELF digest and checks the helper
bytes at the recorded offset. It links those bytes into a small
[assembly caller](entry.s) with a fixed address, then runs QEMU with
one instruction per translation block and chaining disabled. It
checks the returned offset, filters execution to the helper, compares
translated instruction bytes with the extracted code, checks entry
and return, and reconstructs the CSV. The [reader tests](test_count.py)
reject altered encodings, missing or repeated entry and return,
out-of-range addresses and unrecognized binaries.
