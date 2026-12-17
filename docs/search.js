"use strict";

(() => {
  const dialog = document.getElementById("site-search");
  const trigger = document.getElementById("open-search");
  const input = dialog.querySelector("input");
  const results = document.getElementById("site-results");
  const empty = dialog.querySelector("p");
  const links = [
    ["Agent setup", "#start"], ["Try a proof", "#example"], ["Head to head", "leaderboard.html#compare"], ["Pareto frontier", "leaderboard.html#pareto"],
    ["Levenshtein distance · Race the field", "#distance"], ["Assembly vs Metal", "research.html#assembly"], ["Memory safety", "#memory-safety"], ["Research", "research.html"],
    ["Run the benchmarks", "leaderboard.html#run"],
    ["Language Index", "leaderboard.html"], ["Acceptance ledger", "status.html"],
    ["WebAssembly demo", "web/index.html"], ["Language guide", document.getElementById("guide").href]
  ];
  document.addEventListener("studies-ready", () => {
    for (const link of document.querySelectorAll("#coverage-peers a")) {
      links.push(["Metal vs " + link.textContent, link.href]);
    }
    if (dialog.open) search();
  }, {once: true});
  for (const title of document.querySelectorAll("section[id] h2, details[id] > summary")) {
    const section = title.closest("section[id], details[id]");
    const href = "#" + section.id;
    if (!links.some(([, url]) => url === href)) links.push([title.textContent.trim(), href]);
  }

  function search() {
    const words = input.value.toLowerCase().trim().split(/\s+/);
    results.replaceChildren();
    for (const [name, href] of links) {
      if (!words.every(word => name.toLowerCase().includes(word))) continue;
      const link = document.createElement("a");
      link.href = href;
      link.textContent = name;
      results.append(link);
    }
    empty.hidden = !!results.childElementCount;
    results.scrollTop = 0;
  }

  function open() {
    input.value = "";
    search();
    dialog.showModal();
    input.focus();
  }
  trigger.hidden = false;
  if (/Mac|iPhone|iPad/.test(navigator.platform)) trigger.querySelector("kbd").textContent = "⌘ K";
  trigger.onclick = open;
  input.oninput = search;
  dialog.querySelector("button").onclick = () => dialog.close();
  dialog.querySelector("form").onsubmit = event => {
    event.preventDefault();
    results.firstElementChild?.click();
  };
  results.onclick = event => {
    if (event.target.closest("a")) dialog.close();
  };
  document.addEventListener("keydown", event => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (dialog.open) dialog.close();
      else open();
    }
    if (!dialog.open || !["ArrowUp", "ArrowDown"].includes(event.key)) return;
    event.preventDefault();
    const active = document.activeElement;
    if (event.key === "ArrowDown") {
      (active.closest("#site-results") ? active.nextElementSibling : results.firstElementChild)?.focus();
    } else if (active.closest("#site-results")) {
      (active.previousElementSibling || input).focus();
    }
  });
})();
