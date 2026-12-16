// The responsive poster is the first frame of the same Metal model.
(() => {
  const base = document.currentScript.src;
  const logo = document.querySelector(".ingot");
  const face = logo.querySelector("img");
  const motion = matchMedia("(prefers-reduced-motion: no-preference)");
  const canvas = document.createElement("canvas");
  canvas.setAttribute("aria-hidden", "true");
  let setup, frame, latest, pending, failed;

  async function load() {
    const [sdk, {loadHeader}] = await Promise.all([
      import("./web/library.mjs?v=9b163f081366"),
      import("./web/header.mjs?v=1482d9a63bcf")
    ]);
    const batches = sdk.supportsKernTaskBatches();
    const path = batches ? "effects/header.wasm?v=fdc01b458893" : "effects/header-scalar.wasm?v=7665322e59de";
    setup = await loadHeader(sdk.loadKernLibrary, batches, () => new URL(path, base));
  }

  function fallback() {
    failed = true;
    setup = frame = null;
    canvas.remove();
  }

  function refresh() {
    if (!motion.matches || !setup) return;
    const {x, y, width} = latest;
    if (!width) return;
    // Keep subpixel bevels visible when the wordmark is narrow.
    const scale = Math.min(2, Math.max(1.5, devicePixelRatio));
    const pixels = Math.min(1760, Math.max(880, Math.round(width * scale)));
    try {
      if (pixels !== canvas.width || !frame) {
        canvas.width = pixels;
        canvas.height = Math.max(1, Math.round(pixels * 218 / 880));
        frame = setup(canvas.width, canvas.height);
      }
      canvas.getContext("2d").putImageData(frame(x, y), 0, 0);
      if (!canvas.isConnected) face.after(canvas);
    } catch { fallback(); }
  }

  logo.addEventListener("metal-light", event => {
    if (failed || !motion.matches) return;
    latest = event.detail;
    if (!pending) pending = load().then(refresh).catch(fallback);
    else refresh();
  });
  motion.addEventListener("change", () => { if (!motion.matches) canvas.remove(); });
})();
