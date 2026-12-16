// Run from the checkout with Node and ImageMagick after rebuilding header.wasm.
import { readFile } from 'node:fs/promises'
import { execFileSync } from 'node:child_process'
import { loadMetalLibrary } from '../docs/web/metal.mjs'

const model = await loadMetalLibrary(await readFile('docs/effects/header-scalar.wasm'))
const { project, pixel } = model.instance.exports
const width = 1760, height = 436
if (!project(width, height, 6650, 4468)) throw Error('Cannot project the header')
const pixels = new Int32Array(width * height)
for (let i = 0; i < pixels.length; i++) pixels[i] = pixel(i)
for (const size of [440, 768, 1100, 1760]) {
  execFileSync('magick', [
    '-size', width + 'x' + height, '-depth', '8', 'rgba:-',
    '-resize', size + 'x', '-quality', '90', 'docs/metal-' + size + '.webp'
  ], { input: pixels })
}
