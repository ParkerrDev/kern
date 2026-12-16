# Locate a native file offset

On x86-64 Linux, assemble the locator from the repository root. It uses Linux syscalls and never executes the artifact.

```sh
mkdir -p build
as --64 native/locate/locate.s -o build/locate.o
ld -o build/metallang-locate build/locate.o
./metallang build bench/clamp.kn --no-solver --map -o build/clamp
build/metallang-locate bench/clamp.kn build/clamp.kmap build/clamp 0xb0
```

With the current emitter the first instruction of that example starts at offset 176. The command prints

```text
bench/clamp.kn:1
fn main(x) = min(max(x,0),100)
```

Supply a decimal or hexadecimal byte offset from the beginning of the compiler artifact. For a linked network program, supply the original KTM1 module and a module-relative offset. A process address needs translation to a file offset first. Output preserves the path and source bytes and ensures a final LF. Exit 2 covers invalid arguments, stale inputs, unmapped offsets or an I/O failure.

## KMAP0001

All integers are little-endian unsigned 64-bit values. CRC fields contain zero-extended Castagnoli CRC-32C.

| File offset | Contents |
| ---: | --- |
| 0 | Eight ASCII bytes `KMAP0001` |
| 8 | Source byte length |
| 16 | CRC of the complete source |
| 24 | Byte length of the sealed Metal Lang ELF or KTM1 artifact |
| 32 | CRC of the artifact excluding its final four-byte checksum |
| 40 | Row count N |
| 48 | N pairs of start offset and one-based source line |
| 48 + 16N | CRC of all preceding map bytes |

Each start is inclusive. The next row ends the interval. The optional final row with line zero marks the first unmapped byte after user code. Without a sentinel the last interval ends immediately before the artifact checksum. Offsets before the first row are unmapped. All rows are validated, including those after the requested offset. Source lines can repeat or decrease.

The locator checks regular-file sizes, the artifact envelope, its trailer and the map bindings. It accepts up to 8 MiB of source, 16 MiB of sealed image and 1,048,576 rows. Native x86-64 and AArch64 artifacts use the same map format. The locator checks structural integrity only. CRC-32C can detect accidental corruption but cannot authenticate provenance or prove a source association. Hashing the whole sealed artifact including its checksum would give the same constant residue for different valid images.

Run `python3 tests/locate.py --full` for independent synthetic controls, including all three size limits at once. Supply `build/metallang-locate` before `--full` to exercise an existing build.
