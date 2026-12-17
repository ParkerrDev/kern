// Drive every published selection in reduced motion, including older studies
// that do not have per-input row counts.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class Element {
  children = [];
  nodes = new Map();
  handlers = {};
  style = {setProperty(key, value) { this[key] = value; }};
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
const motion = new Element();
motion.matches = true;
let nextFrame;
const start = 1646.007;
const get = key => document.querySelector(key);
document.getElementById = get;
document.createElement = () => new Element();
const task = get("sprint-task");
task.value = choices[0];
const files = ["languages", "data", "race-data", "field", "measurements", "sprint"];
vm.runInNewContext(files.map(name => fs.readFileSync("docs/" + name + ".js", "utf8")).join("\n"), {
  // Adding and subtracting 2450 at this timestamp rounds below a full frame.
  document, performance: {now: () => start},
  cancelAnimationFrame() { nextFrame = undefined; },
  requestAnimationFrame(callback) { nextFrame = callback; },
  matchMedia: () => motion,
  IntersectionObserver: class { observe() {} disconnect() {} },
});

const studies = {
  utilities: /of 24 commands/,
  updates: /JSON update/,
  compound: /JSON query/,
  groups: /JSON query/,
  glyphs: /Unicode pattern file/, annotations: /Unicode pattern file/,
  packed: /Unicode fixed strings/,
  lexicon: /Unicode pattern file/, catalog: /Unicode pattern file/, survey: /Unicode fixed strings/,
  indexed: /Unicode fixed strings/,
  wide: /Unicode fixed strings/,
  multiple: /Unicode fixed strings/,
  triples: /Three-byte check/,
  streams: /Case-insensitive search/,
  phrases: /Long Unicode search/,
  folding: /Unicode search/,
  guards: /Repeated text with context checks/,
  settled: /Ranked JSON reports/,
  ranked: /Ranked JSON reports/,
  branches: /Directory sizes/,
  subtrees: /Directory sizes/,
  codec: /Zstandard search/, zstandard: /Zstandard search/, choices: /Regex alternatives/, recursive: /Recursive search with/, lookaround: /Lookaround pattern/, backrefs: /Repeated text/, runs: /without fixed text/, regex: /3,725/, scale: /395,600/, space: /Two local trees/,
  words: /Spaces and tabs/,
  awk: /18 bawk/, objects: /Five published bjq/, queries: /12 queries/,
};
const benchmarks = Object.fromEntries(Object.keys(studies).map(group =>
  [group, JSON.parse(fs.readFileSync("bench/cli-" + (group === "utilities" ? "recheck" : group) + ".json"))]));
