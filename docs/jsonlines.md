# Query JSON Lines with ljson

Build once with `make ljson` on Linux x86-64. Supply paths and thresholds
on the command line. Each input line contains one JSON value.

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

A dot alone selects the root. Dots between names descend through objects.
Each path has at most 16 components, each from 1 to 255 UTF-8 bytes.
A leading dot is optional. A repeated member replaces the previous one
even when the replacement lacks a requested child. Arrays can be selected
whole. Array indexing and names containing dots or line feeds are outside
this syntax.

`pick` takes up to 15 output paths. Their final names must be unique and
contain no double quotes, backslashes or ASCII control characters.
Selected values keep their original JSON spelling, except strings in
`raw` mode. Those may contain newlines or NUL bytes after decoding.
Missing values print as `null`. A threshold ignores missing and null
values. Other comparisons and every summand require signed 64-bit integer
tokens. On empty input, `first` and `last` print `null`, counts and sums
print zero, and the other commands print nothing.

The [program](../utilities/ljson.kn) reads at most 64 KiB at a time,
carries an unfinished line and accepts a final line without LF.
Each line can contain up to 16 MiB before LF. It validates the entire
stream, including fields it never prints and records after the first.
Blank lines, malformed records, oversized inputs and arithmetic overflow
fail the command. Discard any partial output after an error.

See the [task operations](tasks.md#json-field-selection) for the span
format. `make json-test ljson-test` checks the operations, the Lean model
and the command on x86-64 and on AArch64 under QEMU.
