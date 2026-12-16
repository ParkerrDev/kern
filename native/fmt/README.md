# Metal Lang source formatter

Build and test the standalone Linux x86-64 executable from the repository root.

```sh
mkdir -p build
as --64 native/fmt/fmt.s -o build/fmt.o
ld -z noexecstack build/fmt.o -o build/metallangfmt
build/metallangfmt examples/clamp.kn
build/metallangfmt --check examples/clamp.kn
```

The first invocation prints the formatted file. The second emits no output and returns 0 for byte-identical input or 1 if formatting would change it. Both forms leave the source untouched. Redirect to a different file if you want to save the result. Invocation, I/O, delimiter, lexical and capacity errors return 2 with a diagnostic. A failed output stream may have received a prefix.

The formatter follows [Metal Lang token boundaries](../../src/lex.s). It keeps string contents unchanged, recognizes both comment styles, trims comment tails, uses LF and two-space indentation, and breaks at braces, semicolons and declarations. Long expressions can wrap between tokens. It checks nesting and string termination. Use the compiler separately to validate syntax, types and contracts.

Inside `icon`, `solid` and `path` declarations, the formatter keeps each whitespace-separated word intact. A single packed run can exceed 1024 bytes. Use `make geometry-test` to check that formatting preserves the compiled data.

Input and formatted output each have the compiler's 8 MiB source limit. A name or number may contain at most 1024 bytes. String contents have the same limit. The program uses direct Linux syscalls and buffers the complete result before printing.

With both Metal Lang compilers and Z3 available, run `python3 tests/format.py`. The controls compare token streams and format twice, check error handling and compare compiler artifacts before and after formatting. Network tasks compare the native module supplied to the dynamic host. Pure proof-only examples compare solver scripts.
