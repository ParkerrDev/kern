// Time the full source loop, including its counters, arithmetic and output stores.
async function measure({files, modes, rows, rounds, reverse}) {
  if (rows !== 1048576) throw Error('Wrong row count')
  const input = new WebAssembly.Memory({initial:69, maximum:32767})
  const bytes = new Uint8Array(input.buffer, 0, 327680)
  const original = new Uint8Array(bytes.length)
  const output = new Uint32Array(input.buffer, 327680, rows)
  let seed = 0x257b19cf, checks = 0
  function draw() {
    seed ^= seed << 13
    seed ^= seed >>> 17
    seed ^= seed << 5
    return seed >>> 0
  }
  for (let i=0; i<262144; i++) original[i+80] = i%11 === 0 ? 10 : draw() & 255
  const stride = 1 + Math.max(...Object.values(modes).map(([mask,width])=>width+mask))
  if (stride>4096) throw Error('Field length out of range')
  const expected = new Uint32Array(16*stride*256)
  for (let start=0; start<16; start++) {
    const bins = new Uint32Array(256)
    for (let n=0; n<stride; n++) {
      for (let key=0; key<256; key++) expected[(key*stride+n)*16+start] = bins[key]
      bins[original[80+start+n]]++
    }
  }
  const drivers = {}
  for (const [name, text] of Object.entries(files)) {
    const code = Uint8Array.from(atob(text), c=>c.charCodeAt(0))
    const {instance} = await WebAssembly.instantiate(code, {bench:{input}})
    if (instance.exports.memory !== input) throw Error('Wrong input')
    drivers[name] = instance.exports.batch
  }
  bytes.set(original)
  const creation = Object.keys(drivers), results = {}
  const kinds = Object.keys(modes)
  for (const mode of (reverse ? kinds.reverse() : kinds)) {
    const [mask,width] = modes[mode]
    // Start each workload at the same draw for a mirrored schedule.
    seed = 0x5adea7d3
    const samples = Object.fromEntries(creation.map(k=>[k, []]))
    const order = [], salts = []
    for (let r=-3; r<rounds; r++) {
      const block = creation.slice(), salt = draw() & 255
      for (let i=block.length-1; i>0; i--) {
        const j = draw() % (i+1)
        ;[block[i],block[j]] = [block[j],block[i]]
      }
      if (r>=0) {
        order.push(block)
        salts.push(salt)
      }
      for (const name of block) {
        const batch = drivers[name]
        output.fill(0xffffffff)
        const start = performance.now()
        batch(rows, mask, width, salt)
        const ms = performance.now()-start
        for (let i=0; i<rows; i++) {
          const key = (Math.floor(i/2048)+salt)%256
          const n = width+(Math.floor(i/16)&mask)
          const want = expected[(key*stride+n)*16+i%16]
          if (output[i]!==want) throw Error(name+' '+mode+' row '+i)
        }
        if (input.buffer!==bytes.buffer || bytes.some((v,i)=>v!==original[i])) throw Error('Changed input')
        checks+=rows
        if (r>=0) samples[name].push(ms)
      }
    }
    results[mode] = {samples,order,salts}
  }
  return {creation,rows,checks,results}
}

if (typeof process !== 'undefined') {
  const payload = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
  measure(payload).then(result=>console.log(JSON.stringify(result)))
}
