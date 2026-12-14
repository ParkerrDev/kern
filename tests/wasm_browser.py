"""Run the published files in real engines without starting a server."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path("docs").resolve()
ORIGIN = "https://kern.test"
TYPES = {".mjs": "text/javascript", ".wasm": "application/wasm"}


def serve(route):
    url = urlsplit(route.request.url)
    path = (ROOT / url.path.lstrip("/")).resolve()
    if url.netloc != "kern.test" or not path.is_relative_to(ROOT) or not path.is_file():
        route.abort()
        return
    route.fulfill(path=path, content_type=TYPES.get(path.suffix))


def test_vector(page):
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        output = Path(tmp) / "median.wasm"
        subprocess.run(["./kern", "build", "bench/median.kn", "--target", "wasm32",
                        "--batch", "--simd", "-o", output], check=True)
        result = page.evaluate("""async bytes => {
          const {loadKern} = await import('./kern.mjs')
          const kernel = await loadKern(new Uint8Array(bytes))
          const input = BigInt64Array.of(8n,1n,7n,-1n,0n,3n,6n,7n,8n)
          return Array.from(kernel.map(input), Number)
        }""", list(output.read_bytes()))
        assert result == [7, 0, 7]
        for example in ("bench/web/count.kn", "examples/utf8.kn"):
            subprocess.run(["./kern", "build", example, "--target", "wasm32", "--io", "--stream",
                            "--simd", "-o", output], check=True)
            assert page.evaluate("""async ([binary, count]) => {
              const {createKernStreamWorker} = await import('./kern.mjs')
              const worker = await createKernStreamWorker(new Uint8Array(binary))
              try {
                const input = new Uint8Array(65539).fill(10)
                if (!count) input.set([240,144,128,128], 65535)
                const first = await worker.run(input, 16)
                if (first.fault || first.status) return false
                if (count) return new DataView(first.output.buffer).getBigUint64(0, true) === 65539n
                input[65538] = 0
                const broken = await worker.run(input, 16)
                return broken.status === 1 && !broken.fault && !broken.output.length
              } finally {
                worker.close()
              }
            }""", [list(output.read_bytes()), example.endswith("count.kn")])
        subprocess.run(["./kern", "build", "docs/web/ripples.kn", "--target", "wasm32",
                        "--batch", "--simd", "-o", output], check=True)
        assert page.evaluate("""async bytes => {
          const {loadKern, supportsKernSIMD} = await import('./kern.mjs')
          const shader = await loadKern({scalar: './ripples.wasm', simd: new Uint8Array(bytes)})
          const batch = shader.prepareMap(7333)
          for (let i = 0; i < batch.input.length; i++) batch.input[i] = BigInt(i * 31 % 1024)
          const expected = batch.input.slice()
          const out = batch.run()
          return supportsKernSIMD() && out.buffer === batch.input.buffer &&
            out.every((v,i) => v === shader.run(...expected.subarray(i*5, i*5+5)))
        }""", list(output.read_bytes()))


def test_view(browser, width):
    errors = []
    page = browser.new_page(viewport={"width": width, "height": 980}, reduced_motion="reduce")
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.context.route("**/*", serve)
    page.goto(ORIGIN + "/web/index.html")
    page.wait_for_function("document.querySelector('output').textContent.includes('ms compute')")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    canvas = page.locator("canvas")
    image = "() => document.querySelector('canvas').toDataURL()"
    original = page.evaluate(image)
    if os.getenv("KERN_WEB_CAPTURE"):
        page.screenshot(path=f"build/web-{browser.browser_type.name}-{width}.png", full_page=True)
    canvas.press("ArrowLeft")
    page.wait_for_function(f'data => ({image})() !== data', arg=original)
    second = page.evaluate(image)
    canvas.click(position={"x": 30, "y": 40})
    page.wait_for_function(f'data => ({image})() !== data', arg=second)
    third = page.evaluate(image)
    page.emulate_media(reduced_motion="no-preference")
    page.wait_for_function(f'data => ({image})() !== data', arg=third)
    page.emulate_media(reduced_motion="reduce")
    result = page.evaluate("""async () => {
      const { loadKern, createKernWorker } = await import('./kern.mjs')
      const kernel = await loadKern('./ripples.wasm')
      const rows = new BigInt64Array([1n,0n,4n,5n,6n, 0n,1n,4n,5n,6n])
      const values = kernel.map(rows)
      const rgba = kernel.render(960,400,4,5,6)
      const view = new DataView(rgba.buffer)
      const worker = await createKernWorker(kernel.module)
      const [word, batch, frame] = await Promise.all([
        worker.run(1,0,4,5,6), worker.map(rows), worker.render(2,2,4,5,6)
      ])
      const failed = await worker.run(1).then(() => false, () => true)
      const cloneError = await worker.run(() => {}).then(() => false, () => true)
      const recovered = await worker.run(0,1,4,5,6)
      worker.close()
      const closed = await worker.run(1,0,4,5,6).then(() => false, () => true)
      return failed && cloneError && closed && recovered === values[1] && batch[0] === values[0] &&
             word === values[0] && frame.length === 16 && frame[4] === rgba[4] &&
             values[0] === BigInt(view.getUint32(4,true)) &&
             values[1] === BigInt(view.getUint32(3840,true)) &&
             kernel.run(1,0,4,5,6) === values[0]
    }""")
    test_vector(page)
    assert result and not errors, errors
    print(browser.browser_type.name, browser.version, width, "OK")
    page.close()


if __name__ == "__main__":
    with sync_playwright() as engines:
        for name in os.getenv("KERN_WEB_ENGINES", "chromium").split(","):
            executable = shutil.which("chromium") if name == "chromium" else None
            browser = getattr(engines, name).launch(executable_path=executable)
            try:
                for width in (1280, 375):
                    test_view(browser, width)
            finally:
                browser.close()
