# Lights for macOS

The [AppKit host](host.m) draws the same 320 by 200 point scene as the Linux
window. Metal Lang owns the switch, rounded hit test, accessibility state and spring.
AppKit supplies the event loop, font, drawing and accessibility APIs. It reads
the system Reduce Motion setting on each transition.

## Build on Linux and link on a Mac

On x86-64 Linux with Python 3.11+, GNU Make, binutils, Clang and uv, run
these commands from the repository root.

```sh
make solver cross
python3 -B -m rune.hello.macos.build --prepare
```

Copy the entire `build/rune-hello-macos/aarch64` directory to an Apple
silicon Mac or the `x86_64` directory to an Intel Mac. On that Mac with the
Xcode command line tools and Python 3, run the following from the copied
directory. Use a fresh directory for each build. The linker preserves any
existing app.

```sh
python3 -B link.py
./Lights.app/Contents/MacOS/Lights --test
open Lights.app
```

The native linker signs the bundle locally with an ad hoc identity and
verifies the signature. The deployment target is macOS 11. The test exits
with status zero on success and creates no window. It exercises the checked
module, the [shared scene transitions](../selftest.h) and the host's handling
of fractional pointer coordinates.

## Optional Linux cross-build

With a local Mac SDK, Clang and `ld64.lld`, build either CPU directly.
The Linux link adds an ad hoc signature to the Mach-O executable only.
Neither build has a publisher identity or notarization.

```sh
export SDKROOT=/path/to/MacOSX.sdk
python3 -B -m rune.hello.macos.build --target x86_64 -o build/Intel.app
python3 -B -m rune.hello.macos.build --target aarch64 -o build/Arm.app
python3 -B -m rune.hello.macos.test_app
```

The last command requires the Python Unicorn package. It checks both
bundles, calls each linked bridge under CPU emulation, changes a checksum
and checks that the linker rejects mismatched code. These checks leave
the window and OS services untested.

## Check the window on a Mac

- Click the switch. The caption and track change immediately. The knob
  travels 16 points and reverses if clicked mid-flight.
- Hold the switch, drag outside it and release. The original state stays
  put. Returning inside before release activates it.
- Press Space and Return. Holding a key should produce one change.
- Enable Reduce Motion. Each new state should appear at rest.
- With VoiceOver, find the Lights switch, check its value and activate it.
- Use Command-W to close the window and quit.
