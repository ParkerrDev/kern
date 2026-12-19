# Metal tasks

Use a task for command-line programs that work with byte streams. A task ends a compilation unit. The compiler requires explicit I/O authority and rejects raw instructions, separate laws files, SMT export and strict releases for this form. It checks any pure helpers before publishing the task. The task body has structural and dynamic checks. Its control flow and effects still require independent verification.

```metal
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

Save this as `copy.kn`. Run `./metal build copy.kn --io -o build/copy` and pipe input into the resulting executable. For ARM Linux use `./metal-cross` and add `--target aarch64`. Use `check` in place of `build` without an output path to check the source.

## Checked functions inside a task program

```metal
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

Save this as `budget.kn`. Use `make solver`, then `./metal build budget.kn --io -o build/budget`. Running `printf abc | build/budget` prints 4. Eight bytes in a single read exceed this budget. This example performs one read and makes no claim about the rest of the stream.

Place pure functions, mathematical definitions and laws before the task. Earlier functions cannot refer to the later task. Callable helpers can take unrestricted i64 or enum parameters and return an integer, Boolean or enum. The compiler checks each argument against the declared parameter type. A helper with a narrower integer input or an explicit precondition stays private to the pure code. Call it from a checked function that proves its arguments meet the requirement. A task cannot call it directly. The bridge rejects raw code, a second main and ghost values as runtime data. Each helper must be used by the task, directly or through other helpers. A call in a law alone does not count. Proof obligations from the pure prefix go through the same solver path as a standalone pure program. Disabling the solver rejects unresolved obligations. The stack budget covers the combined program. The compiler emits the checked function body once and calls it using the same stack ABI as a procedure.

The same rules apply to [native stream tasks](../native/stream). Their pure functions also exclude `keep` and `watch`. WebAssembly streams do not accept pure function imports. The [Todo app](../rune/todo/app) uses a pure model to validate edits before its task updates the rows.

