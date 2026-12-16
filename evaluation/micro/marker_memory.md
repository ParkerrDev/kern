# Memory before and after byte comparisons

**Metal Lang had lower median resident memory than all three external programs on all 304 inputs, both before and after the comparison.** Between the two samples its resident memory grew more than Rust's on 276 inputs and by the same amount on 28. The previous and current Metal Lang builds showed identical median growth on every input.

These observations come from separate executions of the [programs in the suffix study](suffix_retry.md). They describe a single shared Linux x86-64 laptop. Two snapshots cannot establish peak memory, allocation cost or a language ranking.

## Where the bytes went

The [launcher](marker_memory.py) waits for each child to report that it has read and prepared the input. It reads `/proc/PID/smaps_rollup` before acknowledging that marker. It repeats the read when the child reports completion, before allowing it to send its reply. It checks both markers, exit status, stderr and every output byte. Memory collection is separate from [timing](measure.py). The [launcher high-water mark](../../docs/measurements.md) can include memory from the parent, so it has no role in these comparisons.

RSS counts resident memory. PSS divides shared pages among the processes mapping them. Private memory here sums private clean and dirty pages. The table gives KiB at each marker. Each cell takes the median of 608 medians, one for each input and schedule. Larger and smaller inputs carry the same weight.

| Program | Ready RSS | Done RSS | Ready PSS | Done PSS | Ready private | Done private |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Slop with suffix retries | 4,128 | 4,132 | 4,128 | 4,132 | 4,128 | 4,132 |
| Slop 85ce9b3 | 4,128 | 4,132 | 4,128 | 4,132 | 4,128 | 4,132 |
| GCC C | 5,748 | 5,752 | 4,204 | 4,208 | 4,200 | 4,204 |
| Clang C | 5,744 | 5,748 | 4,200 | 4,204 | 4,196 | 4,200 |
| Rust | 6,460 | 6,460 | 4,568 | 4,569 | 4,564 | 4,564 |

The smallest paired median advantage over an external program at completion was 1,612 KiB for RSS, 68 KiB for PSS and 64 KiB for private memory. All three minima were against Clang. These programs include their runtime and library pages. The [C and Rust programs](window_comparisons.py) link libc dynamically. The Metal Lang executables have no dynamic section.

Against prior Metal Lang the new build's median RSS at completion was lower on 10 inputs in both schedules, equal on 110 and higher on 9. The other 175 did not agree across schedules. The largest absolute difference between paired medians was 8 KiB. The two Metal Lang field programs were byte-identical, yet their completion medians differed in at least one schedule on 10 of 16 field inputs. A few KiB is weak evidence of a compiler effect here.

## Changes within a process

Subtract ready from done **in each child**, then take medians. The table counts cases where both schedules agreed. Each metric gave these counts. They are descriptive comparisons without confidence intervals.

| Reference | Slop grew less | Same growth | Slop grew more | Mixed |
| --- | ---: | ---: | ---: | ---: |
| Prior Slop | 0 | 304 | 0 | 0 |
| GCC C | 3 | 233 | 68 | 0 |
| Clang C | 3 | 261 | 40 | 0 |
| Rust | 0 | 28 | 276 | 0 |

For the 16 separate field inputs, Metal Lang and both C builds grew by a median of 4 KiB per case and Rust by zero. The two Metal Lang builds again agreed on growth. Metal Lang's absolute medians were lower than all three external controls at both markers on these inputs too.

### A page calculation that fits these runs

The [page model](marker_layout.py) uses the number of result bytes excluding the status byte. That status follows the second marker. Add the reply's starting offset within a 4,096-byte page, round up to whole pages and subtract one page if the first page was already resident. The calculation matched the RSS change in all 16,000 executions. It was developed after inspecting the observations. Matching totals alone cannot prove the identity of every page.

* **Both Metal Lang builds.** The reply begins at offset 16 after two 1 MiB inputs. A right input longer than 1 MiB minus 16 bytes reaches the reply's first page during preparation.
* **GCC C.** The [prepared executable](history/suffix_retry/windows.json) places the left input at 0x384090 and the reply at 0x4840a0. The left input reaches that page when its length plus 144 exceeds 1 MiB. The reply starts 160 bytes into the page.
* **Clang C.** The input packet starts at 0x4070 and the reply at 0x2040b0. Add the packet's 48-byte header and both input lengths to 112. A value above 2 MiB reaches the first reply page. The output offset is 176.
* **Rust.** The [Rust source](window_comparisons.py) reserves 4 MiB for its output vector before the ready marker. The model assumes a 16-byte offset and a resident first page. A separate GDB check of the mixed 16-byte batch observed a 65,536-byte write 16 bytes into the allocation. Only the first of its 17 pages was present at the ready marker. All 17 were present at completion. The debugger check covered that input only.

The gap in growth depends on when pages become resident. Touching the first reply page before the ready marker could shrink the measured change without reducing the program's total memory use. No benchmark input or compiler layout changed for this experiment.

## Reproduction and limits

The [archive](history/suffix_retry/memory.xz) contains the raw snapshots, launch orders, hashes and aggregate host observations. Two schedules used five rotations of a shuffled program order per case. Each executable occupied every position once per schedule. The order of blocks also varied. This balances positions without covering every possible sequence. Historical labels `Kern` and `Prior` denote Metal Lang with suffix retries and 85ce9b3. Both builds and all three controls used the exact prepared executables and expected replies from the timing study. The 16 field controls use the prepared mode only.

These runs used the same low priority and CPU affinity as the [timings](suffix_retry.md#system-load). CPU 10 ran the children and CPU 6 ran the observer. Both captures reported CPU pressure, rising CPU throttle counters and GPU throttling. One also recorded I/O pressure. Median system CPU use was 13.5% and 12.6%, with RAM use of 41.6% and 42.0%. Each capture had 16 host readings. Short-lived processes can escape observation. Process visibility and GPU monitoring were partial. Wall power and complete energy counters were unavailable. Private process traces remain local.

Recompute the endpoint comparisons and within-process differences from the repository root. The [tests](test_marker_memory.py) check the acknowledgement order, rotations, units, archive and page boundaries.

```sh
python3 -B -m evaluation.micro.marker_memory
python3 -B -m evaluation.micro.marker_layout
python3 -B -m unittest evaluation.micro.test_marker_memory
```

Each tuple counts lower, equal, higher and mixed results for Metal Lang, respectively. The columns give RSS, PSS and private memory. To sample the same programs again, retain the `out` folder from the [timing recipe](suffix_retry.md#evidence-and-replay). Use the revision introducing this report. Choose a logical CPU with at least one other CPU available for observation. Use a fresh private directory on disk. Return to the repository root before running this command. It checks program hashes before execution and leaves the published observations intact.

```sh
python3 -B -m evaluation.micro.marker_memory --collect "$out" --cpu "$CPU" --work "$out/memory"
```
