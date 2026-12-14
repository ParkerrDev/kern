import { createKernWorker, loadKern } from './kern.mjs'

// The opaque ripple shader has no premultiplication or transparency loss.
function reference(width, height, [cx, cy, phase]) {
  const expected = new Uint32Array(width * height)
  const ring = n => Math.max(0, 4 - Math.abs(n - 32 * Math.round(n / 32)))
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const a = Math.floor(((x - cx) ** 2 + (y - cy) ** 2) / 512)
      const b = Math.floor(((x - 260) ** 2 + (y - 175) ** 2) / 768)
      expected[y * width + x] = 4278979851 + 859671 * Math.min(8, 2 * ring(a + phase) + ring(b - phase))
    }
  }
  return expected
}

function surface(width, height) {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d', {willReadFrequently: true})
  if (!ctx) throw Error('A 2D canvas is required')
  return ctx
}

async function bind(name, ctx, module, width, height, rust, workers) {
  if (name.startsWith('Worker ')) {
    const worker = await createKernWorker(module)
    workers.push(worker)
    if (name === 'Worker bitmap') return async rows => {
      for (const [x,y,t] of rows) {
        const bitmap = await worker.renderBitmap(width, height, x, y, t)
        try { ctx.drawImage(bitmap, 0, 0) } finally { bitmap.close() }
      }
    }
    return async rows => {
      for (const [x,y,t] of rows) {
        const pixels = await worker.render(width, height, x, y, t)
        ctx.putImageData(new ImageData(pixels, width, height), 0, 0)
      }
    }
  }
  if (name.startsWith('Kern ')) {
    const kernel = await loadKern(module)
    if (name === 'Kern fresh') return rows => {
      for (const [x,y,t] of rows) {
        const pixels = kernel.render(width, height, x, y, t)
        ctx.putImageData(new ImageData(pixels, width, height), 0, 0)
      }
    }
    const frame = kernel.prepareRender(width, height)
    const image = new ImageData(frame.pixels, width, height)
    return rows => {
      for (const [x,y,t] of rows) {
        frame.run(x,y,t)
        ctx.putImageData(image, 0, 0)
      }
    }
  }
  const {exports: api} = await WebAssembly.instantiate(module)
  const entry = api[name === 'Rust' ? rust : 'frame']
  const bytes = width * height * 4
  const address = api.memory.grow(Math.ceil(bytes / 65536)) * 65536
  const image = new ImageData(new Uint8ClampedArray(api.memory.buffer, address, bytes), width, height)
  return rows => {
    for (const [x,y,t] of rows) {
      if (entry(address, width, height, x, y, t) !== 0) throw Error('Rejected frame')
      ctx.putImageData(image, 0, 0)
    }
  }
}

export async function measure({files, labels, width, height, passes, rounds, reverse, rust}) {
  const workers = [], runners = new Map(), order = []
  const samples = Object.fromEntries(labels.map(k => [k, []]))
  let seed = 0x431bb1, verified = 0
  try {
    const modules = new Map()
    for (const [key, raw] of Object.entries(files)) {
      modules.set(key, new WebAssembly.Module(Uint8Array.from(atob(raw), c => c.charCodeAt(0))))
    }
    for (const key of labels) {
      const ctx = surface(width, height)
      const module = modules.get(key) ?? modules.get('Kern SIMD')
      runners.set(key, {ctx, run: await bind(key, ctx, module, width, height, rust, workers)})
    }
    for (let round = -3; round < rounds; round++) {
      const group = labels.slice()
      for (let k = group.length - 1; k > 0; k--) {
        seed ^= seed << 13
        seed ^= seed >>> 17
        seed ^= seed << 5
        const j = (seed >>> 0) % (k + 1)
        ;[group[k], group[j]] = [group[j], group[k]]
      }
      if (reverse) group.reverse()
      if (round >= 0) order.push(group)
      const rows = Array.from({length:passes}, (_,i) => {
        const n = (round + 3) * passes + i
        return [n * 179 % width, n * 137 % height, n * 251 % 1024].map(BigInt)
      })
      const expected = reference(width, height, rows.at(-1).map(Number))
      for (const key of group) {
        const {ctx, run} = runners.get(key)
        ctx.clearRect(0, 0, width, height)
        const start = performance.now()
        await run(rows)
        const data = ctx.getImageData(0, 0, width, height).data
        const elapsed = performance.now() - start
        const actual = new Uint32Array(data.buffer, data.byteOffset, expected.length)
        for (let i = 0; i < expected.length; i++) {
          if (actual[i] !== expected[i]) throw Error(key + ' wrong canvas pixel ' + i)
        }
        verified += expected.length
        if (round >= 0) samples[key].push(elapsed)
      }
    }
    return {width, height, passes, samples, order, verified}
  } finally {
    for (const worker of workers) worker.close()
  }
}
