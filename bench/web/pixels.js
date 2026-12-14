// All implementations write packed RGBA into resident, host-owned memory.
// Time the entry call and the frame computation. Check every pixel outside it.
async function measure({files,labels,peers,rust,width,height,passes,rounds,reverse}) {
  const count = width*height
  const capacity = 384000
  if (count > capacity) throw Error('Unexpected frame capacity')
  const runners = new Map()
  for (const [name,raw] of Object.entries(files)) {
    const module = new WebAssembly.Module(Uint8Array.from(atob(raw), c=>c.charCodeAt(0)))
    if (WebAssembly.Module.imports(module).length) throw Error('Unexpected host dependency')
    const api = new WebAssembly.Instance(module).exports
    const peer = peers.includes(name)
    const previous = api.memory.grow(Math.ceil(capacity*4/65536) - (peer ? 0 : 1))
    const base = peer ? previous*65536 : 0
    const output = new Uint32Array(api.memory.buffer,base,capacity)
    const entry = typeof rust === 'string' ? (name === 'Rust' ? rust : 'frame') : (rust[name] ?? 'frame')
    const frame = api[entry]
    const run = peer ? (w,h,x,y,t)=>frame(base,w,h,x,y,t) : api.render
    runners.set(name,{output,run,peer})
  }
  const expected = new Uint32Array(capacity)
  function reference(w,h,x0,y0,t) {
    const clamp = v=>Math.max(0,Math.min(1023,Number(v)))
    const cx = clamp(x0), cy = clamp(y0), phase = clamp(t)
    const ring = v=>Math.max(0,4-Math.abs(v-32*Math.round(v/32)))
    expected.fill(0xdeadbeef)
    for (let y=0;y<h;y++) {
      const v = clamp(y)
      for (let x=0;x<w;x++) {
        const u = clamp(x)
        const p = Math.floor(((u-cx)**2+(v-cy)**2)/512)+phase
        const q = Math.floor(((u-260)**2+(v-175)**2)/768)-phase
        expected[y*w+x] = 4278979851+859671*Math.min(8,2*ring(p)+ring(q))
      }
    }
  }
  function check(name,output) {
    for (let i=0;i<capacity;i++) {
      if (output[i] !== expected[i]) throw Error(name+' wrong pixel '+i+': '+output[i]+' vs '+expected[i])
    }
  }
  // Include every tail, rows on both sides of the coordinate limit,
  // and uniforms that cannot be narrowed to signed 32-bit.
  for (const [w,h,x,y,t] of [
    [0,7,0n,0n,0n], [1,1,1n,1n,1n], [2,1051,-1n,500n,1024n],
    [3,16,0n,99n,2n], [4,7,4n,5n,6n], [1025,91,1023n,0n,1023n],
    [4,8,1n,2n,3n], [7,9,11n,3n,0n], [2048,8,1n,2n,3n], [2049,8,1n,2n,3n],
    [1535,250,500n,500n,511n], [2400,160,1033n,45n,600n],
    [958,400,170n,130n,333n], [959,400,-(1n<<63n),(1n<<63n)-1n,1n<<48n],
  ]) {
    reference(w,h,x,y,t)
    for (const [name,{run,output,peer}] of runners) {
      output.fill(0xdeadbeef)
      if (run(w,h,x,y,t) !== (peer ? 0 : undefined)) throw Error(name+' rejected frame')
      check(name,output)
    }
  }

  let seed = 0x431bb1, verified = 0
  const order = [], samples = Object.fromEntries(labels.map(key=>[key,[]]))
  for (let round=-3;round<rounds;round++) {
    const group = labels.slice()
    for (let k=group.length-1;k>0;k--) {
      seed ^= seed<<13
      seed ^= seed>>>17
      seed ^= seed<<5
      const j = (seed>>>0)%(k+1)
      ;[group[k],group[j]] = [group[j],group[k]]
    }
    if (reverse) group.reverse()
    if (round>=0) order.push(group)
    const n = round+3
    const x = BigInt(n*179%width), y = BigInt(n*137%height), t = BigInt(n*251%1024)
    reference(width,height,x,y,t)
    for (const name of group) {
      const {run,output,peer} = runners.get(name)
      output.fill(0xdeadbeef)
      let status
      const start = performance.now()
      for (let i=0;i<passes;i++) status = run(width,height,x,y,t)
      const elapsed = performance.now()-start
      if (status !== (peer ? 0 : undefined)) throw Error(name+' rejected frame')
      check(name,output)
      verified += count
      if (round>=0) samples[name].push(elapsed)
    }
  }
  return {width,height,count,passes,order,samples,verified}
}

if (typeof process !== 'undefined') {
  measure(JSON.parse(require('node:fs').readFileSync(0,'utf8'))).then(r=>console.log(JSON.stringify(r)))
}
