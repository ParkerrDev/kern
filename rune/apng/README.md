# Decode animated PNG in Kern

Ask for a time in seconds. Kern returns the frame number, the next deadline and the complete straight-alpha RGBA8 canvas. The program uses [Rune’s playback rules](../animated), reads the PNG container, checks each chunk’s CRC, [decompresses each frame](inflate.md) and [combines rectangular updates](filter.md). It needs no external codec.

## Try it

From the project root on x86-64 Linux, build the decoder and extract the second frame from a six-pixel example with a separate poster.

```sh
make cross
python3 -B -m rune.apng.build -o build/apng
python3 -B -c 'from rune.apng.fixtures import containers; from pathlib import Path; Path("build/poster.png").write_bytes(dict(containers())["poster"])'
python3 -B -m rune.animated build/poster.png --apng build/apng --plays 1 --at 0.04 --rgba build/poster.rgba
```

Frame 1 has blue at the top left and green at the bottom right. The other four pixels are transparent black. No red pixels from the poster appear. The frame ends at 0.057 seconds. Choose a fresh output filename on each run.

## Two different results for the same pixel

The [overlap example](fixtures.py) starts with two red pixels. The next frame paints the left pixel green and asks to clear it after display. A blue update then asks to restore the previous value there. Finally the right pixel turns green.

| Build | Final left pixel | Final right pixel |
| --- | --- | --- |
| Default, matching Rune’s image 0.25.10 | Green | Green |
| `--png-disposal` | Transparent black | Green |

The default saves the displayed rectangle before the clear. A later restore copies only the intersection with that saved rectangle. The [PNG disposal rule](https://www.w3.org/TR/png-3/#fcTL-chunk) restores the value just before drawing the blue update. This second build saves 16 MiB of address space. The two builds agree on the other 16 checked frames.

[Apng.lean](../../proofs/Apng.lean) proves that for any sequence of frames the rectangle update gives the same displayed pixel as a full snapshot in the model of Rune’s disposal behavior. It treats pixel blending as an arbitrary function and assumes correct coverage. It does not verify the parser, address arithmetic or generated code. Run `python3 -B tests/animation_proofs.py` from the project root to replay the animation theorems and check deliberately faulty disposal and blending models.

## Bounds and evidence

* Input uses the [timing request](../animated) with one query. The reply shares the GIF frame layout. The caller supplies the number of plays. Zero repeats indefinitely.
* The file limit is 16 MiB. Kern accepts up to 65,536 frames, a canvas up to 2,048 by 2,048 and 16,777,216 decoded pixels in total, including any poster. It checks the full file before writing pixels, including compressed frames after the selected time. An invalid request returns 64 with no output.
* This decoder accepts noninterlaced 8-bit RGBA animations. It ignores ancillary color and text metadata. It does not convert profiles, stream frames, cache earlier results or validate every metadata convention. The checks and reference comparisons do not prove decoder correctness.

Run `python3 -B -m unittest rune.apng.test_playback rune.apng.test_filter rune.apng.test_inflate rune.apng.test_fixtures` on x86-64 Linux with `qemu-aarch64-static`. The tests compare against [pinned results](reference.json) from Rune’s own timeline scanner and the image 0.25.10 and png 0.18.1 crates. Rebuild those results with `python3 -B -m rune.apng.capture --check --image path/to/libimage-HASH.rlib` using the [same upstream checkout](../animated#verify) with PNG support.

Run `python3 -B -m rune.animated.kits` to build all six desktop targets twice. From the matching target directory, run `python3 -B replay_apng.py` or `python -B replay_apng.py` on Windows.

## Replay the download

Extract [apng.zip](https://parkerrdev.github.io/kern/downloads/apng.zip) and run `python3 -B replay_apng.py` in the extracted directory. Use `python -B replay_apng.py` on Windows. If a Unix extractor removed the executable bits, run `chmod +x */apng */png-disposal` first. The replay uses Python 3.10 or newer and works offline.

The [six native runs](https://github.com/ParkerrDev/kern/actions/runs/49266018882) exercised both builds. The [receipts](../../docs/apng-replay.json) count 17 draws and 29 rejections per build, giving 34 draws and 58 rejections per target. Compare the [archive checksum](https://parkerrdev.github.io/kern/downloads/apng.sha256) before running the programs.

From a checkout, run `python3 -B -m rune.animated.download --apng animated-kits docs/apng-replay.json build/apng.zip` with the extracted workflow artifact. Run `python3 -B -m unittest rune.animated.test_download` to verify both animation downloads.
