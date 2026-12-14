"use strict";

(() => {
  const groups = {
    search: {
      columns: ["Kern", "Rust", "Blood"],
      intro: "Search 3,725 source files or scan 40 compressed files.",
      note: "Kern uses lgrep with zstd for compressed input and lfind for file listing. The other tools are ripgrep and bgrep. Binary sizes cover the search tools only.",
      rows: [["literal", "Find “fn ”"], ["matching", "Matching files"], ["lines", "Count lines"],
        ["files", "List files"], ["compressed", "Search .zst files"], ["literal", "Binary size", "bytes"]]
    },
    find: {
      columns: ["Kern", "Rust", "Blood"],
      intro: "Find paths across 395,600 files, directories and links.",
      note: "lfind, fd and bfd returned the same paths after sorting. Kern uses a filename pattern for the numbered Rust files.",
      rows: [["default", "Visible paths"], ["unrestricted", "All paths"], ["jpg", "JPEG files"],
        ["links", "Symbolic links"], ["suffix", "Digit before .rs"], ["empty", "Empty files"]]
    },
    disk: {
      columns: ["Program", "Time", "Peak memory"],
      intro: "Add up the sizes of 3,725 files in a directory tree.",
      note: "Apparent file size, excluding directory metadata. Each program reported the same total after normalization. Memory is the median peak per run.",
      programs: {Kern: "Kern", Blood: "Blood · bdu", C: "C · GNU du", Go: "Go · gdu",
        dust: "Rust · dust", diskus: "Rust · diskus", dua: "Rust · dua"}
    },
    json: {
      columns: ["Kern", "C", "Blood"],
      intro: "Query 235,000 JSON records or build an object from 5,000 entries.",
      note: "Kern reads a fixed field order with unescaped strings. jq and bjq are general query tools. Sorting keys leaves a single name unchanged.",
      rows: [["name", "Read names"], ["sorted", "Names with -S"], ["project", "Filter and select"],
        ["compact", "Compact JSON"], ["entries", "From entries"]]
    },
    text: {
      columns: ["Kern", "C", "Blood"],
      intro: "Process one million rows of comma-separated numbers.",
      note: "Kern uses a program written for these three columns. mawk and bawk interpret the equivalent expressions.",
      rows: [["sum", "Sum a column"], ["first", "Print first field"], ["count", "Count by key"],
        ["regex", "Match 5xx"], ["status404", "Match 404"]]
    }
  };

  const table = document.querySelector("#workloads");
  const tabs = document.querySelectorAll("[data-suite]");
  const format = (n, unit) => {
    if (unit === "bytes") return (n / 1024).toLocaleString("en-US", {maximumFractionDigits: 1}) + " KiB";
    if (unit === "rss") return (n / 1024).toFixed(2) + " MiB";
    return n.toFixed(2) + " ms";
  };

  function draw(key) {
    const group = groups[key];
    const disk = group.programs;
    const headings = disk ? group.columns : ["Task", ...group.columns];
    const rows = disk ? Object.entries(kernData.cli.apparent)
      .sort((a, b) => a[1].wall - b[1].wall)
      .map(([tool, values]) => [disk[tool], [values.wall, values.rss], ["wall", "rss"]])
      : group.rows.map(([id, label, unit = "wall"]) => {
        const data = kernData.cli[id] || kernData.utilities[id];
        return [label, group.columns.map(tool => data[tool][unit]), group.columns.map(() => unit)];
      });
    for (const tab of tabs) tab.setAttribute("aria-pressed", tab.dataset.suite === key);
    document.getElementById("suite-description").textContent = group.intro;
    document.getElementById("suite-note").textContent = "Median times on Linux. Lower is better. " + group.note;
    table.tHead.replaceChildren();
    table.tBodies[0].replaceChildren();
    const head = table.tHead.insertRow();
    headings.forEach(label => {
      const cell = document.createElement("th");
      cell.scope = "col";
      languages.label(cell, label);
      head.append(cell);
    });
    for (const [name, values, units] of rows) {
      const tr = table.tBodies[0].insertRow();
      const label = document.createElement("th");
      label.scope = "row";
      languages.label(label, name);
      tr.append(label);
      values.forEach((n, i) => {
        const cell = tr.insertCell();
        const field = disk ? rows.map(row => row[1][i]) : values;
        const max = Math.max(...field);
        if (n === languages.winner(field)) cell.className = "winner";
        cell.textContent = format(n, units[i]);
        const bar = document.createElement("i");
        bar.style.width = n / max * 100 + "%";
        cell.append(bar);
      });
    }
  }
  for (const tab of tabs) tab.onclick = () => draw(tab.dataset.suite);
  draw("search");
})();

