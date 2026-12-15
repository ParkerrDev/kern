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
  document, performance, cancelAnimationFrame() {},
  matchMedia: () => ({matches: true, addEventListener() {}}),
  IntersectionObserver: class { observe() {} disconnect() {} },
});

const regex = JSON.parse(fs.readFileSync("bench/cli-regex.json"));
const scale = JSON.parse(fs.readFileSync("bench/cli-scale.json"));
const space = JSON.parse(fs.readFileSync("bench/cli-space.json"));
const awk = JSON.parse(fs.readFileSync("bench/cli-awk.json"));
const objects = JSON.parse(fs.readFileSync("bench/cli-objects.json"));
const queries = JSON.parse(fs.readFileSync("bench/cli-queries.json"));
for (const key of choices) {
  task.value = key;
  task.handlers.change();
  const rows = get("sprint-times").children;
  assert.ok(rows.length >= 2, key);
  assert.doesNotMatch(get("sprint-summary").textContent, /undefined|NaN/, key);
  if (!/^(queries|objects|awk|space|scale|regex)-/.test(key)) continue;
  const [group, ...parts] = key.split("-");
  const query = parts.join("-");
  const triple = group === "objects";
  const study = group === "regex" ? regex : group === "scale" ? scale : group === "space" ? space : group === "awk" ? awk : triple ? objects : queries;
  const names = triple ? ["SlopLang", "Blood", "Previous"] : ["SlopLang", "Blood"];
  assert.equal(rows.length, names.length);
  for (const [i, side] of names.entries()) {
    const value = rows[i].querySelector("strong span").textContent;
    assert.equal(value, study.medians[query][side].wall.toFixed(2), key);
  }
  assert.match(get("sprint-tally").textContent, group === "regex" ? /3,725/ : group === "scale" ? /395,600/ : group === "space" ? /Two local trees/ : group === "awk" ? /18 bawk/ : triple ? /Five published bjq/ : /12 queries/);
  assert.match(get("sprint-note").textContent, ["space", "scale"].includes(group) && query.endsWith("2") ?
    /Two CPUs.*30 rounds/ : /One CPU.*30 rounds/);
  if (group === "space" || group === "scale") assert.match(get("sprint-summary").textContent, /matched GNU du/);
}
