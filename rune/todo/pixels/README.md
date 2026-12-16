# Rendering Todo in Metal Lang

The optional renderer takes the [Todo task](../app) from a click to an opaque frame. The first task updates the rows and emits drawing commands. The second reads those commands and paints a 360 by 240 or 720 by 480 surface. The platform still owns the window, clock, input events and final display.

## Build a desktop kit

From the Metal Lang root on x86-64 Linux, use the [Todo prerequisites](../app/README.md#build-and-run) plus `llvm-ar`. Choose a fresh output directory.

```sh
make -j1 solver cross
python3 -B -m rune.todo.app.build --pixels -o build/todo-pixels
cd build/todo-pixels/x86_64-linux
python3 -B replay.py
./todo
```

Use `--target aarch64-macos`, for example, to stage just one kit. Each target includes two standalone Metal Lang sources, two stream modules, a manifest, the host and a display-free replay. Run the replay on the matching target. The Linux and macOS kits link locally with GTK 4 development files or Xcode command line tools. The Windows kit includes the unsigned Todo.exe. Replay checks both embedded modules and exercises four initial frames, four frames from an interrupted press and two frames during row edits before any window is opened.

To build just the renderer from the repository root, run `python3 -B -m rune.todo.pixels.build --target x86_64-linux -o build/paint-todo`. Feed one packet on standard input. Standard output is a single top-down BGRA8 frame with opaque alpha and no image header.

| Input before the drawing reply | Output | Purpose |
| --- | --- | --- |
| No prefix | 345,600 bytes | Scalar reference scenes with linear-light blending |
| Four ASCII bytes `RT1X` and a little-endian u32 | 345,600 bytes | Window at unit scale |
| Four ASCII bytes `RT2X` and a little-endian u32 | 1,382,400 bytes | Window at double scale |

The u32 is the task's progress bar width in thousandths of a point, clamped to 0 through 312,000. Rounding after scaling matters. For example, the first pixel appears at 0.25 points on a double-density screen. GTK and AppKit choose the window mode from the drawing scale. The Win32 host currently presents at 1×.

## What the renderer accepts

[Canvas validation](canvas.kn) reads a little-endian count and at most 93 [records](../app/draw.h) of 60 bytes each. The maximum drawing reply is 5,584 bytes, or 5,592 with the window prefix. A one-byte sentinel detects trailing data. The first command must fill the whole frame. Later commands can draw rounded boxes, show captions, set a rectangular clip or restore it. The clip depth is one. The renderer accepts Todo's six fixed captions and serials from 4 to 4,294,967,295 in canonical decimal. Text fields must end in zero padding. A rejected list returns 64 without emitting any of the partially painted frame. A short output stream returns 2. The next valid call repaints the background.

[Painting](paint.kn) uses circular corner distances. The [window path](window.kn) converts premultiplied fragments to 8-bit values before blending. The [scalar reference path](../../paint) uses linear light and the sRGB transfer functions. Both use the same renderer task. One opaque pixel seeds the background. Copying the initialized prefix clears the frame in 17 copies at 1× or 19 at 2×.

The [shared masks](glyphs.json) and [window masks](window.json) store 38,758 coverage bytes for Inter Regular at 13 points and Inter Medium at 12 points, under the [Inter license](Inter-LICENSE.txt). Four horizontal phases per digit and 12 pair adjustments let the task render new serials. It packs seven samples per word across 22 lists. The application does not load Python, Rust or installed fonts to paint a frame. The second task reserves 1,573,440 bytes on each CPU, including its frame. The host also reserves 1,382,400 bytes for the output.

## Motion between clicks

The optional build [extends the event task](motion.py) with [motion state](motion.kn). The default task source and module bytes stay unchanged. For operation 10, the window sends its density in x, either 1 or 2. Zero still requests the original list for the scalar reference. A window draw selects the longer row clock until reset or a scalar draw. The pixel task accepts the following extra records only with a window prefix.

| Kind | Contents |
| --- | --- |
| 5 | An animated progress bar. Its radius field carries the binary32 width in device pixels. |
| 6 | A checkbox. The color word carries a unit binary32 fraction. Three bytes in the text area hold the press ticks, release ticks and color mask. |
| 7, 8 | A row title or the timing label. The color word holds the fraction and the radius field holds the mask. |
| 9 | A row card with its top edge in device pixels, group opacity and a flag for moving text. |
| 10 | The list clip with its animated bottom edge and a flag for moving footer text. |
| 11 | The Add label with press and release ticks and the remaining vertical distance. |

The low four mask bits identify settled lightness, chroma coordinates and alpha. Bit four selects the destination state. The [renderer](blend.kn) interpolates premultiplied OKLab channels, converts them to sRGB and adjusts glyph coverage for the current luminance. A press takes six ticks. Its release can start before those ticks finish. Both curves continue, and the drawing edges ease onto the device grid as the control stops moving.

Changing a row preserves its color velocity on reversal. Row serials identify the 16 most recently animated checkboxes. A seventeenth distinct edit can evict an older transition. The timing control has a separate slot. The event task uses 1,058,200 bytes per window on both CPUs. [Lean](../../../proofs/TodoPixels.lean) verifies the two signed spring recurrences, their bounds across retargets, table indices and lane products. These arithmetic proofs do not certify the compiled window task or visual equivalence.

### When the list changes

The [event task](flow.kn) retains the deleted row’s serial and completion state before compacting the list. For up to 40 ticks it redraws the visible rows, the list clip and the footer. Removing the middle row leaves the first row in place. Removing the last row keeps the list aligned with the shrinking viewport. Adding a fourth row grows the viewport by 33 points and scrolls the remaining seven. The [Add animation](add.kn) keeps the button’s center at full precision even as its edges round to the device grid.

The [renderer](layers.kn) paints a fading card and its children together before applying opacity. The saved background fits in 73 scanlines of 624 pixels. A row with moving text uses the [Inter outlines](curves.json) exported by [Rune’s text system](oracle/glyphs.rs). The 98 shapes include the Add label held at 96% of its normal size. They contain 1,869 monotone quadratic pieces. Horizontal edges contribute no signed area.

Rune uses the [Windfoil box filter](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-render/src/shaders/outline.wgsl) for moving glyphs. The [Metal Lang implementation](outline.kn) clips each edge to a pixel and measures the signed area under it. The integral of x dy along a quadratic has a cubic integrand, so Simpson’s rule integrates the interior segment exactly in real arithmetic. Binary32 evaluation and 8-bit blending can still differ from the GPU. The winding buffer holds one glyph, at most 26 by 28 samples.

## Check the results

The [test suite](test_pixels.py) uses Clang, LLVM, GTK 4, QEMU user mode, Python, Unicorn, Pillow and BLAKE3. Run it after building Metal Lang and the solver. The ordinary tests use the recorded [reference hashes](frames.json). They do not require the Rune checkout.

```sh
uv run --no-project --with unicorn==2.1.4 --with pillow==13.0.0 --with blake3==1.0.8 \
    python -B -m unittest -v rune.todo.pixels.test_pixels
lean -j1 -DwarningAsError=true proofs/TodoPixels.lean
```

### Direct application comparison

[Capture](snapshots.py) runs the unmodified upstream Todo binary. It sends the same taps as the [state tests](../reference.py) and saves the final `--snap` result after settling. The [88 SHA-256 hashes](snapshots.json) cover 22 cases, two motion modes and two scales. Each digest covers every byte of decoded RGBA, independent of PNG compression. No reference image is taken from a Metal Lang display list.

Each Linux target ran the same inputs through its own compiled event and renderer tasks. Both x86-64 and QEMU Arm64 matched **19,008,000 pixels per CPU**. These are settled frames from one Linux font and GPU configuration. Capture without `--cpu-boot`. That instrumentation can change how Rune fills glyph masks, even in the GPU snapshot. In this run, enabling it moved three or four pixels by one byte level in affected frames.

### Moving frames

The [animation capture](animation.py) sends a tap to the original application and records every frame without asking it to settle. The 24 sequences cover checking the second row, unchecking the first and changing timing modes. Each runs in both modes at 1× and 2×, with 30 ms and 150 ms holds. Each sequence lasts 68 frames at 60 Hz. The [index](animation.json) includes a SHA-256 of all RGBA bytes in order for each sequence. The [lossless frame data](animation.xz) stores changes from the initial frame, shared across the two hold lengths.

| Result per Linux CPU | Count |
| --- | ---: |
| Frames compared | 1,632 |
| Byte-identical frames | 1,613 |
| Frames with a difference | 19 |
| Pixels compared | 352,512,000 |
| Pixels with a difference | 52 |
| Largest absolute difference in an 8-bit channel | 1 |

The tests compare every pixel and require opaque alpha. They allow at most eight differing pixels in any one frame, plus the limits above for the whole run. Differences occur at checkbox and bar edges. Separate interruption tests remove the preceding row, reverse a checkbox in flight and reset the scene. Those tests check state continuity without claiming upstream pixel parity for those edits.

### Adding and removing rows

The [row index](reflow.json) and [lossless archive](reflow.xz) cover 16 more sequences. Each starts with the original three rows and a 150 ms hold. The cases add one row or remove the first, middle or last row, in both timing modes at both scales. Each Linux build compares all 68 frames per sequence, including the hold and every repeated frame. The archive reader releases each patch after its last use and verifies both the uncompressed data and each decoded RGBA sequence.

| Result per Linux CPU | Count |
| --- | ---: |
| Frames compared | 1,088 |
| Byte-identical frames | 524 |
| Frames with a difference | 564 |
| Pixels compared | 235,008,000 |
| Pixels with a difference | 11,631 |
| Largest absolute difference in an 8-bit channel | 1 |

A second list edit replaces the active list motion. Overlapping edits, longer scrolled lists, short holds on Add and other fonts or GPU configurations need independent frame comparisons.

### Clicking a moving row

Delete the first row. Six ticks later, the next checkbox covers y = 65 through 80. Clicking at (44, 71) toggles it. Clicking at (44, 58) does nothing until the checkbox reaches that point. If you press at (44, 71) and hold still, the same row receives the release even after it slides away. Move the pointer and the window checks the new location.

The [input handler](routing.kn) samples the center of the logical pixel. It shares the list displacement, viewport and seven candidate rows with [painting](flow.kn). The fading copy of a deleted row has no input target. A stationary pointer keeps its last inside or outside decision, and release still checks the original key. The two saved coordinates cost 16 bytes per window. The default task and its published proof inputs are unchanged.

The [capture tool](interaction.py) checks the pinned source and includes the original Todo view in a [Rune runtime probe](oracle/input.rs). It asks Rune for the interactive path at every y coordinate in 18 columns, including both sides of each horizontal boundary. The [record](interaction.json) stores each column as a sequence of y and slot pairs. A slot of -1 means empty space. A separate run sends events to the unmodified Todo executable and reads the final row keys, check marks and timing mode from its tree.

| Comparison per Linux CPU | Matched |
| --- | ---: |
| 16 sequences, 41 ticks, 18 columns and 240 scanlines | 2,833,920 of 2,833,920 picks |
| Press and release at one point | 92 of 92 |
| Move while pressed, then release | 48 of 48 |

The [replay](input_cases.py) tests x86-64 and emulated Arm64 at 1× and 2× in both timing modes. The first edit adds a fourth row or removes one of the original three. Each second press starts six ticks after the first release. These cases check event results. They do not compare the pixels after the second edit or test an operating system’s delivery of pointer events.

[Lean](../../../proofs/TodoPixels.lean) shows that a seven-row search includes every eligible row for a viewport up to 149 points high and displacement up to 40 points. If row shifts stay ordered, no two live rows can claim one sample. Lean also checks that the two vertical hit intervals agree with the scalar task at rest. These claims assume the stated geometry and do not verify native input code.

### Other checks

| Additional check | Result |
| --- | --- |
| Linux x86-64 and QEMU Arm64 | Each matched all 14 independent [scalar frame hashes](frames.json) and rejected 86 malformed packets without output. |
| GTK on Linux x86-64 | Both 720 by 480 snapshots matched the original application at 2×. |
| Win32 x86-64 and Arm64 | Both PE self-tests verified ten frame checksums in Unicorn. |
| macOS x86-64 and Arm64 | Both Mach-O rendering entries matched the 93-record scalar frame and the 2× overflow scene in Unicorn. They also matched Linux on an insertion and a deletion frame. With one byte too little space, the output remained untouched at both sizes. |
| Damaged module | Native Linux x86-64 and the four Windows and macOS emulations returned 65 for a single flipped bit. |
| [Lean](../../../proofs/TodoPixels.lean) | Bounds for packet and frame access, blending, animation indices, signed spring arithmetic, outline and strip addresses, and background copies. |

The [scalar driver](reference.py) checks painting for the same commands using the earlier published host and Rune's CPU renderer. Twelve cases follow event traces and two cover serial numbers and clipping. The Lean results cover arithmetic and copy invariants. Correctness of every emitted shader instruction, exact agreement on every moving frame, arbitrary editable text, platform event delivery and physical Windows and macOS presentation remain open.

## Reproduce the fixtures

Use the pinned Rune checkout at `6310d14246e7dc3955f74990ef5604388c18e086`. The following commands assume it is at `.research/rune`, with Pillow and Unicorn in the Python environment. Direct snapshots and glyph calibration use offscreen GPU rendering. Keep each Cargo target directory separate. The helper uses the compiled text and core libraries from the upstream Todo build, so use the same Rust toolchain for both. Its own small Cargo manifest needs the locked anyhow package in the local cache.

```sh
export RUSTUP_TOOLCHAIN=1.99.1
root="$PWD/.research/rune"
out="$PWD/build/todo-reference"
cargo build --locked -j1 --manifest-path "$root/Cargo.toml" -p todo --target-dir "$out/app"
cargo build --locked -j1 --manifest-path "$root/Cargo.toml" -p rune-ref --target-dir "$out/cpu"
cargo fetch --locked --manifest-path rune/todo/pixels/oracle/Cargo.toml
python3 -B -m rune.todo.pixels.snapshots "$root" "$out/app/debug/todo"
python3 -B -m rune.todo.pixels.animation "$root" "$out/app/debug/todo"
python3 -B -m rune.todo.pixels.animation "$root" "$out/app/debug/todo" --rows
python3 -B -m rune.todo.pixels.interaction "$root" "$out/app/debug/deps" "$out/input"
python3 -B -m rune.todo.pixels.capture "$root" "$out/app/debug/deps" "$out/text" --check
python3 -B -m rune.todo.pixels.reference "$root" "$out/text/debug/todo-glyphs" \
    "$out/cpu/debug/rune-ref" --check
```

[Text capture](capture.py) checks 100 two-digit strings, four longer examples and 2,048 seeded serials in each layout. A separate [alphanumeric grid](oracle/probe.rs) draws 496 isolated glyphs per scale. It covers every required window mask. At half coverage, the GPU and CPU can round to neighboring values, 127 and 128. The helper checks the isolated white-on-black samples and rejects any other mismatch. The app snapshots are never used to select mask values. To record new fixtures for review, use `--record` with the snapshot and animation commands and omit `--check` on the other two commands.
