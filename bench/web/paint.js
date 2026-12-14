// Use the public SDK on every invocation. Browser timings include
// worker messaging and output transfer. Node calls the module directly.
async function measure({ programs, rounds }) {
  const browser = typeof window !== 'undefined'
  const { loadKernStream, createKernStreamWorker } = await import('../../docs/web/kern.mjs')
  const decode = text => Uint8Array.from(atob(text), c => c.charCodeAt(0))
  async function hash(bytes) {
    const digest = await crypto.subtle.digest('SHA-256', bytes)
    return Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, '0')).join('')
  }
  async function verify(test, result) {
    const { name, limit, sha256 } = test
    const { status, output, fault } = result
    if (fault || !(output instanceof Uint8Array) ||
        (sha256 ? status !== 0 || output.length !== limit || await hash(output) !== sha256
                : status !== 64 || output.length !== 0)) {
      throw new Error(`${name} failed, status ${status}, fault ${fault}, length ${output.length}`)
    }
  }
  let checks = 0, rejects = 0, bytes = 0
  const samples = {}, storage = {}
  for (const [name, { wasm, tests }] of Object.entries(programs)) {
    const module = await WebAssembly.compile(decode(wasm))
    storage[name] = new WebAssembly.Instance(module).exports.inputOffset.value
    const task = browser ? await createKernStreamWorker(module) : await loadKernStream(module)
    try {
      const measured = []
      for (const test of tests) {
        test.input = decode(test.packet)
        if (test.tail) {
          const full = new Uint8Array(test.input.length + (1 << 24) + 128)
          full.set(test.input)
          full.set(decode(test.tail), full.length - 132)
          test.input = full
        }
        const result = await task.run(test.input, test.limit)
        await verify(test, result)
        checks++
        if (result.status) rejects++
        bytes += result.output.length
        if (['mark', 'transforms', 'blur', 'images', 'backdrop'].includes(test.name)) {
          measured.push(test)
          samples[test.name] = []
        }
      }
      if (name === 'paint' && measured.length !== 5) throw new Error('Missing demo scenes')
      for (let i = -3; i < rounds; i++) {
        for (const test of measured) {
          const start = performance.now()
          const result = await task.run(test.input, test.limit)
          const elapsed = performance.now() - start
          await verify(test, result)
          if (i >= 0) samples[test.name].push(elapsed)
        }
        if (measured.length) measured.push(measured.shift())
      }
      if (browser) {
        const invalid = await task.run('bad input').then(() => false, () => true)
        if (!invalid) throw new Error('Invalid stream input accepted')
        await verify(tests[0], await task.run(tests[0].input, tests[0].limit))
      }
    } finally {
      if (browser) task.close()
    }
  }
  return { checks, rejects, bytes, storage, worker: browser, rounds, samples }
}

if (typeof process !== 'undefined') {
  const data = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
  measure(data).then(result => console.log(JSON.stringify(result)))
}
