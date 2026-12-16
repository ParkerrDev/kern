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
      import("./web/header.mjs?v=57997b3c0613")
    ]);
    const batches = sdk.supportsKernTaskBatches();
    const path = batches ? "effects/header.wasm?v=9eba8aecf752" : "effects/header-scalar.wasm?v=80c13c8fd260";
    setup = await loadHeader(sdk.loadKernLibrary, batches, () => new URL(path, base));
  }

  // Only refine a resting pose. Spread four rotated samples over separate
  // frames and abandon them as soon as the pointer, scroll or size changes.
  const samples = [[-96, -32], [32, -96], [96, 32], [-32, 96]];
  let output;
  let timer, next, layer, blend;

  function surface(ctx, width) {
    ctx ??= document.createElement("canvas").getContext("2d");
    const height = Math.max(1, Math.round(width * 218 / 880));
    if (ctx.canvas.width !== width || ctx.canvas.height !== height) {
      ctx.canvas.width = width;
      ctx.canvas.height = height;
      ctx.imageSmoothingQuality = "high";
    }
    return ctx;
  }

  function display(source) {
    output.clearRect(0, 0, canvas.width, canvas.height);
    output.drawImage(source.canvas, 0, 0, canvas.width, canvas.height);
  }

  function cancel() {
    clearTimeout(timer);
    cancelAnimationFrame(next);
  }

  function refine(i) {
    if (!motion.matches || !canvas.isConnected || document.hidden) return;
    const {width, height} = canvas;
    try {
      if (i === 0) {
        blend = surface(blend, width);
        blend.clearRect(0, 0, width, height);
        blend.globalCompositeOperation = "lighter";
        blend.globalAlpha = 1 / samples.length;
      }
      layer.putImageData(frame(latest.x, latest.y, ...samples[i]), 0, 0);
      blend.drawImage(layer.canvas, 0, 0, width, height);
      if (i + 1 < samples.length) {
        next = requestAnimationFrame(() => refine(i + 1));
      } else {
        display(blend);
      }
    } catch { fallback(); }
  }

  function fallback() {
    cancel();
    failed = true;
    setup = frame = layer = blend = null;
    canvas.remove();
  }

  function refresh() {
    if (!motion.matches || !setup) return;
    cancel();
    const {x, y, width} = latest;
    if (!width) return;
    // Keep subpixel bevels visible when the wordmark is narrow.
    const scale = Math.min(2, Math.max(1.5, devicePixelRatio));
    const pixels = Math.min(1760, Math.max(880, Math.round(width * scale)));
    try {
      // Resolve high-resolution geometry to display pixels before compositing.
      output = surface(output ?? canvas.getContext("2d"), Math.min(pixels, Math.max(1, Math.round(width * devicePixelRatio))));
      if (!frame || layer?.canvas.width !== pixels) {
        layer = surface(layer, pixels);
        frame = setup(layer.canvas.width, layer.canvas.height);
      }
      layer.putImageData(frame(x, y), 0, 0);
      display(layer);
      if (!canvas.isConnected) face.after(canvas);
      timer = setTimeout(() => { next = requestAnimationFrame(() => refine(0)); }, 100);
    } catch { fallback(); }
  }

  logo.addEventListener("metal-light", event => {
    if (failed || !motion.matches) return;
    latest = event.detail;
    if (!pending) pending = load().then(refresh).catch(fallback);
    else refresh();
  });
  motion.addEventListener("change", () => {
    if (!motion.matches) {
      cancel();
      canvas.remove();
      layer = blend = frame = null;
    }
  });
})();
