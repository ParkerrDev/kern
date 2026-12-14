# Two adjacent byte comparisons

On one x86-64 Linux laptop, waiting one more call before CPU detection cut the time for two prepared 4,096-byte fields by 17% in each run. With 8,191 bytes per field the reductions were 15% and 14%. The other five field widths and all seven whole-program comparisons with prior Kern remain open. This is a local development workload outside the fixed suite. It has no acceptance score.

## What changed

GCC, Clang and Rust all called the host's selected memcmp twice. In the prepared images the call sites were 0x13d5 and 0x13f9 for GCC, 0x1518 and 0x1531 for Clang, and 0x19ec0 and 0x19ee1 for Rust. The latter pair uses the same register loaded from the memcmp relocation. This host selected the AVX2 implementation, which tests groups of four 32-byte vectors. Its choice is reusable.

Prior Kern used SSE2 for the first short call, then could spend three CPUID instructions and XGETBV selecting a path for the last call. The [new helper](../../native/task/runtime.s) shares a one-byte counter between search and comparison. With fresh storage, two eligible calls below 8,192 bytes can finish on SSE2. The third starts detection. The [ABI](../../native/task/abi.md#forward-byte-search) describes longer calls, prior decisions and missing storage. Neither the minimum CPU nor the checked slice bounds changed.

## Program results

The [runner](two_fields.py) builds the same operation for both Kern compilers, GCC C, Clang C and Rust. The result is three times the first comparison sign plus the second. This distinguishes all nine sign pairs. Each program must pass those combinations, uneven splits and both short-buffer rejections. Timed requests start at offset 13, have equal first fields and differ on the last byte of the second field. Every launch checks output and exit status.

| Timing | Control | Faster | Open | Slower |
| --- | --- | ---: | ---: | ---: |
| Whole program | Prior Kern | 0 | 7 | 0 |
| Whole program | GCC C, Clang C and Rust | 21 | 0 | 0 |
| Prepared work | Prior Kern | 2 | 5 | 0 |
| Prepared work | GCC C, Clang C and Rust | 16 | 5 | 0 |

The [measurements](two_fields.json) include the open prepared cases against Rust at 8,192, 12,289, 24,983 and 131,072 bytes and against GCC at 131,072 bytes. GCC and Clang are two implementations of C. Whole-program time includes launch and exit. The prepared interval includes pipe synchronization. The two modes use different binaries.

Each of two independent random orders had five warmups and 240 measured blocks. Every permutation of the five programs appears twice per case after warmup. This totals 34,300 launches. The reported ratios are geometric means of Kern time divided by control time in paired blocks. Each run uses 134,400 bootstrap draws with Bonferroni tails over all 56 comparisons. Both the one-block and six-block analyses, both order medians and both runs must agree on the direction. An interval touching one leaves the comparison open.

The prior compiler came from 7f138ba. The candidate adds the dispatch change. The host was an Intel Core i9-14900HX on AC in performance mode. CPU 10 ran the trials at low priority. The observer found CPU pressure and increased throttle counts in both runs. Background work continued. No sample was removed because of load. Process sampling can miss short jobs. These results cannot establish independent performance, energy use or behavior on other CPUs.

## Costs in isolated helpers

The [individual outcomes](byte_dispatch.csv) compare the emitted bytes in warm buffers. These cases isolate dispatch costs and include answer checks and timer overhead. They exclude process startup. Their mix deliberately tests the transition and gives no estimate of production call frequencies.

| Control | Faster | Open | Slower |
| --- | ---: | ---: | ---: |
| Prior Kern | 126 | 1,341 | 149 |
| Bounds-checked libc | 25 | 166 | 1,425 |

All 126 improvements over prior Kern came from two short operations. Longer batches can still pay for detection after the extra narrow pass and atomic update. The largest confirmed slowdown by geometric mean across placements was about 5% for three 8,191-byte searches with the first hit at the last byte. A four-call delay produced 480 wins and 199 losses against prior Kern and a worst confirmed slowdown above 10%. Keeping the existing AVX2 path for repeated short comparisons avoided the large early-mismatch regressions of a separate AVX-only prototype.

Each row uses the same length and position for both helpers. A position equal to the length means no hit or equal slices. The probe alternates comparison direction, copies inputs before timing, randomizes both offsets within 64 bytes, and checks every return. Each timed batch starts unclassified unless specified below.

* `cmpN` and `findN` repeat a comparison or search N times. `csN` and `scN` repeat the indicated pair N times.
* Letter sequences run once. C compares and S searches. D compares up to 2,921 bytes and Q or T searches up to 2,921 bytes.
* `cold` and `hot` force SSE2 and AVX2 search, respectively, for the smaller of 128 and the larger of three and the integer quotient of 1,048,576 by the length. `null` searches once without feature storage.

A and B swap the two Kern helpers in 8 KiB slots. Columns 1 and 2 use the offsets of the ordinary process and prepared CPU fixtures. Kern helper bytes matched the two-field binaries. The offsets reflect the ordinary fixtures. Each placement uses six warmups followed by 60 blocks, ten per ordering of the three controls. Ratios below one favor the candidate. The [paired intervals](copy_intervals.py) use 112,000 resamples with simultaneous 95% bounds within each batch family. Both offsets in both placements must agree. A repeated directional result between identical helpers leaves that case open. There is no correction across families. The 1,616 conditions per control are related observations. The helper study used the same native code on 5980465 before the later WebAssembly change. It also observed CPU pressure and throttling.

## Repeating the program study

Run on Linux x86-64 from the repository root with the standard CPU benchmark prerequisites, NumPy, the offline Cargo dependencies and a permitted logical CPU in `CPU`. Use a new directory for each run. The observer stores local process samples there. Share the reviewed summary only.

```sh
mkdir -p build
study=$(mktemp -d "$PWD/build/fields.XXXXXXXX")
mkdir "$study/prior"
git archive 7f138ba | tar -xf - -C "$study/prior"
make -j1 -C "$study/prior" cross
make -j1 cross
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -B -m evaluation.micro.two_fields "$study/run" --prior "$study/prior/kern-cross" --collect "$CPU"
python3 -B -m evaluation.micro.two_fields "$study/run" --prior "$study/prior/kern-cross"
```

The last command replays the local samples, including warmup validation, schedule order, program hashes, observed inputs and interval calculations. The repository stores summaries. Replaying an old observation also requires its original local artifacts.
