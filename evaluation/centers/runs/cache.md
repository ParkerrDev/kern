# Saving the first byte of a palindrome run

At 4,096 inputs, reversing the guard from `l > 0` to `0 < l`
cut paired median time by 7.6% to 11.4% for the cached loop.
Saving the byte itself gave mixed results. The 155-token reload
version fits the 160-token C budget with five tokens to spare.

## What changes

Each program reserves 257 bytes, copies an argument of up to 256
bytes and writes zero immediately after its last byte. Linux arguments
cannot contain zero. Consequently, comparing a byte inside the run
with the terminator always fails. So does comparing the byte on the
left of the run with the terminator on its right. The outer loop stops
on zero, including for an empty argument. Every program still checks
the array bounds. A 257-byte argument fails the terminator store and
a 258-byte argument fails the copy. Neither prints a partial total.

[RunEnd.lean](../../../proofs/RunEnd.lean) checks the three guards
under those assumptions. The [previous proof](start.md) supplies
the run length and the outward counting rule. These models assume
a correct argument copy and byte reads.

The four new programs change two things independently.

| Left guard | Save the first byte | Reload it |
|---|---|---|
| `0 < l` | [cache.kn](cache.kn) | [reload.kn](reload.kn) |
| `l > 0` | [cache_gt.kn](cache_gt.kn) | [reload_gt.kn](reload_gt.kn) |

The [x86-64 classifier](../../../src/task_registers.s) treats a loop
starting with `while ID >` as a possible descending fill. In this
argument-processing procedure that decision keeps locals in the
stack frame. With the equivalent reversed comparison the optimized
compiler uses registers. In cache.kn it loads the run byte into R11D
at file offset `0x3a5` before the inner loop at `0x3ae`. In cache_gt.kn
it stores that byte at RBP minus 32 and reloads it at `0x3c7`.
Code layout and other register choices also change.

## Results

Each cell lists session one and session two. Build, empty launch
and single input times are microseconds per command. Batch times are
microseconds per input including launch and output.

| Program | Tokens | Bytes | Build | Empty | Single | Field 256 | Fresh 256 | Field 4,096 | Fresh 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [cache.kn](cache.kn) | 160 | 1,671 | 287.067 / 285.335 | 168.196 / 180.035 | 190.325 / 178.129 | 1.055 / 1.046 | 1.051 / 1.053 | 0.308 / 0.321 | 0.320 / 0.325 |
| [reload.kn](reload.kn) | 155 | 1,652 | 277.884 / 278.422 | 172.604 / 187.221 | 180.606 / 181.509 | 1.089 / 1.040 | 1.061 / 1.036 | 0.306 / 0.321 | 0.327 / 0.325 |
| [cache_gt.kn](cache_gt.kn) | 160 | 1,700 | 287.724 / 297.036 | 173.555 / 182.821 | 182.479 / 177.503 | 1.147 / 1.085 | 1.106 / 1.119 | 0.342 / 0.345 | 0.356 / 0.360 |
| [reload_gt.kn](reload_gt.kn) | 155 | 1,689 | 297.897 / 294.814 | 174.142 / 177.593 | 172.859 / 178.970 | 1.094 / 1.093 | 1.100 / 1.085 | 0.342 / 0.343 | 0.361 / 0.363 |
| [start.kn](start.kn) | 158 | 1,654 | 284.637 / 294.454 | 176.798 / 184.708 | 180.392 / 177.463 | 1.105 / 1.043 | 1.072 / 1.074 | 0.327 / 0.329 | 0.343 / 0.336 |
| [short.c](short.c) | 170 | 16,024 | 34813.074 / 36270.125 | 329.356 / 348.396 | 350.821 / 345.248 | 1.647 / 1.608 | 1.631 / 1.668 | 0.289 / 0.299 | 0.300 / 0.296 |
| [centers.c](../centers.c) | 160 | 16,024 | 33229.137 / 34075.253 | 332.691 / 344.963 | 344.791 / 337.692 | 1.717 / 1.693 | 1.764 / 1.708 | 0.342 / 0.336 | 0.342 / 0.352 |
| [short.go](short.go) | 136 | 2,392,878 | 104990.761 / 102253.614 | 717.290 / 730.312 | 744.236 / 720.652 | 3.145 / 3.146 | 3.134 / 3.249 | 0.417 / 0.429 | 0.437 / 0.444 |

