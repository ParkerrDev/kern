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

const examples = document.querySelectorAll("[data-proof]");
const rightSides = document.querySelectorAll("[data-rhs]");
const repo = "https://github.com/ParkerrDev/kern/blob/master/";
let proof = "induction";

const proofTopics = {
  induction: {
    title: "What does zero add?",
    intro: "Start at zero. Each step adds one to the previous result. Kern checks the starting value and proves that one more step preserves the law.",
    prompt: "Change the right side to see which part fails. Here, succ(x) means one more than x.",
    file: "zero.kn", method: "addition", csv: "addition", caption: "Checking four addition laws",
    step: "Successor step",
    pass: "Adding zero preserves every natural number.",
    E55: "At zero, the left side is 0 and the right side is 1.",
    E56: "Zero works. At the next step, adding zero to 1 gives 1."
  },
  sequences: {
    title: "Can map change the length?",
    intro: "Map applies a function to each element of a list. It can turn numbers into words. Can it change how many elements there are?",
    prompt: "Choose a length for the output. Kern checks the empty list, then the step that adds one element to the front.",
    file: "map.kn", method: "lists", csv: "sequences", caption: "Checking reversal, map and append",
    step: "List step",
    pass: "Every input element contributes one output element.",
    E55: "Mapping an empty list gives length 0. The proposed law says 1.",
    E56: "The empty list works. A list with one element gives length 1."
  },
  sets: {
    title: "What does a set gain from itself?",
    intro: "Each bit records whether an item belongs to a set. Union keeps an item if either list has a true bit at that position.",
    prompt: "Choose the result of combining a list with itself. Kern checks the empty list and then proves the claim one bit at a time.",
    file: "union.kn", method: "sets", csv: "sets", caption: "Checking union and membership",
    step: "List step",
    pass: "Each bit stays the same, including any false bits at the end.",
    E55: "Two empty lists give an empty list. This answer adds a true bit.",
    E56: "Try a list with one true bit. Union keeps that bit, but this answer drops it."
  }
};

function showInduction(rhs) {
  const topic = proofTopics[proof];
  const record = kernData[proof].checks.find(check => check.rhs === rhs);
  for (const button of rightSides) button.setAttribute("aria-pressed", button.dataset.rhs === rhs);
  const start = record.code.indexOf("== ") + 3;
  const value = document.createElement("strong");
  value.textContent = rhs;
  $("nat-program").replaceChildren(record.code.slice(0, start), value, record.code.slice(start + rhs.length));
  $("nat-result").classList.toggle("error", Boolean(record.error));
  $("nat-icon").setAttribute("href", record.error ? "#cross" : "#tick");
  const stage = record.error === "E55" ? "Base case" : topic.step;
  $("nat-verdict").textContent = record.error ? stage + " failed · " + record.error : "Proof passed";
  $("nat-detail").textContent = topic[record.error || "pass"];
}

function chooseProof(name) {
  proof = name;
  const topic = proofTopics[name];
  const data = kernData[name];
  for (const button of examples) button.setAttribute("aria-pressed", button.dataset.proof === name);
  $("induction-title").textContent = topic.title;
  $("proof-intro").textContent = topic.intro;
  $("proof-prompt").textContent = topic.prompt;
  $("proof-file").textContent = topic.file;
  $("proof-caption").textContent = topic.caption;
  $("proof-link").href = repo + "examples/" + name + ".kn";
  $("proof-method").href = repo + "evaluation/proof_tasks/README.md#" + topic.method + "-in-three-languages";
  $("proof-csv").href = "proof-" + topic.csv + ".csv";
  rightSides.forEach((button, i) => {
    button.textContent = button.dataset.rhs = data.checks[i].rhs;
  });
  showInduction(data.checks[0].rhs);
  $("proof-rows").replaceChildren();
  for (const [checker, ms, tokens] of data.results) {
    const row = document.createElement("tr");
    for (const text of [checker, ms.toFixed(2) + " ms", tokens]) {
      const cell = document.createElement(text === checker ? "th" : "td");
      if (text === checker) cell.scope = "row";
      cell.textContent = String(text);
      row.appendChild(cell);
    }
    $("proof-rows").appendChild(row);
  }
}

