// Time from a ready module to a verified count. C, C++, Rust, Zig and
// AssemblyScript use their original exports and a JS accumulator.
// Kern handles both the checked read loop and the accumulator in Wasm.
async function measure({ peers, fixture, file, rounds }) {
  const { loadKernChunks } = await import('../../docs/web/chunks.mjs')
  const source = typeof window === 'undefined' ? await require('node:fs').openAsBlob(file) :
    document.querySelector('input').files[0]
  const raw = new Uint8Array(await source.arrayBuffer())
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256',raw))
  const hash = Array.from(digest,n => n.toString(16).padStart(2,'0')).join('')
  if (hash !== fixture.sha256 || raw.length !== fixture.bytes) throw Error('Wrong file')
  const block = fixture.block
  const readers = {}, memory = {}
  for (const [label, peer] of Object.entries(peers)) {
    const module = await WebAssembly.compile(Uint8Array.from(atob(peer.wasm), c => c.charCodeAt(0)))
    if (peer.op === 'step' || peer.op === 'consume') {
      const task = await loadKernChunks(module)
      readers[label] = () => {
        const session = task.open({chunkSize:block,outputLimit:8})
        const consume = peer.op === 'consume'
        const submit = consume ? session.consume : session.push
        return {
          memoryBytes:session.memoryBytes,
          push(chunk) {
            const result = submit(chunk)
            if (consume ? result !== null : result.status || result.output.length) {
              throw Error('Failed Kern step')
            }
          },
          finish() {
            const {status,output} = session.finish()
            if (status || output.length !== 8) throw Error('Failed Kern finish')
            return Number(new DataView(output.buffer).getBigUint64(0,true))
          },
        }
      }
    } else {
      readers[label] = () => {
        const instance = new WebAssembly.Instance(module).exports
        const address = 65536
        const extra = Math.ceil((address + block - instance.memory.buffer.byteLength) / 65536)
        if (extra > 0) instance.memory.grow(extra)
        const input = new Uint8Array(instance.memory.buffer,address,block)
        const count = instance[peer.op]
        let total = 0
        return {
          memoryBytes:instance.memory.buffer.byteLength,
          push(chunk) {
            input.set(chunk)
            total += count(address,chunk.length,10)
          },
          finish() { return total },
        }
      }
    }
    memory[label] = readers[label]().memoryBytes
  }
  // Additional baseline where the data never crosses the JS/Wasm boundary.
  readers.JavaScript = () => {
    let total = 0
    return {
      push(part) { for (let i = 0; i < part.length; i++) total += part[i] === 10 },
      finish() { return total },
    }
  }
  let seed = 0x7048acf2, checks = 0
  const order = {}, samples = {}, chunks = {}
  const labels = Object.keys(readers)
  function feed(reader, view) {
    let steps = 0
    for (let offset=0;offset<view.length;offset+=block) {
      reader.push(view.subarray(offset,offset+block))
      steps++
    }
    return steps
  }
  async function run(name, mode) {
    const loops = mode === 'file' ? 1 : 4
    const counts = []
    let steps = 0, bytes = 0
    const start = performance.now()
    for (let i=0;i<loops;i++) {
      const reader = readers[name]()
      if (mode === 'file') {
        const stream = source.stream().getReader()
        try {
          for (;;) {
            const {value,done} = await stream.read()
            if (done) break
            bytes += value.length
            steps += feed(reader,value)
          }
        } finally {
          stream.releaseLock()
        }
      } else {
        bytes += raw.length
        steps += feed(reader,raw)
      }
      counts.push(reader.finish())
    }
    const elapsed = performance.now()-start
    if (bytes !== raw.length*loops || counts.some(n => n !== fixture.expected)) {
      throw Error('Incorrect file result for '+name)
    }
    checks += loops
    return {elapsed, steps}
  }
  for (const mode of ['resident','file']) {
    samples[mode] = Object.fromEntries(labels.map(k=>[k,[]]))
    chunks[mode] = Object.fromEntries(labels.map(k=>[k,[]]))
    order[mode] = []
    for (let round=-3;round<rounds;round++) {
      const names = labels.slice()
      for (let i=names.length-1;i>0;i--) {
        seed ^= seed << 13
        seed ^= seed >>> 17
        seed ^= seed << 5
        const j = (seed>>>0) % (i+1)
        ;[names[i],names[j]] = [names[j],names[i]]
      }
      if (round>=0) order[mode].push(names)
      for (const name of names) {
        const {elapsed,steps} = await run(name,mode)
        if (round>=0) {
          samples[mode][name].push(elapsed)
          chunks[mode][name].push(steps)
        }
      }
    }
  }
  return {order, samples, chunks, checks, memory}
}

if (typeof process !== 'undefined') {
  const data = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
  measure(data).then(result => console.log(JSON.stringify(result)))
}
