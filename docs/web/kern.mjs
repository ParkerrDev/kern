// (module (func (result v128) i64.const 0 i64x2.splat))
export function supportsKernSIMD() {
  return WebAssembly.validate(Uint8Array.of(
    0,97,115,109,1,0,0,0, 1,5,1,96,0,1,123, 3,2,1,0, 10,8,1,6,0,66,0,253,18,11
  ))
}

// Probe the relaxed swizzle used by the compiler without fetching a module.
export function supportsKernRelaxedSIMD() {
  return WebAssembly.validate(Uint8Array.of(
    0,97,115,109,1,0,0,0, 1,5,1,96,0,1,123, 3,2,1,0,
    10,15,1,13,0,66,0,253,18,66,0,253,18,253,128,2,11
  ))
}

// Use from a browser, a module worker, or Node. Cache the compiled
// module and keep mutable instance memory local to the caller.
export async function compileKern(source) {
  if (source && typeof source === 'object' && ('scalar' in source || 'simd' in source || 'relaxed' in source)) {
    if (source.scalar == null || source.simd == null) {
      throw new TypeError('Expected both scalar and SIMD module sources')
    }
    if (source.relaxed != null && supportsKernRelaxedSIMD()) source = source.relaxed
    else source = supportsKernSIMD() ? source.simd : source.scalar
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

function reserve(memory, bytes) {
  if (bytes > 32767 * 65536) throw new RangeError('Batch exceeds Wasm memory limit')
  const extra = bytes - memory.buffer.byteLength
  if (extra > 0) memory.grow(Math.ceil(extra / 65536))
  return memory.buffer
}

// Take a plain view up front. Subclass accessors and slice hooks must not
// run between rows of a stateful call or redirect the final write.
const typed = Object.getPrototypeOf(Int32Array.prototype)
function viewOf(Type, array) {
  if (!(array instanceof Type) || Reflect.get(typed, Symbol.toStringTag, array) !== Type.name) {
    throw new TypeError(`Expected ${Type.name}`)
  }
  typed.values.call(array) // Reject detached or out-of-bounds views, even for zero rows.
  return new Type(Reflect.get(typed, 'buffer', array), Reflect.get(typed, 'byteOffset', array),
    Reflect.get(typed, 'length', array))
}

function checkRows(rows, count, arity) {
  if (!Number.isSafeInteger(count) || count < 0 || rows.length !== arity * count) {
    throw new TypeError(`Expected complete rows of width ${arity}`)
  }
  if (Math.max(1, arity) * count * rows.BYTES_PER_ELEMENT > 32767 * 65536) {
    throw new RangeError('Batch exceeds Wasm memory limit')
  }
}

// Take ownership of a full input buffer before posting any rows. A copy
// snapshots only the requested view, including views backed by shared memory.
export function workerRows(Type, input, count, arity, transfer) {
  const rows = viewOf(Type, input)
  if (count === undefined) count = arity ? rows.length / arity : 0
  checkRows(rows, count, arity)
  if (transfer && (!(rows.buffer instanceof ArrayBuffer) || rows.byteLength !== rows.buffer.byteLength)) {
    throw new TypeError('Transfer requires a complete ArrayBuffer')
  }
  return [transfer ? rows : new Type(rows), count]
}

// A worker may overwrite a transferred unary input. Until every row
// succeeds no caller can see any writes, including on a late fault.
export function mapWorkerRows(batch, arity, rows, count) {
  checkRows(rows, count, arity)
  if (arity !== 1) return batch.map(rows, count)
  if (rows.byteLength <= 512 * 1024) return batch.mapInto(rows, rows)
  return mapBlocks(batch.prepareMap, rows, 1, rows, batch.preservesInput)
}

function mapBlocks(prepareMap, rows, arity, result, preservesInput) {
  const Type = rows.constructor
  const width = Type.BYTES_PER_ELEMENT
  const stride = Math.max(1, arity + Number(preservesInput)) * width
  const count = result.length
  const size = Math.floor(128 * 1024 / stride)
  const full = prepareMap(size)
  const tail = count % size ? prepareMap(count % size) : full
  for (let start = 0; start < count; start += size) {
    const part = start + size <= count ? full : tail
    const offset = rows.byteOffset + start * arity * width
    part.input.set(new Type(rows.buffer, offset, part.input.length))
    result.set(part.run(), start)
  }
  return result
}

// Shared by main and named library exports. A prepared batch always owns
// the full scratch range. Only independent results can use smaller blocks.
export function createKernMap(memory, run, arity, Type, preservesInput = false) {
  const width = Type.BYTES_PER_ELEMENT
  const stride = Math.max(1, arity + Number(preservesInput)) * width

  function prepareMap(count) {
    if (!memory || typeof run !== 'function') throw new TypeError('Build with --batch to map rows')
    if (!Number.isSafeInteger(count) || count < 0) throw new RangeError('Invalid Kern row count')
    const buffer = reserve(memory, count * stride)
    const input = new Type(buffer, 0, arity * count)
    const output = new Type(buffer, preservesInput ? input.byteLength : 0, count)
    return {
      input,
      run() {
        if (memory.buffer !== buffer) throw new Error('Memory grew, call prepareMap again')
        run(count)
        return output
      },
    }
  }

  // Reserving separate output can grow memory and detach an input view
  // into this instance. Snapshot that view before the call to reserve.
  function stage(rows, count) {
    if (rows.buffer === memory?.buffer && count * stride > rows.buffer.byteLength) {
      rows = new Type(rows)
    }
    const batch = prepareMap(count)
    batch.input.set(rows)
    return batch
  }

  function map(input, count) {
    const rows = viewOf(Type, input)
    if (count === undefined) count = arity ? rows.length / arity : 0
    checkRows(rows, count, arity)
    // Snapshot shared input and scratch aliases before the first row.
    if (count * stride <= 512 * 1024 || !(rows.buffer instanceof ArrayBuffer) ||
        rows.buffer === memory?.buffer) {
      return stage(rows, count).run().slice()
    }
    return mapBlocks(prepareMap, rows, arity, new Type(count), preservesInput)
  }

  function mapInto(input, destination) {
    const rows = viewOf(Type, input)
    const output = viewOf(Type, destination)
    checkRows(rows, output.length, arity)
    if (output.buffer === memory?.buffer) throw new TypeError('Destination aliases Wasm scratch')
    const batch = stage(rows, output.length)
    // Publish only after every row succeeds, including for overlapping views.
    output.set(batch.run())
    return destination
  }

  return { prepareMap, map, mapInto, preservesInput }
}

function frameSize(available, width, height) {
  if (!available) throw new TypeError('Rendering needs --batch and at least two arguments')
  if (!Number.isSafeInteger(width) || !Number.isSafeInteger(height) || width < 1 || height < 1) {
    throw new RangeError('Expected positive integer dimensions')
  }
  const size = width * height * 4
  if (size > 32767 * 65536) throw new RangeError('Frame exceeds Wasm memory limit')
  return size
}

export async function loadKern(source) {
  const module = await compileKern(source)
  const instance = await WebAssembly.instantiate(module)
  const { main, map, render, memory, 'map-out': separate } = instance.exports
  if (typeof main !== 'function') throw new TypeError('Missing Kern main export')
  const arity = main.length
  const canRender = typeof render === 'function'

  return {
    module, instance, arity, ...createKernMap(memory, separate ?? map, arity, BigInt64Array, !!separate),
    run(...args) {
      return main(...argumentsOf(args, arity))
    },
    // One borrowed view for repeated draws. The caller can also keep a single ImageData.
    prepareRender(width, height) {
      const size = frameSize(canRender, width, height)
      const buffer = reserve(memory, size)
      const pixels = new Uint8ClampedArray(buffer, 0, size)
      return {
        width, height, pixels,
        run(...uniforms) {
          const args = argumentsOf(uniforms, arity - 2)
          if (memory.buffer !== buffer) throw new Error('Memory grew, call prepareRender again')
          render(width, height, ...args)
          return pixels
        },
      }
    },
    // Borrowed RGBA8 bytes. Copy with slice() to keep a frame.
    render(width, height, ...uniforms) {
      const size = frameSize(canRender, width, height)
      const args = argumentsOf(uniforms, arity - 2)
      const buffer = reserve(memory, size)
      render(width, height, ...args)
      return new Uint8ClampedArray(buffer, 0, size)
    },
  }
}

const maxBytes = 512 * 1024 * 1024
const defaultOutput = 64 * 1024 * 1024

function limits({ inputLimit = maxBytes, outputLimit = defaultOutput } = {}) {
  for (const size of [inputLimit, outputLimit]) {
    if (!Number.isSafeInteger(size) || size < 0 || size > maxBytes) {
      throw new RangeError('Stream limit must be an integer from 0 to 512 MiB')
    }
  }
  return { inputLimit, outputLimit }
}

function checkChunk(bytes, remaining) {
  if (!(bytes instanceof Uint8Array)) throw new TypeError('Expected Uint8Array input')
  if (bytes.byteLength > remaining) throw new RangeError('Kern input limit exceeded')
}

function publish({ run, memory, inputOffset }, length, limit) {
  let count
  try {
    count = run(BigInt(length), BigInt(limit))
  } catch (error) {
    if (!(error instanceof WebAssembly.RuntimeError)) throw error
    return { status: 2, fault: true, output: new Uint8Array() }
  }
  if (typeof count !== 'bigint' || count < -255n || count > BigInt(limit)) {
    throw new TypeError('Invalid Kern stream result')
  }
  if (count < 0n) return { status: Number(-count), fault: false, output: new Uint8Array() }
  const output = new Uint8Array(memory.buffer, inputOffset.value + length, Number(count))
  return { status: 0, fault: false, output: output.slice() }
}

// Every transaction gets private Wasm memory. Grow it as chunks arrive,
// reacquiring the view each time. Only finish() can publish output.
function transaction(module, { inputLimit, outputLimit }, expected = 0) {
  let task = new WebAssembly.Instance(module).exports
  const base = task.inputOffset.value
  if (!Number.isSafeInteger(base) || base < 80 || base > maxBytes || task.run.length !== 2) {
    throw new TypeError('Invalid Kern stream interface')
  }
  let length = 0
  function reserve(bytes) {
    const memory = task.memory
    const extra = Math.ceil((base + bytes + outputLimit - memory.buffer.byteLength) / 65536)
    if (extra > 0) memory.grow(extra)
    return memory.buffer
  }
  if (expected) reserve(expected)
  return {
    write(chunk) {
      if (!task) throw new Error('Kern input closed')
      try {
        checkChunk(chunk, inputLimit - length)
        const end = length + chunk.byteLength
        new Uint8Array(reserve(end), base + length, chunk.byteLength).set(chunk)
        length = end
      } catch (error) {
        task = null
        throw error
      }
    },
    finish() {
      if (!task) throw new Error('Kern input closed')
      try {
        if (!length) reserve(0)
        return publish(task, length, outputLimit)
      } finally {
        task = null
      }
    },
    abort() { task = null },
  }
}

// Read at most one chunk ahead of the writer. Cancel the source on
// failure without waiting on a potentially stalled producer's cleanup.
async function readStream(input, options, begin, workerSignal) {
  const bounds = limits(options)
  const signals = [options?.signal, workerSignal].filter(s => s !== undefined)
  for (const signal of signals) {
    if (!(signal instanceof AbortSignal)) throw new TypeError('Expected an AbortSignal')
    signal.throwIfAborted()
  }
  const blob = input instanceof Blob
  if (blob && input.size > bounds.inputLimit) throw new RangeError('Kern input limit exceeded')
  const reader = (blob ? input.stream() : input).getReader()
  function cancel(reason) { reader.cancel(reason).catch(() => {}) }
  function interrupt(event) { cancel(event.target.reason) }
  for (const signal of signals) signal.addEventListener('abort', interrupt, { once: true })
  let writer, received = 0
  try {
    writer = await begin(bounds, blob ? input.size : 0)
    for (;;) {
      for (const signal of signals) signal.throwIfAborted()
      const { done, value } = await reader.read()
      for (const signal of signals) signal.throwIfAborted()
      if (done) return await writer.finish()
      checkChunk(value, bounds.inputLimit - received)
      received += value.byteLength
      if (value.byteLength) await writer.write(value)
    }
  } catch (error) {
    cancel(error)
    writer?.abort()
    throw error
  } finally {
    for (const signal of signals) signal.removeEventListener('abort', interrupt)
    reader.releaseLock()
  }
}

export async function loadKernStream(source) {
  const module = await compileKern(source)
  const exports = new Map(WebAssembly.Module.exports(module).map(x => [x.name, x.kind]))
  if (exports.get('run') !== 'function' || exports.get('memory') !== 'memory' ||
      exports.get('inputOffset') !== 'global' || WebAssembly.Module.imports(module).length) {
    throw new TypeError('Expected a Kern --io --stream module')
  }
  const begin = options => transaction(module, limits(options))
  return {
    module, begin,
    run(input, outputLimit) {
      checkChunk(input, maxBytes)
      const writer = begin({ outputLimit })
      writer.write(input)
      return writer.finish()
    },
    runStream: (input, options) => readStream(input, options,
      (bounds, length) => transaction(module, bounds, length)),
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
  const lifetime = new AbortController()
  function close(reason = new Error('Kern worker closed')) {
    if (lifetime.signal.aborted) return
    lifetime.abort(reason)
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
  let seq = 0
  function call(action, args, transfer = []) {
    return new Promise((resolve, reject) => {
      lifetime.signal.throwIfAborted()
      const id = ++seq
      worker.postMessage({ id, action, args }, transfer)
      pending.set(id, { resolve, reject })
    })
  }
  try {
    if (stream) {
      await call('loadStream', [module])
      return streamWorker(call, close, lifetime.signal)
    }
    const arity = await call('load', [module])
    const canRender = WebAssembly.Module.exports(module).some(e => e.kind === 'function' && e.name === 'render')
    return { arity, close,
      run: (...args) => call('run', args),
      map: (...args) => call('map', args),
      async mapTransferred(input, count) {
        const args = workerRows(BigInt64Array, input, count, arity, true)
        return call('mapTransferred', args, [args[0].buffer])
      },
      render: (...args) => call('render', args),
      async renderTransferred(pixels, width, height, ...uniforms) {
        const size = frameSize(canRender, width, height)
        const values = argumentsOf(uniforms, arity - 2)
        const output = viewOf(Uint8ClampedArray, pixels)
        if (!(output.buffer instanceof ArrayBuffer) || output.byteLength !== size ||
            output.buffer.byteLength !== size) {
          throw new TypeError('Transfer requires one complete RGBA frame buffer')
        }
        return call('renderTransferred', [output, width, height, ...values], [output.buffer])
      },
      renderBitmap: (...args) => call('renderBitmap', args),
    }
  } catch (error) {
    close()
    throw error
  }
}

function streamWorker(call, close, signal) {
  let localBlobs = true
  // A structured clone of a subarray would also copy every unrelated
  // byte in its backing store. Transfer a private exact copy instead.
  function send(action, bytes, arg) {
    if (bytes.byteLength !== bytes.buffer.byteLength || !(bytes.buffer instanceof ArrayBuffer)) {
      const copy = new Uint8Array(bytes)
      return call(action, [copy, arg], [copy.buffer])
    }
    return call(action, [bytes, arg])
  }
  async function begin(bounds) {
    const token = await call('begin', [bounds])
    return {
      write: chunk => send('write', chunk, token),
      finish: () => call('finish', [token]),
      abort() { call('abort', [token]).catch(() => {}) },
    }
  }
  return {
    close,
    async run(input, outputLimit) {
      checkChunk(input, maxBytes)
      return send('stream', input, limits({ outputLimit }).outputLimit)
    },
    async runTransferred(input, outputLimit) {
      checkChunk(input, maxBytes)
      if (!(input.buffer instanceof ArrayBuffer) || input.byteLength !== input.buffer.byteLength) {
        throw new TypeError('Transfer requires a complete ArrayBuffer')
      }
      return call('stream', [input, limits({ outputLimit }).outputLimit], [input.buffer])
    },
    async runStream(input, options) {
      // Send an immutable file once so the worker can read it locally.
      // Keep the reader here when the caller needs to cancel collection.
      if (localBlobs && input instanceof Blob && options?.signal === undefined) {
        const bounds = limits(options)
        if (input.size > bounds.inputLimit) throw new RangeError('Kern input limit exceeded')
        const result = await call('blob', [input, bounds])
        if (result !== null) return result
        localBlobs = false
      }
      return readStream(input, options, begin, signal)
    },
  }
}
