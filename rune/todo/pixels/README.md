# Rendering Todo in Kern

The optional renderer takes the [Todo task](../app) from a click to an opaque frame. The first task updates the rows and emits drawing commands. The second reads those commands and paints the 360 by 240 surface. The platform still owns the window, clock, input events and final display.

## Build a desktop kit

From the Kern root on x86-64 Linux, use the [Todo prerequisites](../app/README.md#build-and-run) plus `llvm-ar`. Choose a fresh output directory.

```sh
make -j1 solver cross
python3 -B -m rune.todo.app.build --pixels -o build/todo-pixels
cd build/todo-pixels/x86_64-linux
python3 -B replay.py
./todo
```

Use `--target aarch64-macos`, for example, to stage just one kit. Each target includes two standalone Kern sources, two stream modules, a manifest, the host and a display-free replay. Run the replay on the matching target. The Linux and macOS kits link locally with GTK 4 development files or Xcode command line tools. The Windows kit includes the unsigned Todo.exe. Replay checks both embedded modules and exercises two initial frames before any window is opened.

To build just the renderer from the repository root, run `python3 -B -m rune.todo.pixels.build --target x86_64-linux -o build/paint-todo`. Feed one binary drawing reply on standard input. Standard output contains 345,600 bytes of top-down BGRA8, with an opaque alpha channel. There is no image header.

## What the renderer accepts

[Canvas validation](canvas.kn) reads a little-endian count and at most 93 [records](../app/draw.h) of 60 bytes each. A full input is 5,584 bytes. A one-byte sentinel detects trailing data. The first command must fill the whole frame. Later commands can draw rounded boxes, show captions, set a rectangular clip or restore it. The clip depth is one. The renderer accepts Todo's six fixed captions and serials from 4 to 4,294,967,295 in canonical decimal. Text fields must end in zero padding. A rejected list returns 64 without emitting any of the partially painted frame. A short output stream returns 2. The next valid call repaints the background.

[Painting](paint.kn) uses Rune's circular corner distances and the [shared sRGB transfer and blending code](../../paint). The [mask fixture](glyphs.json) contains 9,668 coverage bytes from Inter Regular at 13 pixels and Inter Medium at 12 pixels, under the [Inter license](Inter-LICENSE.txt). Four horizontal phases per digit and 12 pair adjustments let the task render new serials. The builder packs seven samples per word across six lists. The desktop application has no runtime dependency on Rust, Python or installed fonts for the canvas. The second task reserves 351,336 bytes on each CPU, including its frame. The host also holds a separate 345,600-byte output buffer.

## Check the results

The [test suite](test_pixels.py) uses Clang, LLVM, GTK 4, QEMU user mode, Python, Unicorn, Pillow and BLAKE3. Run it after building Kern and the solver. The ordinary tests use the recorded [reference hashes](frames.json). They do not require the Rune checkout.

```sh
uv run --no-project --with unicorn==2.1.4 --with pillow==13.0.0 --with blake3==1.0.8 \
    python -B -m unittest -v rune.todo.pixels.test_pixels
lean -j1 -DwarningAsError=true proofs/TodoPixels.lean
```

| Check | Observed result |
| --- | --- |
| Linux x86-64 and QEMU Arm64 | Each matched all 14 full-frame RGBA hashes and rejected 40 malformed inputs with no output. |
| GTK on Linux x86-64 | Both offscreen 720 by 480 snapshots matched exact 2× replication. |
| Win32 x86-64 and Arm64 | Both PE self-tests matched two frame checksums in Unicorn. |
| macOS x86-64 and Arm64 | Both Mach-O rendering entries in Unicorn matched the 93-record frame and left the destination untouched when one byte short. |
| Damaged module | Native Linux x86-64 and the four Windows and macOS emulations returned 65 for a single flipped bit. |
| [Lean](../../../proofs/TodoPixels.lean) | Arithmetic bounds for records, decimal accumulation, quarter-pixel positioning, packed masks and frame addresses. |

Twelve cases come from input traces through the earlier published Todo host. Two synthetic canvases cover serials and clipped edges. The [reference driver](reference.py) requests each full caption from Rune, creates a scalar scene from the host commands and obtains the RGBA hash from Rune's own CPU renderer. It does not consult Kern's packed masks or digit placement logic. This isolates painting for the same commands. Full comparisons with upstream application screenshots, arbitrary editable text, high-density font rasterization, system input and physical Windows and macOS display tests remain open. The Lean arithmetic results do not prove that every instruction implements the reference shader.

## Reproduce the fixtures

Use the pinned Rune checkout at `6310d14246e7dc3955f74990ef5604388c18e086`. The following commands assume it is at `.research/rune`. Keep each Cargo target directory separate. The helper uses the compiled text and core libraries from the upstream Todo build, so use the same Rust toolchain for both. Its own small Cargo manifest needs the locked anyhow package in the local cache.

```sh
export RUSTUP_TOOLCHAIN=1.99.1
root="$PWD/.research/rune"
out="$PWD/build/todo-reference"
cargo build --locked -j1 --manifest-path "$root/Cargo.toml" -p todo --target-dir "$out/app"
cargo build --locked -j1 --manifest-path "$root/Cargo.toml" -p rune-ref --target-dir "$out/cpu"
cargo fetch --locked --manifest-path rune/todo/pixels/oracle/Cargo.toml
python3 -B -m rune.todo.pixels.capture "$root" "$out/app/debug/deps" "$out/text" --check
python3 -B -m rune.todo.pixels.reference "$root" "$out/text/debug/todo-glyphs" \
    "$out/cpu/debug/rune-ref" --check
```

[Capture](capture.py) compares the digit model with 100 two-digit strings, four longer examples and 2,048 seeded serials. It verifies full quad positions and alpha bytes. Omit `--check` to regenerate a fixture for review.
