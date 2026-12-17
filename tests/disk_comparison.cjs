// Exercise a direct link, every memory measure and switching away from this study.
const fs = require("node:fs");
const assert = require("node:assert/strict");
const vm = require("node:vm");

class Element {
  constructor(text, value = "") {
    this.text = text;
    this.value = value;
    this.options = this.children;
  }
  dataset = {};
  style = {};
  classList = {add() {}};
  children = [];
  handlers = {};
  append(...items) { this.children.push(...items); }
  add(item) { this.append(item); }
  replaceChildren() { this.children.length = 0; }
  addEventListener(name, fn) { this.handlers[name] = fn; }
  setAttribute(name, value) { this[name] = value; }
  insertRow() {
    const row = new Element();
    this.append(row);
    return row;
  }
  insertCell() { return this.insertRow(); }
}

const nodes = new Map();
function get(name) {
  if (!nodes.has(name)) nodes.set(name, new Element());
  return nodes.get(name);
}
get("#workloads").tHead = new Element();
get("#workloads").tBodies = [new Element()];
get("pair-task").value = "clamp";
get("pair-task").selectedOptions = [{text: "Clamp"}];
get("encoding").value = "o200k_base";
const location = new URL("https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=scale&measure=pss#compare");
const context = {
  document: {getElementById: get, querySelector: get, querySelectorAll: () => [], createElement: () => new Element()},
  location, Option: Element, $: get, URLSearchParams, URL,
  history: {replaceState(_state, _title, url) { location.href = url.href; }},
};
const load = name => fs.readFileSync("docs/" + name + ".js", "utf8");
const measures = load("site").match(/const measures = .*?\n};/s)[0];
const code = ["languages", "data", "race-data", "field", "matched-data", "measurements", "workloads"].map(load).join("\n");
vm.runInNewContext(measures + "\n" + code +
  '\nfunction tokenScores() { return metalData.tokenizers[$("encoding").value] || metalData.metrics; }', context);

const rows = get("#paired tbody").children;
const control = get("pair-measure");
const trial = JSON.parse(fs.readFileSync("bench/cli-scale.json"));
assert.equal(control.value, "pss");
assert.equal(get("pair-rss").textContent, "Largest process RSS");
assert.equal(get("blood-csv").href, "blood-scale.csv");
for (const metric of ["wall", "cpu", "rss", "sumrss", "pss"]) {
  control.value = metric;
  control.handlers.change();
  assert.equal(rows.length, 4);
  assert.equal(location.searchParams.get("rows"), "scale");
  assert.equal(location.searchParams.get("measure"), metric === "wall" ? null : metric);
  assert.match(get("pair-note").textContent, /30 rounds/);
  const group = metric === "pss" || metric === "sumrss";
  const digits = metric === "wall" || metric === "cpu" ? 2 : group ? 1 : 0;
  const data = group ? trial.group_medians : trial.medians;
  const field = metric === "sumrss" ? "rss" : metric;
  for (const [i, key] of Object.keys(data).entries()) {
    for (const [n, side] of ["SlopLang", "Blood"].entries()) {
      const x = data[key][side][field];
      const value = x.toLocaleString("en-US", {maximumFractionDigits: digits, minimumFractionDigits: digits});
      assert.equal(rows[i].children[1+n].textContent, value + (digits === 2 ? " ms" : " KiB"));
    }
  }
  if (group) assert.match(get("pair-note").textContent, /Brief peaks/);
  assert.equal(get("pair-pss").disabled, false);
}
for (const [group, file, count, note] of [
  ["thresholds", "thresholds", 28, /first 20 commands/],
  ["columns", "field-pairs", 20, /five generated tab-separated files/],
  ["words", "words", 15, /Python and GNU awk/]
]) {
  const data = JSON.parse(fs.readFileSync("bench/cli-" + file + ".json"));
  get("blood-rows").value = group;
  get("blood-rows").handlers.change();
  for (const metric of ["wall", "cpu", "rss"]) {
    control.value = metric;
    control.handlers.change();
    assert.equal(location.searchParams.get("rows"), group);
    assert.equal(get("blood-csv").href, "blood-" + file + ".csv");
    assert.equal(rows.length, count);
    assert.match(get("pair-note").textContent, note);
    const digits = metric === "rss" ? 0 : 2;
    for (const [i, values] of Object.values(data.medians).entries()) {
      for (const [n, side] of ["SlopLang", "Blood"].entries()) {
        const value = values[side][metric].toLocaleString("en-US", {maximumFractionDigits: digits, minimumFractionDigits: digits});
        assert.equal(rows[i].children[1+n].textContent, value + (digits === 2 ? " ms" : " KiB"));
      }
    }
  }
}
const previous = JSON.parse(fs.readFileSync("bench/cli-utilities.json")).medians;
const lookup = JSON.parse(fs.readFileSync("bench/cli-lookup.json")).medians;
const typed = JSON.parse(fs.readFileSync("bench/cli-recheck.json"));
const latest = typed.medians;
const allKeys = ["literal", "matching", "lines", "alternatives", "files", "compressed", "default",
  "unrestricted", "paths", "jpg", "links", "suffix", "empty", "apparent", "name", "sorted", "project",
  "compact", "entries", "sum", "first", "count", "regex", "status404"];
