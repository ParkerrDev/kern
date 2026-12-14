"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const {collect, rank, rankRanges, keys, frontier, median, paired} = require("../docs/index-math");
const languages = require("../docs/languages");
const docs = path.resolve(__dirname, "../docs");
const source = fs.readFileSync(path.join(docs, "leaderboard-data.js"), "utf8");
const {sample, repeat, catalog} = JSON.parse(vm.runInNewContext(source + "\nJSON.stringify(languageData)"));
assert.deepEqual(sample, require("../evaluation/leaderboard/results.json"));
assert.deepEqual(repeat, require("../evaluation/leaderboard/repeat.json"));
assert.deepEqual(repeat.inputs, sample.inputs);
assert.notDeepEqual(repeat.runs,sample.runs);
assert.equal(collect(repeat).length,11);
const rows = collect(sample);
const equal = Array(7).fill(1);
const ranked = rank(rows, equal);
assert.equal(rows.length, 11);
assert.equal(median([6,3,4,1]), 3.5);
assert.equal(sample.runs.filter(r=>r[0]>=0).length, 825);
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
