"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const site = fs.readFileSync("docs/site.js", "utf8");
const page = fs.readFileSync("docs/index.html", "utf8");
const metalData = JSON.parse(fs.readFileSync("docs/data.js", "utf8").slice("const kernData = ".length).trim().slice(0, -1));
const nodes = {};
function node() {
  return {
    children: [], style: {}, textContent: "",
    append(...items) { this.children.push(...items); },
    replaceChildren(...items) { this.children = items; },
    setAttribute(key, value) { this[key] = value; }
  };
}
function $(id) {
  assert.ok(page.includes('id="' + id + '"'), id);
  return nodes[id] ??= node();
}
const methods = site.slice(site.indexOf("function drawSession()"), site.indexOf("function drawOrder()")) +
  site.slice(site.indexOf("function drawTimingPairs("), site.indexOf('$("compact-metric").addEventListener'));
const context = { $, metalData, document: {createElement: node}, languages: {winner: a => Math.min(...a)} };
vm.runInNewContext(methods, context);
for (const phase of ["literal", "startup", "recheck", "total", "edit", "combined", "pair", "check", "build", "literal"]) {
  $("session-phase").value = phase;
  context.drawSession();
  const editing = ["edit", "combined"].includes(phase);
  const projected = ["recheck", "total"].includes(phase);
  const literal = ["literal", "startup"].includes(phase);
  for (const id of ["session-dispatch", "session-calls"]) assert.equal($(id).hidden, !literal);
  for (const id of ["session-dependencies", "session-rechecks"]) assert.equal($(id).hidden, !projected);
  for (const id of ["session-edits", "session-intro"]) assert.equal($(id).hidden, !editing);
  for (const id of ["session-original", "session-legacy"]) assert.equal($(id).hidden, editing || projected || literal);
  const values = literal ? metalData.dispatch[phase === "literal" ? "recheck" : "total"] : metalData.dependencies[phase];
  const expected = projected || literal ? [0,1,2,3,4,5,7,8,6,9].map(i => values[i])
    : (editing ? metalData.incremental : metalData.sessions)[phase];
  const [head, ...content] = $("session-results").children;
  assert.equal(head.children[3].textContent, projected || literal ? "Now" : editing ? "Scoped" : "Session");
  const rows = content.filter(el => el.className === "timing");
  assert.equal(rows.length, expected.length);
  rows.forEach((row, i) => {
    assert.deepEqual(row.children.slice(2).map(el => el.textContent),
      expected[i].slice(1).map(x => x.toFixed(3)));
    assert.doesNotMatch(row["aria-label"], /undefined|NaN/);
  });
}
