import type { KernSource, KernWord } from './kern.mjs'

type Words<N extends number, A extends KernWord[] = []> =
  number extends N ? KernWord[] :
  A['length'] extends N ? A :
  A['length'] extends 32 ? never : Words<N, [...A, KernWord]>

export interface KernLibrary {
  readonly module: WebAssembly.Module
  readonly instance: WebAssembly.Instance
  /** Check the export and arity once, then validate each call's arguments. */
  bind<N extends number>(name: string, arity: N): (...args: Words<N>) => bigint
}

export function loadKernLibrary(source: KernSource): Promise<KernLibrary>
