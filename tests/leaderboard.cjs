"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const {collect, rank, rankRanges, keys, frontier, median, paired} = require("../docs/index-math");
const languages = require("../docs/languages");
const docs = path.resolve(__dirname, "../docs");
const source = fs.readFileSync(path.join(docs, "leaderboard-data.js"), "utf8");
const {sample, repeat, catalog, editions, revision, field} = JSON.parse(vm.runInNewContext(source + "\nJSON.stringify(languageData)"));
assert.deepEqual(sample, require("../evaluation/leaderboard/results.json"));
assert.deepEqual(repeat, require("../evaluation/leaderboard/repeat.json"));
assert.match(revision, /^[0-9a-f]{40}$/);
assert.equal(sample.entries.Kern.source, "evaluation/leaderboard/candidate.kn");
assert.deepEqual(Object.keys(editions).sort(), ["archive", "dec15", "dec15-original", "original", "thirteen"]);
assert.equal(editions.original.sample.kern_sha256, sample.kern_sha256);
for (const {sample: first, repeat: second, folder, core} of Object.values(editions)) {
  assert.deepEqual(first, require(`../evaluation/leaderboard/${folder}/results.json`));
  assert.deepEqual(second, require(`../evaluation/leaderboard/${folder}/repeat.json`));
  const optimized = ["2026-12-15", "thirteen"].includes(folder);
  assert.equal(first.entries.Kern.source, "evaluation/leaderboard/" + (optimized ? "candidate.kn" : "program.kn"));
  assert.equal(Object.keys(first.entries).length, ["standard", "thirteen"].includes(folder) ? 13 : 11);
  assert.deepEqual(first.inputs, second.inputs);
  assert.equal(core.length, 16);
  const costs = collect(first);
  assert.deepEqual(core[0].rows, costs.map(r=>[r.name,r.startup]));
  assert.ok(core.every(s=>s.area==="Core suite" && s.file.endsWith(`/${folder}/results.json`)));
}
for (const report of [sample, repeat, editions.thirteen.sample, editions.thirteen.repeat, editions.original.sample, editions.original.repeat]) {
  assert.equal(report.host_observation.review, "review_conditions");
  assert.equal(report.entries.Kern.version, "sha256:"+report.kern_sha256);
  assert.deepEqual(report.runs.map(r=>r.slice(0,3)),(report.entries.Zed ? sample : editions.thirteen.sample).runs.map(r=>r.slice(0,3)));
  for (const [name, info] of Object.entries(report.entries)) {
    if (name !== "Kern") assert.equal(info.sha256, sample.entries[name].sha256);
  }
}
assert.equal(catalog.filter(s=>s.file==="blood-utilities.csv").length,72);
assert.deepEqual(repeat.inputs, sample.inputs);
assert.notDeepEqual(repeat.runs,sample.runs);
assert.equal(collect(repeat).length,14);
const rows = collect(sample);
const equal = Array(7).fill(1);
const ranked = rank(rows, equal);
assert.equal(rows.length, 14);
assert.equal(sample.entries.Zed.source, "evaluation/leaderboard/program.zed");
for (const name of ["Kova", "Pomarlang"]) {
  assert.ok(rows.some(r => r.name === name));
  assert.match(sample.entries[name].version, /0[.]1[.]0/);
}
assert.deepEqual([field.costs.length,field.means.length,field.pairs.length],[288,432,25]);
assert.equal(new Set(field.costs.map(r=>r.task)).size,48);
assert.equal(new Set(field.costs.map(r=>r.family)).size,8);
for (const row of field.means) {
  const values = field.costs.filter(r=>r.language===row.language &&
    (row.family==="All" || r.family===row.family)).map(r=>r[row.metric]).sort((a,b)=>a-b);
  assert.equal(values.length, row.family==="All"?48:6);
  assert.ok(Math.abs(row.mean-values.reduce((a,b)=>a+b,0)/values.length)<1e-7);
  assert.ok(Math.abs(row.median-median(values))<1e-7);
  assert.equal(row.p90,values[Math.ceil(0.9*values.length)-1]);
}
for(const contrast of field.pairs) {
  assert.equal(+contrast.wins + +contrast.ties + +contrast.losses,48);
  assert.ok(contrast.low<=contrast.high);
  assert.ok(+contrast.task_p_holm>=+contrast.task_p && +contrast.family_p_holm>=+contrast.family_p);
}
const drivers = catalog.filter(s => s.area === "Driver tokens");
assert.equal(drivers.length, 6);
const original = drivers.find(s => s.task === "o200k_base" && s.metric === "Source length");
const measured = Object.fromEntries(original.rows);
assert.equal(measured["Metal · compact"], 325);
for (const [name, entry] of Object.entries(sample.entries)) {
  assert.equal(measured[name === "Kern" ? "Metal · timed" : name], entry.tokens);
}
assert.ok(drivers.every(s => s.rows.length === 15 && s.file === "driver-tokens.csv"));
const quorum = catalog.filter(s => s.area === "Raft quorum");
assert.equal(quorum.length, 6);
for (const study of quorum) {
  const report = require("../evaluation/quorum/" + study.file.split("/").pop());
  const column = {"Wall time":2, "CPU time":3, "Peak RSS":4}[study.metric];
  assert.equal(study.rows.length, 4);
  for (const [name, value] of study.rows) {
    const times = report.runs.filter(r => r[0] >= 0 && r[1] === name).map(r => r[column]);
    assert.equal(times.length, 15);
    assert.equal(value, median(times));
  }
}
assert.equal(median([6,3,4,1]), 3.5);
assert.equal(sample.runs.filter(r=>r[0]>=0).length, 1050);
const trials = sample.runs.filter(r=>r[0]>=0);
assert.deepEqual(collect({...sample, runs:[...trials].reverse()}), rows);
assert.throws(()=>collect({...sample, runs:trials.slice(1)}));
assert.throws(()=>collect({...sample, runs:[trials[0], ...trials]}));
assert.throws(()=>collect({...sample, runs:trials.map((r,i)=>i?r:[...r.slice(0,3),0,1,2])}));
for (const weights of [[], equal.map(()=>0), [-1,1,1,1,1,1,1], [NaN,...equal.slice(1)]])
  assert.throws(()=>rank(rows, weights));

