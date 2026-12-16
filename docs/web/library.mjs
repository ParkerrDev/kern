import { compileKern, createKernMap, workerRows } from './kern.mjs'

// (module (memory 0) (memory 0)). Only batched tasks need two memories.
export function supportsKernTaskBatches() {
  return WebAssembly.validate(Uint8Array.of(0,97,115,109,1,0,0,0, 5,5,2,0,0,0,0))
}

function word(value) {
  if (Number.isSafeInteger(value)) return BigInt(value)
  if (typeof value === 'bigint' && BigInt.asIntN(64, value) === value) return value
  throw new RangeError('Expected a signed 64-bit BigInt or a safe integer')
}

function u8(value) {
  if (Number.isInteger(value) && value >= 0 && value <= 255) return value
  throw new RangeError('Expected an unsigned byte Number')
}

function i32(value) {
  if (Number.isInteger(value) && value >= -2147483648 && value <= 2147483647) return value
  throw new RangeError('Expected a signed 32-bit integer Number')
}

function float(value) {
  if (typeof value !== 'number') throw new TypeError('Expected a floating-point Number')
  return value
}

const types = {
  '':  { Type: BigInt64Array, check: word },
  U8: { Type: Uint8Array, check: u8 },
  I32: { Type: Int32Array, check: i32 },
  F32: { Type: Float32Array, check: float },
  F64: { Type: Float64Array, check: float },
}

function signatures(module) {
  const kinds = new Map()
  for (const kind of ['U8', 'I32', 'F32', 'F64']) {
    for (const bytes of WebAssembly.Module.customSections(module, 'kern.' + kind.toLowerCase())) {
      const names = new TextDecoder('utf-8', {fatal:true}).decode(bytes)
      for (const name of names.split('\0')) {
        if (!name) continue
        if (kinds.has(name)) throw new TypeError('Duplicate Kern function signature')
        kinds.set(name, kind)
      }
    }
  }
  return kinds
}

function checkMethod(kinds, name, arity, kind, actual) {
  if (typeof name !== 'string' || name.startsWith('map.') || name.startsWith('map-out.') ||
      name === 'map' || name === 'map-out' || name === 'render' ||
      actual === undefined) throw new TypeError('Missing Kern function export')
  if (arity !== actual) throw new TypeError('Unexpected Kern function arity')
  if ((kinds.get(name) ?? '') !== kind) throw new TypeError('Unexpected Kern function type')
}

function bindings(scalar, batch) {
  return {
    bind: (name, arity) => scalar(name, arity, ''),
    bindU8: (name, arity) => scalar(name, arity, 'U8'),
    bindI32: (name, arity) => scalar(name, arity, 'I32'),
    bindF32: (name, arity) => scalar(name, arity, 'F32'),
    bindF64: (name, arity) => scalar(name, arity, 'F64'),
    bindMap: (name, arity) => batch(name, arity, ''),
    bindMapU8: (name, arity) => batch(name, arity, 'U8'),
    bindMapI32: (name, arity) => batch(name, arity, 'I32'),
    bindMapF32: (name, arity) => batch(name, arity, 'F32'),
    bindMapF64: (name, arity) => batch(name, arity, 'F64'),
  }
}

// Bind once so the name lookup and signature check stay outside hot loops.
// Only pass trusted Kern libraries. JS function length gives arity, not types.
export async function loadKernLibrary(source) {
  const module = await compileKern(source)
  const instance = await WebAssembly.instantiate(module)
  const api = instance.exports
  if (api.memory && !(api.main && (api.map || api['map-out'])) &&
      !Object.keys(api).some(k => k.startsWith('map.') || k.startsWith('map-out.'))) {
    throw new TypeError('Expected a Kern library')
  }

  const kinds = signatures(module)
  function lookup(name, arity, kind) {
    const fn = typeof name === 'string' && Object.hasOwn(api, name) ? api[name] : undefined
    checkMethod(kinds, name, arity, kind, typeof fn === 'function' ? fn.length : undefined)
    return fn
  }
  function scalar(name, arity, kind) {
    const fn = lookup(name, arity, kind)
    const { check } = types[kind]
    // Avoid allocating argument arrays in the common event and sample paths.
    if (arity === 1) return function (value) {
      if (arguments.length !== 1) throw new TypeError('Incorrect Kern argument count')
      return fn(check(value))
    }
    if (arity === 2) return function (x, y) {
      if (arguments.length !== 2) throw new TypeError('Incorrect Kern argument count')
      return fn(check(x), check(y))
    }
    return (...args) => {
      if (args.length !== arity) throw new TypeError('Incorrect Kern argument count')
      return fn(...args.map(check))
    }
  }
  function batch(name, arity, kind) {
    lookup(name, arity, kind)
    const memory = api.memory
    const suffix = name === 'main' ? '' : '.' + name
    const separate = api['map-out' + suffix]
    const run = separate ?? api['map' + suffix]
    if (!memory || typeof run !== 'function') throw new TypeError('Build with --batch to map rows')
    return createKernMap(memory, run, arity, types[kind].Type, !!separate)
  }
  // Stage the pixel coordinates and RGBA textures once. A scalar Metal
  // method can update uniforms between frames without touching these rows.
  function prepareImageFilter(name, ...images) {
    if (!images.length) throw new TypeError('Expected an RGBA image')
    const { width, height } = images[0]
    const count = width * height
    if (!Number.isSafeInteger(width) || !Number.isSafeInteger(height) ||
        width < 1 || height < 1 || !Number.isSafeInteger(count)) {
      throw new RangeError('Invalid image dimensions')
    }
    const method = batch(name, 2 + images.length, 'I32')
    if (!method.preservesInput) throw new TypeError('Image filters need --preserve-input')
    const textures = images.map(image => {
      const { data } = image
      if (!(data instanceof Uint8ClampedArray)) throw new TypeError('Expected RGBA8 pixels')
      if (image.width !== width || image.height !== height || data.length !== count * 4) {
        throw new RangeError('Image dimensions must match the RGBA data')
      }
      // An earlier frame may occupy the same scratch memory or detach on growth.
      const bytes = data.buffer === api.memory.buffer ? data.slice() : data
      return new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
    })
    const block = method.prepareMap(count)
    let dest = 0, offset = 0
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++, offset += 4) {
        block.input[dest++] = x
        block.input[dest++] = y
        for (let i = 0; i < textures.length; i++) {
          block.input[dest++] = textures[i].getInt32(offset, true)
        }
      }
    }
    let pixels
    return {
      width, height,
      run() {
        const out = block.run()
        return pixels ??= new Uint8ClampedArray(out.buffer, out.byteOffset, out.byteLength)
      },
    }
  }
  return { module, instance, prepareImageFilter, ...bindings(scalar, batch) }
}

