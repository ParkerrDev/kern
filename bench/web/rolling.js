// Single prepared call. The input copy, reset and checks sit outside the timer.
async function measure({files,arity,rows,passes,reverse,orders}) {
  const creation = Object.keys(files), modules = {}, results = {}
  const capacity = 4194304
  if (rows>=capacity || passes!==1) throw Error('Expected room for a canary')
  const width = Object.values(arity)[0]
  const wide = width===8, Type = wide ? BigInt64Array : Int32Array, cast = wide ? BigInt : Number
  for (const name of creation) {
    const {base,exports:names,wasm} = files[name]
    const bytes = Uint8Array.from(atob(wasm),ch=>ch.charCodeAt(0))
    const {instance:{exports:api}} = await WebAssembly.instantiate(bytes)
    const pages = (base+capacity*width-api.memory.buffer.byteLength)/65536
    if (pages<0) throw Error('Base overlaps private memory')
    api.memory.grow(pages)
    const data = new Uint32Array(api.memory.buffer,base,rows*(width/4)+4)
    const run = api[names.batch], reset = api[names.reset], recent = api[names.recent]
    modules[name] = {data,reset,recent,call:base ? ()=>run(base,rows) : ()=>run(rows)}
  }
  const cases = Object.keys(arity)
  for (const key of (reverse?cases.reverse():cases)) {
    const input = new Type(rows+16/width), expected = new Type(input.length)
    const edges = [-1,65536,wide ? -(1n<<63n) : -2147483648,wide ? (1n<<63n)-1n : 2147483647,0,65535]
    let seed = 0x154a7, rejected = 0, total = 0, accepted = 0
    const history = new Int32Array(64)
    for (let i=0;i<rows;i++) {
      const edge = key==='edges' && i%97<edges.length
      if (!edge) {
        seed ^= seed<<13
        seed ^= seed>>>17
        seed ^= seed<<5
      }
      const x = edge ? edges[i%97] : key==='scattered' && (seed>>>30)===0 ? -1 : seed&65535
      input[i] = cast(x)
      if (x<0 || x>65535) {
        expected[i] = cast(-1)
        rejected++
      } else {
        const slot = accepted++ % 64
        total += Number(x)-history[slot]
        history[slot] = Number(x)
        expected[i] = cast(total)
      }
    }
    input.fill(cast(-123456789),rows)
    expected.fill(cast(-123456789),rows)
    const src = new Uint32Array(input.buffer), want = new Uint32Array(expected.buffer)
    let hash = 2166136261
    for (const word of want) hash = Math.imul(hash^word,16777619)>>>0
    function trial(name) {
      const {data,reset,recent,call} = modules[name]
      if (reset()!==cast(0) || recent(cast(0))!==cast(0)) throw Error(name+' reset')
      data.set(src)
      const start = performance.now()
      const status = call()
      const elapsed = performance.now()-start
      if (status!==(files[name].base ? 0 : undefined)) throw Error(name+' call')
      for (let j=0;j<want.length;j++) {
        if (data[j]!==want[j]) throw Error(name+' '+key+' word '+j)
      }
      for (let age=0;age<64;age++) {
        if (recent(cast(age))!==cast(history[(accepted+63-age)%64])) throw Error(name+' age '+age)
      }
      return elapsed
    }
    const samples = Object.fromEntries(creation.map(name=>[name,[]]))
    for (const name of creation) trial(name)
    for (const name of creation.slice().reverse()) trial(name)
    for (const order of orders) for (const name of order) samples[name].push(trial(name))
    results[key] = {samples,hash,rejected,checkedWords:want.length*creation.length*(orders.length+2)}
  }
  return {creation,results}
}

if (typeof process !== 'undefined') {
  const payload = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
  measure(payload).then(result=>console.log(JSON.stringify(result)))
}
