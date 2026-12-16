# Lights on Windows

Metal Lang handles the switch state, hit testing, accessibility state and spring.
The [Win32 host](host.c) draws the caption and [switch](raster.h), passes input
to the checked scene and exposes a native checkbox named Lights. Windows scales
the 320 by 200 point scene at higher display settings.

## Build on x86-64 Linux

Run these commands at the repository root with Python 3.11+, GNU Make,
binutils, uv, Clang, llvm-dlltool and lld-link. The [Win32 declarations](win32.h)
supply the imports. The build needs neither a Windows SDK nor a C runtime.

```sh
make solver cross
python3 -B -m rune.hello.windows.build --target x86_64 -o build/lights-x64.exe
python3 -B -m rune.hello.windows.build --target aarch64 -o build/lights-arm64.exe
```

## Run on Windows

Copy the matching executable to the target. Open it to see **Lights off**.
Click the switch or press Space or Enter. The caption changes immediately
and the knob moves to the right. Turn off Windows animation effects to make
the knob jump to its destination.

To exercise the embedded scene and rasterizer without creating a window,
run this in PowerShell. Use the ARM64 filename on Arm.

```powershell
$run = Start-Process .\lights-x64.exe -ArgumentList '/test' -Wait -PassThru
$run.ExitCode
```

A zero exit code means the [scene replay](../selftest.h) and pixel checks passed.
Unknown arguments produce exit code 64. A failed scene query closes the running
window with code 65.

## Check the port

With Python Unicorn installed on the build host, run the following command.

```sh
python3 -B -m rune.hello.windows.test
```

The test builds both applications twice, compares the bytes and checks the PE
machine and GUI subsystem. It emulates each entry point with only the command
line and process exit calls available. It also checks for rejection of an extra
argument and a one-bit change in the embedded module.

The proof covers [the Metal Lang scene](../spec.kn). The bridge, Win32 calls, message
handling and rasterizer remain trusted code. Native window testing is separate.
On Windows, check that dragging out before release cancels a click, dragging back
in re-arms it, holding Space never repeats and Narrator reports the changed
checkbox state. At 100% scale the neighboring client pixels (145, 106) and
(146, 106) should respectively miss and toggle the switch.