async function startLibraryWorker() {
  const url = new URL('./library-worker.mjs', import.meta.url)
  if (typeof Worker === 'function') return new Worker(url, { type: 'module' })
  if (typeof process === 'undefined' || !process.versions?.node) {
    throw new Error('Kern requires module worker support')
  }
  const { Worker: NodeWorker } = await import('node:worker_threads')
  // File workers reject input type and V8 heap flags in execArgv.
  // Carry the parent's explicit old-space cap through the worker API.
  const resourceLimits = {}
  const execArgv = process.execArgv.filter((arg, i, args) => {
    if (arg === '--input-type' || arg.startsWith('--input-type=') || args[i-1] === '--input-type') return false
    const heap = /^--max[-_]old[-_]space[-_]size=(\d+)$/.exec(arg)
    if (!heap) return true
    resourceLimits.maxOldGenerationSizeMb = Number(heap[1])
    return false
  })
  return new NodeWorker(url, { execArgv, resourceLimits })
}

// One worker owns one library instance. Only the initial load is asynchronous
// on the worker, so subsequent messages observe all preceding state changes.
export async function createKernLibraryWorker(source) {
  const module = await compileKern(source)
  const kinds = signatures(module)
  const worker = await startLibraryWorker()
  const pending = new Map()
  let stopped, sequence = 0
  function close(reason = new Error('Kern library worker closed')) {
    if (stopped) return
    stopped = reason instanceof Error ? reason : new Error('Kern library worker closed')
    worker.terminate()
    for (const request of pending.values()) request.reject(stopped)
    pending.clear()
  }
  function receive({ id, result, error }) {
    const request = pending.get(id)
    if (!request) return
    pending.delete(id)
    if (!error) return request.resolve(result)
    const Kind = error.kind === 'trap' ? WebAssembly.RuntimeError :
      error.kind === 'range' ? RangeError : error.kind === 'type' ? TypeError : Error
    request.reject(new Kind(error.message))
  }
  const unreadable = () => close(new Error('Unreadable Kern library worker reply'))
  if (typeof worker.on === 'function') {
    worker.on('message', receive)
    worker.on('messageerror', unreadable)
    worker.on('error', close)
    worker.on('exit', () => close(new Error('Kern library worker exited')))
  } else {
    worker.onmessage = event => receive(event.data)
    worker.onmessageerror = unreadable
    worker.onerror = event => close(new Error(event.message || 'Kern library worker failed'))
  }
  function call(action, name, kind, args, transfer = []) {
    return new Promise((resolve, reject) => {
      if (stopped) throw stopped
      const id = ++sequence
      worker.postMessage({ id, action, name, kind, args }, transfer)
      pending.set(id, { resolve, reject })
    })
  }

  let methods
  try {
    methods = new Map(await call('load', '', '', [module]))
  } catch (error) {
    close()
    throw error
  }
  function scalar(name, arity, kind) {
    checkMethod(kinds, name, arity, kind, methods.get(name)?.arity)
    return async (...args) => {
      if (args.length !== arity) throw new TypeError('Incorrect Kern argument count')
      return call('run', name, kind, args.map(types[kind].check))
    }
  }
  function batch(name, arity, kind) {
    const method = methods.get(name)
    checkMethod(kinds, name, arity, kind, method?.arity)
    if (!method.batch) throw new TypeError('Build with --batch to map rows')
    const { Type } = types[kind]
    async function send(input, count, transfer) {
      if (stopped) throw stopped
      const args = workerRows(Type, input, count, arity, transfer)
      return call('map', name, kind, args, [args[0].buffer])
    }
    return {
      map: (input, count) => send(input, count, false),
      mapTransferred: (input, count) => send(input, count, true),
    }
  }
  return { module, close, ...bindings(scalar, batch) }
}
