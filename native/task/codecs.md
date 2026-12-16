# Native byte decoders

A Linux task can read a directory record, decode one entropy stream, execute a Zstandard sequence block or update an XXH64 checksum without a foreign library. See [lgrep](../../utilities/lgrep.kn) for frame handling. These operations work on x86-64 and AArch64. The WebAssembly target rejects them with E09.

The next three operations decode compressed data. All arguments naming storage must be byte buffers. The compiler checks permissions and rejects any use of the same allocation for a mutable argument and another argument, including through reborrows. Two read-only inputs may share storage. The runtime uses declared capacities independently of any sizes supplied by the caller.

The return value is 0 for success or 1 for invalid arguments or an invalid stream. Test the result before consuming output. An error can leave part of the destination or scratch data written. The operations validate memory accesses and stream consumption. The caller supplies the meaning of the tables, checks frame headers and verifies the optional checksum.

## huffread(out, input, book)

Decode one or four independent reverse bit streams. Only `out` is writable. The first 64 bytes of `book` contain little-endian unsigned 32-bit fields.

| Byte offset | Meaning |
| ---: | --- |
| 0 | First output byte |
| 4 | Decoded byte count |
| 8 | Table depth from 1 to 11 |
| 12 | Stream count, 1 or 4 |
| 16 + 8i | Lower bit bound of stream i |
| 20 + 8i | Initial exclusive upper bit bound of stream i |

Bit zero is the low bit of byte zero. With four streams, each of the first three writes the ceiling of one quarter of the total. The fourth writes the remainder. The first three must fit. A stream with zero output must contain zero data bits.

The table at byte 64 has 2^depth entries of two bytes each. The first byte is the decoded symbol and the second is the number of bits consumed, from 1 through depth. The index consists of the depth bits immediately below the cursor. A shorter code occupies every index with that prefix. Each stream must consume its exact bit range. The lower bound must be at least depth. The byte containing the initial cursor and the next three bytes must fit inside the input allocation. These guards permit a four-byte load even on the last symbol.

## zstdseq(history, plan, input, literals)

Decode one nonempty block of sequences. The caller has already read the initial states from the bit stream. History and plan are mutable. Input and literals are read-only. Each literal run precedes its match. The caller handles any trailing literals separately.

The first 64 bytes of the 12,352-byte plan contain little-endian unsigned 32-bit fields.

| Byte offset | Meaning |
| ---: | --- |
| 0 | Initial history position, replaced with the final position |
| 4 | Exclusive output limit, at most the history capacity |
| 8 | Maximum backreference distance |
| 12 | Available literals, with four additional bytes of padding in their allocation |
| 16, 20 | Lower bit bound and initial exclusive upper bit bound in the input |
| 24 | Sequence count from 1 through 98,047 |
| 28, 32, 36 | Three repeat distances, newest first, updated in place |
| 40, 44, 48 | Initial literal length, match length and offset states |
| 52 | Number of literals consumed, returned on success |
| 56 through 63 | Scratch |

The input must have eight accessible bytes starting at the byte containing the initial cursor. Bit numbering is the same as for `huffread`. The last sequence must consume the remaining bits exactly.

There are 1,536 slots at byte 64. Each slot holds a 32-bit baseline, a 16-bit next-state base, a transition width byte and an extra-bit count byte. Multibyte fields are little endian. The caller builds the finite state entropy tables and initializes every reachable slot.

| State | Slot range | Maximum transition bits | Maximum extra bits |
| --- | --- | ---: | ---: |
| Literal length | 0 through 511 | 9 | 16 |
| Offset | 512 through 767 | 8 | 31 |
| Match length | 1,024 through 1,535 | 9 | 16 |

