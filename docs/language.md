# Writing Kern

## Commands

For programs with command-line arguments, files and byte streams, see [Kern tasks](tasks.md). The following rules describe pure programs.

```text
kern check FILE [--laws FILE] [--strict] [--no-solver] [--raw|--parallel]
kern build FILE [--laws FILE] [--strict] [--no-solver] [--raw|--parallel] [-o PATH]
kern smt FILE [--laws FILE] [--strict] [--raw|--parallel]
kern audit EXECUTABLE
```

`check` accepts a library or a file of mathematical declarations. `build` also requires an entry point. The default destination is `a.out`. An existing executable stays in place if verification fails. `smt` prints the generated SMT-LIB for inspection without running the solver or certifying the program. The output includes symbolic obligations and law queries. Locally discharged arithmetic bounds need no queries.

`--no-solver` refuses a build with outstanding obligations. `--laws` appends a separately maintained file of laws and impossibility claims. At least one claim must reference a program function. Keep this file under separate review when delegating implementation changes. A weak law can still permit a wrong program.

Use `--target x86_64` (the default) or `--target aarch64` with the [cross-compiler](../native/aarch64/README.md). It emits code directly for either Linux target.

## Values and expressions

Declare a function before its callers. Parameters and results default to signed 64-bit integers. A function returns its last expression. There are no implicit Boolean conversions, missing branches or discarded expression statements.

```kern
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
| `x:int`, `x:nat` | Mathematical integer or nonnegative integer in proofs and definitions |
| `[3,5,7]` | Local move-only array of 1 to 256 integers |

Use `i64` or `bool` for explicit runtime return types. The operators from weakest to strongest are `||`, `&&`, equality `== !=`, comparisons `< <= > >=`, addition and subtraction, multiplication and division `* / %`, then unary `!` and `-`. Binary operators associate left. Boolean operators short-circuit. Signed division truncates toward zero. The remainder has the dividend's sign. A zero divisor or unrepresentable runtime quotient fails verification even for remainder. Arithmetic in a specification uses mathematical integers. Decimal literals must fit i64.

An executable accepts one signed decimal per parameter of `main`, from zero to 32 parameters. Each must be an unrestricted i64. The result must also be i64. An invalid argument list, invalid digit or range error exits with status 64. Success writes a decimal and newline to standard output.

## Proofs

```kern
def square(x:int) = x*x
law difference(a:int,b:int) = square(a)-square(b) == (a-b)*(a+b)
never negative(x:int) = square(x) < 0
```

A `def` is a mathematical abbreviation. It has no runtime entry point. `law` asks for universal truth and `never` asks for impossibility. A parameter without a type still ranges over i64, even in a law. Write `:int` for unbounded reasoning. A law cannot serve as an unchecked assumption.

```kern
fn increment(x) req x < 9223372036854775807 ens out == x+1 = {
  prove x+1 > x;
  x+1
}
```

`req` constrains callers. The solver checks satisfiability of explicit requirements in the current logical model. `ens` refers to the result via `out`. In each branch, the verifier knows which condition was taken. A requirement on `main` is forbidden because command-line input is untrusted.

## Iteration

```kern
fn sum(n:u8) ens 2*out == n*(n+1) =
  fold i in n, s=0 inv 2*s == i*(i+1) { s+i+1 }
