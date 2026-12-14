// Run inside the extracted SDK, using only its packaged modules and Node.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { loadKern, loadKernStream, supportsKernSIMD } from './kern.mjs'

const read = name => readFile(new URL(name, import.meta.url))
const hash = bytes => createHash('sha256').update(bytes).digest('hex')
const manifest = (await read('SHA256SUMS')).toString().trimEnd().split('\n')
for (const line of manifest) {
  const [sha, name] = line.split('  ')
  assert.equal(hash(await read(name)), sha, name)
}
async function load(name, stream = true) {
  const program = await (stream ? loadKernStream : loadKern)(await read(name + '.wasm'))
  assert.deepEqual(WebAssembly.Module.imports(program.module), [])
  return program
}

const data = new TextEncoder().encode('one\ntwo\n')
for (const suffix of (supportsKernSIMD() ? ['', '-vector'] : [''])) {
  const counter = await load('count' + suffix)
  const result = counter.run(data, 8)
  assert.equal(result.status, 0)
  assert.equal(new DataView(result.output.buffer).getBigUint64(0, true), 2n)
  assert.equal(counter.run(data, 7).fault, true)
  const large = new Uint8Array((1 << 20) + 17)
  for (const i of [0, 65535, 65536, 1048575, 1048576, large.length - 1]) large[i] = 10
  assert.equal(new DataView(counter.run(large, 8).output.buffer).getBigUint64(0, true), 6n)
  const stream = new Blob([large]).stream()
  const answer = await counter.runStream(stream, {inputLimit: large.length, outputLimit: 8})
  assert.deepEqual(answer, counter.run(large, 8))
  assert.deepEqual(await counter.runStream(new Blob([large]), {outputLimit: 8}), answer)
  assert.equal(stream.locked, false)
  const utf8 = await load('utf8' + suffix)
  assert.equal(utf8.run(data, 16).status, 0)
  assert.equal(utf8.run(Uint8Array.of(0xff), 16).status, 1)
}
const scenes = JSON.parse(await read('scenes.json'))
for (const name of ['paint', 'paint-compact']) {
  const task = await load(name)
  for (const [file, expected] of Object.entries(scenes)) {
    const packet = await read(file)
    const limit = packet.readUInt32LE(4) * packet.readUInt32LE(8) * 4
    const result = task.run(packet, limit)
    assert.equal(result.status, 0)
    assert.equal(hash(result.output), expected, file)
  }
}
const shader = await load('ripples', false)
const view = shader.render(32, 16, 10, 8, 0)
assert.equal(view.length, 2048)
assert.equal(view[3], 255)
console.log('Verified', manifest.length, 'files, both paint profiles, shader, byte count and UTF-8 checks.')
if (!supportsKernSIMD()) console.log('SIMD unavailable in this engine. Vector examples skipped.')
