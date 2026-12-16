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
    const [module] = await Promise.all([loadKernLibrary(url), face.decode(), relief.decode()]);
    shader = module;
    light = module.bindI32("light", 4);
  }

  function render(x, y) {
    if (!shader || !motion.matches || !width) return;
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
  logo.addEventListener("metal-light", event => {
    if (failed || !motion.matches) return;
    latest = event.detail;
    width = Math.min(1760, Math.round(latest.width * Math.min(2, Math.max(1.5, devicePixelRatio))));
    if (!pending) {
      pending = load().then(() => render(latest.x, latest.y)).catch(fallback);
    } else if (shader) {
      try { render(latest.x, latest.y); } catch { fallback(); }
    }
  });
  motion.addEventListener("change", () => { if (!motion.matches) canvas.remove(); });
})();
