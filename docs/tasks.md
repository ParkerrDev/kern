# Kern tasks

Use a task for command-line programs that work with byte streams. A task ends a compilation unit. The compiler requires explicit I/O authority and rejects raw instructions, separate laws files, SMT export and strict releases for this form. It checks any pure helpers before publishing the task. The task body has structural and dynamic checks. Its control flow and effects still require independent verification.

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

## Checked functions inside a task program

```kern
fn spend(left,n) ens out==-1 || (out>=0 && out+n==left) =
  if n<0 || n>left { -1 } else { left-n }

never overspend(left,n) = spend(left,n)>=0 && n>left

task {
  buf data[8];
  proc main() {
    let n=read(0,data,0,len(data));
    let rest=spend(7,n);
    if rest<0 { fail("request too large"); }
    number(1,rest);
    byte(1,10);
    return 0;
  }
}
```

Save this as `budget.kn`. Use `make solver`, then `./kern build budget.kn --io -o build/budget`. Running `printf abc | build/budget` prints 4. Eight bytes in a single read exceed this budget. This example performs one read and makes no claim about the rest of the stream.

Place pure functions, mathematical definitions and laws before the task. Earlier functions cannot refer to the later task. Every callable helper must accept unrestricted i64 parameters and have an integer or Boolean result. The bridge rejects narrower input types, explicit preconditions, raw code, a second main and ghost values as runtime data. Use each helper in the task. Proof obligations from the pure prefix go through the same solver path as a standalone pure program. Disabling the solver rejects unresolved obligations. The stack budget covers the combined program. The compiler emits the checked function body once and calls it using the same stack ABI as a procedure.

The [transfer client](../utilities/lfetch.kn) uses this form twice. `charge` returns the remaining byte count or a negative sentinel before the sink call. `next_hop` returns the incremented redirect count or a negative sentinel before a redirect. Laws constrain those calculations. The caller still has to interpret the sentinel and apply the correct limits on every path.

## Rules

* Declare globals first. A `buf` stores bytes, a `words` array stores signed 64-bit words, and a global `var` is one signed word. Storage starts at zero. The runtime requests one private anonymous mapping capped at 512 MiB including alignment. The working set depends on touched pages. A successful reservation cannot guarantee future physical memory availability.
* Procedure calls target earlier declarations only. Parameters are immutable signed words. Each procedure ends with a signed integer return. The final procedure is `main()`. Its result must fit the process exit range 0 through 255. A procedure call used as a statement requires a zero result.
* Blocks introduce scope. Initialize each local `let` or mutable `var` at its declaration. A binding requires a use and cannot shadow another binding. Assignment preserves the type. Conditions require a Boolean. Both short-circuit operators evaluate left to right. A `while` loop may diverge.
* Checked signed addition, subtraction, negation and multiplication fail on overflow. Comparisons and byte reads return a Boolean and a zero-extended integer respectively. A byte store checks the range 0 through 255. An index is compared as unsigned against its static capacity before memory access. There is no syntax for converting integers to addresses.
* `argc()` includes the executable name. `arg(i,b)` copies that argument into the byte buffer and returns its length. `is(b,n,"literal")` compares exactly the first n bytes for equality with the literal. Strings have no escape syntax. `put(b,offset,"literal")` copies into the checked slice and returns its end offset. `len(b)` gives the number of elements.
* `open(b,n)` opens a path read-only. `read(fd,b,start,n)` returns the actual byte count, possibly short. `write(fd,b,start,n);` requires full progress. Use `close(fd);` for owned files. `number(fd,x);` and `byte(fd,x);` print decimal digits and a single byte. `say("text");` prints a line. `fail("text");` reports a diagnostic and exits 2.
* I/O checks include ranges, errors, interrupted reads and writes, short writes and broken output pipes. Unhandled failures stop with a stderr diagnostic and exit 2. Already written bytes may be visible. The [Linux adapters](../native/task/abi.md), memory mapping and compiler are trusted. The process has access to inherited descriptors and readable files. Descriptors are integers with no static ownership or lifetime proof. There is no concurrency, sandbox or confidentiality guarantee.

## lfetch

[HTTP transfers](network.md) use a separate network task with explicit authority, checked operation results and an assembly host.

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

