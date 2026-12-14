# Linux task process ABI

Copy the half-open text range `[proc_begin, proc_end)` as a unit. It starts
with six little-endian signed 32-bit offsets relative to `proc_begin`. Call
entry `i` at `proc_begin + offset[i]`. The blob uses base integer
instructions and direct Linux syscalls. It has no relocations. Only x86-64
exists. The AArch64 compiler rejects these operations with E09.

Use the [task calling convention](abi.md). The sixth argument is r9. Entries
0 and 5 read the environment through the original entry stack pointer in
r14, so the compiler keeps r14 intact in any task that uses them. All calls
return a signed 64-bit result. A negative result is a Linux errno with its
sign reversed. Allow 4,352 bytes of stack below the entry stack pointer.

| Index | Arguments | Result |
| --- | --- | --- |
| 0 | spawn(specBase, specCapacity, length, mode, idsBase, idCount) | Child process ID after a successful exec. |
| 1 | reap(pid, block) | Exit code 0 through 255, or 256 plus the signal number. |
| 2 | kill(pid, signal) | Zero after the signal was sent. |
| 3 | waitfds(base, count, n, writeMask, ms) | Readiness mask, zero on timeout. |
| 4 | monotonic() | `CLOCK_MONOTONIC` in nanoseconds. |
| 5 | getenv(nameBase, nameCapacity, length, outBase, outCapacity) | Value length in bytes. |

## Spawn

The spec is the first `length` bytes of a byte buffer. It holds fields, each
ending in a NUL byte. An empty field separates groups.

1. The program and its arguments. The program field cannot be empty.
2. Optional environment edits. `KEY=VALUE` sets a variable and `KEY` alone
   removes it. When two edits name the same key, the later one wins. An edit
   cannot be empty or start with `=`.
3. Optional working directory, a single field.

For example `/bin/sh\0-c\0echo $X\0\0X=1\0\0/tmp\0` runs a shell in `/tmp`
with `X` set. At most 65,536 arguments and 65,536 edits are accepted. The
last byte must be NUL. Any other shape returns EINVAL before a process
starts.

The mode is a bit set. Two bits per standard stream choose its source:
0 makes a pipe, 1 connects `/dev/null` and 2 inherits the caller's
descriptor. Stdin uses bits 0 and 1, stdout bits 2 and 3, stderr bits 4 and
5. Stderr also accepts 3, which joins it to the child's stdout. Bit 6 starts
from an empty environment instead of the caller's. Bit 7 puts the child in a
new process group whose ID is its PID. Other bits return EINVAL.

The words at `idsBase` receive the PID and three descriptors: the write end
of the stdin pipe, then the read ends of the stdout and stderr pipes. A
stream without a pipe gets -1. `idCount` must be at least 4. The caller owns
these descriptors and the child. Every descriptor the adapter creates is
close-on-exec in the caller.

The child resets its signal mask and the SIGPIPE disposition, which the task
runtime ignores. It joins its group, connects its streams, changes directory,
builds its environment and then calls execve. A program name without a slash
is searched in the `PATH` of the child's final environment. An empty
`PATH` entry means the current directory. EACCES from one entry continues the
search and is reported if no entry runs. A missing `PATH` gives ENOENT.

Any failure in the child before exec sends its errno through a close-on-exec
status pipe and exits with 127. The caller then reaps the child, closes the
remaining pipe ends and returns that errno. A successful spawn therefore
means exec succeeded. The process uses `clone` with SIGCHLD, which copies
the task mapping on write.

## Reap, kill and readiness

- reap requires 1 through 2,147,483,647 and a block flag of 0 or 1. Without
  blocking, a running child returns EAGAIN. A second reap of the same child
  returns ECHILD. EINTR is retried.
- kill accepts a signal from 0 through 64. A negative PID signals that
  process group. Zero and -1 return EINVAL, so a task cannot signal its own
  group or every process by accident.
- waitfds polls the first `n` words of a word array, 1 through 63 and at most
  `count`. A negative word is ignored. Bit `i` of the write mask asks whether
  descriptor `i` can accept data, otherwise whether it has data or an end of
  file. Hangup and error conditions count as ready. A closed descriptor or
  one above 2,147,483,647 returns EBADF. The timeout is -1 for no limit or 0
  through 2,147,483,647 milliseconds. EINTR restarts the full timeout.

When waitfds reports a pipe writable, Linux has at least one free page in
it, so a write of up to 4,096 bytes completes without blocking. Larger
writes can block until the reader drains the pipe.

## Environment

getenv copies the value of the first entry named exactly by the slice. The
name cannot be empty or contain `=` or NUL. A missing variable returns ENOENT
and a value longer than the output returns E2BIG. Neither writes the output.
The task cannot change its own environment, so repeated lookups agree.

## Boundaries

These adapters check slice arithmetic and counts. The caller must supply live
buffers with truthful capacities. The child receives the caller's other
inherited descriptors that were not close-on-exec, such as descriptors the
task's own parent passed without that flag. There is no sandbox, resource
limit or descriptor ownership proof. Waiting for a child that never exits
blocks forever unless the caller uses waitfds with a deadline and kill.

## Reproduction

Run `python3 -B tests/task_proc.py` on x86-64 Linux after `make kern`. It
builds [the deadline runner](../../examples/spawn.kn) and
[a probe](../../tests/proc/probe.kn) and checks streams, statuses, signals,
`PATH` search, environment edits, working directories, stream modes, the
child's signal state and descriptors, group timeouts, large outputs, malformed
specs, argument checks and compile-time authority. It does not inject EINTR
or resource exhaustion.