Read extra bits in offset, match, literal order and add each to the corresponding baseline. The offset code must be nonzero and fit 32 bits. Apply the [Zstandard repeat-distance rules](https://www.rfc-editor.org/rfc/rfc8878.html#section-3.1.1.5) using the resolved literal length. Match length must be at least three. Copy forward from a positive distance within the retained window and produced history. Overlap is intentional. Before each subsequent sequence, read transitions in literal, match, offset order. Add the field to the next-state base and check membership before indexing the next slot.

## crcbytes(input, start, n, prior)

Compute CRC-32/ISO-HDLC over a byte slice. Pass 0 to begin a stream or a previous result to continue it. An empty slice returns the prior checksum. The result is an `i64` between 0 and 4,294,967,295. The checksum of ASCII `123456789` is 3,421,780,262. The input can be a shared borrow. A negative offset or length, a slice exceeding the declared buffer or a prior outside that 32-bit range fails before any input read. The native task adapter rejects negative helper results. WebAssembly checks the full 64-bit arguments before reading the slice. A bad argument traps, so the stream host discards any earlier output.

The reflected polynomial is `0xedb88320`. The helper complements the incoming and outgoing state. This is the CRC used by gzip and PNG. The compiler's own artifact checks use CRC-32C, which has a different polynomial. Neither checksum authenticates content.

On x86-64, inputs under 128 bytes use a byte table. For larger slices CPUID leaf 1 ECX bit 1 selects carryless multiplication when available. Each batch combines four 16-byte lanes with the next 64 bytes. Two products per lane advance the low and high halves by 512 and 448 bit steps. After the last batch, strides of 128 and 64 merge the lanes. The byte table handles the final vector and remaining bytes. The AArch64 implementation uses four byte tables for each complete word, then consumes individual bytes. It uses base ARMv8-A instructions.

WebAssembly uses the same four-table recurrence as AArch64. The [linker](../../src/wasm_stream.s) reserves 4,096 bytes after the task lists and before any SIMD shuffle controls, only when the program calls `crcbytes`. That storage counts against the task limit. The [helper](../../tools/wasm_ops.py) accepts unaligned words and reads the remaining zero to three bytes one at a time. [Rune playback](../../rune/playback) uses it to check PNG chunks.

[Ten Lean theorems](../../proofs/CrcBytes.lean) cover the reflected recurrence, its linearity, polynomial folding, the four constants, the initial batch bound, the word recurrence and the table lookup bound. The product model uses natural numbers. With a 64-bit operand and a 32-bit multiplier the highest product bit is at most 94. The model assumes correct extraction of each lane and carryless products. It omits the machine code, feature dispatch and table generation. [Direct tests](../../tests/crcbytes.py) compare whole and split results and unmodified input against zlib for every length through 512 bytes, individual bits in three batches and every seed bit. They exercise both compiler modes, x86-64 emulation with and without the extension, native x86-64 and emulated AArch64. The [WebAssembly checks](../../tests/wasm_crcbytes.mjs) reuse those zlib answers, inspect all 1,024 table entries and exercise chunks with and without SIMD, task exports and late faults. Run `make -j1 task-test` to replay them.

## xxhstripes(state, input, start, n)

Update four XXH64 accumulators in the first 32 bytes of the mutable state. The input slice must fit and its length must be a multiple of 32. For each stripe, independent lanes read little-endian 64-bit words. Each lane adds the word times 14029467366897019727, rotates left by 31 and multiplies by 11400714785074694791. Arithmetic wraps modulo 2^64. The caller initializes the accumulators and handles the final incomplete stripe and digest. The [XXH64 specification](https://github.com/Cyan4973/xxHash/blob/dev/doc/xxhash_spec.md) defines those steps.

Run `make -j1 task-test grep-test` for [direct operation checks](../../tests/codec_ops.py) and end-to-end decoding. [Proof coverage](../../proofs/Search.md#zstandard) describes the checked arithmetic and remaining assumptions.

## dirrecord(packet, position, limit)

Read one Linux directory record from a byte buffer. Pass the absolute start of the record and the exclusive end returned by [entries](fs.md#directory-records). The reader takes no filesystem action, requires only a shared borrow and writes no bytes. It works on Linux x86-64 and AArch64. WebAssembly rejects it with E09.

A result of 20 or more encodes two unsigned 16-bit fields. Advance by `bit(entry,65535)`. The name begins at `position+19` and has `shr(entry,16)` bytes. A zero length marks the two dot entries, which the walker skips. Check the result before accessing the type at `position+18`. The caller decides when the type is usable and whether to query metadata.

| Result | Condition |
| ---: | --- |
| 0 | The position or limit is outside the buffer, the range is reversed or fewer than 20 bytes remain. |
| 1 | The little-endian record width at offset 16 is below 20 or exceeds the returned range. |
| 2 | A slash occurs before the first zero in the name field. |
| 3 | The name is empty or there is no terminator inside the record. |

The first zero ends the scan. Padding may contain any byte. A separate alignment requirement, if needed, belongs to the caller. The [arithmetic and byte-list model](../../proofs/Traversal.md#directory-records) covers field extraction and the scan. [Direct checks](../../tests/dirrecord.py) compare both native implementations with a reference.
