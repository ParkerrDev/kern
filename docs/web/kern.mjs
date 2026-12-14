// Use from a browser, a module worker, or Node. Cache the compiled
// module and instantiate it once per worker for independent memory.
export async function compileKern(source) {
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

  return {
    module, instance, arity,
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
      const buffer = reserve(Math.max(rows.length, count) * 8)
      new BigInt64Array(buffer).set(rows)
      map(count)
      return new BigInt64Array(buffer, 0, count).slice()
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

export async function createKernWorker(source) {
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
      worker.postMessage({ id, action, args })
      pending.set(id, { resolve, reject })
    })
  }
  try {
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
