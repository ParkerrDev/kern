# Matched CLI study, edition 8

Keep all 84 [edition 7](edition7.md) entries, the [original design](design.md),
96 programs, 24 families, 160 answers per launch, both sessions and the
existing scoring rule. Change two things, and time every entry again in a
fresh permutation. Reuse no timings.

1. Metal's port uses short procedures, a form the language gained after
   edition 7, and its driver writes the output once.
2. Peak memory is read exactly, from one more launch per trial that is not
   timed. The timer and every time column are unchanged.

Both changes follow the edition 7 results, and the author of this study also
writes Metal. Read the Metal row with that in mind. Edition 7 stays published
with its archive for comparison. As before, the workloads and implementations
are deliberately selected, with correlated programs and a single host, and
neither inclusion nor a rank establishes a general language effect.

Apply Holm and simultaneous intervals to 83 planned elapsed-time comparisons
with C. The 3,486 possible pairs and alternate metrics remain exploratory.

## Metal

### Short procedures

In edition 7 Metal's programs averaged 105 source tokens and H0's averaged
57, so Metal ranked ninth on source and H0 first. A study of H0's programs
showed where the difference was: a declaration and a type for every local, a
semicolon per statement and a `return` at the end. None of that carries
information in a small integer procedure.

Metal then gained [short procedures](../../docs/tasks.md#short-procedures)
in commit f0b9ca1a. A `short { }` block in a task holds one procedure per
line. Its parameters and locals are the registers `a` to `z`, a first
assignment binds the lowest free register, statements need no semicolon and
the last expression is the result:

```
q0(a) b=a c=0 while b>0 {b/=5 c+=b} c
```

The compiler rewrites each line into an ordinary `proc` before it reads the
program, and `metal expand` prints that text. So a short procedure has the
same checks as any other: 64-bit integers, overflow, division by zero and a
bad index stop the program, and an unused or shadowed name is a compile
error. The [emitter](short.py) writes one statement for each statement of the
shared trees, in the formatter's canonical spacing.

The form was designed for this kind of program after seeing H0's result. It
is a feature of the language, documented and tested with the rest of it, but
it is fair to call it a response to this benchmark.

With it Metal's programs average 44 tokens under `o200k_base` and
`cl100k_base` and 52 under `p50k_base`. Metal's program is shorter than H0's
on 84 of the 96 programs, equal on 2 and longer on 10.

### Driver

Each entry's driver is its own and is not counted in the program tokens.
Metal's driver changed in two ways.

It collects the answers in a 4 KiB buffer and writes them once, where the
edition 7 driver made two `write` calls per answer, 320 in a launch. C, through
its buffered `stdout`, and Gig and Omega already wrote once.

It finds the program number by halving the range and then comparing at most
three numbers, because the task dialect has no integer switch. The edition 7
driver compared the number with each of the 96 in turn.

The compiler is the build of commit f0b9ca1a or later that the archive names
by its SHA-256. The build command is unchanged:
`./metal build Suite.kn --io --opt -o suite`.

## Memory

Editions 1 to 7 took peak memory from `ru_maxrss`, as the timer's `wait4`
returns it. That number cannot resolve a small program, for two reasons found
while studying why Metal, H0, Omega and Rattle all read between 504 and
524 KiB:

- It includes the launcher. `ru_maxrss` keeps the largest resident size the
  process has had, and the child is a copy of the timer until it calls
  `exec`. The timer links the C library, so about half a megabyte sat under
  every entry. Every small static program read as that floor.
- It is rounded by the kernel. Linux keeps a process's resident page count in
  per-CPU counters and `ru_maxrss` reads them without summing. On the 32-CPU
  host a reading can be up to 256 KiB short, and a program that never fills
  one batch reads zero.

Edition 8 keeps the timer for time and adds a [second launcher](../observe/peak.c)
for memory. It has no C library, so its own image is a few pages. It traces
the program only to stop it at exit, while its address space still exists,
and reads `VmHWM` from `/proc/PID/status`, which the kernel sums exactly. The
value recorded is the larger of that and `ru_maxrss`, which still covers a
program's child processes. Tracing stops a program at each `exec` and at
exit, so this launch is never timed.

Every trial is two launches with the same arguments: the timed one under the
unchanged timer, then the memory one. Both must print the expected bytes. The
`rss_kib` column holds the exact value. The scoring rule is unchanged: memory
points are `100 * C / (C + entry)` per program.

The effect is on the small entries. On the first measured block of session 1,
before this edition was collected, exact peaks across the 96 programs were:

| Entry | Lowest KiB | Median KiB | Highest KiB |
| --- | ---: | ---: | ---: |
| Metal | 52 | 56 | 64 |
| Omega (CathedralOS) | 68 | 72 | 80 |
| Gig | 180 | 188 | 228 |
| H0 | 208 | 216 | 224 |
| Omega | 152 | 220 | 228 |
| Sigil | 252 | 268 | 340 |
| Rattle | 260 | 278 | 304 |
| Truss | 272 | 278 | 288 |
| Alien | 272 | 288 | 3,160 |
| C | 2,076 | 2,084 | 2,092 |

Under the old reading all of these but C read about 520 KiB and their order
was noise. C reads higher than before, because its old value was rounded
down. Entries with large runtimes barely move.

Peak memory still includes startup and loaded libraries, so static and
dynamic linking still make small programs look different. The
[ranking without memory](https://metal-lang.org/leaderboard?scenario=omit_memory#stability)
remains the check on that.

The exact reading needs Linux on x86-64. A local run elsewhere falls back to
`ru_maxrss` and says so.

## Batch-size control

As in edition 7, the 24-program batch-size control is not part of this
edition.
