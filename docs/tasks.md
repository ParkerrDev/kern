# Kern tasks

Use a task for command-line programs that work with byte streams. A task is a whole compilation unit. The compiler requires explicit I/O authority and rejects raw instructions, proof files, SMT export and strict releases for this form. Its checks are structural and dynamic. They do not establish source-level functional correctness.

```kern
task {
  buf data[65536];
  proc main() {
    var n=read(0,data,0,len(data));
    while n>0 {
      write(1,data,0,n);
      n=read(0,data,0,len(data));
    }
    return 0;
  }
}
```

Save this as `copy.kn`. Run `./kern build copy.kn --io -o build/copy` and pipe input into the resulting executable. For ARM Linux use `./kern-cross` and add `--target aarch64`. Use `check` in place of `build` without an output path to check the source.

## Rules

* Declare globals first. A `buf` stores bytes, a `words` array stores signed 64-bit words, and a global `var` is one signed word. Storage starts at zero. The runtime requests one private anonymous mapping capped at 512 MiB including alignment. The working set depends on touched pages. A successful reservation cannot guarantee future physical memory availability.
* Procedure calls target earlier declarations only. Parameters are immutable signed words. Each procedure ends with a signed integer return. The final procedure is `main()`. Its result must fit the process exit range 0 through 255. A procedure call used as a statement requires a zero result.
* Blocks introduce scope. Initialize each local `let` or mutable `var` at its declaration. A binding requires a use and cannot shadow another binding. Assignment preserves the type. Conditions require a Boolean. Both short-circuit operators evaluate left to right. A `while` loop may diverge.
* Checked signed addition, subtraction, negation and multiplication fail on overflow. Comparisons and byte reads return a Boolean and a zero-extended integer respectively. A byte store checks the range 0 through 255. An index is compared as unsigned against its static capacity before memory access. There is no syntax for converting integers to addresses.
* `argc()` includes the executable name. `arg(i,b)` copies that argument into the byte buffer and returns its length. `is(b,n,"literal")` compares exactly the first n bytes for equality with the literal. Strings have no escape syntax. `len(b)` gives the number of elements.
* `open(b,n)` opens a path read-only. `read(fd,b,start,n)` returns the actual byte count, possibly short. `write(fd,b,start,n);` requires full progress. Use `close(fd);` for owned files. `number(fd,x);` and `byte(fd,x);` print decimal digits and a single byte. `say("text");` prints a line. `fail("text");` reports a diagnostic and exits 2.
* I/O checks include ranges, errors, interrupted reads and writes, short writes and broken output pipes. Unhandled failures stop with a stderr diagnostic and exit 2. Already written bytes may be visible. The [Linux adapters](../native/task/abi.md), memory mapping and compiler are trusted. The process has access to inherited descriptors and readable files. Descriptors are integers with no static ownership or lifetime proof. There is no concurrency, sandbox or confidentiality guarantee.

## lgrep

```sh
make lgrep
printf 'one\ntwo\nONE' | build/lgrep -in one
build/lgrep -F -e 'return' -e 'while' -c utilities/lgrep.kn
make grep-test
make grep-catalog
```

[The utility](../utilities/lgrep.kn) reads 64 KiB chunks, accumulates at most 16 MiB per record and holds at most 4,096 patterns with at most 16 MiB of pattern payload. LF delimiters are outside the budgets. A nonempty last record counts without LF. A selected record always gets a final LF. Pattern files use the same rule. A command-line pattern has LF separators and can itself be empty. Empty patterns match every record.

Matching uses the Knuth-Morris-Pratt recurrence with lazily extended failure links per pattern. Its per-record work scales with pattern count and record length. The case table changes only ASCII uppercase bytes. Embedded NUL and non-UTF-8 input remain data. A pattern is a fixed string. Regex flags are errors.

Use repeated `-e` or `-f` for an OR set. Use `-i` for folding and `-v` to invert. Quiet mode `-q` stops after the first selected record. List mode `-l` stops per operand. These take precedence over `-c`, which counts selected records. Otherwise `-n` prints one-based line numbers. Multiple files enable prefixes unless the last of `-H` and `-h` overrides the choice. A single dash denotes stdin, displayed as `(standard input)`. Use `--` to end options. The tool exits 0 for a selection, 1 for none and 2 on an encountered error. Early success makes no statement about unread data. A 64-bit signed counter overflow is a checked failure.

[Public executable checks](../tests/lgrep.py) and the [Lean reference model](../proofs/Search.md) are separate. The reference scanner and the shipped failure-link implementation still require a refinement proof. The input, decimal display, descriptor and partial-output paths also remain outside the model.