for (const button of examples) button.addEventListener("click", () => chooseProof(button.dataset.proof));
for (const button of rightSides) button.addEventListener("click", () => showInduction(button.dataset.rhs));
chooseProof(proof);

const measures = {
  program: ["", 1, "Mean source tokens for clamp, median and interval membership. Includes whitespace, I/O and any separate laws."],
  task: ["", 1, "Mean cost of one fixed task brief and one complete submission. Each language gets the same three briefs."],
  result: ["", 1, "All brief and source tokens divided by the number of tasks that passed every case. All submissions passed, so this equals tokens per task."],
  build: [" ms", 3, "Median of seven warm builds. Compiler startup and linking count. Installing tools and building dependencies are excluded."],
  process: [" µs", 1, "Median of 50 launches. This includes startup, reading the argument, writing the answer and exiting. It does not isolate arithmetic speed."],
  bytes: [" B", 0, "Size of the executable on disk. Shared libraries and installed runtimes are excluded."],
  rss: [" KiB", 0, "Median resident memory at the first output write, including shared pages. Peak usage may be higher."]
};

const utilityMeasures = {
  wall: [" ms", 2, "Median elapsed time from launch through exit, including output. The tools ran in shuffled order for 30 rounds after three warmups."],
  cpu: [" ms", 2, "Median user and system CPU time over 30 runs. This includes threads and joined children. Parallel work can use more CPU time than elapsed time."],
  pss: [" KiB", 0, "Largest observed sum of proportional memory across a tool and its workers. Each process pays a fraction of shared pages."],
  rss: [" KiB", 0, "Largest observed sum of resident memory across a tool and its workers. Shared pages count once per process."],
  bytes: measures.bytes
};

function showRatios(choice, sweep, visible) {
  $("time-ratios").hidden = !visible;
  if (!visible) return;
  const estimates = kernData.pairedTimes[choice][sweep ? "limits" : "tools"];
  const body = $("ratio-rows");
  body.replaceChildren();
  for (const [name, [ratio, low, high]] of Object.entries(estimates)) {
    const tr = document.createElement("tr");
    const ambiguous = low <= 1 && high >= 1;
    const interval = low.toFixed(3) + " to " + high.toFixed(3);
    if (ambiguous) tr.className = "uncertain";
    for (const text of [name, ratio.toFixed(3), interval]) {
      const td = document.createElement("td");
      td.textContent = text;
      tr.append(td);
    }
    body.append(tr);
  }
  $("ratio-note").textContent = (sweep ? "Kern -j16" : "Kern with the default worker limit") +
    " time divided by each baseline in the same round. Ratios are geometric means. " +
    "A simultaneous interval below 1 favors Kern. An interval crossing 1 is inconclusive.";
}

function intervalEnd(value) {
  // Preserve which side of equality the endpoint falls on after rounding.
  return value !== 1 && value.toFixed(3) === "1.000" ? value.toFixed(6) : value.toFixed(3);
}

function plotWalks(rows, list, measures, unit = "ms") {
  list.replaceChildren();
  const extent = Math.max(1, ...Object.values(measures).flat().map(([, , , , lo, hi]) => Math.max(-Math.log2(lo), Math.log2(hi))));
  const position = ratio => 50 + 46 * Math.log2(ratio) / extent;
  for (const [tree, oldTime, newTime, ratio, lo, hi] of rows) {
    const li = document.createElement("li");
    const label = document.createElement("span");
    const range = document.createElement("span");
    const interval = document.createElement("i");
    const point = document.createElement("i");
    const value = document.createElement("span");
    const detail = document.createElement("small");
    li.className = hi < 1 ? "walk kern" : "walk";
    label.textContent = tree;
    range.className = "range";
    range.setAttribute("aria-hidden", "true");
    interval.style.left = position(lo) + "%";
    interval.style.width = (position(hi) - position(lo)) + "%";
    point.style.left = position(ratio) + "%";
    range.append(interval, point);
    value.className = "value";
    value.textContent = ratio.toFixed(3) + "×";
    detail.textContent = oldTime.toFixed(2) + " → " + newTime.toFixed(2) + " " + unit + "  ·  95% interval " +
      intervalEnd(lo) + " to " + intervalEnd(hi);
    li.append(label, range, value, detail);
    list.append(li);
  }
}

