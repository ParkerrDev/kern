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

The executable grew from 1,573 to 4,725 bytes. The [follow-up](#reusing-a-checked-word) tests eliminating a repeated load and check. This is a source experiment on one machine. No compiler optimization or cross-language ranking changed.

With the same compiler, run the following from the repository root. The tests also cover all 5,040 strict orderings, all 2,187 combinations of zero, one and the largest unsigned 32-bit word, and a truncated final block.

```sh
python3 -m unittest evaluation.quorum.test_quorum
for run in sample repeat; do
  nice -n 15 python3 -m evaluation.quorum.unroll --cpu 10 "build/expansion-$run.json"
done
```

## Reusing a checked word

In the original x86-64 insertion loop, the comparison loaded a word at file offset `0x2de`. The next store checked and loaded the same word again at `0x311`. Pomarlang with Clang used fixed displacements after expanding the loop. For example, its comparisons near `0x2000` and `0x2012` kept the word in RDI for the following store.

The [optimized compiler](../../src/task_repeat.s) now matches the complete descending shift, including both checked reads, register identities, signed comparison, addresses, capacities, trap targets, store and decrement. The index must be in R8 through R11. Any extra instructions, including a call or a write between reads, leave the original loop intact. The compiler does not depend on a voter count or buffer name.

The positive index test still comes first. Checking `j <= source_count` then proves the first read at `j-1` fits. Every back edge decreases the index and skips zero. Each iteration loads a fresh word into RAX. Only a successful comparison reaches the destination check, which still rejects `j >= destination_count`. The [Lean model](../../proofs/WordShift.lean) proves the step and index facts for arbitrary integer values. The [native tests](test_quorum.py) check machine code, source locations, aliasing, intervening effects and traps. The proof does not cover instruction decoding or the compiler matcher.

## Selecting the fourth value directly

Split six votes into two triples. Remove the smaller of their minima and the larger of their maxima. Those are the two extremes of the six. Pair the four survivors. The larger pair minimum and smaller pair maximum are the two middle values, in either order. Taking their median with the seventh vote returns the fourth of seven.

[Metal](middle.metl) and [Pomarlang](middle.pmr) implement this selection without a data-dependent insertion loop. The [threshold proof](../../proofs/Seven.lean) shows that the result reaches an arbitrary integer threshold exactly when at least four votes reach it. It checks all 128 Boolean combinations after replacing minimum by AND and maximum by OR. It models the arithmetic expression only. The timed programs retain the original stream protocol. These are separate experiments from the Language Index and token studies.

| Program | Executable bytes | [First median](paired.json) | [Reverse median](paired-repeat.json) |
| --- | ---: | ---: | ---: |
| Metal insertion before the compiler change | 1,573 | 3.626 ms | 3.586 ms |
| Metal insertion after the compiler change | 1,495 | 3.200 ms | 3.174 ms |
| Pomarlang insertion | 11,968 | 2.389 ms | 2.380 ms |
| Metal direct selection | 2,029 | 0.793 ms | 0.779 ms |
| Pomarlang direct selection | 11,544 | 0.732 ms | 0.708 ms |

The compiler change reduced median paired wall time by 11.7% and 11.8%. All 180 retained pairs improved. Changing the algorithm in Metal saved another 75.1% and 75.4% but added 534 bytes. Against Pomarlang using the same selection algorithm, Metal took 10.6% longer in both paired comparisons and was faster in only 10 of 90 blocks each time. Ratios use measurements within each block, so they can differ from ratios of the displayed medians.

Each run used two warmup blocks and 90 retained blocks on CPU 10. Each input saw every program twice in every position and every ordered pair of neighbours twice. The repeat reversed the order of the ten schedules. All 920 launches matched the independent oracle. Both sessions recorded CPU pressure and increased throttle counters. The second also recorded I/O pressure. These are descriptive results from one host. Independent replication and acceptance remain open.

### Repeat the paired study

Use the [runner](paired.py) with the compiler from `07b623f2` and the original toolchains above. The runner checks the original Metal and Pomarlang artifact hashes. It checks all permutations and boundary cases plus truncated input for every program before timing. Store the private host and process observations outside the published directory.

```sh
prior=$(mktemp -d)
git archive 90032a6c src native Makefile | tar -C "$prior" -xf -
make -j1 -C "$prior" metal
make -j1 metal
lean -j1 -DwarningAsError=true proofs/WordShift.lean
lean -j1 -DwarningAsError=true proofs/Seven.lean
python3 -m unittest evaluation.quorum.test_quorum
nice -n 15 python3 -m evaluation.quorum.paired --cpu 10 --prior "$prior/metal" build/first.json
nice -n 15 python3 -m evaluation.quorum.paired --cpu 10 --prior "$prior/metal" --reverse build/second.json
```
