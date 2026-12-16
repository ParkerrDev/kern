# Counting variable fields inside a Wasm loop

The new [Metal Lang loop](scan_rows.kn) beat b700700 on all four engines for 64 bytes, 0 to 127 bytes and 0 to 15 bytes in both runs. In Node the median for the shortest fields fell from 10.182 to 6.667 ms per 1,048,576 queries. Rust still led at 5.144 ms. At 64 bytes Metal Lang fell from 6.196 to 4.601 ms and AssemblyScript led at 3.891 ms.

The cost shows up in longer fields and larger programs. At 128 to 255 and 384 to 511 bytes the loop still calls the checked helper after testing the length. Node took 3.9% and 3.3% longer than b700700, respectively. The Metal Lang driver grew from 1,146 to 1,634 bytes for one eligible site. The optimized Node caller grew from 500 to 1,232 instruction bytes. None of the SDK modules changed.

Metal Lang led the best of five peer builds in five cases, tied once and trailed in 14. A full repeat with the same binaries gave four leads, two ties and 14 losses. In the first Chromium schedule at 64 bytes, identical Metal Lang instances recorded 7.0 and 4.7 ms. Repeating the whole comparison gave 4.6 and 4.6 ms in that schedule. Both runs remain below. The observer recorded CPU and I/O pressure and a rising throttle counter in both, plus memory pressure in the repeat. Small differences, including the Node lead at 128 to 255 bytes, fall within the variation between identical builds.

The earlier [helper study](fields.md) used a common Wasm caller or called from JavaScript. This study compiles the caller in each language. Results from the two setups should be read separately.

## What the loop does

Each timed block calls one Wasm function that computes 1,048,576 byte counts. The [Metal Lang source](scan_rows.kn) computes a starting position, a length and a key for every row, then stores the result as a 32-bit integer. The timed code includes the loop, counter and output writes. The [driver](scan_rows.js) fills the output with an impossible value beforehand. Outside timing, it checks **every** answer against an independently computed histogram, including warmups, and verifies the input is unchanged.

All builds import the same 69 pages of memory. The input starts at 80, the output at 327,680. Starts cycle through all 16 byte offsets, lengths change every 16 queries, and the key changes every 2,048 queries. Each block uses all 256 keys. The 64-byte case passes a runtime width and a zero mask. The raw name `aligned` describes that length. Addresses vary. The other cases exercise every length equally in the stated range. Only a small prefix of one resident buffer is read repeatedly. Streaming files, cold starts, JavaScript calls per field and larger working sets need separate measurements.

The [build script](scan_build.py) compiles the [C and C++](scan_rows.c), [Rust](scan_rows.rs), [Zig](scan_rows.zig) and [AssemblyScript](scan_rows.ts) callers together with their respective counters. It retains each peer function body, checking it after assembly. For Metal Lang it removes unused I/O, relocates the count helper from function 5 to 1 and checks both retained bodies. All adapters take four i32 arguments. Metal Lang widens them to i64 and retains checked arithmetic, stores, bounds and byte keys. Rust uses slices. Other builds use raw memory operations with valid inputs. This compares these programs with their own safety semantics and compiler flags on one x86-64 host.

## How the compiler changed

The [Metal Lang emitter](../../src/wasm_stream.s) recognizes `countbyte` inside a SIMD loop when the length and key are each a single local read with a one-byte index. It requires a declared buffer of at least 16 bytes at offset 16 or higher. It evaluates the start once, then checks the full unsigned length, start and key before reading. Longer lengths, including values above capacity, go through the original checked helper. Other call shapes keep their existing lowering.

For lengths below 128, bits 6, 5 and 4 select groups of four, two and one vectors. A group adds the population counts as i32 and widens the subtotal once. When no lower bits remain, it exits immediately. For a partial final vector, it loads the last 16 bytes of the field and shifts away lanes already counted. Fields shorter than 16 bytes instead use exact 8, 4, 2 and 1 byte loads. The lane masks matter even for a zero key. Empty fields read nothing. The [Lean proofs](../../proofs/WasmCount.lean) cover the range arithmetic and masks. [Compiler tests](../../tests/wasm_fixed.mjs) cover end-of-buffer counts, side effects, nested expressions, long local indices and traps. The proofs do not verify the emitted instruction stream.

