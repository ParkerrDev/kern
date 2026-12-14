# Linux task file-change ABI

Copy the half-open text range `[files_begin, files_end)` as a unit. It
starts with eight little-endian signed 32-bit offsets relative to
`files_begin`. Call entry `i` at `files_begin + offset[i]`. The blob uses
base integer instructions and direct Linux syscalls. It has no relocations.
Only x86-64 exists. The AArch64 compiler rejects these operations with E09.

Use the [task calling convention](abi.md). The sixth argument is r9. All
calls return a signed 64-bit result. A negative result is a Linux errno
with its sign reversed. Every call except seek retries EINTR. Allow 8,256
bytes of stack below the entry stack pointer for two terminated paths and
the saved arguments of rename.

| Index | Arguments | Result |
| --- | --- | --- |
| 0 | create(base, capacity, length, how, perm) | New descriptor open for reading and writing. |
| 1 | seek(fd, offset, whence) | The new offset from the start of the file. |
| 2 | sync(fd) | Zero after `fsync`. |
| 3 | lock(fd, how) | Zero after `flock`. |
| 4 | resize(fd, size) | Zero after `ftruncate`. |
| 5 | rename(fromBase, fromCapacity, fromLength, toBase, toCapacity, toLength) | Zero after `renameat2` with no flags. |
| 6 | unlink(base, capacity, length) | Zero after `unlinkat` with no flags. |
| 7 | mkdir(base, capacity, length, perm) | Zero after `mkdirat`. |

## Paths

Each path is the first `length` bytes of a caller-owned buffer. Reject a
null base, a negative capacity, a length of zero or less, a length beyond
the capacity, a wrapping range and an embedded NUL with EINVAL. A length
above 4,095 returns ENAMETOOLONG. The adapter terminates a private copy on
its stack and leaves the input untouched. Relative paths resolve from the
working directory. The kernel still applies its own limits, such as 255
bytes for one component.

## Create

The low two bits of `how` choose the creation policy:

| Bits | Policy | Linux flags added |
| --- | --- | --- |
| 0 | The file must exist | none |
| 1 | Create it when missing | O_CREAT |
| 2 | Create a new file only, EEXIST otherwise | O_CREAT, O_EXCL |
| 3 | Create it or empty it | O_CREAT, O_TRUNC |

Adding 4 sets O_APPEND, so every write goes to the end of the file. Values
outside 0 through 7 return EINVAL. Every descriptor opens with O_RDWR,
O_CLOEXEC and O_NOFOLLOW, so a final symbolic link fails with ELOOP and a
directory fails with EISDIR. `perm` must be 0 through 511 (0o777) and
applies only to a new file, after the process umask. Other values return
EINVAL before any lookup.

## Descriptors

Descriptor values outside 0 through 2,147,483,647 return EBADF before the
other arguments are checked. Then:

- seek accepts `whence` 0 (from the start), 1 (from the current offset) and
  2 (from the end). Other values return EINVAL. Linux rejects a negative
  result with EINVAL.
- lock accepts `how` 0 (release), 1 (shared) and 2 (exclusive), plus 4 to
  fail with EAGAIN (11) instead of waiting. 3, 7 and values outside 0
  through 6 return EINVAL. Locks are advisory, cover the whole file and
  belong to the open file description, so two descriptors from separate
  create calls conflict even in one process. Closing the last descriptor
  of a description releases its lock. A waiting lock can wait forever.
- resize rejects a negative size with EINVAL. The descriptor must be open
  for writing.
- sync flushes file data and metadata. A descriptor from `dir` syncs the
  directory's entries, which makes a completed rename or create durable.

## Durability

A crash-safe replacement writes a temporary file in the same directory,
syncs it, closes it, renames it over the target and then syncs the
directory. After a crash the target holds either the old or the new
contents. Rename replaces an existing target in one step only within one
filesystem. Across filesystems it returns EXDEV. The adapter makes no claim
about storage that acknowledges a flush it has not performed.

## Reproduction

Run `python3 -B tests/task_files.py` on Linux x86-64, or `make files-test`.
It runs fixed and random scripts of all eight operations, plus open, read,
write and close, through [a probe task](../../tests/files/probe.kn) and
through Python's os module in two fresh directories. Results, error numbers
and the final directory trees, including modes, must match. It also checks
the build policy, AArch64 rejection and [examples/save.kn](../../examples/save.kn).
The tests do not cut power, inject EINTR or race other processes.
