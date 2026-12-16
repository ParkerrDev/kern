// One retained playback frame as a compact, single-image Paint scene.
import {createMetalStreamWorker} from '../../docs/web/metal.mjs'

const pageSide = 512
const frameSide = 1024

function tile(cache, frame, width, height, nearest) {
  // Match rune/mips/chain.py. The compact page limit also applies to
  // nearest sampling. Stop before either dimension would undershoot.
  const x = Math.min(width, cache.width), y = Math.min(height, cache.height)
  const levels = cache.levels
  let i = 0
  while (i + 1 < levels.length) {
    const current = levels[i], next = levels[i+1]
    if (Math.max(current.width, current.height) <= pageSide &&
        (nearest || next.width < x || next.height < y)) break
    i++
  }
  return cache.texture(frame, i)
}

export function paintRequest(cache, frame, {width = cache.width, height = cache.height, nearest = false} = {}) {
  if (![width, height].every(n => Number.isInteger(n) && n >= 1 && n <= frameSide) ||
      typeof nearest !== 'boolean') throw new RangeError('Invalid compact Paint dimensions or filter')
  const {width:w, height:h, pixels} = tile(cache, frame, width, height, nearest)
  if (![w, h].every(n => Number.isInteger(n) && n >= 1 && n <= pageSide) ||
      !(pixels instanceof Uint8Array) || pixels.length !== 4*w*h) {
    throw new RangeError('Invalid playback tile')
  }
  // 40-byte header, one empty glyph texel, RGBA dimensions and texels,
  // then one 128-byte record. Both the page and record are unaligned.
  const at = 49 + pixels.length
  const packet = new Uint8Array(at + 128)
  const view = new DataView(packet.buffer)
  packet.set([75, 82, 83, 52]) // KRS4
  const words = [width, height, 1, 1, 1]
  words.forEach((n, i) => view.setUint32(4 + 4*i, n, true))
  view.setUint32(41, w, true)
  view.setUint32(45, h, true)
  packet.set(pixels, 49)
  const box = [0, 0, width, height]
  function field(index, values) {
    values.forEach((v, i) => view.setFloat32(at + 4*(index+i), v, true))
  }
  field(0, box)
  field(8, [0, 0, 0, 1])
  field(16, [0, 7, nearest ? 5 : 1, 0]) // premultiplied, optionally nearest
  field(20, [0, 0, w, h])
  field(24, box)
  return packet
}

// Supply the canvas.py build. Ordinary Paint returns premultiplied color.
export async function createFramePainter(source) {
  const stream = await createMetalStreamWorker(source)
  return {
    close:stream.close,
    async draw(cache, frame, options) {
      const request = paintRequest(cache, frame, options)
      const view = new DataView(request.buffer)
      const width = view.getUint32(4, true), height = view.getUint32(8, true)
      const size = 4 * width * height
      const {status, fault, output} = await stream.runTransferred(request, size + 4)
      if (fault || status !== 0 || output.length !== size + 4 ||
          new DataView(output.buffer, output.byteOffset).getUint32(0, true) !== 0x3143414b) {
        throw new Error('Expected a KAC1 frame from the Canvas renderer')
      }
      const data = new Uint8ClampedArray(output.buffer, output.byteOffset + 4, size)
      return new ImageData(data, width, height)
    },
  }
}
