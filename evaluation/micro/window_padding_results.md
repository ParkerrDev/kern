# Where the first comparison falls within a cache line

Adjusted Metal Lang beat both versions of GCC C, Clang C and Rust on **all 200 inputs from launch through exit**. Against original Metal Lang every one of those 200 primary comparisons remained unresolved. The median ratio was 0.9999. The data do not show an end-to-end improvement from moving the operands.

Between markers, adjusted Metal Lang improved on original Metal Lang for **80 inputs**. The remaining 120 were unresolved. It beat all six external programs on 157 inputs, with 43 unresolved and no measured losses under the protocol. This includes wins over both Clang C programs on all six previous losses. On those six inputs the measured marker ratios against original Metal Lang range from 0.680 to 0.781.

The original and adjusted Metal Lang executables occupy 14,410 and 14,506 bytes respectively. The extra placement logic and padding cost space. The evidence supports a source-level option for repeated comparisons, with no demonstrated end-to-end gain here.

## What changed

In the [previous measurements](split_results.md#all-slower-results), six rows favored Clang C between the preparation and completion markers. The original x86-64 Metal Lang loop compares 16 bytes, selects the relevant eight-byte word and compares the swapped words. When the first difference is in the third word, a start at byte 41 or 48 of a line needs bytes from another line. Both Clang operands started 16 bytes earlier within their lines. GCC C, Clang C and Rust call `memcmp` on these inputs. Library dispatch and other code differences can also affect the times.

The [source change](window_padding.py) chooses where to put each operand during the existing full copy. At logical starts 25 and 32 the adjusted operands begin their first comparison at bytes 9 and 0. Every adjusted program keeps the original window's position modulo 16. All eight programs still read the whole packet, copy both inputs, compare every requested pair in order and return one sign per pair. The wire limits stay fixed. This result applies to the [pinned variants](window_padding.md) only. It does not change the compiler or the default location of arbitrary user buffers.

## How to read the results

The [protocol](window_padding.md) and [runner](padding_runs.py) were published in `57b776e` before timing. All counts are **faster / open / slower** for the numerator. A joint win requires beating both versions of every external program. A loss to any one counts as a joint loss. Other results remain open, including ties. Comparisons with original Metal Lang are separate. Names without “Original” refer to the adjusted source.

Each of the 200 inputs ran under two orders of 240 measured blocks after five warmup blocks per schedule. Every block launched all eight programs once. The order balances positions, ordered neighbors within each block and which program runs first in a pair. All 784,000 launches passed the reply and marker checks. The 768,000 measured launches contribute to both clocks.

Ratios divide paired times, so lower favors the numerator. A schedule estimate is the geometric mean of the ratios. The [estimator](two_fields.py) takes the outer limits of simultaneous 95% intervals from individual blocks and groups of six. The family includes all ten comparisons per input across one group, clock and schedule. It does not cover all 12 groups and both clocks together. Both schedules must put the interval and both order medians strictly on the same side of one. The tables summarize ratios with the median of the schedule estimates, giving each input equal weight. The all-starts subtotal repeats the four line groups.

## Launch through exit

This primary clock includes launch, input, placement, both full copies, the handshake, comparisons, output and exit. The `low` and `high` groups cover eight operations each at two and three sizes respectively. Only `byte_compare` requests placement. The other operations check for unrelated changes.

| Inputs | Against original Slop | Against all six | Median vs original Slop |
| --- | ---: | ---: | ---: |
| [small](history/window_padding/small.json) | 0 / 16 / 0 | 16 / 0 / 0 | 0.9961 |
| [medium](history/window_padding/medium.json) | 0 / 16 / 0 | 16 / 0 / 0 | 0.9990 |
| [large](history/window_padding/large.json) | 0 / 16 / 0 | 16 / 0 / 0 | 0.9992 |
| [long](history/window_padding/long.json) | 0 / 16 / 0 | 16 / 0 / 0 | 1.0026 |
| [records](history/window_padding/records.json) | 0 / 16 / 0 | 16 / 0 / 0 | 0.9997 |
| [windows](history/window_padding/windows.json) | 0 / 16 / 0 | 16 / 0 / 0 | 1.0012 |
| [low](history/window_padding/low.json) | 0 / 16 / 0 | 16 / 0 / 0 | 0.9997 |
| [high](history/window_padding/high.json) | 0 / 24 / 0 | 24 / 0 / 0 | 0.9993 |
| [line0](history/window_padding/line0.json) | 0 / 16 / 0 | 16 / 0 / 0 | 0.9968 |
| [line1](history/window_padding/line1.json) | 0 / 16 / 0 | 16 / 0 / 0 | 0.9991 |
| [line2](history/window_padding/line2.json) | 0 / 16 / 0 | 16 / 0 / 0 | 0.9998 |
| [line3](history/window_padding/line3.json) | 0 / 16 / 0 | 16 / 0 / 0 | 1.0004 |
| All 64 starts | 0 / 64 / 0 | 64 / 0 / 0 | 0.9995 |
| All inputs | 0 / 200 / 0 | 200 / 0 / 0 | 0.9999 |

| Numerator | Denominator | Faster / open / slower | Median ratio |
| --- | --- | ---: | ---: |
| Slop | GCC C | 200 / 0 / 0 | 0.7479 |
| Slop | Clang C | 200 / 0 / 0 | 0.7412 |
| Slop | Rust | 200 / 0 / 0 | 0.6698 |
| Slop | Original Slop | 0 / 200 / 0 | 0.9999 |
| Slop | Original GCC C | 200 / 0 / 0 | 0.7361 |
| Slop | Original Clang C | 200 / 0 / 0 | 0.7333 |
| Slop | Original Rust | 200 / 0 / 0 | 0.6662 |
| GCC C | Original GCC C | 31 / 169 / 0 | 0.9900 |
| Clang C | Original Clang C | 7 / 193 / 0 | 0.9929 |
| Rust | Original Rust | 4 / 196 / 0 | 0.9962 |

## Between markers

The secondary clock starts after input placement, just before sending the start byte. It includes synchronization and stops when the parent reads the completion marker. The cost of copying into the new positions falls outside this interval.

| Inputs | Against original Slop | Against all six | Median vs original Slop |
| --- | ---: | ---: | ---: |
| [small](history/window_padding/small.json) | 11 / 5 / 0 | 16 / 0 / 0 | 0.7681 |
| [medium](history/window_padding/medium.json) | 10 / 6 / 0 | 16 / 0 / 0 | 0.8050 |
| [large](history/window_padding/large.json) | 15 / 1 / 0 | 5 / 11 / 0 | 0.8228 |
| [long](history/window_padding/long.json) | 6 / 10 / 0 | 14 / 2 / 0 | 0.9208 |
| [records](history/window_padding/records.json) | 14 / 2 / 0 | 2 / 14 / 0 | 0.8725 |
| [windows](history/window_padding/windows.json) | 1 / 15 / 0 | 9 / 7 / 0 | 0.9903 |
| [low](history/window_padding/low.json) | 0 / 16 / 0 | 11 / 5 / 0 | 1.0022 |
| [high](history/window_padding/high.json) | 0 / 24 / 0 | 21 / 3 / 0 | 0.9985 |
| [line0](history/window_padding/line0.json) | 5 / 11 / 0 | 16 / 0 / 0 | 0.9939 |
| [line1](history/window_padding/line1.json) | 6 / 10 / 0 | 16 / 0 / 0 | 0.9854 |
| [line2](history/window_padding/line2.json) | 6 / 10 / 0 | 16 / 0 / 0 | 0.9973 |
| [line3](history/window_padding/line3.json) | 6 / 10 / 0 | 15 / 1 / 0 | 0.9813 |
| All 64 starts | 23 / 41 / 0 | 63 / 1 / 0 | 0.9894 |
| All inputs | 80 / 120 / 0 | 157 / 43 / 0 | 0.9779 |

| Numerator | Denominator | Faster / open / slower | Median ratio |
| --- | --- | ---: | ---: |
| Slop | GCC C | 179 / 21 / 0 | 0.8218 |
| Slop | Clang C | 171 / 29 / 0 | 0.8389 |
| Slop | Rust | 176 / 24 / 0 | 0.7718 |
| Slop | Original Slop | 80 / 120 / 0 | 0.9779 |
| Slop | Original GCC C | 192 / 8 / 0 | 0.6567 |
| Slop | Original Clang C | 191 / 9 / 0 | 0.7867 |
| Slop | Original Rust | 187 / 13 / 0 | 0.7082 |
| GCC C | Original GCC C | 113 / 87 / 0 | 0.8082 |
| Clang C | Original Clang C | 68 / 132 / 0 | 0.9855 |
| Rust | Original Rust | 107 / 93 / 0 | 0.8381 |

## Earlier losses to Clang

These six inputs were selected because they lost before. The two columns show ratios with simultaneous limits on the new runs. On the fresh starts, 63 of 64 comparisons cleared the joint marker rule. At start 39 the ratios against adjusted Clang C were 0.8053 [0.7645, 0.8451] and 0.8912 [0.8304, 1.0108]. The second interval includes one, so that result stays open.

| Clock | Input | Numerator | Denominator | Schedule 1 | Schedule 2 | Decision |
| --- | --- | --- | --- | ---: | ---: | --- |
| Launch through exit | 153-late3-25 | Slop | Clang C | 0.7436 [0.7313, 0.7568] | 0.7414 [0.7285, 0.7548] | faster |
| Launch through exit | 153-late3-25 | Slop | Original Slop | 0.9939 [0.9778, 1.0133] | 0.9900 [0.9729, 1.0074] | open |
| Launch through exit | 153-late3-25 | Slop | Original Clang C | 0.7291 [0.7171, 0.7430] | 0.7334 [0.7216, 0.7455] | faster |
| Launch through exit | 153-late3-32 | Slop | Clang C | 0.7308 [0.7176, 0.7441] | 0.7338 [0.7214, 0.7478] | faster |
| Launch through exit | 153-late3-32 | Slop | Original Slop | 0.9897 [0.9730, 1.0064] | 0.9921 [0.9696, 1.0260] | open |
| Launch through exit | 153-late3-32 | Slop | Original Clang C | 0.7288 [0.7168, 0.7407] | 0.7278 [0.7114, 0.7416] | faster |
| Launch through exit | 283-late2-25 | Slop | Clang C | 0.7465 [0.7363, 0.7567] | 0.7336 [0.7179, 0.7476] | faster |
| Launch through exit | 283-late2-25 | Slop | Original Slop | 0.9985 [0.9845, 1.0121] | 0.9951 [0.9614, 1.0207] | open |
| Launch through exit | 283-late2-25 | Slop | Original Clang C | 0.7389 [0.7239, 0.7506] | 0.7312 [0.7165, 0.7449] | faster |
| Launch through exit | 283-late2-32 | Slop | Clang C | 0.7440 [0.7353, 0.7528] | 0.7374 [0.7241, 0.7510] | faster |
| Launch through exit | 283-late2-32 | Slop | Original Slop | 0.9966 [0.9848, 1.0091] | 1.0012 [0.9817, 1.0203] | open |
| Launch through exit | 283-late2-32 | Slop | Original Clang C | 0.7418 [0.7325, 0.7511] | 0.7317 [0.7185, 0.7454] | faster |
| Launch through exit | 283-late3-25 | Slop | Clang C | 0.7495 [0.7395, 0.7602] | 0.7365 [0.7203, 0.7514] | faster |
| Launch through exit | 283-late3-25 | Slop | Original Slop | 0.9951 [0.9764, 1.0108] | 1.0068 [0.9871, 1.0267] | open |
| Launch through exit | 283-late3-25 | Slop | Original Clang C | 0.7413 [0.7282, 0.7521] | 0.7346 [0.7194, 0.7485] | faster |
| Launch through exit | 283-late3-32 | Slop | Clang C | 0.7424 [0.7324, 0.7543] | 0.7343 [0.7217, 0.7471] | faster |
| Launch through exit | 283-late3-32 | Slop | Original Slop | 0.9964 [0.9809, 1.0133] | 0.9937 [0.9764, 1.0117] | open |
| Launch through exit | 283-late3-32 | Slop | Original Clang C | 0.7429 [0.7332, 0.7541] | 0.7350 [0.7220, 0.7487] | faster |
| Between markers | 153-late3-25 | Slop | Clang C | 0.7435 [0.7039, 0.7805] | 0.7502 [0.7215, 0.7793] | faster |
| Between markers | 153-late3-25 | Slop | Original Slop | 0.6936 [0.6656, 0.7227] | 0.6795 [0.6484, 0.7080] | faster |
| Between markers | 153-late3-25 | Slop | Original Clang C | 0.7496 [0.7150, 0.7832] | 0.7440 [0.7003, 0.7808] | faster |
| Between markers | 153-late3-32 | Slop | Clang C | 0.7575 [0.7191, 0.7953] | 0.7453 [0.7140, 0.7814] | faster |
| Between markers | 153-late3-32 | Slop | Original Slop | 0.7009 [0.6672, 0.7360] | 0.6802 [0.6472, 0.7201] | faster |
| Between markers | 153-late3-32 | Slop | Original Clang C | 0.7592 [0.7259, 0.7948] | 0.7338 [0.6967, 0.7689] | faster |
| Between markers | 283-late2-25 | Slop | Clang C | 0.8257 [0.7810, 0.8722] | 0.8692 [0.8093, 0.9342] | faster |
| Between markers | 283-late2-25 | Slop | Original Slop | 0.7538 [0.7109, 0.8005] | 0.7632 [0.7044, 0.8202] | faster |
| Between markers | 283-late2-25 | Slop | Original Clang C | 0.8279 [0.7820, 0.8745] | 0.8637 [0.8034, 0.9308] | faster |
| Between markers | 283-late2-32 | Slop | Clang C | 0.8270 [0.7755, 0.8849] | 0.8856 [0.8271, 0.9477] | faster |
| Between markers | 283-late2-32 | Slop | Original Slop | 0.7577 [0.7127, 0.8048] | 0.7814 [0.7311, 0.8358] | faster |
| Between markers | 283-late2-32 | Slop | Original Clang C | 0.8289 [0.7789, 0.8830] | 0.8859 [0.8274, 0.9570] | faster |
| Between markers | 283-late3-25 | Slop | Clang C | 0.8272 [0.7827, 0.8703] | 0.8470 [0.7947, 0.9013] | faster |
| Between markers | 283-late3-25 | Slop | Original Slop | 0.7085 [0.6715, 0.7421] | 0.7252 [0.6685, 0.7739] | faster |
| Between markers | 283-late3-25 | Slop | Original Clang C | 0.8149 [0.7679, 0.8637] | 0.8571 [0.8022, 0.9097] | faster |
| Between markers | 283-late3-32 | Slop | Clang C | 0.8355 [0.7874, 0.8870] | 0.8477 [0.8029, 0.9014] | faster |
| Between markers | 283-late3-32 | Slop | Original Slop | 0.7317 [0.6974, 0.7766] | 0.7411 [0.6987, 0.7960] | faster |
| Between markers | 283-late3-32 | Slop | Original Clang C | 0.8465 [0.7986, 0.9002] | 0.8555 [0.8088, 0.9125] | faster |

## All slower results

These are all the slower pairs across both clocks and all ten comparisons. A row naming an external program as numerator measures what changed for that toolchain.

No slower comparisons cleared the rule.

## Operand positions and sizes

[QEMU traces](history/window_padding/traces.json) cover the six earlier losses and all 64 fresh starts. The [checker](padding_trace.py) reads both addresses at every compact loop entry after Metal Lang's initial 32 comparisons, or at every external call to `memcmp`. It checks instruction bytes, widths or cursors, increments, comparison counts, expected offsets and replies. The counts describe where the first 24 bytes lie. They do not count hardware misses or identify which internal library loads ran.

| Program | Executable bytes | Traced pairs | First 24 bytes cross a line |
| --- | ---: | ---: | ---: |
| Slop | 14,506 | 230,464 | 0 |
| GCC C | 16,712 | 232,704 | 0 |
| Clang C | 20,832 | 232,704 | 0 |
| Rust | 527,224 | 232,704 | 0 |
| Original Slop | 14,410 | 230,464 | 97,952 |
| Original GCC C | 16,712 | 232,704 | 98,880 |
| Original Clang C | 16,736 | 232,704 | 75,072 |
| Original Rust | 526,920 | 232,704 | 98,880 |

One filtered run on original Clang at start 17 produced no instruction log and succeeded on retry. The checker retries only empty diagnostic logs after checking the reply and markers. It rejects a partial trace. Tracing and native timings are separate.

The [Lean model](../../proofs/WindowPadding.lean) relates the mask to the line offset, shows that the three placement formulas leave the same residue and proves the translated copy indices and end bounds. The stride result assumes a multiple of 64. Other strides can rotate through line positions. This arithmetic proof assumes the stated base residues. It does not verify the executable or predict timing. The [preflight](test_padding.py) checked 445 packets per binary, including full buffers and invalid shapes.

## Process costs

[Process counters](history/window_padding/resources.json) are descriptive. Each row uses 96,000 measured children. Columns show medians except for the last column. User and system times are rounded individually to microseconds and can read zero on short runs. Peak RSS comes from the parent's `wait4` result for each child. All eight programs report the same median and maximum peak RSS. The high-water mark can include the launcher footprint inherited before the program image loads. These values cannot rank program memory use or resolve a 64-byte change.

| Program | User µs | System µs | Peak RSS KiB | Largest peak RSS KiB |
| --- | ---: | ---: | ---: | ---: |
| Slop | 0 | 729 | 81,324 | 153,928 |
| GCC C | 0 | 1,028 | 81,324 | 153,928 |
| Clang C | 0 | 1,036 | 81,324 | 153,928 |
| Rust | 0 | 1,120 | 81,324 | 153,928 |
| Original Slop | 0 | 731 | 81,324 | 153,928 |
| Original GCC C | 0 | 1,039 | 81,324 | 153,928 |
| Original Clang C | 0 | 1,044 | 81,324 | 153,928 |
| Original Rust | 0 | 1,126 | 81,324 | 153,928 |

## Host observations

This local run used a Core i9-14900HX on Linux x86-64. Timing used CPU 10 at nice 15 and idle I/O priority. The observer sampled on CPU 6 at one-second intervals. Replay and tracing on CPU 6 overlapped parts of the study. Other work was active on the same laptop. All 24 schedules reported AC power and the performance profile. The observer took 1,067 readings with no recorded profile or AC changes. The smallest observed clock increments ranged from 26 to 42 ns. Each linked group report retains host ranges, gaps, warnings, sample counts and trace hashes. Process names and private host logs stay off the public site.

| Host warning or gap | Schedules |
| --- | ---: |
| `cpu_pressure_over_5pct` | 24 |
| `cpu_throttle_counter_increased` | 24 |
| `io_pressure_over_5pct` | 16 |
| `memory_pressure_over_5pct` | 6 |
| `energy_counters_missing_or_restricted` | 24 |
| `gpu_utilization_partial` | 24 |
| `no_wall_power_meter` | 24 |
| `process_access_partial` | 24 |
| `short_lived_processes_can_escape_sampling` | 24 |

A nominal nanosecond clock does not provide nanosecond accuracy. The host observations cannot exclude interference, separate every short-lived process or measure total wall power. This single host and selected input set do not establish a general language ranking or independent acceptance.

## Reproduce

From the repository root, replay the saved orders, reply hashes, timing bounds and paired estimates with Python and NumPy. Each [archive](history/window_padding) contains both schedules including warmups. The estimates retain the historical field names `kern_ns` and `peer_ns` for the numerator and denominator medians, including comparisons between two external programs. The raw markers were checked at launch. The saved hashes allow a reply check against the expected bytes. Repeating the execution requires the pinned builds.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m evaluation.micro.padding_replay
python3 -B -m evaluation.micro.padding_costs
python3 -B -m evaluation.micro.padding_tables
python3 -B -m unittest evaluation.micro.test_padding evaluation.micro.test_padding_results
mkdir -p build
lean -j1 -DwarningAsError=true -o build/WindowPadding.olean -R proofs proofs/WindowPadding.lean
LEAN_PATH=build "$(lean --print-prefix)/bin/leanchecker" -v WindowPadding
```

To rerun on Linux x86-64, use a fresh directory on disk, the [recorded toolchains](history/window_padding/small.json), the offline Cargo dependencies and QEMU user mode with instruction logging. Set `CPU` to a permitted timing CPU and leave an additional CPU for observation. Use the protocol tree throughout collection and export. Metal Lang's debug build records its directory, so the compiler file hash can vary by path. All eight measured executable hashes must still match.

```sh
set -eu
work=$(mktemp -d "$HOME/.cache/window.XXXXXXXX")
mkdir "$work/tree" "$work/tmp"
export TMPDIR="$work/tmp" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
git archive 57b776e | tar -C "$work/tree" -xf -
for file in padding_replay padding_trace padding_costs; do
    cp "evaluation/micro/$file.py" "$work/tree/evaluation/micro/"
done
cd "$work/tree"
make -j1 slop-cross
python3 -B -m evaluation.micro.padding_runs build --build
python3 -B -m evaluation.micro.test_padding build/programs
python3 -B -m evaluation.micro.padding_trace build/programs --export > "$work/traces.json"
for group in small medium large long records windows low high line0 line1 line2 line3; do
    python3 -B -m evaluation.micro.padding_runs build --collect "$group" --cpu "$CPU"
done
dest=evaluation/micro/history/window_padding
python3 -B -m evaluation.micro.padding_replay --export build "$dest"
python3 -B -m evaluation.micro.padding_costs --export build > "$dest/resources.json"
```
