// The public bindings share the existing WebAssembly loaders and worker protocols.
export {
  supportsKernSIMD as supportsMetalLangSIMD,
  supportsKernRelaxedSIMD as supportsMetalLangRelaxedSIMD,
  compileKern as compileMetalLang,
  loadKern as loadMetalLang,
  loadKernStream as loadMetalLangStream,
  createKernWorker as createMetalLangWorker,
  createKernStreamWorker as createMetalLangStreamWorker
} from './kern.mjs'
export {
  supportsKernTaskBatches as supportsMetalLangTaskBatches,
  loadKernLibrary as loadMetalLangLibrary,
  createKernLibraryWorker as createMetalLangLibraryWorker
} from './library.mjs'
export {
  loadKernChunks as loadMetalLangChunks,
  createKernChunkWorker as createMetalLangChunkWorker
} from './chunks.mjs'
