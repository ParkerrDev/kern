# Binary table comparisons

Each [adapter](binary.py) writes one [Metal Lang table](../../forms/table.md) to a
complete file in memory. The reader gets only those bytes. A round trip must
preserve names, column order, row order, types and values. Count every byte,
including headers, sync markers, dictionaries, metadata, indexes and padding.
This measures the cost of storing one table per file. On small inputs the
metadata can outweigh the data.

## Reproduce the checks

From the repository root with uv, create a separate environment for the
optional benchmarks.

```sh
uv venv --python 3.14.10 build/binary-venv
uv pip install --python build/binary-venv/bin/python pyarrow==26.0.1 fastavro==1.14.0
build/binary-venv/bin/python -B -m bench.forms.binary
```

The check runs the [12 pilot tables](../form_tables.py) and five boundary
cases through all nine settings. It also writes each input twice and compares
the bytes. The extra cases cover a header without rows, nulls alone, both
signed 64-bit endpoints alongside empty and missing text, a 400,000-byte
Unicode string and 65,536 rows. Byte reproducibility applies to the tested
environment and the same in-memory values. Library upgrades can change file
sizes and encodings.

## Settings

| Format | Representation | Additional run |
| --- | --- | --- |
| Parquet | Native schema, dictionary encoding and statistics enabled. Omit the optional duplicate Arrow schema. | Zstandard |
| Feather | Version 2 with the Arrow schema. | Zstandard |
| ORC | Native columns, row indexes and statistics with the writer defaults. | Zstandard |
| Avro | Object container file with a record schema, long integers, strings and explicit nulls. | Deflate |
| Pickle | Python protocol 5 encoding of the two tuples of column names and rows. | None |

`CODECS` uses each format's structural encodings without extra compression.
`COMPRESSED` adds the listed variants at library default levels. A variant
can cost more on small tables. Each mapping pairs a writer taking a `Table`
with a reader returning a new validated `Table`. The measured conversion
includes the work of moving between the library's native objects and Python
tuples. It cannot establish query performance or the cost of accessing just
one column.

Metal Lang infers each column's type from its first non-null value. The Arrow
writers use nullable signed 64-bit integers for columns with no values and
for integer columns. They use UTF-8 strings for text. An empty or entirely
null column becomes `ANY` again when read into Metal Lang. Avro uses a null field
for such columns and unions for those with both null and non-null values.
A fixed 16-byte sync marker makes Avro benchmark files repeatable.

Pickle can reference repeated Python objects by identity, so constructing
equal strings separately can change its file size. The benchmark's reader
rejects global names. Only feed these adapters trusted benchmark outputs,
especially for Pickle. No adapter serves as an import path for user files.

## Size and decode measurements

The [storage benchmark](../table_storage.py) compares those nine settings
with Metal Lang text, [KTB1](../../forms/storage.md) and a KTB1 file compressed as
one Zstandard frame. Only the benchmark adds that outer frame. The forms
command reads ordinary KTB1.

Across 19 tables, KTB1 produced seven of the smallest files. KTB1 with
Zstandard produced eight more. Metal Lang text won three and ORC with Zstandard
won one. Pickle had the lowest median decode time on 15 tables.
KTB1 led on indices, dense integers, sensor readings and random signed
integers. For sensor readings, the KTB1 medians with and without Zstandard
were less than 1% apart. Treat such close rankings with caution.

| Input | Rows | KTB1 bytes | KTB1 with Zstandard | ORC with Zstandard |
| --- | ---: | ---: | ---: | ---: |
| Sensor readings | 4,096 | 7,846 | 181 | 1,049 |
| Random signed integers | 4,096 | 131,095 | 131,110 | 131,753 |
| Part labels | 4,096 | 55,622 | 2,996 | 3,391 |
| [Desktop results](../../docs/desktop.csv) | 30 | 3,528 | 2,088 | 3,872 |
| [Token results](../../docs/form-tokens.csv) | 246 | 18,723 | 11,316 | 10,958 |

The corpus starts with 12 [token examples](../form_tables.py), an empty
table and a table with signed endpoints and nulls. The five inputs above
complete the set. The sensor generator repeats site names, advances time
in fixed steps and inserts regular gaps. These patterns compress
especially well. They helped guide the integer codec design. Treat this
as a development sample. It does not predict the size of a new database.

Each file is written twice to check reproducibility. The benchmark verifies
the decoded table before timing. Each of seven rounds shuffles the readers
in a seeded order. One sample runs from the in-memory bytes through
decompression, reconstruction of Python rows and validation of the full
table. A separate equality check follows each timed read. The
[raw timings](../../docs/table-decode.csv) include every observation in
nanoseconds. The [size report](../../docs/table-storage.csv) includes the
SHA-256 of each file. Results come from one shared Linux x86-64 machine
with a Core i9-14900HX, CPython 3.14.10 and Python's Zstandard 1.5.7.
The run used logical CPU 8 and a fixed Python hash seed. Small timing
differences can reflect background load. This comparison measures full
reads from memory. The separate KTB1 study below measures queries.