function showWalks(rows) {
  $("time-ratios").hidden = $("utility-options").hidden = $("bench-intro").hidden = true;
  $("utility-intro").hidden = false;
  $("utility-intro").textContent = "On narrow trees, busy workers can pass unvisited directories to other workers. The previous walker fixed each assignment before launch.";
  $("plot-title").textContent = $("metric").selectedOptions[0].textContent;
  $("method").textContent = "Each dot compares the new walker with the previous one. Left of center means less time. The line shows the simultaneous 95% interval. An interval crossing the center leaves the result open.";
  $("method-link").href = "https://github.com/ParkerrDev/kern/blob/master/docs/blood.md#comparing-work-sharing";
  $("scope").textContent = "Median milliseconds, previous → new. Ratios use the geometric mean of 30 paired runs on a shared x86-64 Linux host. Both views use the same log scale centered on 1×. Library uses the 3,725-file corpus. The other five trees are synthetic.";
  plotWalks(rows, $("bars"), kernData.walks);
}

function showComparison(choice) {
  const peer = choice === "compare-Previous" ? "previous Kern" : "glibc memcmp";
  const position = $("compare-position");
  const rows = kernData.comparisons[choice + "/" + position.value];
  $("time-ratios").hidden = $("utility-options").hidden = $("bench-intro").hidden = true;
  $("utility-intro").hidden = false;
  $("utility-intro").textContent = "Each batch compares two warm buffers many times. The addresses vary independently between rounds. Each call checks both ranges and returns the order of the first unequal bytes.";
  $("plot-title").textContent = "Kern / " + peer + " · " + position.selectedOptions[0].textContent;
  $("method").textContent = "Left of center favors Kern. Right favors " + peer + ". A line that touches the center leaves the difference unresolved. Timings include the call and result check.";
  $("method-link").href = "https://github.com/ParkerrDev/kern/blob/master/evaluation/micro/candidate.md#repeated-byte-comparison";
  $("scope").textContent = "Median nanoseconds per call, " + peer + " → Kern. Dots show geometric mean ratios across 30 paired blocks on shared Linux x86-64. All 72 simultaneous 95% intervals use the same log scale centered on 1×.";
  plotWalks(rows, $("bars"), kernData.comparisons, "ns");
}

function showScans(choice) {
  const peer = choice === "scan-Previous" ? "previous Kern" : "glibc memchr";
  $("time-ratios").hidden = $("utility-options").hidden = $("bench-intro").hidden = true;
  $("utility-intro").hidden = false;
  $("utility-intro").textContent = "Each batch starts with an empty feature cache. Long searches fill it on demand. Repeated calls use the same warm buffer. The first match is at byte four (early), at the last byte, or absent. The starting alignment varies by round.";
  $("plot-title").textContent = "Byte search · Kern / " + peer;
  $("method").textContent = "Each dot shows Kern time divided by " + peer + " time. Left of center favors Kern. A simultaneous 95% interval crossing the center leaves the result open.";
  $("method-link").href = "https://github.com/ParkerrDev/kern/blob/master/evaluation/micro/candidate.md#repeated-byte-search";
  $("scope").textContent = "Median nanoseconds per call, " + peer + " → Kern. Each call includes a bounds check and result check. Ratios use geometric means over 30 paired blocks on shared Linux x86-64. Both charts share a log scale centered at 1×.";
  plotWalks(kernData.scans[choice], $("bars"), kernData.scans, "ns");
}

