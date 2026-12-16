"use strict";

// The released Blood interpreter shares the AWK source with GNU Awk.
const matchedEntry = name => name === "Blood" ? "Blood (bawk)" : name;
const matchedLabel = name => name === "ZeroLang" ? "ZeroLang 0.3.4" : name === "AWK" ? "GNU Awk" : name;
const matchedStudies = (() => {
  const metrics = [["Elapsed", "ms"], ["CPU", "ms"], ["Peak RSS", "KiB"],
    ...matchedData.encodings.map(name => [name, "tokens"])];
  const tasks = Object.entries(matchedData.tasks).flatMap(([task, field]) =>
    metrics.map(([metric, unit], i) => ({
      area: "Matched programs", task: task.replaceAll("_", " "), metric, unit,
      rows: Object.entries(field).filter(([, v]) => v[i] !== null).map(([n, v]) => [n, v[i]]),
      file: "matched.csv", note: i >= 3 ? "Generated function only. The shared driver is counted in Whole-file tokens." :
        "Mean of two session medians per fresh process. All implementations use the same algorithm and input order."
    }))
  );
  matchedData.encodings.forEach((metric, i) => tasks.push({
    area: "Matched programs", task: "Complete driver", metric, unit: "tokens",
    rows: Object.entries(matchedData.complete).map(([n, v]) => [n, v[i]]),
    file: "matched-source.csv", note: "Entire generated file with all functions and the command-line driver. Libraries, build files, prompts and retries excluded."
  }));
  return tasks.concat(matchedArchive, matchedUtilities.map(([task, metric, unit, a, b, file]) => ({
    area: "Blood utilities", task, metric, unit, file,
    rows: [["Metal", a], ["Blood", b]],
    note: "Separate tool study. Algorithms, features and worker counts can differ. Open the source for conditions and additional baselines."
  })));
})();

