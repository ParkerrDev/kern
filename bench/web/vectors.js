// Only the single batch call is timed. Every input is staged immediately
// beforehand and every output bit is checked before reusing the memory.
async function measure({files, labels, rust, count, rounds, reverse}) {
  let seed
  function random() {
    seed ^= seed<<13
    seed ^= seed>>>17
    seed ^= seed<<5
    return seed>>>0
  }
  function fixture(Type, round) {
    const input = new Type(count*2), expected = new Type(count)
    const edges = [-0,0,NaN,-Infinity,Infinity,Number.MAX_VALUE,2**-149,Number.MIN_VALUE,2**-65,2**65]
    seed = 0x317659
    for (let i=0;i<count;i++) {
      const k = i%997
      input[2*i] = k < edges.length ? edges[k] : (random()|0)/65536
      input[2*i+1] = k < edges.length ? -0 : (random()|0)/65536
      const x = input[2*i], y = input[2*i+1]
      const value = Math.sqrt(round(round(x*x)+round(y*y)))
      expected[i] = Number.isNaN(value) ? NaN : value
    }
    // Force negative signaling NaNs and require a positive canonical result.
    const words = new Uint32Array(input.buffer), want = new Uint32Array(expected.buffer)
    if (Type === Float32Array) {
      words[4] = 0xff800123
      want[2] = 0x7fc00000
    } else {
      words[8] = 123
      words[9] = 0xfff00000
      want[4] = 0
      want[5] = 0x7ff80000
    }
    return { Type, input, want }
  }
  const f32 = fixture(Float32Array, Math.fround), f64 = fixture(Float64Array, x=>x)
  const cases = new Map()
  for (const [name,data] of Object.entries(files)) {
    const bytes = Uint8Array.from(atob(data), c=>c.charCodeAt(0))
    const {exports:api} = new WebAssembly.Instance(new WebAssembly.Module(bytes))
    const task = name.startsWith('Kern') || name === 'Guarded'
    const pages = f64.input.byteLength/65536
    const previous = api.memory.grow(task ? pages-1 : pages)
    const base = task ? 0 : previous*65536
    for (const [width,f] of [['32',f32],['64',f64]]) {
      const input = new f.Type(api.memory.buffer,base,2*count)
      const output = new Uint32Array(api.memory.buffer,base,f.want.length)
      const key = 'batch'+width
      const fn = api[task ? 'map.length'+width : rust[name]?.[key] ?? key]
      for (const n of [0,1,2,3,4,5,7,31,37]) {
        input.set(f.input.subarray(0,2*n))
        const status = task ? fn(n) : fn(base,n)
        if (status !== (task ? undefined : 0)) throw Error(name+' short batch')
        for (let i=0;i<n*input.BYTES_PER_ELEMENT/4;i++) {
          if (output[i] !== f.want[i]) throw Error(name+' tail '+n+' word '+i)
        }
      }
      const run = task ? ()=>fn(count) : ()=>fn(base,count)
      cases.set('f'+width+' '+name,{input,output,run,f,task})
    }
  }
  seed = 0x431bb1
  const order = [], samples = Object.fromEntries(labels.map(key=>[key,[]]))
  let verified = 0
  for (let round=-3;round<rounds;round++) {
    const group = labels.slice()
    for (let k=group.length-1;k>0;k--) {
      const j = random()%(k+1)
      ;[group[k],group[j]] = [group[j],group[k]]
    }
    if (reverse) group.reverse()
    if (round>=0) order.push(group)
    for (const name of group) {
      const {input,output,run,f,task} = cases.get(name)
      input.set(f.input)
      const start = performance.now()
      const result = run()
      const elapsed = performance.now()-start
      if (result !== (task ? undefined : 0)) throw Error(name+' rejected valid extent')
      for (let i=0;i<output.length;i++) {
        if (output[i] !== f.want[i]) throw Error(name+' word '+i+': '+output[i]+' vs '+f.want[i])
      }
      verified += count
      if (round>=0) samples[name].push(elapsed)
    }
  }
  return {count,order,samples,verified}
}

if (typeof process !== 'undefined') {
  measure(JSON.parse(require('node:fs').readFileSync(0,'utf8'))).then(r=>console.log(JSON.stringify(r)))
}
