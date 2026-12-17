"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const docs = path.resolve(__dirname, "../docs");
const code = ["languages", "data", "race-data", "field", "measurements", "standings"]
  .map(name => fs.readFileSync(path.join(docs, name + ".js"), "utf8")).join("\n");
const {languages, metalData, metalRace, standings} = vm.runInNewContext(
  code + "\n;({languages, metalData, metalRace, standings})"
);
assert.equal(languages.winner([null, 8, 3]), 3);
assert.equal(languages.winner([3, 3, 8]), null);
assert.equal(languages.winner([null, 8]), null);
assert.equal(languages.winner([3.002, 3.001]), 3.001);
assert.equal(languages.language("Rust -j1"), "Rust");
assert.equal(languages.language("Bun Compiled"), "JavaScript");
assert.equal(languages.language("Strict"), "Metal");
assert.equal(languages.language("Metal SIMD"), "Metal");
assert.equal(languages.language("Metal"), "Metal");
const archived = {Kern: 12, name: "Prior Kern", kernel: "Kernel", key: "rowKern"};
const display = languages.present(archived);
assert.equal(display["Metal"], 12);
assert.equal(display.name, "Prior Metal");
assert.equal(display.kernel, "Kernel");
assert.equal(display.key, "rowKern");
assert.equal(archived.Kern, 12);
assert.equal(metalRace.cases.kern.name, "Metal");
assert.equal(languages.language("GCC"), "C");

const race = require("../docs/race.js");
// The three homepage links summarize different experiments.
const home = fs.readFileSync(path.join(docs, "index.html"), "utf8");
const leaders = race.rows(metalRace.field, "large", "ms");
assert.equal(leaders.length, 22);
assert.equal(languages.winner(leaders.map(entry => entry.value)), leaders[0].value);
const index = JSON.parse(fs.readFileSync(path.join(docs,"matched-data.js"),"utf8").split(" = ")[1].trim().slice(0,-1));
assert.ok(home.includes(index.ranks.Metal + " <small>/ " + Object.keys(index.ranks).length + "</small>"));
assert.ok(!home.includes("Fastest of"));
const research = fs.readFileSync(path.join(docs, "research.html"), "utf8");
assert.doesNotMatch(home, /Why the gap with assembly|class="control-table"|data-control=/);
assert.match(home, /Race the field\./);
assert.match(home, /href="research\.html#assembly"/);
for (const size of ["large","small"]) {
  const control = metalRace.field.control[size];
  for (const t of Object.values(control.ms)) assert.ok(research.includes(t.toFixed(2)));
}
assert.ok(home.includes(metalData.metrics.Metal.bytes + " <small>bytes</small>"));
const cli = Object.values(metalData.bloodUtilities.scores);
const faster = cli.filter(item => item.Metal.wall < item.Blood.wall).length;
assert.ok(home.includes(faster + " <small>/ " + cli.length + "</small>"));

for (const query of ["?compare=C++", "?compare=C%2B%2B"]) {
  assert.equal(languages.peerName(new URLSearchParams(query)), "C++");
}
assert.equal(languages.peerName(new URLSearchParams("?compare=C")), "C");
assert.equal(languages.peerName(new URLSearchParams("?compare=ASM+x86-64")), "ASM x86-64");
assert.equal(languages.mark("Ruby on Rails"), "Rails");
assert.equal(languages.mark("ZeroLang"), "Zero");
for (const name of ["Zero", "ZeroLang", "Zero-lang", "zerolang"])
  assert.equal(languages.peerName(new URLSearchParams({compare: name})), "Zero");
assert.equal(languages.present("Slop and SlopLang"), "Metal and Metal");
const comparators = JSON.parse(fs.readFileSync(path.join(docs, "ledger.json"))).groups.comparators;
for (const {id} of comparators) assert.ok(languages.marks[languages.mark(id)], id);
const cpp = race.rows(metalRace.field, "large", "ms").find(row => row.key === "cpp");
assert.equal(cpp.icon, languages.marks["C++"]);
assert.notEqual(cpp.icon, languages.marks.C);
assert.equal(languages.mark(cpp.name), "C++");

