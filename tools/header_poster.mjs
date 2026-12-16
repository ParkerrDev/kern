// Rebuild both header modules first. Sample the actual mesh at nine positions
// per output pixel, keeping the Wasm depth buffer at the live renderer's size.
import { readFile } from 'node:fs/promises'
import { execFileSync } from 'node:child_process'
import { loadMetalLibrary } from '../docs/web/metal.mjs'

const model = await loadMetalLibrary(await readFile('docs/effects/header-scalar.wasm'))
const { sampleAt, pixel } = model.instance.exports
const width = 1760, height = 436
const offsets = [-85, 0, 85]
const scale = offsets.length
const pixels = new Int32Array(width * height * scale * scale)
for (const [row, dy] of offsets.entries()) {
  for (const [col, dx] of offsets.entries()) {
    if (!sampleAt(width, height, 6650, 4468, dx, dy)) throw Error('Cannot project the header')
    for (let y = 0; y < height; y++) {
      let dest = (y * scale + row) * width * scale + col
      for (let x = 0; x < width; x++, dest += scale) pixels[dest] = pixel(y * width + x)
    }
  }
}
for (const size of [440, 768, 1100, 1760]) {
  execFileSync('magick', [
    '-size', width * scale + 'x' + height * scale, '-depth', '8', 'rgba:-',
    '-resize', size + 'x', '-quality', '90', 'docs/metal-' + size + '.webp'
  ], { input: pixels })
}
