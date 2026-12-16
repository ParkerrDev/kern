// The same KAT1 request and KAB1 cache used by playback/protocol.py.
import {createMetalStreamWorker, loadMetalStream} from '../../docs/web/metal.mjs'

const maxImage = 16 << 20
const maxSide = 2048
const maxCount = 65536
const bank = 48 << 20
const maxReply = 24 + (8 + 16 + 4) * maxCount + bank

export function playbackRequest(image, {plays = 0, times = []} = {}) {
  if (!(image instanceof Uint8Array) || image.length > maxImage) {
    throw new RangeError('Expected at most 16 MiB of image bytes')
  }
  if (!Number.isInteger(plays) || plays < 0 || plays > 0xffffffff) {
    throw new RangeError('Expected a u32 play count')
  }
  if (!(Array.isArray(times) || times instanceof Float64Array) || times.length > maxCount) {
    throw new RangeError('Expected at most 65536 times')
  }
  const count = times.length
  const offset = 16 + image.length
  const bytes = new Uint8Array(offset + 8 * count)
  const view = new DataView(bytes.buffer)
  bytes.set([75, 65, 84, 49]) // KAT1
  view.setUint32(4, image.length, true)
  view.setUint32(8, plays, true)
  view.setUint32(12, count, true)
  bytes.set(image, 16)
  for (let i = 0; i < count; i++) {
    const t = times[i]
    if (!Number.isFinite(t)) throw new RangeError('Expected a finite time')
    view.setFloat64(offset + 8 * i, t, true)
  }
  return bytes
}

export function readPlayback(bytes) {
  if (!(bytes instanceof Uint8Array) || bytes.length < 24 || bytes.length > maxReply) {
    throw new RangeError('Expected bounded KAB1 bytes')
  }
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const u32 = i => view.getUint32(i, true)
  const real = i => view.getFloat64(i, true)
  const width = u32(4), height = u32(8)
  const frames = u32(12), count = u32(16), saved = u32(20)
  if (u32(0) !== 0x3142414b || !width || !height || width > maxSide || height > maxSide ||
      !saved || saved > frames || frames > maxCount || count > maxCount) {
    throw new RangeError('Invalid playback header')
  }
  const samplesAt = 24 + 8 * frames
  const idsAt = samplesAt + 16 * count
  const start = idsAt + 4 * saved
  const levels = []
  let stride = 0, w = width, h = height
  for (;;) {
    levels.push(Object.freeze({width:w, height:h, offset:stride}))
    stride += 4 * w * h
    if (w === 1 && h === 1) break
    w = Math.max(1, w >> 1)
    h = Math.max(1, h >> 1)
  }
  if (stride * saved > bank || bytes.length !== start + stride * saved) {
    throw new RangeError('Wrong playback bank size')
  }
  const still = frames === 1 && Object.is(real(24), 0)
  const ends = [], samples = [], ids = []
  const slots = new Int32Array(frames).fill(-1)
  let previous = 0
  for (let i = 0; i < frames; i++) {
    const end = real(24 + 8 * i)
    if (!still && (!Number.isFinite(end) || end <= previous)) {
      throw new RangeError('Expected increasing frame ends')
    }
    previous = end
    ends.push(end)
  }
  for (let i = 0; i < count; i++) {
    const pos = samplesAt + 16 * i
    const frame = u32(pos), active = u32(pos + 4), deadline = real(pos + 8)
    if (frame >= frames || active > 1 || !Number.isFinite(deadline) ||
        (still && (active || !Object.is(deadline, 0))) ||
        (active ? deadline <= 0 : frame !== frames - 1 || deadline !== 0)) {
      throw new RangeError('Invalid playback sample')
    }
    slots[frame] = 0
    samples.push(Object.freeze({frame, deadline:active ? deadline : null}))
  }
  // Validate the exact set and order, including the preload-all case.
  for (let frame = 0; frame < frames; frame++) {
    if (count && slots[frame] < 0) continue
    if (ids.length === saved || u32(idsAt + 4 * ids.length) !== frame) {
      throw new RangeError('Missing or unordered frame')
    }
    slots[frame] = ids.length
    ids.push(frame)
  }
  if (ids.length !== saved) throw new RangeError('Unexpected retained frame')

  function texture(frame, level = 0) {
    if (!Number.isInteger(frame) || frame < 0 || frame >= frames || slots[frame] < 0 ||
        !Number.isInteger(level) || level < 0 || level >= levels.length) {
      throw new RangeError('Frame or mip level unavailable')
    }
    const {width, height, offset} = levels[level]
    const first = start + slots[frame] * stride + offset
    return {width, height, pixels:bytes.subarray(first, first + 4 * width * height)}
  }
  return Object.freeze({
    width, height, texture, ends:Object.freeze(ends), samples:Object.freeze(samples),
    ids:Object.freeze(ids), levels:Object.freeze(levels),
  })
}

function checkedCache({status, fault, output}, count) {
  if (fault) throw new Error('Playback module fault')
  if (status !== 0) throw new RangeError('Playback rejected the request with status ' + status)
  const cache = readPlayback(output)
  if (cache.samples.length !== count) throw new RangeError('Playback sample count mismatch')
  return cache
}

export async function loadPlayback(source) {
  const stream = await loadMetalStream(source)
  return (image, options) => {
    const request = playbackRequest(image, options)
    return checkedCache(stream.run(request, maxReply), new DataView(request.buffer).getUint32(12, true))
  }
}

export async function createPlaybackWorker(source) {
  const stream = await createMetalStreamWorker(source)
  return {
    close:stream.close,
    async decode(image, options) {
      const request = playbackRequest(image, options)
      const count = new DataView(request.buffer).getUint32(12, true)
      return checkedCache(await stream.runTransferred(request, maxReply), count)
    },
  }
}