In the [Node inspection](records_native.py), the old Metal Lang caller retained a call to a 794-byte helper. The new caller contains the short count directly. [AssemblyScript](count.ts) consumes one vector per source iteration. Its optimized caller has four byte comparison masks. The [Rust loop](../rust/src/lib.rs) takes a different approach on this build. The Wasm uses `v128.load32_zero` and two extensions. V8 emits `vpcmpeqb`, `vpmovzxbw`, `vpmovzxwd` and `vpaddd`, with a scalar remainder. The generated C and Rust assembly, Wasm disassembly, V8 listings and inlining traces are separate from the timing runs. Node diagnostics warm the 64-byte case. Loop size is the optimized caller's instruction bytes. A zero mask count can mean that the work lives in another function.

## Alternatives retained

1. [Vector loops](scan_probes.py) replaces the previous helper call in Wasm text. Back and Front visit complete vectors in opposite directions. Pairs handles two at once. Tail adds a masked final load. Bits selects 64, 32 and 16 bytes by length bits. Groups adds a 128-byte arm.
2. [Group exits](scan_sums.py) tests widening once per group in Sum, exiting early after the 64-byte group in First and after any complete group in Each. Stack keeps partial sums on the operand stack. The first compiled build reproduced Each and called the old scalar path for fields below 16.
3. [Tiny fields](scan_tiny.py) compares exact partial loads for all remainders in Halves, only for fields below 16 in Small, a scalar loop for those fields in Bytes and fewer early exits in Simple. The second compiled build reproduced Small. Both compiler outputs must match the corresponding exploratory driver byte for byte.

## Reading the tables

Times are median milliseconds per block. Lower is faster. Each schedule uses a fresh engine, three warmups per case and 13 timed rounds for the compiled comparisons or seven for probes. The second schedule reverses engine, workload and construction order and repeats the seeded shuffles on the reversed build list. Each round uses the same key salt for all builds. All samples are included. The report compares unrounded medians pooled across both schedules and displays three decimal places. Coarse browser timers can produce exact ties.

**Prior** is b700700. **Copy** duplicates Metal Lang in the compiled comparisons and Prior in the probes. C and C++ also compiled to identical drivers. **Copy gap** is the larger absolute median difference within these duplicate pairs. **Within gap** flags peer differences no larger than this diagnostic. It supplies no confidence interval. **Both orders** checks the relationship to the lowest peer median separately in each schedule. **Paired** counts faster, equal and slower rounds against the lowest pooled peer, using the first named peer on ties. Selecting the minimum of five peers and exploring alternatives on one machine can bias rankings. The raw JSON preserves all timings, salts, schedules, hashes and observer flags. Acceptance was not run.

## Reproduce

Use the [web toolchain](README.md) with the versions in the [final manifest](history/row-scans/final/builds.json). Run from the repository root with the history for b700700 available. Set `cpu` to an available processor, leave another for the observer and set `TMPDIR` to an on-disk directory. Use a fresh build directory for each independent study. The patch rebuilds the [first compiler](history/row-scans/initial/builds.json) in an isolated copy.

```sh
make -j1 slop wasm
base="$PWD/build/web-bench/inline-count"
mkdir -p "$base/baseline"
git archive b700700 Makefile src native | tar -xf - -C "$base/baseline"
make -C "$base/baseline" -j1 slop
cp "$base/baseline/slop" "$base/b700700"
patch -d "$base/baseline" -p1 <bench/web/history/row-scans/initial/emit.patch
make -C "$base/baseline" -j1 slop
cp "$base/baseline/slop" "$base/each-compiler"
python3 bench/web/scan_probes.py --cpu "$cpu"
python3 bench/web/scan_sums.py --cpu "$cpu"
python3 bench/web/scan_tiny.py --cpu "$cpu"
python3 bench/web/scan_compare.py --initial "$base/each-compiler" --cpu "$cpu"
python3 bench/web/scan_compare.py --cpu "$cpu"
python3 bench/web/scan_repeat.py --cpu "$cpu"
python3 bench/web/scan_report.py --rebuilt
python3 bench/web/test_scan_rows.py
```

