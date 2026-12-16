const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const html = fs.readFileSync("docs/index.html", "utf8");
const data = fs.readFileSync("docs/data.js", "utf8");
const metalInputs = data + "\nconst metalData = kernData;\n";
const site = fs.readFileSync("docs/site.js", "utf8");
const elements = {};
for (const id of ["frame", "velocity", "travel", "frame-before", "frame-rest", "knob", "frame-number"]) {
  assert.ok(html.includes(`id="${id}"`));
  elements[id] = {style: {}, setAttribute(k, v) { this[k] = v; }};
}
const frame = site.slice(site.indexOf("function showFrame()"), site.indexOf("function showDesktop()"));
const {goToFrame, metalData} = vm.runInNewContext(metalInputs + frame + "\n;({goToFrame, metalData})",
  {$: id => elements[id]});
const {travel, velocity} = metalData.desktop;
assert.equal(travel.length, 67);
assert.equal(velocity.length, 67);
assert.equal(travel.indexOf(160000), 33);
for (let n = 0; n <= 66; n++) {
  goToFrame(n);
  assert.equal(elements.frame.value, String(n));
  assert.equal(elements["frame-number"].textContent, n);
  assert.equal(elements.travel.textContent, (travel[n] / 10000).toFixed(4) + " pt");
  assert.equal(elements.velocity.textContent, (velocity[n] / 10000).toFixed(4) + " pt/s");
  assert.equal(elements["frame-before"]["aria-current"], String(n === 36));
  assert.equal(elements["frame-rest"]["aria-current"], String(n === 37));
  assert.ok(elements.frame["aria-valuetext"].includes("points per second"));
  if (n === 36) assert.equal(velocity[n], 1);
  if (n >= 37) assert.equal(velocity[n], 0);
}
console.log("Checked position and velocity through 66 idle updates.");

const desktop = site.slice(site.indexOf("function showDesktop()"), site.indexOf("const requestedProgram"));
for (const id of ["port-program", "port-name", "port-results", "port-description", "spring",
                  "spring-speed", "motion-proof", "todo-preview", "focus-proof"]) {
  assert.ok(html.includes(`id="${id}"`));
  elements[id] = {append() {}, replaceChildren() {}};
}
const showDesktop = vm.runInNewContext(desktop + "\nshowDesktop", {
  metalData, $: id => elements[id], document: {createElement: () => ({append() {}})}, showTimings() {}
});
for (const name of ["application", "todo", "median", "lights"]) {
  elements["port-program"].value = name;
  showDesktop();
  assert.equal(elements["motion-proof"].hidden, name !== "lights" && name !== "application");
  assert.equal(elements["focus-proof"].hidden, name !== "todo");
  assert.equal(elements["todo-preview"].hidden, name !== "todo");
  if (name === "todo") assert.match(elements["port-description"].textContent, /65,536 rows/);
}
assert.match(html, /id="focus-proof"[^>]*program-replay\.md#todo-focus-and-selection"/);
console.log("Checked proof links for both applications and console programs.");
