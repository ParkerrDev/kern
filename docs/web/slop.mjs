// Both public names use the same WebAssembly loaders and worker protocols.
export {
  supportsKernSIMD as supportsSlopSIMD,
  supportsKernRelaxedSIMD as supportsSlopRelaxedSIMD,
  compileKern as compileSlop,
  loadKern as loadSlop,
  loadKernStream as loadSlopStream,
  createKernWorker as createSlopWorker,
  createKernStreamWorker as createSlopStreamWorker
} from './kern.mjs'
export {
  supportsKernTaskBatches as supportsSlopTaskBatches,
  loadKernLibrary as loadSlopLibrary,
  createKernLibraryWorker as createSlopLibraryWorker
} from './library.mjs'
export {
  loadKernChunks as loadSlopChunks,
  createKernChunkWorker as createSlopChunkWorker
} from './chunks.mjs'