[Native run 49007964201](https://github.com/ParkerrDev/kern/actions/runs/49007964201) checked the same 122 focused cases and 57 public search recipes on both targets. [Receipts](../evaluation/evidence/grep-49007964201) include program hashes and expected and observed stream digests. The run predates the repair to the independent hard-link fixture. Reproduce its exact harness at commit `fcd5520`. Neither these results nor the reference proofs award M1 credit.

## Directories and traversal

```sh
make utilities
build/lls -l -A examples
build/lfind -P utilities -name '*.kn' -type f -print0
make fs-test
make fs-catalog
```

[lls](../utilities/lls.kn) performs an unsigned byte mergesort. Its human format uses reversible lowercase hex escapes for backslashes and bytes outside printable ASCII. Long rows give the mode, link count, numeric user and group IDs, byte length and Unix timestamp. Symlink rows include the target. Use `--zero` for raw names. With recursion or multiple operands it emits paths instead of section headings. A long zero-terminated symlink row has an extra target field. The directory stack holds 2,048 frames. Live names share a 128 MiB arena and at most 4,194,304 sort entries. Explicit operand errors exit 2. Other partial results exit 1.

[lfind](../utilities/lfind.kn) compiles predicates into short-circuit instructions and visits path occurrences. The default root is the working directory. `-P` reports symlinks and `-L` follows them, checking identities on the current ancestor path. A cycle is an error and the edge is skipped. A dangling target under `-L` can still match a link test. Use `-print0` for arbitrary filename bytes. Depth is zero at the root. Supported patterns use byte classes, asterisk, question mark and backslash quoting. A traversal error exits 1 and bad syntax exits 2. Pending names share 64 MiB and glob patterns share 8 MiB. See `--help` for parser bounds.

Both programs strip trailing slashes before examining the final component. Linux resolves intermediate path components. In a changing namespace, the object looked up by a later call can differ from the one originally listed. These utilities provide no snapshot or confinement guarantee. Paths are limited to 4,095 bytes. Both programs bound their live descriptor count independently of depth. Stable-tree and concurrent-access proofs remain open.

## Handling failures

A `task(1)` uses exit 1 for unhandled runtime failures and interruption. An explicit `fail` still exits 2. `warn` writes one line to stderr. Signed `/` and `%` reject zero and the overflowing minimum integer divided by negative one. `bit(a,b)` is bitwise AND. The [filesystem operations](../native/task/fs.md) require a returning error branch. Only that branch can inspect the positive `errno()` value. For example, `try let fd=dir(path,n,0) else { warn("cannot open directory"); return 1; }` makes the descriptor visible on success. Use `try close(fd) else { return 1; }` to propagate a close error.

## Native development evidence

[Run 49010276730](https://github.com/ParkerrDev/kern/actions/runs/49010276730) exercised all four utilities on Linux x86-64 and ARM64 at revision `1df5bba`. [Per-target reports](../evaluation/evidence/native-cli-49010276730) contain program hashes, focused checks, dynamic library information and public search recipes. Each target ran 506 focused utility checks, three deadline scenarios and four TLS controls. The workflow used shared machines.

[Local x86-64 receipts](../evaluation/evidence/cli-public-v1) cover all 170 public CLI recipes. The network fixtures used disposable test certificates. These developer runs have no acceptance authority. They do not resolve the withheld tests, source proofs, M0 freeze or dedicated hardware gates.

## Opaque bearer input

A `task net` may declare one `secret access;` among its globals. This names a one-use input capability. It has no address, size, frame location, display conversion or readable task value. The compiler rejects indexing it, copying it, branching on it, using it as a scalar, assigning to it, passing it to a procedure or using an ordinary buffer operation. Editor output describes the declaration only.

The sole consuming form is `try bearer(access,request,pos) else { return errno(); }`. The second argument must be a byte buffer. The third counts the prepared bytes ending in CRLF and the literal field prefix `Authorization: Bearer ` with its final space. The host checks the buffer extent before inspection. It requires the initial verified TLS connection, no previous ordinary stream read or write and no previous release attempt. It returns a checked error on misuse, invalid input or a failed transfer. Operation 11 is private to this form. Ordinary `net` calls cannot select it. The [working example](../utilities/lfetch.kn) supplies the approved origin and builds the request. See [bearer input](network.md#bearer-input) for behavior.

The protected value begins at the host read. Use an exclusive input stream with no aliases, an approved destination and trusted roots. Arbitrary network programs still have general file access before designation and control over their request bytes. The host does not parse a complete alternative HTTP client. It cannot prevent a peer reflecting a credential, or protect data intentionally passed to another program. The [x86-64](../native/net/host-x86_64.s) and [AArch64](../native/net/host-aarch64.s) adapters overwrite their 1,032-byte token scratch space before returning from a read attempt, including error paths. This makes no promise about signals, forced termination, registers, TLS copies, kernel buffers, swap, dumps or timing.
