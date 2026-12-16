# Checked conditional updates

On optimized x86-64, a conditional count or sign change can consume
a comparison between two promoted registers or one register and a
signed byte constant. Clearing EAX before the comparison lets SETcc
write AL directly. This saves a register copy and a zero extension.
Other conditions keep their original evaluation.

For a single checked `x = -x`, the compiler checks the read, negation,
overflow target and write to the same promoted register. It turns the
Boolean into a mask m of zero or minus one and computes
`(x XOR m) - m` with a signed overflow exit. The minimum signed word
survives a false condition and traps on a true condition.
[LoopRegisters](../../proofs/LoopRegisters.lean) proves that arithmetic
identity. The emitter and machine execution remain trusted.
[Target tests](../../tests/loop_registers.py) exercise register pairs,
overflow, fallback and source lines. The tests also exposed a lost
assignment line in Arm64 conditional counts. Moving the row back twelve
bytes keeps it on the replacement instruction without changing Arm64 code.

Eight of 144 optimized field, compact and renewal builds changed, each
four bytes smaller. The [signed CSV counter](csv/fast.kn) saves eight
bytes. The study uses that same source on both compilers, the renewal
versions of factors and LIS, and compact Metal with field C and Go for
balanced and bigrams. These are selected workloads. The archived
six-language results remain unchanged.

## Field schedule

Each pair gives medians from [session one](flags1.json.gz) and
[session two](flags2.json.gz). Prior is c33ff59a. Build uses warm
caches and milliseconds. Empty and single are microseconds per command.
Batch columns are microseconds per input including launch and output.
Tokens count complete source files with o200k_base. They exclude the
work to develop, verify and tune each solution.

| Task | Tool | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| factors | Prior | 158 | 1980 | 0.258 / 0.241 | 160.431 / 141.803 | 167.798 / 144.201 | 0.851 / 0.707 | 0.217 / 0.186 |
| factors | Metal | 158 | 1976 | 0.254 / 0.228 | 168.270 / 142.195 | 162.715 / 145.169 | 0.844 / 0.716 | 0.215 / 0.181 |
| factors | GCC | 161 | 16024 | 31.129 / 26.754 | 305.899 / 283.093 | 317.563 / 278.285 | 1.450 / 1.251 | 0.256 / 0.218 |
| factors | Go | 136 | 2395484 | 95.810 / 87.248 | 661.269 / 552.599 | 644.751 / 549.785 | 2.842 / 2.454 | 0.377 / 0.312 |
| lis | Prior | 154 | 1443 | 0.289 / 0.240 | 169.152 / 171.038 | 178.389 / 144.214 | 0.837 / 0.688 | 0.218 / 0.184 |
| lis | Metal | 154 | 1439 | 0.271 / 0.231 | 166.914 / 139.612 | 176.260 / 147.712 | 0.814 / 0.718 | 0.211 / 0.182 |
| lis | GCC | 162 | 16016 | 29.663 / 25.619 | 320.829 / 266.782 | 332.361 / 280.032 | 1.430 / 1.220 | 0.231 / 0.198 |
| lis | Go | 129 | 2393070 | 96.947 / 84.253 | 645.952 / 568.162 | 699.135 / 556.827 | 2.687 / 2.308 | 0.334 / 0.285 |
| balanced | Prior | 156 | 1426 | 0.275 / 0.265 | 157.381 / 150.753 | 163.538 / 136.894 | 1.470 / 1.303 | 0.867 / 0.805 |
| balanced | Metal | 156 | 1422 | 0.268 / 0.258 | 156.352 / 154.688 | 164.273 / 137.228 | 1.342 / 1.201 | 0.784 / 0.713 |
| balanced | GCC | 162 | 16016 | 29.967 / 29.407 | 308.288 / 303.156 | 312.229 / 273.497 | 1.579 / 1.466 | 0.560 / 0.475 |
| balanced | Go | 128 | 2393126 | 91.286 / 93.717 | 591.432 / 628.773 | 600.537 / 530.207 | 3.026 / 2.796 | 0.785 / 0.695 |
| bigrams | Prior | 164 | 1569 | 0.282 / 0.249 | 152.803 / 140.463 | 157.751 / 152.280 | 1.591 / 1.563 | 0.665 / 0.735 |
| bigrams | Metal | 164 | 1565 | 0.265 / 0.241 | 151.002 / 139.954 | 157.946 / 157.555 | 1.527 / 1.582 | 0.662 / 0.748 |
| bigrams | GCC | 169 | 16016 | 29.669 / 26.995 | 296.026 / 270.625 | 300.813 / 298.572 | 1.846 / 1.852 | 0.458 / 0.514 |
| bigrams | Go | 139 | 2393070 | 95.383 / 87.016 | 577.920 / 549.644 | 616.222 / 585.275 | 3.391 / 3.408 | 0.772 / 0.861 |
| csv_fields | Prior | 146 | 1416 | 0.241 / 0.253 | 139.772 / 173.903 | 140.369 / 158.930 | 0.749 / 0.757 | 0.211 / 0.215 |
| csv_fields | Metal | 146 | 1408 | 0.244 / 0.251 | 138.683 / 158.512 | 142.939 / 155.582 | 0.718 / 0.730 | 0.193 / 0.197 |
| csv_fields | GCC | 159 | 16016 | 25.555 / 26.092 | 267.555 / 303.829 | 269.748 / 297.019 | 1.233 / 1.239 | 0.220 / 0.217 |
| csv_fields | Go | 123 | 2392942 | 83.367 / 85.402 | 546.778 / 644.939 | 541.000 / 592.021 | 2.226 / 2.248 | 0.296 / 0.300 |

