# Resetting a running counter

Three programs find the longest contiguous run of equal bytes, strictly
increasing digits or alternating digit parity. The fourth finds the
maximum sum over consecutive digits after subtracting five from each,
allowing the empty interval. All four sum the answers across arguments.

The optimized x86-64 backend now selects zero with a conditional move
when the entire true arm clears a promoted local. It retains the original
comparison, including any checked reads and overflow branches. A move
of zero into EAX preserves the flags. The conditional move uses the
original predicate and writes the full 64-bit register. The emitter
checks the destination and exact XOR encoding, relocates the assignment
map row and keeps the normal invalidation of range facts. A compound
body, else arm, short-circuit join or nonzero assignment cannot use this
rule. The baseline and Arm64 emitters are unchanged.

## Same source, different compiler

The reset sessions compare the new compiler with 07849c18, GCC and Go.
Each cell shows the median within-block elapsed time ratio in sessions
one and two. Lower favors the new Metal executable. The C and Go ratios
use 4,096 inputs. Times include argument handling and printing one sum.

| Task | Metal / prior at 256 | Metal / prior at 4,096 | Metal / GCC | Metal / Go |
| --- | ---: | ---: | ---: | ---: |
| Equal bytes | 0.927 / 0.947 | 0.939 / 0.910 | 0.899 / 0.880 | 0.661 / 0.649 |
| Increasing | 0.972 / 0.960 | 0.940 / 0.951 | 0.872 / 0.897 | 0.661 / 0.608 |
| Alternating | 0.906 / 0.940 | 0.948 / 0.923 | 0.913 / 0.898 | 0.696 / 0.675 |
| Maximum sum | 0.952 / 0.993 | 0.898 / 0.907 | 0.862 / 0.877 | 0.616 / 0.626 |

Across these four programs Metal took less time than the prior compiler
in 78 of 96 batch pairs at 256 and 85 of 96 at 4,096. At 4,096 it also
won 93 of 96 against GCC and 96 of 96 against Go. Some ranges include
parity. For increasing runs the second through eleventh observations
against the prior compiler were 0.874 to 1.050 and 0.869 to 1.043.
Each task had lower paired median build, empty-launch and single-input
costs than GCC and Go. Against prior Metal those three phases were mixed.
Build commands used different compiler paths and warm caches.

| Task | Metal tokens | C tokens | Go tokens | Metal executable bytes |
| --- | ---: | ---: | ---: | ---: |
| Equal bytes | 162 | 174 | 133 | 1,402 |
| Increasing | 162 | 174 | 133 | 1,402 |
| Alternating | 166 | 178 | 137 | 1,408 |
| Maximum sum | 149 | 161 | 127 | 1,404 |

These are full formatted source counts with o200k_base. They exclude
development effort. The four Metal programs have identical file sizes
before and after the compiler change. The compiler grew by 40 bytes.
Other destinations with two-byte XOR instructions can grow by a byte.

## Same compiler, different source

The three new run calculations carry the previous byte or its low bit.
They reset on a break, then increment unconditionally. On the first
iteration the old length is zero, so any placeholder produces length
one. Empty inputs return zero. The source sessions pair these forms
with the compact field Metal and original field C and Go programs.
Maximum sum already used a reset and stays out of this comparison.

| Task | New / compact at 256 | New / compact at 4,096 | Metal bytes saved |
| --- | ---: | ---: | ---: |
| Equal bytes | 0.910 / 0.895 | 0.773 / 0.829 | 77 |
| Increasing | 0.925 / 0.940 | 0.831 / 0.833 | 77 |
| Alternating | 0.880 / 0.858 | 0.802 / 0.764 | 107 |

The new Metal forms won 64 of 72 pairs at 256 and 72 of 72 at 4,096.
This comparison includes the interaction with the compiler rule. Do
not add the two studies' percentages. Across the original 48 programs
in both full and compact forms only maximum sum changed machine code.

## Scope and replay

Each session excludes one warmup per phase and program. The four-entry
compiler schedule uses eight builds, the six-entry source schedule six.
Both use 12 empty launches, 24 single inputs, 12 batches of 256 and
12 of 4,096. Each cycle balances launch positions and ordered neighbors.
The runner checks all replies and rebuild hashes. The summary prints
microseconds per command for the first three phases and per argument
for the last two, then paired medians, second and penultimate ratios
and counts below one. The raw files include timing counters and hashes.

These tasks were chosen after inspecting earlier results. All sessions
recorded CPU and I/O pressure and throttling. The first reset session
also recorded memory pressure. Predictable branches on other inputs
may perform differently. The results are local, with no independent
holdout or acceptance decision. The frozen field study stays separate.

GuardedReset.lean proves conditional state equivalence given the original
predicate or trap, the length bound and the run recurrence for arbitrary
break predicates. Machine encodings and map behavior are tested separately.
The run fixtures use nonempty byte strings for equality and ASCII digits
for the other tasks, through 256 bytes. The extra checks include empty
strings, all strings over 0, 1 and 9 through length eight, longer patterns
and a failing 257-byte argument.

Use Linux x86-64, GCC 16.2.1, Go 1.26.11, tiktoken 0.14.0, the repository
Lean toolchain and qemu-aarch64-static. Build the prior compiler separately
at 07849c18 and set PRIOR to its absolute path. Choose a free core and
fresh output paths. Keep the detailed host observations private.

```sh
make metal metal-cross build/metalfmt build/kern-frame
PYTHONPATH=. python3 tests/checked_choice.py
python3 -m unittest evaluation.streaks.test_streaks
GOMAXPROCS=1 GOFLAGS=-p=1 python3 -m evaluation.streaks.check --prior "$PRIOR"
python3 -m evaluation.streaks.summary
for i in 1 2; do
  nice -n 15 python3 -m evaluation.streaks.run --cpu 10 --session "$i" --prior "$PRIOR" "build/reset$i.json"
done
for i in 1 2; do
  nice -n 15 python3 -m evaluation.streaks.run --cpu 10 --session "$i" "build/source$i.json"
done
```
