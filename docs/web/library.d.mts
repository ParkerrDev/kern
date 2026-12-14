import type { KernSource, KernWord } from './kern.mjs'

type Words<N extends number, T, A extends T[] = []> =
  number extends N ? T[] :
  A['length'] extends N ? A :
  A['length'] extends 32 ? never : Words<N, T, [...A, T]>

export function supportsKernTaskBatches(): boolean

export interface KernMap<T extends Int32Array | BigInt64Array> {
  /** Copy input and return an independent result. Supply a count for zero arguments. */
  map(rows: T, count?: number): T
  /** Write after all rows succeed. The destination length sets the row count. */
  mapInto<D extends T>(rows: T, destination: D): D
  /** All prepared maps share scratch space. Prepare again after memory growth. */
  prepareMap(count: number): { readonly input: T, run(): T }
}

export interface KernLibrary {
  readonly module: WebAssembly.Module
  readonly instance: WebAssembly.Instance
  bindMap(name: string, arity: number): KernMap<BigInt64Array>
  bindMapI32(name: string, arity: number): KernMap<Int32Array>
  /** Check the export and arity once, then validate each call's arguments. */
  bind<N extends number>(name: string, arity: N): (...args: Words<N, KernWord>) => bigint
  /** Only for NAME:i32 exports. Inputs and results are signed 32-bit Numbers. */
  bindI32<N extends number>(name: string, arity: N): (...args: Words<N, number>) => number
}

export function loadKernLibrary(source: KernSource): Promise<KernLibrary>
