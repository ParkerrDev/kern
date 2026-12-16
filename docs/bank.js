(() => {
  // The static host on the custom domain ignores byte ranges. Pages supports seeking.
  function prepareFilm(video) {
    const source = video.querySelector("source");
    if (["slop-lang.org", "www.slop-lang.org"].includes(location.hostname)) {
      const mirror = source.cloneNode();
      const local = new URL(source.src);
      mirror.src = "https://parkerrdev.github.io/metal-lang" + local.pathname + local.search;
      video.prepend(mirror);
    }
    video.preload = "metadata";
    video.load();
  }

  const bank = document.getElementById("bank");
  if (!bank) {
    prepareFilm(document.querySelector("video"));
    return;
  }
  const feed = document.getElementById("feed");
  const pig = document.getElementById("pig");
  const receipt = bank.querySelector(".receipt");
  const trial = document.getElementById("trial-result");
  const initial = { image: pig.src, alt: pig.alt, message: receipt.textContent, action: feed.textContent };
  const surface = bank.querySelector("canvas");
  const motion = matchMedia("(prefers-reduced-motion: no-preference)");
  const atlas = new Image();
  let pending, rounds;

  function load() {
    if (!pending) {
      pending = Promise.all(["round0", "round1", "scatter"].map(async name => {
        const response = await fetch("bank/" + name + ".wasm");
        if (!response.ok) throw new Error(name);
        const { instance } = await WebAssembly.instantiate(await response.arrayBuffer());
        return instance.exports.main;
      })).then(result => { rounds = result }, () => { pending = null });
    }
    if (!atlas.src && motion.matches) atlas.src = "bank/toss.webp?v=25713aecc259";
    return pending;
  }

  async function animate(breaks) {
    const target = new Image();
    target.src = breaks ? "bank/splat.webp?v=e42e3584ae2b" : "bank/fixed.webp?v=15a995808d74";
    const ctx = surface.getContext("2d");
    if (motion.matches && ctx) {
      await Promise.race([atlas.decode().catch(() => {}), new Promise(done => setTimeout(done, 450))]);
      if (atlas.naturalWidth === 4096 && atlas.naturalHeight === 4096) {
        pig.hidden = true;
        surface.hidden = false;
        await new Promise(done => {
          const start = performance.now();
          function paint(now) {
            const t = Math.max(0, (now - start) / (breaks ? 1330 : 915));
            const frame = Math.min(47, Math.floor(48 * t));
            // Frames 48 to 63 replace the falling coin with +1 on the way back.
            const pose = breaks ? frame : 47 - frame;
            const i = !breaks && pose < 16 ? pose + 48 : pose;
            ctx.clearRect(0, 0, 512, 512);
            ctx.drawImage(atlas, 512 * (i % 8), 512 * (i >> 3), 512, 512, 0, 0, 512, 512);
            if (t < 1 && motion.matches) requestAnimationFrame(paint);
            else done();
          }
          requestAnimationFrame(paint);
        });
      }
    }
    await target.decode().catch(() => {});
    if (target.naturalWidth) {
      pig.src = target.src;
      pig.alt = breaks ? "Shattered titanium and a splash of molten metal" : "The repaired piggy bank with a plus one coin";
    }
    if (target.naturalWidth || surface.hidden) {
      surface.hidden = true;
      pig.hidden = !target.naturalWidth;
    }
  }

  function reset() {
    bank.classList.remove("fixed");
    surface.hidden = true;
    pig.src = initial.image;
    pig.alt = initial.alt;
    pig.hidden = false;
    receipt.textContent = initial.message;
    trial.textContent = "−1 → ?";
    feed.firstElementChild.textContent = initial.action;
  }

  feed.hidden = false;
  bank.querySelector(".toy").addEventListener("click", () => feed.click());
  feed.addEventListener("pointerenter", load);
  feed.addEventListener("focus", load);
  feed.addEventListener("click", async () => {
    if (bank.classList.contains("tossing")) return;
    if (bank.classList.contains("fixed")) return reset();
    bank.classList.add("tossing");
    feed.setAttribute("aria-disabled", "true");
    try {
      const repair = bank.classList.contains("broken");
      receipt.textContent = repair ? "Running the repaired function…" : "Trying −1 on the first function…";
      await load();
      if (!rounds) throw new Error("unavailable");
      const [first, second, scatter] = rounds;
      const result = (repair ? second : first)(-1n);
      const breaks = scatter(result, 250n, 100000n, 0n) !== 0n;
      await animate(breaks);
      bank.classList.toggle("broken", breaks);
      bank.classList.toggle("fixed", !breaks);
      trial.textContent = "−1 → " + String(result).replace("-", "−") + (breaks ? " ✗" : " ✓");
      feed.firstElementChild.textContent = breaks ? "Fix the pig" : "Reset demo";
      receipt.textContent = breaks
        ? "It returned −1. A distance can’t be negative. The function just copied its input."
        : "Metal Lang added a test for −1, changed the code and proved the fix. Now −1 gives 1.";
    } catch {
      receipt.textContent = "Couldn’t run the WebAssembly demo. Open the proof trace below to see both rounds.";
    } finally {
      bank.classList.remove("tossing");
      feed.removeAttribute("aria-disabled");
    }
  });

  const watch = document.getElementById("watch");
  watch.addEventListener("click", event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const video = document.createElement("video");
    if (!video.canPlayType("video/mp4")) return;
    event.preventDefault();
    const dialog = document.createElement("dialog");
    dialog.className = "film";
    dialog.setAttribute("aria-label", "Metal Lang film");
    const close = document.createElement("button");
    close.textContent = "Close ×";
    close.onclick = () => dialog.close();
    dialog.onclick = e => { if (e.target === dialog) dialog.close() };
    dialog.onclose = () => { video.pause(); dialog.remove(); watch.focus() };
    const source = document.createElement("source");
    source.type = "video/mp4";
    source.src = new URL("film.mp4?v=201ed0b53d0f", watch.href).href;
    video.append(source);
    prepareFilm(video);
    video.playsInline = video.controls = true;
    video.setAttribute("aria-label", "Metal Lang in 2 minutes and 15 seconds. Benchmarks, code changes and wing design. Music and on-screen text.");
    const chapters = document.createElement("a");
    chapters.href = watch.href;
    chapters.textContent = "Chapters and data";
    dialog.append(video, close, chapters);
    document.body.append(dialog);
    dialog.showModal();
    video.play().catch(() => {});
  });
})();