Use the environment above with Python 3.14.10. The first command reproduces
all 228 files and compares sizes and hashes. The second records a fresh
run and replaces both CSVs. Review the files before updating the
[website pins](../../tools/form_reports.py).

```sh
build/binary-venv/bin/python -B -m bench.table_storage --check
PYTHONHASHSEED=0 nice -n 12 taskset -c 8 build/binary-venv/bin/python -B -m bench.table_storage
```

## Reader comparison

The [paired benchmark](../table_reader.py) reads the same bytes in one
process with the [original reader](https://github.com/ParkerrDev/metal-lang/tree/dd98abb29abcf831d55ceec0543a6d2db925126e/forms)
and the current reader. It checks the original files against pinned hashes
before importing them. Each reader gets an untimed correctness check and
a separate memory run. Ten timing rounds alternate forward and reverse
order, rotating the starting reader after each pair. Every timed read ends
before an equality check of the schema, types and all rows. The
[observations](../../docs/table-reader.csv) include input digests.

The original median divided by the current median ranged from 1.10 to
57.86 across the 19 tables. The median of those 19 ratios was **4.35**.
Each table gets one vote regardless of size. These timings are separate
from the seven-round comparison with other formats above. All formats
benefited from the faster shared table validation in that comparison.
The KTB1 decoder checks types while reading columns, so it can freeze
the result without repeating a row-by-row type pass.

| Input | Original median | Current median |
| --- | ---: | ---: |
| Empty table | 3.54 µs | 3.23 µs |
| Sensor readings | 19.89 ms | 1.31 ms |
| Random signed integers | 24.41 ms | 0.42 ms |
| Part labels | 12.24 ms | 2.82 ms |
| Desktop results | 289.68 µs | 75.59 µs |
| Token results | 2.95 ms | 0.53 ms |

The differential check changes individual bits and truncates payloads
at seeded positions. It recomputes each checksum to exercise validation
past the checksum gate. Full reads and direct counts agreed with the
original reader on 1,300 valid and 1,638 invalid variants. Some bit changes
produce another valid table. A valid checksum cannot establish authenticity.

## Stored queries

These eight examples compare the original code with two paths through
the current implementation. The full path decodes the whole table before
calling `evaluate`. The direct path calls `evaluate_stored`. Both current
paths use the same query operators. The direct reader can leave unused
columns out of the rows passed to the query, and an unfiltered count
can use the validated row count. Each path checks the whole file.

| Query | Full median | Direct median | Full peak bytes | Direct peak bytes |
| --- | ---: | ---: | ---: | ---: |
| Sum northern temperatures | 2.64 ms | 2.08 ms | 782,288 | 72,506 |
| All sensor readings | 4.06 ms | 3.92 ms | 1,013,131 | 784,939 |
| Smallest and largest integers | 2.37 ms | 1.92 ms | 1,108,348 | 183,437 |
| Count parts by region | 4.69 ms | 4.24 ms | 804,180 | 637,784 |
| Build size by program | 120.34 µs | 123.07 µs | 19,084 | 12,609 |
| Metal Lang tokens by category | 691.10 µs | 681.94 µs | 100,817 | 60,478 |
| Maximum in the last 1,536 rows | 19.68 ms | 13.44 ms | 17,497,587 | 5,470,295 |
| Count all 65,536 rows | 8.88 ms | 0.28 ms | 17,497,587 | 3,827 |

The last two queries use a generated four-column table at the 262,144-cell
limit. It contains a sequential ID and three columns of random signed
integers. The direct count can check the ID run and fixed-width payload
lengths without constructing individual integers. Other encodings can
require more work. On the 30-row desktop input the direct path took about
3 µs longer. The token query differed by less than 2%.

Peak bytes come from one separate Python `tracemalloc` run per reader and
query, with the output still live. They exclude the input bytes already in
memory, allocations outside the tracer and other process overhead.
The benchmark measures neither disk I/O nor peak resident memory. These
are development examples on one host. They cannot establish independent
performance targets for Metal Lang or compare database engines.

Use a checkout with the baseline commit available. The first command
checks the readers and mutations. The second replaces the paired CSV.
Choose an available CPU if logical CPU 8 is unavailable.

```sh
build/binary-venv/bin/python -B -m bench.table_reader --check
PYTHONHASHSEED=0 nice -n 12 taskset -c 8 build/binary-venv/bin/python -B -m bench.table_reader
```
