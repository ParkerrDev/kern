// A fixed-width input and every individual result are shared by all methods.
// Setup, correctness checks and reset run outside each timed loop.
async function measure({modules, library, previous, chunks, rust, labels, rounds, count, reverse}) {
  const {loadKernChunks} = await import(chunks)
  const bytes = key => Uint8Array.from(atob(modules[key]), ch => ch.charCodeAt(0))
  const apps = {}
  for (const name of Object.keys(modules)) {
    if (name === 'Chunks') continue
    const {instance} = await WebAssembly.instantiate(bytes(name))
    const methods = Object.keys(rust).map(k => [k, instance.exports[name === 'Rust' ? rust[k] : k]])
    apps[name] = Object.fromEntries(methods)
  }
  for (const [name,url] of [['Kern SDK',library],['SDK a5f7827',previous]]) {
    const {loadKernLibrary} = await import(url)
    const checked = await loadKernLibrary(bytes('Kern'))
    apps[name] = {push:checked.bind('push',1), recent:checked.bind('recent',1), reset:checked.bind('reset',0)}
  }
  const stream = await loadKernChunks(bytes('Chunks'))
  const ring = new BigInt64Array(64)
  let cursor = 0, total = 0n
  apps.JavaScript = {
    push(x) {
      if (x < 0n || x > 65535n) return -1n
      total = total - ring[cursor] + x
      ring[cursor] = x
      cursor = (cursor + 1) % 64
      return total
    },
    recent(age) {
      if (age < 0n || age >= 64n) return -1n
      return ring[(cursor + 63 - Number(age)) % 64]
    },
    reset() {
      ring.fill(0n)
      cursor = 0
      total = 0n
      return 0n
    },
  }
  const input = new BigInt64Array(count), output = new BigInt64Array(count)
  const expected = new BigInt64Array(count), history = []
  let seed = 0x154a7
  function random() {
    seed ^= seed<<13
    seed ^= seed>>>17
    seed ^= seed<<5
    return seed>>>0
  }
  const extremes = [-1n,65536n,-(1n<<63n),(1n<<63n)-1n,0n,65535n]
  for (let i=0;i<count;i++) {
    const x = i%97 < extremes.length ? extremes[i%97] : BigInt(random()&65535)
    input[i] = x
    if (x < 0n || x > 65535n) {
      expected[i] = -1n
      continue
    }
    history.push(Number(x))
    if (history.length > 64) history.shift()
    expected[i] = BigInt(history.reduce((sum,n)=>sum+n,0))
  }
  for (const [name,api] of Object.entries(apps)) {
    if (api.recent(0n) !== 0n || api.recent(-1n) !== -1n || api.recent(64n) !== -1n ||
        api.push(1n) !== 1n || api.recent(0n) !== 1n || api.reset() !== 0n || api.recent(0n) !== 0n) {
      throw Error(name+' initial state')
    }
  }
  function direct(push) {
    for (let i=0;i<count;i++) output[i] = push(input[i])
  }
  function convert(session, width) {
    const part = new Uint8Array(width*8), view = new DataView(part.buffer)
    for (let i=0;i<count;i+=width) {
      for (let j=0;j<width;j++) view.setBigInt64(j*8,input[i+j],true)
      const {status, output:bytes} = session.push(part)
      if (status || bytes.length !== part.length) throw Error('Bad step')
      const result = new DataView(bytes.buffer,bytes.byteOffset,bytes.length)
      for (let j=0;j<width;j++) output[i+j] = result.getBigInt64(j*8,true)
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
      output.fill(-2n)
      const api = apps[name], width = name === 'Batched' ? 8192 : 1
      const session = api ? null : stream.open({chunkSize:width*8,outputLimit:width*8})
      if (api && api.reset() !== 0n) throw Error(name+' reset')
      const start = performance.now()
      if (api) direct(api.push)
      else convert(session,width)
      const elapsed = performance.now()-start
      if (api) {
        for (let i=0;i<64;i++) {
          if (api.recent(BigInt(i)) !== BigInt(history[63-i])) throw Error(name+' history')
        }
      } else {
        const end = session.finish()
        if (end.status || end.output.length) throw Error(name+' EOF')
      }
      for (let i=0;i<count;i++) {
        if (output[i] !== expected[i]) throw Error(name+' event '+i)
      }
      if (round>=0) samples[name].push(elapsed)
    }
  }
  return {count, order, samples, verified:count*labels.length*(rounds+3)}
}

if (typeof process !== 'undefined') {
  measure(JSON.parse(require('node:fs').readFileSync(0,'utf8'))).then(r=>console.log(JSON.stringify(r)))
}
