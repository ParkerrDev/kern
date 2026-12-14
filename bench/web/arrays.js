// Time only calls that start and end outside Wasm. Every implementation
// gets the same ownership contract and the same ordered signed inputs.
async function measure({files, library, previous, labels, count, rounds, reverse, rust}) {
  const current = await import(library)
  const old = await import(previous)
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
    const original = new Type(count), expected = new Type(count), history = []
    const edges = [-1,65536,wide ? -(1n<<63n) : -2147483648,wide ? (1n<<63n)-1n : 2147483647,0,65535]
    seed = 0x154a7
    for (let i=0;i<count;i++) {
      const x = i%97 < edges.length ? edges[i%97] : random()&65535
      original[i] = cast(x)
      if (x < 0 || x > 65535) {
        expected[i] = cast(-1)
        continue
      }
      history.push(Number(x))
      if (history.length > 64) history.shift()
      expected[i] = cast(history.reduce((sum,value)=>sum+value,0))
    }
    const input = original.slice()
    const before = new Int32Array(original.buffer), after = new Int32Array(input.buffer)
    const want = new Int32Array(expected.buffer), seen = new WeakSet()
    function verify(name,api,output,destination) {
      if (!(output instanceof Type) || output.length !== count || output.buffer === api.memory.buffer ||
          output.buffer === input.buffer || (destination ? output !== destination : seen.has(output.buffer))) {
        throw Error(name+' ownership')
      }
      seen.add(output.buffer)
      const got = new Int32Array(output.buffer,output.byteOffset,want.length)
      for (let i=0;i<want.length;i++) {
        if (got[i] !== want[i] || before[i] !== after[i]) throw Error(name+' word '+i)
      }
      for (let age=0;age<64;age++) {
        if (api.recent(cast(age)) !== cast(history[63-age])) throw Error(name+' history '+age)
      }
    }
    return {Type,cast,input,verify}
  }
  function peer(module,symbols,{Type,input}) {
    const e = new WebAssembly.Instance(module).exports
    const api = {memory:e.memory,reset:e[symbols.reset ?? 'reset'],recent:e[symbols.recent ?? 'recent']}
    const batch = e[symbols.batch ?? 'batch']
    // Reserve a complete array above static storage for the Rust and Zig signatures.
    if (count !== 4194304) throw RangeError('Unexpected source-loop extent')
    const width = Type.BYTES_PER_ELEMENT
    const base = e.memory.grow(count*width/65536)*65536
    function compute(view) {
      if (batch(base,view.length) !== 0) throw Error('Source loop rejected valid extent')
      return view
    }
    function fresh() {
      const size = 128*1024/width
      const scratch = new Type(e.memory.buffer,base,size)
      const output = new Type(count)
      for (let i=0;i<count;i+=size) {
        scratch.set(new Type(input.buffer,i*width,size))
        output.set(compute(scratch),i)
      }
      return output
    }
    function reuse(destination) {
      const scratch = new Type(e.memory.buffer,base,count)
      scratch.set(input)
      destination.set(compute(scratch))
      return destination
    }
    return {api,fresh,reuse}
  }
  async function kern(module,sdk,{input,Type}) {
    const app = await sdk.loadKernLibrary(module)
    const map = (Type === Int32Array ? app.bindMapI32 : app.bindMap)('push',1)
    function copyInto(destination) {
      const batch = map.prepareMap(count)
      batch.input.set(input)
      destination.set(batch.run())
      return destination
    }
    return {api:app.instance.exports, fresh:()=>map.map(input),
            reuse:sdk === old ? copyInto : destination=>map.mapInto(input,destination)}
  }
  const cases = {}
  for (const [width,programs] of Object.entries(files)) {
    const f = fixture(width === 'i64')
    const modules = Object.fromEntries(Object.entries(programs).map(([name,bytes])=>
      [name,new WebAssembly.Module(Uint8Array.from(atob(bytes),c=>c.charCodeAt(0)))]))
    modules['Kern B'] = modules.Previous = modules.Kern
    const names = Object.keys(modules)
    if (reverse) names.reverse()
    for (const name of names) {
      const module = modules[name]
      const impl = module === modules.Kern ? await kern(module,name === 'Previous' ? old : current,f)
        : peer(module,name === 'Rust loop' ? rust[width] : {},f)
      const destination = new f.Type(count)
      cases[width+' fresh '+name] = {f,api:impl.api,run:impl.fresh}
      cases[width+' reuse '+name] = {f,api:impl.api,destination,run:impl.reuse}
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
      const {f,api,destination,run} = cases[name]
      if (api.reset() !== f.cast(0) || api.recent(f.cast(0)) !== f.cast(0)) throw Error(name+' reset')
      if (destination) destination.fill(f.cast(-2))
      const start = performance.now()
      const output = run(destination)
      const elapsed = performance.now()-start
      f.verify(name,api,output,destination)
      if (round>=0) samples[name].push(elapsed)
    }
  }
  return {count,order,samples,verified:count*labels.length*(rounds+3)}
}

if (typeof process !== 'undefined') {
  measure(JSON.parse(require('node:fs').readFileSync(0,'utf8'))).then(r=>console.log(JSON.stringify(r)))
}
