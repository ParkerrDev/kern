"""Replay the compact Rune image corpus through the WebAssembly stream API."""

import argparse
import json
import subprocess
import sys
import tempfile
from base64 import b64encode
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path[0] = str(ROOT)

from rune.mips.build import COMPACT, compile_mips, storage
from rune.mips.capture import REFERENCE, cases
from rune.mips.protocol import RESULT, pack
from rune.mips.replay import digest, inputs, rejects

NODE = """
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { createInterface } from 'node:readline'
import { loadKernStream } from './docs/web/kern.mjs'

const stream = await loadKernStream(readFileSync(process.argv[1]))
const empty = new Uint8Array()
let count = 0
for await (const line of createInterface({ input: process.stdin })) {
  const [label, input, header, parts] = JSON.parse(line)
  count++
  const packet = Buffer.from(input, 'base64')
  if (!header) {
    assert.deepEqual(stream.run(packet, 0), {status:64, fault:false, output:empty}, label)
    continue
  }
  const expected = Buffer.from(header, 'hex')
  const size = parts.reduce((total, [length]) => total + length, expected.length)
  const {status, fault, output} = stream.run(packet, size)
  assert.deepEqual([status, fault, output.length], [0, false, size], label)
  assert.deepEqual(output.subarray(0, expected.length), new Uint8Array(expected), label)
  let start = expected.length
  for (const [index, [length, hash]] of parts.entries()) {
    const pixels = output.subarray(start, start + length)
    assert.equal(createHash('sha256').update(pixels).digest('hex'), hash, label+' level '+index)
    start += length
  }
  // A short output buffer must hide even the already written header.
  assert.deepEqual(stream.run(packet, size - 1), {status:2, fault:true, output:empty}, label)
}
assert.equal(count, Number(process.argv[2]))
"""


def transactions():
    reference = json.loads(REFERENCE.read_bytes())
    for label, packet, _, rows, first in inputs(reference, cases()):
        header = RESULT.pack(
            b"KMO1", first, len(rows), rows[0]["width"], rows[0]["height"]
        )
        parts = [(4 * row["width"] * row["height"], row["sha256"]) for row in rows]
        yield label, packet, header, parts
    for label, packet in rejects(COMPACT):
        yield label, packet, b"", []
    # A uniform opaque primary color is invariant under every reduction.
    rgba = bytes([255, 0, 0, 255]) * COMPACT**2
    parts = []
    for level in range(COMPACT.bit_length()):
        length = 4 * (COMPACT >> level) ** 2
        parts.append((length, digest(rgba[:length])))
    assert sum(length for length, _ in parts) == storage(COMPACT)
    header = RESULT.pack(b"KMO1", 0, len(parts), COMPACT, COMPACT)
    yield "full arena", pack(COMPACT, COMPACT, rgba), header, parts


BROWSER = """
async batch => {
  const hex = bytes => Array.from(bytes, v => v.toString(16).padStart(2, '0')).join('')
  for (const [label, payload, header, parts] of batch) {
    const raw = atob(payload)
    const packet = new Uint8Array(raw.length)
    for (let i = 0; i < raw.length; ++i) packet[i] = raw.charCodeAt(i)
    const size = parts.reduce((s, [length]) => s + length, header.length / 2)
    const {output, status, fault} = kern.run(packet, size)
    if (fault || status !== (header ? 0 : 64) || size !== output.length ||
        hex(output.subarray(0, header.length / 2)) !== header) throw Error(label + ' response')
    let offset = header.length / 2
    for (const [length, hash] of parts) {
      const pixels = output.subarray(offset, offset + length)
      const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', pixels))
      if (hex(digest) !== hash) throw Error(label + ' pixels at ' + offset)
      offset += length
    }
    if (size) {
      const partial = kern.run(packet, size - 1)
      if (partial.status !== 2 || !partial.fault || partial.output.length)
        throw Error(label + ' short buffer')
    }
  }
}
"""


def browsers(wasm, batch):
    import shutil

    from tests.wasm_browser import ORIGIN, serve, sync_playwright

    data = [json.loads(line) for line in batch]
    with sync_playwright() as engines:
        for name in ("chromium", "firefox", "webkit"):
            executable = shutil.which("chromium") if name == "chromium" else None
            with getattr(engines, name).launch(executable_path=executable) as browser:
                page = browser.new_page()
                page.route("**/*", serve)
                page.route(
                    ORIGIN + "/empty",
                    lambda r: r.fulfill(content_type="text/html", body="<html></html>"),
                )
                page.goto(ORIGIN + "/empty")
                page.evaluate(
                    """async bytes => {
                  const {loadKernStream} = await import('/web/kern.mjs')
                  globalThis.kern = await loadKernStream(new Uint8Array(bytes))
                }""",
                    list(wasm.read_bytes()),
                )
                for i in range(0, len(data), 20):
                    page.evaluate(BROWSER, data[i : i + 20])
                print(name, browser.version, len(data), "passed", flush=True)


def replay(wasm, packets, engines):
    with tempfile.TemporaryFile(dir=wasm.parent, mode="w+") as batch:
        count = 0
        for label, packet, header, parts in packets:
            row = [label, b64encode(packet).decode(), header.hex(), parts]
            print(json.dumps(row), file=batch)
            count += 1
        batch.seek(0)
        subprocess.run(
            ["node", "--input-type=module", "-e", NODE, wasm, str(count)],
            cwd=ROOT,
            stdin=batch,
            check=True,
            timeout=60,
        )
        if engines:
            batch.seek(0)
            browsers(wasm, batch)
    return count


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--browsers",
        action="store_true",
        help="also check Chromium, Firefox and WebKit",
    )
    args = cli.parse_args()
    work = ROOT / "build/mips/wasm-test"
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as folder:
        wasm = Path(folder) / "compact.wasm"
        compile_mips(wasm, "wasm32", COMPACT)
        count = replay(wasm, transactions(), args.browsers)
        print(f"Compact Wasm mips passed {count} transactions and output limits")


if __name__ == "__main__":
    main()
