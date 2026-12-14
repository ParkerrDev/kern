"use strict";

(() => {
  const el = id => document.getElementById(id);
  const source = el("race-source");
  const metric = el("race-metric");
  const toggle = el("race-toggle");
  const sizes = document.querySelectorAll("[data-size]");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  let size = "large";
  let playing = !motion.matches;
  let visible = false;
  let animations = [];

  function playback() {
    toggle.textContent = playing ? "Pause" : "Play";
    for (const animation of animations) {
      if (playing && visible && !document.hidden) animation.play();
      else animation.pause();
    }
  }

  function lane(row, duration, maximum, winner) {
    const item = document.createElement("li");
    const icon = languages.icon(row.name);
    const name = document.createElement("span");
    const value = document.createElement("span");
    const track = document.createElement("span");
    const runner = document.createElement("i");
    const wins = row.value === winner;
    const neutral = languages.language(row.name) === "Kern" ? "#a6afa9" : row.color;
    item.style.setProperty("--runner", wins ? "var(--accent)" : neutral);
    item.classList.toggle("winner", wins);
    name.textContent = row.name;
    value.textContent = row.label;
    value.className = "lane-value";
    track.setAttribute("aria-hidden", "true");
    track.className = duration ? "lane" : "track";
    if (!duration) runner.style.width = 100 * row.value / maximum + "%";
    track.append(runner);
    item.append(icon, name, value, track);
    el("lanes").append(item);
    if (duration) {
      const animation = runner.animate(
        [{transform: "translateX(0)"}, {transform: "translateX(100%)"}],
        {duration, iterations: Infinity, direction: "alternate", easing: "linear"}
      );
      animation.pause();
      animations.push(animation);
    }
  }

  function render() {
    const data = source.value === "original" ? raceData : raceData[source.value];
    const choice = metric.value;
    const options = [];
    for (const [key, title] of Object.entries(distanceRace.metrics)) {
      if (distanceRace.rows(data, size, key).length) options.push(new Option(title, key));
    }
    metric.replaceChildren(...options);
    metric.value = options.some(o => o.value === choice) ? choice : "ms";
    const entries = distanceRace.rows(data, size, metric.value);
    const timed = ["ms", "cpu", "build", "buildCpu"].includes(metric.value);
    const factor = 240 / entries[0].value;
    const kern = entries.find(row => row.key === "kern");
    const winner = languages.winner(entries.map(row => row.value));
    const pairs = data[size].pairs.toLocaleString("en-US");
    const title = distanceRace.metrics[metric.value];
    const input = ["ms", "cpu", "rss"].includes(metric.value);
    for (const button of sizes) {
      button.setAttribute("aria-pressed", button.dataset.size === size);
      button.disabled = !input;
    }
    el("race-heading").textContent = title + " · " + entries.length + " programs";
    languages.label(el("race-result"), kern.name, kern.name + "  " + kern.label);
    el("race-result").classList.toggle("winner", kern.value === winner);
    el("race-method").textContent = (input ? pairs + " word pairs. " : "") +
      (source.value === "field" ? "All 20 programs returned identical answers. Algorithms vary." :
      source.selectedOptions[0].textContent + ". Results from a separate study.");
    el("race-csv").href = distanceRace.files[source.value] + ".csv";
    el("race-note").textContent = (timed ? "One crossing per run. All lanes use the same time scale. " : "Shorter bars are better. ") +
      (["bytes","tokens"].includes(metric.value) ? "" : "Median of " + data.rounds + " runs · ") +
      "Intel Core i9-14900HX · Linux";
    toggle.parentElement.hidden = !timed;
    for (const a of animations) a.cancel();
    animations = [];
    el("lanes").replaceChildren();
    for (const row of entries) lane(row, timed ? row.value * factor : 0, entries.at(-1).value, winner);
    playback();
  }

  toggle.onclick = () => { playing = !playing; playback(); };
  el("race-reset").onclick = () => { for (const a of animations) a.currentTime = 0; };
  source.onchange = metric.onchange = render;
  for (const button of sizes) button.onclick = () => { size = button.dataset.size; render(); };
  motion.onchange = () => { playing = !motion.matches; playback(); };
  document.addEventListener("visibilitychange", playback);
  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; playback(); }).observe(el("lanes"));
  render();
})();
