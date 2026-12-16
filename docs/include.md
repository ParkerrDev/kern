# Sharing Metal source

Give the compiler a directory with `--include DIR`. In the program, put
`include "path.kn"` on its own line wherever the included text belongs.
For example, with these three files in the same directory:

```metal
# scale.kn
fn scale(x)=max(0,x)
```

```metal
# print.kn
proc show(x) {
  number(1,scale(x));
  byte(1,10);
  return 0;
}
```

```metal
# run.kn
include "scale.kn"
task {
  include "print.kn"
  proc main() { return show(42); }
}
```

```sh
metal build run.kn --include . --io -o run
./run
```

The task prints 42. The same option works on pure programs, checks,
symbols, assumptions and SMT output. A session request supplies the
option just like a standalone command.

## Lookup and checks

* One explicit directory serves every lookup, including nested ones.
  Omitting the option keeps ordinary single-file parsing. A separate
  specification or laws file always uses that ordinary reader.
* Only a full line starting with the word `include`, horizontal space
  and a double quote starts a directive. Indentation, trailing spaces
  and CRLF work. A comment, semicolon or other text after the path fails.
* Paths are relative to the directory. Use ASCII letters, digits,
  underscore, hyphen and dot, separated by single slashes. A component
  cannot start with a dot. Paths must end in `.kn` and fit 1024 bytes.
  Linux openat2 resolves paths beneath the directory without following
  symlinks. Missing files, special files or unavailable lookup support
  fail with E06. The directory and included code must be trusted.
* The compiler reads only nonempty regular files in this mode. At most
  32 active files, 1024 file reads and 8 MiB each of input and expanded
  source are allowed, counting the entry file. Each occurrence is read
  and expanded in order. Input cycles, including hard links, fail with
  E02. Capacity failures use E01. Output protection covers every source.
* Each file ends at a line boundary. Expansion adds a final LF if needed.
  The expanded program forms one unit. Ordinary declaration order, scope,
  duplicate checks, task permissions and proof obligations apply across
  boundaries. There are no implicit exports or duplicate suppression.
  Source maps and `symbols` rows refer to the entry name and expanded
  lines and offsets. Map digests, assumption snapshots and session proof
  keys use the expanded bytes. A change to a nested body or comment
  reaches the cache comparison even when it does not affect proof
  obligations.

## Diagnostics

An error names the file and line where its text was written. For an
included file the path joins the `--include` directory and the include
path, such as `lib/deep/two.kn`. Proof failures, unused names and errors
found while expanding (a bad directive, a missing file or a cycle)
follow the same rule. As in a single file, an error found at the end of
a declaration points at the next token, which can sit in the file after
an include. A separate laws or specification file keeps its own name and
lines.

Run `PYTHONPATH=. python3 -B tests/include.py` after building the compiler
and installing the local solver. The tests include a changed dependency
that fails verification and leaves the last good executable in place.
