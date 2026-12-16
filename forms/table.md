# Tables

A table body starts with its column names. Each line below the header is
one record. A caret copies the cell directly above it. A tilde is null.

```text
item qty
apples 23
^ -4
pears 2
^ ~
```

## Compile an integer table

The compiler reads tables of up to 64 columns and 256 rows directly. All
cells must resolve to signed integers. The [example](../examples/rates.kn)
copies a district with `^` and selects a fee by row. From the repository root
run the following commands on x86-64 Linux with GNU binutils.

```sh
make metal
./metal build examples/rates.kn --spec examples/specs/prices.kn --order --no-solver -o build/rates
build/rates 1
```

The result is 12. Metal rejects unguarded lookups. See the [language rules](../docs/language.md#native-integer-tables)
for the names and bounds. The [native tests](../tests/native_tables.py)
check all 741 cells in the four numeric tables from the [token study](../docs/form-tokens.csv)
on Linux x86-64 and emulated ARM64. The eight remaining examples contain text or nulls.

## Mixed types and larger tables

The experimental Python reader handles the broader format. Load the
four rows into a fresh in-memory SQLite database and total each item.

```python
from contextlib import closing
from forms.table import parse, to_sqlite

stock = parse("item qty\napples 23\n^ -4\npears 2\n^ ~")
with closing(to_sqlite(stock, "stock")) as db:
    query = "SELECT item, sum(qty) FROM stock GROUP BY item ORDER BY item"
    assert db.execute(query).fetchall() == [("apples", 19), ("pears", 2)]
```

## Reading and writing

`parse(body)` takes the contents between the braces. Use spaces or tabs
between cells and LF or CRLF between records. Blank lines at either end
are optional. A missing cell, extra cell or interior blank line is an error.
The header uses unique names matching `[a-z][a-z0-9_]{0,63}`.

| Input | Value |
| --- | --- |
| `0`, `-23`, `42` | Signed 64-bit decimal integer. Omit plus signs, leading zeros and negative zero. |
| `pacific_northwest` | Bare text matching `[A-Za-z_][A-Za-z0-9_.-]*` |
| `"001"`, `"two words"`, `"~"`, `"^"` | Text in JSON string syntax. Escape line breaks as `\n`. |
| `~` | Null, distinct from the empty string `""` |
| `^` | The previous row's value in this column, including null. Invalid on the first row. |

Text must be valid UTF-8 without NUL. The first non-null value sets a
column's type to INTEGER or TEXT. Mixing types fails before export.
A table built in Python or read from [storage](storage.md#bytes-and-binary64)
can also hold `bytes` and `float` cells, typed BYTES and REAL. They have
no text form, so `encode`, `to_json` and `to_csv` refuse bytes columns.
`Table.columns`, `Table.rows` and `Table.types` are immutable tuples.
`encode(table)` returns a canonical body and abbreviates repeated values
when doing so saves characters. A shorter spelling can still cost the
same number of tokens.

The text forms allow 64 columns, 65,536 rows and 262,144 cells in total.
Both the input and its canonical spelling with all carets expanded must
fit in 8 MiB. Diagnostic line numbers count the header as line 1.

A `Table` built in Python, read from [storage](storage.md) or replayed
from a [log](log.md) can be larger. It holds up to 64 columns and
6,291,456 cells (`MAX_STORED_CELLS`), the most the native reader keeps
for one table. `table.fits_text` says whether the text forms can hold it.
`encode`, `to_json` and `to_csv` refuse a table that does not fit and
name the limit or the first line past it. `to_sqlite` accepts it.

## Export

* `to_sqlite(table, name="data")` returns an open connection. Close it after
  use. The table uses SQLite STRICT and bound values. Columns containing
  only nulls get ANY affinity. SQLite reserves the `sqlite_` name prefix.
* `to_json(table)` emits compact JSON records in row order. A header alone
  produces an empty array. Use a reader with exact i64 support for large
  numbers.
* `to_csv(table)` emits a header and CRLF-terminated records. Null is an
  unquoted empty field. Empty text is a quoted empty field. CSV readers
  can collapse those values or skip blank lines. Use the Metal body to
  preserve types and nulls across readers.

Run `python3 -B -m unittest discover -s tests -p forms_table.py` to check
the format and exports.
