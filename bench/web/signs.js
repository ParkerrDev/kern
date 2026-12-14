// Independent input, oracle, output and history checks for both widths.
// Only the dispatch loop runs inside the timer.
async function measure({files, rust, methods, labels, copies, count, rounds, reverse}) {
  const decode = text => Uint8Array.from(atob(text), c=>c.charCodeAt(0))
  let seed
  function random() {
    seed ^= seed<<13
    seed ^= seed>>>17
    seed ^= seed<<5
    return seed>>>0
  }
  function fixture(wide) {
    const ArrayType = wide ? BigInt64Array : Int32Array
    const cast = wide ? BigInt : Number
    const bytes = count*ArrayType.BYTES_PER_ELEMENT
    const pages = 2*bytes/65536
    const buffer = new WebAssembly.Memory({initial:pages, maximum:pages})
    const input = new ArrayType(buffer.buffer,0,count)
    const output = new ArrayType(buffer.buffer,bytes,count)
    const expected = new ArrayType(count), history = []
    const extremes = [-1,65536,wide ? -(1n<<63n) : -2147483648,wide ? (1n<<63n)-1n : 2147483647,0,65535]
    seed = 0x154a7
    for (let i=0;i<count;i++) {
      const x = i%97 < extremes.length ? extremes[i%97] : random()&65535
      input[i] = cast(x)
      if (x < 0 || x > 65535) {
        expected[i] = cast(-1)
        continue
      }
      history.push(Number(x))
      if (history.length > 64) history.shift()
      expected[i] = cast(history.reduce((sum,value)=>sum+value,0))
    }
    const got = new Int32Array(output.buffer,bytes,bytes/4)
    const want = new Int32Array(expected.buffer)
    function verify(name,api) {
      for (let i=0;i<got.length;i++) {
        if (got[i] !== want[i]) throw Error(name+' output word '+i)
      }
      for (let age=0;age<64;age++) {
        if (api.recent(cast(age)) !== cast(history[63-age])) throw Error(name+' history '+age)
      }
    }
    return {buffer,input,output,bytes,verify,cast}
  }
  const cases = {}
  for (const width of ['i32','i64']) {
    const f = fixture(width === 'i64')
    const modules = Object.fromEntries(Object.entries(files[width]).map(([name,bytes])=>
      [name,new WebAssembly.Module(decode(bytes))]))
    const apps = {}, names = Object.keys(copies)
    if (reverse) names.reverse()
    for (const name of names) {
      const key = copies[name]
      const api = new WebAssembly.Instance(modules[key]).exports
      apps[name] = Object.fromEntries(methods.map(m=>[m,api[key === 'Rust' ? rust[width][m] : m]]))
    }
    // Use distinct JS call sites, including for the duplicate instances.
    const {Kern:k,'3f69ee1':p,C:c,'C++':cpp,Zig:z,AssemblyScript:a,Rust:r,'Kern B':kb,'Old B':pb} = apps
    const fixed = width === 'i32' ? {
      Kern:x=>k.push(x),'3f69ee1':x=>p.push(x),C:x=>c.push(x),'C++':x=>cpp.push(x),Zig:x=>z.push(x),
      AssemblyScript:x=>a.push(x),Rust:x=>r.push(x),'Kern B':x=>kb.push(x),'Old B':x=>pb.push(x),
    } : {
      Kern:x=>k.push(x),'3f69ee1':x=>p.push(x),C:x=>c.push(x),'C++':x=>cpp.push(x),Zig:x=>z.push(x),
      AssemblyScript:x=>a.push(x),Rust:x=>r.push(x),'Kern B':x=>kb.push(x),'Old B':x=>pb.push(x),
    }
    for (const name of names) {
      const api = apps[name], host = {push:api.push,buffer:f.buffer}
      const driver = new WebAssembly.Instance(modules.loop,{host}).exports.run
      cases[width+' shared '+name] = {f,api,push:api.push}
      cases[width+' fixed '+name] = {f,api,push:fixed[name]}
      cases[width+' wasm '+name] = {f,api,driver}
    }
  }
  function words(push,input,output) {
    for (let i=0;i<count;i++) output[i] = push(input[i])
  }
  function numbers(push,input,output) {
    for (let i=0;i<count;i++) output[i] = push(input[i])
  }
  seed = 0x431bb1
  const order = [], samples = Object.fromEntries(labels.map(key=>[key,[]]))
  for (let round=-3;round<rounds;round++) {
    const group = labels.slice()
    for (let k=group.length-1;k>0;k--) {
      const j = random()%(k+1)
      ;[group[k],group[j]] = [group[j],group[k]]
    }
    if (reverse) group.reverse()
    if (round>=0) order.push(group)
    for (const name of group) {
      const {f,api,push,driver} = cases[name]
      const {output,input,cast,bytes} = f
      output.fill(cast(-2))
      if (api.reset() !== cast(0) || api.recent(cast(0)) !== cast(0) ||
          api.recent(cast(-1)) !== cast(-1) || api.recent(cast(64)) !== cast(-1)) throw Error(name+' reset')
      const start = performance.now()
      if (driver) driver(bytes)
      else if (cast === BigInt) words(push,input,output)
      else numbers(push,input,output)
      const elapsed = performance.now()-start
      f.verify(name,api)
      if (round>=0) samples[name].push(elapsed)
    }
  }
  return {count,order,samples,verified:count*labels.length*(rounds+3)}
}

if (typeof process !== 'undefined') {
  measure(JSON.parse(require('node:fs').readFileSync(0,'utf8'))).then(r=>console.log(JSON.stringify(r)))
}
