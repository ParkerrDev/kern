"""Check the bundled renderer offline, including local files and recovery."""
from base64 import b64encode
import os
from pathlib import Path
import shutil
import subprocess

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check(browser, width):
    page = browser.new_page(offline=True, viewport=dict(width=width, height=850))
    page.set_default_timeout(15000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto((ROOT / "build/kern-paint.html").as_uri())
    status = page.locator("output")
    for key in ("paint", "transforms", "blur", "images", "backdrop"):
        if key != "paint":
            page.locator(f"[data-key={key}]").click()
        page.wait_for_selector("#save:enabled")
        assert "720 × 256" in status.inner_text()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        reference = b64encode((ROOT / f"docs/{key}.png").read_bytes()).decode()
        assert page.locator("canvas").evaluate("""async (canvas, reference) => {
          const image = new Image()
          image.src = 'data:image/png;base64,' + reference
          await image.decode()
          const target = document.createElement('canvas')
          target.width = image.naturalWidth
          target.height = image.naturalHeight
          if (target.width !== canvas.width || target.height !== canvas.height) return false
          target.getContext('2d').drawImage(image, 0, 0)
          const pixels = c => c.getContext('2d').getImageData(0, 0, c.width, c.height).data
          const expected = pixels(target)
          return pixels(canvas).every((value, i) => value === expected[i])
        }""", reference), key
    upload = page.locator("input")
    upload.set_input_files(dict(name="broken.krs", mimeType="application/octet-stream", buffer=b"bad"))
    page.wait_for_selector("#save:disabled")
    assert "Incomplete" in status.inner_text()
    upload.set_input_files(ROOT / "docs/paint.krs")
    page.wait_for_selector("#save:enabled")
    assert "720 × 256" in status.inner_text()
    page.locator("[data-key=paint]").click()
    page.wait_for_selector("#save:enabled")
    assert page.locator("[aria-pressed=true]").inner_text() == "Geometry"
    with page.expect_download() as saved:
        page.click("#save")
    assert saved.value.suggested_filename == "paint.png"
    assert saved.value.path().read_bytes().startswith(b"\x89PNG")
    with page.expect_download() as wasm:
        page.click("#wasm")
    assert wasm.value.path().read_bytes() == (ROOT / "build/paint.wasm").read_bytes()
    assert not errors, errors
    if os.getenv("KERN_WEB_SHOTS"):
        page.screenshot(path=ROOT / f"build/paint-{browser.browser_type.name}-{width}.png")
    print(browser.browser_type.name, browser.version, width, "offline paint OK", flush=True)
    page.close()


if __name__ == "__main__":
    subprocess.run(["python3", "tools/web_paint.py"], cwd=ROOT, check=True)
    with sync_playwright() as p:
        for name in os.getenv("KERN_WEB_ENGINES", "chromium").split(","):
            exe = shutil.which("chromium") if name == "chromium" else None
            browser = getattr(p, name).launch(executable_path=exe)
            try:
                for width in (1280, 375):
                    check(browser, width)
            finally:
                browser.close()
