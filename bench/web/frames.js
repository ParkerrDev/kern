// Each language uses the same Wasm frame loop. No canvas, network or UI
// work enters the timed region. A poisoned pixel cannot equal opaque RGBA.
async function measure({ programs, width, height, rounds, passes }) {
  const samples = {}, runners = {}
  const size = width * height
  for (const [name, {program, ...identity}] of Object.entries(programs)) {
    const bytes = Uint8Array.from(atob(program), c => c.charCodeAt(0))
    const { instance } = await WebAssembly.instantiate(bytes)
    const { memory, render } = instance.exports
    memory.grow(Math.ceil(size * 4 / 65536) - 1)
    samples[name] = { ...identity, memoryBytes: memory.buffer.byteLength, ms: [] }
    runners[name] = { render, view: new DataView(memory.buffer) }
  }
  const expected = new Uint32Array(size)
  const ring = v => Math.max(0, 4 - Math.abs(v - 32 * Math.round(v / 32)))
  function reference(cx, cy, t) {
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        const p = Math.floor(((x-cx)**2 + (y-cy)**2) / 512) + t
        const q = Math.floor(((x-260)**2 + (y-175)**2) / 768) - t
        expected[y*width+x] = 4278979851 + 859671 * Math.min(8, 2*ring(p) + ring(q))
      }
    }
  }
  // Rotate the first language and reverse each full rotation.
  const names = Object.keys(runners)
  for (let round = -3; round < rounds; round++) {
    const n = round + 3
    const x = (n*179) % width, y = (n*137) % height, phase = (n*251) % 1024
    reference(x, y, phase)
    const args = [BigInt(x), BigInt(y), BigInt(phase)]
    const offset = n % names.length
    const order = names.slice(offset).concat(names.slice(0, offset))
    if (Math.floor(n / names.length) % 2) order.reverse()
    for (const name of order) {
      const { render, view } = runners[name]
      new Uint8Array(view.buffer).fill(0)
      const start = performance.now()
      for (let i = 0; i < passes; i++) render(width, height, ...args)
      const elapsed = performance.now() - start
      for (let i = 0; i < size; i++) {
        if (view.getUint32(4*i, true) !== expected[i]) {
          throw Error(`${name} round ${round} failed at pixel ${i}`)
        }
      }
      if (round >= 0) samples[name].ms.push(elapsed)
    }
  }
  return { width, height, rounds, passes, samples }
}

if (typeof process !== 'undefined') {
  const data = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
  measure(data).then(result => console.log(JSON.stringify(result)))
}
