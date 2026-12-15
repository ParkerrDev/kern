# Linux task filesystem ABI

Copy the half-open text range `[fs_begin, fs_end)` as a unit. It starts
with nine little-endian signed 32-bit offsets relative to `fs_begin`.
Call entry `i` at `fs_begin + offset[i]`. The AArch64 table must be
four-byte aligned. Both blobs use base integer instructions and direct
Linux syscalls. They have no relocations.

Use the [task calling convention](abi.md). Arguments six and seven use
r9 and r10 on x86-64 or x5 and x6 on AArch64. Allow 4,352 bytes of stack
below the callee's entry stack pointer for a temporary terminated path
and a statx record. The x86-64 call instruction also pushes a return address. All ten calls
return a signed 64-bit result, retry EINTR, and report errors as negative
Linux errno values.

| Index | Arguments | Result |
| --- | --- | --- |
| 0 | dir(base, capacity, length, follow) | Directory descriptor opened for reading with close-on-exec set. The caller owns it and must close it. |
| 1 | entries(fd, base, capacity) | Count of raw getdents64 bytes written, zero at directory EOF. |
| 2 | meta(base, capacity, length, follow, wordsBase, wordCount) | Zero after writing ten little-endian 64-bit words. |
| 3 | target(base, capacity, length, outBase, outCapacity) | Number of link target bytes written without a terminator. |
| 4 | dirmeta(fd, wordsBase, wordCount) | Zero after a descriptor-relative dot lookup and ten metadata writes. |
| 5 | childdir(fd, base, capacity, offset, length) | New read-only directory descriptor with close-on-exec and no-follow. |
| 6 | childmeta(fd, base, capacity, offset, length, wordsBase, wordCount) | Zero after writing the ten metadata words for one child without following a final link. |
| 7 | diskmeta(base, capacity, length, follow, wordsBase, wordCount) | Zero after writing seven words for a path. |
| 8 | childdisk(fd, base, capacity, offset, length, wordsBase, wordCount) | Zero after writing seven words for one child without following a final link. |
| Separate | searchdir(fd, base, capacity, offset, length) | Read-only child directory descriptor with close-on-exec after resolving a dot inside it. |

## Paths and links

For childdir, searchdir, childmeta and childdisk, the path starts at `offset` and spans `length` bytes inside the buffer. Reject negative offsets, offsets beyond capacity, a length beyond the remaining bytes, slash, NUL, dot and double dot with EINVAL. The lookup starts at the supplied descriptor. For childdir the final component must be a directory and cannot be a symbolic link. The caller owns the returned descriptor. For childmeta the output must hold at least ten words and cannot overlap the selected name. The lookup returns metadata for the child itself, including a symlink. Failures leave the destination untouched.

