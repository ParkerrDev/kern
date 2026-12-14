# Queries

The forms reader evaluates a query against one earlier table or query.
Here, filtering out quantities below two leaves three sales. Grouping
them by region puts north first with a total of ten.

```kern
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

The example law checks the resulting Kern program. The Python query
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

## Limits and checks

Each query body can use up to 8,192 UTF-8 bytes and 16 filters. Results
follow the table limits, including unique column names of up to 64
characters. A column can appear only once in the sort order. The reader
has no SQL passthrough, joins, writes or arbitrary expressions.

Call `forms.query.evaluate(body, tables)` with a dictionary of named
`Table` objects. Run `python3 -B -m unittest discover -s tests -p forms_query.py`
for SQLite comparisons, limit checks and invalid queries.