The [repeat script](scan_repeat.py) checks the driver hashes and runs the same schedule again without rebuilding. To check fresh timings, copy the six local results into a separate directory and run the report on it.

```sh
local_runs="$base/local"
mkdir -p "$local_runs"/{loops,sums,tiny,initial,final,repeat}
cp "$base/runs.json" "$local_runs/loops/"
cp build/web-bench/row-sums/runs.json "$local_runs/sums/"
cp build/web-bench/row-tiny/runs.json "$local_runs/tiny/"
cp "$base/compiled"/{builds,runs}.json "$local_runs/initial/"
cp "$base/final"/{builds,runs}.json "$local_runs/final/"
cp "$base/repeat/runs.json" "$local_runs/repeat/"
python3 bench/web/scan_report.py --input "$local_runs" --rebuilt
```

For a build-only check, omit `--cpu "$cpu"` from the two `scan_compare.py` commands and skip the probes, timing repeat and local copy step. The report with `--rebuilt` recreates the exploratory drivers and checks the compiled manifests against the recorded builds, including the Node instruction counts. Use the same host features and tool versions for this check. Without options it reads the published samples. [The main report](report.py) checks the generated tables.

<!-- scan results -->

## Timed results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

## Compiled short loads

Slop recorded **5/1/14** against the lowest peer median and **13/3/4** against b700700, in faster/equal/slower order. The peer result held in both schedules in 19 of 20 cases. In 3 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 4.601 | 6.196 | 6.198 | 6.197 | 14.194 | 3.891 | 4.941 | 4.597 |
| 64 | Chromium | 4.600 | 6.200 | 5.500 | 5.400 | 13.200 | 4.850 | 5.000 | 4.650 |
| 64 | Firefox | 5.000 | 7.000 | 5.000 | 5.000 | 15.000 | 4.000 | 6.000 | 6.000 |
| 64 | WebKit | 5.000 | 6.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 6.617 | 8.017 | 7.491 | 7.500 | 15.945 | 8.726 | 8.680 | 6.614 |
| 0 to 127 | Chromium | 6.600 | 7.900 | 7.400 | 7.400 | 15.200 | 8.800 | 8.600 | 6.600 |
| 0 to 127 | Firefox | 8.000 | 9.000 | 6.000 | 6.000 | 16.000 | 9.000 | 9.000 | 8.000 |
| 0 to 127 | WebKit | 7.000 | 8.000 | 6.500 | 6.000 | 17.000 | 10.000 | 8.000 | 7.000 |
| 128 to 255 | Node | 10.521 | 10.126 | 10.533 | 10.523 | 37.147 | 13.705 | 12.793 | 10.518 |
| 128 to 255 | Chromium | 10.200 | 10.300 | 10.400 | 10.400 | 34.350 | 13.700 | 12.900 | 10.200 |
| 128 to 255 | Firefox | 11.000 | 11.000 | 10.000 | 10.000 | 39.000 | 14.000 | 13.000 | 11.000 |
| 128 to 255 | WebKit | 11.000 | 10.000 | 10.000 | 10.000 | 43.000 | 15.000 | 12.000 | 10.500 |
| 0 to 15 | Node | 6.667 | 10.182 | 7.856 | 7.854 | 5.144 | 6.887 | 6.434 | 6.655 |
| 0 to 15 | Chromium | 6.600 | 10.250 | 7.800 | 7.800 | 5.150 | 6.600 | 6.000 | 6.600 |
| 0 to 15 | Firefox | 7.500 | 12.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 8.000 |
| 0 to 15 | WebKit | 6.000 | 11.000 | 8.000 | 8.000 | 5.000 | 8.000 | 5.000 | 6.000 |
| 384 to 511 | Node | 14.144 | 13.697 | 14.044 | 14.041 | 77.711 | 23.165 | 19.862 | 14.142 |
| 384 to 511 | Chromium | 14.150 | 13.600 | 14.000 | 14.050 | 70.100 | 23.400 | 20.900 | 14.100 |
| 384 to 511 | Firefox | 15.000 | 15.000 | 14.000 | 14.000 | 93.500 | 24.000 | 22.000 | 15.000 |
| 384 to 511 | WebKit | 17.000 | 17.000 | 15.000 | 15.000 | 96.000 | 25.000 | 22.000 | 17.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | -25.8% | AssemblyScript | loss | yes | 0/0/26 | 0.004 | no |
| 64 | Chromium | -25.8% | AssemblyScript | lead | no | 19/0/7 | 0.100 | no |
| 64 | Firefox | -28.6% | AssemblyScript | loss | yes | 0/2/24 | 1.000 | yes |
| 64 | WebKit | -16.7% | C, C++, AssemblyScript, Zig | tie | yes | 0/18/8 | 0.000 | yes |
| 0 to 127 | Node | -17.5% | C | lead | yes | 26/0/0 | 0.009 | no |
| 0 to 127 | Chromium | -16.5% | C++ | lead | yes | 25/0/1 | 0.000 | no |
| 0 to 127 | Firefox | -11.1% | C, C++ | loss | yes | 1/2/23 | 0.000 | no |
| 0 to 127 | WebKit | -12.5% | C++ | loss | yes | 2/14/10 | 0.500 | no |
| 128 to 255 | Node | +3.9% | C++ | lead | yes | 13/0/13 | 0.010 | yes |
| 128 to 255 | Chromium | -1.0% | C, C++ | lead | yes | 20/2/4 | 0.000 | no |
| 128 to 255 | Firefox | tie | C, C++ | loss | yes | 2/3/21 | 0.000 | no |
| 128 to 255 | WebKit | +10.0% | C, C++ | loss | yes | 2/8/16 | 0.500 | no |
| 0 to 15 | Node | -34.5% | Rust | loss | yes | 1/0/25 | 0.012 | no |
| 0 to 15 | Chromium | -35.6% | Rust | loss | yes | 4/0/22 | 0.000 | no |
| 0 to 15 | Firefox | -37.5% | Rust, Zig | loss | yes | 1/0/25 | 0.500 | no |
| 0 to 15 | WebKit | -45.5% | Rust, Zig | loss | yes | 0/0/26 | 0.000 | no |
| 384 to 511 | Node | +3.3% | C++ | loss | yes | 0/0/26 | 0.003 | no |
| 384 to 511 | Chromium | +4.0% | C | loss | yes | 7/4/15 | 0.050 | no |
| 384 to 511 | Firefox | tie | C, C++ | loss | yes | 7/7/12 | 0.000 | no |
| 384 to 511 | WebKit | tie | C, C++ | loss | yes | 0/0/26 | 0.000 | no |

