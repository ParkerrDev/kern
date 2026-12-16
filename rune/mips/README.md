# Choose an image size for Paint

A 1,024 pixel texture drawn 32 pixels wide can lose thin lines when the renderer samples a handful of original pixels. Metal Lang builds smaller images in linear light, called mip levels, and picks a level for the draw. The [reduction](halve.kn), [selection](stream.kn) and [Paint sampler](../paint/image.kn) run in Metal Lang. Python builds the programs and places the requested levels in a single RGBA atlas.

## Replay the download

The [offline archive](../../docs/downloads/mips.zip) includes six compact executables and one shared copy of the input images, source and expected hashes. Check the [SHA-256 digest](../../docs/downloads/mips.sha256), extract the ZIP and run `python3 -B replay.py` from its root with Python 3.10 or later. On Windows use `python -B replay.py`. Use native Python for your processor. The script selects the matching executable and checks every file needed for the replay. Unix extraction must preserve the executable bit.

The [native workflow](https://github.com/ParkerrDev/metal-lang/actions/runs/49254656239) ran on x86-64 and ARM64 Linux, macOS and Windows. Each [receipt](../../docs/mip-replay.json) covers 179,349 pixels across all complete chains, 198 single-level requests and 13 invalid streams. These runs check the reducer. The combined Paint scene tests ran on x86-64 Linux and emulated ARM64 Linux.

To reconstruct the archive from the workflow's extracted `mip-kits` artifact, run `python3 -B -m rune.mips.download mip-kits docs/mip-replay.json build/mips.zip`. Run `python3 -B tests/mip_replay.py` to verify the published files offline.

## Try it

From the repository root on x86-64 Linux, render an eight by two pixel scene with a striped texture and transparent red next to opaque blue.

```sh
make cross
python3 -B -m rune.mips.build --compact -o build/mips-small
python3 -B -m rune.paint.build --compact -o build/paint-small
python3 -B -c 'import json; from rune.mips.test_scene import scene; print(json.dumps(scene()))' >build/tiles.json
python3 -B -m rune.paint.scene --compact --mips build/mips-small build/tiles.json >build/tiles.krs
build/paint-small <build/tiles.krs | od -An -tx1 -w32
```

The two rows are identical. Each group below gives two RGBA pixels in hexadecimal.

```text
bcbcbcff bcbcbcff   0000bc80 0000bc80   000000ff 000000ff   bcbcbcff bcbcbcff
```

Averaging black and white produces sRGB 188. The red contributes no light at zero alpha. Nearest sampling lands on black stripes. The final draw repeats a one-pixel tile.

Give a [Paint scene](../paint) a `textures` map keyed by name. Each entry has `width`, `height` and `data` containing four straight-alpha sRGB bytes per pixel. The same transfer applies to Display P3. Each kind 7 draw names a `texture` and omits `uv` or sets it to four zeros. Leave the `images` page out. The packer chooses a size from the destination rectangle for modes 0 and 1 and the tile dimensions in `border` for modes 2 to 4. It sets the premultiplied flag and shares identical (texture, level) slots.

The compact reducer accepts up to 1,024 pixels per side. Compact Paint accepts a page up to 512 pixels per side. The default pair accepts sources up to 8,192 pixels per side and a page up to 2,048. Use [`--pages`](../paint/pages.md) on both the scene encoder and Paint build to distribute selected levels across pages. The default packer tries one height-sorted shelf layout. It rejects overflow, more than 4,096 distinct requests or more than 256 MiB of input pixels summed over those requests. A draw size change can cause another reduction of the same texture. Cross-frame residency, asynchronous caching, decoding compressed files and GPU upload remain open.

## Use the standalone task

[protocol.py](protocol.py) packs one request on stdin and checks one result on stdout. Fields are little endian. Invalid requests exit with status 64 and empty output.

| Packet | Fields in order |
| --- | --- |
| Request | `KMP1`, u32 source width and height, u32 filter, two f32 draw dimensions, u32 device side limit, straight RGBA8 pixels in row order |
| Result | `KMO1`, u32 first level, count, first width and first height, then contiguous premultiplied RGBA8 levels encoded as sRGB |

Filter 0 returns the entire chain including the base and final one-pixel level. Set the three fields after the filter to zero. Each step halves each dimension, rounding down and keeping at least one pixel. Filter 1 returns the smallest level that still covers both draw dimensions. Filter 2 requests the base. Both single-level modes shrink further to fit the device limit. A zero limit selects the last level.

The first reduction uses straight input, so a translucent source is premultiplied once. Even dimensions use a 16-bit linear-light box average. Fractional footprints on odd dimensions include the final row and column. The [tables](tables.py) pin transfer rounding to the captured Rune output.

## Verify

```sh
python3 -B rune/mips/test_mips.py
python3 -B rune/mips/test_tables.py
python3 -B rune/mips/test_scene.py
python3 -B rune/mips/test_layout.py
python3 -B rune/mips/test_mip_laws.py
lean -j1 -DwarningAsError=true proofs/MipChain.lean
python3 -B -m rune.mips.check_full
```

The [reference](reference.json) contains hashes from [Rune at 6310d14246e7](https://github.com/anomalyco/rune/tree/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src). Reproduce it with a clean checkout at `.research/rune`, the recorded Rust toolchain and cached Cargo dependencies. Run `python3 -B -m rune.mips.capture --check` on Linux. The [adapter](oracle.rs) calls Rune inside a temporary workspace. It records all 88 levels and 198 selections for 18 sources, including 1 by 257 and 257 by 257 inputs. Other math libraries can round transfer functions differently.

The [Metal Lang laws](test_mip_laws.py) check extracted integer expressions. [Lean](../../proofs/MipChain.lean) checks a model of chain lengths, disjoint addresses, sampling bounds and 16-bit arithmetic. The full-size test streams all 357,913,940 pixel bytes through a separate striped case. Floating-point equivalence, compiler correctness and the complete rendering pipeline remain outside these proofs.

To build the six compact desktop kits, install the [native stream tools](../../native/stream) and run `python3 -B -m rune.mips.kits`. Copy the matching directory under `build/mip-kits` to each host. Run `python3 -B replay.py` there with Python 3.10 or later. The [workflow](../../.github/workflows/mips.yml) performs the same check on both CPUs for Linux, macOS and Windows.
