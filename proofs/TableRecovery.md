# Finding a changed bit in KTB1

Run `lean -j1 -DwarningAsError=true proofs/TableRecovery.lean`.
The [Lean model](TableRecovery.lean) uses the standard library and reduces
the finite checks in the kernel. It models a list of body bits in processing
order and a 32-bit little-endian checksum. The body includes the header and
column metadata. The initial state and final XOR are both 0xffffffff.

## What the proof establishes

For any valid model file up to 11,276,428 bytes, including the stored checksum,

* `recoverable` proves that every one-bit change gives a nonzero discrepancy.
  The search reaches a matching block and offset, and toggling that bit
  restores the exact original file.
* `exact_repair` proves that **any** in-range match restores that file.
* `reject_pair` proves that changing any two distinct bits leaves a nonzero
  discrepancy. An ordinary CRC check therefore rejects the pair.

For example, the sales table has 46 bytes. The most significant bit of its
last byte has distance zero from the end. The first bit in the file has
distance 367. The public command reports the position from the start, so
it reports 0 for the latter change.

## Why the lookup works

XOR the computed CRC with the stored checksum to get the discrepancy.
The last 32 file bits, visited backwards, have contributions 0x80000000,
0x40000000 and so on down to 1. The next contribution is 0xedb88320,
the reflected IEEE polynomial. Every further step shifts right by one
and XORs that polynomial if the outgoing bit was set. `body_flip`,
`checksum_flip` and `impact` show that this sequence works for any data.

The high bit tells the inverse step which branch to undo. The search
indexes the first 4,096 contributions, then moves the observed discrepancy
back 4,096 steps per probe. `jump_basis` and `jump_linear` justify computing
that jump on 32 basis vectors and combining them by XOR. The implementation
groups them into four byte tables. `match_iff` and `covered` justify the
search and the final partial block.

### Why two positions cannot have the same contribution

If two states repeat, their distance is a positive return time of the
inverse transition on 1. `power_walk` shows how to compute a long walk
by repeated squaring. The kernel checks a return at 4,294,967,295 steps
and a non-return at that number divided by each of 17, 257 and 65,537.
The Euclidean algorithm shows that the greatest common divisor of two
return times is itself a return time. Each of those three prime factors
must therefore divide every return time. Their product is 286,331,153,
larger than the 90,211,424 bits the recovery search accepts. The proof
needs only this lower bound.

## Trust boundary

The model concerns one or two distinct inversions and an unchanged length.
A CRC alone cannot establish that a proposed correction is the intended
file. An independently retained SHA-256 is required even when the CRC
already matches. The proof does not verify the Python implementation,
the library CRC or SHA-256, the digest's provenance, the query engine or
the filesystem. The [fault campaign](../bench/recovery) checks the live
Python reader against fixed inputs and expected answers.
