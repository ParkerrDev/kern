# Native table tasks

Build a task with [source inclusion](../../docs/include.md) and `--io`.
[rows.kn](rows.kn) reads a KTB1 file, applies the KTL1 log on stdin to
one named table and emits its rows as a single KTL1 record, without the
magic. An empty result emits nothing. From the checkout root:

```sh
./metal build forms/native/rows.kn --include . --io -o build/rows
python3 -B -c 'from forms.storage import encode
from forms.table import Table
import sys
sys.stdout.buffer.write(encode(Table(("id","color"), ((1,"blue"),))))' > build/colors.ktb
build/rows build/colors.ktb colors 1 </dev/null > build/colors.record
PYTHONPATH=. python3 -B tests/forms_native.py
```

## Includes

Declare the caller's globals first, then include **one** of the following
inside the task. Each file includes its dependencies.

| File | Operations |
| --- | --- |
| [storage.kn](storage.kn) | Call `crc_init()` once. Put a filename in `path`, then call `load(n)` with its length. The result is a table index. |
| [log.kn](log.kn) | Adds `log_check(start,size,1)` to retain complete transactions from an arena slice and return the committed length. Call `replay(t,put(want,0,"colors"),1)` for a one-column key. |
| [write.kn](write.kn) | Adds transaction encoding and checksummed framing. It does no publication or locking. |

After those declarations, [keys.kn](keys.kn) adds named integer and text
column lookup, key validation and binary search. Supply `buf want[64];`
before storage.kn if using that reader alone. Pass a column returned by
`need_int(t,put(want,0,"id"))` to `keyed(t,k)` before using
`find_key(t,k,id)`. A miss returns -1. [row.kn](row.kn) adds simple
integer-key changes and integer and text cells after write.kn. As with
local declarations, each imported task binding must be used. The lookup
test in [forms_native.py](../../tests/forms_native.py) shows both helpers.

To encode a table after reading or replaying it, include
[pack.kn](pack.kn) and [encode.kn](encode.kn) after the reader. Omit
pack.kn if using write.kn, which already includes it.

```metal
task {
  include "forms/native/storage.kn"
  include "forms/native/pack.kn"
  include "forms/native/encode.kn"
  proc main() {
    crc_init();
    let t=load(arg(1,path));
    let start=encode_table(t);
    write(1,arena,start,arena_used-start);
    return 0;
  }
}
```

`encode_table(t)` appends one checksummed KTB1 image to the arena and
returns its start offset. Keep room for the complete image. The encoder
reuses dictionary scratch space, preserves binary64 bits and picks the
shortest integer format with the same tie order as the Python encoder.
It assumes the table came from the reader or replay. After consuming the
image, set `arena_used=start` to reuse its space. The caller handles
[durable replacement](../log.md#compacting). The native tests compare
encoded bytes after replay, including empty tables, missing values,
overflowing deltas, run lengths, dictionary references and binary data.

## Representation and limits

Tables share a 160 MiB byte arena and a pool of 6291456 decoded cells.
The static reservation also covers 64 tables, 1024 columns, up to 2097152
dictionary entries per column, 262144 logged operations and 2097152 logged
cells. Replay allocates a new set of columns for each changed table.
The Python [storage](../storage.md#limits-and-checks) reader accepts the
same shapes for one table: 64 columns, 6291456 cells and a 160 MiB file.
Natively, one text or bytes column also holds at most 2097152 values, and
every loaded table shares the pools above.

For table `t`, use `tab_rows[t]`, `tab_first[t]` and `tab_width[t]`.
Column `k` has its name at `col_name[k]` with byte length `col_name_n[k]`.
The cell at row `r` has index `a=col_cells[k]+r`. A negative `cl[a]`
means null. Otherwise `cv[a]` is an integer (tag 1), a binary64 bit
pattern (7), or a start offset in `arena` for text (2) or bytes (6)
with length `cl[a]`. An all-null column has tag 0. The reader checks
CRC, varints, presence maps, column names, dictionary references and UTF-8.
Leave the input bytes in place while any cells refer to them.

Read all inputs before `tx_begin()`. Each `tx_change(name_length,keys,width)`
takes the name from `want`. Encode the full row with `tx_cell(tag,value,length)`.
A zero width deletes a key and takes just the key cells. `tx_finish()`
returns the payload offset. Call `tx_frame(start,arena_used-start,0)`
to validate it and fill the 12 bytes before it. Pass 1 instead of 0 to
retain the new operations and check cumulative log capacity. The caller
owns schema checks and the [durable write protocol](../log.md#writing).
These are runtime checks in effectful tasks. They do not prove durability.