## Paired batches

Each ratio divides new Metal time by the baseline in the same block
before taking the median across 48 blocks. Lower than one favors Metal.
Fresh uses the renewal inputs. Plain and mixed use 256-byte CSV
rows, shuffled and repeated. Each tool runs in each position twelve
times per row and session.

| Task | Pool | Inputs | Prior | GCC | Go |
| --- | --- | ---: | ---: | ---: | ---: |
| factors | Fresh | 256 | 1.0005 / 0.9956 | 0.5845 / 0.5734 | 0.3051 / 0.3053 |
| factors | Fresh | 4,096 | 1.0040 / 1.0192 | 0.8021 / 0.7978 | 0.5868 / 0.5964 |
| lis | Fresh | 256 | 1.0117 / 1.0078 | 0.5881 / 0.5997 | 0.3025 / 0.2983 |
| lis | Fresh | 4,096 | 0.9956 / 0.9841 | 0.9267 / 0.9241 | 0.6336 / 0.6354 |
| balanced | Fresh | 256 | 0.9375 / 0.9236 | 0.9995 / 0.9800 | 0.5665 / 0.5476 |
| balanced | Fresh | 4,096 | 0.8990 / 0.9062 | 1.5945 / 1.5729 | 1.1211 / 1.1181 |
| bigrams | Fresh | 256 | 0.9936 / 1.0005 | 0.8083 / 0.8112 | 0.4483 / 0.4561 |
| bigrams | Fresh | 4,096 | 0.9832 / 0.9881 | 1.5161 / 1.5430 | 1.0944 / 1.1060 |
| csv_fields | Fresh | 256 | 0.9591 / 0.9517 | 0.5758 / 0.5635 | 0.3034 / 0.2980 |
| csv_fields | Fresh | 4,096 | 0.9334 / 0.9239 | 0.8640 / 0.8607 | 0.6329 / 0.6321 |
| csv_fields | plain | 256 | 1.0175 / 1.0242 | 0.6688 / 0.6542 | 0.3580 / 0.3465 |
| csv_fields | plain | 4,096 | 1.0554 / 1.0547 | 1.0529 / 1.0337 | 0.8098 / 0.8161 |
| csv_fields | mixed | 256 | 0.7690 / 0.7738 | 0.5667 / 0.5807 | 0.3551 / 0.3565 |
| csv_fields | mixed | 4,096 | 0.6238 / 0.6503 | 0.7103 / 0.7286 | 0.8055 / 0.8261 |

## What changed

At 4,096 mixed rows, the new CSV image beat its predecessor and GCC
in all 96 paired blocks. Its time fell 37.6% and 35.0% against Prior.
On plain rows the same change cost about 5.5% in each session. Metal
beat Prior in only 9 and 7 blocks and lost to GCC at this size. The
formerly predictable quote branch did no negation work on plain rows.
The new sequence computes a mask and updates the dependency chain
on every byte. The timings do not isolate individual instructions.

On fresh inputs, balanced improved at both sizes, yet at 4,096 it
still took about 1.58 times GCC time. Bigrams also lost to GCC and Go
at that size. For factors, LIS and bigrams the 17th to 32nd ordered
ratios against Prior include one at both sizes in both sessions.
The summary prints these descriptive ranges and win counts. They
do not establish equivalence. All five Metal sources fit below their
paired C token counts. Go used fewer tokens on all five.

Both sessions ran on the same host after exploratory pilots. Both
recorded CPU and I/O pressure, increased throttle counters and GPU
throttling. The repeated input pools and shared machine limit
independence. Independent acceptance remains open.

## Replay

Use the [field toolchains](../field#host-and-replay) and a separate
build of c33ff59a as PRIOR.
The five field phases include eight builds, twelve empty launches,
24 single inputs and twelve launches at each batch size per image.
Each phase and additional workload excludes one warmup block.
Keep the host sidecars private and use fresh output locations.

```sh
make metal metal-cross build/kern-frame build/metalfmt
python3 tests/loop_registers.py
.venv/bin/python -m unittest evaluation.renewal.test_direct
.venv/bin/python -m evaluation.renewal.direct_summary --study flags
for i in 1 2; do
  nice -n 15 .venv/bin/python -m evaluation.renewal.direct --study flags --cpu 10 --prior "$PRIOR" --session "$i" "build/flags$i.json.gz"
done
```
