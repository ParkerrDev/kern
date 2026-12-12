# Linux task I/O ABI

Copy the entire half-open range `[io_begin, io_end)` from the assembled text
section. Its first 36 bytes form a table of nine little-endian signed 32-bit
offsets. For index `i`, load the offset at `io_begin + 4*i` and add it to
`io_begin` to get the call address. Keep the table and code together in
readable executable memory. Align the AArch64 copy to four bytes. These
helpers use the base integer ISA, direct Linux syscalls, and no relocations.

| Target | Arguments in order | Result | Original Linux entry SP | Preserved |
| --- | --- | --- | --- | --- |
| x86-64 | rdi, rsi, rdx, rcx, r8 | rax | r14 | rbx, rbp, r12 through r15, rsp |
| AArch64 | x0 through x4 | x0 | x27 | x18 through x30, sp |

Use signed 64-bit scalar arguments and results. A base is a raw address.
Treat other integer registers and condition flags as volatile. Neither
target touches floating-point or vector registers. On ARM use a 16-byte aligned
stack at the call site. The x86 helpers need only word alignment. Allow 4,096 bytes below the callee entry stack
pointer for temporary data, plus the x86 return address pushed by the
caller. Preserve the original argc, argv pointers and argument bytes for
the life of the task.

| Index | Call | Success and effects |
| --- | --- | --- |
| 0 | argc() | Return argc including the program name. |
| 1 | arg(index, base, capacity) | Copy raw argument bytes without the terminator and return the byte count. Empty arguments and exact fits succeed. |
| 2 | open(base, capacity, length) | Open the first length bytes as a path, relative to the current working directory for relative paths. Return a read-only descriptor with close-on-exec set. |
| 3 | read(fd, base, capacity, offset, length) | Read at most length bytes into the slice. Return the actual count, possibly short or zero. |
| 4 | write(fd, base, capacity, offset, length) | Write the slice to the descriptor and return length on full success. |
| 5 | close(fd) | Consume the descriptor with one close attempt. Return zero on success. |
| 6 | number(fd, value) | Write signed decimal, including the full signed 64-bit minimum, without a newline. Return the byte count. |
| 7 | byte(fd, value) | Write one raw byte and return one. |
| 8 | ignorepipe() | Install process-wide SIG_IGN for SIGPIPE. Return zero on success. |

Call ignorepipe before output and check its result so that a broken pipe
can be handled as a write error. A negative result means a Linux errno
with its sign reversed. The caller must handle it. An error from write,
number or byte can follow a successful prefix, so replaying the entire
operation may duplicate output. No call guarantees durable storage.

## Boundary checks

- Capacities, offsets and lengths must be nonnegative. Reject address wrap,
  offset greater than capacity, or length greater than capacity minus offset
  with EINVAL. A zero-length slice at the end is valid. Read and write
  still call the kernel for an empty slice, which can report an error.
- An invalid argument index returns EINVAL. An oversized argument returns
  E2BIG without changing the destination. Path lengths must fit the buffer.
  Empty paths and embedded NUL bytes return EINVAL. Paths longer than 4,095
  bytes return ENAMETOOLONG. Open copies the path to the stack and adds a
  terminator there, leaving the source untouched.
- Reject byte values outside 0 through 255 with EINVAL. Reject descriptors
  outside 0 through 2,147,483,647 with EBADF before kernel truncation.
- Retry open, read and write on EINTR. Continue short writes until the
  entire slice is written or an error occurs. Zero progress on a nonempty
  write returns EIO. Close is attempted once because Linux may already have
  released the descriptor after an error.

The compiler and caller must supply a live buffer with a truthful capacity,
read permission for inputs, exclusive write permission for outputs and no
overlap with argv or the callee stack. The helper checks arithmetic only.
An arbitrary address can still fault. The caller must track descriptor
ownership and initialized bytes. Open can follow symlinks and access any
path allowed by the process. These helpers provide no filesystem sandbox,
deadlines, or concurrency protocol.

## Reproduction

Run `python3 tests/task_io.py` on Linux. Select one target with
`--target x86_64` or `--target aarch64`. The controls need Python 3,
GNU readelf, LLVM objcopy, LLVM MC and LLD for AArch64 or cross assembly,
and GNU as and ld for native x86-64. Cross execution requires the matching
QEMU user-mode binary. Each control uses a temporary directory.

The probe checks object relocations and table bounds, copies the extracted
bytes into a standalone executable, calls all nine entries, and compares
status and raw output. Controls include a 4,095-byte path, arbitrary
filename bytes, close-on-exec, descriptor truncation, overflowing slices,
integer limits, a broken pipe and a real short write followed by EAGAIN.
It does not inject EINTR or a zero-progress kernel write. Emulation provides
functional feedback only. The controls do not prove memory safety or the
correctness of the compiled calling code.
