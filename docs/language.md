# Writing Metal

Save new Metal programs and rules as `.metl`. The compiler also reads existing `.mlang`, `.pig` and `.kn` files without a rename. Install the [VS Code grammar](../editors/metal-lang/) for syntax highlighting.

To try the [function from the film](../examples/abs.metl), run these commands from a built checkout with the solver installed. The [rule](../examples/abs.spec.metl) defines the expected result independently.

```sh
./metal check examples/abs.metl --spec examples/abs.spec.metl
./metal build examples/abs.metl -o build/abs
./build/abs -1
```

## Commands

For programs with command-line arguments, files and byte streams, see [Metal tasks](tasks.md). A task build uses `metal build FILE --io`. Add `--workers` for [bounded process groups](tasks.md#worker-groups) with optional [work sharing](tasks.md#sharing-work) or `--net` for a network task. These two options are mutually exclusive. The following rules describe pure programs.

```text
metal check FILE [--laws FILE [--strict] | --spec FILE] [--order] [--no-solver] [--raw|--parallel]
metal build FILE [--laws FILE [--strict] | --spec FILE] [--order] [--no-solver] [--raw|--parallel] [-o PATH]
metal build FILE --target wasm32 [--batch [--simd]] [-o PATH]
metal build FILE --target wasm32 --io --stream [-o PATH]
metal build FILE --spec FILE --module [--order] [--no-solver] [-o PATH]
metal smt FILE [--laws FILE [--strict] | --spec FILE] [--raw|--parallel]
metal assumptions FILE [--target x86_64|aarch64|wasm32]
metal check|symbols|smt|build FILE --policy FILE [--target x86_64|aarch64|wasm32]
metal session [--incremental]
metal audit EXECUTABLE
metal synth search|encode|decode|replay ...
```

[Synthesis](../synthesis) searches a bounded subset of pure Metal using 16-bit instruction tokens. The emitted source builds with the standard compiler. Provide a separate specification to check correctness beyond the supplied rows. The [graph synthesis frontend](../synthesis/evolution.md) accepts sketches with typed holes and emits complete Metal expressions.

`check` accepts a library or a file of mathematical declarations. `build` also requires an entry point. The default destination is `a.out`. An existing executable stays in place if verification fails. `smt` prints the generated SMT-LIB for inspection without running the solver or certifying the program. The output includes symbolic obligations and law queries. Locally discharged arithmetic bounds need no queries.

`--no-solver` refuses a build with outstanding obligations. `--laws` appends a separately maintained file of laws and impossibility claims. At least one claim must reference a program function. Keep this file under separate review when delegating implementation changes. A weak law can still permit a wrong program.

Use [`--target wasm32`](web.md) for the browser or Node. Add `--batch` to run rows or render pixels in one call. Pure web builds support the same law and specification flags. Use [`--io --stream`](web.md#process-a-byte-stream) for a task that consumes and returns bounded byte buffers. E08 identifies unsupported target combinations and native-only operations.

Use `--target x86_64` (the default) or `--target aarch64` with the [cross-compiler](../native/aarch64/README.md). It emits code directly for either Linux target.

Use `--module` with an exact spec to emit a pure native function for a host application. The output is a KPM1 file with a checked entry offset, stack bound and CRC32C. Run `metal audit` on the module before linking. Modules exclude raw code, tasks, parallel execution, source maps and sessions. The [desktop builder](../native/desktop) supplies command-line hosts for Windows and macOS. The [Rune example](../rune) calls the same interface from GTK.

Use [compiler sessions](session.md) for repeated checks and builds from one trusted client. Use [incremental sessions](session.md#rechecking-edited-definitions) to recheck changed proof scopes. The default commands stay independent and never read previous proof results.

## Name lookup

Names start with an ASCII letter or underscore and can contain digits after
the first byte. A name may occupy up to 1,024 bytes. See the [lexer checks
and build measurements](lexer.md) for boundary tests and the cost of scanning.

Functions, definitions, axioms and laws share a table with natural number and sequence declarations. Each name becomes visible after its body has been checked. A function can call earlier functions. A call to itself or a later declaration gives E17. Inductive proofs have their own rules for recursion.

Parameters and local bindings stay visible until their scope ends. An inner binding cannot hide a live one (E15). Sibling branches may reuse the same spelling. Task helpers and local variables use a separate table. Task keywords such as `read` remain available as names in pure functions.

The compiler accepts up to 131,072 entries in the declaration table and 4,096 simultaneously live entries in each binding table. The 8 MiB source limit per file, identifier length of 1,024 bytes and other [storage limits](security.md) still apply. E01 reports exhausted capacity. Each declaration consumes its header and actual parameter types in a shared 32 MiB table. Wide signatures can fill the table before the count limit.

A pure function can return another function's result directly. When the target needs at most as many argument slots, Metal evaluates all arguments from left to right, reuses the incoming slots and jumps to the target after restoring the frame. The [stack check](verification.md#tail-calls) still counts any nested calls that computed those arguments. Recursion remains disallowed.

On x86-64 a pure function such as `fn cap(x)=if x>100 {100} else {x}` can pass its result straight to the next function in a register. The compiler can combine consecutive calls without changing how an agent writes the function, its preconditions or its laws. See [register calls](verification.md#register-calls).

## Values and expressions

Declare a function before its callers. Parameters and results default to signed 64-bit integers. A function returns its last expression. There are no implicit Boolean conversions, missing branches or discarded expression statements.

```metal
fn positive(x):bool = x > 0
fn main(x) = {
  let ok = positive(x);
  if ok { x } else { 0 }
}
```

Use braces to group a sequence of immutable `let name = value;` and `prove claim;` statements followed by a result. Shadowing, duplicate declarations, unbound names, unused parameters and unused locals fail compilation. A use in a contract counts. Separate declarations with whitespace or an optional semicolon. Comments begin with `#` or `//`.

| Form | Meaning |
| --- | --- |
| `i64` | Default runtime integer |
| `x:u8`, `x:i32` | Parameter with a narrower required range, stored as i64 |
| `bool` | Exactly `true` or `false` |
| `enum Phase { Queued, Sent }` | A named type with two values, `Phase.Queued` and `Phase.Sent` |
| `x:int`, `x:nat` | Mathematical integer or nonnegative integer in proofs and definitions |
| `[3,5,7]` | Local move-only array of 1 to 256 integers |
| `list a{3 5 7}` | Immutable declaration of 1 to 256 signed 64-bit integers |

Use `i64`, `bool` or a declared enum for explicit runtime return types. The operators from weakest to strongest are `||`, `&&`, equality `== !=`, comparisons `< <= > >=`, addition and subtraction, multiplication and division `* / %`, then unary `!` and `-`. Binary operators associate left, except for chains of ordered comparisons in pure expressions. Boolean operators short-circuit. Signed division truncates toward zero. The remainder has the dividend's sign. A zero divisor or unrepresentable runtime quotient fails verification even for remainder. Arithmetic in a specification uses mathematical integers. Decimal literals must fit i64.

An executable accepts one signed decimal per parameter of `main`, from zero to 32 parameters. Each must be an unrestricted i64. The result must also be i64. An invalid argument list, invalid digit or range error exits with status 64. Success writes a decimal and newline to standard output.

In pure expressions, `bit(x,y)` computes bitwise AND, `bor(x,y)` OR, `bxor(x,y)` XOR and `bnot(x)` the complement. Each takes signed 64-bit words and returns the signed interpretation of the 64 result bits. For example, `bnot(0)` is `-1`. Even in a law, Metal must establish that each operand fits i64 before converting it to bits. A previously declared function with one of these names takes precedence. See [bitwise laws](#bitwise-laws) and [native instructions](#native-instructions).

### Chained comparisons

In pure functions, contracts and laws, write `lo <= x < hi` to check a half-open interval. Each operand runs once, from left to right. A false comparison skips every remaining operand. Each later operand must be safe when the earlier comparisons hold.

```metal
fn main(x) = int(0 < x <= 10/x)
law small(x) = (main(x)==1) == (1 <= x <= 3)
```

The first comparison protects the division. Changing it to `0 <= x` admits zero and produces E31. You can mix `<`, `<=`, `>` and `>=`. Equality applies to the resulting Boolean. Parentheses around a comparison end the chain. Each additional link consumes a level of the expression nesting limit. Task expressions still use explicit conjunctions.

Use `int(predicate)` to turn a Boolean into an integer. False gives 0 and true gives 1. The predicate runs once. Metal checks the same conditional term as `if predicate { 1 } else { 0 }` and reuses the Boolean's existing machine word. Passing an integer to `int` is a type error.

### Native lists

```metal
list prices{8 12 14}
fn main(i) = if 0<=i<len(prices) {prices[i]} else {-1}
never outside(i) = (i<0 || i>=len(prices)) && main(i)!=-1
```

Build the [example](../examples/prices.kn) against its [independent specification](../examples/specs/prices.kn) with `./metal build examples/prices.kn --spec examples/specs/prices.kn --order --no-solver -o build/prices`. Calling `build/prices 1` prints `12`. Remove the guard and the compiler rejects the read with E20. The proof must cover every index that can reach the read, including negative inputs.

Declare lists before use. [Tasks](tasks.md#read-immutable-data) can read them with runtime bounds checks. Separate decimal words with whitespace. Zero is written `0`. Keep a minus sign next to its digits. The compiler reserves `prices` and `prices_count` as function names. The forms reader uses the equivalent calls `prices(i)` and `prices_count()`. Local bindings take precedence for brackets and `len`. Lists cannot be moved into variables or modified. They are separate from mathematical sequences.

A nonempty quoted run contributes one integer per source byte. For example, `list label{"OK" 0}` and `list label{79 75 0}` are identical. Write the terminator explicitly if needed. In UTF-8, `"é"` contributes 195 and 169. Backslashes are literal. Use decimal values for a double quote (34) or a control byte such as a newline (10). The 256-element limit applies after expansion.

Both CPU backends check bounds again before indexed loads. The compiler emits each dynamically read list once in the read-only image, and emits no table for proof-only reads. The [Lean model](../proofs/Lists.lean) checks lookup by repeated stores, the unsigned guard, word boundaries and address arithmetic. It assumes correct parsing, instruction semantics and a readable image. Run `make list-test` to replay it alongside executable tests.

#### Bounds for values read from a list

```metal
list v { 0 -2 3 0 }
fn main(i) = -9223372036854775808 / v[clamp(i,1,2)]
```

This builds with `--no-solver`. The two reachable divisors are -2 and 3.
Their interval includes zero and -1, but neither appears in those rows.
Widen the index to include row 3 and division by zero becomes possible.
Replace 3 with -1 and the quotient overflows.

The [compiler](../src/lists.s) checks the index before deriving any facts
about the value. For an immutable list, table column or generated coordinate
list it scans the closed interval of possible indices, recording the signed
minimum and maximum and whether -1, 0 or 1 are absent. If only the solver
can prove the index, it uses the entire nonempty column. It does not use
this rule for task reads or proof-only expressions. Runtime guards remain
in place.

Each list keeps its last two scanned ranges. A new declaration resets
both keys, including on an incremental edit. [Lean](../proofs/Lists.lean)
proves coverage for every row in a scanned slice and uniqueness of the
range keys. The assembly that selects the slice and stores the entries
remains trusted. [List tests](../tests/lists.py) exercise negative values,
signed limits and eviction. [Session tests](../tests/session.py) replace
a safe row with zero or -1 on each target and check that the last valid
image survives rejection.

#### Checking programs that read columns

The [replay](../evaluation/builds/column_ranges.py) compares
[106b32e](https://github.com/ParkerrDev/metal-lang/commit/106b32ef8a848ea22c772d9d444167e3c8edba96)
with [c16e62a](https://github.com/ParkerrDev/metal-lang/commit/c16e62aac0febeccd18806c0e12ea0080cf60809). Each of the first three sources lost one overflow
query. All other solver text matched. For a separate image comparison,
the runner added a `main` calling each source's existing function.
All nine images matched byte for byte across x86-64, AArch64 and Wasm.
The first two programs also built with the solver disabled. The profile
still needed four queries.

| Source or access pattern | Queries before and after | Median check time in ms before and after | Faster pairs |
| --- | ---: | ---: | ---: |
| [Specialization](../evaluation/selfhost/evidence/specialization/objective.kn) | 1 to 0 | 15.122 to 1.597 | 30/30 |
| [Training](../evaluation/selfhost/evidence/tuning/training.kn) | 1 to 0 | 13.041 to 1.615 | 30/30 |
| [Profile](../examples/synthesis/profile.kn) | 5 to 4 | 14.739 to 13.188 | 30/30 |
| Full column | 0 to 0 | 2.746 to 2.778 | 15/30 |
| Full and partial | 0 to 0 | 2.739 to 2.779 | 17/30 |
| Two partial ranges | 0 to 0 | 2.745 to 2.688 | 23/30 |
| Three partial ranges | 0 to 0 | 2.973 to 3.315 | 3/30 |

The last four sources each read a 256-word list in 1,000 functions.
Cycling through three partial ranges evicts the next range on every
read. This case was slower in 27 pairs. The full-column and mixed cases
also had slightly higher medians. Compiler text grew by 253 bytes with
no increase in static storage.

These are local, unscored fresh-process checks with warm filesystem
caches. Each case has one warmup pair and 30 measured pairs in balanced
random order on one logical CPU. The host recorded CPU and I/O pressure.
The programs were selected for the affected queries and cache patterns.
They do not establish cold build times or performance against other languages.

See the [samples](../evaluation/builds/history/column_ranges/timings.csv),
[run details and image hashes](../evaluation/builds/history/column_ranges/run.json)
and [evidence tests](../evaluation/builds/test_column_ranges.py).
Save `kern-cross` from the linked revision as `./baseline-cross`. With
the solver installed, choose an available CPU and a new CSV path.

```sh
make -j1 kern-cross
taskset -c 26 python3 -m evaluation.builds.column_ranges build/columns.csv --previous ./baseline-cross
python3 -m unittest evaluation.builds.test_column_ranges
```

#### Overlapping list ranges

Three alternating ranges repeatedly displaced one another in the
[previous compiler](https://github.com/ParkerrDev/metal-lang/commit/c16e62aac0febeccd18806c0e12ea0080cf60809).
The [checker](../src/lists.s) still uses the last two exact ranges first.
Once both entries fill, a miss spanning at least 32 rows can reuse
summaries of aligned 16-row blocks. For example, a read of rows 12
through 50 scans 12 through 15, merges blocks 16 through 31 and 32
through 47, then scans 48 through 50. It takes the smaller minimum
and larger maximum. An exclusion survives only if both parts have it.

All immutable columns share 32 sets of two entries. A hit requires
the address of the block's first word to match one of the two keys.
A third block in that set displaces the oldest fill. The words
stay fixed during compilation and [session requests](../src/session.s)
run in fresh child processes. The compiler adds 229 bytes of text and
1,536 bytes of zero-initialized storage. Generated programs carry no
block cache.

[Lean](../proofs/Lists.lean) checks merge coverage and the boundary
arithmetic. It assumes valid input bounds and does not verify the assembly
or address lifetimes. [Tests](../tests/lists.py) move unsafe values across
block boundaries and force three lists into the same sets. [Incremental
tests](../tests/session.py) change an interior row to zero or -1 and
require rejection on all three targets.

The [runner](../evaluation/builds/list_blocks.py) checks 1,000 functions
per source with the solver disabled. It compares the previous compiler,
the new one and an identical copy of the previous compiler. Each source
has one warmup round and 30 measured rounds. All six orders occur five
times in shuffled order. The times below are fresh-process medians in
milliseconds. The last two columns count rounds faster than the previous
compiler. All 27 comparisons of generated images matched byte for byte
on x86-64, AArch64 and Wasm.

| Range pattern | Previous | New | Copy | New faster | Copy faster |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full column | 3.014 | 3.025 | 3.018 | 13/30 | 14/30 |
| Full and partial | 2.590 | 2.634 | 2.603 | 13/30 | 15/30 |
| Two partial | 2.620 | 2.640 | 2.624 | 16/30 | 17/30 |
| Three partial | 2.980 | 2.702 | 3.062 | 29/30 | 12/30 |
| Moving window | 2.778 | 2.615 | 2.793 | 27/30 | 18/30 |
| Shrinking window | 2.748 | 2.628 | 2.791 | 26/30 | 17/30 |
| Four rows | 2.758 | 2.805 | 2.761 | 19/30 | 18/30 |
| Two colliding columns | 3.073 | 2.870 | 3.100 | 30/30 | 12/30 |
| Three colliding columns | 3.492 | 3.520 | 3.527 | 10/30 | 14/30 |

The largest gains were on three alternating partial ranges and two
colliding columns. Those two columns fit in the same sets. Three
colliding columns repeatedly evicted one another. Their
median rose, as did the medians for full, mixed, two partial and four-row
reads. The identical copy also varied, so small changes remain unresolved.
These local, unscored observations used warm caches on one CPU with
background CPU and I/O pressure. They do not measure program execution
or establish performance against other languages.

See the [samples](../evaluation/builds/history/list_blocks/timings.csv),
[hashes and run details](../evaluation/builds/history/list_blocks/run.json)
and [evidence tests](../evaluation/builds/test_list_blocks.py). Save
`kern-cross` from the previous revision as `./baseline-cross`. Use an
available CPU and a new output directory for collection. Omit both
arguments to summarize the saved run.

```sh
make -j1 kern-cross
taskset -c 26 python3 -m evaluation.builds.list_blocks build/blocks --previous ./baseline-cross
python3 -m unittest evaluation.builds.test_list_blocks
```

### Native integer tables

```metal
table rates {
  district fee
  1 8
  ^ 12
  2 14
}
fn main(i) = if 0<=i<len(rates) {rates_fee[i]} else {-1}
law repeated() = rates_district(0)==rates_district(1)
```

A header names 1 to 64 columns. Each of the next 1 to 256 lines supplies one signed integer per column. A caret copies the value immediately above it in that column. Blank lines inside the rows, incomplete records and a caret in the first row are errors. Use lowercase ASCII names beginning with a letter, followed by letters, digits or underscores, at most 64 bytes in total.

`len(rates)` and `rates_rows()` return the number of rows. Each column is a native list, so `rates_fee[1]` and `rates_fee(1)` both yield 12. The table name, its row count, every qualified column and its count must be distinct in the declaration namespace. For instance, a column named `rows` would conflict with the row count.

The [table](../examples/rates.kn) and [list](../examples/prices.kn) examples satisfy the [same independent specification](../examples/specs/prices.kn) and produce identical executable bytes on each target. Run `make table-test` for comparisons against source data, invalid rows, a 64 by 256 table, and a [Lean model](../proofs/Tables.lean) of cell placement and copying. The model assumes correctly parsed rows. Use the [forms reader](../forms/table.md) for mixed types, nulls and larger tables.

### Native integer queries

```metal
query totals { rates district sum(fee) -sum_fee }
query first { totals ?district=1 sum_fee }
law total() = first_sum_fee[0] == 20
```

A query reads a previous integer table, query or coordinate source. Here the first declaration groups the rates above by district, sums the fees and sorts by decreasing total. The second selects district 1. Queries keep source order for ties and reject signed overflow at every step of a sum. A zero-row projection has no valid indices. A count over all matching rows can be zero. A sum or extremum that would return null requires the forms reader.

See the [query syntax and verified example](../forms/query.md) for filters, projections, grouping, sort keys and limits. Run `make table-test` to compare 70 results with SQLite, replay the [Lean model](../proofs/Queries.lean) and check invalid programs.

### Native geometry

Write an outline once. The compiler can extrude it into triangles, trace it as an offline drawing path and query the resulting coordinates. These declarations work in pure Metal programs.

```metal
icon outline { fP0 0 8 0 8 3 5 3 5 6 0 6 }
solid panel { extrude outline 4 }
path trace { follow outline 600 }
query extent { panel min(z) max(z) }
fn main(i) = if 0<=i<len(trace) { trace_x[i] } else { -1 }
law height() = extent_min_z[0]==0 && extent_max_z[0]==4
law mesh() = panel_faces()==20 && panel_vertices()==2*outline_points()
```

Run the [complete example](../examples/profile.kn) against a [separate specification](../examples/specs/profile.kn). Index 2 returns 8. Changing both rightmost x coordinates to 7 preserves the mesh counts and violates the specification.

```sh
make metal
./metal build examples/profile.kn --spec examples/specs/profile.kn --order --no-solver -o build/profile
build/profile 2
```

| Declaration | Values available to code and proofs | Rows available to a query |
| --- | --- | --- |
| [Icon](../forms/icon.md) | Width, height and shape count. One closed straight outline also exposes `outline_points()` and coordinates. | Original outline points, columns `x y` |
| [Solid](../forms/solid.md) | `panel_vertices()`, `panel_faces()` and three zero-based indices per triangle in `panel_a`, `panel_b` and `panel_c` | Bottom and top vertices, columns `x y z` |
| [Path](../forms/path.md) | `trace_count()` and ordered moves. Mode 0 positions and mode 1 draws. | Moves, columns `x y z feed mode` |

Each coordinate source supports `len(name)`, `name_rows()` and checked column reads such as `panel_z[i]`. The compiler accepts up to 256 outline points, 128 points before solid normalization, 256 vertices, 508 triangles and 256 moves. Following an outline adds a closing move. Both shared operations take an earlier icon and a positive decimal parameter of up to seven digits, at most 1,000,000. The height uses the same units as the outline. A path interprets one unit as one millimetre and its feed in millimetres per minute. Paths stay offline.

Extrusion checks for intersections, removes redundant straight points and orders corners counterclockwise starting at the smallest (x,y). An arbitrary outline can therefore have a different order or point count from the bottom ring. The example's shared-coordinate law relies on its particular outline.

Use `panel_area2()` for twice the base area and `panel_height()` for the vertical distance between caps. The exact volume is `panel_volume_whole()` cubic units plus half a unit when `panel_volume_half()` returns 1. Checking each part separately avoids doubling a large signed integer. All four values are available to tasks and laws. The local order checker accepts zero-argument definitions in its supported fragment.

The compiler checks the emitted triangles before it exposes the arrays. [Export a mesh and replay its certificate](../forms/solid.md#check-an-exported-mesh) to check the decoded outline, exact cut order, triangle coverage and volume in Lean. Run `make geometry-test` for [native comparisons](../tests/native_geometry.py), reader tests and [proof checks](../tests/mesh_proofs.py). The compiler implementation, file parser and normalization of the original input remain outside the proof.

### Checked bounds

```metal
fn main(x) = clamp(x,0,100)
law bounded(x) = 0 <= main(x) <= 100
never lost(x) = 0 <= x <= 100 && main(x) != x
```

`clamp(x,lo,hi)` evaluates its three integer arguments once in that order. The compiler requires a proof that `lo <= hi` on every reachable path. Equal bounds are valid. Without that guarantee the call fails with E32. The executable uses the same signed comparisons as `min(max(x,lo),hi)`. The [order proofs](../proofs/Order.lean) check the range, preservation of in-range inputs and agreement with the median for ordered bounds.

Both `clamp` and `int` are available in pure functions, contracts and laws. Earlier declarations of the same name take precedence.

### Integer bounds across function calls

```metal
fn byte(x) = clamp(x,0,255)
fn pack(x,y) = byte(x)+256*byte(y)
fn main(x,y) = 65536*pack(x,y)+pack(y,x)
```

This program builds with `--no-solver`. Each call to `byte` yields a value
in 0 through 255. Both calls to `pack` therefore fit in 16 unsigned bits,
and the largest result of `main` is 4,294,967,295.

The [compiler](../src/function.s) copies the bounds and exclusions for
-1, 0 and 1 from a checked integer body before reclaiming its storage.
Callers use the same bounds for every valid argument after checking the
input contract. A helper returning a [quotient or remainder](../src/expr.s)
can also supply bounds. A final remainder can use a wider interval to
avoid scanning possible divisors.

This rule excludes `main`, raw returns, abstract folds and proof-only
calls. It does not infer bounds from an unchecked postcondition or
specialize them to individual arguments. The [compiler tests](../tests/compiler.py)
cover invalid input and output contracts and both division traps.
The [session tests](../tests/session.py) widen a helper's range through
an intermediate call. An invalid array access must fail on all three
targets without replacing the previous executable.

#### Checking arguments locally

```metal
fn pair(a:u8,b:i32) = a+b
fn main(x,y) = pair(bit(x,255),clamp(y,-2147483648,2147483647))
```

This builds with `--no-solver`. The mask leaves the low byte of `x` and
the clamp keeps `y` within the signed 32-bit limits. Change 255 to 511
and the checker needs the solver. A normal check rejects the call with
`E32` because the first argument can now be 256.

The [call checker](../src/function.s) uses this shortcut only when it
can prove every narrow argument fits. An unknown bound, an explicit
`req` or a proof-only call keeps the full input predicate. The
[boundary tests](../tests/compiler.py) cover 81 pairs of inputs.
[Incremental tests](../tests/session.py) change the argument, parameter
type and contract on x86-64, AArch64 and Wasm.

In a local unscored replay of [sum](../examples/sum.kn) against
[f19c1aa](https://github.com/ParkerrDev/metal-lang/commit/f19c1aa684224343ec5c412c256a65b302710b56),
`sum(100)` no longer needed a solver query for its byte argument.
The other five queries remained unchanged. The fold and its result
still need the solver.

#### Local replay of seven programs

Against [2f76e45](https://github.com/ParkerrDev/metal-lang/commit/2f76e456ccf3c884fc2793963b950c531efeabbc),
the [replay](../evaluation/builds/call_ranges.py) found 23 fewer overflow
queries and ten fewer index queries. The rest of each solver transcript
matched byte for byte. The first six programs were selected because their
query counts changed. Clamp was an unchanged control.

| Program | Queries before and after | Median check time in ms before and after | Faster pairs |
| --- | ---: | ---: | ---: |
| [Colors](web/colors.kn) | 27 to 10 | 45.720 to 32.988 | 20/20 |
| [Packing](../examples/synthesis/design/packing.kn) | 10 to 6 | 15.964 to 16.076 | 15/20 |
| [Panel](../examples/synthesis/design/panel.kn) | 12 to 9 | 16.986 to 14.978 | 18/20 |
| [Profile](../examples/synthesis/profile.kn) | 7 to 5 | 15.772 to 15.256 | 16/20 |
| [Specialization](../evaluation/selfhost/evidence/specialization/objective.kn) | 6 to 1 | 15.494 to 15.080 | 16/20 |
| [Training](../evaluation/selfhost/evidence/tuning/training.kn) | 3 to 1 | 14.073 to 14.201 | 13/20 |
| [Clamp](../examples/clamp.kn) | 3 to 3 | 13.944 to 14.000 | 13/20 |

Packing, training and clamp had slower medians. The last column counts
individual pairs and can favor a different revision than the two medians.
The [timer](../evaluation/builds/time_call_ranges.py) launched a fresh
`check` process including solver startup, with one warmup pair per source
and balanced randomized order. Filesystem caches were warm. These local,
unscored observations on one logical CPU of a shared Linux x86-64 laptop
do not establish a general speedup. See the [samples](../evaluation/builds/history/call_ranges/timings.csv),
[host and hashes](../evaluation/builds/history/call_ranges/run.json)
and [evidence tests](../evaluation/builds/test_call_ranges.py).

Compiler text grew by 131 bytes. Six replayed Wasm modules were identical.
In the [Web SDK](downloads/metal-web.zip), the color library shrank from
211 to 202 bytes and its batch version from 586 to 577. The nonnegative
luma sum lets the [Wasm backend](../src/wasm.s) divide by 256 with a shift.
The [color checks](../evaluation/builds/call_colors.mjs) compare both scalar
versions with integer formulas on 1,000 input triples. The [Wasm suite](../tests/wasm.mjs)
also exercises batch output.

Build `kern` at the linked revision and save it as `./baseline`. Run this
historical replay at [719c300](https://github.com/ParkerrDev/metal-lang/commit/719c300011242e3ff477b480e0f90afcc866018b)
with the solver installed. Later column bounds change the expected queries.
Choose an available CPU and a fresh CSV path.

```sh
python3 -m evaluation.builds.call_ranges ./baseline
taskset -c 26 python3 -m evaluation.builds.time_call_ranges build/calls.csv --previous ./baseline
python3 -m unittest evaluation.builds.test_call_ranges
```

### Using a function requirement inside its body

[Triangle coverage](../rune/paint/triangle.kn) tests whether a pixel belongs
to an edge. Its `owns` function requires pixel coordinates below 2048 and
endpoints at most 2048. Those bounds also prove that the products and
subtraction in its edge test fit in a signed word.

The [declaration parser](../src/function.s) now keeps up to 32 comparison
and Boolean records from a checked function's `req`. It still checks
consistency and requires callers to prove the requirement. For a checked
function body the [same rules as an if arm](../src/expr.s) apply the
true condition, then restore the original bindings. A missing root falls
back to the solver. The same requirement bounds now cover [folds](#checking-a-rune-text-field). Laws do not use this refinement.
[Mutation tests](../tests/compiler.py) cover disjunctions, overlong conditions
and false contracts. [Incremental tests](../tests/session.py) change only
the requirement and check that a rejected edit leaves the last binary intact.

Against [dc733f4](https://github.com/ParkerrDev/metal-lang/commit/dc733f4e2c4c3f9c9d2fd37bddde4cac4267bec5),
the [replay](../evaluation/builds/preconditions.py) removed 39 overflow
queries and one clamp ordering query from six selected programs.
All other solver transcript bytes matched. The x86-64 and AArch64 binaries
matched byte for byte, using entry wrappers for the four libraries.

| Program | Queries before and after | Median check time in ms before and after | Faster pairs |
| --- | ---: | ---: | ---: |
| [Anomaly](../examples/anomaly.kn) | 8 to 6 | 31.164 to 22.653 | 19/20 |
| [Anchor](../rune/anchor/anchor.kn) | 62 to 57 | 89.824 to 93.591 | 11/20 |
| [Layout](../rune/layout/layout.kn) | 21 to 19 | 21.823 to 21.556 | 13/20 |
| [Triangle](../rune/paint/triangle.kn) | 17 to 4 | 17.383 to 15.475 | 20/20 |
| [Scale](../rune/scale/scale.kn) | 14 to 8 | 40.007 to 18.856 | 20/20 |
| [Todo](../rune/todo/view.kn) | 35 to 23 | 25.944 to 22.399 | 18/20 |

Local and unscored. These programs were selected because query counts fell.
The [timer](../evaluation/builds/time_preconditions.py) used fresh processes
including solver startup, one warmup pair and 20 measured pairs with balanced
order on one shared desktop CPU. Anchor regressed by 4.2% at
the median despite five fewer queries. It lost nine pairs, layout lost seven,
Todo lost two and anomaly lost one.
Compiler text grew by 79 bytes. These measurements leave full builds,
incremental latency and comparisons with other languages open.
See the [samples](../evaluation/builds/history/preconditions/timings.csv)
and [host and hashes](../evaluation/builds/history/preconditions/run.json).

Build the previous revision separately and copy its cross compiler to
`baseline-cross` and its native compiler to `baseline` beside the current tools.

```sh
make -j1 kern kern-cross
python3 -m evaluation.builds.preconditions ./baseline-cross
taskset -c 26 python3 -m evaluation.builds.time_preconditions build/req.csv --previous ./baseline
python3 -m unittest evaluation.builds.test_preconditions
```

### Checking a slice end

After checking that the start and length are nonnegative and the start
fits in the buffer, compare the length with the remaining capacity.
Adding first could overflow before the comparison.

```metal
fn main(cap,start,n)=if start<0 || n<0 || start>cap {-1} else {
  if n>cap-start {-1} else {start+n}
}
```

This version builds with `--no-solver`. In the inner else arm,
`n <= cap-start` proves that the sum is at most `cap`. The lower bound
comes from nonnegative inputs. The [full example](../examples/slice_bounds.kn)
still asks the solver to check its postcondition. Its [six laws](../examples/slice_bounds.laws.kn)
also pass with `--strict`.

The [compiler](../src/expr.s) uses the same rule for a lower bound when
the comparison points the other way. A strict comparison shifts the
bound by one. The [Lean lemmas](../proofs/Kern.lean) prove these integer
inequalities. The implementation requires a live comparison and matching
operand identities. It tracks up to eight differences, clears the table
on overflow and [drops local identities](../src/function.s) before reusing
the declaration's memory. Missing evidence leaves the ordinary proof
path in place. The [compiler tests](../tests/compiler.py) cover both signed
limits and eviction. The [session tests](../tests/session.py) reverse a
guard and check that failed edits preserve the previous output.

In a local, unscored [replay](../evaluation/builds/slice_guards.py) against
[9325f1b](https://github.com/ParkerrDev/metal-lang/commit/9325f1bd819fbb356a48b2b7470dfa9697999c61),
the full example went from two solver queries to one. Two isolated
signed-limit cases each went from one to zero. All nine x86-64, AArch64
and Wasm images matched byte for byte. The compiler added 322 bytes of
text and 200 bytes of static storage. Query counts alone do not establish
a compile-time speedup. To replay, save the earlier `kern-cross` as
`./baseline-cross`, build the current `kern-cross` and run
`python3 -m evaluation.builds.slice_guards ./baseline-cross`.

### Dividing by a selected value

```metal
fn main(x)=if x!=0 && x!=-1 {-9223372036854775808/median(-2,x,2)} else {0}
```

This builds with `--no-solver`. The median lies between -2 and 2, an
interval that includes both dangerous divisors. But it must equal one
of the three inputs. Neither endpoint is 0 or -1, and the guard excludes
both from `x`. Replace the last endpoint with -1 and the input 2 causes
signed overflow. The compiler rejects that edit.

The [checker](../src/function.s) keeps exclusions for -1, 0 and 1 that
all operands share. This also works for `min`, `max` and `clamp`. Excluding
1 matters when the selected value is negated. The [Lean proof](../proofs/Order.lean)
covers selection over integers. The [compiler tests](../tests/compiler.py)
remove individual guards and the [session tests](../tests/session.py)
change endpoints across a function call on all three targets.

#### Local build times for selected divisors

The [runner](../evaluation/builds/selections.py) builds five small programs
with a changing positive numerator and a nonzero guard. Each cell shows
median milliseconds for [da45ecb](https://github.com/ParkerrDev/metal-lang/commit/da45ecb9d9193f847029b5c6710e0718ece35122)
and the revised compiler. These are local, unscored x86-64 measurements.

| Divisor | Fresh process, before | Fresh process, after | Incremental, before | Incremental, after |
| --- | ---: | ---: | ---: | ---: |
| `min(x,2)` | 16.076 | 1.643 | 13.785 | 0.274 |
| `max(x,-2)` | 15.717 | 1.665 | 14.223 | 0.277 |
| `median(-2,x,2)` | 18.084 | 1.664 | 14.841 | 0.278 |
| `clamp(x,-2,2)` | 17.397 | 1.682 | 13.770 | 0.272 |
| `x` (control) | 1.623 | 1.648 | 0.247 | 0.265 |

Each affected incremental build dropped both solver queries. All four
cases finished sooner in every measured pair in both modes. The control
needed no solver in either version. Its medians rose and each version
finished first in 15 of 30 pairs per mode. These examples isolate solver
startup and checking. They do not establish a general build advantage
or a comparison with another language.

Each mode and case had one warmup pair and 30 measured pairs with
balanced, shuffled order on logical CPU 26 of a shared i9-14900HX.
Every pair produced identical executable bytes, checked on seven inputs.
See the [samples](../evaluation/builds/history/selections/timings.csv),
[hashes and summaries](../evaluation/builds/history/selections/run.json)
and [replay tests](../evaluation/builds/test_selections.py).

To repeat, save the `kern` binary from the linked revision as `baseline`,
build the current compiler and run from the repository root.

```sh
make -j1 kern solver
taskset -c 26 python3 -m evaluation.builds.selections ./baseline build/selection-run
python3 -m unittest evaluation.builds.test_selections
```

### Dividing by a square or product

A square of a nonzero integer is at least one. This example needs no
external solver. The clamp keeps the square within signed 64-bit range
and the guard excludes division by zero.

```metal
fn main(x)={let a=clamp(x,-3037000499,3037000499); if a!=0 {100/(a*a)} else {0}}
```

When the range lies on one side of zero, the [checker](../src/expr.s)
uses the square of the endpoint nearest zero as the lower bound. Both
uses must refer to the same value. For example, either of these functions
has a divisor of at least one.

```metal
fn negative(x)={let a=clamp(x,-100,-5); 100/(a*a-24)}
fn positive(x)={let a=clamp(x,5,100); 100/(a*a-24)}
```

Distinct factors can also establish a safe divisor. Both must be nonzero.
For the minimum signed dividend, the checker must also rule out a product
of minus one, including for remainder. Excluding minus one from both
factors suffices. The [Lean proofs](../proofs/Kern.lean) cover these
integer implications. The parser still has to track aliases and guard
scope correctly.

```metal
fn product(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); if a!=0 && b!=0 {100/(a*b)} else {0}}
fn minimum(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); if a!=0 && b!=0 && a!= -1 && b!= -1 {-9223372036854775808/(a*b)} else {0}}
```

The [compiler tests](../tests/compiler.py) remove individual guards, change
24 to 25 and widen the square limit by one. They check for zero divisors
and signed overflow. See also the [native](../tests/targets.py) and
[Wasm](../tests/wasm.mjs) execution checks.

For a local, unscored replay, save each function separately as `case.kn`,
renaming it to `main`. Run `make -j1 kern-cross` and count `(check-sat)` in
`./kern-cross smt case.kn --target x86_64`. Repeat for `aarch64` and `wasm32`.
Each case on each target went from two requests at
[1b9f4d4](https://github.com/ParkerrDev/metal-lang/commit/1b9f4d4f2bdfb4c94336857ed95563e3dda92320)
to zero. All 15 emitted files matched the earlier builds byte for byte.
Host compiler text grew by 99 bytes. These counts do not measure build time.

### When a product can be 1 or -1

Only two pairs of integers multiply to -1, namely `(1,-1)` and `(-1,1)`.
A product of 1 requires `(1,1)` or `(-1,-1)`. This matters when negating a
divisor. Here the guards exclude both ways to make `a*b` equal 1, so
`-(a*b)` cannot be -1.

```metal
fn main(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); if a!=0 && b!=0 && a!=-1 && b!=1 {-9223372036854775808/(-(a*b))} else {0}}
```

Removing `b!=1` admits `x=1, y=1` and causes signed overflow. Remainder
requires the same check. The [checker](../src/expr.s) records which signs
are impossible, swaps them on negation and keeps only facts shared by
both branches. [Lean](../proofs/Kern.lean) proves the integer sign rules.
The assembly table and the parser's handling of guards remain trusted.

The [small-domain test](../tests/compiler.py) independently chooses an
interval inside `[-2,2]` for each factor and excludes any subset of
`{-1,0,1}` from each. It enumerates the remaining values and checks division
of the minimum signed integer by their product. Empty domains are skipped.

| Local, unscored checks | [3e5b7f7](https://github.com/ParkerrDev/metal-lang/commit/3e5b7f746ab50bb0c7b56062b089108dea8b2e42) | With both signs |
| --- | ---: | ---: |
| Safe cases proved without SMT | 3,161 | 3,705 |
| Safe cases deferred to SMT | 544 | 0 |
| Potential traps accepted without SMT | 0 of 6,904 | 0 of 6,904 |

To [replay the counts](../evaluation/builds/unit_products.py), copy the
`kern` binary built at `3e5b7f7` to `./baseline` in the updated checkout.
Run `make -j1 kern`, then
`python3 -m evaluation.builds.unit_products ./baseline ./kern`.
The table counts direct products only. Separate checks cover negation, branch
joins, chained products and removed guards. Compiler text grew by 82 bytes.
These results cover the stated finite domain and do not measure build time.

### Differences inside a guard

```metal
fn main(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); if a!=b {100/(a-b)} else {0}}
```

The clamp bounds the difference to `[-200,200]`. The comparison excludes
zero from that range inside the true branch. Either fact alone is
insufficient. With unrestricted arguments, `x>y` makes `x-y` positive
but cannot prevent overflow when `x` is the maximum integer and `y` is -1.
For the minimum signed dividend, `a!=b` still permits a difference of -1.

The [checker](../src/expr.s) intersects possible signs from up to 32 active
comparisons. It handles either operand order, aliases and equal singleton
values such as two uses of 7. Comparisons beyond this limit fall back to
ordinary interval reasoning and, if necessary, the solver. Leaving a branch
or short-circuit operand restores the previous comparisons.

[Lean](../proofs/Kern.lean) proves the difference bounds given the sign
facts. The assembly code that derives and scopes those facts remains
trusted. The [compiler tests](../tests/compiler.py) exercise all six
comparisons, both arms and both operand orders, missing guards, overflow
and the table limit. The [native](../tests/targets.py) and
[Wasm](../tests/wasm.mjs) tests run guarded division with the solver disabled.

#### Local build times for guarded differences

The [runner](../evaluation/builds/difference_guards.py) compared
[914eb97](https://github.com/ParkerrDev/metal-lang/commit/914eb974aaf73acfec677fe533f98467f8a5c0a6)
with the new checker. Medians below are milliseconds. Each row has 30
pairs after one warmup pair. The compiler order was randomized and balanced.
Each edit changed a literal. The programs divide by `a-b` when `a!=b`,
take a remainder by `b-a` when `a<b`, or divide by `a-7` when `a!=7`.
The control divides by `a` when `a!=0`.

| Mode | Case | Before | After | Faster pairs |
| --- | --- | ---: | ---: | ---: |
| Fresh process | Distinct | 19.424 | 1.539 | 30/30 |
| Fresh process | Ordered | 16.893 | 1.518 | 30/30 |
| Fresh process | Literal | 16.512 | 1.484 | 30/30 |
| Fresh process | Control | 1.425 | 1.439 | 11/30 |
| Incremental | Distinct | 18.076 | 0.270 | 30/30 |
| Incremental | Ordered | 18.051 | 0.312 | 30/30 |
| Incremental | Literal | 17.151 | 0.288 | 30/30 |
| Incremental | Control | 0.249 | 0.261 | 13/30 |

Incremental replies went from two solver requests to zero for each changed
difference. Both compilers made zero requests on the control, which had
slower medians in both modes. Every pair produced identical executable bytes.
The compiler added 403 bytes of text and 776 bytes of static zero-initialized
storage.

These are local, unscored measurements on one logical CPU of a shared
Linux x86-64 laptop with warm filesystem caches and CPU and I/O pressure.
They do not establish cold-cache performance or a general speedup.
See the [samples](../evaluation/builds/history/difference_guards/timings.csv),
[run details](../evaluation/builds/history/difference_guards/run.json)
and [evidence tests](../evaluation/builds/test_difference_guards.py).
To replay, place the previous compiler at `./baseline`, run `make -j1 kern`
and `make solver`, then choose an available CPU and a new output path.

```sh
taskset -c 26 python3 -m evaluation.builds.difference_guards ./baseline build/differences.csv
python3 -m unittest evaluation.builds.test_difference_guards
```

#### Gaps across comparison chains

Two strict integer comparisons exclude both zero and -1 from `a-c`.
That makes the following division safe even at the minimum signed dividend.

```metal
fn main(x,y,z)={
  let a=clamp(x,-100,100);
  let b=clamp(y,-100,100);
  let c=clamp(z,-100,100);
  if a<b<c {-9223372036854775808/(a-c)} else {0}
}
```

With `a<b<=c`, the values 0, 1, 1 give a divisor of -1 and the quotient
overflows. With `a!=b && b!=c`, the values 0, 1, 0 give a divisor of zero.
The [compiler tests](../tests/compiler.py) check both failures and compare
two-link guards against enumeration on integers from -3 through 3.

The [checker](../src/expr.s) follows shared operands and aliases in the
active comparison table. Each strict step adds one to the minimum gap.
Weak order adds zero. Equality works in either direction. Disequality
alone supplies no direction. The walk stops when no bound changes or
after 32 passes over at most 32 comparisons. It keeps tighter interval
bounds and still checks the opposite endpoint for subtraction overflow.
[Lean](../proofs/Kern.lean) proves gap addition and intersection with
interval bounds. It does not verify the assembly walk or branch handling.

In a local, unscored [replay](../evaluation/builds/chain_gaps.py) against
[30b20ce](https://github.com/ParkerrDev/metal-lang/commit/30b20ce3c153b9d4720b476f8c5b56f00168e466),
each of five programs emitted two SMT queries before this change and
zero afterward on x86-64, AArch64 and Wasm. All 15 outputs matched byte
for byte with the new solver disabled. The native compiler text grew
by 352 bytes (270,042 to 270,394). Query counts do not measure build
latency or speed relative to other languages.

Build `kern-cross` at the linked revision and save it as `baseline-cross`
beside the current compiler, then run the following commands.

```sh
make -j1 kern-cross
python3 -m evaluation.builds.chain_gaps ./baseline-cross
```

#### Exclusions through equality and constant offsets

The checker can use `a==b && b!=c` to prove that `a-c` is nonzero.
It can also establish equality to the first operand by following weak
order in both directions. A single weak comparison is insufficient.
For example, `a<=b && b!=c` still allows 0, 1, 0.

Adding or subtracting a constant translates the exclusions for -1, 0
and 1. When `a!=1`, both `a-1` and `a+(-1)` exclude zero. A minimum
signed dividend also requires excluding -1, so the guard below excludes
0 as well. For `k-a`, the checker reverses the signs before adding `k`.
Only exclusions that land in the three tracked values survive. Larger
offsets still use interval bounds. The [checker](../src/expr.s) checks
arithmetic overflow before applying these rules.

```metal
fn main(x)={
  let a=clamp(x,-100,100);
  if a!=1 && a!=0 {-9223372036854775808/(a+(-1))} else {0}
}
```

[Lean](../proofs/Kern.lean) proves the integer identities. The assembly
table and traversal remain trusted. The [compiler tests](../tests/compiler.py)
enumerate all eight masks, offsets from -3 to 3, both operand orders,
addition and subtraction, and three division contexts. The [native](../tests/targets.py)
and [Wasm](../tests/wasm.mjs) suites check guarded execution without a solver.

#### Local builds with translated exclusions

The [runner](../evaluation/builds/exclusions.py) compared
[dfb9490](https://github.com/ParkerrDev/metal-lang/commit/dfb9490948321231e7e87ad1f626aa9bf6ea48f2)
with this change. Each cell shows median milliseconds for the two revisions
across 30 paired builds, after one warmup pair. Within
each pair the compilers saw the same edit. Order was randomized and balanced.

| Guard | Divisor | Fresh process (ms) | Incremental (ms) |
| --- | --- | ---: | ---: |
| `a!=c` | `a-c-0` | 20.737 to 1.664 | 19.228 to 0.282 |
| `a!=1` | `a+(-1)` | 18.449 to 1.599 | 17.244 to 0.310 |
| `a==b && b!=c` | `a-c` | 21.514 to 1.614 | 20.431 to 0.292 |
| `a!=1` | `a-1` | 1.485 to 1.483 | 0.244 to 0.248 |
| `a!=c` | `a-c` | 1.529 to 1.517 | 0.295 to 0.269 |

For the first three rows, incremental queries fell from two to zero
and every measured pair was faster. The last two rows already made zero
queries. The incremental median for `a-1` rose by about 4 microseconds.
All 300 pairs produced identical executable bytes. Compiler text grew
by 306 bytes. These local, unscored runs used warm filesystem caches on
one logical CPU of a shared x86-64 laptop. They establish neither cold-cache
performance nor a speedup over another language.

See the [timings](../evaluation/builds/history/exclusions/timings.csv),
[run details](../evaluation/builds/history/exclusions/run.json) and
[evidence tests](../evaluation/builds/test_exclusions.py). To replay,
build the linked compiler as `./baseline`, run `make -j1 kern` and
`make solver`, then choose an available CPU and a fresh output path.

```sh
taskset -c 26 python3 -m evaluation.builds.exclusions ./baseline build/exclusions.csv
python3 -m unittest evaluation.builds.test_exclusions
```

## Integer record layouts

Use a layout to give names and types to fields of a binary record. The compiler computes byte offsets, total size and alignment. These properties are integer constants in functions, laws and tasks.

```metal
layout Stamp { source: u16, tick: u64 }
layout Sample { stamp: Stamp, delta: i32 }

fn main() = Sample.size
law format() = Sample.align == 8 && Sample.size == 24 &&
  Sample.offset(stamp.tick) == 8 && Sample.offset(delta) == 16
```

On both supported Linux targets this matches a C structure with a nested pair of `uint16_t` and `uint64_t`, followed by `int32_t`. A change to field order or width can invalidate the law.

| Sample byte range | Contents |
| --- | --- |
| 0 to 1 | `stamp.source` |
| 2 to 7 | Padding |
| 8 to 15 | `stamp.tick` |
| 16 to 19 | `delta` |
| 20 to 23 | Tail padding |

The [compiler](../src/layout.s) places fields in declaration order at the first available multiple of the field alignment. Signed and unsigned integers of 8, 16, 32 and 64 bits have alignment equal to their byte width. A nested layout contributes its full size including padding. The record alignment is the largest field alignment. Size rounds up to a multiple of that alignment, which also determines the array stride. Both targets use little-endian bytes and two's complement signed integers. Every integer bit pattern is valid. No byte swapping occurs. Decode a different wire order explicitly using bytes.

Declare a layout before using it. Names must be distinct from enums, built-in types, task keywords and other layouts. Use 1 to 64 uniquely named fields, each an integer or earlier layout. A compilation accepts up to 256 layouts, each at most 512 MiB. Pointers, unions, packing, bit fields and recursive types have no representation here. Layouts describe [task buffers](tasks.md#record-buffers). A pure function can reason about the format, but cannot take a buffer as input. Arbitrary calls to foreign functions and passing records by value remain unsupported.

## Enums and exhaustive matches

```metal
enum Result { Missing, Found, Invalid }

fn status(r: Result) = match r {
  Found: 0,
  Missing: 1,
  Invalid: 2
}

law success(r: Result) = (status(r) == 0) == (r == Result.Found)
fn main() = status(Result.Invalid)
```

Add `Cancelled` to the declaration. Metal refuses to build and reports `E87 match is missing case Cancelled`. Adding `Cancelled: 3` to the match restores the proof. Each declared case must appear exactly once, even in an unreachable expression. There is no wildcard. Repeating a case gives `E86`. An unknown variant or a pattern from another type gives `E84`.

The subject runs once. Only the selected expression runs. All arms must produce the same scalar type. Inside a match, `Found` and `Result.Found` name the same pattern. In ordinary expressions use the qualified constructor. A Boolean subject takes the two patterns `true` and `false`. For example, `match x == 0 { true: 0, false: 10/x }` proves the divisor is nonzero on the division path.

Declare each enum before use. Types occupy their own namespace. An enum has 1 to 64 distinct names without payloads. A unit can declare up to 256 enums. Enum values are copyable. Equality and inequality require the same declared type even if two enums share all their variant names. There is no arithmetic, ordering, integer conversion or array indexing on tags. Pure functions and mathematical definitions can accept and return enums. Raw function signatures and the command-line entry point cannot use them.

The [shipment example](../examples/shipment.kn) matches a phase and an event. Its [separate laws](../examples/shipment.laws.kn) check the visible effect of packing, dispatching and cancelling. With the proof solver installed, run

```sh
./metal build examples/shipment.kn --strict --laws examples/shipment.laws.kn -o build/shipment
build/shipment 1 0
build/shipment 1 1
```

The first shipment departs and prints `2`. Cancelling the second one prints `3`.

## Proofs

```metal
def square(x:int) = x*x
law difference(a:int,b:int) = square(a)-square(b) == (a-b)*(a+b)
never negative(x:int) = square(x) < 0
```

A `def` is a mathematical abbreviation. It has no runtime entry point. `law` asks for universal truth and `never` asks for impossibility. A parameter without a type still ranges over i64, even in a law. Write `:int` for unbounded reasoning. A law cannot serve as an unchecked assumption.

```metal
fn increment(x) req x < 9223372036854775807 ens out == x+1 = {
  prove x+1 > x;
  x+1
}
```

`req` constrains callers. The verifier checks satisfiability of explicit requirements in the current logical model. `ens` refers to the result via `out`. In each branch, the verifier knows which condition was taken. A requirement on `main` is forbidden because command-line input is untrusted.

### Exact output specifications

Use a separate `--spec FILE` when every input should have one correct answer. For example, a program that stops at 99 satisfies a range of 0 through 100. The [clamp specification](../examples/specs/clamp.kn) requires it to return 100 on input 100.

```metal
spec(x) = out == clamp(x,0,100)
```

```sh
./metal --json check bench/compact/clamp.kn --spec examples/specs/clamp.kn
./metal build examples/sensors.kn --spec examples/specs/median.kn --order --no-solver -o build/middle
./build/middle 11 7 9
```

The second specification pins the median between **each** pair of readings. The executable prints `9`. The specification never calls the median implementation.

Write one Boolean `spec` with the same number of unrestricted i64 inputs as `main`. Names are local and arguments match by position. Use the implicit i64 `out` for a candidate result. All inputs and `out` must be used. A specification can use built-ins, mathematical arithmetic and local bindings. It cannot import names from the implementation, call `main`, assume axioms or narrow inputs with `req`. Keep the specification under separate review. A precise requirement can still describe the wrong behavior.

Metal proves that the result fits, satisfies the relation (E34 on failure) and is the only signed word satisfying it (E69 if another answer works). A failed solver query reports a model. On E34, `v_out` is the forbidden result. On E69, it is a different permitted result. Use `--json` to read these diagnostics. A timeout or an unresolved proof cannot publish an executable.

Use `--strict --laws` for properties such as monotonicity that relate multiple calls. [Law coverage](law-coverage.md) can help inspect existing laws. `--spec` implies strict checking and replaces the external laws option. It excludes tasks and unchecked raw code. Both [checked CPU ports](../examples/ports) and the [portable implementation](../examples/odd.kn) satisfy the [same arithmetic specification](../examples/specs/odd.kn). See [what this proves](verification.md#exact-output-specifications).

### Integer order proofs

For pure programs, use the optional order checker to avoid launching an external solver for small comparison proofs. The same flags work with `metal-cross`.

```sh
./metal check examples/clamp.kn --laws examples/laws.kn --strict --order --no-solver
./metal build examples/clamp.kn --laws examples/laws.kn --strict --order -o build/clamp
./metal smt examples/clamp.kn --laws examples/laws.kn --strict > build/clamp.smt2
```

The first command requires every obligation to be settled locally. The second allows fallback to Z3. The third writes the full script for independent replay. Only `--order` enables the integer rank search. The [bitwise checker](#bitwise-laws) also runs on ordinary standalone checks.

The [checker](../src/order.s) reads the compiler's own script. It supports integer inputs, signed i64 literals, comparisons, Boolean combinations, conditional expressions, min, max, median and calls with integer arguments. It folds sums, differences and products of concrete signed literals if every intermediate result fits in i64. The rank search leaves symbolic arithmetic and overflow to the solver. The [word checker](word-checks.md#replacing-a-bit-field) can handle addition without a carry and subtraction without a borrow. With `n` symbolic inputs, the checker spaces the literals, including both signed limits, at multiples of `2^n`. For each new input it halves the spacing and tries a position below the smallest rank, a tie at each earlier rank and a position immediately above each earlier rank. This covers every order and preserves the selected branches, even for unbounded `:int` inputs beyond i64. The [Lean proof](../proofs/Order.lean) also bounds every generated rank below 6,400.

Only one integer fits strictly between 0 and 2. The checker can now prove
the first claim below locally. The second has a counterexample at
`x = 1`, `y = 2`. Check them in separate files.

```metal
never crowded(x:int,y:int)=0<x<y<2
```

```metal
never reachable(x:int,y:int)=0<x<y<3
```

For two or more inputs, the [checker](../src/order.s) first follows comparisons
that must hold for a counterexample. In the first example, `0 < x` gives
`x >= 1`, so `x < y` gives `y >= 2`. That contradicts `y < 2`. A true
disjunction cannot force either branch by itself. The checker follows
both sides of a false disjunction and both sides of a true conjunction.
It uses at most one more propagation pass than the number of inputs.
An increment past the signed maximum supplies no bound. The
[Lean model](../proofs/Order.lean) proves that a contradiction derived
from required comparisons excludes a model. It assumes correct parsing
and execution of the assembly.

If propagation finds no contradiction, the rank search still runs.
Between adjacent literals `lo` and `hi` in sorted order, the search allows
at most `hi - lo - 1` distinct interior ranks. Equal inputs share a rank.
The checker restores space when it backtracks. Neither exterior interval
has a bound for mathematical integers. The [Lean proof](../proofs/Order.lean)
establishes the bound for strict chains. The [regression tests](../tests/order.py)
check the assembly against Z3 and enumerate all 13 orders of three inputs,
including ties, in intervals with one, two and three available integers.

In a local, unscored check, `--order --no-solver` proved all 24 true
claims. [051a385](https://github.com/ParkerrDev/metal-lang/commit/051a385d825994728457bc0ff5d31ba76eb7b99b)
proved 18 and [1c4d406](https://github.com/ParkerrDev/metal-lang/commit/1c4d4061aa837c484f4071d1320eb94b9476152a)
proved 4. The [tests](../tests/order.py) also cover eight inputs,
reversed comparisons and optional branches.
To repeat the check, use the first example with `n` inputs of type `:int`
in strictly increasing order for each `n` from 1 through 6. Set the lower
bound to each of `0`, `-1`, `INT64_MIN` and `INT64_MAX - n - 1`. Write both
bounds as decimal literals, with the upper bound equal to the lower bound
plus `n`. Increasing that upper bound by one makes all 24 claims false.
All three versions returned E47 for every false claim on both target modes.
With fallback enabled, Z3 confirmed all 24 counterexamples (E35).

With six inputs between 0 and 6, the checker at 051a385 exhausted its
four million units of work. The new check used 57. Propagation also
costs work when it cannot help. For `law sorted(x:int,y:int)=min(x,y)<=max(x,y)`
the charge rose from 280 to 304. These are internal budget charges,
not timings. To inspect them, read the signed counter `o_work` when
`order_check` returns and subtract it from 4,000,000. A negative
remainder means the attempted step exceeded the budget.

Lists of up to 22 words use a chain of equality tests in the proof script. A list of 23 words would need more than 24 literals just to name its indices and the signed limits. Larger lists use SMT arrays. Even small lists can need the external solver when distinct values, indices and other constants exceed the budget.

To prove existence, Metal tries signed literals and their representable
neighbors, skipping duplicate values before forming input combinations.
For a strict external law, each trial uses one consistent replacement for
`main`. The checker can try constants even when `main` has no parameters.
For nonempty argument lists it also tries returning 1 when the first
argument is zero and 0 otherwise.

#### Bounds on selected values

```metal
fn main(a,b,c,d,e,f)=max(max(max(a,b),max(c,d)),max(e,f))
law many(a,b,c,d,e,f)=main(a,b,c,d,e,f)>=a
```

Run `./metal check example.kn --order --no-solver` on this program.
The checker first verifies that all six arguments satisfy the function's
signed input contract. Then it follows `a` through three maxima. Each
one returns a value at least as large as `a`. Replacing `>=` with `>`
makes the law false when all arguments are equal.

For four to eight inputs, the [checker](../src/order.s) can record which
inputs bound each expression from below and above. A maximum inherits
a lower bound from either operand. A minimum needs both. The rules
reverse for upper bounds. A conditional needs both branches and a
median needs any two operands. A separate bit tracks whether the value
fits the signed range. The [Lean model](../proofs/Order.lean) checks
these bit operations. A required comparison `left < right` is impossible
if some input satisfies `right <= input <= left`. The model assumes
that the incoming facts hold.

The [fold tests](../tests/order.py) build nested minima and maxima from
left to right for each arity from four through eight. Each input gets
one weak comparison and one strict comparison. In a local, unscored
replay, all 60 valid laws passed without Z3, up from 18 at
[723c24d8](https://github.com/ParkerrDev/metal-lang/commit/723c24d8ba3c9b8a903cd0916487b2c62f820d38).
Both compilers returned E47 on the 60 false laws with fallback disabled.
Z3 rejected all 60. For the valid laws, solver scripts and executable
bytes matched the earlier solver builds on x86-64, AArch64 and Wasm.

The six-input example used 156 work units after previously exhausting
the budget. These counts measure checker work, not elapsed time.

#### Equality across integer thresholds

```metal
fn main(a,b,c,d,e,f)=max(max(max(a,b),max(c,d)),max(e,f))
law many(a,b,c,d,e,f)=main(a,b,c,d,e,f)==max(max(max(a,b),max(c,d)),max(e,f))
```

Save this as `equal.metl` and run
`./metal check equal.metl --order --no-solver`. The previous checker
exhausted four million units of work on the equality. It now uses 283
for the program. The four-input law
`law identity(a,b,c,d)=max(max(a,b),max(c,d))==max(max(a,b),max(c,d))`
fell from 69,380 to 140 units.

Two different integers must disagree about whether they reach some
threshold. For example, at threshold 5, the inputs 3 and 7 give bits
0 and 1. Their maximum reaches 5 because either input does. Their
minimum misses 5 because both inputs would have to reach it. A median
reaches 5 when at least two inputs do.

When a counterexample requires two integer expressions to differ, the
[checker](../src/order.s) can test that requirement on 64 input patterns
per word. For a given threshold, the least literal at or above it gives
the same literal bits. One additional case covers thresholds above all
literals, including the signed maximum. The [Lean proof](../proofs/Order.lean)
covers the input patterns, literal cases and equality argument for
expressions built from inputs, signed literals, minima, maxima, medians
and the conditional choices below. It assumes correct translation and execution. The
[tests](../tests/order.py) include 256 false laws, each designed to
expose a missing pattern for eight inputs.

In a local, unscored replay, all 15 identities passed without Z3, up
from six at [f80f49fd](https://github.com/ParkerrDev/metal-lang/commit/f80f49fdfedcf1607cc737c5218948aceba1705c).
For each input count from four through eight, two laws reversed the
input order of left-associated minima and maxima. A third expanded
`median(a,b,t)` to `max(min(a,b),min(max(a,b),t))`, where `t` was the
maximum of the remaining inputs. Z3 rejected all 15 variants with
`!=` in place of `==`. Both local checkers returned E47 on those
variants. Solver scripts and executable bytes matched for all 45 valid
builds across x86-64, AArch64 and Wasm.

#### When a threshold decides a branch

```metal
law choice(a,b,c,d)=max(max(a,b),max(c,d))==if a<b {max(b,max(c,d))}else{max(a,max(c,d))}
```

At threshold 5, suppose `a = 2` and `b = 7`. Their bits are 0 and 1,
so the checker knows that `a < b`. If both inputs are below 5, the bits
cannot say which is larger. But both branches then reach 5 exactly
when `max(c,d)` does. The checker can resolve that bit without deciding
the condition. This example fell from 79,810 to 161 work units.

The [assembly](../src/order.s) checks all differing branch bits in a
word. For each such bit, the condition must directly compare integers
on opposite sides of the threshold. The [proof](../proofs/Order.lean)
covers all six comparisons and the case where both branches agree.
The [tests](../tests/order.py) include false laws that would pass if
the checker treated two values on the same side as equal.

The [executable replay](../evaluation/builds/selection_choices.py)
covers minima and maxima with four through eight inputs. Each program
uses one of the six comparisons to choose the first pair's contribution.
Run it with a `kern-cross` binary built at
[6a092efc](https://github.com/ParkerrDev/metal-lang/commit/6a092efc1b8541e78fef718982bdb3a52ee6269a),
Node and `qemu-aarch64-static`.

```sh
make -j1 kern-cross
python3 evaluation/builds/selection_choices.py /path/to/previous/kern-cross
```

In a local, unscored replay, all 60 laws passed without Z3, up from 24.
Switching the operation on the third and fourth inputs made all 60
laws false. Both versions returned E47 locally and Z3 rejected the
mutations. Solver scripts and executable bytes matched the previous
solver builds for all 180 combinations of program and target.
Six signed input sets per build gave 1,080 matching results across
native x86-64, emulated AArch64 and Wasm in Node.

#### When two conditions choose the same branch

```metal
law same(a,b,c,d,e,f)=(if a<b {max(c,d)}else{min(e,f)})==(if a>=b {min(f,e)}else{max(d,c)})
```

A threshold may leave `a < b` undecided. The two expressions still agree.
When `a < b` holds, both choose the maximum. Otherwise both choose the
minimum, including when `a == b`. Replacing `>=` with `>` breaks the law
on ties. The correct law used 211 work units after previously exhausting
the four million unit budget.

After an undecided branch, the [checker](../src/order.s) assigns a number
to each expression. It rewrites `b > a` as `a < b` and `a >= b` as its
negation. A negated condition swaps the branches. Operations such as
`min` and `max` put their operand numbers in a consistent order. Reuse
requires a match on the operation and every operand number. The
[Lean model](../proofs/Order.lean) checks the comparison rewrites,
branch swap and table lookup rule. It assumes correct decoding and
fresh numbers for new entries. The [tests](../tests/order.py) exercise
the 64-entry limit and fallback when a 65th entry is needed.

Run the [guard replay](../evaluation/builds/selection_choices.py) with
a `kern-cross` binary built at
[2e0ef238](https://github.com/ParkerrDev/metal-lang/commit/2e0ef238f6e917f1f2b92259716647fc9d82693b).

```sh
make -j1 kern-cross
python3 evaluation/builds/selection_choices.py --guards /path/to/previous/kern-cross
```

This local, unscored replay covers six comparisons, four through eight
inputs and two equivalent rewrites per comparison. All 60 valid laws
passed without Z3, up from 24. Both checkers returned E47 on the 60
mutations and Z3 rejected all of them. Solver scripts and executable
bytes matched on all 180 builds. The executables gave 1,080 expected
answers across native x86-64, emulated AArch64 and Wasm in Node.

```metal
law flag(a,b,c,d)=(if max(a,c)<max(b,d) {0}else{1})==(if max(b,d)>max(a,c) {0}else{1})
law repeated(a,b,c,d)=(if a<b {c}else{d})==(if a<b {max(c,c)}else{d})
```

At [d0c0bc49](https://github.com/ParkerrDev/metal-lang/commit/d0c0bc497190b312bce33f964bc160f68a6f2d50),
`flag` fell from 280,214 to 236 units, but `repeated` still needed rank
search and rose from 65,930 to 65,979 units. These are internal work
charges, not elapsed times.

#### Repeated operands

The [checker](../src/order.s) now gives `max(c,c)` the number of `c`.
It also recognizes one level of nesting, such as `max(max(c,d),c)`.
Here the result is `max(c,d)`. With opposite operations, the shared
operand wins instead. For example, `min(max(c,d),c)` is always `c`.

The [Lean model](../proofs/Order.lean) covers both extrema, a median with
two equal operands, repeated Boolean conjunction or disjunction, and a
conditional with equal branches. Comparisons have separate rules.
The [tests](../tests/order.py) check negation, changed operands and the
64-entry table limit. Larger unmatched expressions can still require Z3.

In a local, unscored comparison with
[90032a6c](https://github.com/ParkerrDev/metal-lang/commit/90032a6c51b43cf8cffd2e21cc77f3c5d9cd5cb3),
`repeated` took 132 units, down from 65,979. The native compiler grew
by 24 bytes and the cross compiler by 32 bytes in this build.
The [replay](../evaluation/builds/selection_choices.py) covers four
rewrites, six comparisons and four through eight inputs. The local checker
proved all 120 valid laws, up from 48. Both versions returned E47 on all
120 mutations without a solver. Z3 rejected all 120. Solver scripts and
executable bytes matched for 360 builds. All 2,160 results matched the
independent calculation on x86-64 Linux, emulated Arm64 Linux and Wasm
in Node.

Build the previous cross compiler at the linked revision with its solver
available next to it, then run the following in the current checkout.

```sh
make -j1 kern-cross
python3 evaluation/builds/selection_choices.py --repeated /path/to/previous/kern-cross
```

#### Mixed minimum and maximum

The [absorption proof](../proofs/Order.lean) covers both positions of
the shared operand at each level. The checker requires an exact match.
For example, `min(max(c,d),e)` can be less than `e`. It also checks
the inner operation before reading either operand. The rule does not
regroup a longer chain such as `min(min(c,d),e)`.

With [5516e98f](https://github.com/ParkerrDev/metal-lang/commit/5516e98fb0505c05a0d96ec6b6fb5c2247787876)
as the baseline, a separate local replay covered all four positions
across six guards with four to eight inputs. The checker proved 120 of
120 valid laws locally, up from 48. Both versions left all 120 changed
laws for a solver, and Z3 rejected every one. Solver scripts and binaries
matched across 360 builds. The same three targets returned all 2,160
expected values. These checks are unscored. They do not measure speed.

```sh
python3 evaluation/builds/selection_choices.py --absorption /path/to/5516e98f/kern-cross
```

#### When calls differ after the first argument

Consider this program and a separate law file.

```metal
fn main(x,y)=if y>0 {x} else {x}
```

```metal
law same(x,a,b)=main(x,a)==main(x,b)
```

The program ignores the sign of its second argument. A constant
replacement always agrees with itself, as does any replacement that
reads only `x`. Neither can show that the law rules out some behavior.

The [checker](../src/order.s) now remembers the first complete argument
tuple in a trial. One replacement returns 0 on that tuple and 1 on
every other tuple. A second reverses the answers. For example, calls
on `(7,17)` and `(7,19)` can now disagree. A repeat of `(7,17)` must
still give the first answer, even after other calls. The same rule
applies across the premise and conclusion. Each coordinate costs one
evaluation instruction. The [Lean model](../proofs/Order.lean) covers
the equality test and why these functions supply signed witnesses.

In a local, unscored replay, the [position tests](../tests/order.py)
changed one argument from 17 to 19 at each position for arities one
through eight. Each of the 36 programs checked comparisons in both
directions. All passed with `--strict --order --no-solver`. The
[previous compiler](https://github.com/ParkerrDev/metal-lang/commit/7b7388ff25d9c1c7563ce5ce675d43975acd4f8f)
needed Z3 for all 36. The tests also compare the solver scripts and
executable bytes for three examples on x86-64, AArch64 and Wasm.
This search remains incomplete. A failed search cannot certify a law.

An unsupported operation, unsuccessful check or exhausted budget sends the entire original script to the ordinary proof path. With `--no-solver` an unresolved script gets E47. Without that flag, a concrete word counterexample can be reported directly. An inconclusive check falls back to Z3. Limits include a 64 KiB script, eight input slots, 24 distinct literals including the signed endpoints, 2,048 live instructions, 16,384 parsed terms and four million units of evaluation work. Sessions, task programs, raw code, symbol extraction and assumption policies keep their usual proof paths.

Run `make order-test` for the boundary cases, executable comparisons and Lean model. Run `python3 -B tests/order_differential.py` after building both compilers for 480 seeded programs. The [differential test](../tests/order_differential.py) checks Z3 against the complete path and requires both targets to agree on local acceptance. All 40 programs accepted by Z3 passed locally. The other 440 required fallback, and the combined path matched the Z3 diagnostics. These are development checks on public inputs.

### Bitwise laws

Ordinary `metal check` and `metal build` try a local proof for supported word equations. For example, XOR with the same mask twice restores the original value. A mask of 1 must change the value on the first application.

```metal
fn main(x,p)=bxor(x,p)
law undo(x,p)=main(main(x,p),p)==x
never fixed(x)=main(x,1)==x
```

Run `./metal check examples/toggle.kn`. Change the 1 in the last line to 0 and the compiler reports E35. It gives a concrete counterexample with `x = 0`. See the [recorded checks](word-checks.md) and [interactive example](https://parkerrdev.github.io/metal-lang/#word-laws).

To [replace a bit field](word-checks.md#replacing-a-bit-field), use `x-bit(x,m)+bit(y,m)`. The result takes bits selected by `m` from `y` and all other bits from `x`. In a live word query, Metal can check sums of disjoint words and differences that remove only set bits. At each bit, including the sign bit, Metal checks every row admitted by earlier equalities before using XOR for either result. For example, [`req bit(x,y)==0`](word-checks.md#arithmetic-under-a-guard) permits `x+y` and `req bit(x,y)==y` permits `x-y`. A possible carry or borrow keeps the original solver path. Try `./metal check examples/replace-bits.kn`.

A guard can also appear inside an `if`. In the [reservation example](../examples/reserve-bits.kn), `if bit(x,m)==0 { x+m } else { x }` sets the requested bits only when they are all free. On the busy path the checker can [skip the unused addition](word-checks.md#arithmetic-in-one-arm). Other uses of the sum still require a proof.

What if the mask can be any nonzero word? In [distinct.kn](../examples/distinct.kn), `req m!=0` requires at least one set bit somewhere in the mask. That bit changes in the output. The next law says two different inputs stay different when both use the same mask.

```metal
fn main(x,m)=bxor(x,m)
never fixed(x,m) req m!=0 = main(x,m)==x
law inject(x,y,m) req x!=y = main(x,m)!=main(y,m)
```

This [function](../examples/vote-bits.kn) reads three copies of a word. At each bit, the two matching copies determine the result.

```metal
fn main(a,b,c) = bor(bit(a,b),bit(c,bxor(a,b)))
law disjoint(x,p,q,r) req bit(p,q)==0 && bit(p,r)==0 && bit(q,r)==0 =
    main(bxor(x,p),bxor(x,q),bxor(x,r))==x
```

For example, 43, 40 and 46 differ from 42 in three separate positions. The result is 42. If two copies share the same error, their vote wins. The [laws](../examples/vote-bits.laws.kn) also check that limit.

```sh
make metal cross
./metal check examples/vote-bits.kn --strict --laws examples/vote-bits.laws.kn
./metal-cross build examples/ports/vote-bits-x86_64.kn --order --no-solver --spec examples/specs/vote-bits.kn -o build/repaired
./build/repaired 43 40 46
```

The [checker](../src/bitwise.s) evaluates all 64 bit positions in parallel. With at most eight input slots it needs at most 256 assignments per pass. Constants retain their bit patterns. To prove a disequality it suffices to find one position where the two words cannot agree under the premises. For equality constraints such as `bit(x,15)==5 && bit(x,240)==160`, the checker can select different assignments at different bit positions. It rechecks the assembled 64-bit values against the complete query before accepting a witness or reporting a counterexample.

The automatic path requires established word bounds and a word operation in a live proof. It handles equality, conjunction and restricted implications. The local search can track six whole-word differences. A premise inequality needs one difference. Refuting an equality can require another. On a search path, assertions can [reuse an identical masked difference](word-checks.md#repeated-differences). If no admissible bit can witness a required difference, Metal [rules out that path](word-checks.md#ruling-out-a-difference) before the ordered search. Signed comparisons and guards on integer selections still count separately. To refute an inequality, the checker tries to make its operands equal at every bit while satisfying all premises.

For example, two odd numbers cannot be bitwise complements. The final bit of each must be 1. Making one equal the complement of the other would require opposite bits at that same position.

```metal
law odd(x,y) req bit(x,1)!=0 && bit(y,1)!=0 = x!=bnot(y)
```

When the inequalities can use different positions, each position may use a different assignment. When they need the same position, a single assignment must satisfy both. An equality conclusion adds one more difference to find when constructing a counterexample. Metal tracks which differences can hold together, then replays the selected inputs on the original assertions. See the [proof and counterexample checks](word-checks.md#guarded-equalities).

The [three faulty copies](word-checks.md#three-faulty-copies) example checks a majority vote when every copy has changed. More than six required differences, unsupported scripts and budget exhaustion fall back to the original solver script, which may time out with E38. Use `--order --no-solver` to require local checking. The faster `--no-solver` path alone skips the proof transcript and reports E47 for outstanding queries.

For [signed word comparisons](word-checks.md#signed-comparisons), Metal checks the sign bit first and then the remaining bits from high to low. For example, `law mask(x,y) req x>=0 && y>=0 = bit(x,y)<=x` holds because masking can only clear bits of a nonnegative input. A signed comparison and a required difference each count toward the same limit of six. Run `./metal check examples/word-order.kn` for [examples](../examples/word-order.kn).

A law can check several signed bounds on a function result together. In [word-contract.kn](../examples/word-contract.kn), `meet(x,y)<=x && meet(x,y)<=y` holds for nonnegative inputs. Metal checks each call under the conditions that lead to it. Each way to refute a conjunction uses part of the same [search budget](word-checks.md#checking-both-bounds-of-a-function-result).

A [signed minimum or maximum](word-checks.md#signed-minimum-and-maximum) selects one entire operand, including when it feeds a bitwise operation. Each selection uses one signed comparison per branch. The checker also handles their composition in `clamp` when it can prove the interval is ordered. For example, the two bounds above can also be written as `meet(x,y)<=min(x,y)`. See [peak-byte.kn](../examples/peak-byte.kn) and its [specification](../examples/specs/peak-byte.kn) for an executable example.

[Boolean choices in word laws](word-checks.md#exactly-one-flag) include `||`, Boolean equality and inequality, and Boolean `if` expressions. For example, [exclusive.kn](../examples/exclusive.kn) tests whether the two low bits differ. Its [specification](../examples/specs/exclusive.kn) accepts exactly the patterns 01 and 10 for a result of 1. A counterexample to an OR must fail both tests on the same input. Short-circuited calls keep their input contracts.

[Integer conditionals](word-checks.md#integer-conditionals) choose one whole word under a comparison or a supported compound condition. The checker can follow either arm through nested bitwise expressions. For example, [flagged-byte.kn](../examples/flagged-byte.kn) returns a fallback when bit 7 is set. Its [specification](../examples/specs/flagged-byte.kn) constrains each arm separately. Unsupported conditions and exhausted searches retain the external solver path.

### Natural induction

A `nat` block contains equations over unbounded natural numbers. The compiler checks them directly in both compiler profiles. Run `./metal check examples/induction.kn --no-solver` to check the [addition proofs](../examples/induction.kn).

```metal
nat {
  rec plus(x,y) = y | succ(prev)
  law right_zero(x) = plus(x,0) == x by x
  law right_step(x,y) = plus(x,succ(y)) == succ(plus(x,y)) by x
  law commutative(x,y) = plus(x,y) == plus(y,x) by x
    using right_zero(y), right_step(y,x)
}
```

* `rec` recurses on the first argument. Before the vertical bar is the result at zero. After the bar, the first parameter denotes the predecessor and `prev` denotes the result for that predecessor with all other arguments unchanged. So `plus(0,y)` is `y` and `plus(succ(x),y)` is `succ(plus(x,y))`.
* `def` names a nonrecursive term. Terms may use the parameters, literals from 0 through 255, `succ(t)` and calls to earlier natural definitions. The literal limit concerns spelling only. A variable has no fixed bit width. Names cannot shadow earlier declarations. Every parameter must contribute to the declaration.
* `law` universally quantifies the parameters. With no `by`, the two sides must reduce to identical terms. With `by x`, Metal checks zero and then a successor using the law at the predecessor. All other parameters stay fixed.
* `using` applies earlier proved equations from left to right at the exact arguments listed. For a proof by induction, occurrences of the induction variable in these arguments refer to zero in the base case and the predecessor in the step. In the last law above, `right_zero(y)` handles the base case and `right_step(y,x)` handles the step.

Changing the right side of `right_zero` to `succ(x)` fails at zero (E55). Changing it to `0` passes at zero and fails on the successor (E56). E54 means that direct reduction failed. E53 means a resource limit was reached. A failed reduction can leave a true equation unresolved.

Use up to 16 parameters, 32 explicit law instances per proof and 256 nested parser or evaluator frames. The checker has 32,768 distinct terms and 1,048,576 units of work per invocation. Parsing terms, evaluating terms, applying definitions and probing the term table spend this budget.

The block can precede a function or task and contributes no executable bytes. Natural definitions and laws share the file's declaration names. They remain separate from runtime expressions, ordinary SMT expressions and external `--laws` files. This keeps the new rules out of the trusted assumptions for executable contracts. `symbols` reports natural types and `assumptions` lists the proved laws with empty dependencies. `smt` rejects a unit containing a natural block with E29. See [the checking rules](verification.md#natural-equality) and the [Lean replay](../evaluation/proof_tasks/README.md#addition-in-three-languages).

### List induction

A `seq` block proves equations about finite lists. Try `./metal check examples/sequences.kn --no-solver` with the [complete example](../examples/sequences.kn).

```metal
seq {
  rec map(xs:[A],f:A>B) = nil(B) | cons(f(head),prev)
  law map_length(xs:[A],f:A>B) = len(map(xs,f)) == len(xs) by xs
}
```

Each uppercase letter from `A` to `Z` stands for an arbitrary element type. Use `[A]` for a list of those elements, `A>B` for an arbitrary total function from `A` to `B`, and `nat` for a natural number. Write a type on every parameter. Metal infers the result from the first expression. Type letters keep their identity across declarations. Passing a `[B]` to a parameter declared `[A]` fails with E57.

* `nil(A)` constructs the empty list of type `[A]`. `cons(x,xs)` adds one element at the front. `len` gives zero on the empty list and the successor of the tail length on a nonempty list. The value of `f(x)` stays symbolic.
* Use `def` for a nonrecursive expression. A `rec` definition splits on its first parameter, which must be a list. Left of the bar, that parameter is empty. Right of the bar, `head` denotes the first element, the parameter denotes the remaining list and `prev` is the answer for that tail with all other parameters unchanged. Both branches must have the same type. Definitions can use earlier `nat` and `seq` declarations. A `nat` block can only use natural declarations.
* Without `by`, a law must reduce to identical terms. With `by xs`, Metal first checks the empty case. Then it assumes the equation on an arbitrary tail and checks the equation for that tail with a fresh element prepended. The induction variable can be any list parameter used in the equation. E58 rejects recursion or induction on another type.
* A `using` clause supplies earlier laws at explicit arguments. In the step, Metal installs the tail equation before processing these instances in order. A hint mentioning `head` applies only in that step. For example, `rev_last(rev(xs),head)` moves the final element to the front when proving that reversing twice restores the list. A hint cannot introduce a new assumption or hide an unused parameter.

Change the right side of `map_length` to `1` and the empty case fails with E55. Change it to `0` and the nonempty case fails with E56. E54 reports an unresolved direct equality. E53 reports exhaustion of the [shared natural and list budgets](#natural-induction).

List proofs have no runtime representation. They cannot justify a machine operation or appear in an external `--laws` file. Use `symbols` to inspect the inferred types and `assumptions` to check dependencies. SMT export fails with E29. See the [verification boundary](verification.md#list-equality).

### Paired recursion

A `seq` block can compare two lists or walk a list and a natural number together. The [set example](../examples/sets.kn) treats a finite list of Booleans as a set of positions, starting at zero. Missing bits read as false.

```metal
seq {
  zip union(xs:[bool],ys:[bool]) = ys | cons(head,xs) | cons(head || peer,prev)
  zip member(xs:[bool],i:nat) = false | head | prev

  law idempotent(xs:[bool]) = union(xs,xs) == xs by xs
  law membership(xs:[bool],ys:[bool],i:nat) =
    member(union(xs,ys),i) == member(xs,i) || member(ys,i) by xs,ys,i
}
```

`zip` is a recursive definition with three branches in order. The first parameter must be a list. The second must be another list or a natural number.

| Input | Bindings |
| --- | --- |
| Empty first list | Both parameters retain their input values. No head exists. |
| Nonempty first list and empty second list or zero index | `head` is the first element. The first name now means the tail. The second parameter is still empty or zero. |
| Both can advance | The first name means the tail and `head` is the removed element. The second name means its tail or predecessor. For a second list, `peer` is its removed element. `prev` denotes the recursive answer on the smaller arguments. |

All branches return the same sort. Extra arguments remain fixed. Only the last branch can use `prev`. A `zip` declaration reserves `peer` even when the second parameter is a natural number. Neither `head` nor `peer` is an index. For example, the middle branch of `member` looks up index zero, so it returns the current head.

Use `bool`, `[bool]` and `nil(bool)` for Booleans, lists and the empty bit list. Function types such as `A>bool` are allowed. The operators `!`, `&&` and `||` bind in that order, strongest first. Both operands are checked. The checker simplifies constants, repeated operands and double negation. Parentheses group a term. More involved identities may need case analysis.

```metal
seq {
  law complement(p:bool,q:bool) = !(p || q) == !p && !q cases p,q
}
```

`cases` checks every combination without an induction hypothesis. Each selected Boolean takes both values, each natural is zero or a successor, and each list is empty or has a fresh head and tail. Each name must be a distinct parameter. The same case splits can follow the first list in `by xs,ys,i`. Only `xs` is the induction variable. Each split adds two choices in both the empty and nonempty checks.

In the induction step, the hypothesis uses the tail of `xs` and the tails or predecessors of every split parameter that advances. A zero, empty list or selected Boolean stays fixed. This is valid because the tail equation holds for every choice of the other parameters. Hints use these same bindings before the checker reconstructs the nonempty lists and successors for the goal. The checker never shares a hypothesis between branches. All combinations draw from the [same checking budget](#natural-induction). A failed reduction can mean that a true equation needs more information.

### Conditional laws

The [digit example](../examples/digit.kn) clamps a number to the range 0 through 9. It leaves every digit unchanged. Clamping 12 changes the input, so the identity law needs a premise. The output bounds hold for every input.

```text
axiom nonnegative(x) = x >= 0
axiom digit(x) = nonnegative(x) && x <= 9
law unchanged(x) assuming digit(x) = clamp(x) == x
never carries(x) assuming digit(x) = clamp(x) + 1 > 10
law bounded(x) = clamp(x) >= 0 && clamp(x) <= 9
```

An `axiom` names a Boolean hypothesis with typed parameters. Each predicate must be satisfiable somewhere in its parameter domain. Only a later axiom body or the `assuming` clause of a `law` or `never` may reference it. Choose either `req` or `assuming` for the clause. The latter must reference at least one axiom. The checker requires the entire premise to be satisfiable and checks the conclusion for every input satisfying that premise. An unused hypothesis cannot authorize a later claim or a runtime operation.

```sh
./metal assumptions examples/digit.kn > build/digit.review.json
python3 -m json.tool build/digit.review.json
```

Inspect the source and dependency lists. After approval, keep the original file under separate control. For this local example, use that file directly.

```sh
./metal check examples/digit.kn --policy build/digit.review.json
./metal build examples/digit.kn --policy build/digit.review.json -o build/digit
./build/digit 12
```

The executable prints `9`. In the report, `unchanged` and `carries` each name `digit` directly. Their closures include `nonnegative` and `digit`. The closure of `bounded` is empty. The dependency lists include every syntactic reference, even a negated term or a call on an unreachable path. Inspect the predicate expression to see which condition actually holds.

The checker accepts up to 64 such declarations in one pure file. These declarations require a reviewed policy for `check`, `build`, `symbols` and `smt`. Use the same target for review and build. Changes to source bytes, including formatting and comments, require a new review. E99 reports policy or scope errors. E37 rejects impossible predicates and premises. E34 and E35 identify failed conclusions. A policy cannot be combined with raw code, tasks, parallel predicates, external laws or strict release builds. See the [logic and trust boundary](verification.md#conditional-proof-rules).

## Iteration

```metal
fn sum(n:u8) ens 2*out == n*(n+1) =
  fold i in n, s=0 inv 2*s == i*(i+1) { s+i+1 }
```

A fold occupies the whole function body. The count is evaluated once and must be nonnegative. The index runs from zero to the count exclusive. The body returns the next accumulator. Metal checks the initial state, one arbitrary iteration including overflow, and the exit postcondition. At calls the verifier uses the proven postcondition for the fold result. Give it enough information to support later obligations. There is no unbounded loop or recursion.

### Checking a Rune text field

[Rune's grapheme scanner](../rune/field/cluster.kn) checks 156 ranges to
identify pictographic characters. A second function packs the previous
state and the next character's properties into six bits. The compiler can
now prove both table reads and the three additions to the state without
asking the solver.

The [fold checker](../src/fold.s) reuses checked requirements when it
evaluates the count. A known nonnegative lower bound settles the sign
check. For the step alone the index starts at zero and stays strictly
below the count. The accumulator fits a signed word. The checker applies
the invariant's comparisons there, after checking the initial state.
The step's index bound does not apply at exit, where the index equals the
count. An abstract fold still exports only its checked postcondition.

For example, the following counter needs no solver query for `s+1`.
The index is at most 63 in the step and the invariant makes `s` equal to it.

```metal
fn count(n) req 0<=n<=64 ens out==n =
  fold i in n,s=0 inv s==i {s+1}
```

The [word checker](../src/bitwise.s) bounds AND by either nonnegative
operand. For nonnegative OR and XOR it fills every bit through the
highest possible set bit. Taking the OR of the upper endpoints alone
would be wrong. Two values bounded by 8 can be 7 and 8, whose OR is 15.
Complement reverses the signed endpoints. The same rules cover decoded
checked instructions. See the [Lean lemmas](../proofs/Kern.lean),
[boundary tests](../tests/compiler.py) and [incremental edits](../tests/session.py).

| Compiler | Queries | Successful measured checks | Median successful check |
| --- | ---: | ---: | ---: |
| [Previous](../evaluation/builds/history/cluster/previous.smt2) | 9 | 12/12 | 2,471.69 ms |
| [Fold changes only](../evaluation/builds/history/cluster/fold.smt2) | 6 | 11/12 | 5,295.43 ms |
| [Fold and word changes](../evaluation/builds/history/cluster/current.smt2) | 3 | 12/12 | 17.16 ms |

The intermediate build was slower and returned E38 once, meaning the
solver returned unknown or malformed evidence. The [raw attempts](../evaluation/builds/history/cluster/timings.csv)
include that failure. The final three queries check entry, preservation
and the result. The [replay](../evaluation/builds/cluster_replay.py)
checks every other transcript byte and compares the previous and final
program images on x86-64, AArch64 and Wasm with the Rune test entry point.
All three matched byte for byte. The [field replay](../rune/field/test_field.py)
checked 93,600 key events on x86-64 and matched 415 sampled calls under
AArch64 emulation.

This was a local, unscored check of one file selected for its costly
queries. The [timer](../evaluation/builds/cluster_check.py) started a fresh
process for each check, including solver startup. One warmup block preceded
two copies of all six orders shuffled on a shared laptop. Compiler text
grew by 356 bytes. These times do not measure editing latency, application
speed, full builds or other languages. See the [host and hashes](../evaluation/builds/history/cluster/run.json)
and [archive tests](../evaluation/builds/test_cluster_check.py).

To reproduce from the study revision, start with
[ebc04e2](https://github.com/ParkerrDev/metal-lang/commit/ebc04e21c1bc26f8e9b121852669882136f6d54d)
and use the same solver for all three builds. Choose an available CPU.

```sh
f=build/cluster-study
mkdir -p "$f"
git archive ebc04e21c1bc26f8e9b121852669882136f6d54d Makefile src native | tar -xf - -C "$f"
ln -s "$PWD/.venv" "$f/.venv"
make -j1 -C "$f" kern kern-cross
cp "$f/kern" "$f/previous"
cp "$f/kern-cross" "$f/previous-cross"
cp src/fold.s src/function.s "$f/src/"
make -j1 -C "$f" kern
cp "$f/kern" "$f/fold-only"
cp src/bitwise.s "$f/src/"
make -j1 -C "$f" kern kern-cross
ln -s "$PWD/rune" "$f/rune"
(
  export PYTHONPATH="$PWD"
  cd "$f" || exit 1
  taskset -c 26 python3 -m evaluation.builds.cluster_check ./previous ./fold-only times.csv
  python3 -m evaluation.builds.cluster_replay ./previous-cross ./fold-only
)
python3 -m unittest evaluation.builds.test_cluster_check
```

## Arrays

```metal
fn main(n) = {
  let a = [1,4,9,16];
  let b = a;
  if n >= 0 && n < len(b) { b[n] } else { 0 }
}
```

`len(b)` and `b[n]` are shared reads. Moving the whole array invalidates the old binding. Array moves in conditional or repeated contexts are rejected conservatively. Arrays cannot cross a function boundary. Pure arrays have no writable references or pointer conversions. Tasks support [lexical borrowing of global storage](tasks.md#borrowing-task-storage).

## Parallel predicates

```sh
./metal build examples/parallel.kn --parallel -o build/parallel
build/parallel 0 99
build/parallel 0 100
```

The [example](../examples/parallel.kn) prints 1 then 0. `both(left,right)` evaluates two Boolean predicates eagerly. It returns their conjunction after both complete. Each may read a private snapshot of initialized bindings. Neither receives the other predicate's truth as a premise. For example, `both(x!=0,10/x>0)` fails to check because the division still runs for zero.

Use `--parallel` for exactly one unconditional split in the pure entry function. A child evaluates the left operand and its parent evaluates the right. Both can call earlier pure functions. The compiler rejects nested splits, moves inside either operand, conditional or repeated splits, raw instructions, I/O tasks and splits inside proofs. The subset has no shared mutable references, worker pool, atomic operations or general thread API. A split in a function precondition or postcondition is illegal.

The [x86-64 emitter](../src/parallel.s) and [AArch64 templates](../native/aarch64/templates.s) request a child with [Linux clone](https://man7.org/linux/man-pages/man2/clone.2.html) using only SIGCHLD and a null child stack. The kernel gives the child its own copy-on-write address space. This can consume substantial kernel and memory resources. The child returns one bit through exit 48 or 49. The parent checks [wait4](https://man7.org/linux/man-pages/man2/wait.2.html) against the exact PID and full status word. A failed split, interrupted or unsuccessful join, signal death or unexpected status exits 74 without printing a value. Assume normal child reaping, sufficient resources, private mappings, OS isolation and an uncompromised process. External termination of the parent can leave the bounded child to the OS reaper. There is no timing or side-channel guarantee.

## Native instructions

Use a normal expression when the same code should run on both targets. An agent specializing a function can use `asm.checked` or `bytes.checked` in an executable pure expression. Both spellings must encode exactly one instruction in this table for the selected CPU.

| Result | x86-64 assembly | Bytes | AArch64 assembly | Bytes |
| --- | --- | --- | --- | --- |
| `x+1` | `inc rax` | `48 ff c0` | `add x0, x0, #1` | `00 04 00 91` |
| `x-1` | `dec rax` | `48 ff c8` | `sub x0, x0, #1` | `00 04 00 d1` |
| `0-x` | `neg rax` | `48 f7 d8` | `neg x0, x0` | `e0 03 00 cb` |
| `x+x` | `add rax, rax` | `48 01 c0` | `add x0, x0, x0` | `00 00 00 8b` |
| `x+y` | `add rax, rcx` | `48 01 c8` | `add x0, x0, x1` | `00 00 01 8b` |
| `x-y` | `sub rax, rcx` | `48 29 c8` | `sub x0, x0, x1` | `00 00 01 cb` |
| `x*y` | `imul rax, rcx` | `48 0f af c1` | `mul x0, x0, x1` | `00 7c 01 9b` |
| `bit(x,y)` | `and rax, rcx` | `48 21 c8` | `and x0, x0, x1` | `00 00 01 8a` |
| `bor(x,y)` | `or rax, rcx` | `48 09 c8` | `orr x0, x0, x1` | `00 00 01 aa` |
| `bxor(x,y)` | `xor rax, rcx` | `48 31 c8` | `eor x0, x0, x1` | `00 00 01 ca` |
| `bnot(x)` | `not rax` | `48 f7 d0` | `mvn x0, x0` | `e0 03 20 aa` |

```metal
fn step(x:i32) = asm.checked(x) "inc rax"
fn main(x) = if -2147483648 <= x <= 2147483647 { step(x) } else { 0 }
law next(x:i32) = main(x)==x+1
```

Metal evaluates each input once, from left to right. The second input goes in `rcx` or `x1`. For example, `asm.checked(x,y) "xor rax, rcx"` and `bytes.checked(x,y) "48 31 c8"` both implement `bxor(x,y)` on x86-64. See the [x86-64](../examples/ports/vote-bits-x86_64.kn) and [ARM64](../examples/ports/vote-bits-aarch64.kn) voters. Supplying the wrong number of inputs gives E23.

For a two-input arithmetic example, the [x86-64](../examples/ports/predict-x86_64.kn) and [AArch64](../examples/ports/predict-aarch64.kn) predictors compute `x+(x-y)*2`. Each clamps its inputs before subtracting. The [independent specification](../examples/specs/predict.kn) uses `3*x-2*y`. Both ports and the [portable expression](../examples/predict.kn) produce identical module bytes for a given CPU. [Replay the proof](word-replay.md#two-register-arithmetic) to check each intermediate result.

The compiler checks the complete byte sequence and submits the corresponding arithmetic or bitwise proof obligation. Every path reaching the instruction must keep its result inside i64. An unrestricted increment fails with E30 at the largest signed input. An unsupported operation gives E59. Invalid hex and misaligned ARM instruction sequences retain E61 and E64. A successful check covers the register operation under the [instruction model](verification.md#two-native-ports). It does not guarantee that the operation is what the author intended. Use independent laws to catch a valid but wrong operation.

These expressions need no raw flag and can participate in strict builds. Use the [x86-64](../examples/ports/odd-x86_64.kn) or [AArch64](../examples/ports/odd-aarch64.kn) source with the same laws.

For acyclic integer programs with calls and local arrays, the desktop builder accepts [`--program-proof`](program-replay.md). This second check uses an independent decoder and Z3. It rejects unsupported programs before replacing the destination. On the desktop builder, [add `--laws` to `--program-proof`](program-replay.md#check-your-own-laws) to check several calls to the emitted `main` against a law or impossibility claim alongside the required specification.

The desktop builder accepts `--word-proof` for a straight-line bitwise function or a supported signed arithmetic function with local slots, forward branches, `median`, `keep`, `keep[4]` and `watch`. A rule can also give several `lo <= out <= hi` constraints joined by `&&`. Their intersection must select exactly one signed word for every input. The builder requires [independent Lean replay](word-replay.md) of a native module against an exact word specification before publishing the executable. Checked assembly and checked literal bytes can produce the same proof. Unsupported instructions or specifications stop this build.

```sh
make metal cross
./metal build examples/ports/odd-x86_64.kn --strict --laws examples/odd.laws.kn -o build/odd
./metal-cross build examples/ports/odd-aarch64.kn --target aarch64 --strict --laws examples/odd.laws.kn -o build/odd-arm
./build/odd 21
```

### Unrestricted raw functions

```metal
raw fn twice(x) = asm(x) "add rax, rax"
raw fn main(x) = bytes(twice(x)) "48 ff c0"
```

Build this example with `./metal build examples/raw.kn --raw -o build/raw`. Input and result use RAX. Preserve RBP, RSP, the stack, memory and control flow if the remaining generated code is to work. No checker enforces that promise. Raw functions return i64 and cannot appear in proofs or safe calls. Every caller must also be raw.

`asm` accepts one exact target-specific spelling from the instruction table in [native.s](../src/native.s). `bytes` accepts arbitrary pairs of hexadecimal digits separated by optional spaces. There is no assembler subprocess, relocation processing or CPU feature check. Running such a program grants the inserted instructions the process's full authority.

### Checking two native ports

The [portable version](../examples/odd.kn) computes twice the input plus one with signed 64-bit wraparound. Metal normally rejects arithmetic that might overflow. The code makes the wrap explicit by shifting the input into the safe interval before doubling. The [external laws](../examples/odd.laws.kn) cover the lower, middle and upper ranges and rule out every even result.

```sh
./metal check examples/odd.kn --strict --laws examples/odd.laws.kn
make raw-ports-test
```

The second command checks [x86-64](../examples/raw.kn) and [AArch64](../examples/raw-arm.kn) versions with Lean, then compares both with the portable program. It needs Lean, the local solver and qemu-aarch64-static on x86-64 Linux. Read [which bytes the proof covers](verification.md#two-native-ports) before reusing it. Strict builds still reject raw functions.

## Strict external laws

```sh
./metal check examples/sensors.kn --strict --laws examples/sensors.laws.kn
```

`--strict` requires an entry point and a separate laws file. It rejects
`--raw`. Each external law must pass for the program, then admit a
counterexample under a different implementation of `main`. The
[checker](../src/challenge.s) chooses one total i64-valued function
for every direct call in the requirement and conclusion. Repeated inputs
give the same result. Both the program and its replacement must meet the
requirement at the same law inputs. Only the replacement may violate the
conclusion. For `never`, the conclusion is the negation of the body.

For `fn main(x)=x`, these laws both hold. Only the second constrains
what the function returns once the requirement holds.

```metal
law repeated(x) req main(x)>0 = main(x)>0
law stronger(x) req main(x)>0 = main(x)==x
```

The first law gets `E52`. A replacement returning zero would violate
the requirement too. For the second law, consider input 1 and a
replacement returning 2. Both answers are positive, but only the
original equals the input. Check the laws separately to see both results.

The [sign tests](../tests/order.py) combine the six comparisons with zero
in all 36 premise and conclusion pairs for the identity program. A local,
unscored replay found 12 implications that the
[previous compiler](https://github.com/ParkerrDev/metal-lang/commit/8363e7da0ea6e716fe0ec784b9a5e5f908e9f009)
accepted and strict mode now rejects with `E52`. Both compilers rejected
the other 24 as false with `E34`. The [Lean model](../proofs/LawCoverage.lean)
shows why a premise that forces the conclusion leaves no possible
counterexample. The proof covers the logical rule. The [session
tests](../tests/session.py) check edits to an external requirement.

Keep standalone mathematical lemmas in the program file. The release
signing target uses strict mode.

#### Independent reference helpers

A reference helper used by a strict external law must be independent
of `main`. Consider this program and a separate law file.

```metal
fn main(x) = min(x,99)
fn alias(x) = main(x)
def reference(x) = alias(x)
```

```metal
law expected(x) = main(x)==reference(x)
```

This law compares the program with itself. The [previous checker](https://github.com/ParkerrDev/metal-lang/commit/961d3b6e0c1904131c6049565eb7528e3a7c2c08)
accepted it because replacing the direct call left the call through
`reference` unchanged. The [call checker](../src/function.s) now reports
`E52`. To check a cap of 100, write `law expected(x)=main(x)==min(x,100)`
with the built-in `min`. That law exposes the wrong answer at 100.
Use [an external specification](#exact-output-specifications) when the reference
also needs its own namespace.

The check follows calls through both `fn` and `def`, including contracts
and unreachable branches. It applies to helpers used in external
requirements as well as conclusions. An unused wrapper can stay in the
program. A helper that supplies a value to `main` can still be used
independently in a law. Ordinary `--laws` checks allow dependent helpers.

In a local, unscored [call graph test](../tests/resilience.py), every
function returned its argument. The previous compiler accepted all 33
reference choices. The revised compiler rejected all 15 that reached
`main` and accepted all 18 independent choices. A separate graph walk
determines reachability. [Session tests](../tests/session.py) introduce
and remove a dependency while keeping the law file unchanged. These
checks cover circular references. Broader specification quality remains open.

This sensitivity test only asks whether the proposition rules out some behavior. For example, a single check of `main(0)` still permits arbitrary behavior at other inputs. Review specifications for coverage. The checker transforms direct calls in the generated requirement and conclusion. Whole-program mutation analysis remains separate.

## Resilient expressions

`min(a,b)` and `max(a,b)` evaluate two integers left to right exactly once and use signed conditional moves. Known ranges propagate through both operations. `median(a,b,c)` returns the middle of three integers, including ties. The compiler evaluates each argument once in source order and uses comparisons and conditional moves to avoid overflow. With known input ranges, it takes the median of the lower bounds and the median of the upper bounds. An earlier user declaration of the same name takes precedence. See the [sensor example](../examples/sensors.kn) and [token and executable measurements](compact.json).

Use `keep name = expression;` for a triplicated integer, Boolean or enum local. Each read requires two copies to agree. Use `keep[4] name = expression;` to require agreement from three of four copies. Both forms evaluate the initializer once, repair a single damaged copy on read and exit with status 66 if too few words match. With two damaged copies, only the four-copy form guarantees refusal even if the two wrong words match. Other copy counts are rejected. See the [protected local example](../examples/protected.kn).

`watch condition;` is an assertion that must both pass verification and execute at runtime. The [fault model](resilience.md) covers costs, exit codes and limitations. `metal audit` checks a compiled executable's integrity without running it.

## Diagnostics and offsets

Use `./metal --json check file.kn` for newline-delimited JSON on standard error. Put the flag before the command to include invocation errors. A failed check returns a nonzero status and an error object with `code`, `path`, `line`, `message` and an optional solver `model` (null when absent). The path maps bytes to code points 0 through 255. In Python, use `path.encode("latin1")` to recover the original Linux path, even for invalid UTF-8. A successful check emits an info object. A successful build is silent unless raw instructions trigger W01. SMT output stays on standard output.

```sh
make build/metal-locate
./metal --json build bench/clamp.kn --no-solver --map -o build/clamp
build/metal-locate bench/clamp.kn build/clamp.kmap build/clamp 0xb0
```

The [locator](../native/locate) resolves a decimal or hexadecimal file offset. Subtract the image load bias from a program counter for a direct Metal ELF. For a network module use an offset from the embedded KTM1 image and pass the original module file. Rows correspond to function declarations for pure code, and procedure declarations and statement starts for tasks. They include inlined helper and literal bytes within those spans. They carry no variable locations or exact subexpression positions. The startup code and trailer have no source line.

The sidecar binds the program source and artifact with CRC-32C. Use signed manifests for provenance and for dependencies such as a separate laws file. Publication uses separate renames, with the map first. A failed or interrupted build can leave an unusable map. Require build success and a matching map before debugging.

### Definitions and types

```sh
./metal symbols examples/clamp.kn --laws examples/laws.kn
./metal-cross symbols utilities/lfetch.kn --target aarch64 --io --net
```

The compiler checks the complete unit before writing newline-delimited JSON definitions to stdout. It reports diagnostics on stderr in the same format as `--json check`. Discard the result on any nonzero exit, including a stream error. Each invocation starts fresh. Use the same source, compiler, target, law files and authority flags as the build.

* `path`, `byte` and `line` identify the first byte of the declared name. Bytes count from zero, lines from one. Paths use the diagnostic byte encoding.
* `name`, `owner` and `kind` identify declarations. Top-level owners are null. Nested blocks can reuse a name in separate scopes. Key rows by path and byte position. The compiler emits rows as scopes close. Task aliases use the kinds `borrow` and `borrow var` with their procedure as owner. They inherit the element type and count of their source and have no separate runtime location.
* `type` records a result, parameter, binding or element type. `count` gives arity for callable declarations and length for arrays, word stores and buffers. A `layout` reports its field count. A `field` reports its layout in `owner` and its declared type in `type`. An `enum` reports its variant count. Each `variant` names its enum in `owner` and `type`. Other declarations have count zero. An array holds i64 elements.
* For a `field`, `offset` gives the byte offset within its immediate layout, including zero. For a function or procedure it gives the entry relative to the image. `frame` is a signed byte displacement from the frame base after the prologue. For a pure parameter passed in `rax`, `register` names that register and `frame` is null. The input is live at the private entry or immediately after the launcher argument load at `main`. A conditional move can replace it with the result. For a [promoted task local](tasks.md#native-loop-lowering), `register` names its target register and `frame` is null. Inspect that register only after initialization and through the last use. Another local can reuse it even within the same block. The symbol list gives no precise instruction ranges. Other symbols have a null `register`. All three fields can be null. Proof-only bindings have no runtime location. Moved array metadata gives no single readable scalar slot. For `keep`, the offset points at the lowest-addressed replica. Read all three words to inspect a vote.

This is a declaration index. It does not resolve arbitrary references or provide variable lifetime ranges. A stack slot is meaningful only inside its declaration's live range after initialization. Indexing reserves up to 131,072 records and extra identifier storage. Exhausting those limits fails the query.

### Debugging a task

Run `make debugger-test` with GDB supporting both architectures and a recent `qemu-aarch64-static` supporting Unix sockets. The [session](../tests/debugger.py) builds [debug.kn](../examples/debug.kn), binds the symbols and map to their image, stops on line 4, reads the argument 21 and local 42, locates the call on line 7, then checks exit 42. The second session uses emulation. To repeat on an AArch64 Linux machine, copy the exported directory and the matching checkout and run `python3 -B tests/debugger.py aarch64 build/debug/aarch64 --run` there. Only debug a trusted executable. The colocated hashes detect accidental changes.

For a direct task ELF, GDB's `starti` gives the loaded entry PC. Subtract the ELF entry offset to get the image base. Use a hardware breakpoint at the base plus a mapped offset, or wait for the first task storage `mmap` before inserting software breakpoints. A software trap installed earlier changes bytes checked by the startup CRC. The frame base is `$rbp` on x86-64 or `$x29` on AArch64. Its first two words are the caller frame and saved return address. Map the last byte before that address to the call site. Stop at the entry task. These conventions do not describe foreign frames, raw instructions or general DWARF unwinding.