## Repeat of the same binaries

Slop recorded **4/2/14** against the lowest peer median and **12/3/5** against b700700, in faster/equal/slower order. The peer result held in both schedules in 16 of 20 cases. In 9 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 4.595 | 6.194 | 6.192 | 6.190 | 14.195 | 3.894 | 4.933 | 4.591 |
| 64 | Chromium | 4.600 | 6.250 | 5.600 | 5.600 | 13.400 | 4.800 | 5.000 | 4.700 |
| 64 | Firefox | 5.000 | 7.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.500 | 6.000 |
| 64 | WebKit | 5.000 | 6.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 6.630 | 8.004 | 7.515 | 7.528 | 15.987 | 8.721 | 8.734 | 6.621 |
| 0 to 127 | Chromium | 6.600 | 8.000 | 7.400 | 7.400 | 15.200 | 8.800 | 8.600 | 6.600 |
| 0 to 127 | Firefox | 8.000 | 9.000 | 6.000 | 6.000 | 17.000 | 9.000 | 9.000 | 8.000 |
| 0 to 127 | WebKit | 7.000 | 8.000 | 6.500 | 7.000 | 17.000 | 10.000 | 8.000 | 7.000 |
| 128 to 255 | Node | 10.515 | 10.130 | 10.518 | 10.518 | 37.093 | 13.690 | 12.836 | 10.511 |
| 128 to 255 | Chromium | 10.800 | 10.000 | 10.400 | 10.450 | 34.350 | 13.700 | 12.850 | 10.300 |
| 128 to 255 | Firefox | 11.000 | 11.000 | 10.000 | 10.000 | 40.000 | 14.000 | 13.000 | 12.000 |
| 128 to 255 | WebKit | 11.000 | 10.000 | 10.000 | 10.000 | 44.000 | 15.000 | 13.000 | 10.000 |
| 0 to 15 | Node | 6.671 | 10.153 | 7.947 | 7.950 | 5.165 | 6.865 | 6.438 | 6.656 |
| 0 to 15 | Chromium | 6.550 | 10.250 | 7.800 | 7.800 | 5.100 | 6.700 | 6.000 | 6.500 |
| 0 to 15 | Firefox | 7.500 | 12.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 7.000 |
| 0 to 15 | WebKit | 6.000 | 11.000 | 8.000 | 8.000 | 5.000 | 7.500 | 5.000 | 6.000 |
| 384 to 511 | Node | 14.151 | 13.712 | 14.050 | 14.043 | 77.820 | 23.172 | 19.863 | 14.147 |
| 384 to 511 | Chromium | 14.000 | 13.600 | 14.000 | 14.000 | 69.750 | 23.300 | 20.700 | 14.000 |
| 384 to 511 | Firefox | 15.000 | 15.000 | 15.000 | 14.000 | 92.000 | 24.000 | 21.000 | 15.000 |
| 384 to 511 | WebKit | 17.000 | 17.000 | 15.000 | 15.000 | 96.000 | 25.000 | 22.000 | 17.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | -25.8% | AssemblyScript | loss | yes | 0/0/26 | 0.004 | no |
| 64 | Chromium | -26.4% | AssemblyScript | lead | yes | 22/1/3 | 0.100 | no |
| 64 | Firefox | -28.6% | AssemblyScript | loss | yes | 1/3/22 | 1.000 | yes |
| 64 | WebKit | -16.7% | C, C++, AssemblyScript, Zig | tie | no | 0/14/12 | 0.000 | yes |
| 0 to 127 | Node | -17.2% | C | lead | yes | 26/0/0 | 0.013 | no |
| 0 to 127 | Chromium | -17.5% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | Firefox | -11.1% | C, C++ | loss | yes | 0/2/24 | 0.000 | no |
| 0 to 127 | WebKit | -12.5% | C | loss | no | 4/11/11 | 0.500 | yes |
| 128 to 255 | Node | +3.8% | C | lead | no | 17/0/9 | 0.005 | yes |
| 128 to 255 | Chromium | +8.0% | C | loss | no | 10/0/16 | 0.500 | yes |
| 128 to 255 | Firefox | tie | C, C++ | loss | yes | 1/3/22 | 1.000 | yes |
| 128 to 255 | WebKit | +10.0% | C, C++ | loss | yes | 4/8/14 | 1.000 | yes |
| 0 to 15 | Node | -34.3% | Rust | loss | yes | 2/0/24 | 0.016 | no |
| 0 to 15 | Chromium | -36.1% | Rust | loss | yes | 1/0/25 | 0.050 | no |
| 0 to 15 | Firefox | -37.5% | Rust, Zig | loss | yes | 0/0/26 | 0.500 | no |
| 0 to 15 | WebKit | -45.5% | Rust, Zig | loss | yes | 0/2/24 | 0.000 | no |
| 384 to 511 | Node | +3.2% | C++ | loss | yes | 5/0/21 | 0.007 | no |
| 384 to 511 | Chromium | +2.9% | C, C++ | tie | yes | 8/9/9 | 0.000 | yes |
| 384 to 511 | Firefox | tie | C++ | loss | yes | 2/9/15 | 1.000 | yes |
| 384 to 511 | WebKit | tie | C, C++ | loss | yes | 0/0/26 | 0.000 | no |

