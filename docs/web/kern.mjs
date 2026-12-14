// (module (func (result v128) i64.const 0 i64x2.splat))
export function supportsKernSIMD() {
  return WebAssembly.validate(Uint8Array.of(
    0,97,115,109,1,0,0,0, 1,5,1,96,0,1,123, 3,2,1,0, 10,8,1,6,0,66,0,253,18,11
  ))
}

// Use from a browser, a module worker, or Node. Cache the compiled
// module and keep mutable instance memory local to the caller.
export async function compileKern(source) {
  if (source && typeof source === 'object' && ('scalar' in source || 'simd' in source)) {
    if (source.scalar == null || source.simd == null) {
      throw new TypeError('Expected both scalar and SIMD module sources')
    }
    source = supportsKernSIMD() ? source.simd : source.scalar
  }
  if (source instanceof WebAssembly.Module) return source
  if (source instanceof ArrayBuffer || ArrayBuffer.isView(source)) {
    return WebAssembly.compile(source)
  }
  const response = source instanceof Response ? source : await fetch(source)
  if (!response.ok) throw new Error(`Kern module request failed (HTTP ${response.status})`)
  if (WebAssembly.compileStreaming && response.headers.get('Content-Type') === 'application/wasm') {
    return WebAssembly.compileStreaming(response)
  }
  return WebAssembly.compile(await response.arrayBuffer())
}

function word(x) {
  if (typeof x === 'bigint' && BigInt.asIntN(64, x) === x) return x
  if (Number.isSafeInteger(x)) return BigInt(x)
  throw new RangeError('Expected a signed 64-bit BigInt or a safe integer')
}

function argumentsOf(values, count) {
  if (values.length !== count) throw new TypeError(`Expected ${count} arguments`)
  return values.map(word)
}

export async function loadKern(source) {
  const module = await compileKern(source)
  const instance = await WebAssembly.instantiate(module)
  const { main, map, render, memory } = instance.exports
  if (typeof main !== 'function') throw new TypeError('Missing Kern main export')
  const arity = main.length

  function reserve(bytes) {
    if (bytes > 32767 * 65536) throw new RangeError('Batch exceeds Wasm memory limit')
    const extra = bytes - memory.buffer.byteLength
    if (extra > 0) memory.grow(Math.ceil(extra / 65536))
    return memory.buffer
  }

  function prepareMap(count) {
    if (!map) throw new TypeError('Build with --batch to map rows')
    if (!Number.isSafeInteger(count) || count < 0) throw new RangeError('Invalid row count')
    const buffer = reserve(Math.max(1, arity) * count * 8)
    const input = new BigInt64Array(buffer, 0, arity * count)
    const output = new BigInt64Array(buffer, 0, count)
    return {
      input,
      run() {
        if (memory.buffer !== buffer) throw new Error('Memory grew, call prepareMap again')
        map(count)
        return output
      },
    }
  }

  return {
    module, instance, arity, prepareMap,
    run(...args) {
      return main(...argumentsOf(args, arity))
    },
    // One row per invocation. Return an independent copy so later calls
    // and memory growth cannot change prior results.
    map(rows, count = arity ? rows.length / arity : 0) {
      if (!map) throw new TypeError('Build with --batch to map rows')
      if (!(rows instanceof BigInt64Array) || !Number.isSafeInteger(count) ||
          count < 0 || rows.length !== arity * count) {
        throw new TypeError(`Expected complete BigInt64Array rows of width ${arity}`)
      }
      const batch = prepareMap(count)
      batch.input.set(rows)
      return batch.run().slice()
    },
    // Borrowed RGBA8 bytes. Copy with slice() to keep a frame.
    render(width, height, ...uniforms) {
      if (!render) throw new TypeError('Rendering needs --batch and at least two arguments')
      if (![width, height].every(n => Number.isSafeInteger(n) && n > 0)) {
        throw new RangeError('Expected positive integer dimensions')
      }
      const args = argumentsOf(uniforms, arity - 2)
      const size = width * height * 4
      const buffer = reserve(size)
      render(width, height, ...args)
      return new Uint8ClampedArray(buffer, 0, size)
    },
  }
}

