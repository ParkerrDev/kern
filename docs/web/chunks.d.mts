import type { KernSource, KernStreamResult } from './kern.mjs'

export interface KernChunkOptions {
  /** Largest input accepted by one step. Defaults to 65536. */
  chunkSize?: number
  /** Maximum output of any step, including finish. Defaults to chunkSize. */
  outputLimit?: number
}

export interface KernPipeOptions extends KernChunkOptions {
  /** Cumulative byte limits, each defaulting to Number.MAX_SAFE_INTEGER. */
  maxInput?: number
  maxOutput?: number
  signal?: AbortSignal
}

export interface KernChunkSession {
  /** Effective limit after applying any declared input capacity. */
  readonly chunkSize: number
  /** Linear memory capacity, excluding host and engine allocations. */
  readonly memoryBytes: number
  /** Submit a nonempty chunk. Errors, traps and nonzero status end this session. */
  push(input: Uint8Array): KernStreamResult
  /** Like push, returning null only for a successful step with no output. */
  consume(input: Uint8Array): KernStreamResult | null
  finish(): KernStreamResult
  abort(): void
}

export interface KernPipeResult {
  readonly status: number
  readonly fault: boolean
  /** Input and output bytes from successful steps. */
  readonly inputBytes: number
  readonly outputBytes: number
  readonly steps: number
  readonly memoryBytes: number
}

interface KernPipe {
  /** Owns both streams until completion. Prior successful writes cannot be rolled back. */
  pipe(input: Blob | ReadableStream<Uint8Array>, output: WritableStream<Uint8Array<ArrayBuffer>>,
       options?: KernPipeOptions): Promise<KernPipeResult>
}

export interface KernChunks extends KernPipe {
  readonly module: WebAssembly.Module
  open(options?: KernChunkOptions): KernChunkSession
}

export interface KernChunkWorker extends KernPipe {
  close(reason?: Error): void
}

export function loadKernChunks(source: KernSource): Promise<KernChunks>
export function createKernChunkWorker(source: KernSource): Promise<KernChunkWorker>
