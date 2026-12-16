# Can a stored table survive a flipped bit?

The KTB1 [reader](../../forms/storage.py) rejected every changed file. With an
independently saved SHA-256, [recovery](../../forms/recovery.py) returned the
original bytes, the changed bit and the correct query answer in **33,536 of
33,536** single-bit trials. It refused all **111,424** two-bit trials. All
404 pairs of clean queries succeeded. No trial timed out or returned an
incorrect success.

| File | Bytes | One bit restored | Two bits refused | Median repair | Extra check on a clean query |
| --- | ---: | ---: | ---: | ---: | ---: |
| Three integers | 17 | 136 | 9,180 | 7.3 µs | 6.3 µs |
| Sales by region | 46 | 368 | 67,528 | 12.3 µs | 11.1 µs |
| Unicode and nulls | 33 | 264 | 34,716 | 14.4 µs | 12.9 µs |
| One page | 4,096 | 32,768 | Outside scope | 17.6 µs | 12.4 µs |

[Plot the timings](https://parkerrdev.github.io/metal-lang/?material=recovery#forms)
or inspect the [summary](../../docs/table-recovery.json) and
[compressed CSV](trials.csv.gz). Each CSV row names the file, operation,
positions, outcome and times in nanoseconds.

A separate [regression test](../../tests/forms_recovery.py) covers a 47-byte
record with raw bytes, nulls, an empty string of bytes, a repeated value,
negative zero, a NaN payload and positive infinity. The test checks exact
restoration for all 376 single-bit changes and refusal for all 70,500
distinct two-bit changes. Those cases are separate from the timed campaign.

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

The measured process took 3.05 s and peaked at 25,808,896 resident bytes
(Linux VmHWM, including Python and the recorder). This rerun follows the
addition of binary and floating-point columns to the reader. The original
four files and expected outcomes are unchanged. They do not exercise the
new column types. All outcome counts matched the prior run.
The host observer recorded CPU pressure and an increase in the throttle
counter over six samples. It used about 3.8% of one core. Energy and
whole-machine power were unavailable. Treat the times as local observations
under variable load.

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