if (typeof document !== "undefined") (() => {
  const data = matchedData;
  const $ = id => document.getElementById(id);
  const names = Object.keys(data.overall).sort();
  const all = Object.keys(data.groups);
  const family = $("match-family"), task = $("match-program");
  const measure = $("match-measure"), focus = $("match-language");
  const query = new URLSearchParams(location.search);
  const keys = ["elapsed", "cpu", "memory", ...data.encodings];
  const factor = x => x.toFixed(3) + "×";
  const range = pair => pair ? pair.map(factor).join(" to ") : "Unavailable";
  const fmt = (n, i) => n === null ? "Unavailable" :
    n.toLocaleString("en-US", {minimumFractionDigits: i === 2 ? 0 : 3, maximumFractionDigits: i === 2 ? 1 : 3});
  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function link(text, href) {
    const node = el("a", text);
    node.href = href;
    return node;
  }
  function setOptions(select, items, first, current) {
    select.replaceChildren(new Option(first, ""));
    for (const x of items) select.add(new Option((select === focus ? matchedLabel(x) : x).replaceAll("_", " "), x));
    if (items.includes(current)) select.value = current;
  }
  function change(key, value) {
    const url = new URL(location.href);
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
    history.replaceState(null, "", url);
    window.dispatchEvent(new Event("matchedchange"));
  }
  function programs(target) {
    const items = data.programs[family.value] || Object.keys(data.tasks);
    setOptions(task, items, "All programs", target);
  }
  setOptions(family, Object.keys(data.programs).sort(), "All families", query.get("group"));
  programs(query.get("kernel"));
  setOptions(focus, names, "All entries", matchedEntry(query.get("focus")));
  measure.selectedIndex = Math.max(0, keys.indexOf(query.get("costType")));

  function render() {
    const i = measure.selectedIndex;
    const sample = data.tasks[task.value] || data.families[family.value] || data.overall;
    const primary = sample === data.overall && i === 0;
    const unit = i >= 3 ? " tokens" : i === 2 ? " KiB" : " ms";
    const ranked = names.filter(n => sample[n][i] !== null).sort((a,b) => sample[a][i] - sample[b][i]);
    const minimum = sample[ranked[0]][i];
    const place = name => ranked.findIndex(n => sample[n][i] === sample[name][i]) + 1;
    const showCost = value => {
      if (value === null) return "Unavailable";
      return (i >= 3 ? Number(value.toFixed(1)).toLocaleString("en-US") : fmt(value, i)) + unit;
    };
    const selection = $("match-selection");
    selection.hidden = !focus.value;
    selection.replaceChildren();
    if (focus.value) {
      const name = focus.value;
      const rank = place(name);
      const label = el("strong");
      languages.label(label, name, matchedLabel(name));
      const cost = el("span", showCost(sample[name][i]));
      const test = data.tests[name];
      const revision = Object.values(data.history)[0].revision;
      const version = name === "Metal" ? "Compiler " + revision.slice(0,8) : data.versions[name];
      selection.append(label, cost);
      if (rank) selection.append(el("span", "Rank " + rank + " of " + ranked.length));
      if (primary && test) selection.append(el("span", factor(test.ratio) + " vs C · 95% interval " + range(test.interval)));
      selection.append(el("small", version));
    }
    const table = $("match-table");
    const title = el("tr");
    const headings = ["Implementation", i >= 3 ? "Source tokens" : measure.value, primary ? "Paired vs C" : "Cost vs C"];
    if (primary) headings.push("Simultaneous 95% interval", "Evidence vs C");
    table.classList.toggle("inference", primary);
    for (const text of headings) {
      const th = el("th", text);
      th.scope = "col";
      title.append(th);
    }
    table.tHead.replaceChildren(title);
    const rows = table.tBodies[0];
    rows.replaceChildren();
    for (const name of ranked.concat(names.filter(n => sample[n][i] === null))) {
      const row = rows.insertRow();
      row.classList.toggle("chosen", name === focus.value);
      const key = el("th");
      key.scope = "row";
      const button = el("button");
      button.type = "button";
      button.title = data.versions[name];
      button.setAttribute("aria-pressed", String(name === focus.value));
      languages.label(button, name, matchedLabel(name));
      const rank = place(name);
      button.prepend(el("span", rank ? String(rank) : "", "match-position"));
      button.onclick = () => {
        focus.value = name === focus.value ? "" : name;
        focus.onchange();
        rows.rows[rowIndex].querySelector("button").focus({preventScroll:true});
      };
      const rowIndex = row.sectionRowIndex;
      key.append(button);
      row.append(key);
      const value = sample[name][i];
      const cost = el("div", undefined, "match-cost");
      const track = el("span", undefined, "match-track");
      const bar = el("i");
      bar.style.width = (value === null ? 0 : 100 * minimum / value) + "%";
      track.append(bar);
      cost.append(track, el("b", showCost(value)));
      row.insertCell().append(cost);
      const test = data.tests[name];
      const reference = sample.C[i];
      const ratio = primary && test ? test.ratio : value && reference ? value / reference : null;
      row.insertCell().textContent = ratio ? factor(ratio) : "Unavailable";
      if (primary) {
        const interval = row.insertCell();
        interval.textContent = test ? range(test.interval) : "Reference";
        interval.classList.toggle("baseline", !test);
        const label = test ? {higher:"Slower", lower:"Faster", uncertain:"Uncertain"}[test.direction] : "Baseline";
        row.insertCell().textContent = label;
      }
    }
    const typical = i >= 3 && task.value ? "Tokens in this generated function." : task.value ? "Mean of the two session medians." :
      family.value ? "Geometric mean across this family’s programs." : "Median of the family geometric means.";
    $("match-caption").textContent = typical + " Lower is better. Bars show the lowest cost divided by each value.";
    const note = $("match-note");
    note.replaceChildren(el("span", primary ?
      "Paired ratios use the median of family comparisons with C. An interval crossing 1× leaves the result uncertain." :
      "Descriptive only. Tests and intervals apply only to elapsed time across all families."));
    if (i >= 3) {
      const tasks = task.value ? [task.value] : data.programs[family.value] || Object.keys(data.tasks);
      const count = tasks.filter(t => data.tasks[t].Metal[i] <= data.tasks[t].C[i]).length;
      const cost = n => data.complete[n][i-3].toLocaleString("en-US");
      note.append(el("span", "Generated functions only. Metal meets the C token ceiling on " + count + " of " + tasks.length + " selected programs. " +
        "The full file including every program and the driver costs " + cost("Metal") + " tokens for Metal, " + cost("C") + " for C, " + cost("Go") + " for Go and " + cost("Python") + " for optional Python parity."));
    }
    if (focus.value) {
      const n = focus.value;
      if (i >= 3) note.append(el("span", matchedLabel(n) + " · " +
        data.complete[n][i-3].toLocaleString("en-US") + " tokens for the complete file."));
    }
  }
  family.onchange = () => { programs(); change("group", family.value); change("kernel",""); render(); };
  task.onchange = () => { change("kernel", task.value); render(); };
  measure.onchange = () => { change("costType", measure.selectedIndex ? keys[measure.selectedIndex] : ""); render(); };
  focus.onchange = () => { change("focus", focus.value); render(); };
  render();

  const info = $("match-evidence");
  function method() { if (location.hash === "#match-method") $("match-method").open = true; }
  window.addEventListener("hashchange", method);
  method();
  const size = Object.keys(data.programs).length;
  const width = Object.keys(data.tests).length;
  const plan = data.planning;
  const power = data.sensitivity.power.map(x => (100*x).toFixed(1) + "%");
  for (const text of [
    "Every implementation runs the same generated loop and expression tree. Each block uses identical shuffled inputs and checks every answer. Startup, parsing, dispatch and output count. One warmup and four timed launches per task and session. No outliers removed.",
    "The " + size + " families count equally. We compare each family with C, take the median ratio, and use an exact two-sided sign test that drops ties. Holm adjustment covers " + width + " comparisons. The median intervals use Bonferroni correction. A direction needs an adjusted p-value at most 0.05, an interval excluding 1 and agreement in both sessions.",
    "With no ties the strictest cutoff needs " + data.sensitivity.needed + " families in one direction. Power is " + power[0] + " at an 80% chance of a family win and " + power[1] + " at 90%. Smaller differences can go undetected.",
    ...(plan ? ["For a future study with the same comparisons, the first design to reach 80% power at an 80% chance of a family win has " +
      plan.families + " independent families. Its sign test needs " + plan.needed + " in one direction and has " +
      (plan.power * 100).toFixed(1) + "% power. The exact cutoff changes in steps. Rerunning the same programs adds no families."] : []),
    "GNU Awk and Blood’s bawk execute identical AWK functions. Their token counts measure that AWK file. The result for bawk measures its interpreter, with no claim about native Blood code. ZeroLang runs the 0.3.4 source compiler. Later machine-code editions have a different contract.",
    "Node runs the JavaScript and TypeScript drivers. TypeScript adds function annotations. C++ builds the same source as C. Driver, runtime and initialization costs can dominate short tasks.",
    "The project selected these integer and ASCII programs. Related tasks and shared drivers may violate the assumption of independent, exchangeable families. These results cover this host and workload. They cannot establish a universal language ranking or independent acceptance.",
    data.model + ", logical CPU " + data.cpu + ". " + data.host.samples.toLocaleString("en-US") + " host samples. Observation gaps include " + data.host.gaps.map(s => s.replaceAll("_"," ")).join(", ") + "."
  ]) info.append(el("p", text));
  const scroll = el("div", undefined, "match-audit");
  const audit = el("table");
  const head = audit.createTHead().insertRow();
  for (const name of ["Elapsed vs C", "Wins", "Ties", "p", "Holm p", "Session 1", "Session 2", "Omit one family"]) head.append(el("th", name));
  const body = audit.createTBody();
  for (const [n,test] of Object.entries(data.tests)) {
    const row = body.insertRow();
    row.append(el("th",matchedLabel(n)));
    for (const value of [test.wins, test.ties, test.p.toPrecision(3), test.adjusted.toPrecision(3),
      ...test.sessions.map(factor), range(test.omit)]) row.insertCell().textContent = value;
  }
  scroll.append(audit);
  info.append(scroll);
  $("match-raw").href = "matched-runs/" + Object.keys(data.history)[0];
  for (const [file, run] of Object.entries(data.history)) {
    const p = el("p");
    p.append(link("Edition " + run.edition + " · " + run.implementations + " implementations · " + run.finished + " · " + run.revision.slice(0,8), "matched-runs/" + file), " · SHA-256 " + run.sha256);
    info.append(p);
  }

  const category = n => names.includes(matchedEntry(n)) ? 1 : Object.keys(data.groups[n]).length ? 2 : 3;
  const measured = all.filter(n => category(n) !== 3).length;
  $("language-counts").textContent = all.length + " listed · " + measured + " with measurements · " + names.length + " matched implementations";
  const search = $("language-search"), status = $("language-status"), choices = $("language-choices");
  const links = $("language-links");
  const notes = {
    Blood:"Blood’s bawk runs the same AWK source as GNU Awk. Native Blood compiler results are unavailable. Separate studies measure its other tools.",
    ZeroLang:"The matched study uses the 0.3.4 source compiler. The newer machine-code format needs a separate host contract.",
    Bend:"Clamp, proof checking and source length. No matched implementation in this edition.",
    Lean:"The matched programs use compiled Lean. Proof-checking results use a separate study."
  };
  let selected = all.includes(query.get("language")) ? query.get("language") : "Metal";
  function show(n) {
    selected = n;
    for (const button of choices.children) button.setAttribute("aria-pressed", String(button.value === n));
    const intro = el("p");
    intro.append(el("strong", n), " · ", notes[n] || ["", "Matched implementation", "Separate studies only",
      "No verified implementation in the published studies. No score."][category(n)]);
    links.replaceChildren(intro);
    if (category(n) === 1) links.append(link("Overall leaderboard", "?focus=" + encodeURIComponent(matchedEntry(n)) + "#matched"));
    for (const [suite,[task,metric]] of Object.entries(data.groups[n])) {
      const params = new URLSearchParams({suite,task,metric,entry:n});
      links.append(link(suite, "?" + params + "#benchmarks"));
    }
    if (category(n) === 1 && n !== "Metal")
      links.append(link("Compare with Metal", "./?compare=" + encodeURIComponent(matchedEntry(n)) + "#compare"));
    if (n === "Blood") links.append(link("Compare utilities", "./?compare=Blood#compare"));
    if (n === "Bend") links.append(link("Compare with Metal", "./?compare=Bend#compare"));
  }
  function filter() {
    const term = search.value.trim().toLowerCase();
    const matches = all.filter(n => n.toLowerCase().includes(term) && (!status.selectedIndex || category(n) === status.selectedIndex));
    choices.replaceChildren();
    for (const n of matches) {
      const button = el("button");
      button.type = "button";
      button.value = n;
      languages.label(button, n);
      button.onclick = () => { change("language", n); show(n); };
      choices.append(button);
    }
    if (!matches.length) { links.textContent = "No languages match these filters."; return; }
    const exact = matches.find(n => n.toLowerCase() === term);
    show(exact || (matches.includes(selected) ? selected : matches[0]));
    const chosen = choices.querySelector('[aria-pressed="true"]');
    choices.scrollTop = term || query.has("language") ? chosen.offsetTop - 8 : 0;
  }
  status.onchange = search.oninput = filter;
  filter();
})();