// Check the product independently of the scoring function's log formulation.
for (const r of ranked) {
  const product = keys.reduce((p,k)=>p*Math.min(...rows.map(t=>t[k]))/r[k],1);
  assert.ok(Math.abs(r.score - 100 * product**(1/7)) < 1e-9);
  assert.equal(rank([r],equal)[0].score,r.score);
  assert.equal(r.memory, Math.max(...r.stats.map(t=>t.rss)));
  assert.equal(r.stats[0].times.length,15);
}
const ranges = rankRanges(rows);
const balanced = ranges(equal);
for (const [lo,hi] of Object.values(balanced)) assert.ok(lo>=1 && lo<=hi && hi<=rows.length);
assert.deepEqual(balanced, ranges(equal));
for (const key of keys) {
  const weights = keys.map(k=>Number(key===k));
  const ordered = rank(rows, weights);
  assert.equal(ordered[0].score,100);
  assert.equal(ordered[0][key],Math.min(...rows.map(r=>r[key])));
  if (key==="tokens") {
    const fixed=ranges(weights);
    for (const row of ordered) {
      const place=1+rows.filter(r=>r.tokens<row.tokens).length;
      assert.deepEqual(fixed[row.name],[place,place]);
    }
  }
}
assert.deepEqual(paired([2,4,8,16],[1,2,4,8]),[2,2]);
assert.throws(()=>paired([1,2],[1]));
const points = [[1,5],[1,5],[2,3],[1,6],[2,4]].map(([x,y],name)=>({name,x,y}));
assert.deepEqual(frontier(points,"x","y").map(r=>r.better),[[],[],[],[0,1],[2]]);

const seen=new Set();
for(const s of catalog) {
  const id=[s.area,s.task,s.metric].join("|");
  assert.ok(!seen.has(id),id);
  seen.add(id);
  assert.ok(s.unit && s.note && s.file);
  if (!s.file.startsWith("https://")) assert.ok(fs.existsSync(path.join(docs,s.file)),s.file);
  assert.ok(s.rows.length>=2);
  assert.equal(new Set(s.rows.map(r=>r[0])).size,s.rows.length);
  for(const [name,n] of s.rows) {
    assert.ok(n>0 && Number.isFinite(n));
    const mark = languages.marks[languages.mark(languages.present(name.split(" · ")[0]))];
    assert.ok(mark,name);
    if (typeof mark==="string") assert.ok(fs.existsSync(path.join(docs,"logos",mark.split("?")[0])),mark);
  }
}
console.log("Checked trials, index, resampling, frontier and",seen.size,"comparisons");

require("./matched.cjs");
