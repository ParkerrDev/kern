"use strict";

const fs = require("node:fs");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const path = require("node:path");
const sources = ["matched-data", "matched-utilities", "matched", "languages", "leaderboard-data"]
  .map(name => fs.readFileSync(path.join(__dirname, "../docs/", name + ".js"), "utf8")).join("\n");
const {groups, overall, studies, catalog, languages} = vm.runInNewContext(sources +
  "\n;({groups:matchedData.groups, overall:matchedData.overall, studies:matchedStudies, catalog:languageData.catalog, languages})");
const combined = languages.present([...catalog, ...studies]);
for (const [n, links] of Object.entries(groups)) {
  for (const [area,[task,metric]] of Object.entries(links)) {
    const study = combined.find(s => s.area === area && s.task === task && s.metric === metric);
    assert.ok(study, n + " " + area);
    assert.ok(study.rows.some(([name]) => languages.language(name) === languages.language(n)), n + " " + area);
  }
}
for (const lang of ["C#", "Kotlin", "TypeScript", "Lean", "PHP"]) {
  assert.ok(overall[lang] && languages.marks[lang]);
}
for (const [name,area] of [["ZeroLang","Source tokens"],["Blood","Blood utilities"],["Bend","Proofs"]]) {
  assert.ok(groups[name][area]);
  assert.equal(overall[name], undefined);
}
for (const n of ["ZeroLang","Lean","Bend"]) assert.ok(groups[n]["Clamp pilot"]);
for (const n of ["Kova","Pomarlang","Zed"]) assert.ok(groups[n]["Original programs"]);
const matched = studies.filter(s => s.area === "Matched programs");
assert.equal(matched.length,96*6+3);
assert.ok(matched.every(s => s.rows.length === 19));
assert.ok(combined.every(s => s.rows.every(([,v]) => Number.isFinite(v) && v > 0)));
assert.equal(new Set(studies.map(s => JSON.stringify([s.area,s.task,s.metric]))).size,studies.length);
console.log("Checked",Object.keys(groups).length,"languages and",combined.length,"comparisons");
