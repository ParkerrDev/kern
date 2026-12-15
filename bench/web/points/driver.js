// Compare raw exports. Include the identical reset in every repetition and
// measure it separately too. Check output, uncompacted suffix and red zone.
async function measure({files, arity, rows, passes, reverse, orders}) {
  const creation = Object.keys(files)
  const modules = {}
  for (const name of creation) {
    const bytes = Uint8Array.from(atob(files[name].wasm),ch=>ch.charCodeAt(0))
    const {instance:{exports:api}} = await WebAssembly.instantiate(bytes)
    const base = files[name].base
    const pages = Math.ceil((base+32*rows+16)/65536)
    const extra = pages-api.memory.buffer.byteLength/65536
    if (extra>0) api.memory.grow(extra)
    modules[name] = {base,api}
  }
  const results = {}
  const cases = Object.keys(arity)
  for (const key of (reverse?cases.reverse():cases)) {
    const stride = arity[key], size = stride*rows
    const single = key.endsWith('32')
    const Type = single ? Float32Array : Float64Array
    const round = single ? Math.fround : x=>x
    const source = new Uint8Array(size*Type.BYTES_PER_ELEMENT+16)
    const input = new Type(source.buffer,0,size)
    let seed = 0x5a9e013f
    for (let i=0;i<size;i++) {
      seed ^= seed<<13
      seed ^= seed>>>17
      seed ^= seed<<5
      input[i] = seed/65537
    }
    // Include zeros of both signs, nonfinite arguments, subnormals, overflow
    // and noncanonical NaNs without converting their payloads through JS.
    const edge = [0,-0,1,-1,Infinity,-Infinity,NaN,2**-149,Number.MIN_VALUE,2**126,1e300]
    for (let i=0;i<size;i+=239) input[i] = edge[i%edge.length]
    const words = new Uint32Array(source.buffer)
    for (let i=0;i<size;i+=997) words[single?i:2*i+1] = single?0xff800021:0xfff00021
    source.fill(0xa5,source.length-16)
    const answer = source.slice()
    const values = new Type(answer.buffer,0,rows)
    const bits = new Uint32Array(answer.buffer)
    for (let i=0;i<rows;i++) {
      let sum = 0
      for (let j=0;j<stride;j++) {
        const x = input[i*stride+j]
        sum = round(sum+round(x*x))
      }
      if (Number.isNaN(sum)) {
        if (single) bits[i] = 0x7fc00000
        else {bits[2*i]=0;bits[2*i+1]=0x7ff80000}
      } else values[i] = round(Math.sqrt(sum))
    }
    const calls = {}, samples = {}
    for (const name of creation) {
      const {api,base} = modules[name]
      const dst = new Uint8Array(api.memory.buffer,base,source.length)
      const fn = api[files[name].exports[key]]
      const run = name==='Reset' ? ()=>{} : name==='Rust' ? ()=>fn(base,size,rows)
                : base ? ()=>fn(base,rows) : ()=>fn(rows)
      const wanted = name==='Reset'?source:answer
      calls[name] = count=>{
        const start = performance.now()
        for (let i=0;i<count;i++) {
          dst.set(source)
          if (run()===-1) throw Error('Peer rejected valid extent')
        }
        const elapsed = performance.now()-start
        for (let i=0;i<dst.length;i++) {
          if (dst[i]!==wanted[i]) throw Error(name+' '+key+' byte '+i+' got '+dst[i]+' expected '+wanted[i])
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
    let hash = 2166136261
    for (const value of answer) hash = Math.imul(hash^value,16777619)
    results[key] = {samples,hash:hash>>>0,checkedBytes:source.length*creation.length*(orders.length+2)}
  }
  return {creation,results}
}

if (typeof process !== 'undefined') {
  const payload = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
  measure(payload).then(result=>console.log(JSON.stringify(result)))
}