For input larger than one buffer, use [native chunks](../native/stream#chunked-input) or [Wasm chunks](web.md#choose-the-chunk-entry). The same task can supply `proc chunk()` for checked reads or `proc chunk(n)` for a filled `buf input`. Both hosts call `main` once at EOF. The native host defers the whole response until success. Wasm pipes can publish each successful step.

Both native stream modes accept `utf8`, `sum64` and `wrap_sum64`. Native chunks also accept `number(1,x)` and `byte(1,x)`. Each call must fit the remaining output buffer in full. See [text and numbers](../native/stream#text-and-numbers) for a CRLF split across reads and a UTF-8 validator.

The [transfer client](../utilities/lfetch.kn) uses this form twice. `charge` returns the remaining byte count or a negative sentinel before the sink call. `next_hop` returns the incremented redirect count or a negative sentinel before a redirect. Laws constrain those calculations. The caller still has to interpret the sentinel and apply the correct limits on every path.

### Read immutable data

```metal
list prices{8 12 14}
task {
  proc main() {
    var i=0;
    while i<len(prices) {
      number(1,prices[i]);
      byte(1,10);
      i=i+1;
    }
    return 0;
  }
}
```

The task prints one price per line. Both `prices[i]` and `prices(i)` evaluate the signed index once. A negative index or one at or beyond the length stops the task with status 2. This includes every index into an empty query result. Earlier output may already have reached the caller. In a [pure function](language.md#native-lists), the compiler also requires a proof that the index is in range.

Task names take precedence. A task can read the same immutable list as a pure helper without copying its data. It cannot assign to a list, borrow it as a buffer or pass it directly to `write`. The same rules cover integer columns from tables, queries, icons, meshes and paths. Use `len` on the collection or a column, or call a generated count such as `prices_count()`. The [outline renderer](../rune/paint/outline.kn) walks triangle indices and looks up their vertex coordinates.

## Compound assignment

Use `+=`, `-=`, `*=`, `/=` or `%=` to update a mutable number.
This task adds signed decimal arguments and prints the sum. With no
arguments it prints zero.

```metal
task {
  buf data[256];
  proc main() {
    var total = 0;
    var i = 1;
    while i < argc() {
      total += arg.i64(data, i);
      i += 1;
    }
    say(total);
    return 0;
  }
}
```

The compiler reads the destination once, evaluates the entire right side
once and stores the result. For example, starting from 4, `x *= 2 + 3;`
gives 20. It means `x = x * (2 + 3);`. In `x += step();`, the addition
uses the value of `x` from before the call, even if `step` writes to `x`.

The [expression checker](../src/task_expr.s) uses the ordinary arithmetic
rules. Integer overflow and division by zero still fail. Both sides must
have the same numeric type. Floating remainder is undefined. The operator
and equals sign must touch.

The target can be a local or global `var` or an exclusive borrow of a
global scalar. Use explicit assignments for indexed storage and record
fields. A compound assignment cannot initialize a `let`, change a parameter
or discharge a [required update](#required-updates). The
[Lean model](../proofs/TaskAssignment.lean) proves that a read followed by
a write cannot pass the immutable binding rules, even with intervening
control flow. It assumes correct name resolution. The
[native tests](../tests/assignment.py) compare executable bytes with the
expanded form. The [Wasm tests](../tests/wasm_stream.mjs) check results
and failures in the stream runtime.

## Required updates

Use `let value into target = expression;` when forgetting to write a result back would be a bug. In this [runnable example](../examples/writeback.kn), the first debit succeeds. The second would overdraw the balance, so it returns without changing it.

```metal
task {
  var remaining;

  proc debit(n) {
    let left into remaining = remaining - n;
    if left < 0 {
      return 1 without left;
    }
    remaining = left;
    return 0;
  }

  proc main() {
    remaining = 10;
    number(1, debit(4));
    number(1, debit(8));
    number(1, remaining);
    return 0;
  }
}
```

Run `./metal build examples/writeback.kn --io -o build/debit` and then `build/debit`. It prints `016` for success, refusal and six remaining units.

* Choose a mutable local or global scalar of the same type. Its reservation starts before the initializer and lasts through the end of the block. Reading the old value is allowed. A caller cannot lend the target for writing or call a procedure that may write it, even indirectly.
* Write exactly `target = value;` once in the declaring block. A guarded store, duplicate, recomputation or store in a nested loop fails. In a loop the obligation starts afresh on each iteration.
* An earlier return must list every outstanding value after `without`, newest first. For example, `return 1 without second, first;` abandons two updates on that exit alone. A returning `try` handler follows the same rule. The declaring block still needs its store. Code after a completed store cannot abandon that value.
* `into` and `without` are contextual. Ordinary bindings keep their existing behavior. There is no new runtime storage, rollback or check that the chosen return code means failure.

| Diagnostic | Cause |
| --- | --- |
| E65 | The destination is immutable, borrowed, already reserved or unsuitable. |
| E66 | A write uses the wrong value or block, or repeats a completed write. |
| E67 | The block ends without the required write. |
| E68 | An early return fails to account for pending values. |
| E98 | A call may modify reserved storage. |

In [lfetch](../utilities/lfetch.kn), `charge` checks the arithmetic and `let residual into remaining` requires the caller to install the result. Deleting `remaining=residual;` now fails even if the caller checks the sign of `residual`. The separate [consumer check](../evaluation/builds/README.md#changing-a-contract) tests the sign guard, byte range and progress. See the [proof scope](verification.md#required-updates) for the distinction.

## Record buffers

```metal
layout Reading { channel: u16, delta: i32, sequence: u64 }
task {
  buf log: Reading[2];
  proc main() {
    borrow var rows = log {
      rows[1].channel = 513;
      rows[1].delta = -7;
      rows[1].sequence = 42u;
    }
    write(1, log, Reading.size, Reading.size);
    return 0;
  }
}
```

This writes the second 16-byte record. The first four bytes are `01 02 00 00`. The next four are `f9 ff ff ff`. The final eight encode 42. See the [layout rules](language.md#integer-record-layouts) and the [sample reader](../examples/records.kn) for nested fields.

* `len(log)` counts **records**. An index must be a signed integer in `[0,len(log))`. Select an integer field, for example `samples[i].stamp.tick`. Whole records cannot become values, addresses or untyped buffers.
* Fields `i8`, `i16`, `i32` and `i64` read as signed `i64`. Fields `u8`, `u16` and `u32` read as nonnegative `i64`. Only `u64` reads and writes use the unsigned word type. Stores require the matching expression type and stop the task if a value falls outside the field range. The index and then the right side evaluate before the store checks. A failed store leaves all record bytes unchanged, but earlier effects can be visible.
* `read` and `write` use **byte** offsets and counts. The compiler supplies the exact byte capacity, here `len(log)*Reading.size`. Reading into a buffer needs write permission. Writing it to a descriptor needs read permission. [Borrowing](#borrowing-task-storage) covers the complete allocation, including its padding. Other byte operations such as `load64` and `copybytes` require untyped byte buffers.
* `copyrows(dst,offset,src,start,n);` counts **records**. Both buffers must use the same named layout. They can have different capacities. The destination must be writable and the source readable. The compiler checks each signed integer against the buffer capacity before multiplying by the record size. Both spans must fit before the first copy store. An empty span may start at the end. Overlap behaves as if the source were saved first, including nested fields and padding.
* All bytes start at zero. Short reads change only the transferred bytes. Check the accumulated length before interpreting input. Writing an entire record includes padding, which may contain previously received bytes. For output that must have zero padding, populate a fresh buffer field by field. Validate any application constraints separately.

## Unsigned words

Tasks support both signed `i64` and unsigned `u64`. Add a lowercase `u` to a decimal literal to select the unsigned range, 0 through 18446744073709551615. An out-of-range literal fails at compile time. Local declarations infer their type. Parameters, procedure results, global variables and word arrays default to `i64`. Declare an unsigned array with `words name:u64[count];`.

```metal
task {
  buf packet[9];
  words values:u64[2];
  var total:u64;
  proc sum(a:u64,b:u64):u64 { return wrap_add(a,b); }
  proc main() {
    values[0]=18446744073709551615u;
    store64(packet,1,values[0]);
    total=sum(load64(packet,1),2u);
    number(1,total);
    byte(1,10);
    return 0;
  }
}
```

The program prints `1`. Replacing `wrap_add(a,b)` with `a+b` stops the program before it prints anything. Only the explicitly named wrapping operations discard overflow.

* Both operands of an arithmetic operation or comparison must have the same type. Conversion between signed and unsigned integers is explicit. `u64(x)` rejects negative integers. `i64(x)` rejects unsigned values above 9223372036854775807. Converting to the same integer type preserves the value.
* Unsigned `+`, `-` and `*` check the mathematical result. Unsigned `/` rounds down and `%` returns the remainder. Both reject zero divisors. For integers, unary minus requires a signed value. `wrap_add`, `wrap_sub` and `wrap_mul` accept two unsigned words and reduce the result modulo 2^64.
* `bit(x,y)` computes AND for two words of either matching integer type. `bor(x,y)`, `bxor(x,y)` and `bnot(x)` operate on unsigned words. The result keeps the operand type. For unsigned inputs, `shr` and `ushr` both fill with zeros. `shl` checks that no one bit is lost. Shift counts are signed integers from 0 through 63.
* `load32(b,i)` reads four little-endian bytes from an untyped `buf` and returns an `i64` from 0 through 4,294,967,295. `store32(b,i,value);` writes exactly four bytes. The value must be an `i64` in that range. Both accept unaligned byte offsets and check the entire field. A negative offset, short range or out-of-range value stops the task.
* `load64(b,i)` reads eight little-endian bytes at byte offset `i` and returns a `u64`. `store64(b,i,value);` writes a `u64` the same way. The buffer must be an untyped `buf`. Unaligned offsets are valid. The complete interval must fit before any byte is accessed. A short buffer rejects every offset.
* `number(fd,x);` writes either integer type in decimal. Descriptors, indices, buffer counts and exit status remain signed. Failed arithmetic, casts and range checks use the ordinary task failure path. A task with the default status exits 2.

The [numerical workload](../evaluation/numeric/numeric.kn) exercises the complete range. See also [the modular sum](../evaluation/micro/kernels.kn) and [word-parallel edit distance](../evaluation/distance/blocks.kn). Unsigned operations are available in tasks. The pure language and proof solver do not yet expose this sort.

## Floating point

Tasks have two floating-point types, `f32` (binary32) and `f64` (binary64). This program prints `1036831949`, the decimal representation of the binary32 encoding nearest to one tenth.

```metal
task {
  buf out[32];
  proc tenth(x:f32):f32 { return x/f32(10); }
  proc main() {
    let x=tenth(f32(1));
    let end=putnum(out,0,to_bits(x));
    out[end]=10;
    write(1,out,0,end+1);
    return 0;
  }
}
```

* Use `f32(x)` or `f64(x)` to convert either integer type or another float. Each conversion and each of `+`, `-`, `*`, `/` and `sqrt(x)` rounds independently to nearest, with ties to even. Binary operands must have the same type. There is no fast-math mode, contraction or reassociation. Division by zero follows floating-point rules. A nonzero finite numerator yields a signed infinity and zero over zero yields NaN. Overflow rounds to infinity and underflow is gradual.
* Unary minus reverses the sign, including the sign of zero. Positive and negative zero compare equal. With a NaN operand only `!=` returns true. `isfinite(x)` excludes infinities and NaNs. `isnan(x)` recognizes NaNs. The runtime selects masked exceptions and nearest rounding at entry, enables subnormals and restores the previous control register on normal return. Exception flags are outside the task interface.
* `from_bits32(u)` and `from_bits64(u)` take a `u64` encoding. The 32-bit form checks that the upper bits are zero. All inputs and results canonicalize NaNs, including after negation. `to_bits(x)` returns a `u64` with zero extension for binary32. The two NaN encodings are `0x7fc00000` and `0x7ff8000000000000` in hexadecimal.
* `i64(x)` requires an exactly representable integer. Fractional, infinite, NaN and out-of-range inputs stop the task. Both signs of zero convert to 0. Floating remainder and conversion from floats to `u64` fail at compile time. Floating-point proofs are unavailable. To write a binary64 as text, include [`text/float_storage.kn` and `text/float.kn`](text.md#binary64-as-text), which give its shortest round-trip decimal.
* Write a task constant as `0.125f32` or `-0.007f64`. Both sides of the point need digits. The suffix selects the precision. The unsigned integer formed by removing the point and the power of ten for the fractional digits must each fit within 2^24 for f32 or 2^53 for f64, inclusive. For example, `1.6777216f32` fits and `1.6777217f32` fails with E13. Remove redundant trailing zeros before applying this rule. The compiler divides two exact integers once at the requested precision, then emits the rounded bits directly. Unary minus preserves negative zero. Use `from_bits32` or `from_bits64` for other encodings.

Convert to the intended width directly. For `let u=9223372586610589697u;`, `to_bits(f32(u))` gives 1593835521. In `to_bits(f32(f64(u)))`, the first conversion rounds down to a binary32 midpoint. The second rounds to the even neighbor and gives 1593835520. The [rounding model](../proofs/TaskScalars.lean) checks why the two expressions can differ.

See the [public numerical cases](../evaluation/numeric/README.md#0009-to-0014-floating-point), [native tests](../tests/floating.py) and [scope of the Lean model](verification.md).

## Procedure exits

Every path through a procedure must return a value of the declared type or stop the process with `fail`. The same rule applies to the error block of a `try`. In this example both paths return. A third return after the `if` would be unreachable.

```metal
task {
  proc main() {
    if argc()>1 { return 7; } else { return 3; }
  }
}
```

Metal reports E77 at the first unreachable statement, even inside a borrow. It reports E72 when a procedure can reach its closing brace and E78 when an error handler can fall through. A successful `try` still continues. A `while` can run zero times and an `if` without an `else` can skip its body. Metal checks the structure of the code without evaluating conditions or following calls into other procedures.

A [pending update](#required-updates) still needs a reachable write in the same block. An early return must account for pending values with `without`. In a native command-line task, `fail` ends the process with status 2. It cannot substitute for a missing write. Stream modules reject `fail` and use return values to report errors to the host. See the [control flow model and tests](verification.md#procedure-exits).

## Short procedures

A `short` block holds small numeric procedures in a dense form, one per line. Use it where a procedure is a few statements of arithmetic and the names would carry no meaning. This task prints how many zeros end the factorial of its argument.

```metal
task {
  buf data[32];
  short {
    zeros(a) b=a c=0 while b>0 {b/=5 c+=b} c
  }

  proc main() {
    let n = arg(1, data);
    say(zeros(parse64(data, 0, n)));
    return 0;
  }
}
```

The line means exactly this procedure, and the two forms produce the same executable bytes:

```metal
proc zeros(a) {
  var b = a;
  var c = 0;
  while b > 0 {
    b /= 5;
    c += b;
  }
  return c;
}
```

* The block opens with a line that holds only `short {` and closes with a line that holds only `}`. Each line between them is one procedure, a comment or blank. A procedure never continues on the next line.
* A procedure starts with its name and its parameters in parentheses. Parameters are the letters `a`, `b`, `c` in order. `count()` takes none.
* Locals are the single letters after the parameters. An assignment to the lowest free letter creates that local. Assigning to any other free letter is an error, so a mistyped letter cannot create a variable. A local created inside a body ends with that body and its letter is free again.
* Statements follow each other with a space and no semicolon. A statement is an assignment, a [compound assignment](#compound-assignment), `x++` or `x--`, a store such as `t[i]=x`, a call, `if`, `while` or `return`.
* The body of an `if`, `else` or `while` is one statement, or several in braces: `if d*d<=a b=d else c=d`. An `else` belongs to the nearest `if`.
* The last expression is the result: `zeros` ends with `c` for `return c;`. Use `return` to leave early. A bare expression anywhere else is an error.
* An expression continues while a binary operator follows a value, across spaces. So `c=b -1` is `c=b-1`. Write a final negative result as `return -1` or `0-x`. Keep a space before a parenthesis that starts a new statement: `c=b (a+c)/2` binds `c` and then returns the quotient.
* Everything else is the long form's: checked arithmetic, bounds, types, earlier procedures only, immutable parameters, and a use for every binding. Globals keep their names, so a short procedure reads `data[b]` and stores `t[b]=c` as usual.

`metal expand FILE` prints the source with each short procedure rewritten as an ordinary `proc` on the same line, so every line number stays the same. The compiler checks that text. A diagnostic names the line the author wrote, but `symbols` reports byte offsets in the expanded text. The seven errors of the short form itself are E02 with their own messages, such as `short procedure must bind the lowest free register`.

`metalfmt` keeps one procedure per line and decides every space: one between statements, after a keyword and around a braced body, and none inside an expression. The dense spelling is the canonical one because text tokenizers charge for layout: on the 96 kernels of the Language Index the short form averages 44 tokens per kernel with the `o200k_base` tokenizer and 52 with `p50k_base`, against 105 and 120 for the same kernels as formatted `proc` declarations.

The [rewriter](../src/short.s) runs before lexing and adds no code generation. The [tests](../tests/short.py) compare 3,200 random procedures with their expected expansion byte for byte, run examples on x86-64 and AArch64 with and without `--opt`, check that both forms give identical executables, check each diagnostic and its line, damage 1,500 sources to check that the rewriter always stops with a diagnostic, and check that formatted text keeps its meaning.

## Rules

* Declare globals first. A `buf` stores bytes or declared records, a `words` array stores numeric values in eight-byte slots and a global `var` stores one numeric value. A [bounded map](#bounded-maps) stores unsigned key and value pairs. Use `words samples:f32[8];` or `var sum:f64;` to specify a floating type. Storage starts at zero. The runtime requests one private anonymous mapping capped at 512 MiB including alignment. The working set depends on touched pages. A successful reservation cannot guarantee future physical memory availability.
* Procedure calls target earlier declarations only. Parameters are immutable. The final procedure is `main()`. Its signed result must fit the process exit range 0 through 255. A procedure call used as a statement requires an i64 result of zero.
* Declare [fieldless enums](language.md#enums-and-exhaustive-matches) before the task. A local `let` or `var` can hold an enum. A `match` expression evaluates its subject once and runs only the selected arm, including any calls that perform I/O. Use an explicit match to convert a result to an integer for output. Task procedure parameters and return values must be numeric.
* Blocks introduce scope. Initialize each local `var` at its declaration. A deferred `let` needs exactly one assignment on each path to a read. A binding requires a use and cannot shadow another binding. Assignment preserves the type. Conditions require a Boolean. Both short-circuit operators evaluate left to right. A `while` loop may diverge.
* Checked signed addition, subtraction, negation and multiplication fail on overflow. Comparisons and byte reads return a Boolean and a zero-extended integer respectively. A byte store checks the range 0 through 255. An index is compared as unsigned against its static capacity before memory access. There is no syntax for converting integers to addresses.
* `shl(x,n)` multiplies by 2 to the power n. The result must fit its input type. `shr(x,n)` divides by the same power, rounding toward negative infinity. For example, `shr(-7,1)` returns -4. `ushr(x,n)` shifts the 64-bit representation right with zero fill, so `ushr(-1,1)` returns 9223372036854775807. All three leave the word unchanged at count zero. Counts outside 0 through 63 and overflowing left shifts stop the task. These are task operations. Pure functions and laws do not accept them as primitives. See the [proof and instruction checks](verification.md).
* `argc()` includes the executable name. `arg(i,b)` copies that argument into the byte buffer and returns its length. For a recoverable error, use [`try let n=arg(i,b) else { return errno(); }`](#argument-scanning). `is(b,n,"literal")` compares exactly the first n bytes for equality with the literal. Strings have no escape syntax. `put(b,offset,"literal")` copies into the checked slice and returns its end offset. `len(b)` gives the number of elements.
* `putnum(b,offset,x)` writes the decimal digits of an `i64` or `u64` into the buffer, including a minus sign for negative values. It returns the end offset and adds no newline. It checks the whole destination range before writing. The [buffered distance program](../evaluation/distance/buffered.kn) uses this to send many lines per write.
* `findbyte(b,start,n,value)` returns the first matching absolute offset in the slice of `n` bytes. `rfindbyte(b,start,n,value)` returns the last. Both return `start+n` on a miss. `countbyte(b,start,n,value)` returns the number of matches. The value must be in 0 through 255, even for an empty search.
* `findbyte(b,start,n,value,skip)` ignores the first `skip` matches. For example, `findbyte(b,0,n,9,2)` locates the third tab or returns `n`. Zero gives the ordinary first match. A negative skip stops the task, even on an empty slice. The [field utility](fields.md) uses this form to select columns at run time.
* `wordspans(b,start,n,out,limit)` on native and Wasm targets locates up to `limit` nonempty words in the given byte slice. Only space and tab separate words. The result is the number found. Each pair `out[2*i]`, `out[2*i+1]` gives the absolute start and exclusive end of a word. The remaining elements stay unchanged. The task checks the whole input slice and requires a writable signed word array with room for two elements per requested word. A negative or excessive limit fails even on empty input. A valid zero limit writes nothing. The slice is independent of adjacent bytes. LF is data unless the caller splits records first, as in [lfields](fields.md).
* `findrun(b,start,n,mask,width)` returns the first absolute offset of `width` consecutive bytes selected by the mask, or `start+n` on a miss. The first 32 bytes of `mask` form a bitmap. Bit `c%8` of byte `c/8` accepts the byte `c`. The two buffers can overlap. Width zero returns `start` after validation. Invalid slices, short masks and negative widths stop the task.
* `dropbefore(b,start,n,x,y)` removes each `x` immediately followed by `y` in the original slice. It packs the remaining bytes at `start`, clears the vacated suffix to zero and returns the number kept. It needs exclusive write access. Both keys must be in 0 through 255, even for an empty slice. The last byte of a nonempty slice always survives. With equal keys, a run of three matching bytes becomes one. See the [streaming line ending converter](../examples/normalize.kn).
* `sadbytes(a,i,b,j,n)` sums the absolute differences between corresponding unsigned bytes in two slices of length `n`. Shared reads and overlap are allowed. Both starts and the length must be nonnegative and fit the declared capacities, even for empty slices. The result fits a signed integer. For example, `sadbytes(data,0,data,1,n-1)` measures the total change between adjacent samples when `n` is positive.
* `utf8(b,start,n)` returns the absolute offset just past the longest well-formed UTF-8 prefix of the slice, or `start+n` when the whole slice is valid. See [Text](text.md).
* `findpair(b,start,n,gap,left,right,mask)` on native targets finds the first absolute position `i` where both `i` and `i+gap` lie in the slice, `bit(b[i],mask)==bit(left,mask)` and `bit(b[i+gap],mask)==bit(right,mask)`. The result on a miss is `start+n`. The distance must be nonnegative. Zero tests both conditions on one byte. A distance at least `n` always misses. The byte values and mask must be in 0 to 255, even on an empty slice. The operation checks the whole range before reading. Use 255 for exact equality. A mask of 223 ignores the ASCII case bit but also merges some punctuation, so verify candidates before accepting them as text.
* `findbytes(b,start,n,p,offset,width)` returns the first absolute offset where all `width` bytes of the pattern slice fit and match. A miss returns `start+n`. An empty pattern returns `start`. Both ranges are checked even when the pattern is empty or longer than the input. Repeated nearly matching candidates can take work proportional to `n * width`.
* `copybytes(dst,offset,src,start,n);` validates both ranges before writing. Overlapping ranges behave as if the source bytes were saved first. All these operations require declared byte buffers. Offsets and lengths must be nonnegative. An empty range may start at the capacity. A range violation stops the task.
* `open(b,n)` opens a path read-only. `read(fd,b,start,n)` returns the actual byte count, possibly short. `write(fd,b,start,n);` requires full progress. Use `close(fd);` for owned files. `number(fd,x);` and `byte(fd,x);` print decimal digits and a single byte. `say(x);` writes a line to stdout. `warn(x);` writes a line to stderr. `fail(x);` does the same and exits 2. Each accepts a string literal or a signed or unsigned integer expression. For an integer, `say(x);` evaluates `x` once and writes decimal digits followed by a newline, just like `number(1,x); byte(1,10);`. The two writes can fail separately.
* I/O checks include ranges, errors, interrupted reads and writes, short writes and broken output pipes. Unhandled failures stop with a stderr diagnostic and exit 2. Already written bytes may be visible. The [Linux adapters](../native/task/abi.md), memory mapping and compiler are trusted. The process has access to inherited descriptors and readable files. Descriptors are integers with no static ownership or lifetime proof. Worker processes have separate writable memory. I/O remains unsandboxed and has no confidentiality guarantee.

## Byte search

This task finds the first run of five ASCII digits. The two assignments set the ten bits for bytes 48 through 57. The match starts at offset 3.

```
task {
  buf text[32];
  buf digits[32];
  proc main(){
    digits[6]=255;
    digits[7]=3;
    let n=put(text,0,"id 12345");
    number(1,findrun(text,0,n,digits,5));
    return 0;
  }
}
```

The [checked run search](../proofs/ByteRun.lean) uses overlapping windows on AVX2 for widths through 16, and on AArch64 and SIMD WebAssembly through 8. Adjacent windows overlap by `width-1` bytes. The remaining bytes, larger widths and targets without vector support use a scalar scan. [Packet tests](../tests/find_skip.mjs) compare every path to a separate byte loop.

`findbyte(data, start, n, key)` returns an absolute index. A search of an empty slice succeeds with `start`. On a miss the result is the end of the slice, which may be outside the buffer's valid indices. Check the result before reading from that position. Invalid slices and keys outside 0 through 255 stop the task.

The forward scan starts with one 16-byte block when it fits. It skips a group only if all bytes differ. The x86-64 [runtime](../native/task/abi.md#forward-byte-search) tests the next three 16-byte blocks in order when the slice has at least 64 bytes. With at least 256 bytes and no match in that prefix, it chooses between SSE2 and AVX2.

The compiler reserves one private byte after the task globals for that choice. On x86-64, `findbyte` and `cmpbytes` share this byte. A task using either operation reserves it once. If the globals occupy the full 512 MiB, it repeats the feature check. A final vector group may overlap bytes already checked. All reads remain inside the requested slice. The result and error rules are identical on both architectures and in both profiles.

### Comparing with a prefix

Use `.prefix` when the second slice starts at byte zero of the same
buffer. For example, `cmpbytes.prefix(b, 3, 2)` returns zero if bytes
3 and 4 match bytes 0 and 1. The first slice is the left operand, so
the result is positive when its first unequal byte is larger.

| Short form | Equivalent call |
| --- | --- |
| `cmpbytes.prefix(b,i,n)` | `cmpbytes(b,i,b,0,n)` |
| `sadbytes.prefix(b,i,n)` | `sadbytes(b,i,b,0,n)` |
| `findbytes.prefix(b,i,n,w)` | `findbytes(b,i,n,b,0,w)` |

Each explicit expression runs once in source order. Both slices must
fit the buffer, even when the search length is zero. They can overlap
and both use shared read access. The normal borrow, effect and integer
checks still apply. The name `prefix` remains available for bindings.
The [period and border examples](../evaluation/slices/prefix.md) use
the search to skip impossible matches, then compare the full overlap.

## Stable record sorting

`radix64(dst, at, work, start, count, width);` sorts `count` consecutive eight-byte records from `work` into `dst`. The first `width` bytes of each record form an unsigned little-endian key. Keys increase from smallest to largest. Ties keep their input order. The remaining bytes move with the key.

The [priority example](../examples/radix.kn) uses a two-byte priority. Events A, B and C have priorities 2, 1 and 2. The result is `[BAC]` because A arrived before C.

```metal
try radix64(ordered_events, 0, events, 0, 3, 2) else {
  return errno();
}
```

* Give the operation two distinct writable byte buffers. It may reorder the records in the selected work range while sorting. Copy them first if you need the original order. No bytes outside either selected range change.
* Supply byte offsets for `at` and `start`. They can be unaligned. The offsets and record count must be nonnegative and both ranges must fit. A zero count allows an offset at the end of a buffer. The key width must always be 1 through 8. All four scalar arguments are `i64`.
* Invalid ranges or width leave both buffers unchanged. A plain call stops the task. The `try` form enters the error branch with `errno()` equal to 22. The operation returns no value.
* A shared borrow cannot supply either buffer. Even disjoint offsets in a single buffer are rejected. The compiler tracks both writes through procedure calls.

The [native routine](../native/task/abi.md#stable-record-sorting) uses at most 1 KiB of histogram storage and allocates no heap memory. See the [proof and test coverage](verification.md#stable-record-sorting).

## Decimal fields

`arg.i64(data, i)` copies argument `i` into a writable byte buffer and parses the entire argument as a signed decimal integer. It means `parse64(data, 0, arg(i, data))`. The buffer comes first, as in `parse64`. The compiler evaluates the index once. The [argument model](../proofs/ArgScan.lean) shows why bytes left over from a longer argument stay outside the parsed field. A missing or oversized argument stops the task before parsing. A malformed or out-of-range number stops it after the copy. For recoverable errors, use `try` on each operation separately as shown below.

`parse64(data, start, n)` reads one signed decimal integer from exactly `n` bytes, starting at byte offset `start`. The input may be an untyped byte buffer or a shared borrow. The offset and count are `i64` expressions evaluated once, in order. The operation leaves the bytes unchanged.

A field contains an optional ASCII minus sign followed by 1 through 19 ASCII digits. Leading zeros count toward the limit. Both `0` and `-0` give zero. The entire field must match. Whitespace, plus signs, underscores, trailing newlines and embedded zero bytes are invalid. Use `findbyte` to locate a delimiter and exclude it from the slice.

```metal
task {
  buf text[20];
  proc main() {
    try let n = arg(1, text) else { return errno(); }
    try let value = parse64(text, 0, n) else { return errno(); }
    number(1, value);
    byte(1, 10);
    return 0;
  }
}
```

| Input | Result |
| --- | --- |
| `-9223372036854775808` | The minimum signed integer |
| `-75` | A valid negative value |
| `9223372036854775808` | Overflow, error 75 |
| `999999999999999999x` | Invalid syntax, error 22 |
| Empty field or 20 digits | Invalid syntax, error 22 |

Syntax is checked before the signed range. Without a handler the task stops on malformed text or overflow. A negative or out-of-bounds slice always stops the task, even with a handler. An empty slice at the end of a buffer is in bounds and reports invalid syntax.

### Decimal streams

`parse64s(dst, at, src, start, n, sep)` parses a sequence of signed fields from `n` bytes at `start`. Each field ends with the byte `sep`, including the last field. For example, with `sep = 10`, the five bytes `7\n-4\n` produce two little-endian words. At offset 3 the operation returns 19. The empty stream returns the starting offset.

```metal
try let end = parse64s(values, 0, data, 0, used, 10) else {
  return errno();
}
try let total = sum64(values, 0, end) else {
  return errno();
}
number(1, total);
```

Use separate byte buffers. The destination needs write access and the source permits shared reads. The compiler rejects using the same storage twice, even through a borrow. Offsets, length and separator are signed integers evaluated once in argument order. The result is the byte offset immediately after the last word. Unaligned writes are allowed. Only that output range changes on success.

An invalid source range or destination offset stops the task even with a handler. For valid ranges, the following errors leave the entire destination unchanged. Without a handler any error stops the task.

| Check in order | Error |
| --- | --- |
| Separator outside 0 through 255, a minus sign, or an ASCII digit | 22 |
| Nonempty input missing its final separator | 22 |
| First invalid field, using the syntax and range rules of `parse64` | 22 for syntax, 75 for overflow |
| Fewer than eight bytes of space per accepted field | 28 |

The [complete example](../examples/sumtext.kn) reads at most 65,536 bytes. The shortest legal line needs two bytes, so four times the input size always holds the resulting words.

```sh
./metal build examples/sumtext.kn --io -o build/sumtext
printf '50\n-8\n' | build/sumtext
```

### Integer bitcasts

Use `bitcast_u64(i)` to preserve the 64 bits of an `i64` as an unsigned word, and `bitcast_i64(u)` for the inverse. Each accepts only the opposite integer type. Both preserve the exact two's-complement representation. For example, `bitcast_u64(-1)` gives 18446744073709551615. For a numeric conversion use `u64(i)` or `i64(u)`. Those operations still reject values outside the destination range.

The [argument packer](../examples/pack64.kn) checks up to 8,192 fields before writing any output. It encodes each signed value as a little-endian word for the [checked sum](../examples/sum64.kn). This pipeline prints `42`.

```sh
./metal build examples/pack64.kn --io -o build/pack64
./metal build examples/sum64.kn --io -o build/sum64
build/pack64 -8 12 38 | build/sum64
```

## Bounded maps

Use `map32` when both keys and values fit in an unsigned 32-bit word. A map starts empty. Its declared capacity must be a positive power of two. The [word counter](../examples/count32.kn) uses a map and a separate array to print keys in first-seen order.

```metal
task {
  map32 visits[256];
  proc main() {
    let key = 4294967295;
    let old = get32(visits, key, 0);
    try put32(visits, key, old + 1) else { return errno(); }
    number(1, get32(visits, key));
    byte(1, 10);
    return 0;
  }
}
```

Keys and stored values are `i64` expressions in the range 0 through 4,294,967,295. Zero is valid in either position. The compiler keeps the rows private. The map reserves 16 bytes plus eight bytes per declared slot within the task's 512 MiB storage limit.

| Operation | Result |
| --- | --- |
| `len(visits)` | Declared capacity. This stays fixed across resets. |
| `count32(visits)` | Number of distinct keys currently stored. |
| `put32(visits, key, value);` | Insert or replace. Replacing a value works even when full. |
| `put32s(visits, data, start, count, stride);` | Insert records from a byte buffer in order. Later values replace earlier ones. |
| `get32(visits, key)` | Return the stored value as an `i64`. A missing key is an error. |
| `get32(visits, key, fallback)` | Return the value on a hit and the fallback on a miss. |
| `get32s(visits, out, at, data, start, rows, stride, width)` | Append packed lookup results and return the next byte offset. |
| `reset32(visits, slots);` | Clear all entries and set the active capacity to a positive power of two at most `len(visits)`. |

The header holds four 32-bit fields. They track the active capacity, the position of key zero, the number of entries and whether any key was displaced. Until the first displacement, a nonzero key can be found or ruled out at its starting slot. Once a key moves, queries use bounded linear probing until reset. The tag distinguishes a stored zero key and value from an empty slot.

The active capacity starts at the declared limit. Each probe examines at most that many slots, starting at the low bits of the key and wrapping around. Colliding keys can make individual operations linear in the active capacity. There is no individual deletion. A reset clears the old active range, so growing a smaller map cannot uncover stale entries.

Use `try let value = get32(visits, key) else { return errno(); }` to catch a miss (2) or an invalid key (34). The fallback form evaluates the key and fallback once, left to right, even on a hit. It accepts any `i64` fallback, including -2 and -34. An invalid key still stops the task. The fallback form cannot take a handler.

A failed single insertion leaves the map unchanged. Use `try put32` to catch an invalid key or value (34) or a new key in a full table (28). An invalid capacity leaves the map unchanged and `try reset32` reports 22. An unhandled error produces a diagnostic on standard error and exits with status 2 by default.

The [join example](../examples/join32.kn) reads a count, key/value pairs and query keys. For consecutive pairs after a four-byte header, use `put32s(index, data, 4, rows, 8);`. For records with eight extra bytes after each pair, use stride 16. Every pair begins with a four-byte key followed by a four-byte value, both unsigned and little-endian.

The three `i64` arguments run once from left to right. The start offset must be in `0..len(data)` inclusive, count must be nonnegative and stride at least eight. For a nonempty batch the last full pair must fit. The limit is buffer capacity. Check the actual number of input bytes separately when using `read`. An empty batch does nothing.

Use `try put32s(index, data, 4, rows, 8) else { return errno(); }` to distinguish two failures. Invalid ranges (22) leave the whole map unchanged. A new key in a full map (28) stops the batch before that record and keeps the successful prefix, including any replacements. The batch requires exclusive access to the map and read access to the source.

For a batch of queries, each row starts at `start + i * stride` and contains `width` consecutive unsigned little-endian four-byte keys. A stream of individual keys uses stride 4 and width 1. Two keys after a four-byte header in each 12-byte record use start 4, stride 12 and width 2.

```metal
try let end = get32s(index, out, 0, data, 4, rows, 12, 2) else { return errno(); }
write(1, out, 0, end);
```

The result for each key takes five bytes in row order. A hit writes 1 and the four-byte little-endian value, even if the value is zero. A miss writes five zeros. The result is `at + rows * width * 5`. The map and input require read access. The output requires write access to a distinct allocation. Scalar arguments are `i64` and run once from left to right.

Both offsets may reach their respective capacities for an empty batch. Rows must be nonnegative, width must be positive and stride must hold at least one complete row. All keys and all output bytes must fit. A range error (22) leaves the output unchanged. Check the actual input length separately when processing a partial read.

A [shared borrow](#borrowing-task-storage) permits length, count and lookup. Use an exclusive `borrow var` to insert or reset through an alias. These rules also cover calls that access the original map.

```sh
./metal build examples/count32.kn --io -o build/count32
printf '\000\000\000\000\377\377\377\377\000\000\000\000' | build/count32
```

This prints `0 2` and `4294967295 1` on separate lines. The program accepts up to 16,384 little-endian words with at most 256 distinct values. A partial final word is an error.

## Checked slice operations

Use these operations on untyped byte buffers, including read-only borrows. Each offset and length is an `i64` byte count. Operands evaluate once, from left to right. A range must start at or before the buffer's capacity and fit in the remaining space. Empty slices may start at capacity. A range error stops the task before the helper reads either operand.

| Expression | Result | Rule |
| --- | --- | --- |
| `cmpbytes(a,i,b,j,n)` | `i64` | Compare the two `n`-byte slices in unsigned byte order. Return -1, 0 or 1. The first differing byte decides. The slices may overlap. |
| `crcbytes(b,i,n,prior)` | `i64` | Compute the [IEEE CRC-32](../native/task/codecs.md#crcbytesinput-start-n-prior) of `n` bytes. Use 0 for the first slice and the previous result for each following slice. Available on x86-64, AArch64 and WebAssembly. |
| `sum64(b,i,n)` | `i64` | Read signed little-endian words, starting from a zero total. Stop at the first signed overflow. |
| `wrap_sum64(b,i,n)` | `u64` | Add unsigned little-endian words modulo 2^64. |

For example, comparing the byte sequences `[127, 255]` and `[128, 0]` returns -1 because 127 is smaller than 128. Later bytes cannot change the result. Equal inputs return zero, even for empty slices. The [implementation](../native/task/abi.md#byte-comparison) stops at an unequal group, so elapsed time can depend on the common prefix length.

For both sums, `n` must be a multiple of eight. The starting offset may be unaligned. Both return zero for an empty slice. Only the signed sum accepts a handler. `errno()` is 75 on overflow. Malformed ranges and partial words still stop the task.

```metal
task {
  buf data[17];
  proc main() {
    store64(data, 1, 9223372036854775807u);
    store64(data, 9, 1u);
    try let value = sum64(data, 1, 16) else {
      number(1, errno());
      return 3;
    }
    number(1, value);
    return 0;
  }
}
```

This prints 75 and exits with status 3. The same bytes passed to `wrap_sum64(data, 1, 16)` yield 9223372036854775808. A valid sum of -75 succeeds. The [native helpers](../native/task/abi.md#checked-slice-return-values) keep status separate from all 64 value bits.

The [binary sum utility](../examples/sum64.kn) reads up to 8,192 words from standard input. Omit `wrap` for checked signed addition. These two commands print -1 and 18446744073709551615 respectively.

```sh
./metal build examples/sum64.kn --io --no-solver --opt -o build/sum64
printf '\377\377\377\377\377\377\377\377' | build/sum64
printf '\377\377\377\377\377\377\377\377' | build/sum64 wrap
```

The [CPU comparison](../evaluation/micro/candidate.md) uses all three operations. The compiler reserves their names inside tasks. Record fields after a dot may still use these names. These byte operations inspect ordinary input data and can stop early. Their timing depends on that data.

## Borrowing task storage

Use `borrow name = source { ... }` to share a buffer, words array, map or global variable for reading. Add `var` to obtain exclusive access. The alias lasts to the end of its block. All writes affect the original storage immediately.

```metal
task {
  buf line[64];

  proc main() {
    borrow var text = line {
      let n = arg(1, text);
      borrow view = text {
        write(1, view, 0, n);
      }
      text[0] = 10;
    }
    byte(1, line[0]);
    return 0;
  }
}
```

This prints the first argument and a newline. Move the assignment to `text[0]` inside the inner block and the compiler reports `E96`. Write through `view` there and it reports `E97`. Use `line` during the outer borrow and even `len(line)` is rejected. Once the outer block ends, `line` is available again.

| Active borrow | Through the alias | Through its source |
| --- | --- | --- |
| Shared | Read, share again | Read, share again |
| Exclusive | Read, write, share or lend exclusively | No access until the block ends |

A nested borrow applies the same rule to its immediate source. Multiple shared readers can coexist. Exclusive reborrowing requires a writable name with no outstanding loans. A borrower cannot lend more access than it has. The rule covers the entire storage declaration, even when different indices are used. Distinct declarations are independent.

Procedures and worker callbacks can access globals by name. The [checker](../src/task_borrow.s) records reads and writes, including acquisitions, across all branches and through earlier calls. During a shared borrow it rejects a call that may write the same storage. During an exclusive borrow it rejects a call that may read or write it. Diagnostic `E98` names the immediate callee and the conflicting global. Even a branch that would be skipped at runtime counts. A worker's private memory copy follows this conservative rule too.

The compiler checks each built-in operand. For example, `write` reads the supplied buffer and `read` fills it. `copybytes` and `copyrows` need write permission on its destination and read permission on its source. The normal overlap and bounds rules still apply. File metadata and directory entries need writable destinations, as do network receive and TLS inspection. Aliases preserve element type and capacity.

Only task storage can be borrowed. A local scalar, parameter or procedure gives `E95`. Opaque secrets retain their separate `E82` rule. There is no reference value to return, store or pass as a procedure argument. Reading a borrowed scalar copies its value. A borrowed array must be indexed or used with a built-in that accepts the storage. Each alias must be used and cannot shadow a live name. `borrow` remains available as an ordinary identifier outside the declaration syntax.

The compiler emits no instructions to acquire or release a borrow. Block boundaries can still affect optimization. See the [model and its limits](verification.md), [public alias cases](../evaluation/conformance/README.md#borrowing) and [ASCII lowercase example](../examples/borrows.kn).

```sh
./metal build examples/borrows.kn --io -o build/lower
build/lower "Metal 123"
make borrow-test
```

## Worker groups

A task can run a bounded group of Linux processes. Build the [example](../examples/workers.kn) with explicit authority for both I/O and workers.

```sh
./metal build examples/workers.kn --io --workers -o build/workers
build/workers
make worker-test
```

```metal
task {
  buf row[2];
  proc job(i,n) {
    row[0]=65+i;
    row[1]=10;
    write(1,row,0,2);
    if n<4 { return 1; }
    return 0;
  }
  proc main() {
    let status=workers(4,job);
    if status<0 { return 2; }
    return status;
  }
}
```

With four workers the program writes A, B, C and D on separate lines in any order. A smaller group prints a prefix of those letters in any order and returns 1. If no worker starts, this example exits 2.

Only task `main` can call `workers(limit,job)`, `ordered(limit,job)`, [`pool(limit,job)` or `pipepool(limit,job)`](#sharing-work) or [`sumjobs(limit,job)`](#checked-worker-sums). The limit is an i64 expression. Values outside 1 through 16 trap. The callback must be an earlier task procedure with two i64 parameters and an i64 result. The compiler rejects missing, repeated or unused worker authority and excludes network tasks, raw code and the pure `--parallel` split. A callback cannot launch a nested group.

The parent starts up to the requested number of processes and releases them with their actual width. Each receives a distinct zero-based index below that width. Divide the work by this value so partial startup still covers every input. For example, split a small array of length `m` at `m*i/n` and `m*(i+1)/n` using an exclusive upper bound and checked products.

The four status-returning groups, `workers`, `ordered`, `pool` and `pipepool`, use these results.

| Result | Meaning |
| --- | --- |
| `-1` | No worker started. A serial fallback can safely perform the work. |
| `0` | All workers returned zero. |
| `1` | At least one worker returned one and every other worker returned zero or one. |
| Task failure | Invalid bound, failed relay or join, killed child, trapped child or another callback result. Effects may already be visible. |

Each child starts with its own copy of the task state and descriptor table. Changes to buffers and variables stay local. Inherited file descriptions can still share offsets. Do not assume independent reads from the same stream. The parent waits for each child by PID before returning.

With `workers`, children send stdout through a common pipe. A single successful write of at most 4,096 bytes is contiguous in that pipe. Larger writes or multiple writes per record can interleave. There is no ordering guarantee between workers or between stdout and stderr. With `ordered`, each child has its own stdout pipe. Replacing `workers(4,job)` with `ordered(4,job)` above prints A through D in order when all four start. The parent drains each stream and checks its child in increasing index order. It forwards bytes as they arrive for that index. Pipe capacity bounds how far later children can write ahead. After a failed join or invalid callback result, the parent drains later streams without forwarding them. This lets a later child finish even when its output exceeds pipe capacity. If the output sink itself fails, the parent closes the readers. Output already forwarded stays visible. Standard error remains unordered.

Any group can wait indefinitely for a blocked child. Keep jobs independent. For example, an earlier job waiting for a later one to finish writing can deadlock when that job fills its pipe. The [worker tests](../tests/workers.py) cover these boundaries, including a simulated partial launch and a terminated child.

## Collect worker output

Use `ordered(limit,job,dst)` to collect binary results in a writable byte
buffer. The parent concatenates each child's standard output in index order.
A successful call returns the byte count. The unused suffix is unchanged.
An exact fit succeeds, even if later jobs write nothing. If no job starts,
the result is `-1` and the buffer is unchanged. The parent never forwards
captured bytes to its own standard output.

```metal
task {
  buf result[8];
  proc pair(i,n) { byte(1,65+i); byte(1,48+n); return 0; }
  proc main() {
    let used=ordered(4,pair,result);
    if used<0 { return 1; }
    write(1,result,0,used);
    return 0;
  }
}
```

Four jobs produce `A4B4C4D4`. Fewer jobs receive the actual width.
Every callback must return zero in this form. A nonzero status, short
join, I/O failure or capacity overrun traps before the caller can read
a partial result. Standard error and effects on inherited files remain
visible. Use explicit lengths for variable-size records. There are no
implicit separators. The [Lean model](../proofs/Capture.lean) checks
the order and capacity rules over sequences of reads. It assumes the
runtime supplies the correct bytes and join results.

## Checked worker sums

Use `sumjobs(limit,job)` when each job returns a nonnegative i64 count. This example computes the sum of the integers from 1 through 100. It works even when only one worker starts.

```metal
task {
  proc subtotal(i,n) {
    var k=i+1;
    var result=0;
    while k<=100 { result=result+k; k=k+n; }
    return result;
  }
  proc main() {
    var total=sumjobs(2,subtotal);
    if total<0 { total=subtotal(0,1); }
    number(1,total);
    byte(1,10);
    return 0;
  }
}
```

As with `workers`, compile with `--io --workers`. The result is `-1` only when no job started. A negative callback result, a sum above 9,223,372,036,854,775,807, a failed join or unread packets trap the task. Output from a callback can already be visible. Print the final result in the parent after the sum succeeds.

The [disk walker](https://github.com/ParkerrDev/metal-lang/blob/master/evaluation/cli/usage.kn) assigns disjoint directory ranges according to the actual group width. Workers offer additional directories and drain the queue before returning their private totals. The parent adds the unsplit prefix once. The [arithmetic proof](../proofs/JobSum.lean) covers slot separation, overflow and order. The [runtime tests](../tests/pool.py) exercise both native instruction sets.

### Count an identity once across workers

Inside a callback or its helpers, `claimpair(a,b)` returns 1 for the
first publication of that ordered pair of signed words and 0 on a
repeat. All 128 bits participate in equality. A new `sumjobs`, `pool`
or `pipepool` group starts empty. Workers may disagree about which
one arrives first, so give equal keys the same contribution. For example,
the following task prints 1000 even though every worker encounters
the same keys.

```metal
task {
  proc job(i,n) {
    var j=0;
    var count=0;
    while j<1000 {
      count=count+claimpair(i/n,j);
      j=j+1;
    }
    return count;
  }
  proc main() { number(1,sumjobs(2,job)); return 0; }
}
```

The operation requires `--io --workers`, an earlier helper and at least
one group with pool storage. Calling it without an active pool traps.
Each group reserves an extra 5 MiB of shared address space. There are
262,144 publication reservations. Concurrent attempts to publish the
same new key can consume multiple reservations. Exhaustion fails the
group. See the [storage layout](../native/task/abi.md#shared-pair-claims)
and [executable checks](../tests/pool.py).

## Sharing work

Use `pool(limit,job)` when workers can hand off small, independent jobs. It starts a group with the same limits, callback, status and unordered output as `workers`. Each call gets 16 empty slots. Each slot holds one packet of up to 8,192 bytes. Build with `--io --workers`. Both `pool` and `pipepool` require `offer` and `poll`. A task that calls only `sumjobs` can omit both. Either packet operation requires its counterpart and a pool or sum group (E93).

For producers such as [lfind](../utilities/lfind.kn), `pipepool(limit,job)` lets the children write directly to a blocking, write-only Linux stdout pipe. Files, terminals, nonblocking pipes and failed descriptor checks use the ordinary parent relay. A worker can see a broken pipe directly. Propagate write errors and keep the pipe flags unchanged. Job status, queue checks and launch failure handling stay the same.

For ordinary `write`, keep each complete record within one 4,096-byte write. For larger batches, use `writebatch(src,n)` for **all** worker stdout output. This writes the first `n` bytes of a readable byte buffer to stdout. It accepts zero, rejects counts outside the buffer, and supports `try writebatch(src,n) else { ... }` like `write`. In a worker the runtime serializes each call, including partial writes and the final short batch, with the other workers in that group. In the parent it writes directly. The task must use `--io --workers` and only `pipepool` groups (E93).

Keep the runtime's internal descriptors open. Mixing ordinary writes, other processes writing to the same destination, or changing descriptors can still interleave output. A failed write or a worker crash may leave a partial final batch. See the [descriptor and lock rules](../native/task/abi.md#direct-pipe-output).

* `offer(src,n)` copies the first `n` bytes of an ordinary byte buffer into a slot. The length must be an i64 between 1 and both `len(src)` and 8,192 inclusive. An invalid length traps. The result is 1 after publishing a copy and 0 if the attempt found no available slot. A read borrow suffices. You can reuse the source immediately.
* `poll(dst)` claims a published packet, copies it to the start of `dst`, releases the slot and returns the number of bytes copied. Bytes beyond that prefix are unchanged. Use a writable byte buffer of at least 8,192 bytes (E75), or a mutable borrow of one. A return of 0 means this attempt claimed nothing. Another worker may still be producing work.
* Neither operation waits for a peer. There is no guarantee of fairness or delivery order. A worker can claim its own packet. Outside a pool, valid calls return 0. This lets the same callback handle a serial fallback.

For example, the [record writer](../examples/pool.kn) handles each record locally if the pool cannot take it. After producing its share, every worker drains available packets.

```metal
if offer(record,67)==0 { emit(); }
```

```metal
var n=poll(record);
while n>0 {
  if n!=67 { return 1; }
  emit();
  n=poll(record);
}
```

If the group cannot start, `pool` returns `-1`. After the children exit, an unread packet or an interrupted copy fails the task, even when all callbacks returned zero. Process failure can leave visible effects. Receiving a packet says nothing about whether its contents were processed successfully. The parent never replays callbacks.

The [slot model](../proofs/Pool.lean) proves that, for modeled executions starting and ending empty, accepted and received packets agree with multiplicity. The copy model also proves that a round trip replaces exactly the requested prefix and preserves the rest of the destination. The [runtime checks](../tests/pool.py) exercise every valid length in the [assembly protocol](../native/task/abi.md#worker-packets) on both targets. Refinement from the machine code to that model remains open.

## Child processes

A task can start programs and talk to them through pipes. Build with `--io --spawn`. The flag is required for `spawn`, `reap` and `kill`, and an unused or repeated flag fails with E09, as does combining it with `--net`. `waitfds`, `monotonic` and `getenv` need only `--io`. All six require `try` and an [error handler](#procedure-exits). `kill` takes no binding.

```metal
task {
  buf spec[64];
  buf data[4096];
  words ids[4];
  proc main() {
    var n = put(spec, 0, "/bin/echo");
    spec[n] = 0;
    n = put(spec, n + 1, "hello");
    spec[n] = 0;
    try let pid = spawn(spec, n + 1, 0, ids) else { return errno(); }
    try close(ids[1]) else { return errno(); }
    let got = read(ids[2], data, 0, len(data));
    write(1, data, 0, got);
    try let status = reap(pid, 1) else { return errno(); }
    return status;
  }
}
```

This prints `hello`. A real caller reads until end of file and also drains or closes `ids[3]`, the stderr pipe.

| Operation | Result |
| --- | --- |
| `spawn(spec, n, mode, ids)` | Start the program described by the first `n` bytes of `spec`. Write the PID and the stdin, stdout and stderr pipe descriptors (or -1) to the first four words of `ids`. Return the PID. |
| `reap(pid, block)` | Wait for the child. Return its exit code, or 256 plus the signal number. With `block` 0, a running child reports error 11. |
| `kill(pid, signal)` | Send a signal. A negative PID names a process group. 0 and -1 are rejected. |
| `waitfds(fds, n, writemask, ms)` | Wait up to `ms` milliseconds, or forever with -1, for the first `n` descriptors in a word array. Return a bit mask of the ready ones, 0 on timeout. Bit `i` of `writemask` waits for room to write instead of data. Negative entries are ignored. |
| `monotonic()` | Nanoseconds on a clock that never goes backward. |
| `getenv(name, n, out)` | Copy the value of the environment variable named by `n` bytes into `out`. Error 2 if unset, 7 if `out` is too small. |

The spec holds NUL-terminated fields: the program and its arguments. An empty field starts optional environment edits, `KEY=VALUE` to set and `KEY` to remove. A second empty field starts an optional working directory. A program without a slash is found through the `PATH` of the child's environment. The mode chooses each stream: 0 for a pipe, 1 for `/dev/null` and 2 to inherit, in bits 0 to 1 for stdin, 2 to 3 for stdout and 4 to 5 for stderr. Stderr can also be 3 to join stdout. Add 64 for an empty starting environment and 128 for a new process group, so that `kill(0 - pid, 9)` stops the child and everything it started.

A spawn succeeds only after exec succeeds. A missing program reports error 2 and a file without execute permission error 13. Every descriptor the task gets is close-on-exec, so later children do not inherit it. The task owns the child and must reap it. Use `monotonic` and `waitfds` to keep a deadline. A write of up to 4,096 bytes to a pipe that `waitfds` reported writable does not block.

In a command-line task, `try write(fd, data, start, n) else { return errno(); }` handles write errors without a binding. For example, if a reader closes its pipe before the writer finishes, the handler receives 32 (EPIPE) and can still reap the child. A successful call wrote the whole slice. A failed call may have written a prefix. The stream module interface does not support this form.

The [deadline runner](../examples/spawn.kn) reads a spec from stdin, relays both output streams as they arrive and kills the child's group when time runs out.

```sh
./metal build examples/spawn.kn --io --spawn -o build/spawn
printf '/bin/sh\0-c\0echo out; sleep 9\0' | build/spawn 128 500
```

It prints `out`, then reports `timeout` and status 265 on stderr. See the [adapter ABI](../native/task/proc.md) for exact limits and run `make proc-test`. The suite runs on Linux x86-64 and on AArch64 under QEMU.

## File changes

A task can create, change and remove files. Build with `--io --files`. The flag is required for `create`, `resize`, `rename`, `unlink` and `mkdir`, and an unused or repeated flag fails with E09, as does combining it with `--net`. `seek`, `sync` and `lock` work on descriptors and need only `--io`. All eight require `try` and an [error handler](#procedure-exits). `create` and `seek` bind a result. The others take no binding.

```metal
task {
  buf name[8];
  buf data[4096];
  proc main() {
    let n = put(name, 0, "notes");
    try let fd = create(name, n, 5, 384) else { return errno(); }
    let got = read(0, data, 0, len(data));
    write(fd, data, 0, got);
    try sync(fd) else { return errno(); }
    try close(fd) else { return errno(); }
    return 0;
  }
}
```

This appends one read of standard input to `notes`, creating it with mode 0600 (384) if needed, and returns only after the data reached storage.

| Operation | Result |
| --- | --- |
| `create(path, n, how, perm)` | Open the file named by the first `n` bytes for reading and writing. The low bits of `how` say 0 the file must exist, 1 create it when missing, 2 create a new file only, 3 create it or empty it. Add 4 to append every write. `perm` is 0 through 511 for a new file, before the umask. A final symbolic link is not followed. |
| `seek(fd, offset, whence)` | Move the offset from the start (0), the current offset (1) or the end (2). Return the new offset, so `seek(fd, 0, 2)` gives the size. |
| `sync(fd)` | Return after the file's data and metadata reached storage. On a descriptor from `dir` it makes renames and new names in that directory durable. |
| `lock(fd, how)` | Release (0), share (1) or hold alone (2) an advisory lock on the whole file. Add 4 to report error 11 instead of waiting. |
| `resize(fd, size)` | Cut or extend the file. |
| `rename(from, n, to, m)` | Replace `to` with `from` in one step on the same filesystem. |
| `unlink(path, n)` | Remove a name that is not a directory. |
| `mkdir(path, n, perm)` | Make one directory. |

Paths cannot be empty, contain NUL or exceed 4,095 bytes. Every descriptor is close-on-exec. To replace a file so that a crash leaves either the old or the new contents, write a temporary file in the same directory, sync and close it, rename it over the target and sync the directory. The [save example](../examples/save.kn) does exactly that.

```sh
./metal build examples/save.kn --io --files -o build/save
printf 'new text\n' | build/save doc
```

See the [adapter ABI](../native/task/files.md) for exact limits and run `make files-test`. The suite runs on Linux x86-64 and on AArch64 under QEMU.

## JSON field selection

Use a writable `words` buffer as the first operand of `json` or `jsonmap`
to find fields in variable records on native x86-64 and AArch64. A task
can keep the bytes in place and parse only the selected values.

```
task {
  buf keys[32];
  buf src[128];
  words spans[4];
  proc main(){
    let next=put(keys,0,"user.id");
    keys[next]=10;
    let size=put(keys,next+1,"status");
    let n=read(0,src,0,len(src));
    try let fields=json(spans,keys,size,src,0,n) else { return errno(); }
    if fields==2 && spans[1]>0 { write(1,src,spans[0],spans[1]); }
    return 0;
  }
}
```

* `json(spans,keys,size,src,start,n)` checks one value and returns the number of paths.
* `jsonmap(spans,keys,size,src,start,n)` checks one value per line and returns the number of rows. A final LF is optional. An empty slice has zero rows. Blank lines fail.
* `jsonmap(spans,keys,size,src,start,n,1)` checks one top-level array and selects the paths from each element. The array may span lines. It counts toward the nesting limit. The result is the number of elements. An empty array has zero rows. Omit the final literal or pass 0 for JSON Lines.

The first `size` bytes of `keys` contain up to 16 UTF-8 paths separated
by LF, without a trailing LF. See [ljson](jsonlines.md) for the grammar.
Zero bytes request validation alone. For each row, the scanner writes
one pair per path in order. Each pair contains an absolute byte offset
in `src` and the token length including quotes or brackets. A missing
path gives `(0,0)`. A literal `null` has length four. Replacing or moving
the source bytes invalidates the offsets.

The entire slice is checked even when no paths match. The record
decoder's nesting, UTF-8 and number limits apply. Invalid slices, path
syntax or JSON give error 22. Too few words for a row gives 28. Numeric
range and UTF-8 errors give 34 and 84. Discard spans on failure.

## Compact JSON output

`jsonwrite(out,at,work,src,start,n)` validates one JSON document, writes
its compact representation at byte `at` and returns the absolute end
offset. Use separate byte buffers for input and output, and a signed
`words` array for scratch space. Both native CPU targets support this
form. The [ljson program](jsonlines.md) uses it for whole batches.

An optional final integer literal selects the input framing and key order.

| Mode | Input | Order within each object |
| --- | --- | --- |
| 0 (default) | One document | First occurrence |
| 1 | JSON Lines | First occurrence |
| 2 | One document | Decoded keys in Unicode scalar order |
| 3 | JSON Lines | Decoded keys in Unicode scalar order |

Single documents get no trailing separator. Line modes append one LF per
value and accept an empty batch. Sorting applies recursively, including
objects inside arrays. Repeated keys keep the last value. Escape spelling
does not affect key identity. The writer removes insignificant whitespace,
emits UTF-8 with escapes for quotes, backslashes, control bytes and DEL,
and preserves the exact text of each number.

Work grows with the keys of objects open at the same time. Wide objects
also use a hash table. Sorting needs space for a temporary copy of the
object. Error 28 means the output or work buffer filled. Allow room for
the intermediate bytes of repeated fields even if the final output is
smaller. The [native ABI](../native/task/json.md#compact-output) gives
the storage rules. Invalid mode literals fail at compile time. Other errors
follow the same rules as field selection. Ignore partial output on failure.

## JSON records

JSON enters and leaves a task as [record buffers](#record-buffers). `json` decodes a line of JSON into records, `jsonmap` decodes the members of an object into records, and `jsonwrite` encodes one record as compact JSON. They need no flag, and like the process operations they are checked operations that take the `try` form with a binding.

```metal
layout Text { start: i64, length: i64 }
layout Event { kind: Text, tokens: u64, present: u64 }
task {
  buf line[4096];
  buf text[4096];
  buf out[4096];
  words cursor[1];
  buf events: Event[1];
  proc main() {
    let n = read(0, line, 0, len(line));
    try let k = json(events, text, cursor, line, 0, n) else { return errno(); }
    try let e = jsonwrite(out, 0, events, 0, text) else { return errno(); }
    write(1, out, 0, e);
    return k - 1;
  }
}
```

Given `{"tokens":12,"id":"a1","kind":"usage"}` this prints `{"kind":"usage","tokens":12}`.

The layout is the schema. Field names can be keywords, so a member named `bytes` can be declared as `bytes: u32` and read as `rows[0].bytes`. A JSON member fills the field with the same name, and members without a field are checked and skipped. Four field shapes have a meaning:

| Field | Receives |
| --- | --- |
| An integer type | A JSON integer in its range. Anything else leaves zero. |
| A layout `{ start: i64, length: i64 }` | Text: a JSON string, decoded into the arena as a start and a byte length, the [text form](text.md#many-text-values). Anything else leaves length -1, null. |
| A layout `{ start: i64, length: i64, kind: u8 }` | Any value. Strings are decoded as text with kind 1. Numbers, `true`, `false`, objects and arrays keep their source bytes with kinds 2 through 6, ready for another `json` call or a decimal parse. `null` is kind 0 and still counts as present. |
| A `u64` field named `present` | Bit `j` is set when field `j` received a value, so a missing member and a member of another type can be told apart from zero. |

Any other nested layout, including one with other field names, receives a JSON object by the same rules. Decoded strings are appended to the text buffer at the offset in `cursor[0]`, which the call advances. Set it to zero to reuse the arena for each line.

* `json(rows,text,cursor,src,start,n)` decodes the slice. An object fills row 0 and an array of objects fills one row per element. The result is the number of elements. When it exceeds `len(rows)`, the elements past the last row were checked but not stored.
* `jsonmap(rows,text,cursor,src,start,n)` decodes an object whose members are records, such as a map from names to objects. Each member fills a row, with its name in the first field, which must be text.
* `jsonwrite(out,at,rows,row,text)` writes the row at `at` and returns the end offset. Fields appear in layout order, only those marked in `present` when the layout has one. Strings are escaped as `serde_json` escapes them.

Decoding follows RFC 8259 as `serde_json` does, including its limit of 127 nested arrays and objects and its rules for surrogates. Errors are 22 for malformed JSON, 28 when the arena or the output is full, 34 for a number too large for binary64, 74 for valid JSON of another shape and 84 for invalid UTF-8 in a string. The text buffer must be distinct from the source and from the output. The record forms require x86-64. AArch64 rejects them with E09.

For JSON Lines, find each line feed with `findbyte` and decode the slice before it. The [JSON Lines filter](../examples/jsonl.kn) keeps the events of one kind from a stream of any length:

```sh
./metal build examples/jsonl.kn --io -o build/jsonl
printf '{"kind":"usage","tokens":12,"id":7}\n{"kind":"text"}\n' | build/jsonl
```

This prints `{"kind":"usage","tokens":12}`. See the [ABI notes](../native/task/json.md) for the exact rules and the schema the compiler emits, and the [tests](../tests/task_json.py), which compare every record byte, arena byte and output with a model checked against Python's `json` module.

## lfetch

[HTTP transfers](network.md) use a separate network task with explicit authority, checked operation results and an assembly host.

## lgrep

```sh
make lgrep
printf 'one\ntwo\nONE' | build/lgrep -in one
build/lgrep -F -e 'return' -e 'while' -c utilities/lgrep.kn
build/lgrep -Ex 'ready|done' status.txt
build/lgrep -En 'fn [a-z_]+\(' source.rs
build/lgrep -Pn '(\w+) == \1' source.rs
build/lgrep -Pn '\b(\w+)\s+\1\b' notes.txt
make grep-test
make grep-catalog
```

[The utility](../utilities/lgrep.kn) reads 64 KiB chunks, accumulates at most 16 MiB per record and holds at most 4,096 patterns with at most 16 MiB of pattern payload. LF delimiters are outside the budgets. A nonempty last record counts without LF. A selected record always gets a final LF. Pattern files use the same rule. A command-line pattern has LF separators and can itself be empty. In substring mode an empty pattern matches every record.

Use `-x` or `--line-regexp` to match the entire record. For example, `-Ex 'ready|done'` selects `ready` and `done` but skips `already` and `done!`. LF is outside the match. A preceding CR is data. An empty pattern selects only empty records. A final LF does not introduce another record. With multiple patterns, one full match is enough. The matcher applies `-v` once to that decision.

Whole-line search works with fixed strings, simple Unicode folding, byte regexes and the supported `-P` grammar. It skips substring filters and compares folded Unicode scalars even when their UTF-8 widths differ. The regex compiler spends two extra instructions on shared start and end assertions. Repeated captures use the record boundaries directly. The [proof notes and comparison](../proofs/Search.md#whole-line-checks) describe the coverage and size cost.

Patterns are fixed strings by default (`-F`). Use `-E` for byte regular expressions. Use `-P` for lookaround or the restricted backreference grammar below. Choose only one mode. By itself, `-i` folds only ASCII uppercase bytes. Embedded NUL and non-UTF-8 input remain data.

Use `--unicode -Fi` to search for fixed UTF-8 strings with [Unicode 16 simple case folding](https://www.unicode.org/Public/16.0.0/ucd/CaseFolding.txt). For example, `build/lgrep --unicode -in 'Straße' log` selects both `Straße` and `ſtraẞE`, preserving each line’s original bytes. It skips `STRASSE`. Each character maps to one character, without normalization or locale rules. Invalid bytes break a possible match and scanning resumes on the following byte. Invalid UTF-8 patterns fail before the first search. The option requires `-i` and rejects regular expressions.

Pass several patterns with repeated `-e` options or a pattern file. For example, `build/lgrep --unicode -Fin -e Straße -e 東京 log` prints each matching line once with its original line number. The block scanner can share one sample of up to 2,048 positions among all 4,096 nonempty patterns. It emits the earliest matching row, discards hits in that row and reuses hits in later rows. With `-v`, the scanner emits the complete rows before each verified hit and skips the row containing it. If no hit remains, it emits the rest of the block. Empty patterns still use the per-record matcher.

For up to 16 patterns the scanner takes the minimum of a short list of positions. For larger sets, a binary min-heap stores verified hits in byte order. The planner compares the frequency of both endpoints of ASCII pairs up to seven bytes apart and checks the intervening widths. The estimate only affects the cost of finding candidates.

For large sets the planner first looks for four consecutive ASCII characters with only single-byte spellings. It favors infrequent endings and spreads choices across buckets. A second option pairs two adjacent characters with one or two spellings each, all exactly two bytes long. The scanner indexes every combination.

For a word such as `make`, the folded `k` can also be a Kelvin sign. When no earlier filter fits, the planner checks the last four folded characters. If all four are ASCII and each has at most one non-ASCII spelling of two or three bytes, the planner indexes the first four bytes of each combination. A filter can end inside a character. The scanner checks complete characters before emitting the row. If the shared scan runs out of work units, these patterns resume with scalar matching from the first unreported row.

For scripts such as Tamil, the planner can index the last byte of one character and the first three bytes of the next. Every spelling of the second character must occupy at least three bytes. The two classes together must have at most 15 spelling combinations. The scanner verifies the whole pattern from the start of the second character, including the character to its left. It can test a later byte early if every intervening character has a fixed width and all spellings agree on the byte.

A first character whose spellings all occupy four bytes can fill a filter alone. For a three-byte first character the index accepts any preceding byte. The scanner checks the first position of the block directly, without reading before it. These filters also resume with scalar matching if the shared scan exhausts its budget.

If fewer than 40 patterns qualify, the planner tries three ASCII characters instead. It uses the shared index only when at least 40 patterns qualify. Other patterns retain individual cursors.

The index has 65,536 buckets with two bytes per head and two padding bytes after the last head. A chain entry holds both the pattern number and the previous head. For a four-byte filter `abcd`, the scanner marks the bucket for `abc` and links the pattern into the bucket for `bcd`. Looking up the triple at position `i+1` can rule out both a matching end at position `i` and a matching start at `i+1`. Only an empty bucket permits this two-byte step. With three-byte filters it always steps one byte. The scanner verifies actual characters before accepting a hit, so punctuation and hash collisions can add work without changing the answer.

Each complete block ends in LF. A probed triple must fit before that LF, which leaves a fourth byte available for the little-endian load. The lookup ignores the fourth byte. In a block of `n` bytes, each visited link spends one of `n` units and each full comparison spends the pattern length in characters. On exhaustion, individual searches resume at the first unreported row with fresh spelling cursors. The next block restores the shared scan.

The scanner chooses a filter for each pattern. If any pattern has at least three characters, it spreads the samples across the first complete block to reduce the influence of headers. It looks for a character with few likely hits and checks every equivalent spelling. For patterns with at least three characters the scanner also considers a required three-character sequence when the best candidate is an uncased ASCII character or the sample suggests many hits. All spellings of those three characters must fit in ASCII. A literal triple uses `findbytes`. When the triple has case variants, `findpair` checks its first character and a second character from 2 to 31 bytes later. Only single-byte classes may intervene. Separate comparisons check all three folded characters. When no triple is chosen and the selected character occurs in the sample, two adjacent ASCII classes can serve as the filter. The pair is checked exactly after masking, including punctuation. A rare UTF-8 lead common to every spelling of a character can instead serve as a single-byte filter. For patterns longer than 256 characters the planner samples positions near both ends. A later lead byte can reject a candidate early. The scanner looks past up to 31 characters only when every spelling of each intervening character takes one byte. For prefixes with variable byte widths, the scanner compares characters while moving backward. Each decoded character must end exactly where the next one starts. Every candidate still requires the full pattern to match.

In a block of `n` bytes, each individual cursor pays for at most `n` characters of candidate checks, charged at the full pattern length per attempt. If the allowance runs out, the prefix-table matcher resumes at the start of the first unreported row. This preserves overlapping hits and bounds the work even for a misleading sample. See the [model and scope](../proofs/Search.md#unicode-fixed-strings).

The `-E` grammar includes literals, dot, bracket ranges and negation, grouping, alternation, line anchors, `*`, `+`, `?`, `{m}`, `{m,}` and `{m,n}`. Use `\xHH` for a byte, `\t \r \n \f \v` for controls and a backslash for literal punctuation. LF separates records, so `\n` cannot match inside one. The digit, word and space classes (`\d \w \s`), their uppercase complements and the boundaries `\b \B` use ASCII semantics. Both sides of an empty row are nonword. Grouping in `-E` does not capture. That mode rejects backreferences, lookaround, lazy quantifiers and named POSIX classes.

A Thompson program shares one accept instruction across patterns. The compiler rejects more than 256 nested groups or 4,096 instructions after expanding repeats. The matcher visits each reachable instruction at most once per input position. It caches transitions by active instruction list, preceding context and input symbol. When the state table or list storage fills up it computes uncached steps in one scratch slot. A required literal or repeated class can skip whole records. The class mask excludes LF, so a run cannot cross a record boundary. The matcher checks the remaining conditions on each candidate. A search consisting solely of one qualifying repeated class needs no further check when the filter uses its full minimum width. See the [proof scope](../proofs/Search.md) and the [differential tests](../tests/lgrep.py).

### Zstandard

```sh
build/lgrep -zFn 'fn ' code.zst
build/lgrep -rz -j2 'warning' logs
build/lgrep --decode-zstd < archive.zst > archive
```

With `-z` or `--search-zip`, lgrep reads Zstandard frames directly, including from stdin. It detects the frame magic regardless of filename. A file named `.zst` or `.zstd` (or ending with either suffix) must start with a frame. The same option recognizes [gzip](#gzip). Other input without recognized magic or a required suffix is searched as plain bytes. Use `--decode-zstd` alone to require framed input on stdin and write the original bytes unchanged, including a missing final newline.

The decoder joins successive frames within a file, ignores skippable frames and keeps lines intact across blocks and frames. Each file starts a fresh line count. A declared window over 16 MiB, a nonzero dictionary ID, malformed framing, a size mismatch or a failed checksum gives status 2. The 16 MiB line limit applies to search only. Each active decoder reserves 24 MiB of history inside the task mapping and reuses it across files. For smaller windows the decoder reclaims history after about two windows and one block. This limits the pages touched on a large file. For a four-stream Huffman section each stream keeps a separate bit cursor. The [native byte decoders](../native/task/codecs.md) check the bit ranges and output bounds, copy matches and update the checksum.

Validation continues to the end of a compressed file even when `-q` or `-l` finds an early match. A quiet search can still skip later files. Output streams as blocks arrive. Earlier output can precede an error, so check the exit status before using a result. The optional checksum detects accidental changes and provides no authentication. See [format and proof coverage](../proofs/Search.md#zstandard).

### Gzip

```sh
build/lgrep -zFn 'fn ' code.gz
build/lgrep --decode-gzip < archive.gz > archive
```

With `-z` or `--search-zip`, lgrep detects gzip by its two magic bytes. A filename ending in `.gz` or `.gzip` requires gzip input. Use `--decode-gzip` alone to decode stdin byte for byte without a search or a line limit. The [Metal reader](../utilities/lgrep.kn) streams [gzip members](https://www.rfc-editor.org/rfc/rfc1952.html) and [DEFLATE blocks](https://www.rfc-editor.org/rfc/rfc1951.html) without a helper process. Stored, fixed and dynamic blocks share the existing compressed input and history buffers. Each member starts with fresh history. A search record can cross member boundaries.

The reader uses `crcbytes` to check optional header CRCs and the data CRC32. It also checks the uncompressed size modulo 2^32. Header names and comments are discarded. A malformed member, trailing bytes outside a member or a search record over 16 MiB gives status 2. Check the status even if earlier bytes or a filename have already appeared. The checksum provides no authentication. Output size and total work can far exceed input size. See the [proof limits](../proofs/Search.md#gzip) and [local CRC comparison with Blood](../evaluation/gzip_search/CRC.md).

### Alternatives

```sh
build/lgrep -En 'TODO|FIXME|HACK' utilities/lgrep.kn
build/lgrep -Er '\b(u|i)(8|16|32|64|128)\b' src
```

A choice may lack a single required string. For example, each match of `(use|mod) [a-z_]+;` contains either `use ` or `mod `. For byte searches without case folding or inversion, the planner can follow both edges of a split in the compiled expression. It collects a set of literal segments and keeps the next occurrence of each in a complete block of LF records. It advances only those cursors behind the next unread line. Multiple hits on the same line still produce one result.

An exact literal path can include a start, end or word boundary at either edge. The matcher also handles an anchored leading class repeated zero or more times, a single trailing class, and a trailing nonempty class run with a delimiter outside the class. To bound repeated scans the first literal byte must be outside the leading class and the last literal byte outside the trailing run. More complex paths use the literals to skip lines, then check each candidate line with the original expression.

Exploration stops at 16 paths or 8,192 instruction visits. Each segment holds up to 32 bytes. A truncated segment requires checking the whole line. If exploration exhausts its budget, reaches acceptance without a literal or encounters a literal LF, it discards the plan. Existing single-literal, repeated-class and per-line matching remain available. The limits affect optimization only.

### Recursive search

```sh
build/lgrep --files -g '*.kn' utilities
build/lgrep -rn -g '*.kn' -g '!**/generated/**' 'proc ' utilities
build/lgrep -rl0 --hidden 'TODO' src native
```

Use `-r` or `--recursive` to search directories. With no root, search the current directory and omit the leading `./`. Results include filenames unless you pass `-h`. Use `--files` without a pattern to list selected files. Add `-0` or `--null` to that listing or to `-l` for a NUL after each name. A newline can be part of a filename. An empty selection returns status 1.

The walker visits roots in argument order. It sorts each directory by unsigned bytes and visits a directory's children before its next sibling, so `a/x` precedes `a.rs`. It skips links and special entries. Explicit regular files bypass filters. A link or special file as the final root component is an error. Use stable, trusted trees. System calls resolve intermediate path components, and names can change between enumeration and opening. Discovery finishes before content search, including for `-q`. Workers receive contiguous ranges and emit results in order.

Dot names are hidden unless selected by a rule or `--hidden`. Each directory may supply rules for its descendants. The first matching source in this list decides.

1. Command line `-g GLOB` or `--glob GLOB`. The last matching option wins. Prefix `!` to exclude. If any positive glob exists, a file must match one.
2. `.rgignore`, then `.ignore`, then `.gitignore`. Within one type, the closest directory wins, then the last matching line. A matching line excludes a name unless it starts with `!`. A pruned directory cannot be reopened by a rule for a descendant.

Use `--no-ignore` to skip all three files or `--no-ignore-vcs` to skip Git rules. By default a `.git` marker must occur at or below a supplied root for Git rules to apply in that subtree. Use `--no-require-git` to relax this. Ancestor files outside the root, global Git settings and repository excludes are outside this subset.

Globs match bytes. Use `?` for one byte, `*` for zero or more, `[a-z]` for ranges and a backslash to quote punctuation. A complete `**` component spans directories. A trailing slash selects directories. Otherwise a pattern without a slash matches a basename. A path pattern in an ignore file starts at its directory. Command line paths include the root operand, ignoring one leading `./`. Ignore files accept comments beginning with `#`, CRLF and an initial UTF-8 byte order mark. A malformed bracket class is an error.

Limits are 4,095 path bytes, 2,048 active directories, 1,048,576 active names in 32 MiB, 1,048,576 queued filenames in 64 MiB and 65,536 active rules in 4 MiB including command line globs. Name and path storage include entry headers. A limit error exits with status 2.

### Lookaround

Use `-P` with one byte expression to check the text before or after a position without consuming it. For example, `(?<=fn )\w+(?=\(&self\b)` finds method names followed by a shared receiver. As in every mode, the result is the complete matching line.

| Syntax | Check at the current position |
| --- | --- |
| `(?=p)` | Some match of p starts here |
| `(?!p)` | No match of p starts here |
| `(?<=p)` | Some match of p ends here |
| `(?<!p)` | No match of p ends here |

The body uses the byte grammar above. It may include groups, `(?:...)`, alternatives, variable lengths, anchors and nested checks. Even a lookbehind may have variable length. Directly quantifying a lookaround is an error. An expression may contain up to eight stored tests, sharing the 4,096 instruction budget. The [repeated text form](#repeated-text) accepts these checks at its outer edges. Inline mode switches, named groups and recursion are outside this grammar.

For substring search, a positive lookbehind at the start of a branch or a positive lookahead at the end of the expression can consume its witness. This preserves the set of matching lines. With `-x`, the matcher instead keeps the assertion at its original position because consuming the witness would change the match span. Short assertions can compare bytes directly. In the general case, the matcher records positions where a test holds, using one bit per test in each byte. It processes nested checks first, scanning forward for lookbehind and backward for lookahead. State reuse requires the same program. A step that consults a position is never cached by state and input byte alone.

### Repeated text

`-P` accepts a single pattern of the form `(CLASS+)SEPARATOR\1` with an optional `^` or `\b` at the start and `$` or `\b` at the end. The class can be a bracket expression or one of the ASCII classes from `-E`. A separator is either another class followed by `+`, disjoint from the capture, or 1 to 32 literal bytes whose first and last bytes are outside the capture class. Escape punctuation as in `-E`. The checks use the folded alphabet under `-i`. A word boundary outside the pair requires the capture class to contain only word bytes. An empty pattern file selects no rows before inversion. Other PCRE features are outside this grammar.

Use lookahead or lookbehind before the capture, after the copy or at either edge of the separator. An outer assertion may appear on either side of an optional boundary. Each inner edge also accepts one ASCII word boundary (`\b`) or its negation (`\B`), in either order with lookarounds. For example, `(\d+)\Ba\B\1` finds `12a12` because digits and letters are both word bytes.

```sh
printf 'user_id:user_id\nid:id\nuser:user\n' | build/lgrep -Pnx '(\w+)(?<=id):(?=user)\1'
```

This prints `1:user_id:user_id`. The text before the colon must end in `id` and the copy must start with `user`. The tests stay at the colon even when a shorter copy is tried. Lookarounds share a limit of eight, including nested tests. Use `(?:...)` for groups inside them. Only the repeated class can capture. Tests cannot refer to that capture or split the separator.

A match can start inside a word. For example, `(\w+) == \1` selects `xyzabc == abcdef` because the left run ends with `abc` and the right run begins with it. Add `\b` on both sides to require full words. With an outer boundary, the matcher compares the full run on that side and checks its outer neighbor. Otherwise it compares a suffix of the left run with a prefix of the right. For windows longer than 16 bytes it reuses the fixed-string prefix table. If a context test rejects the longest overlap, the matcher follows the prefix table to try shorter overlaps ending at the same separator. For instance, `(?<=a)(\w+):\1(?=a)` selects `aaa:aaa` with a capture of `aa` even though taking all three letters fails. A negative adjacent class test excluding every capture byte forces a full run on that side. More complex tests mark positions at most once per row. With inner tests this starts at the first separator between two possible capture bytes. Otherwise it waits for the first equal pair. No search stack or capture copies grow with the row.

### Fixed strings

For case-sensitive fixed strings without inversion, lgrep can search a block of complete records at once. This path accepts 1 through 16 patterns, each 1 through 32 bytes long, in buffered input from 256 bytes through 16 MiB. A cursor remembers each pattern's next occurrence. The earliest occurrence selects its whole record. The scanner advances past that record, reusing every cursor still in range. Multiple hits in one record produce one selection. For numbered record output, counting LF bytes in skipped runs preserves the original line numbers. Otherwise the scanner leaves the ordinal at zero. Counts of selected lines are still checked in every mode. For an input longer than the signed line counter can represent, a hidden ordinal can no longer cause an overflow error.

Other fixed-string inputs use Knuth-Morris-Pratt matching with lazy failure links. This includes long patterns, larger pattern sets, empty patterns, folded or inverted queries, an unterminated final record and reads that might exceed the record limit. At state zero, a case-sensitive search skips directly to the next possible first byte.

The scanner carries an unfinished record to the next read. It batches output up to 64 KiB and writes larger records directly. Serial searches flush complete matches before waiting for more input. Counts are per operand.

Use `-j1` for serial execution. The default tries up to 16 workers for at least 128 file operands and at most 1 MiB of pattern bytes. An explicit `-j2` through `-j16` overrides those two thresholds. Quiet mode and searches with fewer than two operands always run serially. A preliminary [worker group](#worker-groups) checks every path, following symlinks. Standard input, nonregular files and lookup failures select serial execution. Assume a stable filesystem during a search. The check does not take a snapshot.

On regular files, `ordered` assigns each worker a contiguous slice using the actual number started. Workers can batch across file boundaries and flush at the end of their slice. The parent preserves operand order, including repeated paths, and combines match indicators. If a group cannot start, lgrep runs serially. A failed search after workers start can leave partial output and is never retried. See the [search measurements](blood.md#argument-scanning).

Use repeated `-e` or `-f` for an OR set. Use `-i` for folding and `-v` to invert. Quiet mode `-q` stops after the first selected record. List mode `-l` stops per operand. These take precedence over `-c`, which counts selected records. Otherwise `-n` prints one-based line numbers. Multiple files enable prefixes unless the last of `-H` and `-h` overrides the choice. A single dash denotes stdin, displayed as `(standard input)`. Use `--` to end options. The tool exits 0 for a selection, 1 for none and 2 on an encountered error. Early success makes no statement about unread data. A 64-bit signed counter overflow is a checked failure.

[Public executable checks](../tests/lgrep.py) and [streaming checks](../tests/streaming.py) cover the utility. The [Lean model and replay](../proofs/Search.md) relate both fixed-string algorithms to record selection, check decimal rendering and compare observed streams and cache contents on two targets. The general connection from compiled code to these models remains open, including descriptor errors and partial output.

[Native run 49007964201](https://github.com/ParkerrDev/metal-lang/actions/runs/49007964201) checked the same 122 focused cases and 57 public search recipes on both targets. [Receipts](../evaluation/evidence/grep-49007964201) include program hashes and expected and observed stream digests. The run predates the repair to the independent hard-link fixture. Reproduce its exact harness at commit `fcd5520`. Neither these results nor the reference proofs award M1 credit.

## Directories and traversal

```sh
make utilities
build/lls -l -A examples
build/lfind -P utilities -name '*.kn' -type f -print0
build/lfind --tracked -name '*.kn' -print0
make fs-test
make fs-catalog
```

[lls](../utilities/lls.kn) performs an unsigned byte mergesort. Its human format uses reversible lowercase hex escapes for backslashes and bytes outside printable ASCII. Long rows give the mode, link count, numeric user and group IDs, byte length and Unix timestamp. Symlink rows include the target. Use `--zero` for raw names. With recursion or multiple operands it emits paths instead of section headings. A long zero-terminated symlink row has an extra target field. The directory stack holds 2,048 frames. Live names share a 128 MiB arena and at most 4,194,304 sort entries. Explicit operand errors exit 2. Other partial results exit 1.

[lfind](../utilities/lfind.kn) compiles predicates into short-circuit instructions and visits path occurrences. The default root is the working directory. `-P` reports symlinks and `-L` follows them, checking identities on the current ancestor path. A cycle is an error and the edge is skipped. A dangling target under `-L` can still match a link test. Use `-print0` for arbitrary filename bytes. Depth is zero at the root. Supported patterns use byte classes, asterisk, question mark and backslash quoting. A traversal error exits 1 and bad syntax exits 2. Pending names share 64 MiB and glob patterns share 8 MiB. See `--help` for parser bounds.

To skip every directory named `build` and print the remaining source paths, run the following command.

```sh
build/lfind . -type d -name build -prune -o -name '*.kn' -print0
```

`-prune` returns true. When evaluation reaches it on a directory, the walker skips that directory’s children even if a later test fails or `!` negates the result. A skipped expression or a path below `-mindepth` cannot prune. Without a print action, matching paths still print by default. On a flat Git index, `-prune` just returns true. See the [comparison with Blood and GNU find](blood-architecture.md#pruning-directories).

Use `--tracked` at a repository root to read the staged paths directly from `.git/index`. With no root, names are relative to the current directory. An explicit `.` adds `./`. Each root is processed serially in index order. Hidden files, missing worktree files and all stages of a conflicted name are included. Ordinary directories have no entries. For `-type`, staged files match `f`, symlinks match `l` and gitlinks match `d` without descending into the submodule. The first component has depth one. Use the usual name, path, depth and output expressions. Following links with `-L` or testing live sizes with `-size` exits 2.

The reader supports versions 2 through 4 of the [Git index format](https://git-scm.com/docs/gitformat-index). It requires a regular index of at most 64 MiB and at most 4,095 bytes per output path, including the root prefix. It checks entry order, path components, lengths, padding and extension framing before emitting any path from a root. Exactly one of the SHA-1 and SHA-256 layouts must fit. The reader skips optional extension contents and does not verify checksums or objects. Use a stable, trusted repository. A missing index, detected format error or unsupported layout fails that root with status 1. Split and sparse indexes, linked worktrees, bare repositories and discovery from a subdirectory are outside this mode. See the [executable tests](../tests/lfind.py), [prefix proofs](../proofs/Traversal.md#tracked-paths) and [local comparison with Blood and Git](../evaluation/tracked/README.md).

For a pattern like `*[0-9].rs`, the walker tests the final four bytes once. Each class, escaped byte and question mark consumes one byte. A leading star can account for the rest. A pattern with an interior star, such as `*[0-9]*.rs`, still uses the general matcher. See the [measurement](blood-architecture.md#follow-up-on-numbered-rust-files).

Use `-j1` for a serial walk or `-j2` through `-j16` to limit workers. The default limit is 16. Root operands run in sequence. Parallel traversal requires a physical walk and at most 65,536 pending root entries. The parent visits the root once per operand.

* When the expression has no `-prune` and there are at most two entries per requested worker, at least one known subdirectory and a depth limit above two, the parent tries to expose one more level. It handles known leaves and queues whole subtrees. A probe accepts at most 4,096 bytes of directory records and reserves room for at most 512 saved paths. If a directory looks too large or a packet would exceed either limit, the parent discards the tentative names for that directory. It saves that directory and subsequent subtrees intact. The group aims for eight saved jobs per worker and retains the original directory fanout on overflow, subject to the job and worker limits. This path starts at most eight workers in a [pool](#sharing-work).
* Otherwise the parent divides root entries directly when at least four are known subdirectories. Other walks stay serial.

In a pool with multiple workers, a worker with siblings left to visit can offer a known subdirectory through depth six, below the depth limit. A packet carries the path, final component offset, depth and every active ancestor identity. This takes at most 4,255 bytes. The sender visits the directory locally if no slot is available or an ancestor inode has its high bit set. Each worker finishes its initial slice and then claims available subtrees. Workers that divide the root directly use no pool and can still run 16 processes.

The group splits work by the number of workers actually started. If none start, the parent finishes the pending work. A group that started never retries the walk. Within a root, compare path occurrences with multiplicity since order is unspecified. See [worker costs](blood.md#work-sharing) and [the two schedulers compared](blood.md#comparing-work-sharing).

For physical traversal, lfind checks search permission and directory identity through an open descriptor. In a searchable directory without a size predicate, known regular-file and symlink entries can use the type in the directory record. This assumes a stable tree with coherent type information. A mount covering a non-directory with a different kind of object can violate that assumption. Unknown types, other file kinds, entries outside the 65,536-name type cache, followed links and size queries get full lookups. When a directory can be read but lacks search permission, lfind falls back to ordinary path lookups so permission failures are reported. Known types can still partition work for a size predicate. The walker reads the actual metadata through the retained parent or the complete path before testing size. A glob of leading stars followed by literal bytes uses a suffix comparison within the selected name or path. With stars on both ends of a nonempty literal it uses a bounded substring search. Quoting, wildcards inside the literal and bracket classes use the general matcher.

Parallel physical walks can read a directory's own `.` entry first. This applies when the query omits size or a required type test excludes directories. For example, `-size 0c -type f` and `-type f -size 0c` both require a regular file. Every directory still needs permission and cycle checks. The walker reads child sizes from fresh metadata and keeps the full directory lookup for `-type d -size 0c`, disjunctions with size tests and intermediate actions. A valid positive signed [inode](https://man7.org/linux/man-pages/man3/readdir.3.html) that differs from every active ancestor rules out a cycle. A match requires comparing the devices as well. A missing or unusable dot record takes the full metadata path. The walker reads the first packet once and consumes it before requesting another. It resolves pending identities before giving work to another process or discarding cached descriptors. This optimization assumes a stable tree with coherent dot inodes. See the [model and limits](../proofs/Traversal.md#law-013).

Each walker can keep 16 active parents and one working descriptor. It discards the cache before retrying an unsuccessful child open by path. Pending names and ancestor identities remain available, so one free descriptor suffices even for deep trees. See the [traversal proof](../proofs/Traversal.md).

Both programs strip trailing slashes before examining the final component. Linux resolves intermediate path components. In a changing namespace, the object looked up by a later call can differ from the one originally listed. These utilities provide no snapshot or confinement guarantee. Paths are limited to 4,095 bytes. lfind batches complete paths and terminators in 4,096 bytes, flushing before diagnostics and at normal exit. Both programs bound their live descriptor count independently of depth. Stable-tree and concurrent-access proofs remain open.

## Handling failures

A `task(1)` uses exit 1 for unhandled runtime failures and interruption. An explicit `fail` still exits 2. `warn` writes one line to stderr. Signed `/` and `%` reject zero and the overflowing minimum integer divided by negative one. `bit(a,b)` is bitwise AND. The [filesystem operations](../native/task/fs.md) require an [error handler](#procedure-exits). Only that branch can inspect the positive `errno()` value. For example, `try let fd=dir(path,n,0) else { warn("cannot open directory"); return 1; }` makes the descriptor visible on success. Use `try close(fd) else { return 1; }` to propagate a close error.

Use `try dirmeta(fd,info) else { return errno(); }` to perform a dot lookup relative to a directory descriptor into at least ten words. This lookup requires search permission. `try let child=childdir(fd,path,offset,n) else { return errno(); }` opens one ordinary child component as a directory without following its final symlink. The path slice must contain no NUL or slash bytes, and cannot be empty, `.` or `..`. Close each owned descriptor, including on error paths.

`try let child=searchdir(fd,path,start,n) else { return errno(); }` opens a single child directory for reading and checks search access by resolving `name/.` in one lookup. Symlinks are rejected throughout that lookup. The name follows the same rules as `childdir` with a 4,093-byte maximum. Close the returned descriptor. Older kernels can return ENOSYS (38). For an equivalent check, use `childdir`, then `dirmeta`, closing the descriptor if that fails. See the [Linux adapter](../native/task/fs.md).

Use `try childmeta(fd,path,offset,n,info) else { return errno(); }` to inspect the same kind of component relative to its open parent. It writes the ten signed words returned by `meta`. It reports the final symlink itself. The path can be borrowed for reading. The words require exclusive write access.

Use `try diskmeta(path,n,follow,info) else { return errno(); }` or
`try childdisk(fd,path,offset,n,info) else { return errno(); }` to measure
allocated storage. The destination needs seven signed words. They hold
mode, link count, apparent bytes, allocated 512-byte blocks, inode,
device major and device minor, in that order. The two calls follow the
same path and link rules as `meta` and `childmeta`. The [filesystem
adapter](../native/task/fs.md#allocation-and-identity) checks all
required fields before updating the destination. A sparse file may
have a nonzero apparent size and zero allocated blocks.

### Measure a directory

Run `make ldu` to build [ldu](../utilities/ldu.pig). For one stable
Linux tree, `build/ldu -s -j 2 path` prints allocated KiB, a tab
and the supplied path. It adds 512-byte blocks for all entries including
directories, then rounds up once. Use `--allocated-bytes` for bytes.
Use `-a` for apparent KiB or `-b` for apparent bytes. Apparent totals
include only regular files and symlink lengths. A sparse file can
therefore contribute gigabytes to one total and zero to the other.

The walk includes hidden files and skips symlink targets, including for
a final operand with trailing slashes. Use `-x` to stay on the original
device and `--` before a path starting with a hyphen. The worker limit
is 1 to 16, with a default of 2. Every worker shares a set of device and
inode pairs so hard links count once, even across sibling directories.

Use a stable tree without directory aliases or mount cycles. The walk
takes no snapshot. Allocated bytes can include shared extents, so they
do not predict how much space a deletion would free. Root and pending
directory paths have a 4,095-byte limit. Each worker has a 4 MiB stack
for pending paths. The [shared table](#count-an-identity-once-across-workers)
has 262,144 reservations including simultaneous attempts. A failed
traversal or exhausted capacity exits nonzero without reporting a partial total.

With one worker, the group starts before the first directory scan.
With several workers, the parent walks until it finds multiple subtrees
or a file with multiple links. It counts directories and ordinary files
on the way. If it finds hard links, one worker revisits that directory
for those links alone. Repeated visits to an existing identity need
no new reservation. The [proof of the total](../proofs/ClaimPair.lean)
assumes a stable size for each identity, ordered publication and
successful runs that visit the same set of identities.

Run `make ldu-test` for both Linux targets. With an existing large
[hard-link fixture](../evaluation/blood/published.py), run
`python3 -B tests/ldu.py --scale build/bench-blood/big` to compare
both targets with a separate directory walk beyond 262,144 visits.

### Directory totals

Use `build/ldu -b -d 2 tree` to list apparent bytes for the root, children
and grandchildren. A depth from 0 to 4,095 limits output. It never prunes
the scan. Each directory includes all of its descendants and prints after
its visible children. Sibling order follows the directory reader. A final
slash is removed except at the filesystem root. A file operand produces
one row. Names are raw bytes, so tabs and line breaks in names can make
the output ambiguous to a line reader.

A hard link contributes to the directory containing the bytewise least
complete path inside the operand. For example, `tree/a-tag/f` precedes
`tree/a/f` because the hyphen sorts before the slash. Use `--lca` with
`-d` to charge a shared file directly to the lowest common ancestor of
its containing directories instead. The two rules yield the same root
total. With `-l` or `--count-links`, each name counts in full, including
in summary mode. `-k` and `-m` select KiB and MiB. Rounding applies once
to each completed total, so displayed child rows need not add up to
their parent's display.

The default for `-d` is one worker. Try `build/ldu -d 2 -b -j 4 tree`
to split the first branching directory across up to four workers. Directory
sizes estimate work. Each group uses its actual width and keeps at least
one root per worker. If no child starts, the parent finishes the walk.
It translates child directory IDs, merges each device and inode pair
using the same ownership rule, then adds the charges once. Captured
records share a 96 MiB limit. The [split model](../proofs/Capture.lean)
checks coverage, non-overlap and parent order for arbitrary estimates.
It assumes the worker records encode the tree correctly.

Reports reject `-s` and combining `--lca` with `-l`. They retain up to
262,144 directory paths in 32 MiB and up to 262,144 linked identities.
A separate 32 MiB holds the winning names for the default rule, including
space abandoned when a longer path replaces a shorter one. Traversal,
capacity or arithmetic failures before rendering produce no report.

The [Lean model](../proofs/DirectorySizes.lean) proves the reverse pass
sums each subtree when parent IDs precede child IDs and membership passes
from parent to child. It also checks that a minimum path rank is independent
of visit order and that climbing preserves common ancestors under the stated
depth and ancestry conditions. These proofs assume correct identity, path
and size inputs. The [executable tests](../tests/ldu.py) separately check
byte ordering, depth, allocation rounding, link policies and failure paths.

### Ranked JSON reports

Run `build/ldu --json -a --top 20 tree` to find the largest files and
directories by apparent size. Omit `-a` for allocated size. Both byte
counts appear in every row, even with a unit flag. The limit applies
separately to `top_dirs`, `top_files` and the combined `entries` list.
It defaults to 20 and accepts 1 through 4,096. Equal sizes sort by full
path bytes, lowest first. The default is two workers.

The root directory contributes to `dir_count` and the totals. Only its
descendants compete for places. A single file operand competes at depth
zero. All non-directories, including symlinks, go in `top_files`.
File and symlink counts include all names. A directory's `items` counts
every descendant name. Only the winning name of a hard link contributes
bytes and competes, unless you use `-l`. Use `-d` to limit eligibility.
The combined list has `total_entries` eligible rows and sets `truncated`
when some do not fit. Shares use the full tree total, rounded to the
nearest hundredth of a percent with halves rounded up. Nested directories
overlap, so their shares can sum to more than 100%.

Each worker keeps a bounded heap of ordinary files. If a worker finds
more than twice the requested limit of new directories, it marks each
local hard-link winner’s directory and all its ancestors. It can finish
the remaining directories before sending results. For those directories
it sends the best rows and credits the completed totals to their parents.
Smaller groups send all their directory records directly.

The parent receives complete paths for the unresolved directories. It
decides which names own shared files across workers and finishes their
totals. Both storage limits still count every directory and path,
including those omitted from the transfer. The parent combines the
file and directory candidates in separate heaps, then merges them for
`entries`. The monotonic `scan_ms` timer stops after the directory totals
are complete, before the final sort and JSON output. The directory
report limits apply. JSON rejects `-s`, `--lca` and invalid UTF-8 in the
root or any retained name. Use `--top` only with `--json`.

The [ranking model](../proofs/Ranked.lean) shows when discarding a row
locally preserves the best rows after a merge. It assumes a consistent
ordering and correct selection of the worst retained row. It also checks
name storage bounds and arithmetic steps in the share calculation.
The [early completion model](../proofs/EarlyTotals.lean) shows that
deferring charges for marked owners preserves every total. It assumes
parents precede children, the starting marks cover every possible
recipient and the tree stays fixed. A worker numbers retained directories
in their original order. The parent keeps the shared prefix unchanged
and shifts new IDs past earlier workers’ records. The model checks that
this preserves order and totals if each edge and starting amount transfers
correctly. [Executable tests](../tests/ldu.py) check the record format
and compare both paths with a separate walk on both Linux targets.

## Optimized profile

Use `--opt` once with `--io` to select the optional task backend. A build without the flag uses the default backend. The flag grants no additional permissions. Network and worker tasks still need their respective options.

```sh
./metal build utilities/lfind.kn --io --workers --opt -o build/lfind-opt
./metal audit build/lfind-opt
```

The [backend](../src/task_opt.s) writes some results straight to their final registers. It uses short immediates on x86-64, encodes nearby error branches directly on AArch64 and uses shorter frame accesses on both. A wrapping double may share a register with the following word operation. If an indexed operand still needs the previous value of that register, the compiler keeps a temporary.

For a read like `table[base + bytes[i]]`, the unsigned capacity check can also detect signed overflow. The byte lies between 0 and 255. A negative sum or a sum above the signed maximum would have its high bit set, placing it above any table capacity. A store has different timing. In `table[base + bytes[i]] = f()`, arithmetic overflow must trap before `f()` runs, while a destination bounds failure comes after it. The compiler keeps both checks there.

For some x86-64 reads with a final signed 8-bit literal offset, such as `table[j - 1]`, the unsigned capacity check also rejects a wrapped index. Adding or subtracting the literal changes the mathematical index by at most 128. Any signed overflow leaves the wrapped value far above every legal capacity when interpreted as unsigned. Earlier operations still have their own checks. This rule applies only to reads. See the [offset proof](../proofs/CheckedChoice.lean) and [timings](../evaluation/choice/README.md#checked-index-offsets).

See the [model](../proofs/Optimized.lean), [executable comparisons](../tests/optimized.py), [public task cases](../evaluation/conformance/README.md#task-profiles) and [size and timing results](../evaluation/distance/README.md#optimized-profile). A smaller executable may still take more time to run.

### Integer operations on x86-64

With `--opt`, signed division and remainder check for zero and use 32-bit unsigned division when both operands fit. Larger or negative values retain signed semantics. The minimum integer divided by negative one still fails for either operation.

For a positive literal divisor `d = 2^k - 1` with `2 ≤ k ≤ 31`, remainder can use a shift and a mask. Split the dividend into high and low parts at bit `k`. When the high part is below `d`, adding the two parts and subtracting `d` at most once gives the remainder. Negative or larger dividends take the full division path. For `x*c%d` with a positive literal multiplier from 2 through `d/256`, the x86-64 optimizer favors a branch for the final correction. For a reduced input the high part is smaller than the multiplier. Both correction paths still handle arbitrary signed inputs and preserve the multiplication overflow check. The [arithmetic proof](../proofs/Optimized.lean) covers this identity and the width of the sum. [Differential tests](../tests/optimized.py) exercise the emitted instructions, fallback and traps.

For signed division by a positive literal below 2^31 other than a power of two, the optimized x86-64 backend computes a reciprocal at compile time. It returns the corrected quotient directly, including for divisors such as 3 and 7. It requires the entire right operand to be a literal and keeps all checks on the dividend. See the [four program comparison](../evaluation/residues/quotient.md).

For positive signed remainder divisors below 2^31 outside the mask case that are not powers of two, the x86-64 optimizer uses one of two remainder paths. After a checked sum of locals it can try one subtraction. It accepts the candidate only when its unsigned value is below the divisor. Otherwise it divides the original signed input. For the other path it computes a reciprocal at compile time. A signed high multiply, shift and sign correction give the quotient rounded toward zero. Both paths preserve checks on the dividend.

The [arithmetic model](../proofs/LiteralRemainder.lean) proves the two identities and intermediate bounds. [Differential tests](../tests/literal_remainder.py) check the emitted code against integer arithmetic, including both signed limits. See the [five affected programs](../evaluation/choice/README.md#signed-literal-remainders) for timings and sizes.

A byte read yields 0 through 255. Adding, subtracting or multiplying by a signed 8-bit literal always fits in a signed word. The optimized x86-64 emitter can omit that one overflow check. When a checked indexed byte plus or minus such a literal is the right operand, it can keep the left value in a register. It preserves the bounds check, its error target and the enclosing operation's checks. See the [bounds proof](../proofs/ByteOffset.lean), [differential tests](../tests/byte_offset.py) and [timings](../evaluation/choice/README.md#byte-arithmetic).

### Adding two indexed words

For `a[j]+b[j-i]`, the optimized x86-64 backend can add the second word directly from memory when the indices occupy registers. The first successful access proves that `j` is nonnegative. Subtracting a signed value from it cannot underflow. Any positive overflow produces a negative word that the second unsigned capacity check rejects. The two tables can have different lengths. The sum keeps its own overflow check. A following remainder by a suitable positive constant can try the same single subtraction as a sum of locals.

The [partition loop comparison](../evaluation/residues/indexed.md) includes the [index proof](../proofs/LiteralRemainder.lean), [executable checks](../tests/literal_remainder.py) and losses to C and Go at the larger batch size.

### Argument scanning

Use `try let n=arg(1,text) else { return errno(); }` to handle a missing or oversized argument. Inside it `errno()` gives 22 for an invalid index or 7 for an argument larger than the buffer. The destination stays unchanged. An empty argument succeeds, as does an exact fit. Only the success path binds `n`, the number of bytes copied without the terminator. See the [complete task](../examples/argument.kn). Plain `arg` still stops the task on failure.

With `--opt`, tasks that use `arg` can share one scanner. It checks the index and destination range before scanning. On x86-64, SSE2 probes 16 bytes whenever the full block fits the capacity and the current 4 KiB page. At a page boundary it steps by single bytes until the next full block fits. The first matching bit identifies the terminator. AArch64 first steps to 16-byte alignment, uses a NEON minimum on full blocks, then checks the first block containing a zero byte by byte. The scalar tail checks the byte at capacity to distinguish an exact fit from an oversized argument. Only a successful scan starts a copy, using `rep movsb` on x86-64 or whole vectors and a byte tail on AArch64.

A vector probe can read up to 15 bytes past the terminator on the same readable Linux page. None of those bytes reach the destination. The native implementation assumes immutable Linux startup data and a separate writable buffer. The [Lean model](../proofs/ArgScan.lean) proves page containment, first-zero detection and what happens to the destination under its assumptions. It also checks when the x86-64 emitter can omit a zero displacement while doubling a word. It does not prove the assembled instructions implement the model.

The [adapter tests](../tests/arg_scan.py) extract the actual instruction sequences, check that each appears once in the optimized program, then exercise them with [guarded buffers](../tests/arg_scan.c). On each target, 9,204 calls cover alignments, boundaries, invalid inputs and untouched bytes. AArch64 runs under QEMU. See the [original timing and size results](../evaluation/distance/README.md#argument-scanning) and [48-program follow-up](../evaluation/arguments/README.md).

### Checked shifts and loop versioning

With `--opt`, Metal can keep loop locals in registers across `shl` on both targets. A variable left shift checks the count and reverses a shifted copy to detect overflow. On x86-64 the copy uses RDX so the sixth promoted local in RSI survives. The AArch64 sequence uses X0 through X3.

For a literal power of two with magnitude 2^k, the count n is evaluated once and compared as an unsigned word against the exclusive limit `width - k`. The width is 63 for positive signed values and 64 for unsigned or negative values. This admits the signed minimum. For example, `shl(-2,62)` succeeds and `shl(2,62)` traps. The effective count n + k is formed only after the check.

On x86-64 a rotated `i < limit` loop with a parameter limit can have a second version. The compiler recognizes up to 512 bytes of straight-line code with a single final increment, register operations and selected memory accesses. It can check the range for adjacent word accesses, a bit count and a table indexed by `base + bytes[i]` at entry. The table guard covers all 256 possible byte values. It reads no input bytes.

When a guard fails the original checked loop runs, including for an empty range or a partially accessible table. A short table can still work if every actual index fits. An invalid later access still traps after preceding effects. Calls, unfamiliar instruction sequences and changes to the induction register outside the final increment prevent this transformation.

The [Lean model](../proofs/ShiftLoops.lean) covers the shift limits, access bounds and loop equivalence assuming equal steps. It leaves instruction decoding and emission outside the proof. [Differential tests](../tests/shift_registers.py) exercise both targets and the fallback path. See the [timing and size results](../evaluation/distance/README.md#loop-checks).

### Checked SIMD

With `--opt`, a counted loop can process four adjacent words per step using SSE2 on x86-64 or NEON on AArch64. For example, this task initializes two arrays and computes a signed difference.

```metal
task {
  words x:u64[29];
  words y:u64[18];
  proc difference(n) {
    var i=1;
    while i<n { x[i]=7u; y[i]=3u; i=i+1; }
    i=1;
    var s=-9;
    while i<n { s=s+i64(x[i])-i64(y[i]); i=i+1; }
    return s;
  }
  proc main() { number(1,difference(18)); byte(1,10); return 0; }
}
```

The result is 59. Both loops process 16 elements in four groups and one element in the original checked loop. The [compiler](../src/task_vector.s) looks for a signed `i < limit` guard and a final `i=i+1`. The body can fill one or two word arrays with directly encodable constants, or update one signed sum with one or two additions or subtractions of word reads. A call, an extra statement, an index calculation or an assignment to the bound prevents the transformation. The index and accumulator must occupy distinct promoted registers.

The generated code checks the entire range against every array before writing. For a sum, doubling the initial value must fit in a signed word. The vector loop also accumulates the bitwise OR of all input words. If any upper 32 bits are set, the original scalar code restarts with the original sum and index. Otherwise each term has magnitude below 2^32. At most two terms per iteration and at most 2^29 iterations keep every intermediate sum within signed range. This preserves a trap even when a subsequent subtraction would have cancelled an overflow.

The [Lean model](../proofs/VectorLoops.lean) covers the bounds, intermediate values, modular sums and reordering. [Whole-program tests](../tests/vector.py) compare emitted instructions, source maps, output and failures against three controls on both targets. The model assumes the compiler recognized the loop correctly. It does not prove machine-code generation. The [distance benchmark](../evaluation/distance/README.md#checked-simd) measures the time and size tradeoff.

### Checked sums of arithmetic progressions

With `--opt` on x86-64, a signed loop of the form
`while i<n { s=s+i*3; i=i+1; }` can run in constant time. The compiler
checks the entire body, the two distinct registers and the overflow
branches. The multiplier must be a positive immediate. A bound may be
a parameter or an immediate of at least 32.

For `0 ≤ i < n ≤ 2147483647`, the sum of the indices is
`(i+n-1)*(n-i)/2`. The product fits a signed word and the division is
exact. The compiler checks both the scaled sum and the new accumulator
before committing either register. Since each term is nonnegative,
a successful check also covers every intermediate sum. A failed check
uses the original loop. This matters when a negative starting balance
allows the scalar calculation to succeed even though the scaled sum
alone overflows. [Lean](../proofs/Progression.lean) checks the arithmetic
model. [Executable tests](../tests/vector.py) compare the optimized and
ordinary programs, including overflow, empty ranges and extra effects.

### Interleaved modular multiplication

On x86-64, `--opt` recognizes a two-register loop such as
`while i<n { x=x*17%65535; i=i+1; }`. The multiplier must be a positive
signed 32-bit immediate and the modulus must be a literal of the form
`2^k - 1` for k from 2 through 31. The bound can be a parameter or a
signed 32-bit literal. The compiler compares the entire checked loop body,
including the overflow exits, before adding a vector path.

The vector path requires AVX2, a nonnegative counter, at least 4,096
remaining steps and a nonnegative seed below the modulus. Thirty-two lanes
start at positions 1 through 32 and advance by 32. Each vector update
retains a residue below twice the modulus. The compiler chooses the smaller
of the stride multiplier and its modular negative. Taking an even number
of strides cancels a possible sign change.

Before committing the state and counter, Metal checks all 31 adjacent
transitions in the last block using 256 bytes of charged stack space.
A failed check restarts the original loop. The scalar loop handles the
remaining zero to 63 iterations and every ineligible input. The
[arithmetic model](../proofs/VectorLoops.lean) proves the lane bounds,
last block, adjacent transitions and scalar tail. The [tests](../tests/vector.py)
also exercise fallback on CPUs without AVX2 and a deliberately damaged lane.

### Sums of greatest common divisors

On x86-64 with AVX2 and `--opt`, the compiler can evaluate 16 consecutive
greatest common divisors at once. For example, this loop sums the GCD of
each positive `i+offset` with 693.

```kn
while i<=n {
  var a=693;
  var b=i+offset;
  while b!=0 { let t=a%b; a=b; b=t; }
  total=total+a;
  i=i+1;
}
```

The compiler looks for a complete checked remainder loop, a sum, a unit
increment and a signed `<` or `<=` test. The limit is a parameter or a
signed 32-bit literal. The second operand can be the counter alone or
the counter plus a parameter. All five registers must be distinct.

The compiler tries divisors from 127 down to 2, accepting a divisor only
when it divides the remaining constant exactly and is coprime to the
quotient. If at most three pieces suffice, it stores the GCDs for each
piece over one period plus 15 words for the last possible vector load.
The product of the three lookups is the GCD for one input. For example,
693 splits into 99 and 7. An unused table contributes a factor of one.

Each AVX2 iteration contributes two products to each of eight 32-bit
sums. A product is at most 127 cubed. After at most 512 iterations,
each sum is still below 2^31. Metal widens those sums to 64 bits before
starting the next batch.

The counter must be nonnegative and the last index at most 2^31 minus 1.
The vector prefix needs at least 256 iterations and positive, representable
second operands. One to 16 original iterations finish the loop, preserving
the last writes to all registers. Since every added term is positive, a
single checked addition suffices for the prefix. If any guard or that
addition fails, execution resumes with the original state. See the
[arithmetic model](../proofs/Rotation.lean) and [tests](../tests/rotation.py).

## Native loop lowering

In a task procedure with a loop, up to ten locals can live in registers. Parameters stay in the frame. Worker launch, error handling and most I/O disable promotion for the procedure. Under `--opt`, plain `read`, `countbyte` and `sadbytes` can keep loop variables in registers. The caller saves them after all arguments have been evaluated and restores them after success. For x86-64 network tasks and after a procedure reads process arguments, Metal keeps the second bank free for the host context. A checked left shift also disables promotion in the default profile. Direct procedure calls and pure helper calls can keep their surrounding loops in registers. Procedures with six or fewer declarations need only the first six registers.

An optimized procedure reading `argc` or `arg` can use the first six registers when it contains a second loop inside a block. The classifier checks lexical depth, so two consecutive top-level loops do not qualify. Calls to `number`, `byte` and `say` can share this path. The compiler saves promoted slots after evaluating the operands and reloads them on success. An unhandled failure still traps. The second register bank stays free for the process entry stack. On x86-64 a loop header beginning with `while`, a name and `>` keeps these argument procedures on the frame path so a descending table clear can use a checked bulk store. See the [argument loop measurements](../evaluation/arguments/loops.md).

For a loop such as `while i<n { i=i+1; }`, the compiler can place the test after the body. An initial jump to the test still skips the body when the condition starts false. Each subsequent iteration uses one conditional branch. This requires a comparison of a local in the first six registers with another such local, a small signed constant or a parameter. A condition with a call or short-circuit operator keeps its original evaluation path. The debugger retains the source row for loop entry.

Both targets can load an indexed word directly into the second operand register. Metal keeps the first bounds check, even if it moves the load, and checks bit 63 for a conversion from `u64` to `i64`. The left operand executes first. If the read or conversion fails, the consuming arithmetic operation never runs.

For division by a constant power of two, an unsigned quotient uses a shift and the remainder uses the low bits. Signed division rounds toward zero. For example, `-77/8` evaluates to `-9` and `-77%8` to `-5`. For a negative dividend, Metal adds the divisor's magnitude minus one before shifting and subtracts that adjustment from the masked remainder. A negative divisor reverses the quotient's sign. Zero and signed `-1` retain the ordinary division checks, including the overflow check on remainder. See the [arithmetic and control flow model](../proofs/Rotation.lean) and [backend tests](../tests/rotation.py).

For a direct call, Metal evaluates the arguments first, including any nested calls. The caller saves the allocated register slots in its private frame immediately before calling and reloads them before discarding the arguments. The callee can overwrite the entire register bank. The result travels in a separate register. The first ten slots already have frame space, so the save area adds no bytes to the stack budget. See the [caller model](../proofs/CallRegisters.lean) and [instruction tests](../tests/call_registers.py).

The compiler scans tokens before emitting code and records the last identifier position in each of 256 hash buckets. A collision can delay reuse. After the first ten slots, a declaration can take an older slot once its initializer has finished, the scanner has passed the older name's last position and the new block is at the same or a shallower depth. This keeps an inner loop from overwriting an outer value needed on the next iteration. If no register qualifies, the local stays in the frame. The compiler still charges each local to the stack budget.

On x86-64, a checked byte load or indexed word operation can use the index register directly. For a sequence of simple u64 register operations the compiler can accumulate in the destination when later operands do not read its old value. See the [model](../proofs/RegisterReuse.lean) and [checks against frame and write-through builds](../tests/register_reuse.py).

For a direct signed index in one of the first six slots, a checked read or store can establish the bound for another read or store on the same straight-line path. The next array must be at least as large. Reassigning the index invalidates its bound. An `if` without an `else` whose emitted body is one local assignment preserves entry bounds for other locals. The assigned slot loses its bound on both outcomes. Other block boundaries, match arms and short-circuit joins discard cached bounds. A store evaluates its right-hand side before checking the destination index. If that expression prints and the store fails, the output remains visible. A byte store still checks its value.

After a successful index check, the compiler knows the index is nonnegative and less than the 512 MiB storage limit. Incrementing or decrementing that signed index by one fits. The updated value needs another check before the next access. Without a bound the single-step instruction keeps its overflow branch.

On x86-64, consecutive unsigned right shifts by the same immutable argument can share a count check on one path. The first shift checks the entire 64-bit count, including negative values. For a register source and a count in the frame, `bit(shr(word,n),1u)` can read a single bit directly. See the [guard and invalidation tests](../tests/indices.py).

For a single guarded assignment such as `if x<y { y=x+1; }`, the strict comparison ensures a selected increment fits. The compiler can select the original value when the condition is false. A counter update such as `if x<y { hits=hits+1; }` still checks overflow. Both forms evaluate the condition with the usual short-circuit rules. A source breakpoint on the conditional assignment can fire on a false condition because the replacement instructions also write back the unchanged value.

See the [arithmetic model and its limits](verification.md), [CPU operations](../evaluation/micro/candidate.md) and [distance measurements](../evaluation/distance/README.md).

## Native development evidence

[Run 49010276730](https://github.com/ParkerrDev/metal-lang/actions/runs/49010276730) exercised all four utilities on Linux x86-64 and ARM64 at revision `1df5bba`. [Per-target reports](../evaluation/evidence/native-cli-49010276730) contain program hashes, focused checks, dynamic library information and public search recipes. Each target ran 506 focused utility checks, three deadline scenarios and four TLS controls. The workflow used shared machines.

[Local x86-64 receipts](../evaluation/evidence/cli-public-v1) cover all 170 public CLI recipes. The network fixtures used disposable test certificates. These developer runs have no acceptance authority. They do not resolve the withheld tests, source proofs, M0 freeze or dedicated hardware gates.

## Opaque bearer input

A `task net` may declare one `secret access;` among its globals. This names a one-use input capability. It has no address, size, frame location, display conversion or readable task value. The compiler rejects indexing it, copying it, branching on it, using it as a scalar, assigning to it, passing it to a procedure or using an ordinary buffer operation. Editor output describes the declaration only.

The sole consuming form is `try bearer(access,request,pos) else { return errno(); }`. The second argument must be a byte buffer. The third counts the prepared bytes ending in CRLF and the literal field prefix `Authorization: Bearer ` with its final space. The host checks the buffer extent before inspection. It requires the initial verified TLS connection, no previous ordinary stream read or write and no previous release attempt. It returns a checked error on misuse, invalid input or a failed transfer. Operation 11 is private to this form. Ordinary `net` calls cannot select it. The [working example](../utilities/lfetch.kn) supplies the approved origin and builds the request. See [bearer input](network.md#bearer-input) for behavior.

The protected value begins at the host read. Use an exclusive input stream with no aliases, an approved destination and trusted roots. Arbitrary network programs still have general file access before designation and control over their request bytes. The host does not parse a complete alternative HTTP client. It cannot prevent a peer reflecting a credential, or protect data intentionally passed to another program. The [x86-64](../native/net/host-x86_64.s) and [AArch64](../native/net/host-aarch64.s) adapters overwrite their 1,032-byte token scratch space before returning from a read attempt, including error paths. This makes no promise about signals, forced termination, registers, TLS copies, kernel buffers, swap, dumps or timing.

## Optimized stream objects for Linux

The optional object backend targets repeated calls to statically linked
stream tasks. Build on x86-64 Linux with Python 3, Clang 21 and the normal
cross toolchain. It is available from the source tree.

```sh
make stream-object SOURCE=example.metl TARGET=x86_64 OUTPUT=example.o
cc -O3 -fPIC -c native/aot/guard.c -o guard.o
make stream-object-test
```

Link both objects with the host and libm. Each stream gets its own aligned,
zeroed allocation of `metallang_storage` bytes. Use the ten-word header of
the [stream ABI](../native/stream/bridge.S) and disjoint input and output
slices. Call `int metallang_stream(void *arena)`. The host owns all three
allocations. Preserve the arena between calls and discard it on a fault.
The internal layout is private to the object and cannot be exchanged with
a portable module. The host must verify the object it links. These are
native ELF objects and the portable module CRC does not apply.

For AArch64 use `TARGET=aarch64` and build the guard on the target.
For x86-64 optionally link a second object built with
`TARGET=x86_64-avx2` and compile the guard with `-DMETALLANG_AVX2`. It dispatches
on CPU and OS support and falls back to the baseline object. Both objects
must be built from the same source and compiler.

The regular compiler first validates the stream task. The backend lowers
the same bytes through a C intermediate into LLVM with contraction disabled.
It sequences effects, preserves short circuit evaluation, checks bounds,
conversions and integer overflow, and splits statically disjoint byte buffers
from scalar and word storage. Place `// @vectorize` immediately above a
`while i<n` loop with named operands to request four lanes (eight with
AVX2). LLVM still checks dependencies and can keep a loop scalar. Other
backends see an ordinary comment.

The subset supports numeric globals and locals, fixed arrays, earlier
procedures, control flow, scalar arithmetic, comparisons, shifts, bitwise
operations, floating conversions, square roots, bit encodings, byte and
32-bit accesses, reads from stream 0 and writes to stream 1. Unsupported
constructs fail the object build. Use the standard stream compiler for other
tasks. The object backend and its Clang toolchain are outside the existing
machine-code proofs.
