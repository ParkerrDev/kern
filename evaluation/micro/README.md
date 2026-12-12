# Public CPU kernel fixtures

This module expands the 30 BS-MICRO cases and six BS-ASM cases in the supplied [v0.1.0 catalog](../catalog/benchmark_suites.json). It checks the catalog SHA-256 before use. The 24 core cases each include one base request and a separate metamorphic control. The boundary and machine cases include additional vectors. There are 255 vectors in all.

Run from the project root with Python 3.10 or later.

```sh
python3 -m unittest discover -s evaluation/micro -v
python3 -m evaluation.micro --all
python3 -m evaluation.micro --core
python3 -m evaluation.micro --suite BS-ASM
python3 -m evaluation.micro --case BS-MICRO-0001 --emit inputs
python3 -m evaluation.micro --case BS-MICRO-0001 --check outputs
```

The last command requires observed outputs. For each JSON line, invoke the chosen implementation through a separately reviewed adapter for the named operation. Give it `inputs/<id>/<label>.in` and save its full binary reply as `outputs/<id>/<label>.out`. The checker regenerates inputs and expected bytes in memory. A missing, extra, truncated, extended or incorrect reply fails the comparison. The input directory must be new. A successful comparison still leaves the catalog status at `NOT_RUN`.

These public development controls have no withheld cases or machine-level authority. They do not measure speed, check an adapter's fidelity, establish memory access safety or replace proof of actual loaded instructions. Keep crash, timeout, exit, output and register observations separately. Any timed protocol must declare its exact boundary and match setup, work and sinks on both implementations. Only the core base request represents the named performance input. The transformed input is an additional correctness check.

## KERNMIC1 binary interface

The first eight bytes are ASCII `KERNMIC1`. Five little-endian unsigned 64-bit words follow, in order.

1. Byte offset to the active regions in both buffers.
2. Active byte count `n`.
3. Full left buffer length.
4. Full right buffer length.
5. Scan needle in the range 0 through 255. Other operations ignore it.

The left and right buffers follow without padding. Treat each as a distinct allocation. The adapter aligns each allocation base to 16 bytes, then applies the offset. Offset one deliberately exercises unaligned access. Decode words as little-endian even when unaligned. The operation comes from the recipe.

A reply starts with a single status byte. Success is 0. Failure replies consist only of the status byte. Return 4 for a malformed header, length mismatch, needle outside the byte range or invalid record shape. After validating the envelope, check each used buffer with `offset <= length` and `n <= length - offset` before forming addresses. Return 1 on failure. Then check record shape. For decimal lines, first require a final LF when nonempty, then check syntax and range in line order. Return 2 for syntax errors and 3 for overflow. Discard all partial results on error.

| Operation | Active input and required work | Success payload |
| --- | --- | --- |
| `byte_scan` | Find the first equal byte in the left region. | u64 index relative to the region or `n` if absent |
| `byte_copy` | Copy the left region to the disjoint right region. Preserve both prefixes and suffixes. | Full post-call left buffer followed by full post-call right buffer |
| `byte_compare` | Unsigned lexicographic order of the two regions. | Signed i64 of -1, 0 or 1 |
| `integer_parse` | Zero or more ASCII decimal integers. Each has an optional minus sign, 1 to 19 digits including any leading zeros, and LF. | One signed i64 per input line, in order |
| `checked_add_loop` | Signed i64 words accumulated from zero. Every prefix sum must fit i64. | One signed i64 |
| `modular_add_loop` | Unsigned u64 words accumulated from zero modulo 2^64. | One u64 |
| `stable_sort` | Records of u32 key and opaque u32 tag. Sort by ascending key while retaining input order within ties. | Sorted records |
| `hash_map_lookup` | Each record holds four u32 values, key, value, first query and second query. Insert all records in order, replacing on duplicate keys. Then look up every query in record order, first query then second. | Per query, one presence byte (0 or 1) immediately followed by a u32 value, zero if absent |

In the collision fixture the table has 512 initial buckets. Use the low nine bits of the key as the initial bucket index. The 256 distinct keys and both query types all start at bucket zero. A comparison using another hash must disclose the change and cannot claim this collision profile.

## Primitive contracts

Both ISA variants receive identical portable vectors. The target and raw-byte requirement stay in the original case metadata. The following proposed leaf interfaces use integer arguments in System V AMD64 registers RDI, RSI, RDX with result RAX, or AAPCS64 X0, X1, X2 with result X0. Inputs are listed in order. Require the baseline integer ISA only, aligned caller stack, disjoint valid memory and intact return state. The allowed scratch registers here are RAX, RCX, RDX, RSI, RDI and R8 through R11 on x86-64, or X0 through X17 on AArch64. Arithmetic flags may change. Preserve all other registers and caller state. No additional stack storage, calls or system operations are needed. An implementation must supply its exact clobbers and memory effects.

- `modular_u64_add(a, b)` takes the two u64 words from the left region and returns their sum modulo 2^64. A valid request has exactly 16 active bytes. Both targets require raw bytes.
- `bounded_byte_scan(src, n, needle)` reads only inside the source interval and returns the `byte_scan` result. The needle is zero extended to u64.
- `bounded_byte_copy(dst, src, n)` copies exactly `n` bytes, writes only the destination interval and returns `n`. The adapter must check the return count and serialize the two post-call buffers as for `byte_copy`.

For both pointer interfaces `n=0` permits no data access. Invalid ranges must be rejected by the adapter before any native invocation. Do not intentionally call a primitive outside its preconditions. The cases test exact and guarded lengths, word boundaries, NUL and high bytes, offset one, short buffers and a wrapped length. Proving absence of an overread still requires ISA evidence. An extra read can leave all returned bytes unchanged.

## Reproduction and review

[generate.py](generate.py) derives input bytes from SHAKE256 of the ASCII text `KERNMIC1/<seed>/<operation>/<size>`. The catalog supplies 1701 for core inputs and 1702 for boundary conditions. Public scan and copy primitive vectors use 1703. Numeric transforms, fixed malformed cases, complete record layout and output rules are versioned in the source. [oracle.py](oracle.py) implements those rules externally using unbounded integer arithmetic and standard byte operations.

The core control verifies complement invariance for scan, complemented copies, sign reversal under operand exchange, reversed parse results, order-independent sums on bounded inputs, stable ordering under tag complementation and swapped lookup answers. The six boundary templates cover unaligned, empty, single, equal, reversed and colliding data. Controls also cover malformed decimal fields, out-of-range values, intermediate sum overflow and truncated records.

The JSONL manifest includes the original case, catalog digest, generator, oracle, harness and protocol document hashes, plus byte counts and SHA-256 for every input and expected answer. The recipe digest covers sorted compact ASCII JSON of that object. The independent content regression in [test_micro.py](test_micro.py) also pins the ordered vector inventory. A future authorized change must retain the previous digests and evidence. Public functional fixtures remain separate from the externally controlled freeze.
