"use strict";

const fs = require("node:fs");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const path = require("node:path");
const sources = ["matched-data", "matched-utilities", "matched", "languages", "leaderboard-data"]
  .map(name => fs.readFileSync(path.join(__dirname, "../docs/", name + ".js"), "utf8")).join("\n");
const {groups, overall, studies, catalog, languages, matchedEntry, matchedLabel} = vm.runInNewContext(sources +
  "\n;({groups:matchedData.groups, overall:matchedData.overall, studies:matchedStudies, catalog:languageData.catalog, languages, matchedEntry, matchedLabel})");
const combined = languages.present([...catalog, ...studies]);
for (const [n, links] of Object.entries(groups)) {
  for (const [area,[task,metric]] of Object.entries(links)) {
    const study = combined.find(s => s.area === area && s.task === task && s.metric === metric);
    assert.ok(study, n + " " + area);
    assert.ok(study.rows.some(([name]) => languages.language(name) === languages.language(n)), n + " " + area);
  }
}
assert.equal(Object.keys(overall).length, 83);
for (const lang of Object.keys(overall)) {
  const mark = languages.marks[languages.mark(lang)];
  assert.ok(mark, lang);
  assert.ok(fs.existsSync(path.join(__dirname, "../docs/logos", mark.split("?")[0])), lang);
  const entry = lang === "Blood (bawk)" ? "Blood" : lang;
  assert.ok(groups[entry], entry);
  assert.equal(matchedEntry(entry), lang);
}
for (const lang of ["C#", "Kotlin", "TypeScript", "Lean", "PHP", "ZeroLang", "Blood (bawk)", "AWK", "Zig", "Alien", "Gig", "Fire", "Omega", "Koru"]) {
  assert.ok(overall[lang], lang);
}
assert.equal(matchedLabel("ZeroLang"), "ZeroLang 0.3.4");
assert.equal(matchedLabel("AWK"), "GNU Awk");
assert.equal(overall.Blood, undefined);
assert.equal(groups["Blood (bawk)"], undefined);
assert.equal(overall.Bend, undefined);
assert.ok(groups.Blood["Blood utilities"]);
assert.ok(groups.Bend.Proofs);
assert.ok(groups.ZeroLang["Source tokens"]);
for (const n of ["ZeroLang","Lean","Bend"]) assert.ok(groups[n]["Clamp pilot"]);
for (const n of ["Kova","Pomarlang","Zed"]) assert.ok(groups[n]["Original programs"]);
const matched = studies.filter(s => s.area === "Matched programs");
assert.equal(matched.length,96*6+3);
for (const study of matched) {
  const available = study.rows.map(([lang]) => lang);
  assert.equal(new Set(available).size, available.length);
  const expected = Object.keys(overall).filter(lang => study.metric !== "Peak RSS" || overall[lang][2] !== null);
  for (const lang of expected) assert.ok(available.includes(lang), study.task + " " + lang);
  if (study.unit === "tokens") {
    const costs = new Map(study.rows);
    assert.equal(costs.get("Blood (bawk)"), costs.get("AWK"));
  }
}
assert.ok(combined.every(s => s.rows.every(([,v]) => Number.isFinite(v) && v > 0)));
assert.equal(new Set(studies.map(s => JSON.stringify([s.area,s.task,s.metric]))).size,studies.length);
console.log("Checked",Object.keys(groups).length,"languages and",combined.length,"comparisons");

// Different raw costs must stay distinguishable wherever the user sorts by them.
const {formatCost,costPrecision,formatRatio}=require("../docs/index-math");
const current=vm.runInNewContext(sources+"\n;matchedData");
function checkPrecision(column,base) {
  const values=[...new Set(column.filter(v=>v!=null))];
  const digits=costPrecision(values,base);
  const shown=values.map(v=>formatCost(v,base,digits.get(v)));
  assert.equal(new Set(shown).size,values.length);
}
for(const field of [overall,...Object.values(current.tasks),...Object.values(current.families)]) {
  for(let i=0;i<6;i++) checkPrecision(Object.values(field).map(v=>v[i]),i<2?3:1);
}
if(current.startup) checkPrecision(Object.values(current.startup.ms),3);
assert.equal(costPrecision([null,0.902,0.902],3).size,0);
assert.equal(costPrecision([109.19,109.22,120],1).size,2);

// Rounding an interval endpoint to 1 can hide whether it crosses equality.
assert.equal(formatRatio(1),"1.000×");
assert.equal(formatRatio(0.9997546479),"0.9998×");
assert.equal(formatRatio(1.000245412),"1.0002×");
const pairs=vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../docs/matched-pairs.js"),"utf8")+"\n;matchedPairs");
for (const [, , test] of pairs) {
  for (const value of [test.ratio,test.reverse,...test.interval,...test.interval.map(v=>1/v)]) {
    const rounded=Number(formatRatio(value).slice(0,-1));
    assert.equal(Math.sign(rounded-1),Math.sign(value-1));
  }
}
