"""Replay the cache and Canvas workers offline in Playwright, one engine at a time."""

import json
import os
import shutil
import subprocess
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from rune.animated import protocol as wire
from rune.apng import fixtures as png
from rune.harness import ROOT
from rune.mips.scene import prepare
from rune.paint.build import build, renderer
from rune.paint.capacity import COMPACT
from rune.paint.scene import pack
from rune.playback import canvas, cases, protocol, replay
from rune.playback.build import compile_task
from rune.playback.test_canvas import convert, ramp, scene

ORIGIN = "https://playback.test"


def run(exe, request):
    return subprocess.check_output([exe], input=request, timeout=15)


def draw(paint, cache, frame, w, h, nearest):
    data = scene(w, h, nearest)
    data["primitives"][0]["texture"] = "clip"
    data["textures"] = {"clip": cache.texture(frame)}
    prepared = prepare(data, None, side=COMPACT.atlas)
    packet = pack(prepared, compact=True)
    rgba = convert(run(paint, packet))
    return [frame, w, h, nearest, sha256(packet).hexdigest(), sha256(rgba).hexdigest()]


def draws(paint, cache, full):
    width, height, _ = cache.layout[0]
    for frame in cache.ids if full else (s[0] for s in cache.samples):
        yield draw(paint, cache, frame, width, height, True)
        if full and frame == 0:
            yield draw(paint, cache, frame, max(1, width // 2), max(1, height // 2), False)
            yield draw(paint, cache, frame, 13, 7, False)


def strips(decode, paint):
    # Selection must respect both page dimensions, even for nearest draws.
    for w, h in ((512, 3), (513, 3), (3, 1025), (2048, 3)):
        raw = bytes(v for i in range(w * h) for v in (i % 256, i // 256, 64, 173))
        data = png.animation(w, h, png.Frame(w, h, png.raster(w, raw)))
        cache = protocol.unpack(run(decode, wire.pack(data)))
        checks = [draw(paint, cache, 0, 1024, 1, True), draw(paint, cache, 0, 1, 7, False)]
        yield b64encode(data).decode(), checks


def fixtures(work):
    decode, paint = work / "decode", work / "paint"
    compile_task(decode)
    compile_task(work / "cache.wasm", "wasm32")
    canvas.compile_task(work / "canvas.wasm")
    text, _ = renderer(compact=True)
    build(text, "x86_64", paint)
    build(text, "wasm32", work / "ordinary.wasm")
    rows = []
    for name, request, expected in cases.cases():
        checks = []
        if expected is not None:
            packet = run(decode, request)
            replay.verify(name, expected, packet, 0)
            checks = list(draws(paint, protocol.unpack(packet), name.endswith("/all")))
        rows.append([name, b64encode(request).decode(), expected, checks])
    (work / "cases.json").write_text(json.dumps([rows, list(strips(decode, paint))]))
    request = ramp()
    (work / "ramp.bin").write_bytes(request)
    return sha256(b"KAC1" + convert(run(paint, request))).hexdigest()


def check(browser, work, digest):
    files = {"/" + name: work / name for name in (
        "cache.wasm", "canvas.wasm", "ordinary.wasm", "cases.json", "ramp.bin"
    )}
    for folder, modules in (
        ("docs/web", ("metal", "kern", "worker", "library", "chunks")),
        ("rune/playback", ("cache", "canvas", "browser")),
    ):
        for name in modules:
            key = f"{folder}/{name}.mjs"
            files["/" + key] = ROOT / key

    def route(request):
        url = urlsplit(request.request.url)
        if url.scheme != "https" or url.netloc != "playback.test":
            request.abort()
        elif url.path == "/":
            request.fulfill(content_type="text/html", body="<!doctype html><canvas></canvas>")
        elif url.path in files:
            path = files[url.path]
            mime = {".mjs": "text/javascript", ".wasm": "application/wasm"}
            request.fulfill(path=path, content_type=mime.get(path.suffix))
        else:
            request.abort()

    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.context.route("**/*", route)
    page.goto(ORIGIN)
    counts = page.evaluate("""async digest => {
        const {check} = await import('/rune/playback/browser.mjs')
        return check(digest)
    }""", digest)
    assert not errors, errors
    assert counts == [186, 46, 848, 8, 65536], counts
    print(browser.browser_type.name, browser.version, *counts, flush=True)


def main():
    names = os.getenv("METALLANG_WEB_ENGINES", "chromium").split(",")
    with TemporaryDirectory() as folder:
        work = Path(folder)
        digest = fixtures(work)
        with sync_playwright() as engines:
            for name in names:
                exe = shutil.which("chromium") if name == "chromium" else None
                browser = getattr(engines, name).launch(executable_path=exe)
                try:
                    check(browser, work, digest)
                finally:
                    browser.close()


if __name__ == "__main__":
    main()
