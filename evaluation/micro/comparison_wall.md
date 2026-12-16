# How much of the process ran between the markers?

**Metal Lang finished sooner than GCC C, Clang C and Rust on all 304 original comparison inputs when timed from process launch through exit.** Between the markers, Metal Lang beat all three on 204 of those inputs. Clang won four and 96 remained unresolved. The [comparison loop change](selected_word.md) showed no clear gain or loss over prior Metal Lang on total process time.

These are two readings of the same executions. This analysis uses a second clock interval recorded by the original harness. We chose to examine it after seeing the first results. This is exploratory evidence on one shared x86-64 laptop. It cannot settle performance in a long-running application or stand in for independent tests.

## Two clocks on the same call

The [launcher](measure.py) sets up the input, output and error files before starting the process clock. It then spawns the program, exchanges markers if requested and waits for the child to exit. The clock includes loading, startup, input, preparation, synchronization, work, output and shutdown. It excludes the parent's fixture setup and subsequent reply check. The files are memory-backed. These times say little about physical disk performance.

For prepared programs the parent starts a second clock after the child signals readiness. It sends a start byte and waits for the done byte. That interval includes synchronization and work. It ends before the child writes the reply. The [program generator](window_comparisons.py) gives the programs matching requests and expected replies. The comparison loop runs in static Metal Lang executables and dynamically linked C and Rust executables, with different storage and startup costs. These readings cannot isolate a particular library, page fault or instruction as the cause.

For example, each input in the [64-offset experiment](line_sweep.md) has about 2 MiB of operands and 1,632 records. The interval between markers accounted for a median of 1.39% of Metal Lang's process time. Comparing the records more quickly can make little difference to the total when each request starts a new process.

## Process times

Cells count **faster / open / slower** for Metal Lang. Joint means faster than all three external programs, unresolved with none faster than Metal Lang, or slower than at least one. The previous Metal Lang build is a separate reference. The original 304 excludes the field controls, repeated batches and 64-offset experiment.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 |
| Batches | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Uneven lengths | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 |
| Earlier distributions | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 |
| Wider records | 0 / 48 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 |
| Changing positions | 0 / 64 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 |
| Matched offsets | 0 / 64 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 |
| **Original 304** | 0 / 304 / 0 | 304 / 0 / 0 | 304 / 0 / 0 | 304 / 0 / 0 | 304 / 0 / 0 |
| Earlier distributions, repeat | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 |
| Changing positions, repeat | 0 / 64 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 |
| All 64 offsets | 0 / 64 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 |
| Fields with markers | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields without markers | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |

Each ratio below divides Metal Lang time by reference time. The first three numeric columns describe 608 point estimates per peer, one for each original input and schedule. The last column gives the largest upper endpoint of their simultaneous intervals. The median gives each case and schedule equal weight.

| Reference | Smallest | Median | Largest | Highest upper limit |
| --- | ---: | ---: | ---: | ---: |
| Prior Slop | 0.9754 | 0.9997 | 1.0220 | 1.0667 |
| GCC C | 0.4000 | 0.7977 | 0.8183 | 0.8516 |
| Clang C | 0.4029 | 0.7941 | 0.8148 | 0.8488 |
| Rust | 0.2667 | 0.7262 | 0.7499 | 0.7847 |

## Where the results differ

The following counts require a win over all three external programs within the stated boundary. An unresolved comparison prevents a joint win. The original comparison losses remain losses for the work between markers.

| Inputs | Faster on both | Only between markers | Only for the process | Neither |
| --- | ---: | ---: | ---: | ---: |
| Original 304 | 204 | 0 | 100 | 0 |
| All 64 offsets | 13 | 0 | 51 | 0 |
| Repeated groups | 30 | 0 | 2 | 0 |
| Repeated positions | 45 | 0 | 19 | 0 |

At width 211 and offset 29, Metal Lang took about 20% more time than Clang between markers and about 20% less for the process. On that input the revised loop beat prior Metal Lang between markers. Both process intervals against prior Metal Lang include one. At width 557 and offset 50, Rust also won between markers and lost on process time. Values in brackets give the simultaneous intervals.

