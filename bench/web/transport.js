// Each block uses four fresh inputs. Preparation and verification are
// outside the clock. All paths run the same checked, single-use module.
async function measure({ wasm, rounds, length, calls, seed }) {
  const { loadKernStream, createKernStreamWorker } = await import('../../docs/web/kern.mjs')
  const kernel = await loadKernStream(Uint8Array.from(atob(wasm), c => c.charCodeAt(0)))
  const worker = await createKernStreamWorker(kernel.module)
  const modes = ['local', 'clone', 'transfer', 'buffer', 'stream', 'blob']
  const samples = Object.fromEntries(modes.map(name => [name, []]))
  const order = []
  let checks = 0, sourceReads = 0
  // Structured clone drops the subclass. Only a fallback on the
  // originating thread will read the source through this override.
  class Source extends Blob {
    stream() { sourceReads++; return super.stream() }
  }
  function random() {
    seed ^= seed << 13
    seed ^= seed >>> 17
    seed ^= seed << 5
    return seed >>> 0
  }
  const data = Array.from({length:calls}, () => {
    let expected = 0
    const input = new Uint8Array(length)
    for (let i = 0; i < length; i++) {
      input[i] = random() & 255
      if (input[i] === 10) expected++
    }
    return {input, expected}
  })
  const options = {inputLimit:length, outputLimit:8}
  async function block(mode) {
    const blob = mode === 'buffer' || mode === 'stream' || mode === 'blob'
    const FileType = mode === 'blob' ? Source : Blob
    const inputs = data.map(({input}) => blob ? new FileType([input]) : input.slice())
    const results = []
    const start = performance.now()
    for (const input of inputs) {
      if (mode === 'local') results.push(kernel.run(input, 8))
      if (mode === 'clone') results.push(await worker.run(input, 8))
      if (mode === 'transfer') results.push(await worker.runTransferred(input, 8))
      if (mode === 'buffer') {
        results.push(await worker.runTransferred(new Uint8Array(await input.arrayBuffer()), 8))
      }
      if (mode === 'stream') results.push(await worker.runStream(input.stream(), options))
      if (mode === 'blob') results.push(await worker.runStream(input, options))
    }
    const ms = performance.now() - start
    for (let i = 0; i < calls; i++) {
      const {status, fault, output} = results[i]
      if (status || fault || output.length !== 8 ||
          new DataView(output.buffer).getBigUint64(0, true) !== BigInt(data[i].expected)) {
        throw Error('Incorrect count for ' + mode)
      }
      if (!blob && inputs[i].byteLength !== (mode === 'transfer' ? 0 : length)) {
        throw Error('Incorrect buffer ownership for ' + mode)
      }
      checks++
    }
    return ms
  }
  try {
    for (let round = -3; round < rounds; round++) {
      const sequence = modes.slice()
      for (let i = sequence.length - 1; i > 0; i--) {
        const j = random() % (i + 1)
        ;[sequence[i], sequence[j]] = [sequence[j], sequence[i]]
      }
      if (round >= 0) order.push(sequence)
      for (const mode of sequence) {
        const ms = await block(mode)
        if (round >= 0) samples[mode].push(ms)
      }
    }
    return {samples, order, checks, sourceReads, expected: data.map(x => x.expected)}
  } finally {
    worker.close()
  }
}