for (const group of ["previous", "lookup", "walk", "utilities", "summary"]) {
  const utilities = group === "previous" ? previous : group === "lookup" ? lookup : latest;
  get("blood-rows").value = group;
  get("blood-rows").handlers.change();
  const keys = group === "walk" ? allKeys.slice(6, 13) : group === "summary" ? ["literal", "empty", "apparent", "project", "sum"] : allKeys;
  assert.equal(get("blood-csv").href, group === "previous" ? "blood-utilities.csv" :
    group === "lookup" ? "blood-lookup.csv" : "blood-recheck.csv");
  assert.equal(location.searchParams.get("rows"), group === "summary" ? null : group);
  for (const metric of ["wall", "cpu", "rss"]) {
    control.value = metric;
    control.handlers.change();
    assert.equal(rows.length, keys.length);
    assert.match(get("pair-note").textContent, /60 rounds/);
    if (group === "walk") assert.match(get("pair-note").textContent, /of 7 commands.*395,600.*72 comparisons/);
    if (group === "previous") assert.match(get("pair-note").textContent, /Build f68054e/);
    if (group === "lookup") assert.match(get("pair-note").textContent, /Build 92c0e3c/);
    if (group === "utilities") assert.ok(get("pair-note").textContent.includes("Build " + typed.revision.slice(0, 8)));
    assert.doesNotMatch(get("pair-note").textContent, /external zstd|fixed text/);
    const digits = metric === "rss" ? 0 : 2;
    for (const [i, key] of keys.entries()) {
      for (const [n, side] of ["SlopLang", "Blood"].entries()) {
        const x = utilities[key][side][metric];
        const value = x.toLocaleString("en-US", {maximumFractionDigits: digits, minimumFractionDigits: digits});
        assert.equal(rows[i].children[1+n].textContent, value + (digits === 2 ? " ms" : " KiB"), key);
      }
    }
  }
}
get("blood-rows").value = "all";
get("blood-rows").handlers.change();
assert.equal(rows.length, 24);
assert.equal(control.value, "rss");
assert.equal(get("pair-rss").textContent, "Resident memory");
assert.equal(get("pair-pss").disabled, true);
assert.equal(get("pair-sumrss").hidden, true);
assert.equal(get("blood-csv").href, "blood-joint.csv");
for (const group of ["branches", "ranked", "settled"]) {
  get("blood-rows").value = group;
  get("blood-rows").handlers.change();
  const sampled = JSON.parse(fs.readFileSync("bench/cli-" + group + ".json")).group_medians;
  for (const [metric, field] of [["sumrss", "rss"], ["pss", "pss"]]) {
    control.value = metric;
    control.handlers.change();
    assert.equal(rows.length, 4);
    assert.match(get("pair-note").textContent, /four reports/);
    for (const [i, key] of Object.keys(sampled).entries()) {
      for (const [n, side] of ["SlopLang", "Blood"].entries()) {
        const value = sampled[key][side][field].toLocaleString("en-US", {minimumFractionDigits: 1, maximumFractionDigits: 1});
        assert.equal(rows[i].children[1+n].textContent, value + " KiB");
      }
    }
  }
}
for (const group of ["settled", "ranked", "branches", "subtrees", "regex", "runs", "backrefs", "glyphs", "annotations", "packed", "lexicon", "catalog", "survey", "indexed", "wide", "multiple", "triples", "streams", "phrases", "folding", "guards", "compound", "groups", "updates", "lookaround", "recursive", "choices", "zstandard", "codec"]) {
  get("blood-rows").value = group;
  get("blood-rows").handlers.change();
  const patterns = JSON.parse(fs.readFileSync("bench/cli-"+group+".json")).medians;
  assert.equal(get("blood-csv").href, "blood-"+group+".csv");
  assert.equal(location.searchParams.get("rows"), group);
  for (const metric of ["wall", "cpu", "rss"]) {
    control.value = metric;
    control.handlers.change();
    assert.equal(rows.length, Object.keys(patterns).length);
    if (group === "settled") assert.match(get("pair-note").textContent, /60 rounds/);
    if (group === "ranked") {
      assert.equal(get("pair-note").textContent.includes("inconclusive"), metric === "wall");
      assert.match(get("pair-note").textContent, /ranked files, directories/);
    }
    assert.match(get("pair-note").textContent, ["settled", "ranked", "branches", "subtrees"].includes(group) ? /77,601 directories/ : ["codec", "zstandard"].includes(group) ? /Zstandard/ : ["compound", "groups", "updates"].includes(group) ? /150,000/ : group === "folding" ? /115,000/ : ["annotations", "glyphs"].includes(group) ? /144 comparisons/ : group === "packed" ? /306 comparisons/ : ["catalog", "lexicon"].includes(group) ? /CLDR 46/ : ["wide", "indexed", "survey"].includes(group) ? /16 to 256 Unicode patterns/ : group === "multiple" ? /two to sixteen patterns/ : group === "triples" ? /supplemental 50,400 draws/ : /3,725/);
    const digits = metric === "rss" ? 0 : 2;
    for (const [i, key] of Object.keys(patterns).entries()) {
      for (const [n, side] of ["SlopLang", "Blood"].entries()) {
        const x = patterns[key][side][metric];
        const value = x.toLocaleString("en-US", {maximumFractionDigits: digits, minimumFractionDigits: digits});
        assert.equal(rows[i].children[1+n].textContent, value + (digits === 2 ? " ms" : " KiB"));
      }
    }
  }
}
get("peer").value = "Zero";
get("peer").handlers.change();
assert.equal(get("blood-options").hidden, true);
assert.equal(location.searchParams.has("rows"), false);
const peers = get("peer").options.map(item => item.value);
assert.equal(new Set(peers).size, peers.length);
assert.ok(!peers.includes("ZeroLang") && !peers.includes("Objective-C"));
for (const name of ["TypeScript", "Kotlin", "C#", "PHP", "Lean", "Zero", "ObjC", "Blood (bawk)", "AWK", "Scala"]) {
  assert.ok(peers.includes(name), name);
  const entry = name === "Zero" ? "ZeroLang" : name === "ObjC" ? "Objective-C" : name;
  get("peer").value = name;
  get("peer").handlers.change();
  assert.equal(location.searchParams.get("compare"), name === "Zero" ? "ZeroLang" : name);
  const links = rows.slice(0,3).map(row => row.children[0].children[0]);
  assert.deepEqual(links.map(link => link.textContent), ["Matched elapsed", "Matched CPU", "Matched peak RSS"]);
  assert.ok(links.every(link => link.href === "leaderboard.html?focus=" + encodeURIComponent(entry) + "#matched"));
  assert.equal(get("pair-encoding-options").hidden, false);
  assert.equal(rows[3].children[0].children[0].href, "matched-source.csv");
  assert.equal(rows[3].children[0].children[0].textContent, "Matched file tokens");
}
