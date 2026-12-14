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
      cell.textContent = label;
      head.append(cell);
    });
    for (const [name, values, units] of rows) {
      const tr = table.tBodies[0].insertRow();
      const label = document.createElement("th");
      label.scope = "row";
      label.textContent = name;
      tr.append(label);
      values.forEach((n, i) => {
        const cell = tr.insertCell();
        const max = disk ? Math.max(...rows.map(row => row[1][i])) : Math.max(...values);
        if (disk ? name === "Kern" : group.columns[i] === "Kern") cell.className = "kern";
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
