# When a shorter edit program costs more time

[Compact Metal](inline.md) matched compact C at 226 source tokens.
It built faster and finished empty and single-input launches sooner
than compact C and Go in both sessions. The order reversed for every
batch size and pool. On 4,096 field inputs the paired median cost was
7.48 and 7.46 times compact C.

[Striped Metal](../stripes/seed/delta.md) used 449 tokens, above the
compact C budget. It beat striped C on both shorter pools at 4,096
inputs. On long inputs it won 28 and 24 of 48 blocks. The 17th to
32nd ordered ratios were 0.9729 to 1.0232 and 0.9850 to 1.0263.
Neither session resolved that comparison. The six programs solve
the same task. There is no single Metal entry with both the lower
token count and the striped timings.

## Median paired time ratios

Each cell divides the first program's wall time by the second's
within each block and reports the two session medians in order.
Below one favors the first program. The last two columns compare
striped implementations. The first two compare compact ones.

| Condition | Metal / C | Metal / Go | Compact Metal / striped Metal | Metal / C striped | Metal / Go striped |
| --- | ---: | ---: | ---: | ---: | ---: |
| build | 0.0084 / 0.0085 | 0.0029 / 0.0029 | 0.9123 / 0.9371 | 0.0061 / 0.0060 | 0.0031 / 0.0031 |
| empty | 0.5164 / 0.5170 | 0.2519 / 0.2534 | 1.0005 / 1.0035 | 0.5118 / 0.5005 | 0.2575 / 0.2637 |
| single | 0.5453 / 0.5349 | 0.2650 / 0.2671 | 1.0321 / 1.0185 | 0.5200 / 0.5226 | 0.2690 / 0.2549 |
| field256 | 3.8258 / 3.8574 | 2.1526 / 2.1700 | 9.1650 / 9.2821 | 0.6029 / 0.6234 | 0.3215 / 0.3236 |
| field4096 | 7.4827 / 7.4575 | 5.1837 / 5.2586 | 24.3673 / 25.4145 | 0.9270 / 0.9212 | 0.6765 / 0.6599 |
| fresh256 | 2.7555 / 2.7710 | 1.4913 / 1.4923 | 5.7520 / 5.9182 | 0.6158 / 0.6037 | 0.3182 / 0.3195 |
| fresh4096 | 6.0039 / 5.9868 | 4.1444 / 4.1392 | 15.3963 / 15.6064 | 0.9422 / 0.9181 | 0.6663 / 0.6547 |
| long256 | 6.0681 / 6.1038 | 4.0993 / 4.1037 | 29.8843 / 29.9726 | 0.7256 / 0.7362 | 0.4351 / 0.4398 |
| long4096 | 7.0008 / 7.0513 | 4.9399 / 5.0103 | 48.8728 / 49.0300 | 0.9948 / 1.0003 | 0.8236 / 0.8311 |

## Median microseconds per build or launch

These are separate medians for each program. Dividing the columns
can give a different answer from pairing observations first.

| Condition | Metal | C | Go | Striped Metal | Striped C | Striped Go |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| build | 289.53 / 257.97 | 35,071.51 / 29,950.98 | 100,909.78 / 87,764.22 | 333.65 / 274.97 | 53,122.54 / 45,736.59 | 101,299.82 / 88,192.39 |
| empty | 176.38 / 157.40 | 346.31 / 302.63 | 692.65 / 621.89 | 176.78 / 157.07 | 350.28 / 308.33 | 681.80 / 599.43 |
| single | 191.78 / 166.56 | 348.49 / 311.89 | 713.48 / 638.34 | 181.20 / 164.80 | 353.04 / 315.72 | 682.19 / 645.53 |
| field256 | 2,049.69 / 2,136.99 | 545.69 / 575.73 | 962.00 / 1,004.58 | 220.80 / 224.53 | 371.98 / 384.30 | 688.78 / 720.67 |
| field4096 | 29,378.58 / 31,475.49 | 4,019.47 / 4,275.20 | 5,555.18 / 5,975.06 | 1,198.35 / 1,252.36 | 1,269.39 / 1,409.48 | 1,761.89 / 1,910.63 |
| fresh256 | 1,234.07 / 1,335.40 | 440.44 / 473.87 | 852.40 / 869.11 | 221.88 / 228.06 | 353.03 / 369.20 | 676.70 / 705.16 |
| fresh4096 | 16,871.61 / 17,957.32 | 2,777.23 / 3,004.19 | 4,132.44 / 4,310.27 | 1,088.11 / 1,129.81 | 1,150.74 / 1,194.53 | 1,625.98 / 1,754.44 |
| long256 | 11,570.80 / 12,154.16 | 1,844.17 / 2,013.68 | 2,726.49 / 2,920.74 | 374.24 / 396.93 | 528.72 / 545.38 | 921.82 / 919.17 |
| long4096 | 176,556.85 / 186,986.78 | 25,703.88 / 26,107.78 | 35,836.48 / 36,725.54 | 3,647.77 / 3,894.64 | 3,677.43 / 3,887.79 | 4,334.72 / 4,711.92 |

## Why the compact loop warrants investigation

In the compact x86-64 image the compiler reloads the row index from
the frame at file offset `0x41d` and checks and loads the left byte
inside the column loop. It branches on equality at `0x43d` and on
the first minimum at `0x466`. The GCC image loads the left byte at
`0x1150` before the column loop, then uses `sete` and two conditional
moves at `0x118c`, `0x119a` and `0x11a1`. Metal's
[register classifier](../../../src/task_registers.s) excludes
procedures containing argument and line output calls. The compact
program puts the loop in that procedure. These differences suggest
a compiler experiment. They do not isolate the cost of each operation.

Both sessions recorded CPU and I/O pressure, increased CPU throttle
counters and GPU throttling. The first also recorded memory pressure.
These are repeated observations on one host using development inputs.
They cannot establish an independent result or a language-wide ranking.

## Design and replay

The [runner](cost.py) uses the [field environment](../../field/README.md)
and compiler revision `8a34a6e4`. Each session measured 48 blocks per
condition after one warmup. Each program occupied every position eight
times and followed every other program eight times. Each block uses
identical arguments for all six programs. The single-input condition
cycles through the field pool. Batches repeat and shuffle the
[three pools](../stripes/tables.py). Only long inputs require two stripes.

Builds use a fresh directory with installed caches warm. The clock
covers compiler process creation through exit. Source copies, output
validation and comparison to the reference image hash are outside
the interval. Each execution includes process creation, output and exit.
Empty launches print zero. Every measured result was checked.

The compressed archives store program hashes, executable sizes and
six counters per trial in launch order. The [timer](../../observe/meter.c)
reports wall nanoseconds, combined user and system microseconds,
peak resident KiB, minor and major faults and involuntary switches.
Use the original compiler and toolchains for exact hash checks. Keep
host traces private and use new output paths.

```sh
make metal metal-cross build/metalfmt build/kern-frame
export GOMAXPROCS=1 GOFLAGS=-p=1
.venv/bin/python -m unittest evaluation.diagonal.shared.test_inline evaluation.diagonal.shared.test_cost evaluation.diagonal.stripes.seed.test_delta
.venv/bin/python -m evaluation.diagonal.shared.cost
for i in 1 2; do
  nice -n 15 taskset -c 8,10 .venv/bin/python -m evaluation.diagonal.shared.cost --session "$i" --cpu 10 "build/cost$i.json.gz"
done
```
