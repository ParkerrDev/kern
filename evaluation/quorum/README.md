# Raft majority commit

[Explore results](https://metal-lang.org/leaderboard?suite=Raft+quorum#benchmarks) · [First run](results.json) · [Repeat](repeat.json) · [Runner](run.py)

The [Kova Raft port](https://github.com/kovalang-org/raft/tree/a411f60b3f94867a30a831dd49ee006108e6f8cf) is a consensus library. We call its [majority commit calculation](https://github.com/kovalang-org/raft/blob/a411f60b3f94867a30a831dd49ee006108e6f8cf/src/quorum/majority.kova#L111) on 65,536 independent groups of seven voters. Each answer is the highest log index acknowledged by at least four voters. A missing acknowledgement counts as zero.

| Implementation | First median | Repeat median |
| --- | ---: | ---: |
| [Pomarlang](decisions.pmr) | 2.734 ms | 2.697 ms |
| [Kova](src/main.kova) | 3.281 ms | 3.339 ms |
| [Metal](decisions.metl) | 3.892 ms | 3.893 ms |
| [Kova with Raft](src/main.kova) | 4.839 ms | 4.941 ms |

The first three implementations select the fourth largest value directly. The two Kova cases run the same executable. The `raft` argument selects the library path, which creates one voter set, looks up acknowledgements by ID and calls `MajorityConfig.committed_index` for every group. The other Kova path sorts the seven slots directly. This isolates the cost of using the general library API in this workload. The experiment covers a single decision step. It excludes network traffic, elections, persistence, log replication and end-to-end consensus latency.

## Protocol

A launch reads 32 batches of 2,048 groups from stdin and writes one little-endian 32-bit integer per group. Each voter contributes one little-endian 32-bit index with zero reserved for missing values. The nine deterministic inputs include missing majorities, ties and maximum values. The runner checks every output byte against a descending Python sort, including both warmup blocks. Each of 15 retained blocks shuffles the four fresh processes. Timings include launch, I/O and exit. All 136 processes across both runs passed.

Both runs on CPU 10 of the same Intel Core i9-14900HX recorded CPU pressure and throttling. These local results sit outside the balanced Language Index. Source, compiler, artifact, input and output digests are in the two reports.

## Reproduce

Use the [Language Index toolchains](../leaderboard#repeat-the-experiment) on Linux x86-64 with the same Metal compiler. From a clean checkout containing these drivers, run the following commands. The runner checks the Raft source digest before building. Keep the local host reports private.

```sh
mkdir -p build
git clone --branch v0.1.0 --depth 1 https://github.com/kovalang-org/raft.git build/raft
make metal kern
for run in sample repeat; do
  nice -n 15 python3 -m evaluation.quorum.run --cpu 10 "build/quorum-$run.json"
done
```

## Fixed-trip experiment

The [two binaries](../leaderboard/architecture.md#where-the-time-went) suggested a specific change to try in Metal. [The generator](unroll.py) expands seven insertions into a sequence of comparisons at constant slots. It keeps the same tie rule, input, output, I/O loop and compiler. The original executable matched the digest of the Metal entry above. This separate comparison has its own baseline.

| Run | Original loop | Expanded | Median paired time reduction | Faster pairs |
| --- | ---: | ---: | ---: | ---: |
| [First](expansion.json) | 4.539 ms | 3.722 ms | 13.5% | 18 of 18 |
| [Repeat](expansion-repeat.json) | 3.930 ms | 3.414 ms | 12.7% | 17 of 18 |

Both times are medians. The reduction is one minus the median of the expanded time divided by the loop time within each pair. Each of nine inputs ran in both orders after two warmup pairs. All 80 launches matched the oracle. Both sessions recorded increases in the CPU throttle counter. In the slowest relative pair the expanded version took 16.5% longer.

The executable grew from 1,573 to 4,725 bytes. Try eliminating a repeated load and check before expanding entire loops. This is a source experiment on one machine. No compiler optimization or cross-language ranking changed.

With the same compiler, run the following from the repository root. The tests also cover all 5,040 strict orderings, all 2,187 combinations of zero, one and the largest unsigned 32-bit word, and a truncated final block.

```sh
python3 -m unittest evaluation.quorum.test_quorum
for run in sample repeat; do
  nice -n 15 python3 -m evaluation.quorum.unroll --cpu 10 "build/expansion-$run.json"
done
```
