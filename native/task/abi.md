# Linux task I/O ABI

Copy the entire half-open range `[io_begin, io_end)` from the assembled text
section. Its first 36 bytes form a table of nine little-endian signed 32-bit
offsets. For index `i`, load the offset at `io_begin + 4*i` and add it to
`io_begin` to get the call address. Keep the table and code together in
readable executable memory. Align the AArch64 copy to four bytes. These
helpers use the base integer ISA, direct Linux syscalls, and no relocations.

The standalone table always contains all nine adapters. Optimized x86-64
tasks use a private table with the same slot numbers. They call the vector
argument scanner directly and emit one local copy of each of `open` and
signed `number` on first use. The three unused slots return `-EINVAL`.
Signed output shares the checked write loop and stack cleanup with `byte`.
The compiler jumps over each local copy so a skipped first call cannot
change the behavior of later calls.

| Target | Arguments in order | Result | Original Linux entry SP | Preserved |
| --- | --- | --- | --- | --- |
| x86-64 | rdi, rsi, rdx, rcx, r8 | rax | r14 | rbx, rbp, r12 through r15, rsp |
| AArch64 | x0 through x4 | x0 | x27 | x18 through x30, sp |

Use signed 64-bit scalar arguments and results. A base is a raw address.
Treat other integer registers and condition flags as volatile. The nine table entries
leave floating-point and vector registers alone. The optimized compiler
can emit a separate argument scanner using `xmm0` and `xmm1` on x86-64 or `v0` and
`v1` on AArch64. Those registers are volatile across that call.
The scanner can read up to 15 bytes beyond the first zero within the same
readable 4 KiB region. It copies only the bytes before the terminator. On ARM use a 16-byte aligned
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

