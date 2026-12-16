// Project the wordmark's strip lights onto the smaller brushed surfaces.
(() => {
  const motion = matchMedia("(prefers-reduced-motion: no-preference)");
  const surfaces = ".pitch .actions a, .records strong, #open-search, #run-abs, #copy-code, #sprint-replay, " +
    ".switch, .tabs, .btn, .picker > button, .filters select, .headline > a, .mast a[download]";
  const visible = new Map();
  let pointer, frame, last;
  const clamp = n => Math.max(0, Math.min(1, n));

  function schedule() {
    if (!frame && visible.size && motion.matches && !document.hidden) frame = requestAnimationFrame(paint);
  }

  function paint(now) {
    frame = 0;
    if (!motion.matches || document.hidden) return;
    const ease = 1 - Math.exp(-Math.min(48, now - last || 16) / 107);
    last = now;
    // Read all positions before changing styles. From a distance the lights
    // travel together. Up close the brightest reflection follows the pointer.
    const positions = Array.from(visible.keys(), el => [el, el.getBoundingClientRect()]);
    for (const [el, rect] of positions) {
      const state = visible.get(el);
      if (!rect.width || !rect.height) continue;
      const dy = pointer ? pointer.clientY - rect.top - rect.height / 2 : Infinity;
      const near = clamp(1 - Math.abs(dy) / 180);
      const scene = pointer ? pointer.clientX / innerWidth : .68;
      const local = pointer ? clamp((pointer.clientX - rect.left) / rect.width) : scene;
      const scroll = (rect.top + rect.height / 2) / innerHeight - .5;
      const x = clamp(scene * (1 - near) + local * near + scroll * .72 * (1 - near));
      const y = clamp(.42 + scroll * .5 + (near ? near * dy / rect.height : 0));
      if (Math.abs(x - state.x) + Math.abs(y - state.y) < .002) continue;
      state.x += (x - state.x) * ease;
      state.y += (y - state.y) * ease;
      el.style.setProperty("--shine-x", (100 * state.x).toFixed(1) + "%");
      el.style.setProperty("--shine-y", (100 * state.y).toFixed(1) + "%");
      schedule();
    }
  }

  function reset() {
    pointer = null;
    schedule();
  }

  const observer = new IntersectionObserver(entries => {
    for (const {target, isIntersecting} of entries) {
      if (isIntersecting) visible.set(target, {x: .67, y: .38});
      else {
        visible.delete(target);
        target.style.removeProperty("--shine-x");
        target.style.removeProperty("--shine-y");
        if (!target.isConnected) observer.unobserve(target);
      }
    }
    schedule();
  });
  document.querySelectorAll(surfaces).forEach(el => observer.observe(el));
  // Extra comparison buttons can appear after expanding an index row.
  document.addEventListener("pointerover", event => {
    const button = event.target.closest(".btn");
    if (button && !visible.has(button)) observer.observe(button);
  });
  document.addEventListener("pointermove", event => {
    if (event.pointerType === "touch") return;
    pointer = event;
    schedule();
  }, {passive: true});
  document.documentElement.addEventListener("pointerleave", reset);
  window.addEventListener("scroll", schedule, {passive: true});
  window.addEventListener("resize", schedule);
  document.addEventListener("visibilitychange", schedule);
  motion.addEventListener("change", () => {
    if (!motion.matches) {
      for (const [el, state] of visible) {
        el.style.removeProperty("--shine-x");
        el.style.removeProperty("--shine-y");
        state.x = .67;
        state.y = .38;
      }
    }
    reset();
  });
})();
