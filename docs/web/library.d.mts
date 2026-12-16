import type { KernSource, KernWord } from './kern.mjs'

type Words<N extends number, T, A extends T[] = []> =
  number extends N ? T[] :
  A['length'] extends N ? A :
  A['length'] extends 32 ? never : Words<N, T, [...A, T]>

export function supportsKernTaskBatches(): boolean

type Rows = Uint8Array | BigInt64Array | Int32Array | Float32Array | Float64Array

export interface KernMap<T extends Rows> {
  /** Copy input and return an independent result. Supply a count for zero arguments. */
  map(rows: T, count?: number): T
  /** Write after all rows succeed. The destination length sets the row count. */
  mapInto<D extends T>(rows: T, destination: D): D
  /** True when run writes results after the packed input. */
  readonly preservesInput: boolean
  /** All prepared maps share scratch space. Prepare again after memory growth. */
  prepareMap(count: number): { readonly input: T, run(): T }
}

type RGBAImage = { readonly width: number, readonly height: number, readonly data: Uint8ClampedArray }

export interface KernLibrary {
  /** Stage RGBA8 images for a preserved i32 batch over (x, y, ...pixels).
   * The returned bytes are borrowed until the next batch or memory growth. */
  prepareImageFilter(name: string, first: RGBAImage, ...rest: RGBAImage[]): {
    readonly width: number, readonly height: number, run(): Uint8ClampedArray
  }
  readonly module: WebAssembly.Module
  readonly instance: WebAssembly.Instance
  bindMap(name: string, arity: number): KernMap<BigInt64Array>
  bindMapU8(name: string, arity: number): KernMap<Uint8Array>
  bindMapI32(name: string, arity: number): KernMap<Int32Array>
  bindMapF32(name: string, arity: number): KernMap<Float32Array>
  bindMapF64(name: string, arity: number): KernMap<Float64Array>
  /** Check the export and arity once, then validate each call's arguments. */
  bind<N extends number>(name: string, arity: N): (...args: Words<N, KernWord>) => bigint
  /** Only for NAME:u8 exports. Inputs and results are integers from 0 to 255. */
  bindU8<N extends number>(name: string, arity: N): (...args: Words<N, number>) => number
  /** Only for NAME:i32 exports. Inputs and results are signed 32-bit Numbers. */
  bindI32<N extends number>(name: string, arity: N): (...args: Words<N, number>) => number
  bindF32<N extends number>(name: string, arity: N): (...args: Words<N, number>) => number
  bindF64<N extends number>(name: string, arity: N): (...args: Words<N, number>) => number
}

export function loadKernLibrary(source: KernSource): Promise<KernLibrary>

export interface KernWorkerMap<T extends Rows> {
  /** Keep the caller's rows. The worker receives a private copy. */
  map(rows: T, count?: number): Promise<Owned<T>>
  /** Transfer a complete buffer. A successful send detaches it even on a later trap. */
  mapTransferred(rows: Owned<T>, count?: number): Promise<Owned<T>>
}

type Owned<T extends Rows> =
  T extends Uint8Array ? Uint8Array<ArrayBuffer> :
  T extends Float32Array ? Float32Array<ArrayBuffer> :
  T extends Float64Array ? Float64Array<ArrayBuffer> :
  T extends Int32Array ? Int32Array<ArrayBuffer> : BigInt64Array<ArrayBuffer>

export interface KernLibraryWorker {
  readonly module: WebAssembly.Module
  bind<N extends number>(name: string, arity: N): (...args: Words<N, KernWord>) => Promise<bigint>
  bindU8<N extends number>(name: string, arity: N): (...args: Words<N, number>) => Promise<number>
  bindI32<N extends number>(name: string, arity: N): (...args: Words<N, number>) => Promise<number>
  bindF32<N extends number>(name: string, arity: N): (...args: Words<N, number>) => Promise<number>
  bindF64<N extends number>(name: string, arity: N): (...args: Words<N, number>) => Promise<number>
  bindMap(name: string, arity: number): KernWorkerMap<BigInt64Array>
  bindMapU8(name: string, arity: number): KernWorkerMap<Uint8Array>
  bindMapI32(name: string, arity: number): KernWorkerMap<Int32Array>
  bindMapF32(name: string, arity: number): KernWorkerMap<Float32Array>
  bindMapF64(name: string, arity: number): KernWorkerMap<Float64Array>
  /** Terminate the instance and reject all outstanding calls. */
  close(reason?: Error): void
}

export function createKernLibraryWorker(source: KernSource): Promise<KernLibraryWorker>