For [record buffers](../../docs/tasks.md#record-buffers), the compiler
uses entries 3 and 4 only. It passes the start of the allocation and a
byte capacity of count times padded stride. The mapping remains owned by
the task. Neither adapter retains the pointer. A read can change any byte
of the requested slice, including padding. A write can disclose that same
range to the descriptor. Both sides must agree on
[layout and byte order](../../docs/language.md#integer-record-layouts).
External bytes carry no guarantee of complete records or valid application data.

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

## Record copies

`copyrows` takes two buffers of the same layout. Its source and destination
indices and length count records. Each index is checked against its own
capacity. The length is checked against source capacity. All three checks
use unsigned comparisons, so negative operands fail. After multiplication
by the stride each value fits within the 512 MiB allocation limit.

The resulting seven byte arguments use the calling convention below.
AArch64 and WebAssembly use the existing checked byte move. The compact
x86-64 helper shares the range checks with `copybytes`. It uses `rep movsb`
with the direction flag clear for forward copies. For higher overlapping
destinations it loads then stores one 16-byte group at a time from the
end, followed by individual bytes in descending order.

## Byte copies

`copybytes` takes destination base, capacity and offset, source base,
capacity and offset, and a byte count. The arguments use `rdi rsi rdx rcx
r8 r9 r10` on x86-64 or `x0` through `x6` on AArch64. Both paths validate
the two ranges before accessing either slice. An invalid range returns -1.
Success returns zero. Equal addresses need no work. When a copy cannot
save the entire source before writing, it moves from high addresses to
low if the destination starts inside the source at a higher address.
Otherwise it can proceed forward.

Each block loads all its source bytes before its first store. AArch64
copies groups of 16 bytes and a scalar tail in either direction.

The x86-64 baseline can use all sixteen volatile XMM registers. Up to
128 bytes it can load two equal windows of 1, 2, 4, 8, 16, 32 or 64
bytes, one at each end. A one-byte copy needs only one load. For 129
through 256 bytes with addresses at least 128 bytes apart it saves the
last 128 bytes in XMM8 through XMM15. The 128-byte loop then runs once
with zero stride, loading the first 128 bytes into XMM0 through XMM7
before storing them. The saved suffix completes the copy. Any bytes
written twice come from the same positions in the original source.

Other overlapping copies use directed 128-byte groups or descending
64-byte groups. Long overlaps first copy up to 15 bytes to align stores.
A forward tail of at least 16 bytes saves its last vector before
advancing in 16-byte steps. Smaller forward tails and the remainder
after the descending groups use the same two-window rule. Long disjoint
copies use `rep movsb` with the direction flag clear.

On x86-64, `r11` points to the first private word of task storage or is
zero for streams and builds with workers. For disjoint ranges of at least
64 KiB, a nonzero pointer allows the helper to remember the destination
offset in the low 32 bits relative to that word. When the offset changes,
it copies blocks of up to 16 KiB from the end toward the beginning.
Within each block it writes the final byte and repeats 4,096 bytes
earlier while inside the block, then copies the entire block forward
with `rep movsb`. The first bytes of the range form the last block,
which may be short. A repeated offset or missing hint selects a single
forward copy without early stores. The hint never skips a copy.

The high 32 bits count eligible bytes for copies of 32 through 8,191
bytes between different addresses. Disjoint ranges in this interval
always count. Overlaps of 768 bytes or more also count. For shorter
overlaps in this interval the first matching rule applies.

| Condition | Action |
| --- | --- |
| Addresses at least 128 bytes apart | Count the copy |
| Overlap of at most 32 bytes | Count the copy |
| Length at least 192 and address difference a multiple of 32 | Count the copy |
| Length at least 576 and addresses at least 32 bytes apart | Count the copy |
| Lower destination and length below 128 | Count the copy |
| Higher destination, length at least 512 and remainder modulo 64 at least 32 | Count the copy |
| Other overlap | Bypass both the counter and cached AVX decision |

At a distance of at least 128 bytes, each full group of four AVX
stores is disjoint from the corresponding group of loads. Groups can
still overlap other groups, so copy direction still matters. For
overlapping spans, adding 127 to the unsigned address difference gives
a value through 254 exactly when the distance is below 128 bytes.
The same test with 31 and 62 checks for a gap below one vector.
When the difference is a multiple of 32, aligning stores also aligns
the loads.

At a cumulative 512 KiB the helper checks CPUID leaf 1 for AVX and
OSXSAVE, then checks XCR0 for both XMM and YMM state.
The high half then stays at -2 for the baseline path or -1 for AVX. A null pointer
always takes the baseline. No feature check runs for a stream or pool.

The AVX path uses volatile ymm0 through ymm8 and clears the upper halves
before returning. Through 256 bytes it saves one, two or four vectors
from each end before writing either end. For longer copies it saves the
first 32 bytes and the last 128 bytes, then copies aligned groups of
128 bytes forward. A higher overlapping destination reverses the order
both between groups and within each group, and swaps the two saved
widths. Each saved group comes from the original
input even if it overlaps an interior group.

## Direct pipe output

`pipepool` uses the unordered worker template. Before cloning, the parent
tests descriptor 1 with `F_GETFL` and `F_GETPIPE_SZ`. Exactly `O_WRONLY`
and at least 4,096 bytes of pipe capacity enable direct output. Any other
result leaves the relay in place. Each child inherits the same decision
at stack offset 84, between the four-byte wait status and the parent PID.
Ordinary jobs close the spare writer. In direct mode the child skips the
`dup3` onto stdout. The unused relay reaches EOF when the last spare
writer closes. The parent still releases the launch gate, joins every PID
and checks all shared slots. Ordinary `pool` always uses the relay.

When a callback can call `writebatch`, the parent creates the relay with
`O_CLOEXEC` and saves its writer number at byte 1152 in the shared mapping,
after the sum slots and before the payloads. This happens before cloning.
Each child retains that descriptor until exit. The relay reader still sees
EOF when the last writer closes. The direct path never sends data over it.

A worker takes a Linux process-associated `F_WRLCK` on the private writer
with `F_SETLKW`, calls the checked stdout adapter, then releases the lock
with `F_SETLK` and `F_UNLCK`, even on a write error. Both lock calls retry
`EINTR`. The lock spans byte zero to EOF. Process ownership distinguishes
forked children that share an open file description. Linux releases the
lock if the process dies. The parent checks every exit status. The lock
never applies to an external destination. Other writers have no obligation
to cooperate. The guarantee assumes workers leave internal descriptors
alone and use only `writebatch` on stdout. A system that rejects locking
returns an error before that worker attempts output.

## Checked worker sums

`sumjobs` uses the pool mapping and its existing launch, join and cleanup paths.
Each child invokes the callback with the actual group width and its assigned
index. The [x86-64 adapter](../../src/task_workers.s) copies both arguments
before calling. The [AArch64 adapter](../aarch64/templates.s) saves the index
and link register separately from the task argument stack.

A nonnegative result goes into one aligned word at `1024 + 8*index`. Each
child owns exactly one such word. Unstarted slots in the fresh anonymous
mapping remain zero. A negative result takes the invalid callback path.
Only after successful joins does the parent add all 16 words, checking
signed overflow after each addition. AArch64 uses release stores and
acquire loads. The x86-64 loop visits slots in reverse order. The final
packet check and unmap can still reject the result.

[JobSum](../../proofs/JobSum.lean) models disjoint offsets and addition
of completed nonnegative totals. The proof assumes the supplied list
represents the finished jobs. It does not verify OS calls, instructions
or the assignment of input work to those jobs.

## Worker packets

The first eight bytes of task storage are private to the runtime. In a
build with workers they hold zero or the base of the current pool.
Before starting children, the parent
maps 135,168 bytes of shared anonymous read/write memory, with a
5 MiB extension for tasks that use `claimpair`. A zero address is
unavailable. No task operation exposes the address.

Slot `i` for `0 <= i < 16` has an aligned 32-bit header at offset `64*i` and
8,192 payload bytes starting at offset `4096 + 8192*i`. A writer claims zero
by replacing it with -1, copies a checked prefix, then publishes its length.
A reader claims that positive length by replacing it with -1, copies exactly
that many bytes, then stores zero. Only the claimant accesses the payload.
A failed claim never authorizes a copy.

[x86-64](pool-x86_64.s) uses locked compare and exchange and aligned stores.
[AArch64](pool-aarch64.s) uses acquire exclusive loads, conditional exclusive
stores and release stores. A producer's publication precedes the corresponding
read, and releasing an empty slot follows the last payload read. The parent
joins the children before checking for zero headers and unmapping the pool.
See the [language rules](../../docs/tasks.md#sharing-work) and
[abstract protocol](../../proofs/Pool.lean).

### Shared pair claims

A helper containing `claimpair(a,b)` selects the larger mapping before
any pool or sum group can be emitted. A zero pool pointer traps. Every
group starts with fresh pages and unmaps the same extent after joining.

The counter at byte 1,216 follows the writer descriptor at 1,152.
The 262,144 aligned four-byte index slots start at byte 135,168. Zero
means empty. A published ID from 1 to 262,144 identifies two immutable
eight-byte words at byte `1183744 + (id-1)*16`. The last pair ends at
5,378,048. The probe sequence starts at the high 18 bits of the wrapping
product of a fixed odd multiplier and `a XOR rotateLeft(b,27)`. Linear
probing wraps at the table end and stops after at most one full circuit.

On the first empty bucket, reserve one ID by an atomic increment, then
write both words. Publish only by changing a zero bucket to that ID.
A competing writer that loses compares the published pair and reuses
its own reservation on subsequent probes. The losing reservation remains
unused if the pair matches. Published slots never move or become empty.
The x86-64 code uses an aligned load and locked compare-and-exchange.
AArch64 uses acquire loads, including on a lost race, and a release
exclusive store. Exhaustion traps before another record can be written.

The [Lean model](../../proofs/ClaimPair.lean) checks the regions, probe
order, key encoding and one winner per distinct pair for a successful
history. It assumes atomic publication, visibility of initialized words
and correct probing. The assembly and memory ordering are tested separately.


## Signed decimal fields

`parse64` uses the [slice convention](#checked-slice-return-values) with the same arguments as a sum. An invalid range gives status -1 without reading the input. A syntax error returns -22 and a signed overflow returns -75, both with status 1. A successful parse returns status zero, including for the values -22 and -75. The caller checks status separately. Integer bitcasts only change the expression type and invalidate any optimization that relies on a checked numeric conversion.

After consuming an optional minus sign the helper requires 1 to 19 digits. Fields shorter than eight digits use scalar accumulation. For 17 to 19 digits the helper consumes one to three leading digits first. The remaining 8 to 16 digits fit into two eight-byte loads at the start and end. Both loads stay inside the field. Subtracting 48 in each byte and testing the unsigned result against 9 checks the complete field before the range test.

The first lane shifts left by eight times the overlap length. This discards duplicates and pads the front with zero digits. An eight-byte overlap clears the entire lane. SSE2 joins adjacent digits with multiply-adds and exact signed packing. AArch64 uses alternating weights and widening pairwise sums. Two groups of eight and the optional prefix combine in base 100,000,000. The unsigned magnitude fits in a word before the sign-dependent bound is checked.

## Stable record sorting

The compiler emits `tx_radix64` on x86-64 and `TRADIX64` on AArch64 only for callers. The arguments in order are destination base, capacity and offset, work base, capacity and offset, record count and key width. They occupy `rdi rsi rdx rcx r8 r9 r10 r11` or `x0` through `x7`. Capacities and offsets count bytes. Both buffers must be distinct and writable. The return register holds 0 or -22.

Before any data access, check the width and subtract each unsigned offset from its capacity with a borrow test. Compare the count against the smaller remainder divided by eight. This also rejects negative counts before scaling. A zero count returns immediately. The task storage limit of 512 MiB keeps all byte offsets within a 32-bit counter.

Copy nondecreasing input directly. Reverse only strictly decreasing input. Otherwise OR the XOR differences from the first word and mask to the requested key bytes. The x86-64 path reduces two records at a time with SSE2 and loads an odd tail separately. Each varying byte, from least to most significant, gets a forward stable pass. A 1,024-byte stack table holds byte counts, then exclusive prefix offsets, then write cursors. Swap the buffers after each pass. Copy back if the result is in the work buffer. No pointers or state survive the call.

## Decimal streams

`parse64s` receives destination base, destination capacity, output offset, source base, source capacity, input offset, byte count and separator. These occupy rdi, rsi, rdx, rcx, r8, r9, r10 and r11 on x86-64 or x0 through x7 on AArch64. The slice status is negative on a bad input range or output offset, positive for a recoverable error and zero on success. The result is the end offset or a negative error number. See [error order](../../docs/tasks.md#decimal-streams).

The compiler checks storage identities before emission. Both passes see the same source in the task's private memory. The first counts fully checked fields. Only after checking capacity does the second store words in order. The task storage limit keeps even four times the input capacity plus the original offset within the signed result type.

On x86-64 the first pass checks 16 bytes at a time. It carries the previous separator and non-digit bits across blocks. A sign requires a preceding separator, including the virtual one at the start. A separator requires a preceding digit. Only the first terminator in a block can end a field of 19 digits or more. The signed limits split into groups of eight, eight and three ASCII digits, compared in big-endian order. A malformed block returns to scalar checks at the first unfinished field so an earlier overflow retains priority.

After an initial scalar prefix, a 32-byte separator mask drives conversion. Every valid field ends within 21 bytes. Each load of the 16 bytes before a separator stays within the input. A sliding mask zeroes bytes before the digits. Up to three leading digits combine with the two eight-digit SSE2 results. Short tails use the checked final separator as a bound. AArch64 uses scalar accumulation in both passes. Neither target requires scratch space proportional to the input.

## Bounded maps

The compiler supplies an eight-byte aligned base in rdi or x0. The 16-byte header stores the active capacity and the slot of key zero plus one as two little-endian u32 fields, followed by a u32 count and a u32 flag indicating a displaced entry. A zero capacity denotes a fresh empty table. A zero tag means key zero is absent. Each slot stores the key in the low 32 bits and the value in the high 32 bits. A zero word is vacant exactly when the tag differs from the slot index plus one.

The private helpers return an i64 in rax or x0. Put and reset receive the declared limit in rsi or x1. Get and put take the key in rdx or x2. Put takes its value in rcx or x3. Reset takes its requested capacity in rdx or x2. Count needs only the base. Get preserves r10 or x9 so the caller can substitute a fallback on -2 after rejecting -34.

Get returns the zero-extended value or -2 for a miss. Get and put reject out-of-range fields with -34. Put returns -28 for a new key in a full table. Reset returns -22 for an invalid capacity. Mutations return zero on success. Each probe stops on a hit, a vacant slot or a return to the first slot. Reset clears the previous active slots, tag and count. Slots above the old active range are already zero. The [harness](../../tests/maps.c) checks the generated helper bytes on both targets.

On x86-64, a scalar lookup reads key zero directly through the tag. Decrementing a zero tag gives a negative 32-bit index and returns a miss without loading a slot. For any other key, an undisplaced map needs only the home slot. A displaced map checks the low word in order from home to capacity, then from zero up to home. A zero low word ends the probe unless this is the tagged slot. Only a matching key returns a value from the table. See the [measurements and collision cases](../../evaluation/micro/map_scalar.md).

For a displaced scalar lookup on x86-64, probe up to two slots
individually before the SSE2 loop. Each scalar advance checks the
exclusive end. When at least four slots remain, two unaligned loads
read four complete entries. A signed comparison with the end minus
four handles tiny tables and short ranges after wrap. The mask has
one bit per equal or zero key, in slot order. Skip four positions
only for an empty mask. Check the first candidate against the zero tag.
A tagged zero resumes probing. Any other candidate is a hit or a vacancy,
so the [scalar reader](../../evaluation/micro/map_resolve.md) can select
the same payload or fallback as an undisplaced lookup. The called and inlined probes
use volatile XMM0 through XMM3 and preserve R10. See the
[four-slot scan](../../evaluation/micro/map_quads.md) and the
[two-probe comparison](../../evaluation/micro/map_probe.md).

For an expression such as `1+shr(x,32)`, the optimized x86-64 path
can read the high word of a frame slot directly into RCX. A logical
shift zero-extends the word and an arithmetic shift sign-extends it.
If the entire left operand is a signed 32-bit constant, adding it or
multiplying by it fits in a signed 64-bit result. The compiler uses
a signed immediate in LEA or IMUL. Byte stores still validate the
result and the index. See the [tests](../../tests/direct_map.py)
and [measurements](../../evaluation/micro/high_math.md).

A complete `load32` or a recognized low mask gives the compiler a 32-bit bound for a defaulted lookup key or a `store32` value. The default expression still runs after evaluating the key and before rejecting an out-of-range result. A literal default can go directly into r10. A computed default must preserve the key across the computation.

For `store32(buf,i+k,bit(x,4294967295))` with frame locals and
`0 <= k <= 127`, optimized x86-64 can compute the offset in RCX and
load the low word of `x` directly into EAX. The unsigned capacity
check rejects any signed overflow before the write. This requires
the complete checked offset and a pure frame read. An expression
that could trap or perform I/O keeps its original evaluation order.
See the [measurements](../../evaluation/micro/store_offset.md).

On x86-64, `put32s` can write zero to the starting slots of a short prefix before inserting into an empty map. This can avoid a second page fault when a read of zero-filled anonymous storage precedes a write. The helper checks the complete input range first. The prefix spans `capacity/256` rows, rounded down, for batches of at least 4,096 rows and at least one eighth of the active capacity. The slots are already zero, each belongs to a key the batch will probe and the map cannot fill before the prefix ends. The ordinary insertion loop still processes every row in order.

On a displaced map, the next row may replace the slot following the last
write, wrapping at capacity. A matching nonzero key proves the slot is live
and unique. That shortcut changes only the value. Zero keys and mismatches
always resume the ordinary search from home.

`get32s` takes the map base and a pointer in rsi or x1 to nine eight-byte words on the task stack. Starting at the pointer, these hold keys per row, source stride, row count, source offset, source capacity, source base, destination offset, destination capacity and destination base. The caller drops 72 bytes after the call. A valid nonempty span satisfies `(rows - 1) * stride + width * 4 <= source capacity - start`, with a checked product. Combined with `stride >= width * 4`, this bounds the total key count by the source capacity divided by four. The 512 MiB storage limit keeps the five-byte output calculation in range. The helper checks the destination before use and returns its end offset or -22.

On x86-64 the direct path compares slots at home and uses the zero tag to prevent false hits. For paired lookups it can skip a prefix of misses when every destination pair already contains ten zero bytes. It checks all ten bytes even if the input pair repeats. A hit or a nonzero output byte switches to the ordinary writer at that pair. Adjacent identical pairs can reuse the preceding ten bytes because both keys match and neither input can alias the output.

For exactly two keys per row the x86-64 direct path uses a single
pair count and steps by the full source stride. A prefix of misses,
a run of repeated pairs and ordinary writes use the same step. Other
even rows still advance by eight bytes within a row. The helper saves
the checked output end on the stack and uses R10 for the pair step.
It loads the key and value separately and reads the pair back from
the immutable source into RAX after both results have been stored.

On x86-64, `put32s` starts with a direct loop if the displacement
flag is clear. The zero tag is then 0 or 1. A matching low word is a
replacement exactly when the key is at least one minus the tag. This
lets a first insert of key zero set the tag and increment the count
even with a zero payload. A different low word allows insertion only
at a vacant slot. On any collision the ordinary search retries the
same row and handles the rest of the batch. Each store checks for
the last row before the next load, including between unrolled lanes.

For a displaced table with up to eight entries and at least sixteen
input rows, x86-64 `get32s` first tries a [compact copy](../../evaluation/micro/map_compact.md).
It reads at most sixteen distinct slots, starting at zero for tables
of up to sixteen slots. Larger tables start seven slots before the
zero tag, or seven before the first query home if zero is absent.
Only live entries enter the copy. A count below the header count
discards the copy before any output write.

The copy uses 72 temporary stack bytes for eight keys, eight payloads
and a zero miss word. Two SSE2 comparisons produce two mask bits per
key after packing. Masking off unused lanes prevents a false hit on
zero. The first set bit, including a sentinel at bit 16, selects the
payload. If two initial rows of width two agree, each identical pair
in that prefix reuses the first ten reply bytes. A change resumes
vector lookup at the current row.

When a displaced table has no zero key and the copy is unavailable,
the [batch reader](../../evaluation/micro/map_front.md) searches four
slots from home. It widens to eight on the first empty candidate mask.
An empty eight-slot mask or too few contiguous slots at either width
restarts the current key in the wrapping reader. Neither transition
consumes a key. The chosen width persists across row boundaries.

Without a complete copy, x86-64 `get32s` on a displaced table with
key zero reads zero directly
from the tagged slot. For a nonzero key it tries two slots from
home, skipping the tag with a cached, wrapped successor. A match returns
the value and a vacancy returns a miss. After two occupied mismatches,
a table of at least eight slots permits a third check when the masked
distance from home to the tag is at most three. At distance zero or
one, offset three is the next eligible slot. At distance two or three,
the tag occupies one of those two offsets. The reader checks the other
one first. A vacancy stops the search. Otherwise a conditional move
selects that slot on a match and offset four on a mismatch. A hit or
vacancy at the selected slot finishes the query. Both offsets are
untagged and distinct even across wrap. The [tagged pair study](../../evaluation/micro/map_tag_pair.md)
covers both orders. When this shortcut cannot finish a query,
the ordinary search retries that query from home and handles all
remaining queries. On entering this search, R10D is free to cache the
end of the current scalar tail.

On displaced maps with a live zero key, x86-64 can also reuse replies
for two-key rows. If the first two rows share a second key, the short
search computes the first row normally. It copies ten reply bytes while
both keys match that row. When only the second key remains equal, it
copies the last eight bytes and recomputes the first five. The latter
store overwrites all three overlapping bytes. A changed second key ends
reuse before writing that row. A switch to general probing restores the
remaining row count and width. During a partial copy it retries both
keys. During the original row it retries only the pending keys.
The [repeated column study](../../evaluation/micro/map_column.md)
records the tradeoffs.

After committing a row on the collision path, `put32s` can replace key
zero at the cached index when the tag is live. For other keys it checks
the adjacent slot and then one past home for a replacement. If the latter
is the zero tag, it checks the following slot with wraparound. Only an
exact match permits a replacement. All insertions still search from home.
The [wrap study](../../evaluation/micro/map_wrap.md) checks the third
probe and the fallback. The [tagged map study](../../evaluation/micro/map_tag.md)
compares both callers with their earlier programs.

On a collision, x86-64 uses SSE2 to search eight slots per group for
both `put32s` and `get32s`. Each group stays within the physical
table and the remaining probe cycle. Insertion subtracts eight from the
remaining count before each group. A borrow selects a scalar probe.
The first equal or zero candidate receives the full scalar checks.
Lookup starts with the home slot. After a mismatch it scans
to the end of the table, then from slot zero up to the home slot.
Each range ends at an exclusive index. Subtracting eight from that
index gives the last legal start for a vector load. A signed comparison
also handles a range ending below eight. When four to seven slots
remain at the range check, lookup can compare four slots and use one
sign bit per lane to select the first candidate for scalar rechecking.
Smaller tails use scalar probes.

If an eight-slot lookup group selects the tagged zero at physical slot
zero, the search must have wrapped. A zero query has home zero and
cannot wrap into a nonempty prefix. The reader can therefore discard
the first two comparison bits. It uses the next set bit to find a hit
or vacancy among the seven untagged slots. An empty remaining mask
advances directly to slot eight. The [wrapped lane study](../../evaluation/micro/map_lanes.md)
records the effect of reusing that comparison.

For eight-slot groups in both searches, packing the comparison masks to 16 bits
leaves two adjacent sign bits per slot. The index of the lowest set bit
divided by two selects the first candidate. If the tag identifies that
slot as key zero, the scalar probe checks whether to continue. Otherwise
a nonzero key is a hit and a zero key is empty with zero payload.
AArch64 uses the bounded scalar search for each query. The [guard tests](../../tests/maps.c) run the exact helper bodies against inaccessible pages. This is test coverage of trusted code.
The [map measurements](../../evaluation/micro/map_spans.md) separate
lookup changes from an insertion experiment that slowed scalar programs.
The [writer comparison](../../evaluation/micro/map_writer.md) covers the
previous insertion code. The [probe comparison](../../evaluation/micro/map_near.md)
covers the tagged prefix, short spans and predicted replacements.

## Checked slice return values

These four helpers are emitted once each on first use. They are separate from the startup table. Their private calling convention expands each immutable buffer argument to a base and capacity. All offsets and counts are in bytes. Both architectures validate by subtracting the start from capacity with an unsigned underflow check, then comparing the count with the remainder. Neither sum accepts a trailing partial word.

| Operation | x86-64 inputs in order | AArch64 inputs in order |
| --- | --- | --- |
| Compare | rdi, rsi, rdx, rcx, r8, r9, r10, r11 | x0 through x6 |
| Absolute byte differences | rdi, rsi, rdx, rcx, r8, r9, r10 | x0 through x6 |
| Word sum | rdi, rsi, rdx, rcx | x0 through x3 |

The compare inputs are two triples (base, capacity, offset) and one shared count. On x86-64, r11 also supplies a pointer to the same private feature byte used by `findbyte`, or zero when the mapping is full. The word sums take one triple and a count. Results occupy rax or x0. The signed 32-bit status in edx or w1 is zero for success, -1 for malformed slices and 1 for signed overflow. A malformed slice always branches to the task error handler. The value register is unspecified on that path. Signed overflow puts -75 in the value register. A handler can expose 75 through `errno()`. Without a handler overflow stops the task. The caller saves the value to its local slot without disturbing status, so a legitimate negative total is unambiguous.

SSE2 uses volatile xmm0 through xmm8, AVX2 uses ymm0 through ymm5, and NEON uses v0 through v7. All vector accesses stay inside the requested slice. The scalar signed sum checks overflow after every word. Modular addition can regroup eight lanes and then add a scalar tail. The [guarded tests](../../tests/slices.py) verify that the instructions under test appear exactly once per image in both profiles.

For signed sums from 256 bytes through 512 MiB, x86-64 can sum a block
with SSE2 while checking every input is at least -2^32 and below 2^32.
At most 2^26 words fit, so no prefix of accepted blocks can overflow.
The first block is 64 bytes. Each subsequent block is a multiple of
64 bytes up to 4,096 bytes. A failed check discards the tentative total
and resumes scalar addition at the start of that block. The probe can
read ahead inside the validated slice. A scalar tail handles any remaining
whole words.

For `wrap_sum64`, x86-64 uses four SSE2 accumulators and processes
one 64-byte group per iteration below 512 bytes. Larger inputs use
two groups per iteration. An odd group count starts in the second
half of the loop. At 512 KiB and above, the helper checks for
AVX2 and OS vector support on each call. This keeps the cost of
feature detection off shorter sums. On the wide path it first adds
up to three whole words to reach a 32-byte boundary if the start is
word-aligned. Other starts use unaligned loads. Two AVX2 accumulators
hold eight lanes including the prefix sum. Both paths fold to one
word and add the remaining zero to seven words in pairs, stopping
after the first addition of a pair for an odd count.

## UTF-8 prefixes

`utf8` uses the word sum's inputs: base, capacity, start and byte count in rdi, rsi, rdx and rcx or x0 through x3. The value is the absolute end of the longest well-formed prefix. The status is 0, or -1 for a malformed slice, which stops the task. The x86-64 helper tests 16 bytes at a time with `pmovmskb` and uses xmm0. The AArch64 helper uses `umaxv` with v0 and v1. Neither reads outside the slice. A block with a byte at or above 0x80 is checked sequence by sequence against Unicode table 3-7.

## Absolute byte differences

`sadbytes` uses the same two triples and shared count as comparison. It needs no feature byte. The x86-64 helper applies SSE2 `psadbw` to complete 16-byte blocks and accumulates two 64-bit sums. AArch64 uses `uabd` and `uaddlv` with a maximum block total of 4,080. Both handle the last 0 through 15 pairs individually. The task storage limit of 2^29 bytes bounds the total by 255 times 2^29, below 2^37. Neither slice is modified.

## Byte comparison

Both targets return -1, 0 or 1 in unsigned lexicographic order. They validate both slices before the first load. The addresses can coincide or overlap. No instruction modifies the inputs.

On x86-64 the optimized caller can pass a shared start in RDX and
the smaller capacity in RSI. This requires identical frame reads of
the start in a complete argument list without effects. The two bases
remain in RDI and RCX, the length in R10 and the feature byte address
in R11. The shared entry checks the start and remaining length once.
When the signed order is added to a constant from 1 through 254, the
result fits in one unsigned byte. A store still checks its index.

An optimized x86-64 store can defer an index that consists of a
single scalar frame read. No expression can rebind the caller’s
local. The compiler reads that slot into RCX after the right-hand
side returns and checks the destination at the original point.
Computed and effectful indices keep their evaluation order.

The [strided x86-64 loop](../../evaluation/micro/strided.md) checks the
whole range once when a shared position runs through an inclusive
limit and each comparison writes one biased byte. The limit, width
and stride must come from unchanged frame slots. The two counters
occupy distinct local slots. Either update may come first.

The fast path requires a nonnegative start at or below the limit,
room for the width at the limit in both buffers, a positive stride
and a representable signed sum of limit and stride. It reserves
space for at most limit minus start plus one output bytes. If a
check fails, the original checked loop starts from unchanged state.
This includes empty loops and sparse writes that fit a smaller output.

RBX and R12 hold the position and output index. R13 and R14 hold the
stride and limit. The loop saves these registers, writes both final
counters back to their frame slots and restores the registers. For
widths 17 through 65 it tests the prefix up to the last byte with
overlapping SSE2 windows. An equal prefix leaves just the final byte
to compare. A mismatch transfers the current record and all later
ones to the general helper. Its internal entry takes adjusted bases
in RDI and RSI, width in R10 and the feature byte address in R11.
It preserves the four loop registers. Each output store still precedes
the next record's loads, including when buffers alias.

For widths 128 through 1024 the [adaptive loop](../../evaluation/micro/suffix_retry.md)
starts with up to 32 real calls to the ordered helper. It preserves
R11 and the low 128 bits of XMM8 through XMM11. XMM8 holds the
equality and completion counters, XMM9 a 64-bit mask, XMM10 the
width and XMM11 the low 32 bits of the current left base.
On a mismatch the helper leaves the left vector address in RDI and
the differing lane in ECX. Add the lane before subtracting the
record base, all modulo 2^32. Divide by 16 to select one of 64 bits.
Equal results leave the mask unchanged. The bits only choose the scan.

After 32 outputs the loop needs at least 12 unequal records and
at least 257 remaining. The compact loop uses
[PREFETCHNTA](../../evaluation/micro/prefix_hints.md) on bytes
0 and 23 of each operand [16 strides ahead](../../evaluation/micro/lookahead_results.md). These two addresses
cover all 64-byte lines intersecting a possible 24-byte prefix.
The other inline scans use PREFETCHT0 eight strides ahead. Every
hint stays inside a valid record. An iteration reads
both inputs after the preceding output store, even for aliases.

If all sampled differences were in the first 32 bytes, enter the
[compact loop](../../evaluation/micro/selected_word.md). R11 holds
16 times the stride. R10 holds the last start minus R11. The entry
guard leaves room for 256 strides, so the subtraction is safe.
Issue all four hints only when RBX is at most R10. No result
depends on them. RDI and RSI point at the current records and
advance by R13 only after a decisive comparison.

SSE2 compares bytes 0 through 15. PMOVMSKB zeroes the upper half of
ECX, so incrementing ECX yields 1 through 65536. BSF gives the first
differing position or 16 for equal vectors. Clear the bottom three
bits and load one word at offset 0, 8 or 16 on each side. BSWAP puts
the earliest byte in the most significant position. All preceding
words agree. Compare RAX and R9 unsigned. An equal word means all
24 bytes agree. Leave both counters unchanged, reload both pointers
and the original width and use the ordinary helper for this and all
later records. Otherwise add the caller's bias to the sign, store
one byte and advance both counters. This loop needs no AVX instructions.

If all differences were in the first 64
bytes and occupied all four bins, compare just those 64 bytes.
The full scan requires one of the following rows. Wider records
can enter the prefix paths only.

| Width | Minimum occupied bins | Starting offset |
| --- | ---: | ---: |
| 128 through 383 | 4 | 0 |
| 384 through 512 | 4 | 192 |
| 513 through 768 | 8 | 320 |

For widths above 512, the full scan also requires an occupied bin
between offsets 128 and 319. This leaves two isolated clusters at
opposite ends on the ordered helper.

Shifting the mask drops earlier bins. The loop clears one fewer
set bit than the minimum and checks that at least one survives.

The 64-byte prefix and full scans require AVX2. R11 points to
the feature byte after the last sample. Value 2 confirms AVX2
and OS vector support. Otherwise save RBX and run the
runtime's feature probes. Any failed condition uses the ordinary
helper for the rest of this loop.

Only the search within a record changes direction. In the full scan
a first-byte difference returns immediately. Otherwise R11 starts
at the last byte. While more than 64 bytes remain, subtract 64
from R10 and compare that group. Finish with a group at offset
zero. This can overlap an earlier load. Two AVX2 masks form a
64-bit word in increasing address order from the low bit. Increment
it to carry to the earliest differing bit. A zero result leaves
R11 alone. A nonzero result selects the earliest difference in that
group. The selected byte determines unsigned order. Equal records
select equal last bytes.

R8D holds a positive reload value for full scans. A negative value
selects the 64-byte prefix. EDX starts at 32. The prefix copies
R8D into R11D. A matching prefix leaves this sentinel intact.
Resolve the suffix before using an index or storing an answer.
R10 still holds the original width.

* Through width 768, when EDX is at most 32, set R8D and EDX to
  35 for a single reverse pass. Start with the last byte as the
  candidate. Subtract 64 and compare each group until the start
  lies in 1 through 64. The equal prefix covers all earlier bytes.
  Skip the group at zero, restore R8D to -1 and keep EDX at 35.
* At the same widths, when EDX exceeds 32, a second matching head
  arrived before two decisive heads. Resume full scans. Set R8D
  to 9 below 256 bytes or 3 otherwise. Start EDX one below R8D
  to charge the previous retry. An unequal suffix reloads EDX.
  After decrement this leaves eight or two for an unequal suffix
  and seven or one for equality.
* Above width 768, if EDX exceeds 32 and R8D is -2, use the
  ordinary helper on the current record and all later records.
  Otherwise clear the upper vector lanes, advance both input
  pointers by 64 and subtract 64 from the width. Call the helper
  on those remaining 705 through 960 bytes. XMM8 still records 32
  completed samples, so the result bypasses sample collection.
  AL is 255, 0 or 1. Comparing it with 1 sets carry for equality.
  Subtracting carry from -1 sets R8D to -2 for equal records
  and -1 for unequal ones. Reset EDX to 35.

After a single reverse pass or suffix call the common store and
decrement leave EDX at 34. Two decisive heads bring it back to
32. No retry repeats on the same record. Each new iteration
reloads the original width and computes both bases afresh.

A full scan starts with a reload value of 33 when selected by the
initial sample. An unequal byte at offset 64 or later reloads EDX
from R8D before decrement. Equal records and early differences use
the existing count. The first-byte shortcut leaves a positive reload
value below 64 in R11D. Equal records leave the last index, at
least 127. On expiry a value below 64 selects the prefix scan for
the next record and resets EDX to 32. Otherwise the loop returns
to the ordered helper. Both exits clear the upper vector lanes.

An empty comparison touches neither slice. Below eight bytes, test
the first byte before selecting a word width. For two or three bytes,
a final pair covers the rest. For four through seven bytes use
four-byte words at each end. For eight through sixteen, load the
first eight bytes and select the final eight only if the first words
match. Both loads fit even when they coincide. The unsigned
greater-than bit minus the borrow gives the sign.

For lengths 17 through 32, SSE2 compares the first and last 16 bytes.
For lengths 33 through 64, use the first and last 32. Concatenate the
equality masks with the first window in the low bits. Incrementing
carries to the first zero bit. Set the high bit before BSF so that
equal slices select the final byte. If the selected bit is in the
second window, add the slice length and subtract the mask width to
get its byte offset. Earlier overlapping bytes have already matched.
Compare the selected bytes to return the sign, including zero.

For lengths 65 through 80, compare the first 64 and last 16 bytes.
For 81 through 128, compare the first and last 64 bytes. Check the
vectors in order, allowing overlap with an equal prefix.

For more than 128 bytes, a matching first vector and a cached AVX2
decision allow an immediate jump to the wide path. Otherwise, continue
the SSE2 prefix. For lengths of at least 256, check bytes 64 through
127 in order before advancing a pending count or detecting CPU and OS
support. A difference here leaves the feature byte unchanged.

The second group reuses the four ordered 16-byte checks for the final
window. Only this group carries a length of at least 256 past those
checks. A suffix has at most 128 bytes. When both groups match,
advance both bases by 64 and subtract 64 from the remaining length
and the dispatch thresholds. The exclusive ends stay fixed. Keep the
[feature decision](#forward-byte-search) read after the first vector.
Shared counter updates still check that the observed byte is current.

The SSE2 fallback filters groups of 64. After an equal prefix, it
rounds the right cursor down to a 16-byte boundary. This can revisit
up to 15 bytes. With both prefix groups checked, the ordinary narrow
loop starts at offset 113 through 128. The 4 KiB probe window below
keeps its earlier start at offset 49 through 64.
The right operands of the four comparisons are aligned. The left
operands use unaligned loads at the same relative
offset. With at least 4,032 bytes left from the adjusted base, the
fallback checks three consecutive 64-byte groups per iteration while
all three fit. This starts at 4,096 bytes after the ordinary 64-byte
shift or 4,288 after a 256-byte shift. It uses a single group loop
for shorter slices and any full groups that remain.
For four equality masks A, B, C and D, the registers keep A, A & B,
C and A & B & C & D. Inspect them in order on a mismatch. Each
earlier vector must have matched in full to reach the next, so its
ones leave the next mask unchanged. Only the final pair of unequal
bytes needs a second load to decide the sign. After
the last matching group, a nonempty remainder uses the smallest
of the 16, 32 and 64 byte windows that covers it. Each window ends
at the validated slice boundary.

Search and comparison use one feature byte. In a standalone optimized
x86-64 task without workers or a network host, only one caller can
access the byte at a time. The compiler uses ordinary byte stores for
each update it emits. Other x86-64 builds that use these helpers retain
locked compare-and-exchange for conditional updates and memory XCHG
for a completed decision. Neither path writes through a null pointer.
The [private cache study](../../evaluation/micro/private_cache.md)
checks the emitted instructions, early calls and repeated calls.

For a private byte and at most four calls to `findbyte` and `cmpbytes`
combined, the compiler replaces the two counter updates with five-byte
NOPs. Zero stays zero until a long call publishes a partial or complete
decision. All nonzero pending counts described below are then
unreachable from a fresh byte. A later search can finish a partial
probe as usual. This [bounded case](../../evaluation/micro/four_fields.md)
requires a conservative call count and no path from either operation
to a loop back edge that could repeat it.

With a zero or absent feature byte, lengths below 384 finish with
SSE2 and leave the byte alone. From 384 through 131,071 bytes, check
[three more groups](../../evaluation/micro/triple.md) from the aligned
cursor at offset 113 through 128. A difference leaves the byte alone,
even in a loop. On equality the first unchecked byte is at offset 305
through 320. Shift both bases to offset 256, preserve the exclusive
ends and resume the SSE2 fallback at that first unchecked byte.
An enabled counter can advance from zero to three only after the
triple matches. A worker cannot overwrite another worker's completed
decision.

A pending or partial decision still takes effect after the first 128
equal bytes for lengths of at least 256. Below 8,192 bytes, a pending
byte of three uses SSE2 and tries to change three to six. Six, nine
and twelve request detection on the next qualifying comparison.
A comparison of at least 8,192 bytes with any nonzero pending count
probes after the two prefix groups.
Calls without storage cannot record progress.
The [two-field study](../../evaluation/micro/two_fields.md) reports
both the gains for pairs of calls and the costs in longer batches.
The [prefix study](../../evaluation/micro/byte_prefix.md) measures
earlier answers and rechecks those pairs.

For at least 131,072 bytes with a zero or absent feature byte,
the first comparison continues through 21 triples before detection.
Depending on alignment this covers 4,081 through 4,096 bytes from
the original start. A mismatch here leaves the byte untouched.
On equality shift both bases to offset 4,032 without changing
the ends. After probing, the SSE2 fallback resumes at the first
unchecked byte. AVX can revisit up to 48 more equal bytes by
rounding down to a 64-byte boundary.

When detecting features on comparisons of at least 8,192 bytes, stop once
basic leaf 7, AVX, OSXSAVE and the XMM and YMM state are confirmed.
The cache can advance from any pending count or zero to four.
Four permits AVX bitwise operations. The next qualifying search or
comparison below 8,192 bytes checks the AVX2 bit in leaf 7 and
publishes a completed decision. Long comparisons can reuse four.
Without storage, the probe result applies only to the current call.

The AVX loop rounds the right cursor down to a 64-byte boundary
inside the equal prefix. It keeps the midpoint of the current
256-byte group and the last legal midpoint. For each group, XOR
eight pairs of 32-byte vectors and OR the differences. VPTEST
checks every bit. On a mismatch, retry from the start of that
group with the ordered SSE2 code. Otherwise continue in groups of
256 and give SSE2 any remainder. Both exits run VZEROUPPER.

AVX2 checks the first 128 bytes as four 32-byte vectors. For lengths through 256, the last 128 bytes cover the rest. For 257 through 320, check 64 bytes at offset 128 before the final window. In the final window, check the first vector, the middle pair and the last vector in that order. An AND of equality masks can skip a group only if every lane matched. If it fails, inspect the original masks in address order.

For longer inputs, round the left cursor down from the end of the equal 128-byte prefix to a 64-byte boundary. Keep the same relative offset for the right slice. Check one or two 128-byte groups per iteration. Only groups starting strictly before the final 128-byte window enter the loop. An exact fit uses the suffix path once. No load crosses either checked boundary. AVX2 exits clear the upper lanes.

On AArch64, test the first eight bytes when available, then filter 64-byte groups with NEON. Resolve a differing group or remainder eight bytes at a time. REV gives the earliest byte the highest significance. Fewer than eight remaining bytes use individual loads.

## Adjacent byte removal

The `dropbefore` leaf takes (base, capacity, start, length, first, second)
in the first six integer argument registers. It returns -1 for a bad slice
or a non-byte key before any store. On success it returns the retained
byte count. The input cursor advances by one per test, including a match.
The output cursor advances only for a retained byte. A final pass clears
the vacated suffix without writing beyond the selected slice.

## Skipping matches

The five-operand source form of `findbyte` selects a separate leaf.
Its arguments are base, capacity, start, length, key and skip. The last
register (`r9` or `x5`) holds a nonnegative signed count of matches to
ignore. This entry has no feature cache. Invalid bounds, keys outside
0 through 255 or negative counts return -1 even on empty slices. A miss
returns the exclusive end. A hit returns its absolute byte offset.

The x86-64 leaf compares 16 bytes at a time using SSE2. Each skipped
match clears the lowest set bit of the mask. When the count reaches
zero, the first remaining bit gives the answer. The tail and AArch64
leaf examine bytes in address order. The Wasm SIMD helper subtracts
whole mask populations, then uses scalar search in the winning block.
The [Lean model](../../proofs/FieldScan.lean) proves the partition and
range rules for ordered offsets. It assumes accurate comparisons and
mask extraction. It does not verify the machine instructions.

## Forward byte search

The separate `findbyte` leaf takes (base, capacity, start, length, key)
in the first five argument registers. It returns the first matching absolute
offset, the exclusive end on a miss or -1 on invalid input. No vector load
crosses a slice boundary.

On x86-64 the sixth argument in `r9` points to a private zero-initialized
byte beyond all globals. No user buffer can name it. A null pointer means
the 512 MiB mapping is full and the helper cannot cache a decision.

For fewer than 16 bytes, search one byte at a time. Otherwise, start
with SSE2. Multiply the validated key by 0x01010101 and broadcast
that word to all four lanes. If the slice contains at least 256 bytes and the first
64 bytes have no match, consult the feature byte. One selects SSE2 and
two selects AVX2. Four records the AVX and OS checks, so only the
leaf 7 query remains. Unless a final choice of one or two was read,
check bytes 64 through 127 as four ordered SSE2 vectors first.
A hit leaves the pending count and any partial decision untouched.

After 128 misses, four finishes the partial probe. At twelve, search
bytes 128 through 191 first. A match returns without changing the byte.
On a miss, start full detection with the cursor still at 128. This leaves
room for an aligned 128-byte group even on a 256-byte slice. The value
thirteen used for this pass stays in a register.

A search that reads zero, three, six or nine also checks bytes 128
through 191 as four ordered vectors. With counting enabled, the
search attempts to add three to the shared byte **before** this check.
A concurrent decision survives a failed update. Without storage, use
the same search path without changing the count. A miss with local
tag fourteen advances to 192 before the length test. Neither local
tag is stored in the feature byte.

The normal threshold for a search that can defer detection is 8,192
bytes. For standalone optimized x86-64 tasks without workers, the
compiler can divide a 128 KiB allowance among a bounded number of calls.
It writes one comparison operand before sealing the executable.

| Proven bound | First field length eligible for detection |
| --- | ---: |
| At most one forward search, even if comparisons repeat | 131,073 |
| Two searches and comparisons combined | 65,537 |
| Three combined | 43,691 |
| Four combined | 32,769 |
| Other tasks | 8,192 |

Use the first applicable row. Calls in earlier procedures count at
every call site. The combined bound includes alternative branches.
These thresholds leave cached decisions and the rules for counting
calls unchanged. See the [single-search study](../../evaluation/micro/single_search.md)
and [bounded searches](../../evaluation/micro/bounded_search.md) for
measurements around the cutoffs.

Below the selected threshold, scan the rest with SSE2. At or above
it, two conditional moves save the real end and select a temporary
end at 2,048 bytes. Round the cursor at 192 down to a 16-byte boundary
and test 29 more groups of 64 bytes. The first unchecked offset is
2,048 minus the low four bits of the slice address. A hit skips
detection. An empty prefix starts detection immediately.
A comparison can also consume an allowance or publish a decision.
The [repeated search study](../../evaluation/micro/scan_dispatch.md)
measures gains through four calls and later regressions.
The [third group study](../../evaluation/micro/third_group.md)
checks the fifth call and fields with different match positions.
The [restart study](../../evaluation/micro/scan_restart.md) measures
the third group on earlier calls and reports costs beyond byte 191.
The [long search results](../../evaluation/micro/search_window.md)
include mixed batches and the cost of searching beyond this prefix.

During the bounded scan, `r8` saves the original exclusive end,
which exceeds 255. A completed loop restores the first unchecked
offset and remaining length, then clears `r8` before probing.
For a full SSE2 scan the register contains either the validated
key or zero. The splatted key stays in `xmm0` throughout.

On the SSE2 path for at least 256 bytes, round the cursor down to a
16-byte boundary inside the checked prefix. Test 64 bytes per group.
On a hit, inspect A, A | B, C and A | B | C | D in order, using
the four 16-byte match masks. All earlier masks must be zero.
The first nonzero mask therefore identifies the exact vector and
the least set bit gives its earliest match. This also resolves
hits within the bounded scan without another memory access. For any
vectorized search that reaches the SSE2 tail, check 16-byte vectors
up to the final window. This window ends at the slice limit. Any
overlap with an earlier window is already known to contain no match.

The helper preserves `rbx` across CPUID. It requires basic leaf 7 and
AVX with OSXSAVE before XGETBV, then XMM and YMM state in XCR0 and AVX2
in leaf 7. It publishes a completed decision with a byte store in the
private case and memory XCHG in the shared case. Concurrent initial
readers can make the same decision independently. This assumes the OS
exposes stable vector capabilities across the CPUs running the task.

The AVX2 loop rounds the cursor down by at most 63 bytes into the
checked prefix. A 256-byte slice has room for a full group after
128 misses. A long search that completes the 29 aligned groups
has at least 6,144 bytes left. It combines four masks at a time and tests the original
masks in address order on a hit. For at least 32 KiB remaining after
alignment it processes pairs of 128-byte groups until fewer than 256
bytes remain. The final partial group uses the last 128 bytes of the
slice. Its overlap is known to contain no match. The helper runs
VZEROUPPER before returning from the wide path. Vector registers are
volatile.

On little-endian AArch64, NEON compares groups of 64 bytes. In each
candidate vector, narrowing the equality bits gives four consecutive bits
per byte. The trailing zero count divided by four identifies the first
match. The leaf uses `v0` through `v4`.

## Counting bytes and finding substrings

For optimized Linux x86-64 tasks, the compiler passes the address of the
shared feature byte in `rax` to `countbyte`, `findbytes` and `findpair`. These helpers
use the same decisions as `findbyte` and `cmpbytes`. A full-capacity task
without space for a feature byte and a build without `--opt` each keep the
SSE2 entry point. AArch64 uses Advanced SIMD for masked byte pairs.

The wide entry falls through to SSE2 for inputs shorter than 128 bytes
or a known baseline CPU. With no final decision it keeps SSE2 below
4,096 bytes. A longer call resolves any pending state by checking CPUID,
OSXSAVE, XCR0 and AVX2. It publishes the result once with a byte exchange.
Only a confirmed AVX2 decision reaches vector instructions wider than
128 bits. Both adapters check the complete slice before loading data.

* `countbyte` counts four 32-byte vectors per step. Two independent
  accumulators each receive at most 126 hits per byte lane. After at most
  63 steps the combined byte is at most 252. Widening and reducing before
  the next group permits long runs of identical bytes. The original SSE2
  and scalar loops finish the last 0 to 127 bytes.
* `findbytes` checks 32 legal starts at a time. It compares the first and
  last bytes, plus the middle byte for widths above two. A nonzero mask
  selects the earliest candidate. Widths up to three are then exact. A
  longer pattern shares the original verifier, including its one-byte
  advance after a false candidate. The final partial window uses the
  scalar loop. No load crosses the end of either validated slice.

For a three-byte needle, the AVX2 path first checks the outside bytes at 128 consecutive legal starts. Four groups of 32 lanes compare offsets zero and two. A zero combined mask rules out the whole group. Any set bit sends the original group start to the ordered 32-lane loop, which also checks the middle byte. With exactly 128 legal starts the last load ends at input byte 129, the last valid byte. Shorter tails use the existing 32-lane or scalar path. The extra scratch registers are `ymm6` and `ymm7`.

The `findpair` arguments are buffer base, capacity, start, count, gap, left byte, right byte and mask. On x86-64 these occupy `rdi`, `rsi`, `rdx`, `rcx`, `r8`, `r9`, `r10` and `r11`. On AArch64 they occupy `x0` through `x7`. Each implementation rejects an invalid slice, negative gap or non-byte operand with -1. A gap at least as large as count misses before forming the second address. Both windows have exactly `count-gap` legal starts otherwise. SSE2 and AArch64 compare 16 positions at a time, AVX2 compares 32. The x86 mask gives the first matching lane directly. AArch64 reduces the lanes and scans in order from the first nonempty group. Scalar tails check each remaining position. [Protected buffers](../../tests/pair.c) check the emitted helpers on both architectures.

[WideScan](../../proofs/WideScan.lean) models the step bounds, lane counts,
filter and transition to a narrower window. The [protected-page checks](../../tests/wide_scan.py)
compare the machine bytes in optimized tasks with the adapters under test.
They cover the host, three emulated x86 CPU profiles, full-capacity
fallback, unaligned tails, aliases, false candidates and invalid ranges.
The model does not establish the correctness of every machine instruction.
