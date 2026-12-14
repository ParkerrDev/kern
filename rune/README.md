# Rune in Kern

This is a partial rewrite of [Rune](https://github.com/anomalyco/rune/tree/6310d14246e7dc3955f74990ef5604388c18e086).
The first working application is the [Lights example](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/examples/hello/src/main.rs).
Kern handles layout, hit testing, activation, accessibility state and spring motion. A small [GTK 4 host](hello/host.c) schedules frames, takes input, draws the scene and exposes the switch to the OS.

## Run Lights

On x86-64 Linux with GNU Make, binutils, Clang, Python 3.11+, uv, pkg-config and GTK 4 development files, run these commands from the repository root.

```sh
make solver hello
./build/rune-hello
```

Click the switch or press Space or Return. It travels 16 points in a 320 by 200 point scene. With animations disabled the switch jumps to its resting position. The host uses the system font fallback when Inter is unavailable. The Linux window is the only graphical host so far.

The [view](hello/view.kn) consumes a snapshot of the state and an event. All output fields for that event must read the same snapshot. This lets callers check each component against one [external specification](hello/spec.kn). Position and velocity use 10,000 units per point and per point per second. One tick advances the spring by 1/60 second. The [replay](hello/test_hello.py) compares the motion with the analytic curve over 66 ticks, checks hits at the rounded edge and rejects implementations with incorrect geometry, activation or motion.

The [desktop builder](../native/desktop) also exports the scene as a console program for both CPUs on Linux, macOS and Windows. After `python3 -B -m bench.desktop`, try a pointer click at (160, 116) starting from rest.

```sh
build/desktop/x86_64-linux/lights 0 0 0 1 0 160 116
```

The result is `1`. The seven inputs are on, position, speed, event, field, x and y. Events 0 through 4 mean tick, click, Space, Return and accessibility activation. Fields 0 through 8 return the next on state, next position, next velocity, track left, track top, knob offset, hit, current checked state and current target. An invalid state, event or field returns the minimum i64 value.

## Library coverage

Each row is a piece of an upstream library. The tests exercise external laws and compare results with separately computed answers or fixtures.

| Source in Kern | What it computes |
| --- | --- |
| [Layout](layout/layout.kn) | Centering and placement of a measured pair |
| [Flex](flex) | Two children with grow and shrink weights, limits and aspect transfer |
| [Motion](motion/spring.kn) | One step of a critically damped spring with bounded rounding |
| [Controls](controls) | Switch, toggle, checkbox and button activation |
| [Accessibility](a11y) | Properties of resolved controls |
| [Paint](paint/paint.kn) | Rounded containment and premultiplied source-over |
| [Damage](damage) | Scroll copy regions and dirty coverage |
| [Image](image) | Whole-pixel placement at rest |
| [Scroll](scroll) | Reveal and center in a clipped vertical viewport |
| [Text](text) | Caret offsets across one change to displayed text |
| [Editing](edit) | Two-caret edits and selection snapping |

Run `make rune-test` with Z3 and `qemu-aarch64-static` installed. The [shared harness](harness.py) builds libraries with strict public laws for x86-64 and ARM64 Linux. The integrated scene uses an exact spec. Its tests also link and call the same bridge used by GTK. They run without a window or a Rust checkout.

## What remains

The [inventory](upstream.json) records 81 workspace members with 7,512 Rust files at the pinned revision. It includes dependency edges, Git trees and the upstream [MIT license](LICENSE). Run `python3 -B rune/inventory.py --check` offline, or add `--source /path/to/rune` to compare with the pinned Git objects. The file counts measure upstream scope. Counting functions, files or passing tests would overstate compatibility.

The port still needs a general component tree and event lifecycle, complete layout, text shaping and input methods, multi-range editing, fonts and image decoding, GPU presentation, OS accessibility adapters, platform services, the rest of the examples and native windows outside Linux. Each subsystem needs tests against upstream behavior including invalid input, focus order, scale and reduced motion. Native desktop replay currently tests console behavior only. Upstream workspace members remain open until the port supports their full API and passes independent parity checks.
