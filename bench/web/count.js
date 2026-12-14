// Measure the scan in already resident memory. Keep each result so every
// timed invocation can be checked outside the clock interval.
async function measure({ peers, rounds, vary = false }) {
  const pointer = vary ? 65536 : 65539, length = 1 << 20
  const blocks = vary ? {64: 524288, 1021: 131072, 65536: 4096, 524309: 512}
                      : {4093: 65536, [length]: 256}
  const mask = vary ? 15 : 0
  const bytes = new Uint8Array(length)
  const names = Object.keys(peers)
  const functions = {}, samples = {}, order = {}, passes = {}
  const startSeed = vary ? 0x5ec1b9d3 : 0x41424344
  let seed = startSeed, checks = 0
  function random() {
    seed ^= seed << 13
    seed ^= seed >>> 17
    seed ^= seed << 5
    return seed >>> 0
  }
  for (let i = 0; i < length; i++) bytes[i] = i % 79 === 78 ? 10 : random() % 256
  function histogram(n, offset = 0) {
    const counts = new Uint32Array(256)
    for (let i = 0; i < n; i++) counts[bytes[i + offset]]++
    return counts
  }
  function verify(name, value, expected) {
    if (value !== expected) throw Error(name + ' got ' + value + ', expected ' + expected)
    checks++
  }
  function load(text) {
    const code = Uint8Array.from(atob(text), c => c.charCodeAt(0))
    return new WebAssembly.Module(code)
  }
  function fill(memory, address, n) {
    const pages = Math.ceil((address + n - memory.buffer.byteLength) / 65536)
    if (pages > 0) memory.grow(pages)
    new Uint8Array(memory.buffer, address, n).set(bytes.subarray(0, n))
  }
  const sizes = [...Array.from({ length: 68 }, (_, i) => i),
    127, 128, 129, 255, 256, 257, 3967, 3968, 3969, 4093, 7936, length]
  const histograms = {}
  for (const size of Object.keys(blocks)) {
    histograms[size] = Array.from({ length: mask + 1 }, (_, i) => histogram(Number(size), i))
  }
  for (const name of names) {
    const item = peers[name]
    const original = load(item.original), stream = item.export === 'run'
    const driver = new WebAssembly.Instance(load(item.driver)).exports
    fill(driver.memory, pointer, length)
    const direct = stream ? null : new WebAssembly.Instance(original).exports
    if (direct) fill(direct.memory, pointer, length)
    for (const n of sizes) {
      const ref = histogram(n)
      if (stream) {
        const {memory, inputOffset, run} = new WebAssembly.Instance(original).exports
        fill(memory, inputOffset.value, n)
        if (memory.buffer.byteLength < inputOffset.value + n + 8) memory.grow(1)
        verify(name, run(BigInt(n), 8n), 8n)
        verify(name, new DataView(memory.buffer).getBigUint64(inputOffset.value + n, true), BigInt(ref[10]))
      }
      for (const key of [0, 10, 255, bytes[0], bytes[Math.max(0,n-1)]]) {
        verify(name, driver.count(pointer, n, key), ref[key])
        if (direct) verify(name, direct[item.export](pointer, n, key), ref[key])
      }
    }
    functions[name] = driver.count
    if (vary) {
      for (const size of Object.keys(blocks)) {
        for (let start = 0; start < 16; start++) {
          for (const key of [0, 10, 255]) {
            const expected = histograms[size][start][key]
            verify(name, driver.count(pointer + start, Number(size), key), expected)
            if (direct) verify(name, direct[item.export](pointer + start, Number(size), key), expected)
          }
        }
      }
    }
    const buffer = new Uint8Array(driver.memory.buffer, pointer, length)
    buffer.fill(10)
    verify(name, driver.count(pointer, length, 10), length)
    verify(name, driver.count(pointer, length, 0), 0)
    buffer.set(bytes)
  }
  const validationChecks = checks
  for (const n of Object.keys(blocks).map(Number)) {
    const ref = histograms[n]
    const reps = passes[n] = blocks[n]
    const actual = new Uint32Array(reps)
    order[n] = []
    samples[n] = Object.fromEntries(names.map(name => [name, []]))
    for (let round = -3; round < rounds; round++) {
      const block = names.slice()
      for (let i = block.length-1; i; i--) {
        const j = random() % (i+1)
        ;[block[i],block[j]] = [block[j],block[i]]
      }
      if (round >= 0) order[n].push(block)
      const shift = random() & 255
      for (const name of block) {
        const count = functions[name]
        const start = performance.now()
        for (let i = 0; i < reps; i++) actual[i] = count(pointer + (i & mask), n, (i + shift) & 255)
        const ms = performance.now() - start
        for (let i = 0; i < reps; i++) verify(name, actual[i], ref[i & mask][(i + shift) & 255])
        if (round >= 0) samples[n][name].push(ms)
      }
    }
  }
  return { rounds, checks, validationChecks, passes, order, samples, pointer, mask, startSeed }
}

if (typeof process !== 'undefined') {
  const data = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
  measure(data).then(result => console.log(JSON.stringify(result)))
}
