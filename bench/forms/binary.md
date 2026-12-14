# Binary table comparisons

Each [adapter](binary.py) writes one [Kern table](../../forms/table.md) to a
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

Kern infers each column's type from its first non-null value. The Arrow
writers use nullable signed 64-bit integers for columns with no values and
for integer columns. They use UTF-8 strings for text. An empty or entirely
null column becomes `ANY` again when read into Kern. Avro uses a null field
for such columns and unions for those with both null and non-null values.
A fixed 16-byte sync marker makes Avro benchmark files repeatable.

Pickle can reference repeated Python objects by identity, so constructing
equal strings separately can change its file size. The benchmark's reader
rejects global names. Only feed these adapters trusted benchmark outputs,
especially for Pickle. No adapter serves as an import path for user files.

## Size and decode measurements

The [storage benchmark](../table_storage.py) compares those nine settings
with Kern text, [KTB1](../../forms/storage.md) and a KTB1 file compressed as
one Zstandard frame. Only the benchmark adds that outer frame. The forms
command reads ordinary KTB1.

Across 19 tables, KTB1 produced seven of the smallest files. KTB1 with
Zstandard produced eight more. Kern text won three and ORC with Zstandard
won one. Decoding favored the other readers. Pickle had the lowest median
on 17 tables. Feather and Parquet with Zstandard each led once.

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
Small timing differences can reflect background load. Neither disk I/O
nor selective queries are timed.

Use the environment above with Python 3.14.10. The first command reproduces
all 228 files and compares sizes and hashes. The second records a fresh
run and replaces both CSVs. Review the files before updating the
[website pins](../../tools/form_reports.py).

```sh
build/binary-venv/bin/python -B -m bench.table_storage --check
build/binary-venv/bin/python -B -m bench.table_storage
```
