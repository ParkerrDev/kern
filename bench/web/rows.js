// A prepared sample times the Wasm loop on resident input. A copied
// sample starts with a typed array and ends with a new, owned result.
async function measure({files, library, labels, count, rounds, reverse, sourceLoops, rust}) {
  const {loadKernLibrary, supportsKernTaskBatches} = await import(library)
  if (!supportsKernTaskBatches()) throw Error('Two memories required')
  let seed
  function random() {
    seed ^= seed<<13
    seed ^= seed>>>17
    seed ^= seed<<5
    return seed>>>0
  }
  function fixture(wide) {
    const Type = wide ? BigInt64Array : Int32Array
    const cast = wide ? BigInt : Number
    const input = new Type(count), expected = new Type(count), history = []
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
    const want = new Int32Array(expected.buffer)
    function verify(name,api,output) {
      if (!(output instanceof Type) || output.length !== count) throw Error(name+' size')
      const got = new Int32Array(output.buffer, output.byteOffset, want.length)
      for (let i=0;i<want.length;i++) {
        if (got[i] !== want[i]) throw Error(name+' output word '+i)
      }
      for (let age=0;age<64;age++) {
        if (api.recent(cast(age)) !== cast(history[63-age])) throw Error(name+' history '+age)
      }
    }
    return {Type,cast,input,verify}
  }
  // In the source-loop comparison every program gets the same raw typed
  // array wrapper. Grow the single-memory peers past all static storage.
  function rawCases(module, width, name, f) {
    const exports = new WebAssembly.Instance(module).exports
    const symbols = name === 'Rust loop' ? rust[width] : {}
    const api = {memory:exports.memory, reset:exports[symbols.reset ?? 'reset'],
                 recent:exports[symbols.recent ?? 'recent']}
    const source = sourceLoops.includes(name)
    // Zig and Rust take references to a full fixed-size array.
    if (count > 4194304) throw RangeError('Batch exceeds the peer buffer')
    const pages = 4194304*f.Type.BYTES_PER_ELEMENT/65536
    const base = source ? api.memory.grow(pages)*65536 : 0
    if (!source) api.memory.grow(pages-1)
    const input = new f.Type(api.memory.buffer,base,count)
    const batch = source ? exports[symbols.batch ?? 'batch'] : exports['map.push']
    const invoke = source ? () => {
      if (batch(base,count) !== 0) throw Error(name+' rejected valid extent')
    } : () => batch(count)
    const prepared = {input,run() { invoke(); return input }}
    cases[width+' prepared '+name] = {f,api,prepared,run:prepared.run}
    cases[width+' copy '+name] = {f,api,run() {
      input.set(f.input)
      invoke()
      return input.slice()
    }}
  }
  const cases = {}
  for (const [width, programs] of Object.entries(files)) {
    const wide = width === 'i64'
    const f = fixture(wide)
    const modules = Object.fromEntries(Object.entries(programs).map(([key,bytes])=>
      [key,new WebAssembly.Module(Uint8Array.from(atob(bytes), c=>c.charCodeAt(0)))]))
    modules['Kern B'] = modules.Kern
    if (sourceLoops) modules['Old B'] = modules['206e386']
    const names = Object.keys(modules)
    if (reverse) names.reverse()
    for (const name of names) {
      if (sourceLoops) {
        rawCases(modules[name],width,name,f)
        continue
      }
      const app = await loadKernLibrary(modules[name])
      const api = app.instance.exports
      const batch = (wide ? app.bindMap : app.bindMapI32)('push',1)
      const prepared = batch.prepareMap(count)
      cases[width+' prepared '+name] = {f,api,prepared,run:prepared.run}
      cases[width+' copy '+name] = {f,api,run:()=>batch.map(f.input)}
      if (name === 'Kern') {
        const push = (wide ? app.bind : app.bindI32)('push',1)
        cases[width+' scalar'] = {f,api,run:()=>{
          const output = new f.Type(count)
          for (let i=0;i<count;i++) output[i] = push(f.input[i])
          return output
        }}
      }
    }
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
      const {f,api,prepared,run} = cases[name]
      if (api.reset() !== f.cast(0) || api.recent(f.cast(0)) !== f.cast(0)) throw Error(name+' reset')
      if (prepared) prepared.input.set(f.input)
      const start = performance.now()
      const output = run()
      const elapsed = performance.now()-start
      if ((output.buffer === api.memory.buffer) !== Boolean(prepared)) throw Error(name+' ownership')
      f.verify(name,api,output)
      if (round>=0) samples[name].push(elapsed)
    }
  }
  return {count,order,samples,verified:count*labels.length*(rounds+3)}
}

if (typeof process !== 'undefined') {
  measure(JSON.parse(require('node:fs').readFileSync(0,'utf8'))).then(r=>console.log(JSON.stringify(r)))
}
