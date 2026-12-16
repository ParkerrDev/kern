# Data and geometry in Metal Lang

Use one outline for a vector icon, a solid and an offline drawing path. Use the results of a database query in a function. State what the generated program has to prove.

```metallang
icon outline { fP0 0 8 0 8 3 5 3 5 6 0 6 }
solid panel { extrude outline 4 }
path trace { follow outline 600 }

fn main() = panel_vertices()
law count() = main()==2*outline_points()
law shared(i) req 0<=i<outline_points() =
  outline_x(i)==trace_x(i) && outline_y(i)==trace_y(i)
```

Metal Lang compiles [integer lists](../docs/language.md#native-lists), [numeric tables](../docs/language.md#native-integer-tables) and [integer queries](query.md#compile-an-integer-query) directly. The compiler also reads [icons, solids and paths](../docs/language.md#native-geometry). The [complete example](../examples/profile.kn) queries the height of a panel, checks its triangle count and proves the result for every signed index against a [separate specification](../examples/specs/profile.kn).

```sh
make metallang
./metallang build examples/profile.kn --spec examples/specs/profile.kn --order --no-solver -o build/profile
build/profile 2
```

The program prints 8. The experimental Python reader handles mixed tables, text and nulls, file conversion and larger drawings. It preserves supported geometry and integer queries in the source passed to Metal Lang. Laws about coordinates rely on the input decoders and mesh builder. Exported files need separate checks.

## Try the integrated example

Use Python 3.11 or newer on x86-64 Linux. Build the [cross-compiler](../native/desktop) and install the solver. All paths below start at the repository root.

```sh
make solver cross
file=forms/examples/panel.kn
spec=forms/examples/panel.spec.kn
python3 -B -m forms check "$file" --spec "$spec"
python3 -B -m forms build "$file" --spec "$spec" --target x86_64-linux -o build/panel
build/panel 1
```

The [full program](examples/panel.kn) combines all six kinds of declaration. The query selects two sales in the north region and adds their quantities, 3 and 7. Index 1 selects the unit price 12. The program prints 120. The [independent spec](examples/panel.spec.kn) fixes the price for every valid index and requires -1 everywhere else. Changing a quantity or a price breaks the proof. Changing the path can fail the shared coordinate law even if every price is correct.

Use `lower` to see exactly what Metal Lang checks. The export command converts an individual declaration. It does not check the rest of the program or prove properties of the file it writes. Choose `metallang` to export the packed source. Existing scripts can still use `kern` for the same format.

```sh
python3 -B -m forms lower "$file"
python3 -B -m forms export "$file" total json
python3 -B -m forms export "$file" sales csv
python3 -B -m forms export "$file" outline svg > build/panel.svg
python3 -B -m forms export "$file" panel obj > build/panel.obj
python3 -B -m forms export "$file" trace gcode
```

## Save a table and query it later

```sh
python3 -B -m forms export forms/examples/panel.kn sales ktb > build/sales.ktb
python3 -B -m forms query build/sales.ktb 'data ?region=north sum(qty)' --format json
```

The result is `[{"sum_qty":10}]`. The [binary format](storage.md) stores one
typed table per file with a checksum. The [query](query.md#query-a-stored-table)
uses the region and quantity columns and checks the rest of the file.
A [change log](log.md) updates stored tables with crash-safe transactions
of keyed puts and deletes.
See [query time and peak Python allocations](../bench/forms/binary.md#stored-queries)
and the [proofs of encoding and size bounds](../proofs/TableStorage.md).

## What reaches the binary

The same [panel](examples/panel.kn) previously used functions that constructed local arrays. The reader now emits declarations such as `list prices{8 12 14}`. The compiler retains one copy of the prices because the index comes from the caller. It resolves the single row of the query by constant index. The contour and mesh are used only in proofs and need no data in the executable.

| Representation | Translated tokens (o200k_base) | Linux x86-64 bytes | Linux ARM64 bytes |
| --- | ---: | ---: | ---: |
| Local arrays | 866 | 4,009 | 5,956 |
| Native lists | 569 | 890 | 1,084 |
| Native lists and geometry | 207 | 754 | 860 |

These are translated program sizes for one example. The agent's input is unchanged. The counts exclude the external spec, prompts, tools or retries. Run `.venv/bin/python -B -m bench.native_lists --check` with tiktoken 0.14.0 and QEMU. The [measurement](../bench/native_lists.py) uses the same compiler and exact spec for all three representations. It executes seven cases per image and compares [source, spec and image hashes](../docs/native-lists.csv).

## Available declarations

| Form | Example | Numeric functions for a declaration named a |
| --- | --- | --- |
| List | `list a { 8 12 14 }` | `a_count()`, `a(i)` |
| [Table](table.md) | One header line followed by one line per row | `a_rows()`, `a_qty(i)` for a column named qty |
| [Query](query.md) | `query a { sales ?region=north sum(qty) }` | `a_rows()`, `a_sum_qty(i)` |
| [Icon](icon.md) | `icon a { O12 12 8 }` | `a_width()`, `a_height()`, `a_shapes()`, also points and x, y for one polygon |
| [Solid](solid.md) | `solid a { box 8 6 4 }` | `a_vertices()`, `a_faces()`, [exact area, height and volume](solid.md#exact-measurements), x, y, z by vertex and a, b, c by triangle |
| [Path](path.md) | `path a { follow outline 600 }` | `a_count()`, x, y, z, mode and feed by move |

Declare inputs before their uses. A list takes 1 to 256 signed 64-bit integers. All indices start at zero. Each generated lookup has a checked index precondition. Table lookups require a nonempty, non-null integer column. Text and nulls remain available for queries and exports. A native solid exposes up to 508 triangle indices per column. Longer outlines and paths that exceed 256 rows expose only counts and metadata through the reader. An icon needs a single closed straight-edged outline for `extrude` or `follow`. The path uses the original coordinates as whole millimetres, positions at the first point and returns to it after tracing the perimeter. The drawing profile is for offline interchange. It has no machine connection or validation for physical operation.

The reader accepts at most 128 forms, 262,144 table and query cells combined, and 8 MiB each for input and expanded source. See the individual formats for their additional limits. The [comparison](../bench/forms) counts both standalone bodies and named declarations, separately from program and task costs.
