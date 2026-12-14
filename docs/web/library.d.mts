import type { KernSource, KernWord } from './kern.mjs'

type Words<N extends number, T, A extends T[] = []> =
  number extends N ? T[] :
  A['length'] extends N ? A :
  A['length'] extends 32 ? never : Words<N, T, [...A, T]>

export interface KernLibrary {
  readonly module: WebAssembly.Module
  readonly instance: WebAssembly.Instance
  /** Check the export and arity once, then validate each call's arguments. */
  bind<N extends number>(name: string, arity: N): (...args: Words<N, KernWord>) => bigint
  /** Only for NAME:i32 exports. Inputs and results are signed 32-bit Numbers. */
  bindI32<N extends number>(name: string, arity: N): (...args: Words<N, number>) => number
}

export function loadKernLibrary(source: KernSource): Promise<KernLibrary>
