// Every implementation carries state, produces owned output per step and
// flushes on EOF. Timed calls start with a fresh instance of a ready module.
async function measure({sdk, modules, labels, cases, rounds, reverse, fixtures}) {
  const {loadKernChunks} = await import(sdk)
  const block = 65536, empty = new Uint8Array()
  const bytes = text => Uint8Array.from(atob(text), c => c.charCodeAt(0))
  const programs = Object.fromEntries(Object.entries(modules).map(([k,v])=>[k,bytes(v)]))
  function js() {
    let pending = false
    const out = new Uint8Array(block + 1)
    return {
      memoryBytes:0,
      step(part) {
        let pos = 0
        if (pending && part[0] !== 10) out[pos++] = 13
        pending = part[part.length - 1] === 13
        const n = part.length - Number(pending)
        for (let i=0; i<n; i++) {
          if (part[i] !== 13 || part[i+1] !== 10) out[pos++] = part[i]
        }
        return out.slice(0,pos)
      },
    }
  }
  async function compile(name) {
    if (name === 'JavaScript') return js
    const module = await WebAssembly.compile(programs[name])
    if (WebAssembly.Module.exports(module).some(x=>x.name === 'step')) {
      const app = await loadKernChunks(module)
      return () => {
        const session = app.open({chunkSize:block, outputLimit:block+1})
        return {
          memoryBytes:session.memoryBytes,
          step(part) {
            const result = part.length ? session.push(part) : session.finish()
            if (result.status || result.fault) throw Error(name+' rejected a step')
            return result.output
          },
        }
      }
    }
    return () => {
      const raw = new WebAssembly.Instance(module).exports
      const convert = Object.values(raw).find(x=>typeof x === 'function')
      const mem = raw.memory
      // The peer link reserves 16 KiB of stack. The state byte, 64 KiB
      // input and 64 KiB + 1 output regions are disjoint and initially zero.
      const src = 32768, dst = src+block, state = src-1
      const pages = Math.ceil((dst+block+1-mem.buffer.byteLength)/block)
      if (pages>0) mem.grow(pages)
      const input = new Uint8Array(mem.buffer,src,block)
      const out = new Uint8Array(mem.buffer,dst,block+1)
      return {
        memoryBytes:mem.buffer.byteLength,
        step(part) {
          input.set(part)
          const n = convert(src,dst,part.length,state)
          if (n < 0 || n > part.length + 1) throw Error('Bad output size in '+name)
          return out.slice(0,n)
        },
      }
    }
  }
  const startup = {}, memory = {}, apps = {}, trials = {}
  const names = reverse ? labels.slice().reverse() : labels.slice()
  const first = bytes(fixtures.crlf.input).subarray(0,block)
  const firstResult = bytes(fixtures.crlf.first)
  let checks = 0, verified = 0, seed = 0x3617c3fd
  function shuffled() {
    const values = names.slice()
    for (let k=values.length-1; k>0; k--) {
      seed ^= seed<<13
      seed ^= seed>>>17
      seed ^= seed<<5
      const j = (seed>>>0)%(k+1)
      ;[values[k],values[j]] = [values[j],values[k]]
    }
    return values
  }
  function check(parts, expected, label) {
    let p = 0
    for (const part of parts) {
      if (!(part instanceof Uint8Array)) throw Error('Expected bytes from '+label)
      for (let j=0;j<part.length;j++,p++) {
        if (part[j] !== expected[p]) throw Error(label+' mismatch at '+p)
      }
    }
    if (p !== expected.length) throw Error(label+' truncated output at '+p)
    checks++
    verified += p
  }
  for (const name of names) {
    const start = performance.now()
    const open = await compile(name)
    const app = open()
    const result = [app.step(first), app.step(empty)]
    startup[name] = performance.now() - start
    check(result, firstResult, name)
    memory[name] = app.memoryBytes
    apps[name] = open
  }
  const parts = fixtures.edges.parts.map(bytes)
  const golden = bytes(fixtures.edges.output)
  for (const name of names) {
    const app = apps[name]()
    const output = parts.map(part=>app.step(part))
    check([...output,app.step(empty)],golden,name+' boundaries')
    check([apps[name]().step(empty)],empty,name+' empty')
  }
  const modes = Object.keys(cases)
  if (reverse) modes.reverse()
  for (const mode of modes) {
    const tile = bytes(fixtures[mode].input), answer = bytes(fixtures[mode].output)
    const repeats = cases[mode]*8
    if (tile.length !== block*2) throw Error('Wrong fixture size')
    const data = new Uint8Array(tile.length*repeats)
    const expected = new Uint8Array(answer.length*repeats)
    for (let i=0;i<repeats;i++) {
      data.set(tile,i*tile.length)
      expected.set(answer,i*answer.length)
    }
    const order = [], samples = Object.fromEntries(labels.map(n=>[n,[]]))
    for (let round=-3;round<rounds;round++) {
      const group = shuffled()
      if (round>=0) order.push(group)
      for (const name of group) {
        const open = apps[name], output = []
        const start = performance.now()
        const app = open()
        for (let i=0;i<data.length;i+=block) output.push(app.step(data.subarray(i,i+block)))
        output.push(app.step(empty))
        const ms = performance.now()-start
        if (app.memoryBytes !== memory[name]) throw Error('Linear memory changed')
        check(output,expected,name+' '+mode)
        if (round>=0) samples[name].push(ms)
      }
    }
    trials[mode] = {input:data.length, output:expected.length, order, samples}
  }
  return {startup, memory, checks, verified, cases:trials}
}

if (typeof process !== 'undefined') {
  measure(JSON.parse(require('node:fs').readFileSync(0,'utf8'))).then(r=>console.log(JSON.stringify(r)))
}
