# Inflate an APNG frame

Include [inflate_storage.kn](inflate_storage.kn) with the task storage and [inflate.kn](inflate.kn) before the caller. Supply two byte buffers named `compressed` and `inflated`. Concatenate the compressed bytes for one frame at offset zero, excluding chunk headers and frame sequence numbers. For noninterlaced RGBA8, call `inflate(n, height * (1 + 4 * width))` where `n` counts the compressed bytes, including the zlib header and checksum.

A return value of zero makes exactly the requested bytes available at offset zero in `inflated`, including each scanline's filter byte. On status 64 discard the output. A failed call can leave a partial frame in the buffer. The next call starts a new stream without retaining history.

Metal Lang accepts one [zlib stream](https://www.rfc-editor.org/rfc/rfc1950) with a valid header, no preset dictionary and a matching Adler-32. It handles stored, fixed and dynamic [DEFLATE blocks](https://www.rfc-editor.org/rfc/rfc1951#section-3.2). It checks that every match fits the available history and the advertised window. Length 258 requires code 285 as listed in [section 3.2.5](https://www.rfc-editor.org/rfc/rfc1951#section-3.2.5). Some decoders also accept code 284 with all five extra bits set. Metal Lang rejects this encoding and any trailing bytes.

Each call accepts up to 16 MiB of compressed data, 65,536 blocks and 16,781,056 decompressed bytes. This accommodates 2,048 by 2,048 RGBA8 pixels plus 3,840 filter bytes in the seven Adam7 passes. Smaller caller buffers reduce those limits. The caller must bound the sum of work across frames, verify PNG chunks and unfilter the resulting scanlines.

Run `python3 -B -m unittest rune.apng.test_inflate` with the cross compiler and `qemu-aarch64-static`. The tests compare decoded bytes with Python's zlib and construct individual bitstreams for rare and rejected cases. The task has runtime checks. It has no machine-checked proof of decoding correctness.