## First build with a scalar fallback below 16 bytes

Slop recorded **4/2/14** against the lowest peer median and **8/6/6** against b700700, in faster/equal/slower order. The peer result held in both schedules in 18 of 20 cases. In 4 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 4.679 | 6.218 | 6.238 | 6.256 | 14.717 | 3.895 | 5.010 | 4.694 |
| 64 | Chromium | 4.800 | 6.350 | 5.600 | 5.550 | 13.650 | 4.900 | 5.100 | 4.700 |
| 64 | Firefox | 6.000 | 7.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.000 | 5.000 |
| 64 | WebKit | 5.000 | 6.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 7.169 | 8.142 | 7.693 | 7.520 | 16.361 | 8.858 | 8.754 | 7.200 |
| 0 to 127 | Chromium | 7.000 | 7.950 | 7.400 | 7.400 | 15.200 | 8.700 | 8.600 | 7.100 |
| 0 to 127 | Firefox | 8.000 | 9.000 | 6.000 | 6.000 | 16.000 | 9.000 | 9.000 | 8.000 |
| 0 to 127 | WebKit | 7.000 | 8.000 | 7.000 | 6.000 | 16.000 | 10.000 | 8.000 | 7.000 |
| 128 to 255 | Node | 10.590 | 10.120 | 10.522 | 10.521 | 37.045 | 13.704 | 12.780 | 10.593 |
| 128 to 255 | Chromium | 10.400 | 10.000 | 10.500 | 10.450 | 34.450 | 13.650 | 12.900 | 10.400 |
| 128 to 255 | Firefox | 11.000 | 11.000 | 10.000 | 10.000 | 39.000 | 14.000 | 13.000 | 11.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 10.000 | 10.000 | 43.000 | 15.000 | 13.000 | 11.000 |
| 0 to 15 | Node | 10.892 | 10.232 | 8.004 | 7.945 | 5.219 | 6.941 | 6.479 | 10.865 |
| 0 to 15 | Chromium | 10.700 | 10.250 | 7.800 | 7.800 | 5.100 | 6.600 | 6.000 | 10.750 |
| 0 to 15 | Firefox | 12.000 | 12.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 12.000 |
| 0 to 15 | WebKit | 11.000 | 11.000 | 8.000 | 8.000 | 5.000 | 7.000 | 5.000 | 11.000 |
| 384 to 511 | Node | 14.190 | 13.701 | 14.052 | 14.054 | 78.681 | 23.192 | 19.925 | 14.157 |
| 384 to 511 | Chromium | 14.300 | 13.700 | 14.050 | 14.150 | 70.700 | 23.350 | 20.850 | 14.200 |
| 384 to 511 | Firefox | 15.000 | 15.000 | 14.000 | 14.000 | 92.000 | 23.500 | 22.000 | 15.000 |
| 384 to 511 | WebKit | 17.000 | 17.000 | 15.000 | 15.000 | 96.000 | 24.000 | 22.000 | 17.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | -24.7% | AssemblyScript | loss | yes | 0/0/26 | 0.017 | no |
| 64 | Chromium | -24.4% | AssemblyScript | lead | no | 13/5/8 | 0.100 | yes |
| 64 | Firefox | -14.3% | AssemblyScript | loss | yes | 1/1/24 | 1.000 | no |
| 64 | WebKit | -16.7% | C, C++, AssemblyScript, Zig | tie | no | 5/9/12 | 0.000 | yes |
| 0 to 127 | Node | -12.0% | C++ | lead | yes | 26/0/0 | 0.173 | no |
| 0 to 127 | Chromium | -11.9% | C | lead | yes | 26/0/0 | 0.100 | no |
| 0 to 127 | Firefox | -11.1% | C, C++ | loss | yes | 0/0/26 | 0.000 | no |
| 0 to 127 | WebKit | -12.5% | C++ | loss | yes | 0/8/18 | 1.000 | yes |
| 128 to 255 | Node | +4.6% | C++ | loss | yes | 5/0/21 | 0.003 | no |
| 128 to 255 | Chromium | +4.0% | C++ | lead | yes | 17/3/6 | 0.050 | no |
| 128 to 255 | Firefox | tie | C, C++ | loss | yes | 0/3/23 | 0.000 | no |
| 128 to 255 | WebKit | tie | C, C++ | tie | yes | 1/15/10 | 1.000 | yes |
| 0 to 15 | Node | +6.4% | Rust | loss | yes | 1/0/25 | 0.058 | no |
| 0 to 15 | Chromium | +4.4% | Rust | loss | yes | 0/0/26 | 0.050 | no |
| 0 to 15 | Firefox | tie | Rust, Zig | loss | yes | 0/0/26 | 0.000 | no |
| 0 to 15 | WebKit | tie | Rust, Zig | loss | yes | 0/0/26 | 0.000 | no |
| 384 to 511 | Node | +3.6% | C | loss | yes | 5/0/21 | 0.033 | no |
| 384 to 511 | Chromium | +4.4% | C | loss | yes | 3/3/20 | 0.100 | no |
| 384 to 511 | Firefox | tie | C, C++ | loss | yes | 5/7/14 | 0.000 | no |
| 384 to 511 | WebKit | tie | C, C++ | loss | yes | 0/0/26 | 0.000 | no |