| Input | Reference | Interval timed | Schedule 1 | Schedule 2 |
| --- | --- | --- | ---: | ---: |
| 211-packed-29 | Clang C | Between markers | 1.2023 [1.1316, 1.2764] | 1.2132 [1.1333, 1.2980] |
| 211-packed-29 | Clang C | Process | 0.7934 [0.7715, 0.8141] | 0.8029 [0.7812, 0.8251] |
| 211-packed-29 | Prior Slop | Between markers | 0.8559 [0.8032, 0.9104] | 0.8419 [0.7949, 0.8933] |
| 211-packed-29 | Prior Slop | Process | 0.9918 [0.9644, 1.0207] | 0.9967 [0.9701, 1.0250] |
| 557-sweep-50 | Rust | Between markers | 1.0821 [1.0037, 1.2078] | 1.0946 [1.0239, 1.2183] |
| 557-sweep-50 | Rust | Process | 0.7443 [0.7345, 0.7542] | 0.7482 [0.7389, 0.7642] |

## Time between markers as a share of process time

For each child, divide its time between markers by its total time. Take the median of the 240 fractions for each program, case and schedule. Each cell below is the median of those case and schedule medians. The controls without markers have no inner duration.

| Inputs | Slop | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows | 3.30% | 3.27% | 2.69% | 2.64% | 2.12% |
| Batches | 4.27% | 4.25% | 4.74% | 4.34% | 5.63% |
| Uneven lengths | 5.05% | 5.08% | 5.44% | 5.31% | 7.65% |
| Earlier distributions | 4.03% | 4.00% | 4.08% | 4.03% | 4.03% |
| Wider records | 3.60% | 3.56% | 3.14% | 3.12% | 2.90% |
| Changing positions | 2.86% | 2.87% | 2.57% | 2.55% | 2.48% |
| Matched offsets | 2.11% | 2.09% | 1.94% | 1.93% | 1.90% |
| Groups, repeat | 3.99% | 3.99% | 4.18% | 4.14% | 4.11% |
| Positions, repeat | 3.05% | 3.06% | 2.78% | 2.71% | 2.57% |
| All 64 offsets | 1.39% | 1.40% | 1.09% | 1.04% | 0.93% |
| Fields with markers | 5.67% | 5.66% | 2.85% | 2.95% | 1.78% |

## Replay and limitations

The [replay](comparison_wall.py) checks the original launch orders, reply hashes, raw samples and durations. It requires the inner clock to fit inside the outer clock. Both clocks must measure the same execution. It reuses the [paired estimator](two_fields.py) with the original blocks and seeds. Both schedules must agree, including the two launch-order medians per schedule and the outer limits of the simultaneous 95% intervals from resampling single blocks and groups of six. Each adjustment covers the comparisons within one study, schedule and timing boundary. It does not account for choosing a second boundary after the experiment.

All 496 cases, repeats and controls used five warmups and 240 measured blocks per schedule. Each block ran five programs. The 16 field controls without markers reproduce the exact original estimates. The [source archives](selected_word.md#evidence-and-replay) include the two studies that crossed power profile changes and their repeats. We kept both. The [host summaries](history/selected_word/hosts.json) record CPU pressure and rising throttle counters in all 22 captures. Program labels `Kern` and `Prior` refer to Metal Lang with the selected word change and Metal Lang 2e2722e respectively. No compiler, fixture, executable or timing sample changed for this analysis.

The [compressed results](history/comparison_wall.json.xz) retain the report digests, per-input intervals, verdicts and marker shares. In the results, `prepared` and `process` identify the executable mode. Both use the process clock. Run from the repository root with Python and NumPy. The first command prints the tables. The second recomputes the results from the original compressed trials. The [tests](test_comparison_wall.py) reject malformed durations, altered replies and schedule changes.

```sh
python3 -B -m evaluation.micro.comparison_wall
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.comparison_wall --replay
python3 -B -m unittest evaluation.micro.test_comparison_wall
```
