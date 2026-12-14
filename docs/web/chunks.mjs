import { compileKern } from './kern.mjs'

const maxStep = 512 * 1024 * 1024

function bounds({ chunkSize = 65536, outputLimit = chunkSize } = {}) {
  if (!Number.isSafeInteger(chunkSize) || chunkSize < 1 || chunkSize > maxStep ||
      !Number.isSafeInteger(outputLimit) || outputLimit < 0 || outputLimit > maxStep) {
    throw new RangeError('Invalid Kern chunk or output size')
  }
  return { chunkSize, outputLimit }
}

function open(module, { chunkSize, outputLimit }) {
  let task = new WebAssembly.Instance(module).exports
  const offset = task.inputOffset.value
  const direct = task.outputOffset?.value
  const capacity = task.inputCapacity?.value
  const slices = task.stepSlice !== undefined
  if (slices && (typeof task.stepSlice !== 'function' || task.stepSlice.length !== 2 || direct === undefined)) {
    throw new TypeError('Invalid Kern slice interface')
  }
  if (!Number.isSafeInteger(offset) || offset < 80 || offset > maxStep || task.step.length !== 2) {
    throw new TypeError('Invalid Kern step interface')
  }
  if (direct !== undefined || capacity !== undefined) {
    if (!Number.isSafeInteger(direct) || !Number.isSafeInteger(capacity) || capacity < 1 ||
        offset + capacity > direct || direct > maxStep) throw new TypeError('Invalid Kern input region')
    chunkSize = Math.min(chunkSize, capacity)
  }
  const pages = Math.ceil(((direct ?? (offset + chunkSize)) + outputLimit) / 65536)
  const extra = pages - task.memory.buffer.byteLength / 65536
  if (extra > 0) task.memory.grow(extra)
  const memoryBytes = task.memory.buffer.byteLength
  task = {
    step: slices ? task.stepSlice : task.step,
    input: new Uint8Array(task.memory.buffer, offset, chunkSize),
    bytes: new Uint8Array(task.memory.buffer),
  }
  const limit = BigInt(outputLimit)
  const full = BigInt(chunkSize)

  function invoke(input, last) {
    if (!task) throw new Error('Kern session closed')
    const current = task
    // Restore the session only when an entire nonempty step succeeds.
    task = null
    if (!last && !(input instanceof Uint8Array)) throw new TypeError('Expected a Uint8Array')
    if (!last && (!input.byteLength || input.byteLength > chunkSize)) {
      throw new RangeError('Expected a nonempty byte chunk within chunkSize')
    }
    const n = last ? 0 : input.byteLength
    if (n) current.input.set(input)
    let count
    try {
      count = current.step(n === chunkSize ? full : BigInt(n), limit)
    } catch (error) {
      if (!(error instanceof WebAssembly.RuntimeError)) throw error
      return { status: 2, fault: true, output: new Uint8Array() }
    }
    // A successful step with no output is common for counters and validators.
    // Leave it allocation free for consume and pipe. Never share a detachable buffer.
    if (count === 0n && !last) {
      task = current
      return null
    }
    let start = direct ?? (offset + n)
    if (slices && typeof count === 'bigint' && count > 0n) {
      start = Number(count >> 32n)
      count &= 0xffffffffn
      const withinInput = !last && start >= offset && start + Number(count) <= offset + capacity
      if (!count || (start !== direct && !withinInput)) throw new TypeError('Invalid Kern output slice')
    }
    if (typeof count !== 'bigint' || count < -255n || count > limit) {
      throw new TypeError('Invalid Kern step result')
    }
    if (count < 0n) return { status: Number(-count), fault: false, output: new Uint8Array() }
    const output = count === 0n ? new Uint8Array() :
      current.bytes.slice(start, start + Number(count))
    if (!last) task = current
    return { status: 0, fault: false, output }
  }
  return {
    memoryBytes, chunkSize,
    push: input => invoke(input, false) ?? { status: 0, fault: false, output: new Uint8Array() },
    consume: input => invoke(input, false),
    finish: () => invoke(null, true),
    abort() { task = null },
  }
}

export async function loadKernChunks(source) {
  const module = await compileKern(source)
  const names = new Map(WebAssembly.Module.exports(module).map(x => [x.name, x.kind]))
  if (names.get('step') !== 'function' || names.get('memory') !== 'memory' ||
      names.get('inputOffset') !== 'global' || WebAssembly.Module.imports(module).length) {
    throw new TypeError('Expected a Kern --chunks module')
  }
  const start = options => open(module, bounds(options))
  return { module, open: start, pipe: (input, output, options) => pipe(input, output, options, start) }
}

