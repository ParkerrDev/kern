// Compare raw exports. Include the identical reset in every repetition and
// measure it separately too. Check output, uncompacted suffix and red zone.
async function measure({files, arity, rows, passes, reverse, orders}) {
  const creation = Object.keys(files)
  const modules = {}
  for (const name of creation) {
    const bytes = Uint8Array.from(atob(files[name].wasm),ch=>ch.charCodeAt(0))
    const {instance:{exports:api}} = await WebAssembly.instantiate(bytes)
    const base = ['Slop','Prior','Copy','Reset'].includes(name) ? 0 : 131072
    const pages = Math.ceil((base+24*rows+16)/65536)
    const extra = pages-api.memory.buffer.byteLength/65536
    if (extra>0) api.memory.grow(extra)
    modules[name] = {base,api}
  }
  const min = (x,y)=>x<y?x:y
  const max = (x,y)=>x>y?x:y
  const clamp = x=>min(255,max(0,x))
  const middle = (x,y,z)=>[x,y,z].sort((a,b)=>a<b?-1:a>b?1:0)[1]
  const choose = (x,y,z)=>(x&z)|(y&~z)
  const model = {
    clip:x=>min(100,max(0,x)), lower:min, middle, ascending:(a,b,c)=>+(a<=b && b<=c),
    choose, intensity:(a,b,c)=>Math.floor((77*clamp(a)+150*clamp(b)+29*clamp(c)+128)/256),
    median64:middle, choose64:choose,
  }
  const results = {}
  const cases = Object.keys(arity)
  for (const key of (reverse?cases.reverse():cases)) {
    const wide = key.endsWith('64')
    const Type = wide ? BigInt64Array : Int32Array
    const stride = arity[key], size = stride*rows
    const data = new Type(size+16/Type.BYTES_PER_ELEMENT)
    const source = new Uint32Array(data.buffer)
    let seed = 0x5a9e013f
    for (let i=0;i<source.length;i++) {
      seed ^= seed<<13
      seed ^= seed>>>17
      seed ^= seed<<5
      source[i] = seed
    }
    const edge = wide ? [-(1n<<63n),(1n<<63n)-1n,0n,1n,-1n,1n<<55n]
                      : [-2147483648,2147483647,0,1,-1,100,255,256]
    for (let i=0;i<size;i+=17) data[i] = edge[i%edge.length]
    const expected = data.slice()
    for (let i=0;i<rows;i++) {
      const j = stride*i
      expected[i] = model[key](data[j],data[j+1],data[j+2])
    }
    const answer = new Uint32Array(expected.buffer)
    const calls = {}, samples = {}
    for (const name of creation) {
      const {api,base} = modules[name]
      const dst = new Uint32Array(api.memory.buffer,base,source.length)
      const fn = api[files[name].exports[key]]
      const run = name==='Reset' ? ()=>{} : name==='Rust' ? ()=>fn(base,size,rows)
                : base ? ()=>fn(base,rows) : ()=>fn(rows)
      const wanted = name==='Reset'?source:answer
      calls[name] = count=>{
        const start = performance.now()
        for (let i=0;i<count;i++) {
          dst.set(source)
          run()
        }
        const elapsed = performance.now()-start
        for (let i=0;i<dst.length;i++) {
          if (dst[i]!==wanted[i]) throw Error(name+' '+key+' word '+i+' got '+dst[i]+' expected '+wanted[i])
        }
        return elapsed
      }
      samples[name] = []
    }
    for (const name of creation) calls[name](8)
    for (const name of creation.slice().reverse()) calls[name](8)
    for (const names of orders) {
      for (const name of names) samples[name].push(calls[name](passes))
    }
    results[key] = {samples,checkedWords:source.length*creation.length*(orders.length+2)}
  }
  return {creation,results}
}

if (typeof process !== 'undefined') {
  const payload = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
  measure(payload).then(result=>console.log(JSON.stringify(result)))
}
