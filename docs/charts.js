"use strict";

(() => {
  const contests = standings.collect(metalData, metalRace);
  const goals = Object.entries(standings.objectives);
  const objective = $("objective");
  for (const [key, title] of goals) objective.add(new Option(title, key));

  function showBoard() {
    const rows = standings.rank(contests, objective.value);
    const body = $("ranking").tBodies[0];
    body.replaceChildren();
    const overall = objective.value === "all";
    $("rank-coverage").hidden = !overall;
    const width = goals.length;
    for (const row of rows) {
      const tr = body.insertRow();
      if (row.rank === 1 && rows[1]?.rank > 1) tr.className = "winner";
      tr.insertCell().textContent = row.rank;
      const title = document.createElement("th");
      title.scope = "row";
      languages.label(title, row.name, row.name === "Zero" ? "ZeroLang" : row.name);
      tr.append(title);
      const cell = tr.insertCell();
      const track = document.createElement("span");
      const bar = document.createElement("i");
      track.className = "track";
      bar.style.width = row.score + "%";
      track.append(bar);
      cell.append(track, row.score.toFixed(1));
      if (overall) tr.insertCell().textContent = row.coverage + "/" + width;
      tr.insertCell().textContent = row.count;
    }
    const tests = contests.filter(c => overall || c.objective === objective.value).length;
    $("rank-count").textContent = rows.length + " languages · " + tests + " tests · " +
      (overall ? width + " goals, weighted equally where measured." : objective.selectedOptions[0].text + " only.");
  }
  objective.onchange = showBoard;
  showBoard();

  $("scoring").addEventListener("toggle", () => {
    if ($("rank-data").hasAttribute("href")) return;
    const lines = [["Family", "Test", "Goal", "Unit", "Language", "Program", "Value", "Language point share"]];
    for (const {family, task, objective, unit, field} of contests) {
      const scores = standings.points(field);
      for (const [program, value] of field) {
        const name = languages.language(program);
        lines.push([family, task, standings.objectives[objective], unit, name, program, value, scores.get(name)]);
      }
    }
    const csv = lines.map(row => row.map(v => '"' + String(v).replaceAll('"', '""') + '"').join(",")).join("\n");
    $("rank-data").href = URL.createObjectURL(new Blob([csv], {type: "text/csv"}));
  });
})();

