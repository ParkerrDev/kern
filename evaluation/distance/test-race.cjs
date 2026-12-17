const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const race = require("../../docs/race.js");
const data = require("../../docs/race-data.js");
assert.equal(race.position(0.5, 250), 0);
assert.equal(race.position(1, 250), 1);
assert.equal(race.position(1.5, 250), 0);
for (const source of ["small", "large"]) {
  for (const key of Object.keys(race.metrics)) {
    const entries = race.rows(data, source, key);
    if (["buildCpu", "buildRss"].includes(key)) {
      assert.equal(entries.length, 0);
      continue;
    }
    assert.equal(entries.length, ["build", "bytes"].includes(key) ? 12 : 19);
    assert.ok(entries.some(row => row.key === "kern"));
    assert.ok(entries.every((row, i) => row.value > 0 && !row.estimate &&
      (i === 0 || row.value >= entries[i - 1].value)));
  }
}
for (const size of ["large", "small"]) {
  for (const metric of ["ms", "cpu", "rss"]) {
    const entries = race.rows(data.field, size, metric);
    assert.equal(entries.length, 22);
    for (const key of ["kova", "pomar"]) assert.ok(entries.some(row => row.key === key));
    assert.ok(entries.every((row,i) => row.color && row.value > 0 && (!i || row.value >= entries[i-1].value)));
    assert.ok(entries.some(row => row.key === "kern"));
  }
}
for (const size of ["large", "small"]) {
  assert.equal(data.paired.rounds, 30);
  for (const key of Object.keys(race.metrics)) {
    const entries = race.rows(data.paired, size, key);
    if (key.startsWith("build")) {
      assert.equal(entries.length, 0);
      continue;
    }
    assert.equal(entries.length, 13);
    assert.ok(entries.every(row => !row.estimate && row.value > 0));
    const kern = entries.find(row => row.key === "kern");
    const frame = entries.find(row => row.key === "frame");
    assert.ok(kern && frame && frame.name !== kern.name);
    if (key === "tokens") assert.equal(frame.value, kern.value);
  }
}
for (const size of ["large", "small"]) {
  assert.equal(data.words.rounds, 30);
  for (const key of Object.keys(race.metrics)) {
    const entries = race.rows(data.words, size, key);
    assert.equal(entries.length, 15);
    if (key.startsWith("build")) {
      assert.deepEqual(entries, race.rows(data.words, "small", key));
      assert.ok(entries.every(row => key === "buildRss" ? row.label.endsWith("iB") : row.label.endsWith("s")));
    }
    assert.equal(entries.filter(row => row.name.endsWith("(u64)")).length, 3);
    assert.equal(entries.filter(row => row.key === "rowKern").length, 1);
    assert.ok(entries.every(row => !row.estimate && row.value > 0 && row.color));
  }
}
const docs = path.join(__dirname, "../../docs");
const page = fs.readFileSync(path.join(docs, "index.html"), "utf8");
assert.equal(new Set(Object.values(race.files)).size, 15);
assert.doesNotMatch(page, /<video|\.mp4/);
assert.match(page, /id="race-toggle" aria-controls="lanes"/);
assert.doesNotMatch(page, /race-reset|class="playback"/);
assert.match(page, /src="player\.js\?v=[0-9a-f]{12}"/);
for (const [study, base] of Object.entries(race.files)) {
  assert.ok(page.includes('value="' + study + '"'));
  assert.ok(fs.statSync(path.join(docs, base + ".csv")).size > 0);
}
for (const batch of [data.focus, data.registers, data.calls, data.rotation, data.optimized, data.vector, data.stream, data.scan]) for (const size of ["large", "small"]) {
  assert.equal(batch.rounds, 30);
  for (const key of Object.keys(race.metrics)) {
    const entries = race.rows(batch, size, key);
    assert.deepEqual(entries.map(row => row.key).sort(),
      ["cWord", "direct", "kern", "oldBuffer", "oldDirect", "rustWord"]);
    assert.equal(new Set(entries.map(row => row.color)).size, 6);
    assert.ok(entries.every((row, i) => row.color && !row.estimate && row.value > 0 &&
      (i === 0 || row.value >= entries[i - 1].value)));
    if (key.startsWith("build")) assert.deepEqual(entries, race.rows(batch, "small", key));
  }
}

const oriented = data.oriented;
assert.equal(oriented.rounds, 30);
const keys = ["kern", "cWord", "rustWord"].flatMap(k => [k, k+"Fixed", k+"Prior"]);
for (const size of ["large","small"]) {
  for (const metric of Object.keys(race.metrics)) {
    const entries = race.rows(oriented, size, metric);
    assert.deepEqual(entries.map(row => row.key).sort(), keys.slice().sort());
    assert.equal(new Set(entries.map(row => row.color)).size, 9);
    assert.equal(new Set(entries.map(row => row.name)).size, 9);
    assert.ok(entries.every((r,i) => r.color && !r.estimate && r.value > 0 &&
      (i === 0 || r.value >= entries[i - 1].value)));
    if (metric.startsWith("build")) assert.deepEqual(entries, race.rows(oriented, "small", metric));
  }
}

for (const [key,n] of [["myers",7],["rows",2]]) {
  assert.equal(data[key].rounds,40);
  for (const size of ["large","small"]) {
    for (const metric of ["ms","cpu","rss"]) {
      const rows=race.rows(data[key],size,metric);
      assert.equal(rows.length,n);
      assert.ok(rows.some(row=>row.key==="asm"));
      assert.ok(rows.some(row=>row.key==="kern"));
    }
  }
}
assert.match(page, /<select id="race-source"[^>]*>\s*<option value="myers">/);
