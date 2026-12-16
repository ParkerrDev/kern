"use strict";

const $ = id => document.getElementById(id);
const masks = document.querySelectorAll("[data-mask]");
function showMask(mask) {
  const check = metalData.wordChecks.find(row => row.mask === mask);
  for (const button of masks) button.setAttribute("aria-pressed", button.dataset.mask === mask);
  $("word-mask").textContent = mask;
  $("word-result").textContent = check.code
    ? `${check.code} at x = 0. Flipping no bits leaves 0 unchanged.`
    : `42 becomes ${check.value}. The result changes for every signed 64-bit input.`;
}
for (const button of masks) button.addEventListener("click", () => showMask(button.dataset.mask));
function openDetails() {
  const target = $(location.hash.slice(1));
  for (let el = target; el; el = el.parentElement) {
    if (el.tagName === "DETAILS") el.open = true;
  }
}
window.addEventListener("hashchange", openDetails);
openDetails();
showMask("1");

const caps = document.querySelectorAll("[data-cap]");
const rules = document.querySelectorAll("[data-rule]");
let cap = 100;
let proofRule = "range";

function showCheck() {
  const record = metalData.checks.find(row => row.cap === cap && row.rule === proofRule);
  for (const button of caps) button.setAttribute("aria-pressed", Number(button.dataset.cap) === cap);
  for (const button of rules) button.setAttribute("aria-pressed", button.dataset.rule === proofRule);

  const keyword = document.createElement("em");
  const value = document.createElement("strong");
  keyword.textContent = "fn";
  value.textContent = record.cap;
  $("program").replaceChildren(keyword, record.source.slice(2, record.source.lastIndexOf(cap)), value, ")");
  const law = record.law.replace(" = ", " =\n  ").replace(" else { if", "\n    else { if");
  const kind = document.createElement("em");
  kind.textContent = law.split(/[ (]/)[0];
  $("law").replaceChildren(kind, law.slice(kind.textContent.length));

  $("indicator").setAttribute("href", record.error ? "#cross" : "#tick");
  document.querySelector("#demo .outcome").classList.toggle("error", Boolean(record.error));
  $("outcome").textContent = record.error ? "Build blocked · " + record.error : "Proof passed";
  if (record.error === "E69") {
    $("detail").textContent = `For x = ${record.x}, both ${record.alternative} and ${record.output} are allowed. The spec must choose one.`;
  } else if (record.error) {
    const reason = proofRule === "exact" ? "The spec requires 100." : "The maximum allowed is 100.";
    $("detail").textContent = `For x = ${record.x}, main returns ${record.output}. ${reason}`;
  } else if (proofRule === "exact") {
    $("detail").textContent = "For every signed 64-bit input, the spec allows exactly the result main returns.";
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
  proofRule = button.dataset.rule;
  showCheck();
});

const measures = {
  clamp: ["", 0, "Source tokens to read a signed 64-bit integer and limit it to 0 through 100. All ten cases passed."],
  median: ["", 0, "Source tokens to return the middle of three integers. All 51 cases passed, including ties."],
  between: ["", 0, "Source tokens to decide whether three integers are in nondecreasing order. All 51 cases passed."],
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
  const estimates = metalData.pairedTimes[choice][sweep ? "limits" : "tools"];
  const body = $("ratio-rows");
  body.replaceChildren();
  for (const [name, [ratio, low, high]] of Object.entries(estimates)) {
    const tr = document.createElement("tr");
    const ambiguous = low <= 1 && high >= 1;
    const interval = low.toFixed(3) + " to " + high.toFixed(3);
    if (ambiguous) tr.className = "uncertain";
    for (const text of [name, ratio.toFixed(3), interval]) {
      const td = document.createElement("td");
      if (text === name) languages.label(td, name);
      else td.textContent = text;
      tr.append(td);
    }
    body.append(tr);
  }
  $("ratio-note").textContent = (sweep ? "Metal -j16" : "Metal with the default worker limit") +
    " time divided by each baseline in the same round. Ratios are geometric means. " +
    "A simultaneous interval below 1 favors Metal. An interval crossing 1 is inconclusive.";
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
    li.className = hi < 1 ? "walk winner" : "walk";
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
  $("method-link").href = "https://github.com/ParkerrDev/metal-lang/blob/master/docs/blood.md#comparing-work-sharing";
  $("scope").textContent = "Median milliseconds, previous → new. Ratios use the geometric mean of 30 paired runs on a shared x86-64 Linux host. Both views use the same log scale centered on 1×. Library uses the 3,725-file corpus. The other five trees are synthetic.";
  plotWalks(rows, $("bars"), metalData.walks);
}

function showComparison(choice) {
  const peer = choice === "compare-Previous" ? "previous Metal" : "glibc memcmp";
  const position = $("compare-position");
  const rows = metalData.comparisons[choice + "/" + position.value];
  $("time-ratios").hidden = $("utility-options").hidden = $("bench-intro").hidden = true;
  $("utility-intro").hidden = false;
  $("utility-intro").textContent = "Each batch compares two warm buffers many times. The addresses vary independently between rounds. Each call checks both ranges and returns the order of the first unequal bytes.";
  $("plot-title").textContent = "Metal / " + peer + " · " + position.selectedOptions[0].textContent;
  $("method").textContent = "Left of center favors Metal. Right favors " + peer + ". A line that touches the center leaves the difference unresolved. Timings include the call and result check.";
  $("method-link").href = "https://github.com/ParkerrDev/metal-lang/blob/master/evaluation/micro/candidate.md#repeated-byte-comparison";
  $("scope").textContent = "Median nanoseconds per call, " + peer + " → Metal. Dots show geometric mean ratios across 30 paired blocks on shared Linux x86-64. All 72 simultaneous 95% intervals use the same log scale centered on 1×.";
  plotWalks(rows, $("bars"), metalData.comparisons, "ns");
}

function showScans(choice) {
  const peer = choice === "scan-Previous" ? "previous Metal" : "glibc memchr";
  $("time-ratios").hidden = $("utility-options").hidden = $("bench-intro").hidden = true;
  $("utility-intro").hidden = false;
  $("utility-intro").textContent = "Each batch starts with an empty feature cache. Long searches fill it on demand. Repeated calls use the same warm buffer. The first match is at byte four (early), at the last byte, or absent. The starting alignment varies by round.";
  $("plot-title").textContent = "Byte search · Metal / " + peer;
  $("method").textContent = "Each dot shows Metal time divided by " + peer + " time. Left of center favors Metal. A simultaneous 95% interval crossing the center leaves the result open.";
  $("method-link").href = "https://github.com/ParkerrDev/metal-lang/blob/master/evaluation/micro/candidate.md#repeated-byte-search";
  $("scope").textContent = "Median nanoseconds per call, " + peer + " → Metal. Each call includes a bounds check and result check. Ratios use geometric means over 30 paired blocks on shared Linux x86-64. Both charts share a log scale centered at 1×.";
  plotWalks(metalData.scans[choice], $("bars"), metalData.scans, "ns");
}

function cpuPrograms(pattern) {
  const table = $("cpu-rows");
  $("cpu-sizes").hidden = pattern;
  $("pattern-sizes").hidden = !pattern;
  table.replaceChildren();
  const format = new Intl.NumberFormat("en-US");
  const programs = pattern ? metalData.patternPrograms : metalData.cpuPrograms;
  for (const [name, tokens, bytes, formatted] of programs) {
    if (name === "Metal") $("cpu-formatted").textContent = format.format(formatted);
    const row = document.createElement("tr");
    for (const value of [name, format.format(tokens), format.format(bytes)]) {
      const cell = document.createElement("td");
      if (value === name) languages.label(cell, name);
      else cell.textContent = value;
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
  const family = input ? metalData[size.value] : metalData.cpu;
  const rows = family[[choice, peer.value].join("/") + (input ? "" : "/" + size.value)];
  for (const id of ["cpu", ...Object.keys(cpuInputs)]) {
    $(id + "-download").hidden = id !== (input ? size.value : "cpu");
  }
  $("time-ratios").hidden = $("utility-options").hidden = $("bench-intro").hidden = true;
  $("utility-intro").hidden = false;
  $("utility-intro").textContent = choice === "cpu-prepared"
    ? "Timing starts after the program has read and checked its inputs. It includes dispatch, the operation, reply construction and timing signals. The signals can dominate short runs."
    : "Timing starts at launch and ends at process exit. Each program reads one request, checks the inputs, performs the operation and writes the reply.";
  $("plot-title").replaceChildren(languages.icon("Metal"), "Metal / ", languages.icon(peer.value),
    name + " · " + size.selectedOptions[0].textContent);
  $("method").textContent = "Dots show Metal time divided by " + name + " time. Left of center favors Metal. Each line shows a simultaneous 95% interval. If it touches the center, the result is inconclusive.";
  $("method-link").href = "https://github.com/ParkerrDev/metal-lang/blob/master/evaluation/micro/candidate.md#" +
    (input ? input.anchor : "paired-cpu-comparison");
  if (input) $("utility-intro").textContent += " " + input.detail +
    " This study used the earlier compiler pair. Program sizes below match those builds.";
  $("scope").textContent = (peer.value === "Previous" ? "Previous Metal used the same source with the earlier byte comparison routine. " : "") +
    "Median microseconds, " + name + " → Metal. Ratios use geometric means from 30 paired blocks on a shared Linux x86-64 host. " +
    (input ? input.scope : "All 192 comparisons") + " share a log scale centered at 1×. Public inputs only.";
  plotWalks(rows, $("bars"), family, "µs");
}

const requestedEncoding = new URLSearchParams(location.search).get("encoding");
if (Object.hasOwn(metalData.tokenizers, requestedEncoding)) {
  $("encoding").value = requestedEncoding;
  $("metric").value = "program";
}

function tokenScores() {
  return metalData.tokenizers[$("encoding").value] || metalData.metrics;
}

function showMetric() {
  const choice = $("metric").value;
  const task = $("program-task");
  $("encoding-options").hidden = $("recount").hidden = measures[choice]?.[0] !== "";
  const physical = ["build", "process", "bytes", "rss"].includes(choice);
  $("program-task-options").hidden = !physical;
  const runs = physical && metalData.matched[task.value];
  $("cpu-programs").hidden = $("cpu-options").hidden = !choice.startsWith("cpu-");
  $("scan-download").hidden = !metalData.scans[choice];
  $("compare-options").hidden = !choice.startsWith("compare-");
  if (["induction", "sets", "sequences"].includes(choice)) {
    $("time-ratios").hidden = $("utility-options").hidden = $("bench-intro").hidden = true;
    $("utility-intro").hidden = false;
    $("utility-intro").textContent = "Metal, Lean and Bend each check a set of laws about the same operation.";
    const rows = metalData[choice].results.map(([name, ms]) => [name, ms]).sort((a,b) => a[1]-b[1]);
    $("plot-title").textContent = $("metric").selectedOptions[0].textContent;
    $("method").textContent = "Time to start the tool and check the example. The tools provide different guarantees.";
    $("method-link").href = "https://github.com/ParkerrDev/metal-lang/tree/master/evaluation/proof_tasks";
    $("scope").textContent = "30 runs on Linux x86-64. Each number is the 15th smallest time.";
    drawBars($("bars"), rows, rows.at(-1)[1], n => n.toFixed(3) + " ms");
    return;
  }
  if (!$("compare-options").hidden) return showComparison(choice);
  if (metalData.scans[choice]) return showScans(choice);
  if (!$("cpu-options").hidden) return showCPU(choice);
  if (metalData.walks[choice]) return showWalks(metalData.walks[choice]);
  const tools = metalData.utilities[choice];
  const limits = metalData.limits[choice];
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
  const rows = Object.entries(sweep ? limits : (tools || runs || (tokens ? tokenScores() : metalData.metrics)))
    .filter(([, scores]) => Number.isFinite(scores[metric]));
  if (!sweep) rows.sort((a, b) => a[1][metric] - b[1][metric]);
  const max = Math.max(...rows.map(([, scores]) => scores[metric]));
  $("method").textContent = description;
  if (runs && metric === "build")
    $("method").textContent = "Median of 31 fresh output builds, including compiler startup and linking. Dependencies and caches were prepared. Metal strict checks a separate law.";
  if (runs && metric === "process")
    $("method").textContent = "Median of 31 launches through exit, including input parsing and output. These short runs mainly measure process startup.";
  const limitGuide = ["files", "paths", "jpg", "links"].includes(choice) ? "worker-limits" : "search-worker-limits";
  const guide = tools ? "blood.md#" + (sweep ? limitGuide : "work-sharing") : (tokens ? "tokens.md" : "measurements.md");
  $("method-link").href = "https://github.com/ParkerrDev/metal-lang/blob/master/docs/" + (runs ? "measurements.md#three-programs" : guide);
  $("plot-title").textContent = $("metric").selectedOptions[0].textContent +
    (tools ? " · " + $("utility-measure").selectedOptions[0].textContent :
      physical ? " · " + task.selectedOptions[0].textContent : "");
  drawBars($("bars"), rows.map(([name, scores]) => [name, scores[metric]]), max,
    score => format.format(score) + unit);
  if (tools) {
    const memory = metric === "pss" || metric === "rss";
    const group = ["paths", "jpg", "links"].includes(choice);
    const mode = sweep ? "Earlier builds, 30 rounds. The default limit is 16." :
      choice === "files" ? "Both Metal builds use --opt. This tree uses at most eight workers by default." :
      "Both Metal builds use --opt. The default worker limit is 16.";
    const capture = memory ? " Five extra runs per tool. Samples can miss short peaks." : "";
    const missing = memory && tools["Metal"][metric] === null ? " Metal omitted because sampling missed its workers." : "";
    $("scope").textContent = (group ? "395,600 entries" : "3,725 files") +
      " · Shared Linux x86-64 host. " + mode + capture + missing;
    return;
  }
  if (runs) {
    const [ratio, low, high] = metalData.strictBuilds[task.value + "/Rust"];
    const timing = metric === "build" ? "On this program, rustc took " + ratio.toFixed(1) +
      "× as long as Metal strict to build. Paired geometric mean, simultaneous 95% interval " +
      low.toFixed(1) + "× to " + high.toFixed(1) + "×. " : "";
    $("scope").textContent = timing + "One shared Linux x86-64 laptop. C uses GCC. Clang builds the same C source. Assembly uses libc. " +
      (metric === "rss" ? "Seven separate reads at output." :
       metric === "build" || metric === "bytes" ? "Scripts have no separate build or executable." : "Every answer was checked.");
    return;
  }
  $("scope").textContent = tokens
    ? $("encoding").value + " · Three small CLI tasks, 112 cases per implementation. Counts submitted text only. No model usage logs."
    : "Clamp only · Intel Core i9-14900HX · Linux x86-64. Strict uses a longer clamp with contracts. " +
      (metric === "build" || metric === "bytes" ? "Interpreted scripts have no separate build or executable." : "");
}

$("cpu-peer").addEventListener("change", showMetric);
$("cpu-size").addEventListener("change", showMetric);
$("compare-position").addEventListener("change", showMetric);
$("program-task").addEventListener("change", showMetric);
$("metric").addEventListener("change", showMetric);
$("utility-measure").addEventListener("change", showMetric);
showCheck();
showMetric();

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

function drawBars(list, rows, max, display, highlight = true) {
  list.replaceChildren();
  const winner = languages.winner(rows.map(([, score]) => score));
  for (const [name, score] of rows) {
    const li = document.createElement("li");
    const label = document.createElement("span");
    const track = document.createElement("span");
    const bar = document.createElement("i");
    const value = document.createElement("span");
    const text = name === "Strict" ? "Metal strict" : name.replace(" -fno-inline", " -O2¹");
    languages.label(label, name, text);
    if (name.endsWith(" -fno-inline")) {
      label.title = name.replace(" -fno-inline", " -O2 -fno-inline");
      label.setAttribute("aria-label", label.title);
    }
    if (highlight && score === winner) li.className = "winner";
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
  const metric = chain ? $("scale-metric").value || "ms" : "build";
  $("scale-metrics").hidden = !chain;
  const captions = {build: "Median build · ms", build_ms: "Median build · ms", ms: "Start to exit · ms",
    kib: "Peak RSS · KiB", bytes: "ELF · bytes"};
  $("scale-caption").textContent = captions[metric];
  const speed = ["ms", "kib", "build_ms"].includes(metric);
  const files = (speed || metric === "bytes" ? metalData.launchSizes : metalData.scaleSizes)[choice];
  const rows = metric === "bytes"
    ? Object.entries(files).map(([name, size]) => [name === "Previous" ? "Prior Metal" : name, size])
        .sort((a, b) => a[1] - b[1])
    : speed ? metalData.process[metric][choice] : metalData.scale[choice];
  $("scale-heading").textContent = $("scale-case").selectedOptions?.[0]?.textContent || "100,000 functions";
  $("scale-bars").hidden = !chain;
  $("scale-results").hidden = chain;
  $("scale-unit").textContent = chain ? "Compiler" : "Tool";
  const sizes = $("scale-sizes");
  sizes.replaceChildren();
  for (const [name] of rows) {
    const key = chain ? choice : name + "/" + choice;
    const tool = chain ? (name === "Prior Metal" ? "Previous" : name) : "Metal";
    const bytes = (chain ? files : metalData.scaleSizes[key])[tool];
    const tr = document.createElement("tr");
    for (const text of [name, name === "lfetch" ? "KTM" : "ELF", bytes.toLocaleString("en-US")]) {
      const td = document.createElement("td");
      if (text === name) languages.label(td, name, name.replace(" -fno-inline", " -O2 -fno-inline"));
      else td.textContent = text;
      tr.append(td);
    }
    sizes.append(tr);
  }
  if (chain) {
    const display = metric === "kib" || metric === "bytes"
      ? n => n.toLocaleString("en-US") : n => n.toFixed(3);
    drawBars($("scale-bars"), rows, Math.max(...rows.map(row => row[1])), display);
    const notes = {
      build_ms: "30 fresh builds per version. Prior Metal transferred arguments on the stack. Both versions checked the same source, and we verified every output byte.",
      build: "These earlier builds used unoptimized C and Rust. We checked every key." +
        (choice === "BS-BUILD-0074" ? " Prior Metal rejected this file. Clang warned about stack use even with a higher limit." : ""),
      ms: "Median of 30 launches through exit. Both Metal versions check the full executable at startup.",
      kib: "Median peak resident memory over 30 launches, measured with Linux wait4.",
      bytes: "File sizes exclude shared libraries. The programs use different runtimes and linkage."
    };
    const flags = " ¹ Inlining disabled with -O2 -fno-inline. Plain C and Rust rows use development builds.";
    const missing = choice === "BS-BUILD-0066" ? "" : " GCC, Clang and Rust exceeded 210 seconds with ordinary -O2.";
    $("scale-note").textContent = notes[metric] + (["ms", "kib", "bytes"].includes(metric) ? flags + missing : "");
  } else {
    drawTimingPairs($("scale-results"), rows, "Prior", "Now", {}, "Tool");
    $("scale-note").textContent = "Both Metal compilers wrote identical bytes. The lfetch time ends when the network module is ready, before linking.";
  }
}

function drawSession() {
  const phase = $("session-phase").value || "literal";
  const literal = phase === "literal" || phase === "startup";
  const dependencies = phase === "recheck" || phase === "total";
  const editing = phase === "edit" || phase === "combined";
  $("session-dispatch").hidden = !literal;
  $("session-calls").hidden = !literal;
  $("session-intro").hidden = !editing;
  $("session-dependencies").hidden = !dependencies;
  $("session-rechecks").hidden = !dependencies;
  $("session-legacy").hidden = editing || dependencies || literal;
  $("session-edits").hidden = !editing;
  $("session-original").hidden = editing || dependencies || literal;
  if (dependencies || literal) {
    const total = phase === "total" || phase === "startup";
    $("session-heading").textContent = total ? "First check and rebuild" : "Rebuild after edit";
    const summary = literal ? "Both Todo edits and the stale click rejection got faster. The seven edit-distance comparisons were inconclusive." :
      "Pair selection and the progress bar got faster. Row count got slower despite 75 reused checks. The other seven changes were inconclusive.";
    $("session-note").textContent = (total ? "Includes startup and the first check. " : "") + summary;
    const names = ["No edit", "Buffer", "Tie rule", "Add law", "Slot", "Pairs", "Law", "Rows", "Bar", "Click"];
    const study = literal ? metalData.dispatch : metalData.dependencies;
    const entries = study[total ? "total" : "recheck"].map(([, a, b], i) => [names[i], a, b]);
    const rows = [...entries.slice(0, 6), entries[7], entries[8], entries[6], entries[9]];
    drawTimingPairs($("session-results"), rows, "Prior", "Now",
      {0: "Edit distance", 6: "Rune Todo", 8: "Time to rejection"}, "Change");
    return;
  }
  if (editing) {
    const combined = phase === "combined";
    $("session-heading").textContent = combined ? "First check and rebuild" : "Rebuild after edit";
    $("session-note").textContent = (combined ?
      "Includes session startup and the original proof check. " :
      "Timing starts after the first successful check. ") +
      "This earlier compiler invalidated every later proof after a helper changed. No edit and pair selection were inconclusive.";
    const labels = ["No edit", "Buffer", "Tie rule", "Add law", "Slot", "Pairs", "False law"];
    const trials = metalData.incremental[phase].map(([, a, b], i) => [labels[i], a, b]);
    drawTimingPairs($("session-results"), trials, "Default", "Scoped",
      {0: "Rebuild", 6: "Time to rejection"}, "Change");
    return;
  }
  const rows = metalData.sessions[phase];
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
  const {rows, rust} = metalData.orders[state];
  $("order-heading").textContent = state === "empty" ? "New executable" : "Rebuild";
  $("order-note").textContent = "Full clamp adds a helper contract, a range check and a proof that clamping twice gives the same result. Rust built the signed clamp without proofs in " + rust.toFixed(3) + " ms.";
  drawTimingPairs($("order-results"), rows, "Z3", "Order");
}

function drawCompact() {
  const metric = $("compact-metric").value || "source";
  const unit = ["source", "laws"].includes(metric) ? "tokens" : "bytes";
  const names = {clamp: "Clamp", median: "Median", between: "Interval", sensors: "Sensors", anomaly: "Outlier"};
  const rows = Object.entries(metalData.compact).map(([task, data]) => [names[task], ...data[metric]]);
  const total = column => rows.reduce((sum, row) => sum + row[column], 0);
  $("compact-unit").textContent = unit === "tokens" ? "Tokens" : "ELF bytes";
  $("compact-total").textContent = "Across the five programs, the expanded versions use " +
    total(1).toLocaleString("en-US") + " " + unit + " and the shorter versions use " +
    total(2).toLocaleString("en-US") + ".";
  drawTimingPairs($("compact-results"), rows, "Long", "Short", {}, "Program", unit);
}

function drawTimingPairs(plot, rows, first, second, groups = {}, label = "Metal", unit = "ms") {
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
      const number = element("span", value.toFixed(unit === "ms" ? 3 : 0));
      if (value === languages.winner([single, shared])) {
        number.className = bar.className = "winner";
      }
      pair.append(number);
    }
    pair.setAttribute("aria-label", name + ", " + first + " " + single + " " + unit + ", " + second + " " + shared + " " + unit);
    plot.append(pair);
  });
}
$("compact-metric").addEventListener("change", drawCompact);
drawCompact();
$("scale-case").addEventListener("change", drawScale);
$("scale-metric").addEventListener("change", drawScale);
drawScale();
$("order-state").addEventListener("change", drawOrder);
drawOrder();
$("session-phase").addEventListener("change", drawSession);
drawSession();

function showFrame() {
  const frame = Number($("frame").value);
  const points = metalData.desktop.travel[frame] / 10000;
  const velocity = (metalData.desktop.velocity[frame] / 10000).toFixed(4);
  $("velocity").textContent = velocity + " pt/s";
  $("frame-before").setAttribute("aria-current", String(frame === 36));
  $("frame-rest").setAttribute("aria-current", String(frame === 37));
  $("frame-number").textContent = frame;
  $("travel").textContent = points.toFixed(4) + " pt";
  $("knob").style.transform = "translateX(" + points + "px)";
  $("frame").setAttribute("aria-valuetext", `Frame ${frame} of 66, ${points} points, ${velocity} points per second`);
}

function showTimings(name) {
  const rows = metalData.desktop.timings[name];
  $("port-timing").hidden = !rows;
  $("timing-results").replaceChildren();
  if (!rows) return;
  const action = name === "todo" ? "A tap, six ticks and a display list" : "A switch click and six ticks";
  $("timing-scope").textContent = action + ", in microseconds per update. Lower is faster.";
  for (const [i, time] of rows.entries()) {
    const row = document.createElement("tr");
    const title = document.createElement("th");
    title.scope = "row";
    title.textContent = ["x86-64", "ARM64"][i];
    row.append(title);
    for (const label of [time.scalar.toFixed(1), time.fast.toFixed(1), time.speedup.toFixed(1) + "×"]) {
      const cell = document.createElement("td");
      cell.textContent = label;
      row.append(cell);
    }
    $("timing-results").append(row);
  }
}

function goToFrame(frame) {
  $("frame").value = String(frame);
  showFrame();
}

function showDesktop() {
  const name = $("port-program").value;
  const sizes = metalData.desktop.sizes[name];
  const labels = {linux: "Linux", macos: "macOS", windows: "Windows"};
  const notes = {
    application: "The switch reaches 16 points at frame 33. Its velocity reaches zero at frame 37. Compare the last two updates.",
    todo: "All six builds matched 44 Rune scenarios. With the list fixed, Tab reaches every control before repeating, even at 65,536 rows.",
    lights: "Drag through the recorded motion at 60 updates per second. Even after a full throw, the switch comes to rest by frame 37.",
    clamp: "Values below zero become zero. Values above 100 become 100. Every other input stays unchanged.",
    median: "Return the middle reading, even if two readings tie. The spec covers all signed 64-bit triples.",
    interval: "Return 1 when the middle argument lies in the closed interval from the first to the last. Reversed bounds return 0.",
    "vote-bits": "For each bit, take the value that appears at least twice. The inputs 43, 40 and 46 give 42. If two copies share a bad bit, that error wins.",
    mask: "Take each bit from the first input where the mask is 1 and from the second where it is 0. A mask of −1 selects the entire first input.",
    odd: "Double the input and add one with 64-bit wraparound. Each CPU uses different checked assembly and literal instruction bytes."
  };
  const names = {application: "Lights app", todo: "Todo app", "vote-bits": "Bitwise majority", mask: "Bit mask"};
  $("port-name").textContent = names[name] || name;
  $("port-results").replaceChildren();
  for (const [system, label] of Object.entries(labels)) {
    const row = document.createElement("tr");
    const title = document.createElement("th");
    title.scope = "row";
    title.textContent = label;
    row.append(title);
    for (const cpu of ["x86_64", "aarch64"]) {
      const cell = document.createElement("td");
      cell.textContent = sizes[cpu + "-" + system].toLocaleString("en-US");
      row.append(cell);
    }
    $("port-results").append(row);
  }
  for (const id of ["spring", "spring-speed", "motion-proof"]) {
    $(id).hidden = name !== "lights" && name !== "application";
  }
  $("todo-preview").hidden = name !== "todo";
  $("focus-proof").hidden = name !== "todo";
  $("port-description").textContent = notes[name];
  showTimings(name);
}
const requestedProgram = new URLSearchParams(location.search).get("program");
if ([...$("port-program").options].some(option => option.value === requestedProgram)) {
  $("port-program").value = requestedProgram;
}
$("port-program").addEventListener("change", showDesktop);
$("frame").addEventListener("input", showFrame);
$("frame-before").addEventListener("click", () => goToFrame(36));
$("frame-rest").addEventListener("click", () => goToFrame(37));
showDesktop();
showFrame();

function readTime(ns) {
  return ns < 1000000 ? (ns / 1000).toFixed(1) + " µs" : (ns / 1000000).toFixed(2) + " ms";
}

function drawRecovery() {
  const {bytes, counts, times} = metalData.forms.recovery[$("form-case").selectedIndex];
  const metric = $("form-encoding").selectedIndex;
  const labels = ["Query", "Verify + query", "Repair + query"];
  const rows = labels.map((name, i) => [name, times[metric][i]]);
  const pairs = counts.refused ?
    `It refused all ${counts.refused.toLocaleString("en-US")} two-bit changes.` :
    "Two-bit tests covered only the three smaller files.";
  $("forms-title").textContent = "Can you recover a table?";
  $("form-title").textContent = bytes.toLocaleString("en-US") + " bytes";
  $("form-unit").textContent = metric ? "95th percentile · in memory" : "Median time · in memory";
  $("form-note").textContent =
    `The tool restored the exact file and query result in all ${counts.corrected.toLocaleString("en-US")} single-bit tests. ${pairs} Both checks passed on all ${counts.ok} intact copies.`;
  drawBars($("form-bars"), rows, Math.max(...times[metric]), readTime, false);
}

function drawStoredQuery() {
  const sample = metalData.forms.storedQueries[$("form-case").selectedIndex];
  const metric = $("form-encoding").selectedIndex;
  const labels = {previous: "Original", full: "Full table", projected: "Direct query"};
  const ranked = Object.entries(sample.scores).map(([name, values]) => [labels[name], values[metric]])
    .sort((a, b) => a[1] - b[1]);
  const memory = bytes => bytes < 1048576 ? (bytes / 1024).toFixed(1) + " KiB" : (bytes / 1048576).toFixed(2) + " MiB";
  const rows = sample.case === "full" ? 65536 : metalData.forms.storage[sample.case].rows;
  $("forms-title").textContent = metric ? "How much memory?" : "How fast is a query?";
  $("form-unit").textContent = metric ? "Peak Python allocations · lower is better" : "Median query time · lower is better";
  $("form-title").textContent = rows.toLocaleString("en-US") + " rows";
  $("query-source").textContent = sample.query;
  $("form-note").textContent = metric ?
    "Python tracked allocations during the read and query. The file was already in memory. Total process memory can be higher." :
    "Timing starts with the same KTB1 bytes in memory and ends when the validated result is ready. Small differences can reflect machine load.";
  drawBars($("form-bars"), ranked, ranked.at(-1)[1], metric ? memory : readTime);
}

function drawStorage() {
  const {rows, columns, scores, paired} = metalData.forms.storage[$("form-case").value];
  const metric = $("form-encoding").selectedIndex;
  const ranked = Object.entries(scores).map(([name, values]) => [name, values[metric]])
    .sort((a, b) => a[1] - b[1]);
  $("form-unit").textContent = metric === 0 ? "Bytes per file · fewer is better" : "Median decode time · lower is better";
  $("form-title").textContent = rows.toLocaleString("en-US") + (rows === 1 ? " row" : " rows") +
    " × " + columns + (columns === 1 ? " column" : " columns");
  const all = Object.values(metalData.forms.storage);
  const wins = name => all.filter(({scores}) =>
    scores[name][1] === languages.winner(Object.values(scores).map(values => values[1]))).length;
  $("form-note").textContent = metric === 0 ?
    "KTB1 stores Metal tables by column. File sizes include headers. The zstd and deflate rows add compression." :
    `KTB1 led on ${wins("KTB1")} of ${all.length} tables and Pickle on ${wins("Pickle")}. In a separate ten-round comparison on this table, the original KTB1 reader took ${readTime(paired[0])} and the updated reader took ${readTime(paired[1])} (medians).`;
  drawBars($("form-bars"), ranked, ranked.at(-1)[1], metric ? readTime : value => value.toLocaleString("en-US"));
}

function drawIntegerQuery() {
  const {integerQueries, encodings} = metalData.forms;
  const selected = integerQueries[$("form-case").value];
  const samples = selected ? [selected] : Object.values(integerQueries);
  const brief = $("include-brief").checked;
  const index = $("form-encoding").selectedIndex + (brief ? encodings.length : 0);
  const rows = Object.keys(samples[0].scores).map(label => [
    label, samples.reduce((n, item) => n + item.scores[label][index], 0)
  ]).sort((a, b) => a[1] - b[1]);
  $("form-title").textContent = brief ? "Brief and query" : "Query only";
  $("query-source").hidden = !selected;
  $("query-brief").hidden = !selected;
  if (selected) {
    $("query-brief").textContent = selected.brief;
    $("query-source").textContent = selected.source["Metal named"] + "\n\n" + selected.source.SQLite;
  }
  const differences = samples.map(({scores}) => scores["Metal named"][index] - scores.SQLite[index]);
  const shorter = differences.filter(n => n < 0).length;
  const equal = differences.filter(n => n === 0).length;
  $("form-note").textContent = selected ?
    "Both queries receive the same table. SQLite uses rowid where the task requires a stable order." :
    `Named Metal queries used fewer tokens on ${shorter} tasks, tied on ${equal} and used more on ${samples.length - shorter - equal}. Select a task to see both queries.`;
  drawBars($("form-bars"), rows, rows.at(-1)[1], value => value.toLocaleString("en-US"));
}

function drawForms() {
  const kind = $("form-kind").value;
  const stored = kind === "storage";
  const query = kind === "queries";
  const integer = kind === "integer";
  const recovery = kind === "recovery";
  for (const id of ["recovery-intro", "recovery-link", "recovery-method"]) $(id).hidden = !recovery;
  for (const id of ["integer-intro", "integer-link", "integer-method", "brief-label"]) $(id).hidden = !integer;
  $("query-brief").hidden = true;
  for (const id of ["storage-method", "storage-intro"]) $(id).hidden = !stored;
  for (const id of ["query-method", "query-intro", "query-source"]) $(id).hidden = !query;
  $("storage-link").hidden = !stored && !query;
  for (const id of ["token-method", "form-intro", "outline-link", "list-note"]) $(id).hidden = stored || query || integer || recovery;
  $("icon-example").hidden = kind !== "icon";
  if (recovery) return drawRecovery();
  if (query) return drawStoredQuery();
  if (stored) {
    $("forms-title").textContent = $("form-encoding").selectedIndex ? "How fast to read?" : "How much space?";
    return drawStorage();
  }
  $("forms-title").textContent = {
    table: "How compact is Metal data?",
    icon: "Draw icons in Metal.",
    solid: "Turn outlines into 3D shapes.",
    path: "Draw a path from an outline."
  }[kind] || "How many tokens?";
  $("form-unit").textContent = "Total tokens · fewer is better";
  if (integer) return drawIntegerQuery();
  const cases = metalData.forms.cases[kind];
  const selection = $("form-case").value;
  const all = Object.values(cases);
  const sample = selection ? [cases[selection]] : all;
  const encoding = $("form-encoding").selectedIndex;
  const formats = Object.keys(sample[0]);
  const rows = formats.map(key => [
    key, sample.reduce((total, scores) => total + scores[key][encoding], 0)
  ]).sort((a, b) => a[1] - b[1]);
  $("form-title").textContent = $("form-kind").selectedOptions[0].textContent;
  if (kind === "icon") {
    for (const button of $("icon-grid").children) {
      button.setAttribute("aria-pressed", button.value === selection);
    }
    $("icon-source").textContent = selection ? "icon a{" + metalData.forms.icons[selection].body + "}" :
      "Choose an icon to see its source.";
  }
  drawBars($("form-bars"), rows, rows[rows.length - 1][1], value => value.toLocaleString("en-US"));
  const wins = all.filter(s => s["Metal"][encoding] < s.CSV?.[encoding]).length;
  const ties = all.filter(s => s["Metal"][encoding] === s.CSV?.[encoding]).length;
  $("form-note").textContent = {
    table: `Against CSV, Metal bodies used fewer tokens on ${wins} tables, tied on ${ties} and used more on ${all.length - wins - ties}. CSV gets column types separately. JSON rows stores the header once.`,
    icon: "All 32 icons matched pixel for pixel at six widths in librsvg. SVGO made the SVG files smaller in bytes, but the total token count rose on all three tokenizers.",
    solid: "Metal describes a construction. OBJ lists the finished vertices and triangles. We checked the resulting meshes. An editable model and a triangle list support different operations.",
    path: "Both formats describe the same ordered moves, positions, modes and feed changes. The G-code omits unchanged axes. These drawing traces run offline."
  }[kind];
}

let tokenizer = 0;
let storageMetric = 0;
let queryMetric = 0;
let recoveryMetric = 0;
function pickForm() {
  const kind = $("form-kind").value;
  const stored = kind === "storage";
  const query = kind === "queries";
  const recovery = kind === "recovery";
  const metrics = recovery ? ["Median time", "95th percentile"] : query ? ["Query time", "Peak allocation"] :
    stored ? ["File size", "Decode time"] : metalData.forms.encodings;
  $("form-axis").textContent = stored || query || recovery ? "Measure" : "Tokenizer";
  $("form-encoding").replaceChildren(...metrics.map(name => new Option(name, name)));
  if (recovery) {
    const examples = {ids: "Three integers", sales: "Sales by region", tags: "Unicode and nulls", page: "4 KiB table"};
    $("form-encoding").selectedIndex = recoveryMetric;
    $("form-case").replaceChildren(...metalData.forms.recovery.map(({id}) => new Option(examples[id], id)));
    $("form-case").value = "sales";
    return drawForms();
  }
  $("form-encoding").selectedIndex = query ? queryMetric : stored ? storageMetric : tokenizer;
  if (query) {
    const names = {
      "data ?site=north sum(temp)": "Sum temperatures in the north",
      "data *": "All sensor readings",
      "data min(b) max(b)": "Smallest and largest integers",
      "data region count() -count": "Count parts by region",
      "data program sum(bytes) -sum_bytes": "Build size by program",
      "data ?format=Metal kind sum(o200k_base)": "Metal tokens by category",
      "data ?id>=64000 max(a)": "Maximum in the last 1,536 rows",
      "data count()": "Count all rows"
    };
    $("form-case").replaceChildren(...metalData.forms.storedQueries.map(({query}, i) =>
      new Option(names[query] || query, String(i))));
    return drawForms();
  }
  if (stored) {
    const labels = {tokens: "Token benchmark results", desktop: "Desktop build results", series: "Sensor readings",
      limits64: "64-bit limits and nulls", random64: "Random 64-bit integers", labels: "Part labels"};
    $("form-case").replaceChildren(...Object.keys(metalData.forms.storage).map(key =>
      new Option(labels[key] || key[0].toUpperCase() + key.slice(1), key)));
    $("form-case").value = "tokens";
    return drawForms();
  }
  if (kind === "integer") {
    const labels = {all: "All rows", size: "Count all rows", sort: "Sort by quantity and department",
      range: "Quantities from -2 to 3", exclude: "Exclude a department", match: "Match two conditions",
      counts: "Count negative IDs", summary: "Quantity summary", departments: "Totals by department",
      groups: "Group by department and quantity"};
    const names = Object.keys(metalData.forms.integerQueries);
    $("form-case").replaceChildren(new Option(`All ${names.length} queries`, ""),
      ...names.map(name => new Option(labels[name], name)));
    return drawForms();
  }
  const names = Object.keys(metalData.forms.cases[kind]);
  $("form-case").replaceChildren(new Option(`All ${names.length} examples`, ""),
    ...names.map(name => new Option(name.replaceAll("_", " "), name)));
  drawForms();
}

for (const [name, drawing] of Object.entries(metalData.forms.icons)) {
  const button = document.createElement("button");
  const img = document.createElement("img");
  img.alt = button.title = name.replaceAll("_", " ");
  img.src = "data:image/svg+xml," + encodeURIComponent(drawing.svg);
  button.value = name;
  button.append(img);
  button.addEventListener("click", () => {
    $("form-case").value = $("form-case").value === name ? "" : name;
    drawForms();
  });
  $("icon-grid").append(button);
}
$("include-brief").addEventListener("change", drawForms);
$("form-kind").addEventListener("change", pickForm);
$("form-case").addEventListener("change", drawForms);
$("form-encoding").addEventListener("change", event => {
  if ($("form-kind").value === "storage") storageMetric = event.target.selectedIndex;
  else if ($("form-kind").value === "queries") queryMetric = event.target.selectedIndex;
  else if ($("form-kind").value === "recovery") recoveryMetric = event.target.selectedIndex;
  else tokenizer = event.target.selectedIndex;
  drawForms();
});
const material = new URLSearchParams(location.search).get("material");
if ([...$("form-kind").options].some(option => option.value === material)) $("form-kind").value = material;
pickForm();

// The homepage doubles as a directory. A shared URL should reveal its full path.
for (const link of document.querySelectorAll(".records [data-metric]")) {
  link.addEventListener("click", () => {
    $("metric").value = link.dataset.metric;
    $("metric").dispatchEvent(new Event("change"));
  });
}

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

const stage = document.querySelector(".stage");
const motionAllowed = matchMedia("(prefers-reduced-motion: no-preference) and (pointer: fine)");
stage.addEventListener("pointermove", event => {
  if (motionAllowed.matches) stage.style.setProperty("--glint", event.clientX / stage.clientWidth * 100 + "%");
});
stage.addEventListener("pointerleave", () => stage.style.removeProperty("--glint"));

// Replay the actual saved functions. A failed fetch never counts as a result.
const runAbs = $("run-abs");
let candidate = 0;
runAbs.hidden = false;
runAbs.addEventListener("click", async () => {
  if (candidate === 2) {
    candidate = 0;
    $("trial-result").textContent = "?";
    $("trial-result").classList.remove("failed");
    $("verdict").textContent = "First candidate";
    $("candidate").href = "bank/round0.kn";
    $("candidate").download = "round0.mlang";
    runAbs.textContent = "Run −1";
    return;
  }
  runAbs.disabled = true;
  const name = "round" + candidate;
  try {
    const response = await fetch("bank/" + name + ".wasm");
    if (!response.ok) throw new Error(name);
    const {instance} = await WebAssembly.instantiate(await response.arrayBuffer());
    const result = instance.exports.main(-1n);
    const pass = result === 1n;
    $("candidate").href = "bank/" + name + ".kn";
    $("candidate").download = name + ".mlang";
    $("trial-result").textContent = String(result).replace("-", "−");
    $("trial-result").classList.toggle("failed", !pass);
    $("verdict").textContent = pass ? "Passed with max(x, −x)" : "Failed with x";
    candidate += 1;
    runAbs.textContent = candidate === 1 ? "Run repair" : "Reset";
  } catch {
    $("verdict").textContent = "Couldn’t load the program.";
    runAbs.textContent = "Retry";
  } finally {
    runAbs.disabled = false;
  }
});
