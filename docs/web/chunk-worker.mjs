import { loadKernChunks } from './chunks.mjs'

let program
const sessions = new Map()
self.onmessage = async ({ data: { id, action, arg, token } }) => {
  try {
    let result
    if (action === 'load') {
      program = await loadKernChunks(arg)
    } else if (action === 'open') {
      const session = program.open(arg)
      sessions.set(id, session)
      result = { token: id, memoryBytes: session.memoryBytes, chunkSize: session.chunkSize }
    } else if (action === 'abort') {
      sessions.delete(token)
    } else if (action === 'push' || action === 'finish') {
      const session = sessions.get(token)
      result = action === 'push' ? session.consume(arg) : session.finish()
      if (action === 'finish' || result?.status) sessions.delete(token)
      self.postMessage({ id, result }, result === null ? [] : [result.output.buffer])
      return
    } else {
      throw new TypeError('Unknown Kern operation')
    }
    self.postMessage({ id, result })
  } catch (error) {
    sessions.delete(token)
    self.postMessage({ id, error: error.message })
  }
}
