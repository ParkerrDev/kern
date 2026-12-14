# Control an animation in Kern

Extract this unsigned experimental kit and open a terminal in its folder. Python 3.10 or later selects your CPU and operating system. Use `python` on Windows. If your Unix extractor removed executable permissions, run `chmod +x */control */playback`.

Start the two-pixel sample.

```sh
python3 -B -m rune.transport simple.webp
```

Paste these lines one at a time. Each one produces a reply before the next command. End input to exit.

```json
[0, "paint", 0]
[10000000, "paint", 0.15]
[20000000, "pause"]
[80000000, "paint", 5]
[90000000, "play"]
[90000000, "paint", 5]
```

The last paint holds frame 1 at 0.16 seconds of media time. Its next deadline is 5.04 seconds on the paint clock. The first argument is wall time in nanoseconds. Each `paint` takes a separate timestamp in seconds. An idle frame has a null deadline.

Use `inspect`, `play` and `pause` without a third argument. Use `seek` with seconds, `frame` with an index starting at zero, `step` with a signed frame count and `rate` with a speed multiplier. Use `loop` or `freeze` with true or false. Freeze stops the atlas clock. Play and pause affect the individual view.

## Verify the kit

```sh
python3 -B replay.py
python3 -B -m rune.transport.replay
```

The first command checks 186 cache replies and 46 rejections. The second compares 7,629 control snapshots across 83 sequences twice, changing the transaction boundaries. Add `--qemu` on x86-64 Linux with `qemu-aarch64-static` to test the Arm64 Linux executables.

The archive includes the compiled tasks, their Kern sources, the sample file and the Python reader. The input and response digests use Rune revision `6310d14246e7dc3955f74990ef5604388c18e086`. The controller uses a fully resident cache of up to 48 MiB. Native execution on all six operating system and CPU combinations remains unconfirmed.
