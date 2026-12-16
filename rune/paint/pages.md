# Draw from several image pages

Two images can share the same coordinates and have entirely different pixels. A page number lets Paint keep both available, even when a layer draws them in alternating order. The same program accepts existing single-page scenes. Build with `--pages` to opt into the larger pixel buffer.

## Run the download

Verify the [ZIP](../../docs/downloads/paint-pages.zip) against its [SHA-256 digest](../../docs/downloads/paint-pages.sha256) and extract it with Unix executable permissions preserved. Run `python3 -B page_replay.py` at the archive root, or `python -B page_replay.py` on Windows. Use native Python 3.10 or newer. The replay needs no compiler or display.

The [six native runs](https://github.com/ParkerrDev/metal-lang/actions/runs/49257954828) tested 16 programs. Each OS and CPU pair ran `paint` and `paint-small`. Both Linux targets also ran `paint-direct` and `paint-small-direct`. [Each receipt](../../docs/page-replay.json) records 11 scenes in both clip formats and three boundary inputs per executable. Each full program rejected 26 malformed packets. Each compact program rejected 25. The extra full case exceeds the byte budget by a pixel. The compact count and side limits already imply its total budget.

To rebuild the download from the extracted workflow artifact, run `python3 -B -m rune.paint.page_download paint-kits docs/page-replay.json build/paint-pages.zip`. Check the published archive and [Linux memory samples](../../docs/page-memory.json) with `python3 -B tests/page_downloads.py`.

## Try three pages

From the repository root on x86-64 Linux, build the compact renderer. This example reads the last pixel on pages with different widths. It returns to the first page for the final draw.

```sh
make cross
python3 -B -m rune.paint.build --compact --pages -o build/paint-pages-small
python3 -B - <<'PY' >build/three.json
import json
from rune.paint.scenes import _paint, _scene
def draw(x, page):
    return _paint(7, (x, 0, 1, 1), params=(page, 4, 0),
                  fill=(0, 0, 0, 1), uv=(page, 0, 1, 1))
scene = _scene(*(draw(x, p) for x, p in enumerate([0, 2, 1, 0])), size=(4, 1))
scene["pages"] = [
    {"width": p+1, "height": 1, "data": [0]*4*p + [*rgb, 255]}
    for p, rgb in enumerate([(255,0,0), (0,255,0), (0,0,255)])
]
print(json.dumps(scene))
PY
python3 -B -m rune.paint.scene --compact build/three.json >build/three.krs
build/paint-pages-small <build/three.krs | od -An -tx1
```

Expected RGBA bytes, in draw order, are `ff0000ff 0000ffff 00ff00ff ff0000ff`. Add `--native-clip` to the scene command to use the device clip encoding.

## Limits

| Build | Pages | Maximum side per page | Total RGBA bytes | Maximum input bytes |
| --- | ---: | ---: | ---: | ---: |
| `--pages` | 10 | 2,048 | 41,943,040 | 59,768,956 |
| `--pages --compact` | 4 | 512 | 4,194,304 | 5,308,492 |

These are storage and admission limits. Resident memory depends on the host and the other renderer buffers. The full page count and byte budget follow [Rune’s desktop retention limits](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/atlas.rs#L28-L40). Paint applies them to one frame. Compact uses a separate, smaller Metal Lang profile. Cross-frame residency, eviction, animated updates, compressed images and GPU uploads remain open.

## Prepare named textures

Give `rune.paint.scene` both `--mips PATH` and `--pages` to select and pack [named textures](../mips). Pass `--compact` when targeting compact Paint. The [Python packer](../mips/layout.py) orders tiles by decreasing height and width. It looks for the first available shelf, reuses gaps and creates another page when needed. A level larger than 1,024 pixels on either side gets its own page. The final budget includes empty pixels inside each cropped page. This first-fit strategy can reject a set that another layout could fit. The packer preserves draw order and shares slots for repeated uses of the same texture level.

## Wire format

For manually placed images, supply `pages` as an ordered list of `width`, `height`, `data` objects. Omit `textures` and `images`. In each kind 7 record, the first element of `params` is a zero-based page number. The `uv` rectangle is local to that page. The other parameters keep their [sampling and color meanings](README.md#rgba-images).

The encoder chooses `KRS6` for CPU clips and `KRI5` for device clips. Both retain the 40-byte header, glyph bytes, 128-byte records and optional backdrop matrices. Immediately after glyph bytes, store the page count as a little-endian u32. Each page starts with two little-endian u32 dimensions followed by exactly four bytes per pixel in row order. Empty pages are invalid. The [reader](page_reader.kn) checks cumulative bytes before each payload. Paint [binds the selected page](pages.kn) when validating a record and again when replaying each layer strip. A malformed scene returns status 64 without a partial frame. The native host returns 2 for input larger than its packet limit.

## Verify

```sh
python3 -B rune/mips/test_layout.py
python3 -B rune/paint/test_pages.py
python3 -B rune/paint/test_page_laws.py
lean -j1 -DwarningAsError=true proofs/ImagePages.lean
```

The [reference scenes](page_cases.py) combine independently calculated pixels and existing Rune captures. They cover 133,057 pixels per clip mode. Separate checks fill each profile’s last page and last byte, reject invalid selectors and slots and check the full renderer against earlier scene formats.

[Strict Metal Lang laws](test_page_laws.py) check extracted expressions for admission, payload end and four tap addresses under integral selector and wrapped coordinate assumptions. The [Lean model](../../proofs/ImagePages.lean) proves storage disjointness, addresses and packet bounds. Neither proves the complete decoder, floating-point math or layer scheduling.

With the [native stream build tools](../../native/stream), run `python3 -B -m rune.paint.page_kits` to build both profiles twice per platform. Copy the entire `build/paint-pages` directory to a matching desktop and run `python3 -B page_replay.py` inside it with Python 3.10 or newer. On Windows use `python -B page_replay.py`.

## Linux memory comparison

The Linux directories include `paint-direct` and `paint-small-direct`. These execute the same Metal Lang sources with direct reads from stdin. The other two programs use the portable stream wrapper, which reads the entire packet into a separate input buffer first. Use the direct version to avoid keeping two copies of large textures. Metal Lang still validates every packet before writing the frame. The wrapper checks its own packet length limit and the embedded module checksum as well.

Run `python3 -B -m rune.paint.measure_pages build/paint-pages` on x86-64 Linux to compare the four executables. Each process reads its packet from a temporary file. Once the first write blocks on a full pipe, the runner reads the renderer’s RSS from `/proc/PID/smaps_rollup`, drains the pipe and checks the returned pixel. Seven samples per program alternate order. The full-size test supplies 40 MiB across three pages and draws the final pixel of the last page. This measures residency at output for that workload. It excludes peak memory, file cache, the invoking process and rendering time.
