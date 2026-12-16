# Paint

[Paint](paint.kn) checks rounded rectangle containment and blends a single premultiplied channel. [Triangle](triangle.kn) computes hard-edge coverage at a pixel center. The [panel](panel.kn) takes its triangles from a Metal Lang solid.

## Desktop executables

[Download a renderer](https://parkerrdev.github.io/metal-lang/#paint) and open README.txt in the extracted folder. Each ZIP includes the command-line program, its Metal Lang source and five scenes. The [SHA-256 list](../../docs/downloads/paint/SHA256SUMS) detects download errors. These builds have no publisher signature.

On each of the [six native runners](https://github.com/ParkerrDev/metal-lang/actions/runs/49249314973), the CPU renderer matched 149 Rune frames (580,136 pixels), reproduced 138 of them with the device clip format and rejected 59 malformed streams. Both clip formats matched independent calculations for 15 blur scenes, 28 image scenes and 17 backdrop scenes. Each build also rejected nine malformed blur streams, 34 malformed image streams, 23 malformed backdrop streams and a module with one flipped bit. The [results](../../docs/paint-replay.json) identify the exact executables, fixtures and source. These checks cover offscreen rendering. GPU presentation and interactive windows require separate tests.

Run `python3 -B tests/paint_downloads.py` to check the six published archives offline. With the workflow's extracted paint-kits folder, rebuild them using `python3 -B -m rune.paint.downloads path/to/paint-kits docs/paint-replay.json -o build/repacked`.

A [bounded stream host](../../native/stream) runs the same paint task on Windows, Linux and macOS. Cross-build from x86-64 Linux with Clang and LLVM. Use either CPU prefix `x86_64` or `aarch64` and a system suffix `-linux`, `-macos` or `-windows`.

```sh
make cross
python3 -B -m rune.paint.build --target x86_64-windows -o build/paint.exe
python3 -B -m rune.paint.build --target aarch64-macos -o build/paint
python3 -B -m rune.paint.build --target x86_64-linux -o build/paint-linux
build/paint-linux < docs/metallang-transforms.krs > build/render.rgba
magick docs/metallang-transforms.png -depth 8 rgba:- | cmp - build/render.rgba
```

For fixed icons, `--outline` reserves exactly four output bytes per pixel. The desktop host reads through EOF and writes only on success. The original Linux targets `x86_64` and `aarch64` keep direct task I/O. All variants produce raw RGBA8. Run `python3 -B -m rune.paint.kits` to create a new `build/paint-kits` directory. Each folder contains two executables, the source, test cases and a standalone Python replay. One executable carries a deliberate one-bit error for the rejection check. Run `python3 -B replay.py` inside the matching folder on its target. The [workflow](../../.github/workflows/paint.yml) records the hashes and results separately for every OS and CPU.

### Smaller devices

Build with `--compact` to reduce the space reserved for frames, layers and filter samples. The five example scenes produce the same pixels. The compact renderer rejects scenes that exceed its limits with status 64 and no partial output.

| Limit | Standard | Compact |
| --- | ---: | ---: |
| Width or height in pixels | 4,096 | 1,024 |
| Glyph or image atlas side | 2,048 | 512 |
| Records | 65,536 | 4,096 |
| Live layer and scratch pixels | 1,048,576 | 262,144 |
| Maximum input bytes | 34,603,056 | 2,162,736 |
| Linux task mapping request in bytes | 195,531,856 | 15,832,144 |

The [allocation study](../../docs/paint-capacity.json) measures one guest `mmap` request with QEMU user mode on x86-64 and ARM64. The compact task requested 91.9% less address space. This measures the requested mapping before page rounding. Resident memory, other host buffers and peak system memory remain unmeasured. The [replay](measure_capacity.py) also checks the five demo hashes with native x86-64 and emulated ARM64 Linux. The [boundary tests](test_compact.py) exercise maximum packets, out-of-range dimensions, record counts and the shared layer pool. The [Lean model](../../proofs/PaintCapacity.lean) proves integer buffer bounds for the two profiles under the stated dimension, span and allocation assumptions.

```sh
make cross
python3 -B -m rune.paint.build --compact -o build/paint-small
build/paint-small < docs/metallang-backdrop.krs > build/small.rgba
magick docs/metallang-backdrop.png -depth 8 rgba:- | cmp - build/small.rgba
python3 -B -m rune.paint.test_compact
python3 -B -m rune.paint.measure_capacity
```

## Replay the Metal Lang mark

The [five site scenes](test_mark.py) produced identical RGBA8 pixels on Linux x86-64 and emulated ARM64. The outline and transform frames also matched the upstream Rune renderer. The [six native runs](../../docs/paint-replay.json) cover the original scenes in the download kits. Omit `--metallang` to regenerate those earlier inputs.

Run `python3 -B -m rune.paint.test_mark` after `make cross` with ImageMagick and `qemu-aarch64-static` installed. To check the two reference frames too, install the Python `blake3` module and pass `--reference PATH` with the path to [Rune's reference executable](../upstream.json).

![Outline, triangles and finished Metal Lang icon](../../docs/metallang-paint.png)

The [example](demo.py) triangulates the 16 vertices of the original benchmark icon. The outline, mesh and finished icon share those triangles. The [downloadable scene](../../docs/metallang-paint.krs) contains 81 records. The Metal Lang executable reads this file directly and writes raw RGBA8, with no window, Rust or Python runtime. From the repository root on x86-64 Linux, run

```sh
make cross
python3 -B -m rune.paint.build -o build/paint-scene
build/paint-scene < docs/metallang-paint.krs > build/mark.rgba
magick -size 720x256 -depth 8 rgba:build/mark.rgba -strip png32:build/mark.png
magick docs/metallang-paint.png -depth 8 rgba:- | cmp - build/mark.rgba
```

ImageMagick only encodes or decodes the PNG. To rebuild the stream from editable data, run

```sh
python3 -B -m rune.paint.demo --metallang > build/mark.json
python3 -B -m rune.paint.scene build/mark.json > build/mark.krs
cmp docs/metallang-paint.krs build/mark.krs
```

### Mixed scenes

For [Rune CPU scenes](https://github.com/anomalyco/rune/tree/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-ref), the [adapter](scene.py) packs the JSON into a little-endian stream. Use `--native-clip` for the seven-bit offsets in Rune's device instance layout. This switch changes the packing and clip rules. Both paths run on the CPU.

| Bytes | Meaning |
| --- | --- |
| 0 to 3 | ASCII `KRS1` or `KRS2` for CPU reference clips, or `KRI1` for device clips. Filtered layers use `KRS3` or `KRI2` respectively. Images use `KRS4` or `KRI3`. Backdrops use `KRS5` or `KRI4`. [Several pages](pages.md) use `KRS6` or `KRI5` |
| 4 to 23 | Five unsigned 32-bit integers giving width, height, record count, atlas width and atlas height |
| 24 to 39 | Four binary32 values giving premultiplied linear RGBA for the clear color |
| From 40 | One byte per glyph texel in row order, [RGBA page](#rgba-images) dimensions and data for image or backdrop tags, then the declared number of 128-byte records with optional 80-byte backdrop matrices |

Atlas dimensions are 1 through 2,048 on each axis. A single zero byte represents an unused one-pixel atlas. Rectangles, colors, parameters, UV fields and clips keep Rune's [instance layout](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-paint/src/instance.rs#L283-L301). The last 16 bytes hold four binary16 fade widths, four offset bytes and a packed clip radius word. The CPU convention divides offsets by 255. The device convention multiplies by a binary32 reciprocal of 127 and reserves each high bit for stop tables. The renderer rejects those flags. The original untagged triangle protocol below still requires zero in all 16 bytes.

| Kind | Metal Lang implementation |
| --- | --- |
| 0, 4, 11 | [Boxes and gradients](boxes.kn) with per-side borders, slants, radial and linear stops, rounded and continuous corners |
| 1, 3 | [Outer and inset shadows](shadow.kn), including holes, band windows and signed spread |
| 2 | [Glyph masks](glyph.kn) with direct or bilinear sampling, rotation, a coverage exponent and transparent out-of-atlas reads |
| 5, 6, 10 | [Strokes, dashed rings and text decoration](strokes.kn) and [triangles](coverage.kn) with per-edge smoothing |
| 7 | [RGBA images](#rgba-images) with tint, wrapping, scaling, inversion and color conversion |
| 8, 9 | [Layer scopes](composite.kn) with clipping, opacity, additive blending, cutouts, cached bounds and [Gaussian blur](#gaussian-layer-blur) |
| 12 | Empty effect slots, following the reference renderer. No custom shader runs. |
| 13 | [Backdrop blur and color matrices](#backdrop-filters) |

### Backdrop filters

A layer blur softens the contents of a group. A backdrop filter reads the pixels already behind a shape. Later draws stay sharp. The [example](../../docs/metallang-backdrop.krs) places a pane across the bottom half of each mark, then draws a crisp border. The three blur settings use sigma values of 1.58, 4.53 and 9.62 device pixels.

![Three frosted panes blur the bottom halves of the Metal Lang marks](../../docs/metallang-backdrop.png)

The [encoder](scene.py) selects `KRS5` or `KRI4` when a scene contains kind 13. Both modes read the image page dimensions after the glyph atlas. Two zeros mean no page. A backdrop uses `params = [sigma, 13, flag, scale]`, with nonnegative sigma, a flag of 0 or 1 and positive scale. Coordinates and sigma already use device pixels. The fill alpha sets the opacity. For flag 1, supply `matrix` with 20 values. The encoder appends 80 bytes after that record, four rows of five little-endian binary32 values. Each row takes straight sRGB, alpha and a bias. The filter clamps each output to the unit interval and converts back to premultiplied linear color. A bias can give a transparent input visible color.

The [plan](backdrop_plan.kn) aligns the region to the coarsest grid and chooses the blur strength by interpolating between two measured variances. [Reduction and expansion](backdrop_filter.kn) use 13 and 9 bilinear samples respectively. The first reduction in `KRS5` clamps at the continuous region boundary. In `KRI4` it clamps at the centers of the outer captured texels. Both modes use the existing linear-light renderer and truncate intermediate values toward zero in binary16. This comparison does not establish equivalence with the entire Rune CPU boot pipeline.

The renderer reserves 72 MiB of address space for three reusable spans and 5 MiB for matrices. Each filter writes only the planned regions and their two-texel margins. Sampling counts toward the shared budget of 134,217,728 work units. The [Metal Lang laws](test_backdrop_laws.py) check integer coordinates and slot bounds extracted from the sampler. [Lean](../../proofs/Backdrop.lean) checks the buffer layout, sampling margins and exact filter weights. Floating-point arithmetic and the connection between the model and every compiled instruction remain outside the proofs.

The [independent model](backdrop_cases.py) computes 17 scenes covering all six depths, translucent pixels, repeated filtering, clipping and color matrices. Each mode matched all 3,228 pixels per desktop target. A [separate comparison](compare_backdrop.py) ran the pinned Rune shaders on 32 scenes per Vulkan adapter. Each input image had to survive a round trip through Metal Lang before the test. The limits were three RGB levels, one alpha level and 0.5 root mean square error per frame on a 0 to 255 scale.

| Adapter | Frames within limits | Pixels identical out of 29,912 | Largest RGB difference | Largest alpha difference | Worst frame RMS |
| --- | ---: | ---: | ---: | ---: | ---: |
| NVIDIA GeForce RTX 4060 Laptop | 32/32 | 25,474 | 2 | 1 | 0.447 |
| Intel | 32/32 | 26,318 | 1 | 1 | 0.397 |

The [full report](../../docs/backdrop-gpu.json) records shader hashes, adapter details and per-frame results. The comparison covers individual screen-space captures. Rune’s batched GPU passes, projected offscreen regions and presentation on other devices still need testing.

To reproduce the example and GPU comparison, use the pinned Rune checkout at `.research/rune` and the two Vulkan adapters.

```sh
make cross
python3 -B -m rune.paint.build -o build/paint
python3 -B -m rune.paint.demo --metallang --backdrop > build/backdrop.json
python3 -B -m rune.paint.scene build/backdrop.json > build/backdrop.krs
cmp docs/metallang-backdrop.krs build/backdrop.krs
build/paint < build/backdrop.krs > build/backdrop.rgba
magick docs/metallang-backdrop.png -depth 8 rgba:- | cmp - build/backdrop.rgba
uv run --no-project --with wgpu==0.33.0 python -B -m rune.paint.compare_backdrop build/paint --all-vulkan
```

### RGBA images

![One 16 by 16 image magnified with nearest and bilinear sampling, then mirrored](../../docs/metallang-images.png)

The [fourth example](../../docs/metallang-images.krs) draws one sprite three ways. The first view takes the nearest texel, the second interpolates four neighbors and the last mirrors the sprite along both axes. Each copy shares the same 1,024 bytes of RGBA.

Supply an `images` object alongside the glyph `atlas`. Its `width` and `height` are integers from 1 through 2,048. Its `data` array holds exactly four bytes per pixel in RGBA row order. The [encoder](scene.py) selects `KRS4` or `KRI3`. After the one-byte glyph data it writes two unsigned little-endian 32-bit image dimensions followed by the RGBA bytes. These tags also support filtered layers and the native turn layout. Earlier tags reject kind 7.

The [sampler](image.kn) takes an integer source rectangle in `uv` (left, top, width and height). A nonempty slot must fit completely inside the page. Each individual tap extends, repeats or mirrors within that slot before adding the atlas origin. Use the fourth parameter for the mode. Values 0 and 1 fit the source to the destination. Values 2, 3 and 4 select extend, repeat and mirror with the origin and tile dimensions from `border`. A nonpositive tile extent yields transparent black. Metal Lang checks the final sampling coordinates after clamping or period reduction and rejects nonfinite or out-of-range values before integer conversion.

The third parameter holds the image flags. The default is straight-alpha sRGB with bilinear sampling. Bit values 1, 2 and 4 request premultiplied input, alpha tint and nearest sampling. Values 8 and 32 select Display P3 and BT.2020 primaries, with BT.2020 taking precedence. Value 16 selects linear UNORM bytes. Value 64 inverts the straight color in encoded sRGB. Tint uses only alpha. The opaque hint (128) makes no change in a linear frame. All color mixing here uses premultiplied linear light. For named textures, [prepare the page with the Metal Lang mip reducer](../mips). The default sampler accepts one uncompressed page. [Build with `--pages`](pages.md) to draw from up to ten. Cross-frame residency, compressed textures and frames blended in encoded sRGB remain open.

The [Metal Lang laws](image.laws.kn) check slot admission and four address expressions extracted from the task. They assume integral fields and in-slot tap indices. The [Lean model](../../proofs/Image.lean) checks signed wrapping, slot isolation and byte bounds for every channel. Neither proof covers the floating-point projection or color math. The replay also reads the last texel of a 2,048 by 2,048 page. The desktop input allowance includes the largest glyph page, RGBA page, headers and 65,536 records.

#### GPU comparison

Rune's [scalar reference](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-ref/src/validate.rs#L70) omits images. The [CPU reference for these tests](image_cases.py) calculates samples independently in binary64. Separately, the [GPU comparison](compare_images.py) draws 59 frames of 29 by 21 pixels on each adapter with the original pinned Rune shaders. The harness sets up the textures, instances and uniforms. A frame passes when every RGB channel is within three byte values, alpha within one and the root mean square error over all channels at most 0.5.

| Vulkan adapter | [Original shader](../../docs/image-gpu.json) | [Local shader experiment](../../docs/image-variant.json) |
| --- | ---: | ---: |
| NVIDIA GeForce RTX 4060 Laptop GPU | 41 of 59 | 59 of 59 |
| Intel RPL-S | 57 of 59 | 59 of 59 |

All 17 positive-coordinate controls passed on both adapters. With a runtime divisor of 3, a separate compute probe gave a remainder of 1 for -12 on NVIDIA and 0 on Intel. The Intel discrepancies in the render test occurred at an exact tile boundary in two nearest-sampled scenes. The [experiment](image_variant.py) uses nonnegative dividends and checks exact nearest boundaries before flooring. Lean proves the integer identity for the folded index. The experiment changes shader text in memory and leaves the upstream checkout intact. These results characterize the tested stacks. They do not identify the cause in the compiler or driver, prove equivalence for all inputs or implement a GPU backend for Metal Lang.

Run the offline checks on Linux with QEMU for ARM64. The last two commands require Vulkan and the pinned Rune checkout. The original comparison returns a failure status for any missed tolerance. Redirecting its output preserves the report. Add `--baseline docs/image-gpu.json` to allow exactly the recorded mismatches on the same adapters or improvements that pass.

```sh
make cross
python3 -B rune/paint/test_images.py
python3 -B rune/paint/test_image_layers.py
python3 -B rune/paint/test_image_laws.py
lean -j1 -DwarningAsError=true proofs/Image.lean
python3 -B -m rune.paint.build -o build/paint
python3 -B -m rune.paint.demo --metallang --images > build/images.json
python3 -B -m rune.paint.scene build/images.json > build/images.krs
cmp docs/metallang-images.krs build/images.krs
build/paint < build/images.krs > build/images.rgba
magick docs/metallang-images.png -depth 8 rgba:- | cmp - build/images.rgba
uv run --no-project --with wgpu==0.33.0 python -B -m rune.paint.compare_images build/paint --all-vulkan > build/image-gpu.json
uv run --no-project --with wgpu==0.33.0 python -B -m rune.paint.image_variant build/paint > build/image-variant.json
```

### Transformed layers

![Rotation, shear and perspective applied to the same Metal Lang mark](../../docs/metallang-transforms.png)

The [second scene](../../docs/metallang-transforms.krs) contains 60 records. The same triangles, shadow and gradient pass through three different [maps](transform.kn). To regenerate and compare the published files, use the executable from the first example.

```sh
python3 -B -m rune.paint.demo --metallang --transforms > build/transforms.json
python3 -B -m rune.paint.scene build/transforms.json > build/transforms.krs
cmp docs/metallang-transforms.krs build/transforms.krs
build/paint-scene < build/transforms.krs > build/transforms.rgba
magick docs/metallang-transforms.png -depth 8 rgba:- | cmp - build/transforms.rgba
```

A plain layer with a turn uses Rune's [native layout](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-paint/src/instance.rs#L392-L398). Its border contains zero, the clockwise angle in radians and the two pivot coordinates. The adapter selects `KRS2` for CPU scenes with turns. In `KRS2` and `KRI1`, plain layer clip radii live in the packed clip word. Older `KRS1` streams may repeat them in the border. Mode 3 carries an affine transform and mode 5 carries a homography. Mode 2 is reserved for shaders and rejected.

The [planner](plan.kn) maps the visible frame into each child's coordinates, then combines the [primitive bounds](footprint.kn) as it closes each group. The compositor samples the four nearest texels in linear light. It uses transparent black outside the source and applies additive saturation before interpolation. Singular transforms and samples behind the camera contribute nothing. A simple opaque scissor can draw directly into its parent. CPU layer fades retain the distinction between exact zero and a nonzero width that rounds to binary16 zero. The latter uses the negative zero bit pattern to prevent an incorrect scissor shortcut.

A [group](instances.kn) can nest 16 levels. Groups without transforms or blur replay in strips of at most 65,536 pixels. A transformed or filtered group can sample across strip boundaries, so all its live surfaces must fit together in 1,048,576 pixels of linear RGBA (16 MiB). Closing a layer releases its space for the next sibling. The renderer rejects planned edges outside ±8,388,608 and caps clearing, shading and composition at 134,217,728 pixel visits per frame. Other address-space reservations include 64 MiB for output, 8 MiB for group records, 4 MiB for glyphs, 16 MiB for images and 1 MiB for plans. Resident memory depends on the pages touched.

Cached bounds constrain drawing within one frame. Remaining gaps include persistent caching, larger filtered and transformed groups, batched backdrop filters, multi-page images, external effects, GPU presentation, input provenance, full application rendering and exact behavior at every floating-point boundary. Record checks cover the Metal Lang input contract. A malformed JSON scene may fail at a different step than upstream.

### Gaussian layer blur

![The same Metal Lang mark with no blur, 2 pixel sigma and 9 pixel sigma](../../docs/metallang-blur.png)

A positive third parameter on a layer opener selects its standard deviation in device pixels. The [encoder](scene.py) selects `KRS3` for CPU clips or `KRI2` for device clips. Both use the native turn layout and preserve the 128-byte record size. Older tags continue to reject filtered layers. The filter clamps positive values to 0.001 through 64. Zero bypasses filtering.

The [planner](plan.kn) retains up to three standard deviations of extra input on each side, rounded up to the next pixel. The [filter](blur.kn) works in premultiplied linear RGBA. It saturates additive source texels before mixing, samples transparent black outside the layer and applies the layer clip and opacity when it composites the filtered result. Narrow filters use a horizontal pass and a vertical pass. Wider filters first average the exact area under each reduced pixel. They compensate the Gaussian for the variance of the reduction and reconstruction, then interpolate back to the source size.

The filter reuses the existing layer pool. A layer needs room for its source and one temporary image alongside its live ancestors. Direct passes use a full-size temporary image. Wide blurs need only the reduced dimensions. At sigma 24, a 252 by 4,096 source and 32 by 512 temporary image fill the pool exactly. That fits 1,032,192 source pixels where the previous limit was 524,288. Each Gaussian pass charges one sample for the center and four for each symmetric pair of linear samples. Reduction charges the number of source texels touched and reconstruction charges four per output pixel. The [Lean model](../../proofs/Blur.lean) checks integer address bounds, separation of the two spans, tap capacity and work accounting. It assumes the modeled loop bounds and pass schedule. Floating-point rounding, generated instructions and visual agreement need separate checks.

| Check | Evidence and scope |
| --- | --- |
| Full scenes | The [independent calculation](blur_cases.py) uses binary64 interval integrals and unpaired Gaussian sums. Each native renderer matched 5,231 RGBA8 pixels across 15 scenes in both clip formats. The [last case](kits.py) wraps the fractional blur in a cached parent that fills the remaining space exactly. The same input with one extra parent pixel must fail without producing output. The cases cover nested layers, offscreen input, clipping, additive color and wide filters. |
| Shader | Rune's [scalar reference](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-ref/src/validate.rs#L37-L41) rejects layer blur. The [comparison](compare_blur.py) runs Rune's pinned [WGSL](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-paint/shaders/layer_blur.wgsl) on a GPU with Python preparing the [uniforms](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-render/src/layer_blur.rs#L578-L644). It compares the isolated filter before clipping or final sRGB encoding. |
| Cross-platform demo | All six builds emitted identical RGBA8 bytes for the [original three marks](../../docs/blur.krs). This checks consistency across platforms. The upstream shader comparison uses separate inputs. |

The [recorded run](../../docs/blur.json) used an RTX 4060 Laptop GPU through Vulkan. Across 24 inputs and 37,772 pixels the maximum absolute component error was 0.001214, rounded up. Each case had to stay within both 1/255 and 1/128 of its brightest component. Rune's shader wrote half-precision intermediate textures. Metal Lang used binary32 throughout. This measurement covers one adapter and driver.

[Three Metal Lang laws](blur.laws.kn) require the filter to accept exactly the dimensions that fit and to place scratch immediately after the source. The [test](test_blur_laws.py) extracts the allocation guard and both addresses from the task and checks them as pure integer expressions under the caller's dimension bounds. It rejects a missing reservation, an unnecessary full-size reservation, an incorrect height check and a one-byte overlap. The laws cover those expressions. They assume the task reaches them with the modeled values.

The [kernel sweep](test_gaussian.py) covers 9,243 positive widths, including neighbors of all 192 radius transitions. Native x86-64 Linux and emulated ARM64 Linux produced the same 292,292 taps. In this run their bytes matched a Python reference using a double-precision exponential rounded to binary32. A different exponential implementation can round differently.

Run the following offline checks from the repository root.

```sh
make cross
python3 -B rune/paint/test_blur_laws.py
python3 -B rune/paint/test_gaussian.py
python3 -B rune/paint/test_layer_blur.py
python3 -B rune/paint/test_blur_probe.py
lean -j1 -DwarningAsError=true proofs/Blur.lean
python3 -B -m rune.paint.demo --metallang --blur > build/blur.json
python3 -B -m rune.paint.scene build/blur.json > build/blur.krs
cmp build/blur.krs docs/metallang-blur.krs
```

To repeat the GPU comparison, place the pinned Rune source at `.research/rune`. The probe takes little-endian width, height and additive flag as three unsigned 32-bit words, then sigma and premultiplied RGBA pixels as binary32. It emits only the filtered binary32 pixels.

```sh
python3 -B -m rune.paint.build --blur-probe -o build/blur-probe
uv run --no-project --with wgpu==0.33.0 python -B -m rune.paint.compare_blur build/blur-probe > build/blur-results.json
```

### Compare with Rune

```sh
python3 -B rune/paint/test_scenes.py
lean -j1 -DwarningAsError=true proofs/Scene.lean
uv run --with blake3==1.0.8 python -B -m rune.paint.capture_scenes .research/rune > build/frames.json
cmp rune/paint/frames.json build/frames.json
uv run --with blake3==1.0.8 python -B -m rune.paint.compare_scenes .research/rune
uv run --with blake3==1.0.8 python -B -m rune.paint.compare_scenes .research/rune --layers
```

The [offline suite](test_scenes.py) matched 149 scenes on x86-64 Linux and emulated ARM64 Linux, including a depth-16 group and a 257 by 516 canvas spanning three strips. It also replays 138 matching layouts through the device clip path, exercises both offset scales, reads the last texel of a 2,048 by 2,048 atlas and rejects 59 malformed or over-budget streams without emitting a partial frame. A separate boundary check accepts exactly 134,217,728 pixel visits and rejects one more when the clear color changes.

The [capture](capture_scenes.py) checks every frame against the BLAKE3 digest printed by the pinned Rune executable. For 81 scenes it also reconstructs the bytes from Rune's pixel reports. The inspector disagrees with the full renderer on a tiny dash period and cannot resolve all effects or isolated layers. For those scenes and larger frames, capture uses Metal Lang bytes only after matching the independent full-frame digest. The [fixture](frames.json) stores the exact stream hash and either RGBA bytes or a SHA-256 digest of the large frame.

The [separate generated comparison](compare_scenes.py) uses Rune's own `--seed` and `--save`. Both targets matched seeds 0 through 255, a total of 1,048,576 pixels per target. The generator exercises kinds 0 through 4. With `--layers`, the harness wraps those same inputs in one to three layers and invokes Rune again. Both targets matched all 256 new full-frame digests across 171 rotations, 171 affine transforms and 169 perspective transforms. These checks measure agreement on fixed inputs, without timing or scoring the languages.

[Lean](../../proofs/Scene.lean) checks packet and atlas address ranges, work buffers, strip progress, signed layer origins, isolation between live allocations, four guarded bilinear reads and arithmetic bounds for clipping and borders. The models assume validated dimensions and exact arithmetic for the normalized products. They leave the correspondence to binary32 instructions, the full compositor and system calls open. The [distance](distance.kn), [shadow](shadow.kn), [power](power.kn) and [trigonometric](trig.kn) routines adapt the relevant numerical paths from Rust libm 0.2.16. Each file retains its source notice.

## Render a frame

Compile a polygon to an executable on x86-64 Linux. The [arrow](arrow.kn) is a 9 by 8 canvas. The program writes 288 bytes of row-major RGBA8 with no header. It needs no Python or Rust at run time.

```sh
make cross
python3 -B -m rune.paint.build --outline rune/paint/arrow.kn -o build/arrow
build/arrow > build/arrow.rgba
python3 -B -m rune.paint.build -o build/triangles
```

Add `--target aarch64` to build either program for Linux ARM64. The [builder](build.py) sizes the compiled icon's frame buffer to the canvas. Give it one polygon icon named `outline`. Metal Lang extrudes the polygon, reads the top faces from immutable mesh columns and [smooths only the perimeter](outline.kn). The output is a white silhouette. Stroke, fill color, curves and multiple contours are outside this mode.

Omit `--outline` to build the same stream renderer used above. To send an untagged triangle frame, use the following format. Send one frame to `build/triangles` on standard input and close the stream. Begin with three little-endian unsigned 32-bit integers giving width, height and instance count. Each [Rune instance](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-paint/src/instance.rs#L283-L301) occupies 128 bytes. The [reader](instances.kn) accepts only kind 6 triangles in this untagged format, in draw order. It starts from transparent black.

| Byte offset | Four little-endian words per field |
| --- | --- |
| 0 | Rectangle x, y, width, height |
| 16 | Vertex A and B coordinates |
| 32 | Premultiplied linear red, green, blue, alpha |
| 48 | Premultiplied border color, unused for triangles |
| 64 | Edge mask, kind 6, nonnegative sigma, unused exponent |
| 80 | Vertex C coordinates and two unused words |
| 96 | Rectangular clip left, top, right, bottom |
| 112 | Four zero words. Fades and rounded clips are unsupported |

All fields before offset 112 use finite binary32 values of magnitude at most 1,000,000. Set bits 1, 2 and 4 of the mask to smooth AB, BC and CA respectively. The [rasterizer](raster.kn) samples pixel centers, applies the clip, blends in linear space and stores sRGB color with linear alpha after each triangle.

Each canvas side must be 1 through 4,096 pixels. The stream renderer reserves 64 MiB for pixels and accepts up to 65,536 instances with a combined budget of 67,108,864 canvas pixels times instances. Invalid records, truncated input or extra bytes return 64 before writing a frame. I/O failures follow [task error rules](../../docs/tasks.md).

### Check the pixels

```sh
python3 -B rune/paint/test_coverage.py
lean -j1 -DwarningAsError=true proofs/Coverage.lean
```

On x86-64 Linux and QEMU ARM64 Linux the [71 reference scenes](coverage.json) matched all 20,448 output bytes per target. Cases include every edge mask, fractional clipping, coincident vertices, short edges, overlapping colors and reversed draw order. Another 4,248 comparisons check binary32 coverage before byte rounding. The channel checks cover all 256 sRGB input bytes and three neighboring float values at each of 255 sRGB and 255 alpha transitions. The [table generator](srgb.py) uses the pinned renderer’s binary32 power calculation.

All seven [single-polygon icons](../../forms/icons) matched [reference hashes](outlines.json) at 24 by 24 pixels. The comparison uses the Python solid builder to supply Rune with triangles. Edges belonging to only one top face are exterior. The Metal Lang executable derives the same mask from neighboring vertex indices. This checks the same triangulated silhouettes in two renderers. It does not establish SVG styling equivalence.

[Lean](../../proofs/Coverage.lean) checks exact hard-edge ownership, determinant bounds, normalized opacity products, source-over bounds and the half-byte correction assuming nearest rounding. It also checks that the midpoint search finds the cut in a monotone range, every channel of an in-bounds pixel lies inside the frame, and the maximum work calculation fits a signed word. The proofs leave floating-point evaluation, the sRGB tables, emitted instructions and the frame loop to testing. The mixed-scene suite above separately exercises layers.

Rebuild the fixtures from the pinned checkout with the following commands. The capture checks the bytes from individual pixel reports against the BLAKE3 digest of each complete Rune frame. It also sends decoded colors and values around each channel transition through Rune’s clear pass. The offline tests need only the committed fixtures.

```sh
uv run --with blake3==1.0.8 python -B -m rune.paint.capture_coverage .research/rune --verify-frames > build/coverage.json
cmp rune/paint/coverage.json build/coverage.json
uv run --with blake3==1.0.8 python -B -m rune.paint.capture_outlines .research/rune > build/outlines.json
cmp rune/paint/outlines.json build/outlines.json
```

For a separate comparison, [generate 120 scenes](compare_frames.py) with a fixed seed. Each has one to twenty triangles. The test varies canvas dimensions, bounds, clipping, colors, opacity and edge masks. It compares each native frame with the digest printed directly by the upstream renderer. Both Linux targets matched all 120 frames, covering 233,592 pixels each.

```sh
uv run --with blake3==1.0.8 python -B -m rune.paint.compare_frames .research/rune
```

## Draw the panel

From the Metal Lang root on Linux, build the two files as one compilation unit.

```sh
make solver cross
cat rune/paint/triangle.kn rune/paint/panel.kn > build/panel-mask.kn
./metallang-cross build build/panel-mask.kn --spec rune/paint/panel.spec.kn -o build/panel-mask
build/panel-mask 4 4
build/panel-mask 5 4
```

The first call prints 1. The second prints 0 because the point lies in the cutout. The [specification](panel.spec.kn) describes the panel as the union of two rectangles. The program sums contributions from the four top triangles. The proof therefore rejects gaps and double coverage, including on shared edges. It covers every signed input, with -1 for an out-of-range request.

## Which triangle owns a pixel?

The port follows Rune's [scalar triangle shader](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-ref/src/shader/sdf.rs#L145-L187) with all three antialiasing bits clear. Each edge has a canonical direction from the lexicographically smaller endpoint. The positive side includes points exactly on the line. When adjacent triangles share a diagonal, only one includes the centers on it. The [external laws](triangle.laws.kn) check the oriented edge calculation, output range, invalid inputs and the two halves of a square.

Use integer vertices from 0 through 2,048 and pixel indices from 0 through 2,047. Metal Lang doubles pixel centers to keep half units exact. Each doubled determinant has magnitude at most 2 × 2,048 × 4,095, below 2²⁴. Rune's single-precision edge arithmetic can represent these integral and half-integral values exactly. The calculation excludes transforms, antialiasing, clipping and blending. The caller sets the raster bounds. The reference scenes use opaque white across the whole viewport.

A collinear triangle can cover pixels in Rune. Its opposite vertex has side zero, so each edge selects its strictly negative side. The [degenerate case](triangles.json) preserves that behavior. Metal Lang rejects zero-area profiles when constructing a solid.

## Reproduce the comparison

```sh
python3 -B rune/paint/test_triangle.py
make desktop-test
```

The [fixture](triangles.json) contains the per-triangle masks and final visible owner of every pixel in five 9 by 8 scenes. A dot means clear. The isolated masks catch double coverage even when the later triangle hides it. The test replays 864 samples and 68 boundary cases per Linux CPU, including all six vertex orders of a large triangle. ARM64 Linux runs under QEMU. The [desktop tests](../../tests/desktop_abi.py) exercise the linked Windows and macOS bridges under Unicorn. They cover the same panel pixels, three boundary requests and three damaged modules per target.

To refresh the fixture, use an unmodified [Rune checkout](../upstream.json) at `6310d14246e7dc3955f74990ef5604388c18e086` with Rust 1.99.1. The capture command builds the CPU renderer with its locked dependencies and reads its per-pixel attribution through `--blame`.

```sh
python3 -B rune/paint/capture.py .research/rune > build/triangles.json
cmp rune/paint/triangles.json build/triangles.json
```

At this revision, `cargo +1.99.1 test --locked -p rune-ref --lib` passed 14 of 15 tests on Linux x86-64, including all seven shader tests. The [blurred-layer attribution test](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-ref/src/blame_tests.rs#L291-L298) also failed in isolation. `Scene::blame_pixel` marked (10, 10) as affected by a distant blurred layer. The triangle scenes contain no layers. The hard-edge fixtures use `Frame::blame` after rendering.
