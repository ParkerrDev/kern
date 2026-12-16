// The public bindings share the existing WebAssembly loaders and worker protocols.
export {
  supportsKernSIMD as supportsMetalSIMD,
  supportsKernRelaxedSIMD as supportsMetalRelaxedSIMD,
  compileKern as compileMetal,
  loadKern as loadMetal,
  loadKernStream as loadMetalStream,
  createKernWorker as createMetalWorker,
  createKernStreamWorker as createMetalStreamWorker
} from './kern.mjs'
export {
  supportsKernTaskBatches as supportsMetalTaskBatches,
  loadKernLibrary as loadMetalLibrary,
  createKernLibraryWorker as createMetalLibraryWorker
} from './library.mjs'
export {
  loadKernChunks as loadMetalChunks,
  createKernChunkWorker as createMetalChunkWorker
} from './chunks.mjs'