for (const key of choices) {
  task.value = key;
  task.handlers.change();
  assert.equal(nextFrame, undefined, key);
  const rows = get("sprint-times").children;
  assert.ok(rows.length >= 2, key);
  assert.doesNotMatch(get("sprint-summary").textContent, /undefined|NaN/, key);
  const [group, ...parts] = key.split("-");
  if (!Object.hasOwn(studies, group)) continue;
  const query = parts.join("-");
  const study = benchmarks[group];
  const names = ["SlopLang", "Blood"];
  if (group === "settled" || group === "objects" || ["glyphs", "annotations", "packed", "catalog", "lexicon", "survey"].includes(group) || group === "indexed" || group === "wide" || group === "multiple" || group === "triples" || group === "streams" || group === "phrases" || group === "runs" || group === "choices" || group === "zstandard" || group === "codec") names.push("Previous");
  if (["compound", "groups", "updates"].includes(group)) {
    names.push("jq");
    const tally = get("sprint-tally").textContent;
    assert.ok(tally.includes(study.commands[query].Blood.at(-1)));
    if (group === "compound") assert.ok(tally.includes(study.commands[query].jq.at(-1)));
    if (group === "updates") {
      assert.ok(tally.includes(study.fixture[query].count.toLocaleString("en-US") + " output records"));
      assert.match(get("sprint-summary").textContent, /All tools returned .* updated records/);
    } else {
      assert.ok(tally.includes(study.fixture[query].elements.toLocaleString("en-US") + " output elements"));
    }
    assert.equal(rows[2].querySelector("b").textContent, "C");
    assert.equal(rows[2].querySelector("small").textContent, "jq");
  }
  if (study.medians[query].ripgrep) names.push("ripgrep");
  assert.equal(rows.length, names.length);
  for (const [i, side] of names.entries()) {
    if (side === "ripgrep") {
      assert.equal(rows[i].querySelector("b").textContent, "Rust");
      assert.equal(rows[i].querySelector("small").textContent, side);
    }
    const value = rows[i].querySelector("strong span").textContent;
    assert.equal(value, study.medians[query][side].wall.toFixed(2), key);
  }
  assert.match(get("sprint-tally").textContent, studies[group]);
  if (group === "streams") {
    assert.match(get("sprint-tally").textContent, study.commands[query].stdin === "project" ?
      /Reserved before timing/ : /guided tuning/);
  }
  if (group === "packed") {
    const tally = get("sprint-tally").textContent;
    const count = study.fixture[query].patterns ?? study.commands[query].SlopLang.filter(arg => arg === "-e").length;
    assert.ok(tally.includes(count.toLocaleString("en-US") + " patterns."));
    assert.equal(tally.includes("without a match"), query === "exclude");
    assert.match(tally, /34 known searches/);
  }
  if (["annotations", "glyphs", "catalog", "lexicon"].includes(group)) {
    const tally = get("sprint-tally").textContent;
    assert.ok(tally.includes(study.fixture[query].patterns.toLocaleString("en-US") + " patterns."));
    assert.equal(tally.includes("First run on reserved inputs"), group === "catalog" || group === "annotations");
    assert.equal(tally.includes("without a match"), query === "exclude");
  }
  if (group === "survey") {
    assert.ok(get("sprint-tally").textContent.includes("retested with the catalog scanner"));
  }
  if (group === "indexed" || group === "wide") {
    const count = study.commands[query].SlopLang.filter(x => x === "-e").length;
    const tally = get("sprint-tally").textContent;
    assert.ok(tally.includes(count + " patterns."));
    if (group === "indexed") {
      assert.ok(tally.includes("Retested after tuning."));
      assert.equal(tally.includes("Reserved in the first run"), ["packages", "stock"].includes(study.commands[query].stdin));
    } else {
      assert.equal(tally.includes("Reserved before timing"), ["rune", "later"].includes(study.commands[query].stdin));
    }
  }
  if (group === "multiple") {
    const count = study.commands[query].SlopLang.filter(x => x === "-e").length;
    const tally = get("sprint-tally").textContent;
    assert.ok(tally.includes(count === 1 ? "Single-pattern control." : count + " patterns."));
    const added = ["other", "later"].includes(study.commands[query].stdin);
    assert.equal(tally.includes("Added in run 2"), added);
  }
  if (group === "triples") {
    const reserved = ["cycle", "bracket", "state", "wide", "path", "failure"].includes(query);
    assert.match(get("sprint-tally").textContent, reserved ? /Reserved before timing/ : /Previously measured/);
  }
  if (group === "phrases" || group === "streams" || group === "triples") {
    const length = Array.from(study.commands[query].Blood.at(-1)).length;
    assert.ok(get("sprint-tally").textContent.includes(length + " code points"));
  }
  if (group === "folding" || group === "guards" || group === "backrefs" || group === "lookaround" || group === "recursive" || group === "choices") {
    assert.ok(get("sprint-tally").textContent.includes(study.commands[query].Blood.at(-1)));
  }
  if (group === "settled") {
    const counts = study.transfers[query];
    const tally = get("sprint-tally").textContent;
    if (counts) {
      for (const value of Object.values(counts)) assert.ok(tally.includes(value.toLocaleString("en-US") + " bytes"));
    } else assert.match(tally, /no worker records/);
    assert.match(get("sprint-note").textContent, counts ? /Two CPUs.*60 rounds/ : /One CPU.*60 rounds/);
  } else assert.match(get("sprint-note").textContent, group === "utilities" ? /Two CPUs.*60 rounds/ : group === "branches" ||
    group === "ranked" && !study.commands[query].Blood.includes("1") || ["space", "scale"].includes(group) && query.endsWith("2") ?
    /Two CPUs.*30 rounds/ : /One CPU.*30 rounds/);
  if (group === "ranked" || group === "settled") {
    const summary = get("sprint-summary").textContent;
    assert.ok(summary.includes(study.fixture[query].count + " ranked entries."));
    assert.doesNotMatch(summary, /GNU du/);
  }
  if (group === "subtrees" || group === "branches") {
    const summary = get("sprint-summary").textContent;
    assert.ok(summary.includes(study.fixture[query].count.toLocaleString("en-US") + " directory rows."));
    assert.doesNotMatch(summary, /GNU du/);
  }
  if (group === "space" || group === "scale") assert.match(get("sprint-summary").textContent, /matched GNU du/);
}

// Changing the selection cancels a running race. Enabling reduced motion
// mid-race must immediately restore the same measurements as a static view.
motion.matches = false;
task.value = "guards-space";
task.handlers.change();
const initial = nextFrame;
assert.equal(typeof initial, "function");
initial(start + 500);
const actors = get("sprint-times").children;
for (const lane of actors) {
  const distance = parseFloat(lane.style["--elapsed"]);
  assert.ok(distance > 0 && distance <= 100);
}
assert.ok(actors.some(lane => parseFloat(lane.style["--elapsed"]) < 100));
task.value = "guards-call";
task.handlers.change();
assert.notEqual(initial, nextFrame);
motion.matches = true;
motion.handlers.change();
assert.equal(nextFrame, undefined);
assert.equal(get("sprint-replay").hidden, true);
for (const [i, side] of ["SlopLang", "Blood", "ripgrep"].entries()) {
  const displayed = get("sprint-times").children[i].querySelector("strong span").textContent;
  assert.equal(displayed, benchmarks.guards.medians.call[side].wall.toFixed(2));
}
