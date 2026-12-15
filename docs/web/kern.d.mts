export type KernWord = bigint | number
// WebAssembly.Module is structurally empty in lib.dom. Exclude partial
// selector objects so the compiler can diagnose a missing alternative.
type DirectModule = WebAssembly.Module & { scalar?: never, simd?: never, relaxed?: never }
export type KernInput = DirectModule | BufferSource | Response | Request | URL | string
export type KernSource = KernInput | { scalar: KernInput, simd: KernInput, relaxed?: KernInput }

export interface KernBatch {
  /** Borrowed interleaved rows. Without --preserve-input, run overwrites the input prefix. */
  readonly input: BigInt64Array<ArrayBuffer>
  /** Borrowed output. Call prepareMap again after memory growth. */
  run(): BigInt64Array<ArrayBuffer>
}

export interface KernFrame {
  readonly width: number
  readonly height: number
  /** Borrowed RGBA scratch. The first run writes the first frame. */
  readonly pixels: Uint8ClampedArray<ArrayBuffer>
  /** Overwrites and returns pixels. Call prepareRender again after memory growth. */
  run(...uniforms: KernWord[]): Uint8ClampedArray<ArrayBuffer>
}

export interface KernKernel {
  readonly module: WebAssembly.Module
  readonly instance: WebAssembly.Instance
  readonly arity: number
  run(...args: KernWord[]): bigint
  /** True for --batch --preserve-input builds. */
  readonly preservesInput: boolean
  prepareMap(count: number): KernBatch
  prepareRender(width: number, height: number): KernFrame
  map(rows: BigInt64Array, count?: number): BigInt64Array<ArrayBuffer>
  /** Write after all rows succeed. The destination length sets the row count. */
  mapInto<D extends BigInt64Array>(rows: BigInt64Array, destination: D): D
  /** Borrowed RGBA pixels, valid until the next write or memory growth. */
  render(width: number, height: number, ...args: KernWord[]): Uint8ClampedArray<ArrayBuffer>
}

export interface KernWorker {
  readonly arity: number
  run(...args: KernWord[]): Promise<bigint>
  map(rows: BigInt64Array, count?: number): Promise<BigInt64Array<ArrayBuffer>>
  /** Transfer the complete input buffer. Sending detaches it even if execution fails. */
  mapTransferred(rows: BigInt64Array<ArrayBuffer>, count?: number): Promise<BigInt64Array<ArrayBuffer>>
  render(width: number, height: number, ...args: KernWord[]): Promise<Uint8ClampedArray<ArrayBuffer>>
  /** Transfers an entire RGBA buffer. Reuse the returned view for the next frame. */
  renderTransferred(pixels: Uint8ClampedArray<ArrayBuffer>, width: number, height: number,
                    ...args: KernWord[]): Promise<Uint8ClampedArray<ArrayBuffer>>
  /** Requires a worker with 2D OffscreenCanvas. Close or transfer each returned bitmap. */
  renderBitmap(width: number, height: number, ...args: KernWord[]): Promise<ImageBitmap>
  close(reason?: Error): void
}

export function supportsKernSIMD(): boolean
/** True if the engine validates the relaxed swizzle used by this compiler. */
export function supportsKernRelaxedSIMD(): boolean
export function compileKern(source: KernSource): Promise<WebAssembly.Module>
export function loadKern(source: KernSource): Promise<KernKernel>
export function createKernWorker(source: KernSource): Promise<KernWorker>

export interface KernStreamResult {
  readonly status: number
  readonly fault: boolean
  readonly output: Uint8Array<ArrayBuffer>
}

export interface KernLimits {
  /** Maximum cumulative input in bytes. Defaults to 512 MiB. */
  inputLimit?: number
  /** Maximum output in bytes. Defaults to 64 MiB. */
  outputLimit?: number
}

export interface KernReadOptions extends KernLimits {
  /** Cancels input collection. Use worker.close() to terminate running Wasm. */
  signal?: AbortSignal
}

export interface KernInputWriter {
  /** Copy a chunk into this transaction. A failed write closes the writer. */
  write(chunk: Uint8Array): void
  /** Run once and close. */
  finish(): KernStreamResult
  abort(): void
}

export interface KernStream {
  readonly module: WebAssembly.Module
  run(input: Uint8Array, outputLimit?: number): KernStreamResult
  begin(options?: KernLimits): KernInputWriter
  runStream(input: Blob | ReadableStream<Uint8Array>, options?: KernReadOptions): Promise<KernStreamResult>
}

export interface KernStreamWorker {
  run(input: Uint8Array, outputLimit?: number): Promise<KernStreamResult>
  /** Transfer exclusive ownership. Detaches the whole backing buffer on send. */
  runTransferred(input: Uint8Array<ArrayBuffer>, outputLimit?: number): Promise<KernStreamResult>
  runStream(input: Blob | ReadableStream<Uint8Array>, options?: KernReadOptions): Promise<KernStreamResult>
  close(reason?: Error): void
}

export function loadKernStream(source: KernSource): Promise<KernStream>
export function createKernStreamWorker(source: KernSource): Promise<KernStreamWorker>
