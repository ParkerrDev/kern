# Lossless WebP

Metal Lang decodes still VP8L files and animations whose frames all use VP8L. The [entropy decoder](entropy.kn) reads literal pixels, color cache entries and overlapping copies. It can switch prefix codes between tiles. The [transform stage](transform.kn) reverses prediction, color correlation, green subtraction and palette indexing. The program takes bytes over standard input and emits straight-alpha RGBA8 without a codec library.

## Try a frame

On x86-64 Linux, start at the checkout root. Choose a new output file for each frame.

```sh
make cross
python3 -B -m rune.webp.build -o build/webp-decoder
python3 -B -m rune.animated rune/webp/fixtures/overlap.webp \
  --webp build/webp-decoder --plays 1 --at 0.125 --rgba build/overlap.rgba
```

The 6 by 4 canvas starts red. A green rectangle appears at 50 ms. At 100 ms the decoder clears that rectangle and blends two translucent pixels into it. At 125 ms the program returns frame 2, with the next change at approximately 150 ms. The file contains 96 bytes in row order.

## Which behavior is checked

* The input is a [playback request](../animated) with exactly one finite time. Still images return frame zero and no deadline. For animations, the caller specifies the total number of plays. Zero repeats indefinitely. Loop metadata is ignored.
* [Rune’s decoder](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/animated/decode.rs#L268) requests transparent black as its background. Its image-webp 0.2.4 dependency clears the entire canvas when a disposed frame precedes a full-size blend. It clears the previous rectangle before a partial update. When the animation header omits alpha, the returned alpha bytes are all 255.
* The [reference frames](reference.json) capture raw decoder output before orientation, color profile conversion or mip generation. The [Lean model](../../proofs/Webp.lean) proves equivalence of the two alpha rounding formulas, arithmetic bounds and a maximum one-level channel error relative to direct division using the same rounded alpha. It assumes valid pixel addresses. Parsing, the full decoder and generated machine code have no such proof.

## Limits

The decoder accepts files up to 16 MiB, canvas dimensions up to 2,048 by 2,048 and at most 65,536 frames. The total frame budget is 16,777,216 pixels. A single entropy image can select up to 256 groups of prefix codes. Each request can read 65,536 groups across all image streams. The task validates compressed data through the final frame before writing its answer. A rejected request returns status 64 with no pixels.

This is a subset of [RFC 9649](https://www.rfc-editor.org/rfc/rfc9649.html). It rejects lossy VP8, separate alpha streams, additional subchunks after a frame’s VP8L payload, extra whole bytes inside that payload and nonzero RIFF padding. Simple prefix pairs follow the pinned decoder’s wire order. A normal singleton must have length one. Still VP8L pixels retain their encoded alpha even if the file’s alpha hint is clear. Rune’s image library can drop that channel when the hint disagrees with the pixels. Metadata is skipped. Decoding alone cannot establish file integrity.

## Reproduce

```sh
python3 -B -m unittest discover -s rune/webp
python3 -B tests/animation_proofs.py
python3 -B -m rune.animated.kits
```

The [Metal Lang laws](blend.laws.kn) check the destination weight expression taken from the compositor for all pairs of byte alphas. The check requires rounding to the nearest integer and a resulting opacity between the larger input alpha and 255. The test also requires the checker to reject four changed formulas.

The Linux tests use x86-64 and `qemu-aarch64-static`. The desktop kits contain the decoder, Python replay and cases. From the matching target directory run `python3 -B replay_webp.py` or `python -B replay_webp.py` on Windows.

* Run `python3 -B -m rune.webp.fixtures --check` with Pillow 13.0.0 and libwebp 1.6.0 to reproduce the eight animations. The checked-in files suffice for the regular tests.
* Run `python3 -B -m rune.webp.capture --check --image path/to/libimage-HASH.rlib` with the [pinned Rune checkout](../animated#verify) and its image dependency built with WebP enabled. The capture also uses Rune’s timing scanner.
* Run `python3 -B -m rune.webp.compare` with Pillow to compare 336 additional stills against the source RGBA patterns and libwebp on both Linux CPU targets.

## Replay the download

Extract [webp.zip](https://parkerrdev.github.io/metal-lang/downloads/webp.zip) and run `python3 -B replay_webp.py` from its root. Use `python -B replay_webp.py` on Windows. If a Unix extractor removed the executable bits, run `chmod +x */webp` first. The replay needs Python 3.10 or newer and works offline.

The [native workflow](https://github.com/ParkerrDev/metal-lang/actions/runs/49269519540) ran on x86-64 and ARM64 machines with Linux, macOS and Windows. [Each result](../../docs/webp-replay.json) covers 23 animated draws (93,019 pixels), eight stills (45,670 pixels) and 28 rejected requests. The stills use the first compressed rectangle of each animation and compare it against the original RGBA pattern.

The [checksum](https://parkerrdev.github.io/metal-lang/downloads/webp.sha256) covers the whole archive. From the checkout, rebuild it from the workflow artifact with `python3 -B -m rune.animated.download --webp animated-kits docs/webp-replay.json build/webp.zip`. Run `python3 -B -m unittest rune.animated.test_download` to verify all three animation downloads.