// Compare only implementations that ran the same task. Keep distinct
// runtimes and compiler configurations separate in the selector.
(() => {
  const peer = document.getElementById("peer");
  const measure = document.getElementById("pair-measure");
  const options = document.getElementById("pair-options");
  const query = new URLSearchParams(location.search);
  if (["cpu", "rss"].includes(query.get("measure"))) measure.value = query.get("measure");
  const body = document.querySelector("#paired tbody");
  const field = Object.values(raceData.field.cases);
  const names = new Set([...Object.keys(kernData.metrics), ...field.map(row => row.name), "Blood"]);
  names.delete("Kern");
  names.delete("Strict");
  const labels = {Zero: "Zero-lang", ObjC: "Objective-C", "ASM x86-64": "Assembly (x86-64)"};
  for (const name of [...names].sort((a, b) => a.localeCompare(b))) {
    peer.add(new Option(labels[name] || name, name));
  }
  const requested = query.get("compare");
  peer.value = names.has(requested) ? requested : "Python";

  function add(label, path, a, b, unit, digits) {
    if (!Number.isFinite(a) || !Number.isFinite(b)) return;
    const row = body.insertRow();
    const heading = document.createElement("th");
    heading.scope = "row";
    const link = document.createElement("a");
    link.href = path;
    link.textContent = label;
    heading.append(link);
    row.append(heading);
    for (const n of [a, b]) {
      const text = n.toLocaleString("en-US", {maximumFractionDigits: digits, minimumFractionDigits: digits});
      const cell = row.insertCell();
      cell.textContent = text + unit;
      if (n === languages.winner([a, b])) cell.className = "winner";
    }
  }

  function compare() {
    const name = peer.value;
    const scores = kernData.metrics[name];
    const impl = field.find(row => row.name === name);
    const notes = [];
    body.replaceChildren();
    languages.label(document.getElementById("kern-title"), "Kern");
    languages.label(document.getElementById("peer-title"), name, labels[name] || name);
    if (scores) {
      for (const [key, label] of [["program", "Tokens / program"], ["task", "Tokens / task"],
        ["result", "Tokens / pass"], ["build", "Clamp build"], ["process", "Clamp run"],
        ["rss", "Clamp memory"], ["bytes", "Clamp binary"]]) {
        const [unit, digits] = measures[key];
        add(label, unit ? "https://github.com/ParkerrDev/kern/blob/master/docs/measurements.md#original-clamp-benchmark-pilot" : "https://github.com/ParkerrDev/kern/blob/master/docs/tokens.md",
          kernData.metrics.Kern[key], scores[key], unit, digits);
      }
      if (name === "Cobalt") notes.push("Cobalt uses co 0.7.1 with LLVM 16.");
      if (name === "HolyC") notes.push("HolyC uses the Linux hcc port.");
      notes.push("Both submissions passed all 112 cases across three programs. Task and pass counts include the brief. Prompts beyond that brief and agent retries were unmeasured.");
    }
    if (impl) {
      for (const key of ["large", "small"]) {
        add(raceData.field[key].pairs.toLocaleString("en-US") + " word pairs", "levenshtein-field.csv",
          raceData.field.cases.kern[key].ms, impl[key].ms, " ms", 2);
      }
      notes.push("Word pairs use three runs per implementation.");
    }
    const metric = measure.value;
    const memory = metric === "rss";
    options.hidden = true;
    for (const [key, label] of [["literal", "Literal search"], ["empty", "Find empty files"],
      ["apparent", "Disk usage"], ["project", "Filter JSON"], ["sum", "Sum a column"]]) {
      const task = kernData.cli[key] || kernData.utilities[key];
      if (!task[name]) continue;
      options.hidden = false;
      const file = key === "literal" ? "utility-results.csv" : "cli.csv";
      add(label, file, task.Kern[metric], task[name][metric], memory ? " KiB" : " ms", memory ? 0 : 2);
    }
    if (!options.hidden) {
      if (name === "Blood") notes.push("These are released tools. We have no matched Blood compiler or source token measurements.");
      notes.push("One task per shared command-line group. See Everyday tasks for tool differences.");
      if (metric === "cpu") notes.push("CPU time adds user and system time across workers.");
      if (memory) {
        notes.push("Memory shows median peak RSS.");
        if (kernData.utilities.literal[name]) notes.push("Literal search uses sampled process totals and may miss brief peaks.");
      }
    }
    document.getElementById("pair-note").textContent = notes.join(" ");
  }
  function update() {
    compare();
    if (location.protocol === "https:" || location.protocol === "http:") {
      const url = new URL(location.href);
      url.searchParams.set("compare", peer.value);
      if (options.hidden || measure.value === "wall") url.searchParams.delete("measure");
      else url.searchParams.set("measure", measure.value);
      url.hash = "compare";
      history.replaceState(history.state, "", url);
    }
  }
  peer.addEventListener("change", update);
  measure.addEventListener("change", update);
  compare();
  document.getElementById("compare").hidden = false;
})();

// Keep the inventory useful even for languages without a runnable fixture.
(() => {
  const candidates = ["Rails"];
  const marks = document.createElement("div");
  marks.className = "marks";
  for (const name of candidates) {
    if (kernData.metrics[name]) continue;
    const item = document.createElement("span");
    languages.label(item, name, name === "Rails" ? "Ruby on Rails" : name);
    marks.append(item);
  }
  $("coverage").append(marks);
})();
