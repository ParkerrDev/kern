# Measure a Metal run

Use this when a test gets faster, the system is busy, or a compiler change takes more repair attempts than expected. The result binds every trial to a local timeline. **Every observation stays at `NOT_RUN` for independent acceptance.** Read [the acceptance ledger](../README.md) separately.

From a Linux checkout with Python 3.11 or newer, choose a new output path per run.

```sh
make metal
python3 -m evaluation.observe self -o build/self.json
python3 -m evaluation.observe report build/self.json
python3 -m evaluation.observe report build/self.json --processes 15
python3 -m evaluation.observe run -o build/tests.json -- make test
python3 -m unittest evaluation.observe.test_observe
```

The general wrapper passes the command's output through and returns its exit status. Its trial includes elapsed bounds, user and system CPU, faults, scheduling switches, block operations and peak RSS for the child as accounted by Linux. A failed command stays in the report. A failed sampler or incomplete trace cannot give a clean result.

**Privacy.** Keep both files under `build/`. The compressed `.processes.jsonl.gz` contains local process identities and system counters. The companion JSON contains measurements, trial names and host conditions. Both are created exclusively with mode 0600. The sampler does not store arguments, file descriptor targets or environments. Process names can still be sensitive. Never attach the trace to an issue, public data file or PR. Share only reviewed aggregates and public fixtures.

## What was timed

`self` needs a C compiler. It tests the current `./metal` on the public clamp fixture. Two warmup blocks precede 31 measured blocks by default. Increase `--rounds` to cover more of the host timeline. Each block shuffles the following operations.

- Launch `/usr/bin/true` as a control. Loader costs differ between programs. Never subtract it from another time.
- Check the program alone and with its independent exact specification, then build a native image. Check the image digest and eight boundary outputs.
- Run the generated program with a changing input and check its exact answer.
- Check a signed overflow. Expect E47 without a solver and, when Z3 is installed, E30 on line 1 with a counterexample. The report includes diagnostic bytes, location, presence of a model and separate costs for the two paths.

The [native timer](meter.c) reads `CLOCK_MONOTONIC` immediately before fork and after wait4. It excludes the waiting Python process. All costs include process startup, output and exit. CPU times use microseconds. Wall times are represented in nanoseconds. The kernel's [clock resolution](https://man7.org/linux/man-pages/man2/clock_getres.2.html), observed minimum clock step and control spread are different quantities. None establishes nanosecond accuracy or measures an internal compiler pass. Batch tiny operations and validate the result of every batch.

## Compare implementations and inspect the code

