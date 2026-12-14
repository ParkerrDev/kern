# Replay the playback cache

This experimental archive contains unsigned x86-64 and Arm64 programs for Linux, macOS and Windows. Each program reads one animation from standard input with its requested times and writes a reusable frame cache. The programs need no external codec library.

From the extracted folder, run `python3 -B replay.py` with Python 3.10 or later. On Windows use `python`. If a Unix extractor removed the executable bits, run `chmod +x */playback` first. The replay chooses the current operating system and CPU. It checks 186 responses from 62 animations and 46 rejections. A successful replay prints a JSON summary.

## Try the decoder

On x86-64 Linux, run this example. For another platform substitute its folder and executable name. Windows programs end in `.exe`.

```sh
python3 -B -m rune.playback simple.webp --decoder x86_64-linux/playback --plays 1 --at 0.2 0 0.21 2 -o example.kab
```

The four times select frames 2, 0, 2 and 2. The file stores two frames, each with a full-size image and a smaller copy. Without `--at` the program keeps every frame. It accepts GIF, animated PNG and lossless WebP files up to 16 MiB and 2,048 pixels per side. All retained mip levels must fit in 48 MiB.

Read the cache from Python with the included modules.

```python
from pathlib import Path
from rune.playback.protocol import unpack

cache = unpack(Path("example.kab").read_bytes())
frame, deadline = cache.samples[0]
level = cache.texture(frame).levels[0]
print(frame, deadline, level.width, level.height, len(level.pixels))
```

Pixels are premultiplied in linear light and stored as sRGB RGBA8. A missing deadline means the image can stay on screen. The cache covers a bounded set of frames. It has no streaming worker or playback controls.

The source task is `playback.kn`. The reference hashes cover frame times, samples, indices and all mip bytes. They come from Rune revision `6310d14246e7dc3955f74990ef5604388c18e086` and its pinned decoders. This archive has no native certification across all six desktops.