## Node machine code

| Build | Name | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- | --- |
| initial | Slop | 1884 | 1476 | 988 | 8 | 8 | 8 |
| final | Slop | 2042 | 1634 | 1232 | 11 | 11 | 11 |
| final | Prior | 1554 | 1146 | 500 | 0 | 0 | 0 |
| final | C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| final | C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| final | Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| final | AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| final | Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| final | Copy | 2042 | 1634 | 1232 | 11 | 11 | 11 |

## Vector loops

| Bytes | Engine | Prior | Back | Pairs | Front | Tail | Bits | Groups | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 6.416 | 6.651 | 6.003 | 6.528 | 6.641 | 5.712 | 6.271 | 6.464 |
| 64 | Chromium | 6.400 | 6.850 | 5.900 | 6.900 | 6.600 | 5.750 | 6.000 | 6.400 |
| 64 | Firefox | 8.000 | 7.000 | 6.000 | 7.000 | 7.000 | 6.500 | 7.000 | 7.000 |
| 64 | WebKit | 6.000 | 7.000 | 6.000 | 7.000 | 7.000 | 6.000 | 6.000 | 6.000 |
| 0 to 127 | Node | 8.385 | 8.875 | 8.837 | 8.924 | 8.281 | 7.604 | 7.788 | 8.384 |
| 0 to 127 | Chromium | 8.000 | 8.550 | 8.600 | 8.600 | 7.950 | 7.300 | 7.600 | 8.000 |
| 0 to 127 | Firefox | 9.000 | 10.000 | 9.500 | 10.000 | 8.000 | 8.000 | 8.000 | 9.000 |
| 0 to 127 | WebKit | 8.000 | 8.000 | 9.000 | 9.000 | 8.000 | 8.000 | 8.000 | 8.000 |
| 128 to 255 | Node | 10.207 | 10.748 | 10.584 | 10.679 | 13.173 | 10.596 | 10.744 | 10.202 |
| 128 to 255 | Chromium | 10.450 | 10.950 | 10.600 | 10.800 | 13.250 | 10.500 | 10.900 | 10.100 |
| 128 to 255 | Firefox | 12.000 | 12.000 | 12.000 | 12.000 | 14.000 | 12.000 | 12.000 | 11.000 |
| 128 to 255 | WebKit | 10.000 | 11.000 | 11.000 | 10.000 | 15.000 | 11.000 | 12.000 | 10.500 |