(() => {
  const select = $("tradeoff");
  const point = $("point");
  const plot = $("scatter");
  const axes = {
    ms: ["Run time", "ms"], cpu: ["CPU time", "ms"], rss: ["Memory", "KiB"],
    tokens: ["Source", "tokens"], proof: ["Proof time", "ms"], bytes: ["Executable", "B"],
    build: ["Build time", "ms"], process: ["Launch to exit", "µs"]
  };
  const plots = [];
  function add(title, rows, x, y) {
    const data = rows.map(([name, values]) => ({name, x: values[x], y: values[y]}));
    const label = title + " · " + axes[x][0] + " / " + axes[y][0].toLowerCase();
    select.add(new Option(label, plots.length));
    plots.push({field: standings.pareto(data), x: axes[x], y: axes[y]});
  }
  for (const [key, words] of [["large", 88], ["small", 72]]) {
    const rows = Object.values(metalRace.field.cases).map(row => [row.name, row[key]]);
    add(words + " words", rows, "ms", "rss");
    add(words + " words", rows, "cpu", "rss");
  }
  const clamp = Object.entries(metalData.metrics).map(([name, v]) => [name === "Strict" ? "Metal Lang strict" : name, v]);
  for (const [key, label] of [["clamp", "Clamp"], ["median", "Median"], ["between", "Interval membership"], ["original", "Original clamp"]]) {
    const rows = key === "original" ? clamp : Object.entries(metalData.matched[key])
      .map(([name, v]) => [name === "Strict" ? "Metal Lang strict" : name, v]);
    add(label, rows, "process", "rss");
    add(label, rows, "build", "process");
    add(label, rows, "build", "bytes");
  }
  const programs = Object.values(metalRace.oriented.cases).map(v => [v.name, {...v, ...v.large}]);
  add("Pair direction", programs, "ms", "tokens");
  add("Pair direction", programs, "build", "bytes");
  for (const [key, label] of [["induction", "Addition"], ["sequences", "List length"], ["sets", "Set union"]]) {
    const rows = metalData[key].results.map(([name, proof, tokens, cpu, rss]) => [name, {proof, tokens, cpu, rss}]);
    add(label, rows, "proof", "tokens");
    add(label, rows, "proof", "rss");
  }
  const cli = {
    literal: "Literal search", matching: "Matching files", lines: "Count lines", alternatives: "Three terms",
    files: "List files", paths: "All paths", jpg: "JPEG files", links: "Symbolic links", default: "Visible paths",
    unrestricted: "All files", suffix: "Filename pattern", empty: "Empty files", compressed: "Compressed search",
    apparent: "Disk usage", name: "Read names", sorted: "Sort names", project: "Filter JSON", compact: "Compact JSON",
    entries: "From entries", sum: "Column sum", first: "First field", count: "Count by key", regex: "Match 5xx", status404: "Match 404"
  };
  for (const [key, tools] of Object.entries({...metalData.utilities, ...metalData.cli})) {
    const rows = Object.entries(tools).map(([name, v]) => [name, {...v, ms: v.wall}]);
    add(cli[key], rows, "ms", "rss");
    add(cli[key], rows, "ms", "cpu");
  }

  let view;
  const format = (n, unit) => n.toLocaleString("en-US", {maximumFractionDigits: 7}) + " " + unit;
  function inspect() {
    const row = view.field.find(p => p.name === point.value);
    for (const dot of plot.querySelectorAll("button")) {
      const selected = dot.dataset.name === point.value;
      dot.setAttribute("aria-pressed", selected);
      if (selected) {
        const label = $("point-tag");
        languages.label(label, row.name);
        label.style.left = dot.style.left;
        label.style.bottom = dot.style.bottom;
        label.classList.toggle("right", parseFloat(dot.style.left) > 55);
        label.classList.toggle("below", parseFloat(dot.style.bottom) > 85);
      }
    }
    languages.label($("point-status"), row.name, row.name + (row.better.length ? " is off the frontier" : " is on the frontier"));
    $("point-values").textContent = format(row.x, view.x[1]) + " · " + format(row.y, view.y[1]);
    const appearances = plots.flatMap(plot => plot.field.filter(p => p.name === row.name));
    const efficient = appearances.filter(p => !p.better.length).length;
    $("frontier-count").textContent = row.name + " on the frontier in " + efficient + " of " +
      appearances.length + " measured views";
    $("frontier-share").querySelector("i").style.width = (100 * efficient / appearances.length) + "%";
    const count = row.better.length;
    $("point-info").textContent = count
      ? row.better[0] + (count > 1 ? " and " + (count - 1) + " more" : "") +
        (count > 1 ? " improve" : " improves") + " at least one measure without losing on the other."
      : row.beaten ? row.name + " is at least as good on both measures and better on one against " +
        row.beaten + " of " + (view.field.length - 1) + " other programs."
      : "No program in this view beats " + row.name + " without giving something up.";
  }

  // Use the measured coordinates, with equal spacing for equal ratios.
  function axis(key, title) {
    const values = view.field.map(row => Math.log10(row[key]));
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = Math.max(0.01, max - min);
    const scale = n => 50 + 86 * (Math.log10(n) - (min + max) / 2) / span;
    const vertical = key === "y";
    $(vertical ? "vertical" : "horizontal").textContent = title.join(" · ");
    const ticks = [];
    if (max - min < 0.7) {
      ticks.push(Math.min(...view.field.map(row => row[key])));
      if (max > min) ticks.push(Math.max(...view.field.map(row => row[key])));
    } else {
      for (let exp = Math.floor(min) - 1; exp <= Math.ceil(max); exp++) {
        for (const step of (span > 2 ? [1] : span > 1 ? [1, 3] : [1, 2, 5])) {
          const n = step * 10 ** exp;
          if (scale(n) > 1 && scale(n) < 99) ticks.push(n);
        }
      }
    }
    for (const n of ticks) {
      const tick = document.createElement("span");
      tick.className = "tick " + key;
      tick.style[vertical ? "bottom" : "left"] = scale(n) + "%";
      tick.dataset.value = Intl.NumberFormat("en-US", {notation: "compact", maximumSignificantDigits: 3}).format(n);
      plot.append(tick);
    }
    return scale;
  }

  function draw() {
    view = plots[select.value];
    const last = point.value;
    const rows = view.field.slice().sort((a, b) => a.x - b.x || a.y - b.y);
    point.replaceChildren(...rows.map(row => new Option(row.name, row.name)));
    point.value = rows.find(row => row.name === last)?.name ??
      rows.find(row => row.name === "Metal Lang")?.name ?? rows[0].name;
    plot.replaceChildren();
    const x = axis("x", view.x);
    const y = axis("y", view.y);
    const frontier = rows.filter(row => !row.better.length);
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 100 100");
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", "M" + x(frontier[0].x) + " 0 " +
      frontier.map(row => "H" + x(row.x) + " V" + (100 - y(row.y))).join(" ") + " H100");
    svg.append(path);
    const tag = document.createElement("span");
    tag.id = "point-tag";
    plot.append(svg, tag);
    for (const row of rows) {
      const dot = document.createElement("button");
      dot.className = row.better.length ? "point" : "point efficient";
      dot.dataset.name = row.name;
      dot.setAttribute("aria-label", [row.name, format(row.x, view.x[1]), format(row.y, view.y[1])].join(", "));
      dot.style.left = x(row.x) + "%";
      dot.style.bottom = y(row.y) + "%";
      dot.onclick = () => {
        point.value = row.name;
        point.dispatchEvent(new Event("change"));
      };
      dot.onfocus = dot.onclick;
      plot.append(dot);
    }
    $("frontier-note").textContent = frontier.length + " of " + rows.length +
      " programs on this frontier. Each view pairs two measures for one workload. Both axes use log scales.";
    inspect();
  }
  point.onchange = inspect;
  select.onchange = draw;
  draw();
})();
