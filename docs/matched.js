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
  const query = new URLSearchParams(location.search);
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
  function change(key, value) {
    const url = new URL(location.href);
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
    history.replaceState(null, "", url);
    window.dispatchEvent(new Event("matchedchange"));
  }
  for (const [file, run] of Object.entries(data.history)) {
    const text = "Edition " + run.edition + " · " + run.finished.slice(0,10) +
      " · " + run.implementations + " entries · Metal " + run.revision.slice(0,8) + " · raw trials";
    $("archive-dates").append(link(text, "matched-runs/" + file));
  }

  const category = n => names.includes(matchedEntry(n)) ? 1 : Object.keys(data.groups[n]).length ? 2 : 3;
  const measured = all.filter(n => category(n) !== 3).length;
  $("language-counts").textContent = all.length + " listed · " + measured + " with measurements · " + names.length + " matched implementations";
  const search = $("language-search"), status = $("language-status"), choices = $("language-choices");
  const links = $("language-links");
  const notes = {
    Alien:"Native x86-64 code. The bootstrap VM compiles the programs before timing starts.",
    Gig:"Native ReleaseFast build. The timed programs include table allocation and cleanup.",
    Fire:"Native build in the system dialect, which Fire’s own compiler uses. It skips contract proofs, so these results say nothing about them.",
    Omega:"Native static build in the strict OM-2 profile, which stops on signed overflow, division by zero and bad indexes. Its logical operators evaluate both sides.",
    Koru:"Compiles through Zig 0.15.2 in ReleaseFast, as Koru’s own benchmarks do. Two one-line Zig procs read the arguments, because std/args stops at 64.",
    Blood:"Blood’s bawk runs the same AWK source as GNU Awk. Native Blood compiler results are unavailable. Separate studies measure its other tools.",
    ZeroLang:"The matched study uses the 0.3.4 source compiler. The newer machine-code format needs a separate host contract.",
    Bend:"Clamp, proof checking and source length. No matched implementation in this edition.",
    Lean:"The matched programs use compiled Lean. Proof-checking results use a separate study."
  };
  const excluded = Object.fromEntries((data.excluded || []).map(entry => [entry.name, entry]));
  let selected = all.includes(query.get("language")) ? query.get("language") : "Metal";
  function show(n) {
    selected = n;
    for (const button of choices.children) button.setAttribute("aria-pressed", String(button.value === n));
    const intro = el("p");
    const skipped = excluded[n] && "Listed in the agentlanguages.dev catalogue. Not measured: " + excluded[n].reason;
    intro.append(el("strong", n), " · ", notes[n] || (data.notes || {})[n] || skipped || ["", "Matched implementation", "Separate studies only",
      "No verified implementation in the published studies. No score."][category(n)]);
    links.replaceChildren(intro);
    if (category(n) === 1) links.append(link("Overall leaderboard", "leaderboard.html?focus=" + encodeURIComponent(matchedEntry(n)) + "#matched"));
    for (const [suite,[task,metric]] of Object.entries(data.groups[n])) {
      const params = new URLSearchParams({suite,task,metric,entry:n});
      links.append(link(suite, "?" + params + "#benchmarks"));
    }
    if (category(n) === 1 && n !== "Metal")
      links.append(link("Compare with Metal", "./?compare=" + encodeURIComponent(matchedEntry(n)) + "#compare"));
    if (n === "Blood") links.append(link("Compare utilities", "./?compare=Blood#compare"));
    if (n === "Bend") links.append(link("Compare with Metal", "./?compare=Bend#compare"));
    if (excluded[n]) links.append(link("Catalogue entry", excluded[n].url));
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