Use `--peer all` with `compare` to analyze all peers together. The default field has twelve peers. For at least 30 blocks this requests a single family of 180 paired intervals (five jobs, three metrics, twelve peers). Adding `--with-zed` to the runner gives 13 peers and 195 intervals. With `--controls` in the 13-language [local experiment](../leaderboard/README.md#give-c-the-same-optimizations), the family includes both tuned C builds for 210 intervals total. The Bonferroni adjustment applies across that family. With 10,000 resamples the extreme tails depend on very few draws. Check repeated builds and host risks before interpreting a lead. Token counts are fixed per file and have no resampling interval.

`make bench` and `make compare` record conditions alongside their usual results. For the [13-language field](../leaderboard/README.md), use its toolchains and tokenizer. Pick an allowed logical CPU. The example uses CPU 10. The worker avoids the selected CPU and its SMT siblings where possible. It leaves system policy alone.

```sh
python3 -c 'import os; print(sorted(os.sched_getaffinity(0)))'
uv run --no-project --with tiktoken==0.14.0 python evaluation/leaderboard/run.py --cpu 10 --rounds 31 build/field.json
python3 -m evaluation.observe compare build/field.json --peer C
python3 -m evaluation.observe report build/field.json.host.json
python3 -m evaluation.leaderboard.stream --cpu 10 -o build/stream.json
```

1. Pin the compiler binary, program sources, flags, workloads and expected results before timing. Check that failures are counted. Both sides must do equivalent work. Review allocation, parsing, algorithms, overflow behavior, libraries, threads and output. Use the exact referenced source and respect its license.
2. `compare` checks the source and timer hashes, complete trials, matching conditions receipt and each timed job. It reports ratios of medians. At 30 or more blocks it also uses [paired log ratios](../stats/timings.py) with 10,000 bootstrap draws and simultaneous intervals across the 15 task and cost combinations for the selected peer. A ratio below one favors Metal. A range spanning one leaves the direction uncertain. Selecting additional peers expands the family beyond this correction. Reused inputs and time trends can break the independence assumption.
3. Inspect the raw workload before changing the compiler. [The stream experiment](../leaderboard/stream.py) compares the shipped [Metal branch](../leaderboard/program.kn), a temporary signed mask and [C's absolute difference](../leaderboard/program.c). Each difference fits in -255 through 255. The mask selects the negative differences. The runner verifies random, constant, alternating and ramp inputs against a separate sum, shuffles all three variants within 31 retained blocks and reports all eight contrasts together. A random-input win can coexist with predictable-input regressions. None of the experimental variants replaces public scores.
4. Treat rankings as hypotheses. Retain all slow trials. Re-run the same experiment under a different order, on a quiet machine and with independent builds. Never promote an isolated result to a language-wide win.

## Read the load report

The first two samples capture a baseline. The worker samples again every second by default and after completion. Set `--interval-ms` between 250 and 60000 for the wrapper or self-test. More frequent scans consume more CPU. The summary covers all readings including the baseline. Each interval also gives the overlap with the workload in nanoseconds. Each trial links to an inclusive range of interval indices. **A one-second sample cannot identify what interrupted a one-millisecond job.**

| Signal | Source and limits |
| --- | --- |
| CPU | [Linux procfs](https://docs.kernel.org/filesystems/proc.html) tick deltas per logical CPU, excluding idle and I/O wait from busy time. Governor, energy preference, frequency, available temperature sensors and thermal throttle counts are sampled. Frequency is a driver reading. |
| Processes | Every enumerated PID, keyed by PID and start tick. CPU ticks, last CPU, thread count, approximate RSS, parent, state and accessible I/O. Short-lived jobs can disappear between scans. `tasks_created` includes threads. The private process view sums only consecutive observations. |
| RAM and contention | MemAvailable, swap, dirty pages, major faults, swap I/O and [pressure stall totals](https://docs.kernel.org/accounting/psi.html). Pressure measures stalled time, a different quantity from CPU utilization. |
| Storage | [Whole-device counters](https://docs.kernel.org/admin-guide/iostats.html) for physical devices including NVMe. Sector rates, active milliseconds, in-flight work and weighted queue time. Active time is approximate under parallel I/O. |
| GPU | [NVML](https://docs.nvidia.com/deploy/nvml-api/620/api/group__nvmlDeviceQueries.html) utilization, memory, temperature and device watts on active NVIDIA cards. AMD sysfs when available. Intel frequency and time outside RC6 are separate from [DRM engine time](https://docs.kernel.org/gpu/drm-usage-stats.html). Engine totals only cover visible clients, deduplicated by device and client ID and divided by engine capacity. Descriptor discovery refreshes every ten seconds or on first sight of a process. |
| Power | AC supply state, platform and OS profiles, [battery energy and flow](https://docs.kernel.org/power/power_supply_class.html) and readable [powercap energy](https://docs.kernel.org/power/powercap/powercap.html) deltas by domain. Unreadable and backwards counters yield no rate. Domains can overlap. Battery flow can be zero while the system draws power. |
| Observer | The report includes scan duration, observer CPU including reaped helpers, sampling gaps and peak RSS. CPU share uses one logical core as 100%. This does not quantify all cache, GPU, disk or scheduler interference. |

Review flags include changing power source, profile, CPU policy or online cores, new throttling, any sampled pressure above 5%, a gap over twice the period and observer CPU above 10% of a core. These are screening thresholds. They cannot establish causation. Load includes the work under test. Check flagged windows, repeat under controlled conditions and report both runs. Partial visibility and lack of a wall meter remain explicit even with no flags.

For whole-machine energy, log an independent, clock-synchronized meter with columns `unix_ns,watts`. Run `python3 -m evaluation.observe report build/self.json --meter meter.csv`. The reader requires coverage before and after the workload, increasing timestamps, finite nonnegative watts and gaps no larger than two seconds or the workload duration, whichever is shorter. It rejects wall and monotonic duration differences above 5 ms. It integrates a piecewise linear estimate including background work. Meter calibration and cross-device clock synchronization still require external checks.

`report` verifies file digests and reconstructs conditions from the trace. Digests detect drift. A party controlling both files can replace them. Reproducible input hashes, independent custody and independent replication still matter.

## Measure whether agents get unstuck

Use the [agent accounting plan](../agents/README.md). For each fixed task, compare ordinary diagnostics with a candidate on the same model, seeds, tools, budgets and starting code. Use held-out behavior checks. Count correct completions, wrong acceptances, abandonment, timeouts, repeat diagnostics, checks until first correct result, elapsed time and provider tokens across **all** attempts. Divide total cost including failed work by verified correct completions. A zero denominator stays undefined. Keep the prompt and diagnostic bytes separate from actual token usage. The self-test checks that a diagnostic exists and costs something to obtain. Whether it helps an agent remains unmeasured.