Each entry below is the median of paired cache.kn times divided by
the peer time in the same block. Values below one favor cache.kn.

| Peer | Build | Empty | Single | Field 256 | Fresh 256 | Field 4,096 | Fresh 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| reload.kn | 1.0439 / 1.0401 | 0.9910 / 0.9907 | 1.0071 / 0.9783 | 0.9912 / 0.9939 | 0.9650 / 1.0265 | 0.9940 / 0.9866 | 1.0327 / 0.9956 |
| cache_gt.kn | 1.0081 / 0.9229 | 1.0158 / 0.9977 | 1.0117 / 0.9858 | 0.9088 / 0.9470 | 0.9424 / 0.9509 | 0.9089 / 0.8942 | 0.9240 / 0.8856 |
| reload_gt.kn | 0.9572 / 0.9698 | 0.9817 / 1.0091 | 1.0287 / 0.9747 | 0.9435 / 0.9487 | 0.9561 / 0.9843 | 0.8998 / 0.9071 | 0.9135 / 0.8890 |
| start.kn | 1.0081 / 0.9779 | 0.9798 / 0.9942 | 1.0178 / 0.9713 | 0.9558 / 0.9799 | 0.9798 / 0.9993 | 0.9695 / 0.9668 | 0.9606 / 0.9419 |
| short.c | 0.0084 / 0.0077 | 0.5161 / 0.5040 | 0.5238 / 0.5084 | 0.6419 / 0.6420 | 0.6282 / 0.6370 | 1.0602 / 1.0534 | 1.0900 / 1.0886 |
| centers.c | 0.0086 / 0.0083 | 0.5095 / 0.5083 | 0.5271 / 0.5233 | 0.6124 / 0.5992 | 0.6043 / 0.6189 | 0.9211 / 0.9331 | 0.9375 / 0.9301 |
| short.go | 0.0027 / 0.0027 | 0.2399 / 0.2468 | 0.2504 / 0.2467 | 0.3314 / 0.3234 | 0.3298 / 0.3323 | 0.7460 / 0.7405 | 0.7443 / 0.7340 |

Against short.c, cache.kn won 9 and 16 of 48 large field blocks
and 10 and 6 of 48 large fresh blocks. Its paired median time was
5.3% to 9.0% higher. At 256 inputs it took 35.8% to 37.2% less time.
Against reload.kn the large fresh result changed direction between
sessions. These measurements do not establish a benefit from caching.

## Replay

The [runner](start.py) uses the same schedule and input pools as
[the earlier experiment](start.md). It substitutes the four new
programs for four controls. Each group of eight blocks balances
positions and ordered neighbors. The [tests](test_start.py) replay
the schedules, source costs, image hashes, individual and grouped
answers for 2,901 inputs, both oversized inputs, and the Lean proofs.
Metal checks cover both build modes on native x86-64 and emulated
AArch64. The times cover optimized Linux x86-64 programs only.

[Session one](cache1.json.gz) and [session two](cache2.json.gz)
ran on CPU 10 of the same shared machine. Both recorded CPU pressure,
an increasing CPU throttle counter and GPU throttling. Session two
also recorded I/O pressure. These local measurements cover one task
and have no independent acceptance result.

Use the [field toolchains](../../field/README.md). Choose unused paths
for new measurements and keep the host traces private.

```sh
make metal metal-cross build/metalfmt
export GOMAXPROCS=1 GOFLAGS=-p=1
.venv/bin/python -m unittest evaluation.centers.runs.test_start
.venv/bin/python -m evaluation.centers.runs.start --cache
for i in 1 2; do
  nice -n 15 taskset -c 8,10 .venv/bin/python -m evaluation.centers.runs.start --cache --session "$i" --cpu 10 "build/cache$i.json.gz"
done
```
