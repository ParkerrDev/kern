# Rendering Todo in Kern

The optional renderer takes the [Todo task](../app) from a click to an opaque frame. The first task updates the rows and emits drawing commands. The second reads those commands and paints a 360 by 240 or 720 by 480 surface. The platform still owns the window, clock, input events and final display.

## Build a desktop kit

From the Kern root on x86-64 Linux, use the [Todo prerequisites](../app/README.md#build-and-run) plus `llvm-ar`. Choose a fresh output directory.

```sh
make -j1 solver cross
python3 -B -m rune.todo.app.build --pixels -o build/todo-pixels
cd build/todo-pixels/x86_64-linux
python3 -B replay.py
./todo
```

Use `--target aarch64-macos`, for example, to stage just one kit. Each target includes two standalone Kern sources, two stream modules, a manifest, the host and a display-free replay. Run the replay on the matching target. The Linux and macOS kits link locally with GTK 4 development files or Xcode command line tools. The Windows kit includes the unsigned Todo.exe. Replay checks both embedded modules and exercises four initial frames before any window is opened.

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

The [shared masks](glyphs.json) and [window masks](window.json) store 38,758 coverage bytes for Inter Regular at 13 points and Inter Medium at 12 points, under the [Inter license](Inter-LICENSE.txt). Four horizontal phases per digit and 12 pair adjustments let the task render new serials. It packs seven samples per word across 22 lists. The application does not load Python, Rust or installed fonts to paint a frame. The second task reserves 1,388,192 bytes on each CPU, including its frame. The host also reserves 1,382,400 bytes for the output.

## Check the results

The [test suite](test_pixels.py) uses Clang, LLVM, GTK 4, QEMU user mode, Python, Unicorn, Pillow and BLAKE3. Run it after building Kern and the solver. The ordinary tests use the recorded [reference hashes](frames.json). They do not require the Rune checkout.

```sh
uv run --no-project --with unicorn==2.1.4 --with pillow==13.0.0 --with blake3==1.0.8 \
    python -B -m unittest -v rune.todo.pixels.test_pixels
lean -j1 -DwarningAsError=true proofs/TodoPixels.lean
```

### Direct application comparison

[Capture](snapshots.py) runs the unmodified upstream Todo binary. It sends the same taps as the [state tests](../reference.py) and saves the final `--snap` result after settling. The [88 SHA-256 hashes](snapshots.json) cover 22 cases, two motion modes and two scales. Each digest covers every byte of decoded RGBA, independent of PNG compression. No reference image is taken from a Kern display list.

Each Linux target ran the same inputs through its own compiled event and renderer tasks. Both x86-64 and QEMU Arm64 matched **19,008,000 pixels per CPU**. These are settled frames from one Linux font and GPU configuration. Capture without `--cpu-boot`. That instrumentation can change how Rune fills glyph masks, even in the GPU snapshot. In this run, enabling it moved three or four pixels by one byte level in affected frames.

| Additional check | Result |
| --- | --- |
| Linux x86-64 and QEMU Arm64 | Each matched all 14 independent [scalar frame hashes](frames.json) and rejected 47 malformed packets without output. |
| GTK on Linux x86-64 | Both 720 by 480 snapshots matched the original application at 2×. |
| Win32 x86-64 and Arm64 | Both PE self-tests verified four frame checksums in Unicorn. |
| macOS x86-64 and Arm64 | Both Mach-O rendering entries matched the 93-record scalar frame and the 2× overflow scene in Unicorn. One byte short, the output remained untouched at both sizes. |
| Damaged module | Native Linux x86-64 and the four Windows and macOS emulations returned 65 for a single flipped bit. |
| [Lean](../../../proofs/TodoPixels.lean) | Bounds for packets, pens, packed samples, blending, progress widths, cleared prefixes and both frame sizes. |

The [scalar driver](reference.py) checks painting for the same commands using the earlier published host and Rune's CPU renderer. Twelve cases follow event traces and two cover serial numbers and clipping. The Lean results cover arithmetic and copy invariants. Correctness of every emitted shader instruction, intermediate animation frames, arbitrary editable text, platform event delivery and physical Windows and macOS presentation remain open.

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
python3 -B -m rune.todo.pixels.capture "$root" "$out/app/debug/deps" "$out/text" --check
python3 -B -m rune.todo.pixels.reference "$root" "$out/text/debug/todo-glyphs" \
    "$out/cpu/debug/rune-ref" --check
```

[Text capture](capture.py) checks 100 two-digit strings, four longer examples and 2,048 seeded serials in each layout. A separate [alphanumeric grid](oracle/probe.rs) draws 496 isolated glyphs per scale. It covers every required window mask. At half coverage, the GPU and CPU can round to neighboring values, 127 and 128. The helper checks the isolated white-on-black samples and rejects any other mismatch. The app snapshots are never used to select mask values. To record new fixtures for review, use `--record` with the snapshot command and omit `--check` on the other two commands.