const contests = standings.collect(metalData, metalRace);
const board = standings.rank(contests);
const measured = new Set([...Object.keys(metalData.metrics), "Blood",
  ...Object.values(metalRace.field.cases).map(v => v.name)].map(languages.language));
assert.deepEqual(new Set(board.map(row => row.name)), measured);
assert.deepEqual(new Set(contests.map(c => c.objective)), new Set(Object.keys(standings.objectives)));
assert.ok(contests.length > 500);
for (const row of board) {
  assert.ok(row.coverage > 0 && row.coverage <= Object.keys(standings.objectives).length);
  assert.ok(row.count >= row.coverage);
  assert.ok(row.score >= 0 && row.score <= 100);
}
for (const {field} of contests) {
  const points = standings.points(field);
  assert.ok(points.size > 1);
  assert.ok(Math.abs([...points.values()].reduce((a, b) => a + b, 0) - points.size / 2) < 1e-10);
  for (const [name, value] of field) {
    assert.ok(Number.isFinite(value) && value > 0);
    assert.ok(languages.marks[languages.mark(name)], name);
  }
}
for (const dataset of [metalRace, ...Object.values(metalRace).filter(d => d.cases)])
  for (const {name} of Object.values(dataset.cases)) assert.ok(languages.marks[languages.mark(name)], name);
for (const icon of Object.values(languages.marks)) {
  const file = typeof icon === "number" ? path.join(docs, "race-icons.png") : path.join(docs, "logos", icon.split("?")[0]);
  assert.ok(fs.statSync(file).size > 0);
  if (icon === languages.marks["Metal"]) {
    const digest = require("node:crypto").createHash("sha256").update(fs.readFileSync(file)).digest("hex");
    assert.equal(icon, "../mark.svg?v=" + digest.slice(0, 12));
  }
}

// Two C implementations share one vote. Missing peers do not collect losses.
const sample = [
  {objective: "build", family: "a", field: [["Metal", 2], ["GCC", 1], ["Clang", 3], ["Rust", 2]]},
  {objective: "time", family: "a", field: [["Metal", 4], ["C", 5]]},
  {objective: "time", family: "a", field: [["Metal", 4], ["C", 5]]},
  {objective: "time", family: "b", field: [["Metal", 6], ["C", 5]]}
];
const tied = standings.rank(sample);
assert.ok(tied.every(row => row.score === 50 && row.rank === 1));
assert.equal(tied.find(row => row.name === "Rust").coverage, 1);
assert.equal(standings.rank(sample, "time").length, 2);

const points = standings.pareto([
  {name: "A", x: 1, y: 3}, {name: "B", x: 2, y: 2}, {name: "C", x: 2, y: 2},
  {name: "D", x: 2, y: 3}, {name: "E", x: 1, y: null}, {name: "F", x: NaN, y: 1}
]);
assert.equal(points.length, 4);
assert.equal(points.filter(point => !point.better.length).length, 3);
assert.equal(points[3].better.length, 3);
assert.equal(points[1].beaten, 1);
const field = Object.values(metalRace.field.cases).map(({name, large}) => ({name, x: large.ms, y: large.rss}));
const frontier = standings.pareto(field).filter(p => !p.better.length);
// Sweep the measured costs independently. No implementation is guaranteed a place.
const expectedFrontier = new Set();
let best = Infinity;
for (const time of [...new Set(field.map(p => p.x))].sort((a,b) => a-b)) {
  const same = field.filter(p => p.x === time);
  const memory = Math.min(...same.map(p => p.y));
  if (memory < best) {
    for (const point of same) if (point.y === memory) expectedFrontier.add(point.name);
    best = memory;
  }
}
assert.deepEqual(new Set(frontier.map(row => row.name)), expectedFrontier);
console.log("Checked language marks, unique wins, coverage, weights, ties and Pareto dominance.");
