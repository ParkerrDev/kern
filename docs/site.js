"use strict";

const $ = id => document.getElementById(id);
const caps = document.querySelectorAll("[data-cap]");
const rules = document.querySelectorAll("[data-rule]");
let cap = 100;
let exact = false;

function showCheck() {
  const record = kernData.checks.find(row => row.cap === cap && row.exact === exact);
  for (const button of caps) button.setAttribute("aria-pressed", Number(button.dataset.cap) === cap);
  for (const button of rules) button.setAttribute("aria-pressed", (button.dataset.rule === "exact") === exact);

  const keyword = document.createElement("em");
  const value = document.createElement("strong");
  keyword.textContent = "fn";
  value.textContent = record.cap;
  $("program").replaceChildren(keyword, record.source.slice(2, record.source.lastIndexOf(cap)), value, ")");
  const law = record.law.replace(" = ", " =\n  ").replace(" else { if", "\n    else { if");
  const kind = document.createElement("em");
  kind.textContent = law.split(" ")[0];
  $("law").replaceChildren(kind, law.slice(kind.textContent.length));

  $("indicator").setAttribute("href", record.error ? "#cross" : "#tick");
  document.querySelector(".outcome").classList.toggle("error", Boolean(record.error));
  $("outcome").textContent = record.error ? "Build blocked · " + record.error : "Proof passed";
  if (record.error) {
    $("detail").textContent = "For x = 101, main returns " + record.output +
      (exact ? ". The rule requires 100." : ". The maximum allowed is 100.");
  } else if (exact) {
    $("detail").textContent = "The result matches the rule for every signed 64-bit input.";
  } else if (cap === 99) {
    $("detail").textContent = "99 is in range. This rule never requires the result to reach 100.";
  } else {
    $("detail").textContent = "Every signed 64-bit input gives a result in [0, 100].";
  }
}

for (const button of caps) button.addEventListener("click", () => {
  cap = Number(button.dataset.cap);
  showCheck();
});
for (const button of rules) button.addEventListener("click", () => {
  exact = button.dataset.rule === "exact";
  showCheck();
});

const measures = {
  program: ["", 1, "Mean source tokens for clamp, median and interval membership. Includes whitespace, I/O and any separate laws."],
  task: ["", 1, "Mean cost of one fixed task brief and one complete submission. Each language gets the same three briefs."],
  result: ["", 1, "All brief and source tokens divided by the number of tasks that passed every case. All submissions passed, so this equals tokens per task."],
  build: [" ms", 3, "Median of seven warm builds. Compiler startup and linking count. Installing tools and building dependencies are excluded."],
  process: [" µs", 1, "Median of 50 launches. This includes startup, reading the argument, writing the answer and exiting. It does not isolate arithmetic speed."],
  bytes: [" B", 0, "Size of the executable on disk. Shared libraries and installed runtimes are excluded."],
  rss: [" KiB", 0, "Median resident memory at the first output write, including shared pages. Peak usage may be higher."]
};

function showMetric() {
  const metric = $("metric").value;
  const [unit, decimals, description] = measures[metric];
  const tokens = unit === "";
  const format = new Intl.NumberFormat("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  const rows = Object.entries(kernData.metrics)
    .filter(([, scores]) => Number.isFinite(scores[metric]))
    .sort((a, b) => a[1][metric] - b[1][metric]);
  const max = rows.at(-1)[1][metric];
  $("method").textContent = description;
  $("method-link").href = "https://github.com/ParkerrDev/kern/blob/master/docs/" + (tokens ? "tokens" : "measurements") + ".md";
  $("plot-title").textContent = $("metric").selectedOptions[0].textContent;
  $("bars").replaceChildren();
  for (const [name, scores] of rows) {
    const li = document.createElement("li");
    const label = document.createElement("span");
    const track = document.createElement("span");
    const bar = document.createElement("i");
    const value = document.createElement("span");
    label.textContent = name === "Strict" ? "Kern strict" : name;
    if (name === "Strict" || name === "Kern") li.className = "kern";
    track.className = "track";
    track.setAttribute("aria-hidden", "true");
    bar.style.width = scores[metric] / max * 100 + "%";
    track.append(bar);
    value.className = "value";
    value.textContent = format.format(scores[metric]) + unit;
    li.append(label, track, value);
    $("bars").append(li);
  }
  $("scope").textContent = tokens
    ? "o200k_base · Three small CLI tasks, 112 cases per implementation. Counts submitted text only. No model usage logs."
    : "Clamp only · Intel Core i9-14900HX · Linux x86-64. Strict uses a longer clamp with contracts. " +
      (metric === "build" || metric === "bytes" ? "Interpreted scripts have no separate build or executable." : "");
}

$("metric").addEventListener("change", showMetric);
showCheck();
showMetric();

let timer;
$("copy-code").addEventListener("click", async () => {
  clearTimeout(timer);
  const button = $("copy-code");
  const command = $("commands");
  try {
    await navigator.clipboard.writeText(command.textContent);
    button.querySelector("span").textContent = "Copied";
    button.querySelector("use").setAttribute("href", "#tick");
    $("feedback").textContent = "";
  } catch {
    const range = document.createRange();
    range.selectNodeContents(command);
    window.getSelection().removeAllRanges();
    window.getSelection().addRange(range);
    $("feedback").textContent = "Commands selected. Use your device’s Copy command.";
  }
  timer = setTimeout(() => {
    button.querySelector("span").textContent = "Copy";
    button.querySelector("use").setAttribute("href", "#copy");
  }, 2000);
});
