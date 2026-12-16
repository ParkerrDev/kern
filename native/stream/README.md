# Bounded stream tasks

A stream task reads binary standard input, computes a result and writes binary standard output. The same Metal module runs under three operating systems for a given CPU. The compiler and linker run on x86-64 Linux. The resulting executable needs no Python, compiler, graphics server or Metal installation.

## Build

Use GNU Make, binutils, Python 3.11 or later, Clang and the LLVM tools `ld.lld`, `ld64.lld`, `lld-link` and `llvm-dlltool`. Start with the [copy task](../../docs/tasks.md) saved as `copy.kn`.

```sh
make cross
python3 -B -m native.stream.build copy.kn --target x86_64-linux -o build/copy
build/copy < docs/transforms.krs | cmp - docs/transforms.krs
python3 -B -m rune.paint.build --target aarch64-windows -o build/paint.exe
python3 -B -m rune.paint.build --target aarch64-macos -o build/paint
```

| Target suffix | CPU prefixes | Host |
| --- | --- | --- |
| `-linux` | `x86_64`, `aarch64` | Static ELF with Linux system calls |
| `-macos` | `x86_64`, `aarch64` | Mach-O, macOS 11 deployment target, libSystem, ad hoc signature |
| `-windows` | `x86_64`, `aarch64` | PE32+ console application using kernel32 |

## Contract

By default, the [host](host.c) buffers input through EOF. The default limits are 16 MiB of input and 64 MiB of output. Use `--input-limit` and `--output-limit` to change either capacity in bytes, from zero through 536,870,912. These are separate from the task's own zero-initialized storage. The loader reserves all three regions. Physical memory use depends on the host and on pages touched.

A read on descriptor 0 can return fewer bytes than requested. At EOF it returns zero. A write on descriptor 1 must fit completely in the remaining output space. Both operations check the entire requested task slice first. A failed transfer leaves both stream cursors unchanged. A caught read reports `errno()` 22 for an invalid slice or 9 for an unsupported descriptor. The slice check runs first. Writes cannot be caught. Insufficient space faults the task. Use session mode for a sequence of requests and replies.

Returning zero publishes the buffered bytes. Status 1 through 255 discards the output. A checked task fault, invalid return status, excessive input or host I/O error returns 2. A module checksum mismatch returns 65. An OS error during the final write can leave a prefix on the destination. Task execution time is unbounded.