// Keep at most one step in flight, including its downstream write.
// Input chunks from a stream can have any size, including zero.
async function pipe(input, output, options = {}, start, lifetime) {
  const sizes = bounds(options)
  const { maxInput = Number.MAX_SAFE_INTEGER, maxOutput = Number.MAX_SAFE_INTEGER } = options
  for (const n of [maxInput, maxOutput]) {
    if (!Number.isSafeInteger(n) || n < 0) throw new RangeError('Invalid cumulative size limit')
  }
  const signals = [options.signal, lifetime].filter(s => s !== undefined)
  let sinkError, rejectWrite
  function check() {
    for (const signal of signals) signal.throwIfAborted()
    if (sinkError) throw sinkError.reason
  }
  for (const signal of signals) {
    if (!(signal instanceof AbortSignal)) throw new TypeError('Expected an AbortSignal')
  }
  check()
  if (input instanceof Blob) {
    if (input.size > maxInput) throw new RangeError('Kern input limit exceeded')
    input = input.stream()
  }
  const reader = input.getReader()
  let writer, session
  let inputBytes = 0, outputBytes = 0, steps = 0
  function cancel(reason) {
    rejectWrite?.(reason)
    reader.cancel(reason).catch(() => {})
    writer?.abort(reason).catch(() => {})
  }
  function interrupt(event) { cancel(event.target.reason) }
  function report(status, fault) {
    return { status, fault, inputBytes, outputBytes, steps, memoryBytes: session.memoryBytes }
  }
  async function advance(part) {
    check()
    const length = part?.byteLength ?? 0
    const result = await (part ? session.consume(part) : session.finish())
    check()
    steps++
    if (result?.status) {
      cancel(new Error('Kern task exited with status ' + result.status))
      return report(result.status, result.fault)
    }
    inputBytes += length
    if (result === null) return
    const n = result.output.byteLength
    if (n > maxOutput - outputBytes) throw new RangeError('Kern output limit exceeded')
    if (n) {
      // A sink may stall indefinitely. Keep just one interruptible write.
      try {
        await new Promise((resolve, reject) => {
          rejectWrite = reject
          writer.write(result.output).then(resolve, reject)
        })
      } finally {
        rejectWrite = undefined
      }
    }
    outputBytes += n
  }
  try {
    writer = output.getWriter()
    writer.closed.catch(reason => {
      if (!writer) return
      sinkError = { reason }
      reader.cancel(reason).catch(() => {})
    })
    for (const signal of signals) signal.addEventListener('abort', interrupt, { once: true })
    session = await start(sizes)
    for (;;) {
      check()
      const { done, value } = await reader.read()
      check()
      if (done) break
      if (!(value instanceof Uint8Array)) throw new TypeError('Expected Uint8Array chunks')
      const length = value.byteLength
      if (length > maxInput - inputBytes) throw new RangeError('Kern input limit exceeded')
      for (let at = 0; at < length; at += session.chunkSize) {
        if (value.byteLength !== length) throw new TypeError('Input resized during a step')
        const failed = await advance(value.subarray(at, Math.min(length, at + session.chunkSize)))
        if (failed) return failed
      }
    }
    const failed = await advance(null)
    if (failed) return failed
    check()
    await writer.close()
    return report(0, false)
  } catch (error) {
    if (writer) cancel(error)
    throw error
  } finally {
    for (const signal of signals) signal.removeEventListener('abort', interrupt)
    reader.releaseLock()
    writer?.releaseLock()
    writer = undefined
    session?.abort()
  }
}

export async function createKernChunkWorker(source) {
  const module = await compileKern(source)
  const worker = new Worker(new URL('chunk-worker.mjs', import.meta.url), { type: 'module' })
  const lifetime = new AbortController()
  const pending = new Map()
  let seq = 0

  function close(reason = new Error('Kern worker closed')) {
    if (lifetime.signal.aborted) return
    lifetime.abort(reason)
    worker.terminate()
    for (const job of pending.values()) job.reject(reason)
    pending.clear()
  }
  worker.onerror = event => close(new Error(event.message || 'Kern worker failed'))
  worker.onmessageerror = () => close(new Error('Unreadable Kern reply'))
  worker.onmessage = ({ data: { id, result, error } }) => {
    const job = pending.get(id)
    if (!job) return
    pending.delete(id)
    if (error !== undefined) job.reject(new Error(error))
    else job.resolve(result)
  }
  function call(action, arg, token, transfer = []) {
    return new Promise((resolve, reject) => {
      lifetime.signal.throwIfAborted()
      const id = ++seq
      worker.postMessage({ id, action, arg, token }, transfer)
      pending.set(id, { resolve, reject })
    })
  }
  async function start(sizes) {
    const { token, memoryBytes, chunkSize } = await call('open', sizes)
    let finished = false
    return {
      memoryBytes, chunkSize,
      consume(bytes) {
        // Never clone unrelated bytes or detach a producer's storage.
        const copy = new Uint8Array(bytes)
        return call('push', copy, token, [copy.buffer])
      },
      async finish() {
        const result = await call('finish', null, token)
        finished = true
        return result
      },
      abort() {
        if (!finished) call('abort', null, token).catch(() => {})
      },
    }
  }
  try {
    await call('load', module)
    return { close, pipe: (input, output, options) => pipe(input, output, options, start, lifetime.signal) }
  } catch (error) {
    close(error)
    throw error
  }
}
