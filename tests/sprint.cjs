// Drive every published selection in reduced motion, including older studies
// that do not have per-input row counts.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class Element {
  children = [];
  nodes = new Map();
  handlers = {};
  style = {setProperty() {}};
  querySelector(key) {
    if (!this.nodes.has(key)) this.nodes.set(key, new Element());
    return this.nodes.get(key);
  }
  append(child) { this.children.push(child); }
  replaceChildren() { this.children.length = 0; }
  addEventListener(key, callback) { this.handlers[key] = callback; }
}

const choices = JSON.parse(fs.readFileSync(0, "utf8"));
const document = new Element();
const get = key => document.querySelector(key);
document.getElementById = get;
document.createElement = () => new Element();
const task = get("sprint-task");
task.value = choices[0];
const files = ["languages", "data", "race-data", "measurements", "sprint"];
vm.runInNewContext(files.map(name => fs.readFileSync("docs/" + name + ".js", "utf8")).join("\n"), {
  // Adding and subtracting 2450 at this timestamp rounds below a full frame.
  document, performance: {now: () => 1646.007}, cancelAnimationFrame() {},
  matchMedia: () => ({matches: true, addEventListener() {}}),
  IntersectionObserver: class { observe() {} disconnect() {} },
});

const studies = {
  utilities: /of 24 commands/,
  codec: /Zstandard search/, zstandard: /Zstandard search/, choices: /Regex alternatives/, recursive: /Recursive search with/, lookaround: /Lookaround pattern/, backrefs: /Repeated text/, runs: /without fixed text/, regex: /3,725/, scale: /395,600/, space: /Two local trees/,
  awk: /18 bawk/, objects: /Five published bjq/, queries: /12 queries/,
};
const benchmarks = Object.fromEntries(Object.keys(studies).map(group =>
  [group, JSON.parse(fs.readFileSync("bench/cli-" + (group === "utilities" ? "lookup" : group) + ".json"))]));
for (const key of choices) {
  task.value = key;
  task.handlers.change();
  const rows = get("sprint-times").children;
  assert.ok(rows.length >= 2, key);
  assert.doesNotMatch(get("sprint-summary").textContent, /undefined|NaN/, key);
  const [group, ...parts] = key.split("-");
  if (!Object.hasOwn(studies, group)) continue;
  const query = parts.join("-");
  const study = benchmarks[group];
  const names = ["SlopLang", "Blood"];
  if (group === "objects" || group === "runs" || group === "choices" || group === "zstandard" || group === "codec") names.push("Previous");
  assert.equal(rows.length, names.length);
  for (const [i, side] of names.entries()) {
    const value = rows[i].querySelector("strong span").textContent;
    assert.equal(value, study.medians[query][side].wall.toFixed(2), key);
  }
  assert.match(get("sprint-tally").textContent, studies[group]);
  if (group === "backrefs" || group === "lookaround" || group === "recursive" || group === "choices") {
    assert.ok(get("sprint-tally").textContent.includes(study.commands[query].Blood.at(-1)));
  }
  assert.match(get("sprint-note").textContent, group === "utilities" ? /Two CPUs.*60 rounds/ : ["space", "scale"].includes(group) && query.endsWith("2") ?
    /Two CPUs.*30 rounds/ : /One CPU.*30 rounds/);
  if (group === "space" || group === "scale") assert.match(get("sprint-summary").textContent, /matched GNU du/);
}