## Group exits

| Bytes | Engine | Prior | Bits | Sum | First | Each | Stack | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 6.314 | 5.631 | 5.340 | 4.765 | 4.785 | 5.709 | 6.299 |
| 64 | Chromium | 6.400 | 5.600 | 5.500 | 4.800 | 4.800 | 5.700 | 6.350 |
| 64 | Firefox | 7.500 | 6.000 | 7.000 | 5.000 | 6.000 | 7.000 | 8.000 |
| 64 | WebKit | 6.000 | 6.000 | 6.000 | 6.000 | 5.000 | 6.000 | 6.000 |
| 0 to 127 | Node | 8.233 | 7.574 | 7.300 | 7.393 | 7.325 | 7.556 | 8.245 |
| 0 to 127 | Chromium | 8.050 | 7.300 | 7.100 | 7.100 | 7.100 | 7.100 | 8.000 |
| 0 to 127 | Firefox | 9.000 | 8.500 | 8.000 | 8.000 | 8.000 | 8.000 | 9.000 |
| 0 to 127 | WebKit | 8.500 | 8.000 | 8.000 | 7.000 | 8.000 | 8.000 | 8.000 |
| 128 to 255 | Node | 10.358 | 10.782 | 10.792 | 10.841 | 10.842 | 10.809 | 10.423 |
| 128 to 255 | Chromium | 10.200 | 11.050 | 11.000 | 11.300 | 11.100 | 11.250 | 10.500 |
| 128 to 255 | Firefox | 11.000 | 12.000 | 13.000 | 12.000 | 12.000 | 12.000 | 12.000 |
| 128 to 255 | WebKit | 11.000 | 11.000 | 11.000 | 11.000 | 11.000 | 11.000 | 10.500 |

