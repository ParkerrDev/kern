// The browser measures the page. Metal moves the light across the logo and controls.
(() => {
  const url = new URL("effects/motion.wasm?v=9ccdac9000ec", document.currentScript?.src || document.baseURI);
  const motion = matchMedia("(prefers-reduced-motion: no-preference)");
  const logo = document.querySelector(".ingot");
  const press = logo?.parentElement;
  const stars = logo?.querySelectorAll(".flare");
  const controls = ".pitch .actions a, .btn.primary, .headline > a, #run-abs, #copy-code, #sprint-replay, .mast a[download]";
  let engine, loading, visible = false, pointer, frame, last;
  // The responsive image is the poster rendered at this exact pose.
  let x = 6650, y = 4468, lastWidth, live = false;
  const lit = new Map();

  function schedule() {
    if (!motion.matches || document.hidden || frame || !(visible || lit.size)) return;
    if (engine) frame = requestAnimationFrame(paint);
    else if (!loading) {
      loading = fetch(url).then(response => response.arrayBuffer())
        .then(bytes => WebAssembly.instantiate(bytes))
        .then(({instance}) => { engine = instance.exports; schedule(); })
        .catch(() => {}); // The static finish remains usable offline or without Wasm.
    }
  }

  function paint(now) {
    frame = 0;
    if (document.hidden || !motion.matches) return;
    const {position, aim, ease, sparkle} = engine;
    const dt = Math.round(now - last || 16);
    last = now;
    const bounds = visible && logo.getBoundingClientRect();
    const buttons = Array.from(lit, ([button, state]) => [button, state, button.getBoundingClientRect()]);
    if (bounds && bounds.width) {
      const scroll = position(scrollY, bounds.bottom + scrollY);
      const px = pointer ? position(pointer.clientX - bounds.left, bounds.width) : 6650;
      const py = pointer ? position(pointer.clientY - bounds.top, bounds.height) : 4400;
      const tx = aim(px, scroll, 0), ty = aim(py, scroll, 1);
      if (x !== tx || y !== ty || lastWidth !== bounds.width * devicePixelRatio) {
        lastWidth = bounds.width * devicePixelRatio;
        // Wait for actual motion before allocating a depth buffer or redrawing.
        if (x !== tx || y !== ty) live = true;
        x = ease(x, tx, dt);
        y = ease(y, ty, dt);
        press.style.setProperty("--glint", x / 100 + "%");
        stars.forEach((star, i) => { star.style.opacity = sparkle(x, [2380, 7650, 6700][i]) / 1000; });
        if (live) logo.dispatchEvent(new CustomEvent("metal-light", {detail: {x, y, width: bounds.width}}));
      }
      if (x !== tx || y !== ty) schedule();
    }
    for (const [button, state, rect] of buttons) {
      const tx = pointer && button.matches(":hover") ? position(pointer.clientX - rect.left, rect.width) : 6200;
      const next = ease(state, tx, dt);
      button.style.setProperty("--shine-x", next / 100 + "%");
      lit.set(button, next);
      if (next !== tx) schedule();
      else if (tx === 6200) {
        lit.delete(button);
        button.style.removeProperty("--shine-x");
      }
    }
  }

  function reset() {
    pointer = null;
    if (!motion.matches) {
      for (const button of lit.keys()) button.style.removeProperty("--shine-x");
      lit.clear();
      lastWidth = undefined;
      press?.style.removeProperty("--glint");
      live = false;
      stars?.forEach(star => star.style.removeProperty("opacity"));
    }
    schedule();
  }
  document.addEventListener("pointermove", event => {
    if (!motion.matches || event.pointerType === "touch") return;
    pointer = event;
    const button = event.target.closest(controls);
    if (button && !lit.has(button)) lit.set(button, 6200);
    schedule();
  }, {passive: true});
  document.documentElement.addEventListener("pointerleave", reset);
  window.addEventListener("scroll", schedule, {passive: true});
  window.addEventListener("resize", schedule);
  document.addEventListener("visibilitychange", schedule);
  motion.addEventListener("change", () => motion.matches ? schedule() : reset());
  if (logo) new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    schedule();
  }).observe(logo);
})();