function cpuPrograms(pattern) {
  const table = $("cpu-rows");
  $("cpu-sizes").hidden = pattern;
  $("pattern-sizes").hidden = !pattern;
  table.replaceChildren();
  const format = new Intl.NumberFormat("en-US");
  const programs = pattern ? kernData.patternPrograms : kernData.cpuPrograms;
  for (const [name, tokens, bytes, formatted] of programs) {
    if (name === "Kern") $("cpu-formatted").textContent = format.format(formatted);
    const row = document.createElement("tr");
    for (const value of [name, format.format(tokens), format.format(bytes)]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    table.append(row);
  }
}

const cpuInputs = {
  sorting: {
    anchor: "stable-sort-by-key-pattern",
    scope: "The 56 sorting comparisons",
    detail: "Each input has 131,072 records. Equal keys must keep their original order. The last row reverses the key order in groups of four equal keys."
  },
  queries: {
    anchor: "map-query-patterns",
    scope: "The 40 map comparisons",
    detail: "Each row inserts 65,536 pairs and makes 131,072 queries. The last three rows have half hits. Replacements use 4,096 keys. Collisions group 16 keys per bucket."
  },
  decimal: {
    anchor: "decimal-field-widths",
    scope: "The 40 parsing comparisons",
    detail: "Each row parses 49,152 integers. The input byte count varies. No number has leading zeros."
  }
};

function showCPU(choice) {
  const peer = $("cpu-peer");
  const size = $("cpu-size");
  const name = peer.selectedOptions[0].textContent;
  const input = cpuInputs[size.value];
  cpuPrograms(Boolean(input));
  const family = input ? kernData[size.value] : kernData.cpu;
  const rows = family[[choice, peer.value].join("/") + (input ? "" : "/" + size.value)];
  for (const id of ["cpu", ...Object.keys(cpuInputs)]) {
    $(id + "-download").hidden = id !== (input ? size.value : "cpu");
  }
  $("time-ratios").hidden = $("utility-options").hidden = $("bench-intro").hidden = true;
  $("utility-intro").hidden = false;
  $("utility-intro").textContent = choice === "cpu-prepared"
    ? "Timing starts after the program has read and checked its inputs. It includes dispatch, the operation, reply construction and timing signals. The signals can dominate short runs."
    : "Timing starts at launch and ends at process exit. Each program reads one request, checks the inputs, performs the operation and writes the reply.";
  $("plot-title").textContent = "Kern / " + name + " · " + size.selectedOptions[0].textContent;
  $("method").textContent = "Dots show Kern time divided by " + name + " time. Left of center favors Kern. Each line shows a simultaneous 95% interval. If it touches the center, the result is inconclusive.";
  $("method-link").href = "https://github.com/ParkerrDev/kern/blob/master/evaluation/micro/candidate.md#" +
    (input ? input.anchor : "paired-cpu-comparison");
  if (input) $("utility-intro").textContent += " " + input.detail +
    " This study used the earlier compiler pair. Program sizes below match those builds.";
  $("scope").textContent = (peer.value === "Previous" ? "Previous Kern used the same source with the earlier byte comparison routine. " : "") +
    "Median microseconds, " + name + " → Kern. Ratios use geometric means from 30 paired blocks on a shared Linux x86-64 host. " +
    (input ? input.scope : "All 192 comparisons") + " share a log scale centered at 1×. Public inputs only.";
  plotWalks(rows, $("bars"), family, "µs");
}

function showMetric() {
  const choice = $("metric").value;
  $("cpu-programs").hidden = $("cpu-options").hidden = !choice.startsWith("cpu-");
  $("scan-download").hidden = !kernData.scans[choice];
  $("compare-options").hidden = !choice.startsWith("compare-");
  if (!$("compare-options").hidden) return showComparison(choice);
  if (kernData.scans[choice]) return showScans(choice);
  if (!$("cpu-options").hidden) return showCPU(choice);
  if (kernData.walks[choice]) return showWalks(kernData.walks[choice]);
  const tools = kernData.utilities[choice];
  const limits = kernData.limits[choice];
  const measure = $("utility-measure");
  const sweep = limits && measure.value.endsWith("-limit");
  const metric = tools ? measure.value.split("-")[0] : choice;
  showRatios(choice, sweep, tools && metric === "wall");
  $("utility-csv").href = sweep ? "worker-limits.csv" : "utility-results.csv";
  $("utility-csv").querySelector("span").textContent = sweep
    ? "Download worker limits (CSV)" : "Download utility results (CSV)";
  $("utility-options").hidden = $("utility-intro").hidden = !tools;
  $("bench-intro").hidden = Boolean(tools);
  $("utility-intro").textContent = sweep
    ? "This earlier study compares eight worker limits on the same input before the byte search update. A higher limit can reduce elapsed time while using more total CPU time."
    : "Each tool had to return the same records, including duplicates. Each -j1 row requests one worker.";
  const [unit, decimals, description] = (tools ? utilityMeasures : measures)[metric];
  const tokens = unit === "";
  const format = new Intl.NumberFormat("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  const rows = Object.entries(sweep ? limits : (tools || kernData.metrics))
    .filter(([, scores]) => Number.isFinite(scores[metric]));
  if (!sweep) rows.sort((a, b) => a[1][metric] - b[1][metric]);
  const max = Math.max(...rows.map(([, scores]) => scores[metric]));
  $("method").textContent = description;
  const limitGuide = ["files", "paths", "jpg", "links"].includes(choice) ? "worker-limits" : "search-worker-limits";
  const guide = tools ? "blood.md#" + (sweep ? limitGuide : "work-sharing") : (tokens ? "tokens.md" : "measurements.md");
  $("method-link").href = "https://github.com/ParkerrDev/kern/blob/master/docs/" + guide;
  $("plot-title").textContent = $("metric").selectedOptions[0].textContent +
    (tools ? " · " + $("utility-measure").selectedOptions[0].textContent : "");
  drawBars($("bars"), rows.map(([name, scores]) => [name, scores[metric]]), max,
    score => format.format(score) + unit);
  if (tools) {
    const memory = metric === "pss" || metric === "rss";
    const group = ["paths", "jpg", "links"].includes(choice);
    const mode = sweep ? "Earlier builds, 30 rounds. The default limit is 16." :
      choice === "files" ? "Both Kern builds use --opt. This tree uses at most eight workers by default." :
      "Both Kern builds use --opt. The default worker limit is 16.";
    const capture = memory ? " Five extra runs per tool. Samples can miss short peaks." : "";
    const missing = memory && tools.Kern[metric] === null ? " Kern omitted because sampling missed its workers." : "";
    $("scope").textContent = (group ? "395,600 entries" : "3,725 files") +
      " · Shared Linux x86-64 host. " + mode + capture + missing;
    return;
  }
  $("scope").textContent = tokens
    ? "o200k_base · Three small CLI tasks, 112 cases per implementation. Counts submitted text only. No model usage logs."
    : "Clamp only · Intel Core i9-14900HX · Linux x86-64. Strict uses a longer clamp with contracts. " +
      (metric === "build" || metric === "bytes" ? "Interpreted scripts have no separate build or executable." : "");
}

$("cpu-peer").addEventListener("change", showMetric);
$("cpu-size").addEventListener("change", showMetric);
$("compare-position").addEventListener("change", showMetric);
$("metric").addEventListener("change", showMetric);
$("utility-measure").addEventListener("change", showMetric);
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

function drawBars(list, rows, max, display) {
  list.replaceChildren();
  for (const [name, score] of rows) {
    const li = document.createElement("li");
    const label = document.createElement("span");
    const track = document.createElement("span");
    const bar = document.createElement("i");
    const value = document.createElement("span");
    label.textContent = name === "Strict" ? "Kern strict" : name;
    if (name === "Strict" || name === "Kern" || name === "-j16") li.className = "kern";
    track.className = "track";
    track.setAttribute("aria-hidden", "true");
    bar.style.width = score / max * 100 + "%";
    track.append(bar);
    value.className = "value";
    value.textContent = display(score);
    li.append(label, track, value);
    list.append(li);
  }
}

function drawScale() {
  const choice = $("scale-case").value || "BS-BUILD-0074";
  const chain = choice.startsWith("BS-BUILD");
  const metric = chain ? $("scale-metric").value || "build" : "build";
  $("scale-metrics").hidden = !chain;
  const captions = {build: "Median build · ms", ms: "Start to exit · ms",
    kib: "Peak RSS · KiB", bytes: "ELF · bytes"};
  $("scale-caption").textContent = captions[metric];
  const speed = metric === "ms" || metric === "kib";
  const files = kernData.scaleSizes[choice];
  const rows = metric === "bytes"
    ? Object.entries(files).map(([name, size]) => [name === "Previous" ? "Prior Kern" : name, size])
        .sort((a, b) => a[1] - b[1])
    : speed ? kernData.process[metric][choice] : kernData.scale[choice];
  $("scale-heading").textContent = $("scale-case").selectedOptions?.[0]?.textContent || "100,000 functions";
  $("scale-bars").hidden = !chain;
  $("scale-results").hidden = chain;
  $("scale-unit").textContent = chain ? "Compiler" : "Tool";
  const sizes = $("scale-sizes");
  sizes.replaceChildren();
  for (const [name] of rows) {
    const key = chain ? choice : name + "/" + choice;
    const tool = chain ? (name === "Prior Kern" ? "Previous" : name) : "Kern";
    const bytes = kernData.scaleSizes[key][tool];
    const tr = document.createElement("tr");
    for (const text of [name, name === "lfetch" ? "KTM" : "ELF", bytes.toLocaleString("en-US")]) {
      const td = document.createElement("td");
      td.textContent = text;
      tr.append(td);
    }
    sizes.append(tr);
  }
  if (chain) {
    const display = metric === "kib" || metric === "bytes"
      ? n => n.toLocaleString("en-US") : n => n.toFixed(3);
    drawBars($("scale-bars"), rows, Math.max(...rows.map(row => row[1])), display);
    const notes = {
      build: "Every key checked. Rust and C used development builds with optimization off.",
      ms: "Median for one invocation, including startup and output. Kern checks the whole file at startup.",
      kib: "Median peak resident memory of one process, as reported by Linux wait4.",
      bytes: "File sizes exclude shared libraries. The programs use different runtimes and linkage."
    };
    const large = choice === "BS-BUILD-0074";
    const stack = large && metric === "build" ? " Compilers ran with larger stack limits. Clang warned about stack use." : "";
    $("scale-note").textContent = notes[metric] + (large ? " Prior Kern rejected this file." : "") + stack;
  } else {
    drawTimingPairs($("scale-results"), rows, "Prior", "Now", {}, "Tool");
    $("scale-note").textContent = "Both Kern compilers wrote identical bytes. The lfetch time ends when the network module is ready, before linking.";
  }
}

function drawSession() {
  const phase = $("session-phase").value || "pair";
  const rows = kernData.sessions[phase];
  const [title, note] = {
    pair: ["Check and build", "Total time includes session startup and both requests. It ends when the build returns."],
    check: ["First check", "Both checks start with an empty cache. This view excludes launching the session supervisor."],
    build: ["Following build", "The session already checked this file. A standalone build runs all checks again."]
  }[phase];
  $("session-heading").textContent = title;
  $("session-note").textContent = note;
  drawTimingPairs($("session-results"), rows, "Separate", "Session",
    {0: "Solver required", 3: "No solver required"});
}

function drawOrder() {
  const state = $("order-state").value || "empty";
  const {rows, rust} = kernData.orders[state];
  $("order-heading").textContent = state === "empty" ? "New executable" : "Rebuild";
  $("order-note").textContent = "Full clamp adds a helper contract, a range check and a proof that clamping twice gives the same result. Rust built the signed clamp without proofs in " + rust.toFixed(3) + " ms.";
  drawTimingPairs($("order-results"), rows, "Z3", "Order");
}

function drawTimingPairs(plot, rows, first, second, groups = {}, label = "Kern") {
  const limit = Math.max(...rows.flatMap(row => row.slice(1)));
  const element = (tag, text = "") => {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  };
  const key = element("div");
  key.className = "timing timing-key";
  key.append(element("span", label), element("span"), element("span", first), element("span", second));
  plot.replaceChildren(key);
  rows.forEach(([name, single, shared], i) => {
    if (groups[i]) {
      const group = element("div", groups[i]);
      group.className = "timing-group";
      plot.append(group);
    }
    const pair = element("div");
    pair.className = "timing";
    const track = element("div");
    track.className = "timing-track";
    track.setAttribute("aria-hidden", "true");
    pair.append(element("span", name), track);
    for (const value of [single, shared]) {
      const bar = element("i");
      bar.style.width = (100 * value / limit) + "%";
      track.append(bar);
      pair.append(element("span", value.toFixed(3)));
    }
    pair.setAttribute("aria-label", name + ", " + first + " " + single + " ms, " + second + " " + shared + " ms");
    plot.append(pair);
  });
}
$("scale-case").addEventListener("change", drawScale);
$("scale-metric").addEventListener("change", drawScale);
drawScale();
$("order-state").addEventListener("change", drawOrder);
drawOrder();
$("session-phase").addEventListener("change", drawSession);
drawSession();

// One contract, two processors. Listings are copied from native/cpu.
const isa = {
  scan: {
    law: "scan(p, n, b): the first i < n with p[i] = b, else n. Reads at most n bytes.",
    x86: "  xor  eax, eax\nnext:\n  cmp  rax, rsi\n  jae  done\n  cmp  byte ptr [rdi+rax], dl\n  je   done\n  inc  rax\n  jmp  next\ndone:\n  ret",
    arm: "  mov  x3, 0\nnext:\n  cmp  x3, x1\n  b.hs done\n  ldrb w4, [x0, x3]\n  cmp  w4, w2\n  b.eq done\n  add  x3, x3, 1\n  b    next\ndone:\n  mov  x0, x3\n  ret"
  },
  add: {
    law: "add(x, y) = (x + y) mod 2^64. Touches no memory.",
    x86: "  mov  rax, rdi\n  add  rax, rsi\n  ret",
    arm: "  add  x0, x0, x1\n  ret"
  },
  copy: {
    law: "copy(d, s, n): d[0..n) = s[0..n), the rest of d unchanged. Returns n.",
    x86: "  mov  rax, rdx\n  mov  rcx, rdx\n  cld\n  rep  movsb\n  ret",
    arm: "  mov  x3, 0\nnext:\n  cmp  x3, x2\n  b.hs done\n  ldrb w4, [x1, x3]\n  strb w4, [x0, x3]\n  add  x3, x3, 1\n  b    next\ndone:\n  mov  x0, x3\n  ret"
  }
};
const isaButtons = document.querySelectorAll("[data-op]");
for (const button of isaButtons) button.addEventListener("click", () => {
  const op = isa[button.dataset.op];
  for (const other of isaButtons) other.setAttribute("aria-pressed", other === button);
  $("isa-law").textContent = op.law;
  $("isa-x86").textContent = op.x86;
  $("isa-arm").textContent = op.arm;
});

// Raw instructions in one file, per processor. Results recorded locally.
const raw = {
  x86: {file: "raw.kn", run: "./raw 21", ms: "0.48", size: "515", asm: "add rax, rax", bytes: "48 ff c0", where: ""},
  arm: {file: "raw-arm.kn", run: "./raw-arm 21", ms: "0.41", size: "648", asm: "add x0, x0, x0", bytes: "00 04 00 91",
        where: " Output recorded on a native ARM64 runner."}
};
const rawButtons = document.querySelectorAll("[data-raw]");
for (const button of rawButtons) button.addEventListener("click", () => {
  const r = raw[button.dataset.raw];
  for (const other of rawButtons) other.setAttribute("aria-pressed", other === button);
  $("raw-file").textContent = r.file;
  $("raw-program").innerHTML = `<em>raw fn</em> twice(x) = asm(x) <strong>"${r.asm}"</strong>\n` +
    `<em>raw fn</em> main(x) = bytes(twice(x)) <strong>"${r.bytes}"</strong>`;
  $("raw-result").textContent = `${r.run} prints 43`;
  $("raw-detail").textContent = `Built in ${r.ms} ms into a ${r.size}-byte executable. Doubles the input, then adds one.${r.where}`;
});

const duelNames = {literal: "Literal", matching: "Filenames", lines: "Counts", alternatives: "Three terms",
  files: "List files", paths: "All paths", jpg: "JPEG paths", links: "Symlinks"};
const duelTools = [["Kern", "Kern"], ["Blood", "Blood"], ["Rust", "Rust"]];

function drawDuel(measure) {
  const chart = document.getElementById("duel-chart");
  if (!chart) return;
  const unit = measure === "wall" ? " ms" : " KiB";
  chart.replaceChildren(...Object.entries(duelNames).map(([key, name]) => {
    const row = kernData.utilities[key];
    const max = Math.max(...duelTools.map(([tool]) => row[tool][measure]));
    const group = document.createElement("div");
    group.className = "duel-row";
    const title = document.createElement("span");
    title.className = "duel-name";
    title.textContent = name;
    group.append(title);
    for (const [tool, label] of duelTools) {
      const value = row[tool][measure];
      const line = document.createElement("div");
      line.className = "duel-bar" + (tool === "Kern" ? " kern" : "");
      const text = measure === "wall" ? value.toFixed(1) : Math.round(value).toLocaleString("en-US");
      line.innerHTML = `<span>${label}</span><i><b style="width:${(value / max * 100).toFixed(1)}%"></b></i><em>${text}${unit}</em>`;
      group.append(line);
    }
    return group;
  }));
}

document.querySelectorAll("[data-duel]").forEach(button => button.addEventListener("click", () => {
  document.querySelectorAll("[data-duel]").forEach(other => other.setAttribute("aria-pressed", String(other === button)));
  drawDuel(button.dataset.duel);
}));
drawDuel("wall");

const matrixColumns = [
  ["program", "Tokens", value => value.toFixed(1)],
  ["build", "Build, ms", value => value < 10 ? value.toFixed(2) : value.toFixed(0)],
  ["bytes", "Executable", value => value < 1e3 ? value + " B" : value < 1e6 ? (value / 1e3).toFixed(1) + " KB" : (value / 1e6).toFixed(1) + " MB"],
  ["process", "Run, µs", value => Math.round(value).toLocaleString("en-US")],
  ["rss", "Memory, KiB", value => Math.round(value).toLocaleString("en-US")]
];
let matrixSort = "process";

function drawMatrix() {
  const table = document.getElementById("matrix");
  if (!table) return;
  const rows = Object.entries(kernData.metrics).map(([name, row]) => [name === "Strict" ? "Kern strict" : name, row]);
  rows.sort((a, b) => (a[1][matrixSort] ?? Infinity) - (b[1][matrixSort] ?? Infinity));
  const best = Object.fromEntries(matrixColumns.map(([key]) =>
    [key, Math.min(...rows.map(([, row]) => row[key]).filter(value => value != null))]));
  const head = matrixColumns.map(([key, label]) =>
    `<th scope="col" aria-sort="${key === matrixSort ? "ascending" : "none"}"><button data-sort="${key}">${label}</button></th>`).join("");
  const body = rows.map(([name, row]) => `<tr${name.startsWith("Kern") ? ' class="kern"' : ""}><th scope="row">${name}</th>` +
    matrixColumns.map(([key, , format]) => row[key] == null ? "<td class=\"none\">n/a</td>" :
      `<td${row[key] === best[key] ? ' class="win"' : ""}>${format(row[key])}</td>`).join("") + "</tr>").join("");
  table.innerHTML = `<caption class="sr">Kern against ${rows.length - 2} languages, sorted by ${matrixSort}. Lower is better in every column.</caption><thead><tr><th scope="col">Language</th>${head}</tr></thead><tbody>${body}</tbody>`;
  table.querySelectorAll("[data-sort]").forEach(button => button.addEventListener("click", () => {
    matrixSort = button.dataset.sort;
    drawMatrix();
  }));
}
drawMatrix();
