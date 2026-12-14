// The same runner is evaluated by Node and the requested browsers.
async function measure({ tasks, rounds, passes }) {
  let state = 0x4b65726e
  function next() {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0
    return state
  }
  function shuffle(values) {
    const order = [...values]
    for (let i = order.length - 1; i > 0; i--) {
      const j = next() % (i + 1)
      ;[order[i], order[j]] = [order[j], order[i]]
    }
    return order
  }
  async function load(encoded) {
    const bytes = Uint8Array.from(atob(encoded), s => s.charCodeAt(0))
    return (await WebAssembly.instantiate(bytes)).instance.exports
  }
  const reference = {
    clamp: x => x < 0n ? 0n : x > 100n ? 100n : x,
    median: (x,y,z) => [x,y,z].sort((a,b) => a < b ? -1 : a > b ? 1 : 0)[1],
    between: (x,y,z) => BigInt(x <= y && y <= z),
    quotient: x => x / 7n,
    remainder: x => x % 32n,
    mask: (a,b,m) => b ^ ((a ^ b) & m),
    ripples: (x,y,cx,cy,t) => {
      const [u,v,a,b,phase] = [x,y,cx,cy,t].map(n => Math.max(0, Math.min(1023, Number(n))))
      const light = p => Math.max(0, 4 - Math.min(p%32,32-p%32))
      const i = light(Math.floor(((u-a)**2+(v-b)**2)/512)+phase)
      const j = light(Math.floor(((u-260)**2+(v-175)**2)/768)+1024-phase)
      return BigInt(4278979851 + Math.min(8,2*i+j)*859671)
    },
  }
  const samples = {}
  const rows = 32768
  for (const [name, languages] of Object.entries(tasks)) {
    const oracle = reference[name]
    const arity = oracle.length
    const edges = [-(1n<<63n), (1n<<63n)-1n, -1n, 0n, 1n, 99n, 100n, 101n]
    const data = BigInt64Array.from({ length: arity * rows }, (_, i) => {
      if (i < 512 * arity) return edges[Math.floor(i / arity / (8 ** (i % arity))) % 8]
      if (name === 'ripples') {
        const n = Math.floor(i / arity)
        return BigInt([n % 960, Math.floor(n / 960), 620, 205, 33][i % arity])
      }
      if (i % 2) return BigInt((next() >>> 8) % 301 - 100)
      return (BigInt(next()) << 32n) | BigInt(next())
    })
    const correct = BigInt64Array.from({length: rows}, (_, i) =>
      oracle(...data.subarray(i*arity, (i+1)*arity)))
    const results = samples[name] = {}
    const runners = {}
    for (const [language, variant] of Object.entries(languages)) {
      const leaf = (await load(variant.original))[variant.export]
      const { run, ram } = await load(variant.driver)
      new BigInt64Array(ram.buffer).set(data)
      const actual = new BigInt64Array(ram.buffer, 1310720, rows)
      const verify = original => {
        for (let i = 0; i < rows; i++) {
          if (correct[i] !== actual[i] ||
              (original && correct[i] !== leaf(...data.subarray(i*arity,(i+1)*arity)))) {
            throw Error(`${name} ${language} failed row ${i}`)
          }
        }
      }
      run()
      verify(true)
      results[language] = { bytes: variant.bytes, sha256: variant.sha256, ms: [] }
      runners[language] = { run, verify }
    }
    const peers = Object.keys(runners)
    for (let round = -3; round < rounds; round++) {
      for (const language of shuffle(peers)) {
        const { run, verify } = runners[language]
        const start = performance.now()
        for (let n = 0; n < passes; n++) run()
        const elapsed = performance.now() - start
        if (round >= 0) results[language].ms.push(elapsed)
        verify(false)
      }
    }
  }
  return { rows, passes, rounds, samples }
}

if (typeof process !== 'undefined') {
  const data = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
  measure(data).then(result => console.log(JSON.stringify(result)))
}
