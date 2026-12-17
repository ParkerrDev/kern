"use strict";

(() => {
  const el = id => document.getElementById(id);
  const source = el("race-source");
  const metric = el("race-metric");
  const sizes = document.querySelectorAll("[data-size]");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  let size = "large";

  function lane(row, duration, maximum, winner, minimum) {
    const item = document.createElement("li");
    const icon = languages.icon(row.name);
    const name = document.createElement("span");
    const value = document.createElement("span");
    const track = document.createElement("span");
    const runner = document.createElement("i");
    const wins = row.value === winner;
    const neutral = languages.language(row.name) === "Metal" ? "#a6afa9" : row.color;
    item.style.setProperty("--runner", wins ? "var(--win)" : neutral);
    item.classList.toggle("winner", wins);
    name.textContent = row.name;
    value.textContent = row.label;
    value.className = "lane-value";
    track.setAttribute("aria-hidden", "true");
    track.className = duration ? "lane" : "track";
    if (duration) runner.style.animationDuration = duration + "ms";
    else if (minimum > 0 && maximum > minimum) {
      track.classList.add("log-scale");
      runner.style.left = 100 * Math.log(row.value / minimum) / Math.log(maximum / minimum) + "%";
    } else {
      runner.style.width = 100 * row.value / maximum + "%";
      runner.style.backgroundColor = "var(--runner)";
    }
    track.append(runner);
    item.append(icon, name, value, track);
    el("lanes").append(item);
  }

  function render() {
    const data = source.value === "original" ? metalRace : metalRace[source.value];
    const choice = metric.value;
    const options = [];
    for (const [key, title] of Object.entries(distanceRace.metrics)) {
      if (distanceRace.rows(data, size, key).length) options.push(new Option(title, key));
    }
    metric.replaceChildren(...options);
    metric.value = options.some(o => o.value === choice) ? choice : "ms";
    const entries = distanceRace.rows(data, size, metric.value);
    const field = source.value === "field";
    const elapsed = field && metric.value === "ms";
    for (const panel of document.querySelectorAll("[data-control]")) {
      panel.hidden = !elapsed || panel.dataset.control !== size;
    }
    el("race-result").hidden = elapsed;
    const animate = !field && !motion.matches && ["ms", "cpu", "build", "buildCpu"].includes(metric.value);
    const factor = 240 / entries[0].value;
    const metallang = entries.find(row => row.key === "kern");
    const winner = languages.winner(entries.map(row => row.value));
    const pairs = data[size].pairs.toLocaleString("en-US");
    const title = distanceRace.metrics[metric.value];
    const input = ["ms", "cpu", "rss"].includes(metric.value);
    for (const button of sizes) {
      button.setAttribute("aria-pressed", button.dataset.size === size);
      button.disabled = !input;
    }
    const log = field && entries[0].value > 0 && entries.at(-1).value > entries[0].value;
    el("race-heading").textContent = title + " · " + entries.length + " programs" +
      (log ? " · Log scale" : "");
    languages.label(el("race-result"), metallang.name, metallang.name + "  " + metallang.label);
    el("race-result").classList.toggle("winner", !field && metallang.value === winner);
    el("race-method").textContent = (input ? pairs + " word pairs. " : "") +
      (source.value === "field" ? `All ${entries.length} outputs matched. Three launches per program give a rough ordering. These results do not count toward the Language Index.` :
      source.selectedOptions[0].textContent + ". Results from a separate study.");
    el("race-csv").href = distanceRace.files[source.value] + ".csv";
    el("race-note").textContent = (log ? "Lower values sit farther left. Equal distances show equal ratios. " : animate ? "One crossing per run. All lanes use the same time scale. " : "Shorter bars are better. ") +
      (["bytes","tokens"].includes(metric.value) ? "" : "Median of " + data.rounds + " runs · ") +
      data.model + " · Linux" + (field ? " · " + data.finished.slice(0,10) + " UTC" : " · Earlier study");
    el("lanes").replaceChildren();
    for (const row of entries) lane(row, animate ? row.value * factor : 0, entries.at(-1).value, field ? null : winner, log ? entries[0].value : 0);
  }

  source.onchange = metric.onchange = render;
  for (const button of sizes) button.onclick = () => { size = button.dataset.size; render(); };
  motion.onchange = render;
  render();
})();
