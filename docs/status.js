"use strict";
const $ = name => document.getElementById(name);
const repository = "https://github.com/ParkerrDev/metal-lang/blob/master/";

function node(tag, cls, text) {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = languages.present(text);
  return el;
}

function entry(row, report) {
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  const status = node("span", "status", row.status);
  status.dataset.status = row.status;
  const key = node("span", "key", row.id);
  if (row.tracks) languages.label(key, row.id);
  summary.append(key,
    node("span", "title", row.tracks ? "Idiomatic and equal-assurance tracks" : row.label), status);
  const [why, evidence] = row.goal ? [row.remaining, row.evidence] : report.reasons[row.evidence];
  const link = node("a", "", "Evidence and scope");
  link.href = repository + evidence;
  const body = node("p", "", why + " ");
  body.append(link);
  details.append(summary);
  if (row.progress) details.append(node("p", "", row.progress));
  if (row.scope) {
    const core = row.core ? " · Core performance case" : "";
    details.append(node("p", "key", row.scope + core));
  }
  if (row.tracks) details.append(node("p", "key",
    "Idiomatic " + row.tracks.idiomatic + " · Equal assurance " + row.tracks.equal_assurance));
  details.append(body);
  if (!row.related?.length) return details;
  const reading = node("p", "", "Unscored work · ");
  row.related.forEach((id, index) => {
    const {label, path} = report.public_references[id];
    const guide = node("a", "", label);
    guide.href = repository + path;
    if (index) reading.append(" · ");
    reading.append(guide);
  });
  details.append(reading);
  return details;
}

// Metal's mixed table reader accepts bare words, quoted text and ~ for missing cells.
function metalTable(group, rows, report) {
  const lines = ["table " + group + " {", "  id status label scope progress remaining evidence"];
  function cell(value) {
    if (value == null) return "~";
    return /^[A-Za-z_][A-Za-z0-9_.-]*$/.test(value) ? value : JSON.stringify(value);
  }
  for (const row of rows) {
    const [why, path] = row.goal ? [row.remaining, row.evidence] : report.reasons[row.evidence];
    const fields = [row.id, row.status, row.label, row.scope, row.progress, why, path];
    lines.push("  " + fields.map(cell).join(" "));
  }
  return lines.join("\n") + "\n}\n";
}

function populate(report) {
  const fields = [$("group"), $("find"), $("state")];
  const download = $("table-download");
  function render() {
    const query = $("find").value.trim().toLowerCase();
    $("download").href = $("group").value === "goals" ? "goals.json" : "ledger.json";
    const rows = report.groups[$("group").value].map(languages.present);
    const active = rows.filter(r => (!$("state").value || r.status === $("state").value) &&
      [r.id, r.label, r.progress, r.remaining, r.scope, r.core ? "core" : ""].join(" ").toLowerCase().includes(query));
    $("count").textContent = active.length + " of " + rows.length + " entries";
    if (download.href) URL.revokeObjectURL(download.href);
    download.hidden = !active.length;
    if (active.length) {
      const group = $("group").value;
      const file = new Blob([metalTable(group, active, report)], {type: "text/plain;charset=utf-8"});
      download.download = group + ".metl";
      download.href = URL.createObjectURL(file);
    }
    $("entries").replaceChildren(...active.map(r => entry(r, report)));
    if (!active.length) $("entries").append(node("p", "", "No entries match these filters."));
  }
  fields.forEach(el => el.addEventListener("input", render));
  render();
  function selectGoals() {
    if (location.hash !== "#goals" && location.hash !== "#inventory") return;
    $("group").value = location.hash === "#goals" ? "goals" : "targets";
    $("find").value = $("state").value = "";
    render();
    $("inventory").scrollIntoView({block:"start"});
  }
  fetch("goals.json").then(response => {
    if (!response.ok) throw Error("Project goals unavailable");
    return response.json();
  }).then(goals => {
    report.groups.goals = goals.map(g => ({...g, label: g.goal}));
    $("group").querySelector('[value="goals"]').disabled = false;
    window.addEventListener("hashchange", selectGoals);
    document.querySelector('a[href="#goals"]').addEventListener("click", selectGoals);
    selectGoals();
  }).catch(() => {
    $("count").textContent += " · Project goals unavailable";
  });
}

fetch("ledger.json").then(response => {
  if (!response.ok) throw Error("Inventory unavailable");
  return response.json();
}).then(populate).catch(() => {
  $("count").textContent = "Couldn’t load the ledger. Reload or open the full report.";
});