Native streams accept procedures, task storage, immutable data, arithmetic, `copybytes`, [checked byte comparisons and searches](#checked-byte-slices), `read`, `write` and [checked pure helpers](../../docs/tasks.md). They exclude `keep`, `watch`, argument and file access, signal handling, networking, worker pools, raw instructions and optimized task lowering. Only [chunked native streams](#text-and-numbers) accept decimal and byte output through the bridge. Verification of [pure desktop modules](../desktop) remains a separate path.

## Checking a stream without publishing it

Use `./metal-cross check utilities/stream_fields.kn --target aarch64 --io --stream`
to check a native stream. The compiler checks the same operations and
finishes the in-memory image, including immutable tables and checksum.
It writes no module. Use `build` and `-o` to save the result.

The [portable field processor](../../docs/fields.md#a-portable-field-processor)
uses `findbyte` with and without a skip count, `rfindbyte`, `countbyte`,
`parse64` and `putnum`. The [assembly compiler](../../src/task_native.s)
now shares those checked helpers with standalone tasks. The two forms
of `putnum` write signed or unsigned digits into a writable buffer.
They cannot write to a descriptor. Use `write` to publish buffered bytes.
A handler can catch syntax and overflow from `parse64`. Invalid slices
still fault the task, even with a handler.

## Checked byte slices

Native stream tasks can call `findbytes`, `cmpbytes` and `sadbytes` with
two buffers or with the [same buffer's prefix](../../docs/tasks.md#comparing-with-a-prefix).
For example, after reading at least one byte,
`cmpbytes.prefix(data,1,n-1)` compares every byte after the first with
its predecessor, in order. The first difference determines the sign.
`sadbytes.prefix(data,1,n-1)` sums all the absolute differences instead.

The [compiler](../../src/task_native.s) uses the same read-only slice
helpers as a standalone task. Both ranges are checked against declared
capacities. Use the actual length returned by `read` to keep the
operation inside the input. A bad range stops execution with status 2.
These calls require no additional host services.

The [linked tests](../../tests/stream_abi.py) compare full and short
modules byte for byte and run the assembled entry points in Unicorn
for Linux, macOS and Windows on x86-64 and AArch64. On each of the six
targets, seven valid inputs produced the expected search offset, order
and sum. An empty input made the length negative. It and six other
invalid slices returned status 2. The checks also cover preserved
registers, stack restoration, cursor movement and untouched memory
around the buffers.

The [Linux host tests](../../tests/stream.py) send 88 inputs per CPU,
including late mismatches and lengths through 8,193 bytes. Each input
repeats the operations eight times. x86-64 ran natively and AArch64
ran under QEMU. These local checks are unscored. The macOS and Windows
tests emulate the linked instructions and do not exercise the host OS.

## Chunked input

Use `--chunks` for a single request whose total input may exceed 512 MiB.
The host keeps a bounded input block and retains task state across calls.
The whole response must fit the output limit. The following example
counts LF bytes and writes a little-endian 64-bit result.

```sh
make -j1 cross
./metal-cross check examples/linecount.kn --io --stream --chunks --target x86_64
python3 -B -m native.stream.build examples/linecount.kn --target x86_64-linux --chunks -o build/lines
printf 'a\nb\nc' | build/lines | od -An -tu8
```

Use an explicit CPU target when calling the compiler. Define one of the
following procedures and a final `proc main()`. Both return an i64 status.

* In `proc chunk()`, read descriptor 0 until it returns zero for this
  block. Leaving unread input on success makes the host return 2.
* In `proc chunk(n)`, declare `buf input[N]`. The entry copies the
  entire block into the first `n` bytes and checks the transfer before
  calling the procedure. Later reads see EOF. Bytes beyond `n` may
  still hold data from earlier calls.

The [host](host.c) fills each block across short reads. The block size
is `--input-limit` (1 through 536,870,912, default 16 MiB), capped at
`N` for direct input. A partial final block still calls `chunk`.
At EOF the host calls `main` once, including on empty input. The host
resets the input cursor before each call. The output cursor advances
across calls. A nonzero result or fault discards all buffered output,
including earlier blocks. Publication starts only after a successful
`main`. An OS write error at that point can leave a prefix visible.
Use `--session` separately for independent length-prefixed replies.

The [compiler](../../src/task_native.s) places both entry paths inside
the same floating point wrapper. The bridge checks the module CRC on
every call. The [Lean model](../../proofs/Stream.lean) checks short
read bounds, the direct read, cumulative publication and discard on
failure. It assumes valid host memory and correct adapter execution.
[Process tests](../../tests/stream.py) exercise both Linux CPUs.
[Linked tests](../../tests/stream_abi.py) exercise both entry forms on
all six targets, including a corrupted length equal to a read error.
These tests emulate the bridge and module, leaving Windows and macOS
host execution open. See the [field replay](../../docs/fields.md#checking-the-results)
for a 1,132,000,000-byte request and the differences from Wasm output.

## Text and numbers

[Normalize](../../examples/normalize.kn) converts CRLF to LF and keeps a
lone CR, even at EOF. The [UTF-8 validator](../../examples/utf8.kn) carries
up to three bytes across reads. Both examples build unchanged as native
and Wasm chunks. Try a split between CR and LF on Linux.

```sh
make -j1 cross
python3 -B -m native.stream.build examples/normalize.kn --target x86_64-linux --chunks --input-limit 2 -o build/normalize
printf 'a\r\nb\r' | build/normalize | od -An -tx1
# 61 0a 62 0d
python3 -B tests/stream_text.py
python3 -B tests/stream_chunk_proofs.py
```

Both native stream formats accept `utf8`, `sum64` and `wrap_sum64`.
The first returns the absolute end of the valid prefix. The sums consume
little-endian words and require a byte count divisible by eight. A bad
slice faults even inside a handler. A signed partial sum outside i64
raises error 75, even if later words would cancel it. The wrapping sum
returns the low 64 bits.

Native chunks also accept `byte(1,x)` and `number(1,x)`. The
[compiler](../../src/task_native.s) checks the byte range or formats the
signed or unsigned decimal in private stack space. Each call uses one
checked bridge write. An unsupported descriptor, a byte outside 0 to
255 or a short output buffer faults the task. Invalid UTF-8 makes the
example return 1. Its diagnostic offset is discarded along with the
rest of the response. A Wasm pipe can publish earlier successful steps.

The [comparison](../../tests/stream_text.py) checks 69,254 records per
target against Python, including every two-byte string. It also checks
the examples at five block sizes and rejects a response that overflows
at EOF. It uses Linux x86-64, AArch64 under QEMU and scalar and SIMD
Wasm in Node, buffering each response until success. The [linked
tests](../../tests/stream_abi.py) check the private cursor, saved registers
and guard bytes on all six emulated desktop targets.

The [Lean model](../../proofs/Stream.lean) bounds the decimal width,
checks byte truncation and models the write decision. The [replay](../../tests/stream_chunk_proofs.py)
checks the linked transfer callbacks for both examples. These checks
assume the formatter implements the modeled representation. They leave
the formatter instructions and actual Windows and macOS hosts open.
Local results are unscored. With the same local `make cross` build,
GNU `size` reported 341,530 text bytes for `metal-cross`, up 354 from
[4331de76](https://github.com/ParkerrDev/metal-lang/commit/4331de76ff87e9b60d4cdcde7380d99d05914e12).

## Persistent sessions

Build with `--session` to keep one process alive across requests, as in [animation playback](../../rune/transport). Send the payload size as a little-endian unsigned 32-bit integer followed by exactly that many bytes. Read a reply in the same format before sending another request. Empty messages are valid. The input and output limits apply to each payload, excluding the four-byte prefix.

The first request starts with zeroed task storage. Successful requests retain that storage and reset both stream cursors. A task can therefore observe its own earlier data. Use a fresh process for independent sessions. EOF between requests exits successfully. A short prefix, incomplete request or oversized input exits with status 2. A failed task ends the session without publishing its reply. Replies already sent remain valid.

## Module and host boundary

```sh
./metal-cross build copy.kn --target aarch64 --io --stream -o build/copy.ksm
./metal-cross audit build/copy.ksm
```

The [builder](build.py) compiles trusted source, audits the generated module and checks that its bytes occur exactly once in the final executable. KSM1 and KSC1 files contain native instructions. KSC1 selects chunked
input and uses the same header layout with magic `KSC1`. A four-byte
little-endian word immediately before the eight-byte trailer records
the direct input capacity, or zero for `chunk()`. The checksum covers
this word. The entry must precede it.

A matching CRC detects accidental damage within its coverage. It establishes neither authenticity nor safe behavior of arbitrary files.

| Byte offset | Little-endian field |
| --- | --- |
| 0 | Four bytes `KSM1` |
| 4 | 32-bit machine ID, 62 or 183 |
| 8 | 32-bit task storage size including 80 reserved bytes |
| 12 | 32-bit entry offset |
| 16 | 64-bit file length |
| 24 | 64-bit compiler stack budget, at most 1 MiB |
| 32 | Position-independent code and immutable tables |
| Final 8 | Four bytes `KRN1` followed by CRC-32C over all preceding bytes |

The [bridge](bridge.S) checks the embedded module before entering it. The first four storage words hold the stack recovery point and the fault, read and write entry addresses. The next six words describe the input and output regions as pointer, limit and cursor triples. Compiled user storage starts at byte 80. Both normal and fault returns restore the saved host stack, nonvolatile registers and floating-point controls. The bridge assumes disjoint regions with trustworthy sizes and valid addresses. The command-line host allocates fresh storage per process. An embedding such as [Todo](../../rune/todo/app) can retain the same arena across successful calls to the same module. Start with a zeroed allocation, replace both stream descriptors and reset both cursors before each call. Discard state on failure. A failed task may already have changed its private data.

The [checksum routine](../module_crc.inc) is shared with the desktop bridge. The command-line host uses the portable implementation. Todo enables CPU instructions when supported and checks the full module on every entry. This check covers the embedded bytes. It does not authenticate the host or protect mutable storage.

## Check a compiled bridge

The [independent checker](../../tools/stream_replay.py) reads an ELF or Mach-O bridge object or a Windows PE executable and its embedded KSM1 module. With Python, Z3 and Lean on PATH, run it on a built kit. The query directory must be new.

```sh
python3 -B -m tools.stream_replay build/todo-app/x86_64-linux/module.ksm build/todo-app/x86_64-linux/bridge.o --system linux --queries build/stream-queries
```

For a Windows kit supply `Todo.exe` and `--system windows`. A macOS kit uses `bridge.o` and `--system macos`. The checker reads at most 1 MiB of module data and 32 MiB of host data. It verifies the registered read and write routines and the bridge call to the entry recorded in the module. The [checker](../../docs/program-replay.md#checking-the-native-stream-bridge) follows the saved registers, CPU feature selection and CRC-32C loops from the first instruction. Lean proves detection of any change within one span of at most 32 bits of a valid fixed-length module, including the checksum. The model trusts CPU capability reports and instruction semantics. Program behavior, linking and OS I/O require separate evidence.

## Reproduce the checks

```sh
make stream-test
python3 -B -m rune.paint.kits
python3 -B build/paint-kits/x86_64-linux/replay.py
python3 -B build/paint-kits/aarch64-linux/replay.py --qemu
```

The test target requires Lean 4, Unicorn for Python, LLVM and `qemu-aarch64-static`. It exercises process I/O and rejection behavior on Linux, runs the linked bridge under emulation for all six targets and checks the [Lean arithmetic model](../../proofs/Stream.lean). The model assumes valid host mappings and calling conventions. The [loop proof](../../proofs/StreamNative.lean) covers byte copies and 16-byte pairs with a scalar tail on disjoint ranges. The [native workflow](../../.github/workflows/paint.yml) runs the same [paint fixtures](../../rune/paint/frames.json) on each target without a display.
