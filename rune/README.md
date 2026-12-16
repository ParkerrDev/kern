# Rune in Metal

This is a partial rewrite of [Rune](https://github.com/anomalyco/rune/tree/6310d14246e7dc3955f74990ef5604388c18e086).
The first working application is the [Lights example](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/examples/hello/src/main.rs).
Metal handles layout, hit testing, activation, accessibility state and spring motion. The [GTK 4](hello/host.c), [AppKit](hello/macos) and [Win32](hello/windows) hosts schedule frames, handle input, draw the scene and expose the switch to the OS.

[Todo](todo) adds a scrolling list, row identity through edits, keyboard navigation and two animation modes. Run `make solver todo` and `./build/rune-todo` on x86-64 Linux, or [download a kit](https://parkerrdev.github.io/metal-lang/?program=todo#ports). The [six native builds](../docs/todo-replay.json) each replayed 44 scenarios from the upstream application.

The [switch proof](../docs/program-replay.md) covers both CPU families and the six downloadable kits. After the last activation, the modeled position and velocity reach exact rest within 37 idle updates. A full throw takes all 37.

## Run Lights

On x86-64 Linux with GNU Make, binutils, Clang, Python 3.11+, uv, pkg-config and GTK 4 development files, run these commands from the repository root.

```sh
make solver hello
./build/rune-hello
```

Click the switch or press Space or Return. It travels 16 points in a 320 by 200 point scene. With animations disabled the switch jumps to its resting position. The host uses the system font fallback when Inter is unavailable. Run `./build/rune-hello --test` to check the embedded scene without opening a window.

The [view](hello/view.kn) consumes a snapshot of the state and an event. All output fields for that event must read the same snapshot. This lets callers check each component against one [external specification](hello/spec.kn). Position and velocity use 10,000 units per point and per point per second. One tick advances the spring by 1/60 second. The [replay](hello/test_hello.py) compares the motion with the analytic curve over 66 ticks, checks hits at the rounded edge and rejects implementations with incorrect geometry, activation or motion.

The [desktop builder](../native/desktop) also exports the scene as a console program for both CPUs on Linux, macOS and Windows. After `python3 -B -m bench.desktop`, try a pointer click at (160, 116) starting from rest.

```sh
build/desktop/x86_64-linux/lights 0 0 0 1 0 160 116
```

The result is `1`. The seven inputs are on, position, speed, event, field, x and y. Events 0 through 4 mean tick, click, Space, Return and accessibility activation. Fields 0 through 8 return the next on state, next position, next velocity, track left, track top, knob offset, hit, current checked state and current target. An invalid state, event or field returns the minimum i64 value.

## Build the application for another desktop

[Download Lights](https://parkerrdev.github.io/metal-lang/#ports) provides an unsigned kit for each system. The [published hashes](../docs/downloads/lights/SHA256SUMS) cover the entire ZIP, including the license and instructions. The executable sizes on the site count only the linked binaries.

To prepare kits yourself on x86-64 Linux with Clang, lld-link and llvm-dlltool, run the following from the repository root.

```sh
make solver cross
python3 -B -m rune.hello.kits
```

Copy the matching directory from `build/lights` to the target computer. Choose `x86_64` or `aarch64` followed by `-linux`, `-macos` or `-windows`. Use `-o PATH` to make another set of kits in a new directory.

| Host | Run in the copied directory | Open after the test |
| --- | --- | --- |
| Linux with Clang, pkg-config and GTK 4 development files | `python3 -B replay.py` | `./lights` |
| [macOS](hello/macos) with Xcode command line tools | `python3 -B replay.py` | `open Lights.app` |
| [Windows](hello/windows) with Python 3 | `python -B replay.py` | `.\Lights.exe` |

The [builder](hello/kits.py) checks that all three systems get identical Metal module bytes per CPU. Linux and macOS link against their own SDKs. Windows receives a complete executable. The [replay](hello/replay.py) checks the machine and embedded module digest, then runs the application's [scene self-test](hello/selftest.h). The digest detects a mismatch with the supplied kit. It cannot authenticate a download.

All six host applications [passed the native replay](https://github.com/ParkerrDev/metal-lang/actions/runs/49228235579). The [receipts](../docs/lights-replay.json) record the exact revision, CPU, module hash and executable size. The [native workflow](../.github/workflows/lights.yml) runs without a display. It exercises the linked scene, including neighboring edge positions, keyboard and accessibility activation, 66 ticks, reduced motion and invalid state. Testing window input, graphics and assistive technology requires a separate interactive run on each system. The proof covers the Metal function. The platform adapters and [shared transition code](hello/scene.h) are trusted.

To reproduce the published ZIPs, run `python3 -B tools/lights_downloads.py build/lights --check` with the kits from the recorded workflow. The build used Ubuntu 24.04 and LLVM 18. Other toolchains may produce different object files and executables.

## Library coverage

Each row is a piece of an upstream library. The tests exercise external laws and compare results with separately computed answers or fixtures.

| Source in Metal | What it computes |
| --- | --- |
| [Layout](layout/layout.kn) | Centering and placement of a measured pair |
| [Flex](flex) | Two children with grow and shrink weights, limits and aspect transfer |
| [Motion](motion/spring.kn) | One step of a critically damped spring with bounded rounding |
| [Easing](easing) | CSS cubic-bezier and steps timing and tween layers, replayed against 3,000 curves, 1,500 steps and 240 animated scenes |
| [Focus](focus) | Tab and Shift+Tab order, roving groups, wrapping and host exits |
| [Routing](routing) | Press cancellation, pointer capture and gesture queues |
| [Click runs](clicks) | Double and triple click counts and the drag that ends a run, replayed against 4,458 presses through the upstream runtime |
| [Controls](controls) | Switch, toggle, checkbox and button activation |
| [Accessibility](a11y) | Properties of resolved controls |
| [Scale](scale) | Translation policies and two-edge pixel snapping in fixed point |
| [Color](color) | Hex parsing, linear-light interpolation and [text contrast across backgrounds](color#text-contrast) |
| [Paint](paint) | [Replay the Metal mark](paint#replay-the-metallang-mark). The CPU renderer draws clip masks, text from an atlas, gradients, strokes, shadows, [RGBA images](paint#rgba-images), [backdrop filters](paint#backdrop-filters), [Gaussian blur](paint#gaussian-layer-blur) and [transformed layers](paint#transformed-layers). All six [native desktop runs](../docs/paint-replay.json) matched 149 Rune frames plus 15 blur scenes, 28 image scenes and 17 backdrop scenes with independently calculated pixels. Separate x86-64 Linux and emulated ARM64 Linux tests covered 256 generated frames and 256 transformed versions. |
| [Damage](damage) | Scroll copy regions and dirty coverage |
| [Image](image) | Whole-pixel placement at rest |
| [Image reduction](mips) | Generate linear-light mip levels, select one for each draw and pack the selected levels into [multiple pages](paint/pages.md). The [six native runs](../docs/mip-replay.json) matched 88 levels and 198 selections each. |
| [Animated images](animated) | Read GIF, WebP and APNG timelines, select frames and decode GIF pixels for Paint |
| [Playback cache](playback) | Decode a sequence once and reuse full mip chains in Paint. The 62 reference animations cover 176 frames and 801 mip levels. |
| [Playback controls](transport) | Pause, seek, step and change speed independently in views that share a cache. Queue edits before the first frame arrives. |
| [Animated PNG](apng) | Decode ordinary and Adam7 grayscale, palette, RGB and alpha frames with Rune or PNG layout and disposal rules |
| [Lossless WebP](webp) | Decode still VP8L images and compose animated frame rectangles on a transparent canvas |
| [Texture atlas](atlas) | Slot retention and shelf resizing during allocation, trim and reset |
| [Scroll](scroll) | Reveal and center in a clipped vertical viewport |
| [Intersection reports](intersect) | Visible rects, ratios and threshold buckets against a margined root and clip, replayed against 3,387 upstream reports |
| [Font measurement](font) | Static TrueType face selection, Latin shaping, kerning and UTF-8 clusters for [greedy wrapping](greedy) |
| [Text](text) | Caret offsets across one change to displayed text |
| [Justification](justify) | Space and tracking adjustments, residual width and line fitness |
| [Input composition](ime) | Preedit events, UTF-8 cursor boundaries and clause targets |
| [Clipboard](clipboard) | Plain-text copy and cut plans, sanitization and multi-caret paste routing |
| [Editing](edit) | Multi-caret UTF-8 copy, cut, paste, typing, undo and redo, paired edit planning and selection snapping |
| [Text field](field) | Key dispatch, caret and word motion, Backspace clusters and single-caret edits, replayed against 93,600 upstream keys |
| [Anchored overlays](anchor) | Popover and menu placement with side and alignment flips, and fit bounds, replayed against 4,200 upstream placements |
| [Tooltips](help) | The help tooltip wait, skip delay, dismissal and held-open states, replayed against 19,622 frames of the upstream runtime |
| [Stick to bottom](stick) | Bottom following, scroll anchoring and the tail gap, replayed against 2,200 commits through the upstream runtime |

Run `make rune-test` with Z3, `qemu-aarch64-static`, Lean 4, Clang, pkg-config and GTK 4 development files installed. The [shared harness](harness.py) builds libraries with strict public laws for x86-64 and ARM64 Linux. Both application scenes use exact specifications. The tests also link and call the same bridge used by GTK. They run without a window or a Rust checkout.

## What remains

The [inventory](upstream.json) records 81 workspace members with 7,512 Rust files at the pinned revision. It includes dependency edges, Git trees and the upstream [MIT license](LICENSE). Run `python3 -B rune/inventory.py --check` offline, or add `--source /path/to/rune` to compare with the pinned Git objects. The file counts measure upstream scope. Counting functions, files or passing tests would overstate compatibility.

The port still needs a general component tree and event lifecycle, complete layout, full text shaping and input methods, rich editing and persistent history, fonts and image decoding, GPU presentation, OS accessibility adapters, platform services, the rest of the examples and broader native window support. Each subsystem needs tests against upstream behavior including invalid input, focus order, scale and reduced motion. Upstream workspace members remain open until the port supports their full API and passes independent parity checks.
