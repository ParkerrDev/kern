"use strict";

(() => {
  const $ = id => document.getElementById(id);
  const copyButton = $("copy-code");
  const setupModes = document.querySelectorAll(".shell .switch button");
  let copyTimer;

  function resetCopy() {
    clearTimeout(copyTimer);
    copyButton.querySelector("span").textContent = "Copy";
    copyButton.querySelector("use").setAttribute("href", "#copy");
    $("feedback").textContent = "";
  }

  for (const mode of setupModes) {
    mode.addEventListener("click", () => {
      for (const option of setupModes) {
        option.setAttribute("aria-pressed", option === mode);
        $(option.getAttribute("aria-controls")).hidden = option !== mode;
      }
      resetCopy();
    });
  }

  copyButton.addEventListener("click", async () => {
    resetCopy();
    const content = $("agent-prompt").hidden ? $("commands") : $("agent-prompt");
    try {
      await navigator.clipboard.writeText(content.textContent);
      if (content.closest("[hidden]")) return;
      copyButton.querySelector("span").textContent = "Copied";
      copyButton.querySelector("use").setAttribute("href", "#tick");
      copyTimer = setTimeout(resetCopy, 2000);
    } catch {
      if (content.closest("[hidden]")) return;
      const range = document.createRange();
      range.selectNodeContents(content);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      $("feedback").textContent = "Text selected. Use your device’s Copy command.";
    }
  });

  const menu = $("menu");
  menu.hidden = false;
  function closeMenu() { menu.setAttribute("aria-expanded", "false"); }
  menu.addEventListener("click", () => {
    const open = menu.getAttribute("aria-expanded") !== "true";
    menu.setAttribute("aria-expanded", open);
    if (open) $("navigation").querySelector("a").focus();
  });
  document.addEventListener("click", event => {
    if (!menu.contains(event.target)) closeMenu();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
      closeMenu();
      menu.focus();
    }
  });
  document.addEventListener("focusin", event => {
    if (!event.target.closest("header")) closeMenu();
  });

  // The race and navigation are ready immediately. Fetch the full study data
  // as the next section approaches, or when a link points into the studies.
  let ready;
  const near = new IntersectionObserver(entries => {
    if (entries.some(entry => entry.isIntersecting)) loadStudies();
  }, { rootMargin: "400px" });

  function loadStudies() {
    if (ready) return ready;
    near.disconnect();
    const scripts = $("study-scripts").content.querySelectorAll("script");
    ready = Promise.all(Array.from(scripts, source => new Promise(resolve => {
      const script = document.createElement("script");
      script.async = false;
      script.onload = script.onerror = resolve;
      script.src = source.src;
      document.head.append(script);
    })));
    ready.then(() => document.dispatchEvent(new Event("studies-ready")));
    return ready;
  }
  function follow() {
    const hash = location.hash;
    if (!hash && !location.search) return;
    loadStudies().then(() => {
      if (hash && hash === location.hash) $(hash.slice(1))?.scrollIntoView();
    });
  }
  near.observe($("example"));
  window.addEventListener("hashchange", follow);
  follow();
  $("open-search").addEventListener("click", loadStudies);
  $("site-search").addEventListener("focusin", loadStudies);
  for (const link of document.querySelectorAll(".records [data-metric]")) {
    link.addEventListener("click", () => loadStudies().then(() => {
      $("metric").value = link.dataset.metric;
      $("metric").dispatchEvent(new Event("change"));
    }));
  }
})();
