// Both callers use the same Wasm instance, input, row sequence and output.
async function measure({modules, programs, rounds, rows, modes, previous}) {
  if (rows !== 2 * 16 * 128 * 256) throw Error('Incomplete row set')
  const memory = new WebAssembly.Memory({initial:69, maximum:32767})
  const output = new Uint32Array(memory.buffer, 327680, rows)
  const data = new Uint8Array(262144)
  let seed = 0x257b19cf, checks = 0
  function random() {
    seed ^= seed << 13
    seed ^= seed >>> 17
    seed ^= seed << 5
    return seed >>> 0
  }
  for (let i=0; i<data.length; i++) data[i] = i%11 === 0 ? 10 : random() & 255
  const expected = new Uint32Array(16 * 128 * 256)
  // Build the oracle by accumulating one byte per length for each start.
  for (let start=0; start<16; start++) {
    const bins = new Uint32Array(256)
    for (let n=0; n<128; n++) {
      for (let key=0; key<256; key++) expected[key*2048+n*16+start] = bins[key]
      bins[data[start+n]]++
    }
  }
  const drivers = {}
  for (const [name, text] of Object.entries(modules)) {
    const code = Uint8Array.from(atob(text), c=>c.charCodeAt(0))
    const {instance} = await WebAssembly.instantiate(code, {bench:{input:memory}})
    if (instance.exports.memory !== memory) throw Error('Wrong memory')
    drivers[name] = instance.exports
  }
  // A separate full-program comparison includes instantiation, growth,
  // copying in and execution. Keep all output views until validation.
  const reference = new Uint8Array(4096)
  for (let j=0; j<4096; j++) {
    for (let i=0; i<64; i++) reference[j] += data[64*j+i] === data[64*j]
  }
  const compiled = {}
  for (const [name, text] of Object.entries(programs)) {
    compiled[name] = await WebAssembly.compile(Uint8Array.from(atob(text), c=>c.charCodeAt(0)))
  }
  function transaction(module) {
    const {memory, inputOffset, run} = new WebAssembly.Instance(module).exports
    const offset = inputOffset.value
    const end = offset + data.length
    memory.grow(Math.ceil((end+4096-memory.buffer.byteLength)/65536))
    new Uint8Array(memory.buffer, offset, data.length).set(data)
    if (run(262144n,4096n) !== 4096n) throw Error('Failed record stream')
    return new Uint8Array(memory.buffer, end, 4096).slice()
  }
  const stream = {Kern:[], [previous]:[]}
  if (modes.includes("literal")) for (let round=-3; round<rounds; round++) {
    for (const name of (round&1 ? [previous,'Kern'] : ['Kern',previous])) {
      const replies = []
      const start = performance.now()
      for (let i=0; i<12; i++) replies.push(transaction(compiled[name]))
      const ms = performance.now() - start
      for (const reply of replies) {
        if (reply.some((v,i)=>v!==reference[i])) throw Error(name+' record mismatch')
        checks+=reply.length
      }
      if (round >= 0) stream[name].push(ms)
    }
  }
  const input = new Uint8Array(memory.buffer, 80, data.length)
  input.set(data)
  const results = {}
  for (const mode of modes) {
    const mask = mode === 'mixed' ? 127 : 0, width = mode === 'mixed' ? 0 : 64
    const names = Object.keys(modules).filter(k=>k.endsWith(' variable') === (mode !== 'literal'))
    const labels = names.flatMap(name=>[name+'/js', name+'/wasm'])
    const samples = Object.fromEntries(labels.map(label=>[label,[]]))
    const order = [], salts = []
    for (let round=-3; round<rounds; round++) {
      const block = labels.slice(), salt = random() & 255
      for (let i=block.length-1; i>0; i--) {
        const j = random() % (i+1)
        ;[block[i],block[j]] = [block[j],block[i]]
      }
      if (round >= 0) {
        order.push(block)
        salts.push(salt)
      }
      for (const label of block) {
        const [name, caller] = label.split('/')
        const {count, batch} = drivers[name]
        output.fill(0xffffffff)
        const start = performance.now()
        if (caller === 'js') {
          for (let i=0; i<rows; i++) {
            output[i] = count(80+(i&15), width+((i>>>4)&mask), ((i>>>11)+salt)&255)
          }
        } else {
          batch(rows, mask, width, salt)
        }
        const ms = performance.now() - start
        for (let i=0; i<rows; i++) {
          const key = (Math.floor(i/2048)+salt)%256
          const n = mask ? Math.floor(i/16)%128 : 64
          if (output[i] !== expected[key*2048+n*16+i%16]) throw Error(label+' row '+i)
        }
        if (memory.buffer !== input.buffer || input.some((v,i)=>v!==data[i])) throw Error('Input changed')
        checks += rows
        if (round >= 0) samples[label].push(ms)
      }
    }
    results[mode] = {order, salts, samples}
  }
  return {rounds, rows, checks, stream, results}
}

if (typeof process !== 'undefined') {
  const payload = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
  measure(payload).then(result=>console.log(JSON.stringify(result)))
}