## Tiny fields

| Bytes | Engine | Prior | Each | Halves | Small | Bytes | Simple | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 6.204 | 4.676 | 4.595 | 4.606 | 4.642 | 4.594 | 6.213 |
| 64 | Chromium | 6.200 | 4.700 | 4.600 | 4.600 | 4.700 | 4.600 | 6.200 |
| 64 | Firefox | 7.500 | 6.000 | 6.000 | 5.500 | 5.500 | 5.000 | 7.500 |
| 64 | WebKit | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 | 6.000 |
| 0 to 127 | Node | 8.029 | 7.084 | 7.359 | 6.631 | 7.100 | 6.584 | 8.000 |
| 0 to 127 | Chromium | 7.900 | 7.100 | 7.400 | 6.600 | 7.100 | 6.550 | 7.900 |
| 0 to 127 | Firefox | 9.000 | 8.000 | 9.000 | 8.000 | 8.000 | 7.000 | 9.000 |
| 0 to 127 | WebKit | 8.000 | 7.500 | 8.000 | 7.000 | 7.000 | 7.000 | 8.000 |
| 128 to 255 | Node | 10.107 | 10.570 | 10.534 | 10.528 | 10.528 | 10.515 | 10.115 |
| 128 to 255 | Chromium | 10.000 | 10.300 | 10.350 | 10.300 | 10.400 | 10.300 | 9.950 |
| 128 to 255 | Firefox | 11.000 | 11.000 | 12.000 | 11.000 | 11.000 | 11.000 | 11.000 |
| 128 to 255 | WebKit | 10.000 | 11.000 | 10.500 | 10.000 | 10.000 | 10.000 | 10.000 |
| 0 to 15 | Node | 10.157 | 10.839 | 6.400 | 6.708 | 9.980 | 6.419 | 10.162 |
| 0 to 15 | Chromium | 10.100 | 10.600 | 6.300 | 6.500 | 10.800 | 7.000 | 10.100 |
| 0 to 15 | Firefox | 12.000 | 12.000 | 7.000 | 8.000 | 11.000 | 7.000 | 12.000 |
| 0 to 15 | WebKit | 11.000 | 11.000 | 6.000 | 6.000 | 9.000 | 7.000 | 11.000 |

## Samples and local conditions

| Study | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [loops](history/row-scans/loops/runs.json) | 26 | 2,013,265,920 | 54 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [sums](history/row-scans/sums/runs.json) | 26 | 1,761,607,680 | 49 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [tiny](history/row-scans/tiny/runs.json) | 26 | 2,348,810,240 | 58 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [initial](history/row-scans/initial/runs.json) | 26 | 5,368,709,120 | 145 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [final](history/row-scans/final/runs.json) | 26 | 5,368,709,120 | 246 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [repeat](history/row-scans/repeat/runs.json) | 26 | 5,368,709,120 | 145 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
