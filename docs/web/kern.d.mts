export type KernWord = bigint | number
export type KernInput = WebAssembly.Module | BufferSource | Response | Request | URL | string
export type KernSource = KernInput | { scalar: KernInput, simd: KernInput }

export interface KernBatch {
  /** Borrowed interleaved rows. Every call to run overwrites the input prefix. */
  readonly input: BigInt64Array<ArrayBuffer>
  /** Borrowed output. Call prepareMap again after memory growth. */
  run(): BigInt64Array<ArrayBuffer>
}

export interface KernKernel {
  readonly module: WebAssembly.Module
  readonly instance: WebAssembly.Instance
  readonly arity: number
  run(...args: KernWord[]): bigint
  prepareMap(count: number): KernBatch
  map(rows: BigInt64Array, count?: number): BigInt64Array<ArrayBuffer>
  /** Borrowed RGBA pixels, valid until the next write or memory growth. */
  render(width: number, height: number, ...args: KernWord[]): Uint8ClampedArray<ArrayBuffer>
}

export interface KernWorker {
  readonly arity: number
  run(...args: KernWord[]): Promise<bigint>
  map(rows: BigInt64Array, count?: number): Promise<BigInt64Array<ArrayBuffer>>
  render(width: number, height: number, ...args: KernWord[]): Promise<Uint8ClampedArray<ArrayBuffer>>
  close(reason?: Error): void
}

export function supportsKernSIMD(): boolean
export function compileKern(source: KernSource): Promise<WebAssembly.Module>
export function loadKern(source: KernSource): Promise<KernKernel>
export function createKernWorker(source: KernSource): Promise<KernWorker>

export interface KernStreamResult {
  readonly status: number
  readonly fault: boolean
  readonly output: Uint8Array<ArrayBuffer>
}

export interface KernStream {
  readonly module: WebAssembly.Module
  run(input: Uint8Array, outputLimit?: number): KernStreamResult
}

export interface KernStreamWorker {
  run(input: Uint8Array, outputLimit?: number): Promise<KernStreamResult>
  close(reason?: Error): void
}

export function loadKernStream(source: KernInput): Promise<KernStream>
export function createKernStreamWorker(source: KernInput): Promise<KernStreamWorker>
