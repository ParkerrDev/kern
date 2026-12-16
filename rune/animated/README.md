# Play an animated image

Metal Lang reads frame delays from GIF, animated WebP and APNG files. Ask for any number of sample times in one request, up to 65,536. Each answer contains a zero-based frame index and the next change in seconds from the start. The GIF program also decodes a selected frame to straight-alpha RGBA8. Both programs run without a codec library.

For repeated draws, use the [playback cache](../playback). It decodes GIF, APNG and lossless WebP frames in one forward pass and keeps each selected frame with its mip levels for Paint.

## Try the timing program

From the checkout root on x86-64 Linux, build the cross compiler and ask about three frames in a [two-pixel-wide WebP](fixtures/three.webp).

```sh
make cross
python3 -B -m rune.animated.build -o build/timing
python3 -B -m rune.animated rune/animated/fixtures/three.webp \
  --timing build/timing --plays 1 --at 0 0.1 0.111 1.5
```

At 0.1 seconds Metal Lang selects frame 1. At 0.111 it selects frame 2. At 1.5 it holds frame 2 and returns `null` for the next change. A delay of 10 ms or less lasts 100 ms, following [Rune's timing rule](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/animated/scan.rs). Negative times start at zero. The caller supplies the total number of plays. Zero, the default, repeats indefinitely. The task does not extract loop counts from the file.

## Decode a GIF

```sh
python3 -B -m rune.animated.build --gif -o build/gif
python3 -B -c 'from rune.animated.gif_capture import containers; from pathlib import Path; Path("build/sample.gif").write_bytes(dict(containers())["disposal"])'
python3 -B -m rune.animated build/sample.gif --gif build/gif --at 0.06 --rgba build/frame.rgba
```

The command reports width, height, count, index and deadline. It creates a new file of four bytes per pixel in row order. The decoder expands LZW phrases, reorders interlaced rows, applies global and local palettes, respects transparency and handles keep, clear and restore-previous disposal. It starts with a transparent canvas and clears to transparent black. For restore-previous it skips the earlier temporary draw, leaving the canvas as it was before that frame. Each request starts from the beginning of the file.

Use `protocol.frame(output).texture()` to supply a named texture to the [mip selector](../mips/scene.py). The [end-to-end test](test_playback.py) feeds the result through mip selection, page packing and Paint with nearest sampling at source size.

## Wire format and bounds

All numbers are little-endian. [protocol.py](protocol.py) encodes requests and decodes both reply types. A request starts with `KAT1`, then three u32 fields for image byte count, play count and sample count. The file bytes come next, followed by finite binary64 times in seconds.

* Timing returns `KAR1`, two u32 counts for frames and samples, the cumulative binary64 end of every frame and one record per sample. Each record holds the frame index and deadline presence as two u32 fields, then a binary64 deadline. An absent deadline has a zero payload.
* GIF takes exactly one time. It returns `KAG1`, width, height and frame count as u32 fields, one sample record and the full RGBA canvas.
* The file limit is 16 MiB. A timeline holds up to 65,536 frames. A recognizable file with no frame ends can only answer a request without samples. The GIF canvas is at most 2,048 by 2,048 pixels. The sum of the decoded rectangles through the requested frame cannot exceed 16,777,216 pixels. GIF LZW minimum code sizes range from 2 through 8. The decoder requires an end code and a sub-block terminator.
* Invalid requests and unrepresentable deadlines return status 64 without a reply. Host input and output limits can reject a transaction before the task runs. At very large times binary64 rounding can collapse adjacent deadlines.

Timing follows Rune's permissive prefix scans, including partial files. A timing result cannot certify image integrity. The GIF decoder checks the pixel stream through the requested frame. Later compressed frames may still be invalid. The [APNG decoder](../apng) handles grayscale, palette, RGB and alpha frames, including Adam7 interlacing. The [WebP decoder](../webp) handles VP8L stills and animations. The [playback controls](../transport) work with a [resident cache](../playback). Lossy VP8 pixels, 16-bit PNG, color profiles, streaming eviction and shared atlas scheduling remain open.

## Verify

```sh
python3 -B -m unittest rune.animated.test_playback rune.animated.test_lzw
lean -j1 -DwarningAsError=true proofs/Animated.lean
python3 -B -m rune.animated.kits
```

The tests use x86-64 Linux and `qemu-aarch64-static`. The kit builder links each executable twice and compares its bytes, then checks that all three operating systems embed the same module for each CPU. Inside a target folder under `build/animated-kits`, run `python3 -B replay.py` on that machine.

[Animated.lean](../../proofs/Animated.lean) proves the binary search returns the first frame whose end exceeds the time, or the last frame if every end has passed. It proves uniqueness, bounds and a limit of floor(log₂ n) + 1 comparisons for a nonempty timeline with ordered comparisons. The proof assumes those comparisons and abstracts away floating arithmetic, parsing, decoding and machine instructions.

[Timing observations](timing.json) use the exact upstream scanners and [eager selector](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/animated/mod.rs#L118). [GIF pixels](gifs.json) come from Rune's locked image 0.25.10 and gif 0.14.2 decoder before color conversion. Neither reference program ships in the runtime. To reproduce them, put Rune revision `6310d14246e7dc3955f74990ef5604388c18e086` at `.research/rune` and run the commands below. The second command needs a GIF-enabled image library built with Rust 1.99.1, with Cargo dependency files beside it.

```sh
python3 -B -m rune.animated.cases --check
python3 -B -m rune.animated.gif_capture --check --image path/to/libimage-HASH.rlib
```

## Replay the download

Extract [animated.zip](https://parkerrdev.github.io/metal-lang/downloads/animated.zip) and run `python3 -B replay.py` from the extracted directory. Use `python -B replay.py` on Windows. On Unix, if your extractor removed executable permissions, run `chmod +x */gif */timing` first. The replay selects programs for the host CPU and operating system. It requires Python 3.10 or newer and works offline.

[Each native run](../../docs/animated-replay.json) matched 2,080 samples across 159 timelines, 18 GIF draws including six final holds and 37 rejections. The [workflow](https://github.com/ParkerrDev/metal-lang/actions/runs/49264744961) tested x86-64 and ARM64 on Linux, macOS and Windows. The [archive checksum](https://parkerrdev.github.io/metal-lang/downloads/animated.sha256) covers the programs, their Metal Lang sources, the inputs and the replay scripts.

To rebuild the archive from the extracted workflow artifact, run `python3 -B -m rune.animated.download animated-kits docs/animated-replay.json build/animated.zip`. Run `python3 -B -m unittest rune.animated.test_download` to check the published files in a checkout.
