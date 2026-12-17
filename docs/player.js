"use strict";

(() => {
  const el = id => document.getElementById(id);
  const source = el("race-source");
  const metric = el("race-metric");
  const sizes = document.querySelectorAll("[data-size]");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  let size = "large";
  let paused = false;
  let visible = true;
  const lanes = el("lanes");
  const toggle = el("race-toggle");

  function playback() {
    lanes.classList.toggle("paused", paused || !visible || document.hidden);
    toggle.textContent = paused ? "Resume" : "Pause";
    toggle.setAttribute("aria-label", toggle.textContent + " race");
  }

  toggle.onclick = () => {
    paused = !paused;
    playback();
  };
  document.addEventListener("visibilitychange", playback);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      playback();
    }).observe(lanes);
  }


  function lane(row, duration, maximum, minimum) {
    const item = document.createElement("li");
    const icon = languages.icon(row.name);
    const name = document.createElement("span");
    const value = document.createElement("span");
    const track = document.createElement("span");
    const runner = document.createElement("i");
    const neutral = languages.language(row.name) === "Metal" ? "#a6afa9" : row.color;
    item.style.setProperty("--runner", neutral);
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
    lanes.append(item);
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
    const matched = ["myers", "rows"].includes(source.value);
    const field = source.value === "field";
    const animate = !motion.matches && ["ms", "cpu", "build", "buildCpu"].includes(metric.value);
    // One time scale for every lane. A slower program takes proportionally longer.
    const factor = 520 / entries[0].value;
    toggle.hidden = !animate;
    // Observed order is descriptive. A small median gap does not establish a winner.
    el("race-scope").querySelector("span").textContent = matched
      ? "ASM uses a C driver. This race is separate from the Language Index."
      : field ? "Mixed algorithms. These times cannot rank languages."
      : "Archived study. Excluded from the Language Index.";
    const pairs = data[size].pairs.toLocaleString("en-US");
    const title = distanceRace.metrics[metric.value];
    const input = ["ms", "cpu", "rss"].includes(metric.value);
    for (const button of sizes) {
      button.setAttribute("aria-pressed", button.dataset.size === size);
      button.disabled = !input;
    }
    const log = !animate && (field || matched) && entries[0].value > 0 && entries.at(-1).value > entries[0].value;
    el("race-heading").textContent = title + " · " + entries.length + " programs" +
      (log ? " · Log scale" : "");
    el("race-method").textContent = matched
      ? pairs + " pairs. Same algorithm and inputs. All answers matched."
      : (input ? pairs + " pairs · " : "") + source.selectedOptions[0].textContent + " · Earlier study";
    el("race-csv").href = distanceRace.files[source.value] + ".csv";
    el("race-note").textContent = (log ? "Lower values are farther left. " : animate ? "Faster runs cross sooner. " : "Shorter bars are better. ") +
      (["bytes","tokens"].includes(metric.value) ? "" : "Median of " + data.rounds + " runs · ") +
      (matched ? "Two sessions · " : "") + data.model + " · Linux" + (field || matched ? " · " + data.finished.slice(0,10) + " UTC · " + data.revision.slice(0,8) : "") +
      (matched ? ". Shared machine. Close timings can change order." : "");
    lanes.replaceChildren();
    playback();
    for (const row of entries) lane(row, animate ? row.value * factor : 0, entries.at(-1).value, log ? entries[0].value : 0);
  }

  source.onchange = metric.onchange = render;
  for (const button of sizes) button.onclick = () => { size = button.dataset.size; render(); };
  motion.onchange = render;
  render();
})();
