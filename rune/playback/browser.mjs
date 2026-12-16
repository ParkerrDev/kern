import {createMetalStreamWorker} from '../../docs/web/metal.mjs'
import {createPlaybackWorker} from './cache.mjs'
import {createFramePainter, paintRequest} from './canvas.mjs'

function require(value, name) {
  if (!value) throw new Error(name)
}

async function digest(bytes) {
  const sum = await crypto.subtle.digest('SHA-256', bytes)
  return Array.from(new Uint8Array(sum), b => b.toString(16).padStart(2, '0')).join('')
}

async function rejects(work, type) {
  try { await work() } catch (e) {
    if (e instanceof type) return
    throw e
  }
  throw new Error('Unexpected success')
}

export async function check(rampDigest) {
  const [rows, strips] = await (await fetch('/cases.json')).json()
  const canvas = document.querySelector('canvas')
  const ctx = canvas.getContext('2d', {willReadFrequently:true})
  async function render(cache, checks, name) {
    for (const [frame, width, height, nearest, packet, rgba] of checks) {
      const options = {width, height, nearest}
      require(await digest(paintRequest(cache, frame, options)) === packet, name + ' scene')
      const result = await painter.draw(cache, frame, options)
      require(result.width === width && result.height === height, name + ' dimensions')
      require(await digest(result.data) === rgba, name + ' ImageData')
      canvas.width = width
      canvas.height = height
      ctx.putImageData(result, 0, 0)
      // Canvas may quantize translucent colors when storing premultiplied bytes.
      const pixels = ctx.getImageData(0, 0, width, height).data
      for (let i = 3; i < pixels.length; i += 4) {
        require(pixels[i] === result.data[i], name + ' alpha')
        if (pixels[i] === 255) {
          for (let j = i-3; j < i; j++) require(pixels[j] === result.data[j], name + ' RGB')
        }
      }
    }
  }

  let decoder, painter, raw
  let matched = 0, rejected = 0, draws = 0, last
  try {
    decoder = await createPlaybackWorker('/cache.wasm')
    painter = await createFramePainter('/canvas.wasm')
    raw = await createMetalStreamWorker('/cache.wasm')
    for (const [name, encoded, expected, checks] of rows) {
      const request = Uint8Array.from(atob(encoded), c => c.charCodeAt(0))
      if (!expected) {
        const result = await raw.runTransferred(request)
        require(!result.fault && result.status === 64 && result.output.length === 0, name)
        rejected++
        continue
      }
      const view = new DataView(request.buffer)
      const end = 16 + view.getUint32(4, true)
      const image = request.subarray(16, end)
      const plays = view.getUint32(8, true)
      const times = Array.from({length:view.getUint32(12, true)}, (_, i) =>
        view.getFloat64(end + 8*i, true))
      const cache = await decoder.decode(image, {plays, times})
      const reply = cache.texture(cache.ids[0]).pixels.buffer
      require(await digest(reply) === expected, name + ' cache')
      require(request.byteLength === end + 8*times.length, 'detached input')
      await render(cache, checks, name)
      draws += checks.length
      require(await digest(reply) === expected, name + ' cache changed after drawing')
      last = {cache, image}
      matched++
    }
    let boundaries = 0
    for (const [encoded, checks] of strips) {
      const cache = await decoder.decode(Uint8Array.from(atob(encoded), c => c.charCodeAt(0)))
      await render(cache, checks, 'page boundary')
      boundaries += checks.length
    }
    const {cache, image} = last
    const frame = cache.ids[0]
    await rejects(() => decoder.decode(image.subarray(1)), RangeError)
    await rejects(() => painter.draw(cache, frame, {width:1025}), RangeError)
    await rejects(() => painter.draw(cache, -1), RangeError)
    const replay = await decoder.decode(image)
    await painter.draw(replay, 0)

    const ordinary = await createFramePainter('/ordinary.wasm')
    try {
      await rejects(() => ordinary.draw(cache, frame), Error)
    } finally {
      ordinary.close()
    }
    const ramp = await createMetalStreamWorker('/canvas.wasm')
    try {
      const input = new Uint8Array(await (await fetch('/ramp.bin')).arrayBuffer())
      const result = await ramp.runTransferred(input, 4 + 4*65536)
      require(!result.fault && !result.status && await digest(result.output) === rampDigest, 'ramp')
    } finally {
      ramp.close()
    }
    const pending = painter.draw(cache, frame)
    painter.close()
    await rejects(() => pending, Error)
    await rejects(() => painter.draw(cache, frame), Error)
    return [matched, rejected, draws, boundaries, 65536]
  } finally {
    painter?.close()
    decoder?.close()
    raw?.close()
  }
}
