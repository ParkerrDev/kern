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

function i32(value) {
  if (Number.isInteger(value) && value >= -2147483648 && value <= 2147483647) return value
  throw new RangeError('Expected a signed 32-bit integer Number')
}

function numberExports(module) {
  const narrow = new Set()
  for (const bytes of WebAssembly.Module.customSections(module, 'kern.i32')) {
    const names = new TextDecoder('utf-8', {fatal:true}).decode(bytes)
    for (const name of names.split('\0')) if (name) narrow.add(name)
  }
  return narrow
}

function checkMethod(narrow, name, arity, number, actual) {
  if (typeof name !== 'string' || name.startsWith('map.') || name === 'map' || name === 'render' ||
      actual === undefined) throw new TypeError('Missing Kern function export')
  if (arity !== actual) throw new TypeError('Unexpected Kern function arity')
  if (narrow.has(name) !== number) throw new TypeError('Unexpected Kern function width')
}

// Bind once so the name lookup and signature check stay outside hot loops.
// Only pass trusted Kern libraries. JS function length gives arity, not types.
export async function loadKernLibrary(source) {
  const module = await compileKern(source)
  const instance = await WebAssembly.instantiate(module)
  const api = instance.exports
  if (api.memory && !(api.main && api.map) && !Object.keys(api).some(k => k.startsWith('map.'))) {
    throw new TypeError('Expected a Kern library')
  }

  const narrow = numberExports(module)
  function lookup(name, arity, number) {
    const fn = typeof name === 'string' && Object.hasOwn(api, name) ? api[name] : undefined
    checkMethod(narrow, name, arity, number, typeof fn === 'function' ? fn.length : undefined)
    return fn
  }
  function bind(name, arity) {
    const fn = lookup(name, arity, false)
    // A single event value needs neither a rest array nor a mapped copy.
    if (arity === 1) return function (value) {
      if (arguments.length !== 1) throw new TypeError('Incorrect Kern argument count')
      return fn(word(value))
    }
    return (...args) => {
      if (args.length !== arity) throw new TypeError('Incorrect Kern argument count')
      return fn(...args.map(word))
    }
  }
  function bindI32(name, arity) {
    const fn = lookup(name, arity, true)
    if (arity === 1) return function (value) {
      if (arguments.length !== 1) throw new TypeError('Incorrect Kern argument count')
      return fn(i32(value))
    }
    return (...args) => {
      if (args.length !== arity) throw new TypeError('Incorrect Kern argument count')
      return fn(...args.map(i32))
    }
  }
  function batch(name, arity, Type) {
    lookup(name, arity, Type === Int32Array)
    const memory = api.memory
    const run = api[name === 'main' ? 'map' : 'map.' + name]
    if (!memory || typeof run !== 'function') throw new TypeError('Build with --batch to map rows')
    return createKernMap(memory, run, arity, Type)
  }
  return {
    module, instance, bind, bindI32,
    bindMap: (name, arity) => batch(name, arity, BigInt64Array),
    bindMapI32: (name, arity) => batch(name, arity, Int32Array),
  }
}

async function startLibraryWorker() {
  const url = new URL('./library-worker.mjs', import.meta.url)
  if (typeof Worker === 'function') return new Worker(url, { type: 'module' })
  if (typeof process === 'undefined' || !process.versions?.node) {
    throw new Error('Kern requires module worker support')
  }
  const { Worker: NodeWorker } = await import('node:worker_threads')
  // A file worker cannot inherit the input type of a stdin or eval program.
  const execArgv = process.execArgv.filter((arg, i, args) =>
    arg !== '--input-type' && !arg.startsWith('--input-type=') && args[i-1] !== '--input-type')
  return new NodeWorker(url, { execArgv })
}

// One worker owns one library instance. Only the initial load is asynchronous
// on the worker, so subsequent messages observe all preceding state changes.
export async function createKernLibraryWorker(source) {
  const module = await compileKern(source)
  const narrow = numberExports(module)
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
  function call(action, name, number, args, transfer = []) {
    return new Promise((resolve, reject) => {
      if (stopped) throw stopped
      const id = ++sequence
      worker.postMessage({ id, action, name, number, args }, transfer)
      pending.set(id, { resolve, reject })
    })
  }

  let methods
  try {
    methods = new Map(await call('load', '', false, [module]))
  } catch (error) {
    close()
    throw error
  }
  function scalar(name, arity, number) {
    checkMethod(narrow, name, arity, number, methods.get(name)?.arity)
    return async (...args) => {
      if (args.length !== arity) throw new TypeError('Incorrect Kern argument count')
      return call('run', name, number, args.map(number ? i32 : word))
    }
  }
  function batch(name, arity, number) {
    const method = methods.get(name)
    checkMethod(narrow, name, arity, number, method?.arity)
    if (!method.batch) throw new TypeError('Build with --batch to map rows')
    const Type = number ? Int32Array : BigInt64Array
    async function send(input, count, transfer) {
      if (stopped) throw stopped
      const args = workerRows(Type, input, count, arity, transfer)
      return call('map', name, number, args, [args[0].buffer])
    }
    return {
      map: (input, count) => send(input, count, false),
      mapTransferred: (input, count) => send(input, count, true),
    }
  }
  return {
    module, close,
    bind: (name, arity) => scalar(name, arity, false),
    bindI32: (name, arity) => scalar(name, arity, true),
    bindMap: (name, arity) => batch(name, arity, false),
    bindMapI32: (name, arity) => batch(name, arity, true),
  }
}
