// Metal shades the wordmark. Canvas only decodes the two textures and presents RGBA.
(() => {
  const base = document.currentScript.src;
  const logo = document.querySelector(".ingot");
  const face = logo.querySelector("img");
  const motion = matchMedia("(prefers-reduced-motion: no-preference)");
  const canvas = document.createElement("canvas");
  canvas.setAttribute("aria-hidden", "true");
  let shader, relief, frame, image, pending, failed;
  let light, width;

  function texture(source, w, h) {
    const temp = document.createElement("canvas");
    temp.width = w;
    temp.height = h;
    const ctx = temp.getContext("2d");
    ctx.drawImage(source, 0, 0, w, h);
    return ctx.getImageData(0, 0, w, h);
  }

  async function load() {
    const {loadKernLibrary, supportsKernTaskBatches} = await import("./web/library.mjs?v=9b163f081366");
    if (!supportsKernTaskBatches()) return;
    relief = new Image();
    relief.src = new URL("reflection.webp?v=fd7afbbdd8f4", base);
    const url = new URL("effects/silver.wasm?v=0999b60555a9", base);
    const [module] = await Promise.all([loadKernLibrary(url), relief.decode()]);
    shader = module;
    light = module.bindI32("light", 4);
  }

  function render(x, y) {
    if (!shader || !motion.matches || !width || !face.complete || !face.naturalWidth) return;
    if (width !== canvas.width || !frame) {
      canvas.width = width;
      canvas.height = Math.round(width * face.naturalHeight / face.naturalWidth);
      frame = shader.prepareImageFilter("shade", texture(face, width, canvas.height),
        texture(relief, width, canvas.height));
      image = null;
    }
    if (!light(width, canvas.height, x, y)) return;
    const pixels = frame.run();
    image ??= new ImageData(pixels, width, canvas.height);
    canvas.getContext("2d").putImageData(image, 0, 0);
    if (!canvas.isConnected) face.after(canvas);
  }

  function fallback() {
    failed = true;
    shader = frame = image = null;
    canvas.remove();
  }

  let latest;
  function refresh() {
    if (!latest || failed) return;
    try { render(latest.x, latest.y); } catch { fallback(); }
  }
  // Keep the old frame while the browser switches to a different image size.
  face.addEventListener("load", () => {
    frame = null;
    refresh();
  });
  logo.addEventListener("metal-light", event => {
    if (failed || !motion.matches) return;
    latest = event.detail;
    width = Math.min(1760, Math.round(latest.width * Math.min(2, Math.max(1.5, devicePixelRatio))));
    if (!pending) {
      pending = load().then(refresh).catch(fallback);
    } else refresh();
  });
  motion.addEventListener("change", () => { if (!motion.matches) canvas.remove(); });
})();