The compiler emits `searchdir` separately from the nine-entry table. It uses the same calling convention. It appends `/.` in its private path buffer. The selected name can contain at most 4,093 bytes. Resolving the dot requires search access to the child in addition to the read permission needed to open it. The [openat2](https://man7.org/linux/man-pages/man2/openat2.2.html) call uses `RESOLVE_NO_SYMLINKS` for the entire lookup because the child name is now an intermediate component. Its 24-byte `open_how` sets `O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW`, zero mode and resolve flags 4. On a kernel without this call the error is ENOSYS. Callers can explicitly use `childdir` followed by `dirmeta` and close the descriptor on failure. A plain open of `name/.` with just `O_NOFOLLOW` would follow a symbolic link in `name`.

For dir, meta and target each path is the first `length` bytes of a caller-owned buffer. Paths may
contain arbitrary nonzero bytes. The adapters reject empty paths, embedded
NUL, negative lengths or capacities and lengths beyond capacity with
EINVAL. A path longer than 4,095 bytes returns ENAMETOOLONG. The adapters
terminate a private copy and leave the input untouched.

Relative paths resolve from the process working directory. A follow value
of 0 requests O_NOFOLLOW for dir or AT_SYMLINK_NOFOLLOW for meta. A value
of 1 allows following the final symlink. Other values return EINVAL. The
[Linux AArch64 flag definitions](https://github.com/torvalds/linux/blob/master/arch/arm64/include/uapi/asm/fcntl.h)
differ from x86-64. Both targets set O_DIRECTORY and O_CLOEXEC.

Intermediate symlinks can still be followed. A trailing slash invokes
Linux directory resolution. Paths can change between calls. These adapters
do not establish a confined filesystem root or prevent lookup races.

For target, reserve at least one more byte than the longest acceptable link
target. A full buffer is indistinguishable from truncation with readlinkat.
The adapter returns ENAMETOOLONG in either case. A prefix may already be
present. Discard it and retry with a larger buffer if policy permits.
A dangling link can still be read.

## Directory records

Use only the returned byte count. Check every record boundary before
loading fields. Linux dirent64 has a 64-bit inode at byte 0, a 64-bit
directory position cookie at 8, a 16-bit record size at 16, an 8-bit type
at 18 and a NUL-terminated name starting at 19. Integers are little-endian.
Require enough room for the fixed fields, an in-record terminator and a
nonempty name. Advance by the record size and ignore any padding. A type
of DT_UNKNOWN requires a separate lookup if the caller needs the type.
The [dirrecord reader](codecs.md#dirrecordpacket-position-limit) validates one record and identifies dot entries. Sorting and recursion remain with the caller.

## Metadata

Both meta and dirmeta request STATX_BASIC_STATS. The latter uses `statx(fd, ".", AT_SYMLINK_NOFOLLOW, ...)`, which requires search permission on the directory. It does not consume directory stream records. A renamed directory still refers to the opened object. A successful syscall with missing
type, mode, link count, owner, group, size, inode or modification time
returns ENODATA. The caller's output is updated only after these checks.
No fallback is attempted if the kernel lacks statx.

| Word | Value |
| --- | --- |
| 0 | stx_mode including file type |
| 1 | stx_nlink |
| 2 | stx_uid |
| 3 | stx_gid |
| 4 | stx_size in bytes |
| 5 | stx_mtime seconds since Unix epoch, signed |
| 6 | stx_ino |
| 7 | stx_dev_major of the containing filesystem |
| 8 | stx_dev_minor of the containing filesystem |
| 9 | stx_mtime nanoseconds within the second |

Narrow fields are zero-extended. The size and inode words preserve all 64
bits, so a signed interpretation can be negative for a high-bit inode.
Compare identities using the device pair and all inode bits.

### Allocation and identity

`diskmeta` and `childdisk` request mask `0x707` (type, mode, link count,
inode, size and allocated blocks) and require every bit before writing.
The seven words in order are mode, link count, apparent bytes, number
of 512-byte blocks, inode, filesystem device major and device minor.
All 64 bits of the inode, size and block count are retained. A missing
field returns ENODATA. Missing blocks must never be read as zero.
The ten-word operations keep their original ordering and write extent.

## Memory and error boundaries

- Reject null bases, wrapping ranges and output ranges overlapping the
  path bytes with EINVAL. The caller must supply truthful capacities and
  live, readable paths and exclusive writable output storage disjoint from
  the callee stack. Address arithmetic checks cannot establish mapping or
  ownership of arbitrary pointers.
- Byte output capacities for entries and target are 1 through 2,147,483,647.
  For meta, dirmeta and childmeta, wordCount must be at least 10. For diskmeta
  and childdisk it must be at least 7. The byte extent must fit a signed 64-bit integer. Invalid capacities return EINVAL.
- Descriptor values outside 0 through 2,147,483,647 return EBADF. Directory
  reads advance the shared open file description. A directory can change
  during enumeration. No stable snapshot is implied.

## Reproduction

Run `python3 -B tests/task_fs.py` on Linux, optionally with
`--target x86_64` or `--target aarch64`. The probe uses the same build
tools as the [I/O controls](abi.md) and temporary local filesystem fixtures.
It executes the extracted tables, checks path and output guards, compares
metadata with Python's stat results, and compares directory records with
listdir. It also exercises invalid byte names, hard links, dangling links,
final-link policy, truncation, descriptor flags and oversized arguments.

The probe renames an open parent and, when running without root, checks
search denial on both descriptor operations. These controls do not inject
EINTR, missing statx fields or concurrent renames. They do not prove compiler integration or
memory safety. QEMU execution is separate from native hardware evidence.
