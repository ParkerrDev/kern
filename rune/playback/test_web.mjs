import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {loadMetalStream} from '../../docs/web/metal.mjs'
import {paintRequest} from './canvas.mjs'
import {loadPlayback, playbackRequest, readPlayback} from './cache.mjs'

const dir = process.argv[2]
const [cases, stills, late] = JSON.parse(readFileSync(dir + '/cases.json'))
const stream = await loadMetalStream(readFileSync(dir + '/cache.wasm'))
const decode = await loadPlayback(stream.module)
const digest = bytes => createHash('sha256').update(bytes).digest('hex')

// Reconstruct the entire reply from the public views, including the
// order of samples and every pixel in every retained level.
function packet(cache) {
  const {width, height, ends, samples, ids, levels, texture} = cache
  const header = Buffer.alloc(24 + 8*ends.length + 16*samples.length + 4*ids.length)
  header.write('KAB1')
  let pos = 4
  const word = x => { pos = header.writeUInt32LE(x, pos) }
  const real = x => { pos = header.writeDoubleLE(x, pos) }
  for (const n of [width, height, ends.length, samples.length, ids.length]) word(n)
  ends.forEach(real)
  for (const {frame, deadline} of samples) {
    word(frame)
    word(Number(deadline !== null))
    real(deadline ?? 0)
  }
  ids.forEach(word)
  const parts = [header]
  for (const id of ids) {
    let w = width, h = height, offset = 0
    for (let i = 0; i < levels.length; i++) {
      const level = texture(id, i)
      assert.deepEqual(levels[i], {width:w, height:h, offset})
      assert.equal(level.width, w)
      assert.equal(level.height, h)
      assert.equal(level.pixels.length, 4*w*h)
      parts.push(level.pixels)
      offset += 4*w*h
      w = Math.max(1, w >> 1)
      h = Math.max(1, h >> 1)
    }
  }
  return Buffer.concat(parts)
}

let matched = 0, rejected = 0, frames = 0, levels = 0, samples = 0
for (const [name, encoded, expected] of cases) {
  const request = Buffer.from(encoded, 'base64')
  if (expected === null) {
    assert.deepEqual(stream.run(request), {status:64, fault:false, output:new Uint8Array()}, name)
    rejected++
    continue
  }
  const end = 16 + request.readUInt32LE(4)
  const image = request.subarray(16, end)
  const plays = request.readUInt32LE(8)
  const times = Array.from({length:request.readUInt32LE(12)}, (_, i) =>
    request.readDoubleLE(end + i*8))
  assert.ok(request.equals(playbackRequest(image, {plays, times})), name)
  const cache = decode(image, {plays, times})
  assert.equal(digest(packet(cache)), expected, name)
  matched++
  samples += cache.samples.length
  if (name.endsWith('/all')) {
    frames += cache.ids.length
    levels += cache.ids.length * cache.levels.length
  }
}
assert.deepEqual([matched, rejected, frames, levels, samples], [186, 46, 176, 801, 548])

const [original, extended, ...corrupt] = late.map(data => Buffer.from(data, 'base64'))
assert.deepEqual(packet(decode(original)), packet(decode(extended)))
for (const image of corrupt) {
  assert.deepEqual(stream.run(playbackRequest(image)), {
    status:64, fault:false, output:new Uint8Array(),
  })
}

for (const [data, width, height] of stills) {
  const still = decode(Buffer.from(data, 'base64'), {times:[0, 1]})
  assert.deepEqual([still.width, still.height, still.ends, still.ids], [width, height, [0], [0]])
  assert.deepEqual(still.samples, Array(2).fill({frame:0, deadline:null}))
  const bad = packet(still)
  bad.writeDoubleLE(-0, 40)
  assert.throws(() => readPlayback(bad), RangeError)
}

const clip = readFileSync('rune/webp/fixtures/simple.webp')
const reply = stream.run(playbackRequest(clip, {plays:1, times:[0.2, 0, 0.21, 2]}))
const bytes = Buffer.concat([Buffer.alloc(7), reply.output]).subarray(7)
const cache = readPlayback(bytes)
assert.deepEqual(cache.ids, [0, 2])
assert.deepEqual(cache.samples.map(x => x.frame), [2, 0, 2, 2])
assert.equal(cache.samples[3].deadline, null)
const last = cache.texture(2, 1).pixels
assert.equal(last.buffer, bytes.buffer)
assert.equal(last.byteOffset, bytes.byteOffset + bytes.length - 4)
const scene = Buffer.from(paintRequest(cache, 2, {width:1, height:1}))
assert.equal(scene.toString('ascii', 0, 4), 'KRS4')
assert.equal(scene.length, 49 + 4 + 128)
assert.ok(scene.subarray(49, 53).equals(last))
assert.equal(paintRequest(cache, 2, {width:1, nearest:true}).length, 49 + 8 + 128)
for (const options of [{width:0}, {height:1.5}, {width:1025}, {height:NaN}, {nearest:1}]) {
  assert.throws(() => paintRequest(cache, 2, options), RangeError)
}
assert.throws(() => paintRequest(cache, 1), RangeError)
assert.throws(() => cache.texture(1), RangeError)
assert.throws(() => cache.texture(2, 2), RangeError)
assert.throws(() => readPlayback(bytes.subarray(1)), RangeError)
assert.throws(() => readPlayback(bytes.subarray(0, -1)), RangeError)
for (const [offset, value] of [[0, 0], [4, 2049], [12, 65537], [16, 65537], [20, 0],
                               [48, 3], [52, 2], [112, 2], [116, 1]]) {
  const bad = Buffer.from(bytes)
  bad.writeUInt32LE(value, offset)
  assert.throws(() => readPlayback(bad), RangeError)
}
for (const [offset, value] of [[32, 0], [40, Infinity], [56, NaN], [56, -1], [104, 1]]) {
  const bad = Buffer.from(bytes)
  bad.writeDoubleLE(value, offset)
  assert.throws(() => readPlayback(bad), RangeError)
}
for (const options of [{plays:-1}, {plays:2**32}, {times:[NaN]}, {times:new Array(65537)}]) {
  assert.throws(() => playbackRequest(clip, options), RangeError)
}
assert.throws(() => decode(clip.subarray(1)), RangeError)
const many = decode(clip, {times:new Float64Array(65536)})
assert.equal(many.samples.length, 65536)
assert.deepEqual(many.ids, [0])
assert.ok(packet(cache).equals(bytes))
console.log(matched, 'Wasm cache replies,', rejected, 'rejections,', levels, 'mip levels')
