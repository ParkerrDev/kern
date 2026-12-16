# Decode animated PNG in Metal

Ask for a time in seconds. Metal returns the frame number, the next deadline and the complete straight-alpha RGBA8 canvas. The program uses [Rune’s playback rules](../animated), reads the PNG container, checks each chunk’s CRC, [decompresses each frame](inflate.md) and [combines rectangular updates](filter.md). It needs no external codec.

## Try it

From the project root on x86-64 Linux, build the decoder and extract the second frame from a six-pixel example with a separate poster.

```sh
make cross
python3 -B -m rune.apng.build -o build/apng
python3 -B -c 'from rune.apng.fixtures import containers; from pathlib import Path; Path("build/poster.png").write_bytes(dict(containers())["poster"])'
python3 -B -m rune.animated build/poster.png --apng build/apng --plays 1 --at 0.04 --rgba build/poster.rgba
```

Frame 1 has blue at the top left and green at the bottom right. The other four pixels are transparent black. No red pixels from the poster appear. The frame ends at 0.057 seconds. Choose a fresh output filename on each run.

## WebAssembly

Run `make -j1 kern` and `python3 -B -m rune.apng.build --target wasm32 -o build/apng.wasm` for the single-frame stream. The [Node replay](../animated/test_web.py) covers both disposal variants. For multiple frames, see [the JavaScript cache reader](../playback#read-a-cache-in-javascript).

Both decoders and the playback cache use [the checked CRC operation](../../native/task/codecs.md#crcbytesinput-start-n-prior). Removing the per-task lookup table saves 2,048 bytes of native task storage in each program. The compiler supplies its own tables. Relative to the previous Metal loop, the two single-frame Wasm modules each grew by 4,011 bytes and the cache module grew by 4,001 bytes. The default single-frame native code also grew by 1,224 bytes on x86-64 and 3,760 on AArch64. These are local size comparisons against [the earlier sources](https://github.com/ParkerrDev/metal-lang/tree/07849c18/rune/apng). Playback speed is unmeasured.

## Two different results for the same pixel

The [overlap example](fixtures.py) starts with two red pixels. The next frame paints the left pixel green and asks to clear it after display. A blue update then asks to restore the previous value there. Finally the right pixel turns green.

| Build | Final left pixel | Final right pixel |
| --- | --- | --- |
| Default, matching Rune’s image 0.25.10 | Green | Green |
| `--png-disposal` | Transparent black | Green |

The default saves the displayed rectangle before the clear. A later restore copies only the intersection with that saved rectangle. The [PNG disposal rule](https://www.w3.org/TR/png-3/#fcTL-chunk) restores the value just before drawing the blue update. This second build saves 16 MiB of address space. The two builds agree on the other 16 frames from the original RGBA8 set.

[Apng.lean](../../proofs/Apng.lean) proves that for any sequence of frames the rectangle update gives the same displayed pixel as a full snapshot in the model of Rune’s disposal behavior. It treats pixel blending as an arbitrary function and assumes correct coverage. It does not verify the parser, address arithmetic or generated code. Run `python3 -B tests/animation_proofs.py` from the project root to replay the animation theorems and check deliberately faulty disposal and blending models.

## Color and interlacing

The [sample decoder](samples.kn) accepts ordinary scanlines and [Adam7](https://www.w3.org/TR/png-3/#8Interlace). It reverses the five PNG filters on the stored bytes, starting each pass with a fresh previous row. Packed samples run from the most significant bits of each byte. The decoder ignores unused bits at the end of a row. Palette indices must reference a declared color, even in a poster or a frame after the requested time.

| PNG color type | Bits per sample | Transparency |
| --- | --- | --- |
| Grayscale | 1, 2, 4, 8 | Optional transparent sample |
| Indexed color | 1, 2, 4, 8 | Optional alpha table with an opaque tail |
| RGB | 8 | Optional transparent color |
| Grayscale with alpha | 8 | Alpha channel |
| RGBA | 8 | Alpha channel |

After inflation, the compressed input buffer becomes scratch space for the expanded pixels. Ordinary RGBA8 keeps its original direct path. At 2,048 by 2,048 pixels, the seven passes have 3,840 scanlines. Their filter bytes increase the maximum inflated length by 1,792 bytes to 16,781,056.

### A narrow update can change the color

In [one RGB example](colors.py), a 7 by 5 update starts at (3, 7) on a 17 by 15 canvas. At 0.15 seconds, the pixel at (3, 8) starts the second row of that update.

| Build | RGBA at (3, 8) | Reason |
| --- | --- | --- |
| Default | `000000ff` | The pinned decoder reads a zero-filled gap, which becomes opaque black in RGB. |
| `--png-disposal` | `5295d8ff` | The second row starts immediately after the seven pixels of the first. |

For an interlaced update, [png 0.18.1](https://docs.rs/crate/png/0.18.1/source/src/decoder/mod.rs) writes at the canvas width. [image 0.25.10](https://docs.rs/crate/image/0.25.10/source/src/codecs/png.rs) reads at the frame width. The default build reproduces the gap values without reading stale memory. The PNG build uses the frame width for both operations. The flag selects both this behavior and the disposal rule above.

The [reference generator](capture.py) pairs 20 ordinary images with interlaced encodings of the same pixels. The first full frames agree in all 20 pairs. Both later frames differ in each pair. The PNG build uses the corresponding ordinary frame as its reference for these 40 frames. A separate [test](test_fixtures.py) derives the grayscale and palette pixels directly from their coordinates.

[Adam7.lean](../../proofs/Adam7.lean) proves the pass partition, loop bounds, packed sample offsets, the upper bound on inflated bytes and a bound on reads from narrow updates. The [proof replay](../../tests/animation_proofs.py) checks all four [Metal tables](passes.kn) against the model and rejects two incorrect bounds. These checks leave the parser, color conversions, compiled instructions and the connection between loop bodies and the model outside the proof.

## Bounds and evidence

* Input uses the [timing request](../animated) with one query. The reply shares the GIF frame layout. The caller supplies the number of plays. Zero repeats indefinitely.
* The file limit is 16 MiB. Metal accepts up to 65,536 frames, a canvas up to 2,048 by 2,048 and 16,777,216 decoded pixels in total, including any poster. It checks the full file before writing pixels, including compressed frames after the selected time. An invalid request returns 64 with no output.
* The current builds reject 16-bit samples, as does Rune’s pinned animation decoder. They ignore ancillary color and text metadata. They do not convert profiles, stream frames, cache earlier results or validate every metadata convention. The checks and reference comparisons do not prove decoder correctness.

Run `python3 -B -m unittest rune.apng.test_playback rune.apng.test_filter rune.apng.test_inflate rune.apng.test_fixtures` on x86-64 Linux with `qemu-aarch64-static`. The tests compare against [pinned results](reference.json) from Rune’s own timeline scanner and the image 0.25.10 and png 0.18.1 crates. Rebuild those results with `python3 -B -m rune.apng.capture --check --image path/to/libimage-HASH.rlib` using the [same upstream checkout](../animated#verify) with PNG support.

The current corpus has 48 animations. Per target, the default decoder matched the pinned results for all 141 displayed frames (31,576 pixels). The PNG build matched all 141 expectations using the two alternate rules. Each rejected 62 invalid or unsupported requests without output.

Build each target twice in a fresh directory. The four Windows and macOS checks use Unicorn to execute the linked stream code, including the module checksum. They leave the operating system host outside emulation. The Linux checks execute complete programs on x86-64 and under QEMU for Arm64.

```sh
python3 -B -m rune.animated.kits -o build/animated-kits
python3 -B build/animated-kits/x86_64-linux/replay_apng.py
python3 -B build/animated-kits/aarch64-linux/replay_apng.py --qemu
python3 -B tests/apng_bridges.py build/animated-kits
python3 -B tests/animation_proofs.py
```

On each matching desktop, run `python3 -B replay_apng.py` or `python -B replay_apng.py` on Windows. Native runs of the expanded corpus on the other five targets remain open.

## Replay the download

The published archive covers the earlier noninterlaced RGBA8 decoder. Build from source for the additional colors and Adam7.

Extract [apng.zip](https://parkerrdev.github.io/metal-lang/downloads/apng.zip) and run `python3 -B replay_apng.py` in the extracted directory. Use `python -B replay_apng.py` on Windows. If a Unix extractor removed the executable bits, run `chmod +x */apng */png-disposal` first. The replay uses Python 3.10 or newer and works offline.

The [six native runs](https://github.com/ParkerrDev/metal-lang/actions/runs/49266018882) exercised both builds. The [receipts](../../docs/apng-replay.json) count 17 draws and 29 rejections per build, giving 34 draws and 58 rejections per target. Compare the [archive checksum](https://parkerrdev.github.io/metal-lang/downloads/apng.sha256) before running the programs.

From the [release checkout](https://github.com/ParkerrDev/metal-lang/tree/d04e57e7d5b6e7339d551117132c4024ceccd4ea), run `python3 -B -m rune.animated.download --apng animated-kits docs/apng-replay.json build/apng.zip` with the extracted workflow artifact. Run `python3 -B -m unittest rune.animated.test_download` in the current tree to verify the published archives. The APNG check pins the earlier sources, replay driver and corpus to their release hashes.
