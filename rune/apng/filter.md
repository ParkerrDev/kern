# APNG scanlines and compositing

[filter.kn](filter.kn) takes one inflated, noninterlaced RGBA8 frame at a time. Include the fragment inside a Metal Lang task after declaring `var screen_w`, `var screen_h`, `buf canvas[16777216]` and `buf inflated[16779264]`. Begin with a transparent canvas and process frames in file order through the selected frame.

```kn
if apng_draw(n, x, y, w, h, blend, dispose, remaining) != 0 { return 64; }
```

The canvas uses straight alpha and row-major RGBA bytes. Each side may be 1 to 2,048 pixels. The frame must fit inside it. The first `n` bytes of `inflated` contain exactly `h` rows. A row starts with a PNG filter byte (0 to 4) followed by `4 * w` bytes. The [sample decoder](samples.kn) shares the inverse filter for packed rows and supplies expanded RGBA8 rows with filter zero for compositing. Filtering operates in place, using only this frame's reconstructed rows. An invalid shape, length, filter or operation returns 64 before modifying the canvas. The caller handles file validation, decompression and cumulative work limits.

With `remaining = 0`, the result is the frame to display. Blend 0 replaces the rectangle, including RGB values under zero alpha. Blend 1 applies source over with the binary32 operation order and byte truncation used by Rune's image 0.25.10 dependency. For earlier frames, pass the positive distance to the selected frame. Disposal 0 keeps the draw, 1 clears the rectangle and 2 leaves the incoming canvas unchanged.

An overlapping Previous after Background preserves the cleared region. In this case image 0.25.10 can restore pixels from before the clear. The two results differ.

## Check the pixel operations

Run `python3 -B -m unittest rune.apng.test_filter` from the repository root with `metallang-cross` and `qemu-aarch64-static` available. The test encodes scanlines independently, exercises each disposal mode and rejects invalid inputs.

The blend reference is the SHA-256 of 65,536 RGBA pixels. To reproduce it with image 0.25.10, visit background alpha `b` from 0 to 255 and foreground alpha `a` from 0 to 255 within each row. Call `Pixel::blend` on `Rgba([0, 255, a ^ b, b])` with `Rgba([255, 0, b.reverse_bits(), a])`, using byte channels. Hash the four output bytes per pixel in that order.