// A stream owns an instance for exactly one transaction. Copying only
// the published prefix keeps failed writes and private storage private.
export async function loadKernStream(source) {
  const module = await compileKern(source)
  const exports = new Map(WebAssembly.Module.exports(module).map(x => [x.name, x.kind]))
  if (exports.get('run') !== 'function' || exports.get('memory') !== 'memory' ||
      exports.get('inputOffset') !== 'global' || WebAssembly.Module.imports(module).length) {
    throw new TypeError('Expected a Kern --io --stream module')
  }
  return {
    module,
    run(input, outputLimit = 64 * 1024 * 1024) {
      if (!(input instanceof Uint8Array)) throw new TypeError('Expected Uint8Array input')
      const max = 512 * 1024 * 1024
      if (input.byteLength > max || !Number.isSafeInteger(outputLimit) ||
          outputLimit < 0 || outputLimit > max) {
        throw new RangeError('Stream limit must be an integer from 0 to 512 MiB')
      }
      const { run, memory, inputOffset } = new WebAssembly.Instance(module).exports
      const base = inputOffset.value
      if (!Number.isSafeInteger(base) || base < 80 || base > max || run.length !== 2) {
        throw new TypeError('Invalid Kern stream interface')
      }
      const start = base + input.byteLength
      const pages = Math.ceil((start + outputLimit) / 65536)
      const extra = pages - memory.buffer.byteLength / 65536
      if (extra > 0) memory.grow(extra)
      new Uint8Array(memory.buffer, base, input.byteLength).set(input)
      let count
      try {
        count = run(BigInt(input.byteLength), BigInt(outputLimit))
      } catch (error) {
        if (!(error instanceof WebAssembly.RuntimeError)) throw error
        return { status: 2, fault: true, output: new Uint8Array() }
      }
      if (typeof count !== 'bigint' || count < -255n || count > BigInt(outputLimit)) {
        throw new TypeError('Invalid Kern stream result')
      }
      if (count < 0n) return { status: Number(-count), fault: false, output: new Uint8Array() }
      return { status: 0, fault: false, output: new Uint8Array(memory.buffer, start, Number(count)).slice() }
    },
  }
}

export function createKernWorker(source) {
  return createWorker(source, false)
}

export function createKernStreamWorker(source) {
  return createWorker(source, true)
}

async function createWorker(source, stream) {
  const module = await compileKern(source)
  const worker = new Worker(new URL('worker.mjs', import.meta.url), { type: 'module' })
  const pending = new Map()
  let seq = 0, closed = false
  function close(reason = new Error('Kern worker closed')) {
    closed = true
    worker.terminate()
    for (const request of pending.values()) request.reject(reason)
    pending.clear()
  }
  worker.onerror = event => close(new Error(event.message || 'Kern worker failed'))
  worker.onmessageerror = () => close(new Error('Unreadable Kern worker reply'))
  worker.onmessage = ({ data: { id, result, error } }) => {
    const request = pending.get(id)
    if (!request) return
    pending.delete(id)
    if (error !== undefined) request.reject(new Error(error))
    else request.resolve(result)
  }
  function call(action, args) {
    return new Promise((resolve, reject) => {
      if (closed) throw new Error('Kern worker closed')
      const id = ++seq
      try {
        worker.postMessage({ id, action, args })
      } catch (error) {
        pending.delete(id)
        reject(error)
      }
      pending.set(id, { resolve, reject })
    })
  }
  try {
    if (stream) {
      await call('loadStream', [module])
      return { close, run: (...args) => call('stream', args) }
    }
    const arity = await call('load', [module])
    return { arity, close,
      run: (...args) => call('run', args),
      map: (...args) => call('map', args),
      render: (...args) => call('render', args),
    }
  } catch (error) {
    close()
    throw error
  }
}