```

A fold occupies the whole function body. The count is evaluated once and must be nonnegative. The index runs from zero to the count exclusive. The body returns the next accumulator. Kern checks the initial state, one arbitrary iteration including overflow, and the exit postcondition. At calls the verifier uses the proven postcondition for the fold result. Give it enough information to support later obligations. There is no unbounded loop or recursion.

## Arrays

```kern
fn main(n) = {
  let a = [1,4,9,16];
  let b = a;
  if n >= 0 && n < len(b) { b[n] } else { 0 }
}
```

`len(b)` and `b[n]` are shared reads. Moving the whole array invalidates the old binding. Array moves in conditional or repeated contexts are rejected conservatively. Arrays cannot cross a function boundary. Safe code has no pointer conversions or writable references.

## Parallel predicates

```sh
./kern build examples/parallel.kn --parallel -o build/parallel
build/parallel 0 99
build/parallel 0 100
```

The [example](../examples/parallel.kn) prints 1 then 0. `both(left,right)` evaluates two Boolean predicates eagerly. It returns their conjunction after both complete. Each may read a private snapshot of initialized bindings. Neither receives the other predicate's truth as a premise. For example, `both(x!=0,10/x>0)` fails to check because the division still runs for zero.

Use `--parallel` for exactly one unconditional split in the pure entry function. A child evaluates the left operand and its parent evaluates the right. Both can call earlier pure functions. The compiler rejects nested splits, moves inside either operand, conditional or repeated splits, raw instructions, I/O tasks and splits inside proofs. The subset has no shared mutable references, worker pool, atomic operations or general thread API. A split in a function precondition or postcondition is illegal.

The [x86-64 emitter](../src/parallel.s) and [AArch64 templates](../native/aarch64/templates.s) request a child with [Linux clone](https://man7.org/linux/man-pages/man2/clone.2.html) using only SIGCHLD and a null child stack. The kernel gives the child its own copy-on-write address space. This can consume substantial kernel and memory resources. The child returns one bit through exit 48 or 49. The parent checks [wait4](https://man7.org/linux/man-pages/man2/wait.2.html) against the exact PID and full status word. A failed split, interrupted or unsuccessful join, signal death or unexpected status exits 74 without printing a value. Assume normal child reaping, sufficient resources, private mappings, OS isolation and an uncompromised process. External termination of the parent can leave the bounded child to the OS reaper. There is no timing or side-channel guarantee.

## Native instructions

```kern
raw fn twice(x) = asm(x) "add rax, rax"
raw fn main(x) = bytes(twice(x)) "48 ff c0"
```

Build this example with `./kern build examples/raw.kn --raw -o build/raw`. Input and result use RAX. Preserve RBP, RSP, the stack, memory and control flow if the remaining generated code is to work. No checker enforces that promise. Raw functions return i64 and cannot appear in proofs or safe calls. Every caller must also be raw.

`asm` accepts one exact target-specific spelling from the instruction table in [native.s](../src/native.s). `bytes` accepts arbitrary pairs of hexadecimal digits separated by optional spaces. There is no assembler subprocess, relocation processing or CPU feature check. Running such a program grants the inserted instructions the process's full authority.

## Strict external laws

```sh
./kern check examples/sensors.kn --strict --laws examples/sensors.laws.kn
```

`--strict` requires an entry point and a separate laws file. It rejects `--raw`. Each external law must pass for the program, then admit a counterexample when the direct calls to `main` in its final proposition use an arbitrary total i64-valued function. Repeated inputs still give the same result. Requirements and helper definitions retain their original meanings. The second check rejects tautologies such as `main(x)==main(x)`, conditions that cannot constrain the output, and propositions that reference `main` only through a helper. The diagnostic is E52. Keep standalone mathematical lemmas in the program file. The release signing target uses strict mode.

This sensitivity test only asks whether the proposition rules out some behavior. For example, a single check of `main(0)` still permits arbitrary behavior at other inputs. Review specifications for coverage. The checker transforms direct calls in the generated proposition, so this is not whole-program mutation analysis.

## Resilient expressions

`min(a,b)` and `max(a,b)` evaluate two integers left to right exactly once and use signed conditional moves. Known ranges propagate through both operations. An earlier user declaration of the same name takes precedence.

Use `keep name = expression;` for a triplicated integer or Boolean local, and `watch condition;` for an assertion that must both pass verification and execute at runtime. The [fault model](resilience.md) covers their costs, exit codes and limitations. `kern audit` checks a compiled executable's integrity without running it.

## Diagnostics and offsets

Use `./kern --json check file.kn` for newline-delimited JSON on standard error. Put the flag before the command to include invocation errors. A failed check returns a nonzero status and an error object with `code`, `path`, `line`, `message` and an optional solver `model` (null when absent). The path maps bytes to code points 0 through 255. In Python, use `path.encode("latin1")` to recover the original Linux path, even for invalid UTF-8. A successful check emits an info object. A successful build is silent unless raw instructions trigger W01. SMT output stays on standard output.

```sh
make build/kern-locate
./kern --json build bench/clamp.kn --no-solver --map -o build/clamp
build/kern-locate bench/clamp.kn build/clamp.kmap build/clamp 0xb0
```

The [locator](../native/locate) resolves a decimal or hexadecimal file offset. Subtract the image load bias from a program counter for a direct Kern ELF. For a network module use an offset from the embedded KTM1 image and pass the original module file. Rows correspond to function declarations for pure code, and procedure declarations and statement starts for tasks. They include inlined helper and literal bytes within those spans. They carry no variable locations or exact subexpression positions. The startup code and trailer have no source line.

The sidecar binds the program source and artifact with CRC-32C. Use signed manifests for provenance and for dependencies such as a separate laws file. Publication uses separate renames, with the map first. A failed or interrupted build can leave an unusable map. Require build success and a matching map before debugging.

### Definitions and types

```sh
./kern symbols examples/clamp.kn --laws examples/laws.kn
./kern-cross symbols utilities/lfetch.kn --target aarch64 --io --net
```

The compiler checks the complete unit before writing newline-delimited JSON definitions to stdout. It reports diagnostics on stderr in the same format as `--json check`. Discard the result on any nonzero exit, including a stream error. Each invocation starts fresh. Use the same source, compiler, target, law files and authority flags as the build.

* `path`, `byte` and `line` identify the first byte of the declared name. Bytes count from zero, lines from one. Paths use the diagnostic byte encoding.
* `name`, `owner` and `kind` identify declarations. Top-level owners are null. Nested blocks can reuse a name in separate scopes. Key rows by path and byte position. The compiler emits rows as scopes close.
* `type` records a result, parameter, binding or element type. `count` gives arity for callable declarations and length for arrays, word stores and byte buffers. Other declarations have count zero. An array holds i64 elements.
* `offset` gives an executable entry relative to the image. `frame` is a signed byte displacement from the frame base after the prologue. Both can be null. Proof-only bindings have no runtime location. Moved array metadata gives no single readable scalar slot. For `keep`, the offset points at the lowest-addressed replica. Read all three words to inspect a vote.

This is a declaration index. It does not resolve arbitrary references or provide variable lifetime ranges. A stack slot is meaningful only inside its declaration's live range after initialization. Indexing reserves up to 131,072 records and extra identifier storage. Exhausting those limits fails the query.

### Debugging a task

Run `make debugger-test` with GDB supporting both architectures and a recent `qemu-aarch64-static` supporting Unix sockets. The [session](../tests/debugger.py) builds [debug.kn](../examples/debug.kn), binds the symbols and map to their image, stops on line 4, reads the argument 21 and local 42, locates the call on line 7, then checks exit 42. The second session uses emulation. To repeat on an AArch64 Linux machine, copy the exported directory and the matching checkout and run `python3 -B tests/debugger.py aarch64 build/debug/aarch64 --run` there. Only debug a trusted executable. The colocated hashes detect accidental changes.

For a direct task ELF, GDB's `starti` gives the loaded entry PC. Subtract the ELF entry offset to get the image base. Use a hardware breakpoint at the base plus a mapped offset, or wait for the first task storage `mmap` before inserting software breakpoints. A software trap installed earlier changes bytes checked by the startup CRC. The frame base is `$rbp` on x86-64 or `$x29` on AArch64. Its first two words are the caller frame and saved return address. Map the last byte before that address to the call site. Stop at the entry task. These conventions do not describe foreign frames, raw instructions or general DWARF unwinding.
