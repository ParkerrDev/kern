# Halving and checked multiplication in two recurrences

Across 96 paired launches of 4,096 distinct integers, the new compiler
reduced Collatz time in 72. The median savings were 3.9% and 3.8% in
the two sessions. GCC still led on these inputs. Modular exponentiation
had a smaller executable and an inconclusive time change against the
previous compiler. This study covers the only two changed programs in
a scan of the 48 [renewal sources](README.md) against 89d6aa66.

## Checked operations

On optimized x86-64, both changes require a complete signed assignment
to the same promoted register that supplied the input.

* For `x /= 2`, CQO produces zero or minus one from the sign of x.
  Subtracting that word from x before an arithmetic shift rounds
  negative odd inputs toward zero. This works even for the minimum
  signed value. A broader pilot changed the layout of unrelated loops
  and slowed the common-substring program. The shipped rule leaves
  frame parameters, remainders and other divisors alone.
* For `x = x*k + b`, both constants must be positive signed bytes
  and k must be at least two. The compiler checks both original trap
  targets. It retains the multiplication overflow branch. If b fits
  in `INT64_MAX % k`, even the largest representable multiple of k
  leaves room for the addition. For example, three times x can safely
  add one after a successful product. Seven times x can equal the
  signed maximum and still needs both checks.

The [Lean model](../../proofs/Rotation.lean) proves the arithmetic.
[Emitter tests](../../tests/rotation.py) check all ten register slots,
the boundaries of the allowed offsets, unchanged traps and source-map
behavior. The proof assumes the matched instruction meanings. It does
not verify the compiler binary.

## Distinct inputs

Each block samples 256 or 4,096 different integers from 1 through 20,000.
It excludes both the original field and renewal timing inputs. This
leaves 19,920 values for Collatz and 19,990 for modular exponentiation,
whose earlier input sets extend to 99,999,999. Blocks may overlap.
The earlier correctness tests cover Collatz throughout this range.

Each cell gives session one / session two. Values are median paired
wall times divided by the named peer's time. Lower favors current Metal.
Each session used 48 measured blocks after one warmup per task and size,
with the four programs equally represented in each launch position.

| Task | Inputs | Prior Metal | GCC | Go |
| --- | ---: | ---: | ---: | ---: |
| Collatz | 256 | 0.990 / 0.976 | 0.631 / 0.629 | 0.328 / 0.317 |
| Collatz | 4,096 | 0.961 / 0.962 | 1.074 / 1.066 | 0.732 / 0.753 |
| Modular power | 256 | 0.976 / 0.979 | 0.591 / 0.600 | 0.305 / 0.308 |
| Modular power | 4,096 | 1.001 / 0.973 | 0.957 / 0.941 | 0.657 / 0.665 |

At 4,096 inputs the 17th to 32nd ordered ratios against prior Metal
were 0.924 to 0.983 and 0.944 to 0.989 for Collatz, and 0.977 to 1.022
and 0.955 to 1.005 for modular power. Against GCC, Metal won 14 of
96 Collatz pairs and 75 of 96 modular power pairs. Against Go it won all
96 pairs on each task. These are descriptive ranges from one host.

## Original field inputs

The initial five phases use the original field schedule, including
repeated values at 4,096 inputs. Collatz ratios against GCC shifted to
0.993 and 1.010, with 13 of 24 pairs favoring Metal. Modular power
ratios were 0.910 and 0.927, with all 24 favoring Metal. The table gives
medians, with wall milliseconds per build, microseconds per empty and
single launch, and microseconds per input for both batches. Tokens use
o200k_base on the complete files. Sources match the renewal hashes.

| Task and tool | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Collatz Metal | 137 | 1,765 | 0.237 / 0.244 | 144.904 / 136.488 | 145.288 / 141.999 | 0.737 / 0.731 | 0.192 / 0.189 |
| Collatz prior | 137 | 1,786 | 0.235 / 0.252 | 141.864 / 136.044 | 146.981 / 139.429 | 0.753 / 0.738 | 0.203 / 0.198 |
| Collatz C | 139 | 16,024 | 26.732 / 26.657 | 277.868 / 274.063 | 273.227 / 266.436 | 1.208 / 1.226 | 0.190 / 0.190 |
| Collatz Go | 119 | 2,395,428 | 87.592 / 87.058 | 534.814 / 548.964 | 538.918 / 529.486 | 2.397 / 2.294 | 0.287 / 0.294 |
| Modular power Metal | 145 | 1,896 | 0.236 / 0.298 | 137.454 / 185.556 | 142.435 / 172.695 | 0.721 / 0.895 | 0.192 / 0.211 |
| Modular power prior | 145 | 1,904 | 0.231 / 0.308 | 143.781 / 189.673 | 139.175 / 178.506 | 0.734 / 0.903 | 0.196 / 0.213 |
| Modular power C | 153 | 16,024 | 27.659 / 35.157 | 282.611 / 363.669 | 275.300 / 341.121 | 1.238 / 1.508 | 0.209 / 0.229 |
| Modular power Go | 132 | 2,395,500 | 87.258 / 107.142 | 573.634 / 694.689 | 536.322 / 641.026 | 2.344 / 2.713 | 0.301 / 0.321 |

Both runs recorded CPU pressure, increasing throttle counters and I/O
pressure. The second also recorded GPU throttling. No independent
acceptance run or Arm64 timing was performed.

## Replay

[Session one](updates1.json.gz) and [session two](updates2.json.gz)
retain every measured block, warmup, reply and image hash. Use the
[renewal environment](README.md) with PRIOR pointing to a compiler
built at 89d6aa66.

```sh
PYTHONPATH=. python3 tests/rotation.py
python3 -m evaluation.renewal.check
python3 -m unittest evaluation.renewal.test_direct
python3 -m evaluation.renewal.direct_summary --study updates
for session in 1 2; do
    nice -n 15 python3 -m evaluation.renewal.direct --study updates \
        --cpu 10 --prior "$PRIOR" --session "$session" "build/updates$session.json.gz"
done
```
