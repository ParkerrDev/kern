(() => {
  // The static host on the custom domain ignores byte ranges. Pages supports seeking.
  function prepareFilm(video) {
    const source = video.querySelector("source");
    if (/^(www[.])?(metal-lang[.](org|com)|slop-lang[.]org)$/.test(location.hostname)) {
      const mirror = source.cloneNode();
      const local = new URL(source.src);
      mirror.src = "https://parkerrdev.github.io/metal-lang" + local.pathname + local.search;
      video.prepend(mirror);
    }
    video.preload = "metadata";
    video.load();
  }

  if (!document.getElementById("watch")) {
    prepareFilm(document.querySelector("video"));
    return;
  }

  const watch = document.getElementById("watch");
  watch.addEventListener("click", event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const video = document.createElement("video");
    if (!video.canPlayType("video/mp4")) return;
    event.preventDefault();
    const dialog = document.createElement("dialog");
    dialog.className = "film";
    dialog.setAttribute("aria-label", "Metal film");
    const close = document.createElement("button");
    close.textContent = "Close ×";
    close.onclick = () => dialog.close();
    dialog.onclick = e => { if (e.target === dialog) dialog.close() };
    dialog.onclose = () => { video.pause(); dialog.remove(); watch.focus() };
    const source = document.createElement("source");
    source.type = "video/mp4";
    source.src = new URL("film.mp4?v=e8ca830a1f92", watch.href).href;
    video.append(source);
    prepareFilm(video);
    video.playsInline = video.controls = true;
    video.setAttribute("aria-label", "Metal in 2 minutes and 15 seconds. Benchmarks, code changes, Vetro’s glass renderer and wing design. Instrumental heavy metal and on-screen text.");
    const chapters = document.createElement("a");
    chapters.href = watch.href;
    chapters.textContent = "Chapters and data";
    dialog.append(video, close, chapters);
    document.body.append(dialog);
    dialog.showModal();
    video.play().catch(() => {});
  });
})();
