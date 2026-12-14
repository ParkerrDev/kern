# Can a stored table survive a flipped bit?

The KTB1 [reader](../../forms/storage.py) rejected every changed file. With an
independently saved SHA-256, [recovery](../../forms/recovery.py) returned the
original bytes, the changed bit and the correct query answer in **33,536 of
33,536** single-bit trials. It refused all **111,424** two-bit trials. All
404 pairs of clean queries succeeded. No trial timed out or returned an
incorrect success.

| File | Bytes | One bit restored | Two bits refused | Median repair | Extra check on a clean query |
| --- | ---: | ---: | ---: | ---: | ---: |
| Three integers | 17 | 136 | 9,180 | 7.4 µs | 6.1 µs |
| Sales by region | 46 | 368 | 67,528 | 13.1 µs | 11.5 µs |
| Unicode and nulls | 33 | 264 | 34,716 | 12.7 µs | 9.9 µs |
| One page | 4,096 | 32,768 | Outside scope | 16.1 µs | 13.4 µs |

[Plot the timings](https://parkerrdev.github.io/kern/?material=recovery#forms)
or inspect the [summary](../../docs/table-recovery.json) and
[compressed CSV](trials.csv.gz). Each CSV row names the file, operation,
positions, outcome and times in nanoseconds.

## Scope and oracle

The [manifest](fixtures.json) fixes the four encoded digests, independently
specified query answers, target, checkpoint, one-second deadline and exact
enumeration before injection. The first three tables include a version,
schema, column tags and checksum. The last uses a 4,078-byte text cell.
All four require exact single-bit restoration. Every unordered pair is in
scope for files of at most 64 bytes.

Each trial starts from the immutable original. The injector flips the selected
bits, then checks the entire difference as an integer mask. Bit zero is the
low bit of byte zero. A normal query must refuse the changed bytes. The
recovery API receives the same bytes and the original digest. The recorder
compares successful repairs with the original file, checks the reported bit,
then runs the named stored query and compares its typed JSON output. Refusing
a single-bit case fails the run. A changed input stays changed throughout.

This is a public development exercise for [FLT-001 and FLT-002](../../evaluation/catalog/fault_profiles.json).
The independent inventory and evaluation remain open. This run covers one
in-memory boundary of the Python frontend on x86-64 Linux. It assumes a
surviving digest, reader, query engine, host, injector, recorder and oracle.
It does not cover a failing disk, crash durability, corrupted execution,
arbitrary multi-bit correction or the native compiler. There is no estimate
of failure probability in use.

## Timing and replay

For each intact file, 101 pairs alternate which operation runs first.
The baseline is an ordinary validated query. The other operation verifies
the file against the digest, checks its structure and runs the same query.
The final column is the median within-pair difference. Existing files
keep their original layout. Recovery needs a separate 32-byte digest per
file, plus space for the new copy.

`read_ns` measures the ordinary query through result creation or rejection.
`repair_ns` measures the recovery API through verification or refusal.
`query_ns` measures the query after a successful verification. It is zero
on refusal. For controls, `i` is the pair number. Unused positions are -1.
The chart adds repair and subsequent query times per trial before taking
a percentile. Times exclude disk I/O, command startup, injection and oracle
comparisons. The first repair builds the lookup tables. The raw timings
retain that cost. The summary includes minima, medians, nearest-rank 95th
percentiles and maxima.

The measured process took 2.92 s and peaked at 25,944,064 resident bytes
(Linux VmHWM, including Python and the recorder). The prior development
run gave the same counts. Its resource counter included a possible launcher
high-water mark, so this run reads the current image's peak. The separate
host observer recorded a CPU throttle counter increase over six samples
and used about 2.6% of one core. Energy and whole-machine power were
unavailable. Treat the times as local observations under variable load.

Use CPython 3.11 or later on x86-64 Linux. The first command checks the
published enumeration and recomputes the timing summaries from the CSV.
The second injects faults again, retaining a new log even on a failed gate.
Use a fresh output directory for each run.

```sh
python3 -B -m bench.recovery.run --check
python3 -B -m evaluation.observe run -o build/recovery-host.json -- python3 -B -m bench.recovery.run --run build/recovery
make table-test
```

The [Lean proof](../../proofs/TableRecovery.md) covers the CRC model.
[File tests](../../tests/forms_recovery.py) separately exercise the CLI,
the full search limit, invalid files, failed writes and existing output paths.
