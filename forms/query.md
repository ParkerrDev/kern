# Queries

## Compile an integer query

Metal can evaluate a query while compiling a pure program. This example
drops the refund, groups five sales by district and sorts the three
totals. The second total is 12.

```metal
table sales {
  district fee
  2 3
  1 8
  2 9
  3 14
  1 -7
}
query totals { sales ?fee>=0 district sum(fee) count() +sum_fee }
fn main(i) = if 0<=i<len(totals) {totals_sum_fee[i]} else {-1}
law pair() = totals_count[1]==2
```

Build [the program](../examples/totals.kn) with a
[separate specification](../examples/specs/prices.kn) that requires
8, 12 and 14 at indices 0, 1 and 2, and -1 everywhere else.

```sh
make metal
./metal build examples/totals.kn --spec examples/specs/prices.kn --order --no-solver -o build/totals
build/totals 1
```

The compiler accepts a preceding [integer table](table.md#compile-an-integer-table),
query or [coordinate source](../docs/language.md#native-geometry) as input. It evaluates the filters, aggregates and sort keys
below with signed integers. The result uses the same checked column
reads and row counts as a table. A projection or grouped result can
have zero rows. Its columns have length zero and no index is valid.
A count without groups returns zero when there are no matching rows.
An empty ungrouped sum or extremum requires null, which the native
compiler rejects. Use the forms reader for text, nullable data or
larger inputs.

The program retains only the column read at a variable index. On each
of six desktop targets, this example produces the same executable bytes
as a [three-word list](../examples/prices.kn). Run `make desktop-test`
for the comparisons. The exact specification checks the observable
answer for every signed index. The [Lean model](../proofs/Queries.lean)
checks signed prefix sums, filtering and stable insertion by a single
key. It assumes correctly identified groups and comparison results.
The parser and compiler implementation remain trusted.

## Mixed tables


The forms reader evaluates a query against one earlier table, query or coordinate source.
Here, filtering out quantities below two leaves three sales. Grouping
them by region puts north first with a total of ten.

```metal
table sales {
  id region qty
  1 north 3
  2 ^ 7
  3 west 5
  4 east ~
}
query totals { sales ?qty>=2 region sum(qty) count() -sum_qty }
fn main() = totals_sum_qty(0)
law top() = main() == 10
```

The result is another [table](table.md).

```text
region sum_qty count
north 10 2
west 5 1
```

The example law checks the resulting Metal program. The Python query
reader runs before compilation and remains trusted.

## Read a query from left to right

| Part | Example | Meaning |
| --- | --- | --- |
| Source | `sales` | Read an immutable table. |
| Filters | `?qty>=2 ?region=north` | Keep rows matching every condition. |
| Projection | `id qty` | Return the named columns in this order. Use `*` alone for all columns. |
| Aggregation | `region sum(qty)` | Each distinct combination of bare output columns becomes a group. |
| Ordering | `-sum_qty +region` | Highest total first, then lowest region name. Only output columns are visible here. |

Separate terms with whitespace. Filters and ordering are optional. The
reader accepts `=`, `!=`, `<`, `<=`, `>` and `>=` against a table literal
of the same type, including quoted text such as `?region="north east"`.
Use `=~` and `!=~` to test for null and present values. Every other
comparison excludes nulls. Text uses case-sensitive Unicode code point
order. Ascending order puts nulls first. Ties preserve source order or
the order in which groups first appeared.

`count()` counts rows. `count(qty)`, `sum(qty)`, `min(qty)` and `max(qty)`
ignore null cells. These expressions produce columns named `count`,
`count_qty`, `sum_qty`, `min_qty` and `max_qty`. A sum checks every
intermediate result in input order against signed 64-bit bounds. A group
without values has zero counts and null sums and extrema. On empty input,
an aggregate without grouping columns returns one row. Grouped queries
return no rows.

## Query a stored table

Use the same expressions with a [KTB1 file](storage.md). Its source name
is always `data`. The example below sums quantities in the north region.

```sh
python3 -B -m forms export forms/examples/panel.kn sales ktb > build/sales.ktb
python3 -B -m forms query build/sales.ktb 'data ?region=north sum(qty)' --format json
```

The command calls `forms.query.evaluate_stored(body, data)` with the
expression and the complete file bytes. It checks the whole file, including
unused columns, before returning a result. It keeps the columns used by
predicates, grouping keys, projections and aggregates. A checksum, invalid
UTF-8 or integer error in an unused column still rejects the query. The
file has the [storage limits](storage.md#limits-and-checks), so it can hold
more rows than the text forms.

Aggregates keep a running value per group and output field. A plain
`data count()` can return the validated row count without building rows.
The reader still needs the whole input file in memory. The
[query study](../bench/forms/binary.md#stored-queries) compares time and
peak Python allocations with reading all rows first.

## Limits and checks

Each query body can use up to 8,192 UTF-8 bytes and 16 filters. The native compiler counts whitespace between the braces. Results
are tables with unique column names of up to 64 characters. Printing one
as text, JSON or CSV applies the [text limits](table.md). A column can appear only once in the sort order. The reader
has no SQL passthrough, joins, writes or arbitrary expressions.

Call `forms.query.evaluate(body, tables)` with a dictionary of named
`Table` objects. Run `python3 -B -m unittest discover -s tests -p forms_query.py`
for SQLite comparisons, limit checks and invalid queries.

## Query token study

The [ten tasks](../bench/query_tokens.py) start with the same three
integer columns. One task asks for the sum and count per department,
ordered by total quantity. Equal totals keep their first appearance
order. SQLite uses the earliest row number to break ties.

```metal
query q{t dept sum(qty) count() -sum_qty}
```

```sql
select dept,sum(qty),count(*) from t group by dept order by 2 desc,min(rowid)
```

| Tokenizer | Metal body | Metal named | SQLite | Brief and Metal named | Brief and SQLite |
| --- | ---: | ---: | ---: | ---: | ---: |
| o200k_base | 104 | 141 | 165 | 522 | 546 |
| cl100k_base | 104 | 139 | 165 | 520 | 546 |
| p50k_base | 131 | 170 | 197 | 574 | 601 |

Each total adds ten separately encoded queries. Metal named includes
`query q{…}`. SQLite uses the SELECT alone. The last two columns
add the separately encoded task brief to each query. On all three
tokenizers the named form used fewer tokens on seven tasks, tied on
one and used more on the row count and summary tasks. The
[CSV](../docs/query-tokens.csv) includes the exact text, counts and
hashes of the inputs and ordered results.

The test generates seven tables of 1 to 256 rows with shuffled IDs.
It compares every ordered result with SQLite, ignoring column names.
On x86-64 and ARM64 the [compiler test](../tests/native_queries.py)
compares the executable with a second build that embeds the expected
values directly. An empty result is checked by row count. This is a
public syntax study. It excludes data setup, prompts beyond the brief,
tool calls, retries and execution cost. No agent attempts were measured.

```sh
make table-test
.venv/bin/python -B -m bench.query_tokens --check
```

Use tiktoken 0.14.0 to reproduce the counts.
