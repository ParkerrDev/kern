# Query JSON Lines with ljson

Build once with `make ljson` on Linux x86-64. Supply paths and thresholds
on the command line. Each line contains one JSON value, except for `entries`, which reads a single array.

```sh
printf '%s\n' '{"status":200,"user":{"id":5}}' '{"user":{"id":7},"status":404}' |
  build/ljson pick status 400 user.id status
# {"id":7,"status":404}
```

| Command after `build/ljson` | Output |
| --- | --- |
| `count` | Number of records |
| `count status 400` | Number with integer status at least 400 |
| `sum ms` | Checked signed 64-bit sum of all durations |
| `first id` or `last id` | JSON token in the first or last record |
| `raw user.name` | One value per record, decoding JSON strings to their UTF-8 bytes |
| `pick status 400 user.id path ms` | An object with keys `id`, `path` and `ms` for each qualifying record |
| `compact` | Re-encode each value without extra whitespace |
| `sorted` | Compact each value and sort keys in every nested object |
| `raw-sorted user` | Like `raw`, with compact, sorted output for objects and arrays |
| `entries` | Convert one array of key and value records to an object |

A dot alone selects the root. Dots between names descend through objects.
Each path has at most 16 components, each from 1 to 255 UTF-8 bytes.
A leading dot is optional. A repeated member replaces the previous one
even when the replacement lacks a requested child. Arrays can be selected
whole. Array indexing and names containing dots or line feeds are outside
this syntax.

`pick` takes up to 15 output paths. Their final names must be unique and
contain no double quotes, backslashes or ASCII control characters.
The `pick`, `first` and `last` commands preserve the JSON token spelling.
Both raw modes decode strings. Those may contain newlines or NUL bytes after decoding.
Missing values print as `null`. A threshold ignores missing and null
values. Other comparisons and every summand require signed 64-bit integer
tokens. On empty input, `first` and `last` print `null`, counts and sums
print zero, and `entries` requires an array. The other commands print nothing.

## Object conversion

```sh
printf '%s\n' '[{"key":"z","value":1},{"name":"a"},{"key":"z","value":[2]}]' |
  build/ljson entries
# {"z":[2],"a":null}
printf '%s\n' '{"z": 0, "a": {"b": 1, "a": 2}}' | build/ljson sorted
# {"a":{"a":2,"b":1},"z":0}
```

Each entry needs a string key. The command checks `key`, `Key`, `name` and
`Name` in order, skipping missing, null and false candidates. It uses
`value` when present, then `Value`, then null. Repeated keys keep their
first position and last value. The array can span lines and contain up to
87,384 entries in 16 MiB. An empty array produces `{}`.

Compact output normalizes JSON strings and preserves number spelling.
Sorted output compares decoded keys in Unicode scalar order. The writer
uses 1,048,608 scratch words and 16 MiB plus one byte for output. Very
wide objects, large sorted values and escape expansion can exhaust those
buffers. See [the writer contract](tasks.md#compact-json-output).

## Streaming limits

For JSON Lines, the [program](../utilities/ljson.kn) reads at most 64 KiB at a time,
carries an unfinished line and accepts a final line without LF.
Each line can contain up to 16 MiB before LF. It validates the entire
stream, including fields it never prints and records after the first.
Blank lines, malformed records, oversized inputs and arithmetic overflow
fail the command. Discard any partial output after an error.

See the [task operations](tasks.md#json-field-selection) for the span
format. `make json-test ljson-test` checks the operations, the Lean model
and the command on x86-64 and on AArch64 under QEMU.
