# Checked conditional counts on x86-64

For a guarded update such as `if a == b { diag -= 1; }`, the optimized
backend now subtracts the Boolean directly from the destination register.
The previous sequence negated the Boolean, added the destination and
copied the result back. Increments also avoid the copy. The condition
still runs in full. Signed overflow goes straight to the same task
failure path. No successful continuation can observe a wrapped count.
The compiler still drops the destination's range fact at the join.

[LoopRegisters](../../proofs/LoopRegisters.lean) proves the successful
register state and the failure outcome given a Boolean. The
[differential checks](../../tests/loop_registers.py) cover all six
eligible destinations, both directions, false guards, signed endpoints
and condition failures. The [byte count matcher](../../src/task_vector.s)
requires the shorter add with its exact destination and all four trap
targets. Its [tests](../../tests/byte_count.py) check SIMD selection,
register permutations, fallback and rejection of subtraction.
The proofs do not certify the assembler or instruction decoder.

## Paired observations

The [runner](count.py) checked all 48 [renewal](README.md) Metal sources
against the archived hashes before each session. Ordinary images and
maps were identical. These four optimized images changed. Timings use
the **original field inputs**, including the 4,096-input volume
schedule, to keep the matched four-way trial protocol. Correctness
checks also include the 40 fresh cases per task. Keep these measurements
separate from the six-way fresh-input results.

Each pair is session one / session two. Ratios are the median of 12
within-block wall times divided by the prior compiler's time. Smaller
than one favors the new compiler. Wins are strict across 24 blocks.

| Task | Bytes before / after | 256 ratio | Wins | 4,096 ratio | Wins |
| --- | ---: | ---: | ---: | ---: | ---: |
| Factors | 1,983 / 1,980 | 0.962 / 1.038 | 12 | 0.961 / 1.027 | 12 |
| Pairs | 1,708 / 1,705 | 1.010 / 0.991 | 13 | 1.013 / 0.993 | 12 |
| Increasing subsequence | 1,446 / 1,443 | 0.998 / 0.973 | 15 | 0.997 / 0.995 | 14 |
| Edit distance | 1,689 / 1,679 | 0.970 / 0.986 | 16 | 0.944 / 0.941 | 19 |

At 4,096 inputs edit distance had the clearest reduction, 5.6% and
5.9%. The second through eleventh observed ratios were 0.855 to 1.0004
and 0.870 to 1.043. The other three workloads show small or inconsistent
timing differences. All four images are smaller.

| Task | Source tokens Metal / C / Go | Metal / GCC at 4,096 | Metal / Go at 4,096 |
| --- | ---: | ---: | ---: |
| Factors | 158 / 161 / 136 | 0.827 / 0.810 | 0.609 / 0.592 |
| Pairs | 142 / 148 / 117 | 0.736 / 0.705 | 0.322 / 0.319 |
| Increasing subsequence | 154 / 162 / 129 | 0.938 / 0.932 | 0.695 / 0.682 |
| Edit distance | 277 / 287 / 241 | 1.622 / 1.606 | 1.029 / 1.035 |

Edit distance still lost all 24 large blocks to GCC and 17 to Go.
At 256 inputs its ratios against GCC were 1.090 and 1.053. Both
compilers used the same Metal files. Counts use o200k_base on complete
sources and exclude development effort. No claim extends to other
programs, input distributions or hosts.

Both sessions recorded CPU pressure and increased throttle counters.
The first also recorded I/O pressure. The second included large outliers
on factors at 256 inputs. No outliers were removed. The [first](count1.json)
and [second](count2.json) archives include one excluded warmup per phase,
then eight builds, 12 empty launches, 24 single arguments and 12 batches
at each size per program. Builds use warm caches. These are local
observations with no independent score.

## Replay

Use the [same tools](README.md#reproduction), with the prior compiler
built at 98b64991 and the new one at this change. Keep private host logs
outside the source tree. Choose an available logical CPU.

```sh
make metal metal-cross build/kern-frame
python3 tests/loop_registers.py
python3 tests/byte_count.py
.venv/bin/python -m unittest evaluation.renewal.test_count
for session in 1 2; do
  nice -n 15 .venv/bin/python -m evaluation.renewal.count --cpu 10 --prior build/prior --session "$session" "build/count$session.json"
done
```
