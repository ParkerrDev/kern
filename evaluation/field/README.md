# What changes when 48 programs share the same test

[Compare programs](https://metal-lang.org/leaderboard#programs) · [Plan](design.md) · [Sources](programs) · [Test cases and answers](cases.py) · [Individual costs](../../docs/program-costs.csv) · [Averages](../../docs/program-means.csv) · [Paired results](../../docs/program-pairs.csv)

**December 16, 2026.** Metal finished sooner than GCC on all 48 single-input commands. The lead narrowed as each process handled more work. At 256 inputs, Metal took less time per input on 44 programs. At 4,096, it won 18. Both sessions produced the same counts and the same losses against C. The source comparison also changes the picture from the [single compact program](../../docs/tokens.md#five-jobs-in-one-program). Metal exceeded C's token count on every complete source in this study.

## Cost per program

Each cell is an arithmetic mean across the same 48 tasks. Each task gets one vote. Lower is better. Startup and one input include launch through exit. The two batch columns show elapsed time per input. The last column is a separate follow-up.

| Language | Build (ms) | Startup (µs) | One input (µs) | Tokens (o200k) | 256 inputs (µs each) | 4,096 inputs (µs each) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Metal | 0.407 | 254.9 | 255.8 | 186.3 | 2.049 | 1.046 |
| C | 44.992 | 473.4 | 476.0 | 166.5 | 2.540 | 0.789 |
| Go | 147.864 | 1,011.8 | 1,013.0 | 137.2 | 4.759 | 1.027 |
| Kova | 12.687 | 503.3 | 506.4 | 201.3 | 3.056 | 1.175 |
| Pomarlang | 603.949 | 539.9 | 545.0 | 161.5 | 3.058 | 1.021 |
| Zed | 69.494 | 564.7 | 575.3 | 223.3 | 10.028 | 7.849 |

At 256 inputs Metal lost [increasing pairs](programs/pairs), [longest common substring](programs/common), [longest increasing subsequence](programs/lis) and [edit distance](programs/edit) to C. The last three also lost to Pomarlang. Even with a lower mean than C, Metal had a higher 90th percentile across programs (5.43 vs 3.66 µs per input).

After seeing how close one-input time was to startup, we used the same 288 executables from each session for a [4,096-input follow-up](volume.py). We checked their hashes against the last builds. Each process handled a new shuffle of the same 40 examples, each appearing 102 or 103 times. There were 12 balanced measurements per program per session after one warmup, or 6,912 retained trials. These are descriptive results outside the original five comparisons per peer. Input copying, argument parsing and one reply still count. This comparison cannot isolate a particular instruction or the solver alone.

At this size Metal took 4.64 times C's time on edit distance and 2.83 times on increasing pairs. The average across the six dynamic programming tasks was 2.30 µs per input for Metal and 0.94 for C. On the full set Metal beat Go on 38 programs and Pomarlang on 34, yet both peers had lower arithmetic means. A few costly losses can outweigh many small wins.

## How we sampled

We chose eight families of integer and ASCII problems, six per family, and wrote the six implementations of each. We used corresponding algorithms and shared command-line templates within a language. Code style, library calls, safety checks, startup routines and linking vary. The inputs are small, nonempty ASCII arguments within the task's domain, up to 256 bytes. Validation tasks include invalid examples. The programs do not have a common contract for arbitrary malformed arguments. No task was discarded.

1. The [reference functions](cases.py) define 40 distinct inputs and expected results per task, including boundaries. Every final program ran all 40 separately in both sessions. This gives 1,920 distinct task and input combinations and 23,040 individual checks. Each build also had to print the exact sum for the full set. Every timed invocation required a successful exit and the expected output.
2. The [runner](run.py) used two sessions, with tasks shuffled separately for each phase. In each block all six programs received the same input. Each group of six blocks balances language position and every ordered pair of consecutive languages within a block. Each program had one excluded warmup per phase per session. No timed outliers were dropped.
3. We measured six builds into empty directories with new source paths, then 24 launches per mode. Startup prints zero without inputs. Single uses all 40 inputs across sessions before repeating eight. Batch samples 256 arguments from seven copies of that task's fixtures and prints their sum. The primary set includes 3,456 builds and 13,824 launches per mode, or **44,928 measurements** plus 2,304 warmups.
4. The [native timer](../observe/meter.c) uses the monotonic clock from before fork through wait. File preparation and checking happen outside the measurement. Dependencies and compiler caches stay warm. These are complete command times on small files with the recorded optimizations. Cold toolchain setup, incremental edits, equal proof obligations and long-running services require other experiments.
5. For each task, take the median elapsed time in each session and average those two numbers. Divide batch times by the number of inputs. The table reports arithmetic means of task costs. The CSV also reports medians and nearest-rank 90th percentiles **across tasks**. The percentiles do not estimate tail latency for one service.

## Source length

We counted the full formatted source once with tiktoken 0.14.0. The primary encoding is `o200k_base`. The files also contain `cl100k_base` and `p50k_base` counts. Standard libraries, agent messages, repairs, tools and proof files are outside this measurement. The [separate agent study](../agents) has different requirements.

Two diagnostics use the same files. Stripping leading indentation gives means of 157.7 for Metal, 147.1 for C and 121.4 for Go. Counting only solver code, its local helpers and required global storage gives 106.4, 101.9 and 89.0. These slices omit entry points and imports. They help locate the difference but do not run alone.

Metal has two repeated entry points, one for the 13 numeric tasks and one for the other 35. In a [separate source control](control.py) we nested the argument read in its caller and wrote the newline with `say("")`. Both versions pass the same formatter and preserve identical solver and storage bytes. The [control](../../docs/program-control.csv) saved 11 tokens on each program, averaging 175.3. It beat C once, tied twice and exceeded C 45 times. All 2,016 outputs matched on optimized x86-64 Linux. The timed programs and their token counts remain unchanged.

## How strong is the evidence?

The [analysis](report.py) divides Metal's cost by each peer's cost for each task and takes the geometric mean of those ratios. This gives equal weight to proportional changes. It can differ from dividing the arithmetic means. For the 256-input case against C the paired ratio was 0.704, with a pointwise 95% interval of 0.664 to 0.753. The two sessions gave 0.707 and 0.701. Dropping any one family gave 0.677 to 0.720.

We drew 20,000 bootstrap samples with replacement within each family, keeping the languages paired by task. The intervals describe variation among these tasks, conditional on the family mix. They do not cover all comparisons simultaneously or account for a different author, host or workload selection.

We tested the five primary measures against five peers. The exact two-sided task sign test drops ties. All 25 adjusted p-values were below 0.05 **if tasks are independent**. As a sensitivity check, with 48 independent untied tasks the strictest Holm threshold of 0.002 needs 36 or more results in one direction. This gives about 85% power for an 80% underlying win probability and only 28% for 70%. Those assumptions are optimistic for programs with shared drivers.

We also flipped the sign of each family's mean log ratio together, enumerating all 256 possibilities and applying Holm correction across the same 25 comparisons separately. With only eight families even the smallest possible two-sided p-value is 0.0078125. **No comparison passed the corrected family test** at 5%. More launches cannot fix this. Independent authors, additional workload families, larger applications and other machines would give stronger evidence.

## Host and replay

One Linux x86-64 Intel Core i9-14900HX, logical CPU 28, nice 12, idle I/O priority. Toolchains were [Metal 36e52068](https://github.com/ParkerrDev/metal-lang/tree/36e52068e313390752b870cf1bae55dcefe1efda), GCC 16.2.1, Go 1.26.11, Kova 0.1.0, Pomarlang 0.1.0 with Clang 23.1.5 and the Zed 0.1.0 bootstrap compiler with Cranelift. See [peer toolchain setup](../leaderboard#repeat-the-experiment) and [actual flags](run.py). Both primary sessions recorded CPU pressure, increased CPU throttle counters and I/O pressure. The follow-up recorded CPU pressure and increased throttle counters. Other work was running. The host summaries describe system observations and cannot attribute individual outliers. This is local project evidence with no independent score.

[First session](run1.json.gz) · [Second session](run2.json.gz) · [First follow-up](volume1.json.gz) · [Second follow-up](volume2.json.gz)

Each gzip file contains JSON. The `columns` array names the fields in each record. Block -1 is warmup. Build replies hold image SHA-256 and byte size. Other replies hold the checked integer result. Archives include host summary and digest. Process logs stay local.

From the repository root, use the project's Python environment with tiktoken 0.14.0 and the three encodings available. The first two commands verify the recorded data without running benchmarks. The last two rebuild and check the shorter source control with the local compiler.

```sh
.venv/bin/python -m evaluation.field.report --check
.venv/bin/python -m unittest evaluation.field.test_field
make -j1 kern build/metalfmt
.venv/bin/python -m evaluation.field.control --check
```

To collect a fresh local sample, build the measured compiler revision separately and place its executable at `./kern` in a disposable export containing this study. Install all peer tools on PATH. Choose an available logical CPU and unused output paths. The second loop reuses the executables from the first.

```sh
for session in 1 2
do
    nice -n 12 ionice -c3 .venv/bin/python -m evaluation.field.run --session "$session" --cpu 28 "build/session$session"
done
for session in 1 2
do
    nice -n 12 ionice -c3 .venv/bin/python -m evaluation.field.volume "build/session$session"
done
```

To analyze the new data in that export, copy each session's `results.json.gz` and `volume.json.gz` to the corresponding numbered archive paths above. Run `evaluation.field.report` as a Python module without the check flag. It checks the measured compiler digest, source files, schedules, replies and experiment settings. Keep results from a different compiler under a separate revision and digest.
