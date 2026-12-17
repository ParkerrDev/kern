"use strict";

const workloadGroups = (() => {
  const groups = {
    search: {
      columns: ["Metal", "Rust", "Blood"],
      intro: "Search 3,725 source files or scan 40 compressed files.",
      note: "Metal uses lgrep with zstd for compressed input and lfind for file listing. The other tools are ripgrep and bgrep. Binary sizes cover the search tools only.",
      rows: [["literal", "Find “fn ”"], ["matching", "Matching files"], ["lines", "Count lines"],
        ["files", "List files"], ["compressed", "Search .zst files"], ["literal", "Binary size", "bytes"]]
    },
    find: {
      columns: ["Metal", "Rust", "Blood"],
      intro: "Find paths across 395,600 files, directories and links.",
      note: "lfind, fd and bfd returned the same paths after sorting. Metal uses a filename pattern for the numbered Rust files.",
      rows: [["default", "Visible paths"], ["unrestricted", "All paths"], ["jpg", "JPEG files"],
        ["links", "Symbolic links"], ["suffix", "Digit before .rs"], ["empty", "Empty files"]]
    },
    disk: {
      columns: ["Program", "Time", "Peak memory"],
      intro: "Add up the sizes of 3,725 files in a directory tree.",
      note: "Apparent file size, excluding directory metadata. Each program reported the same total after normalization. Memory is the median peak per run.",
      programs: {"Metal": "Metal", Blood: "Blood · bdu", C: "C · GNU du", Go: "Go · gdu",
        dust: "Rust · dust", diskus: "Rust · diskus", dua: "Rust · dua"}
    },
    json: {
      columns: ["Metal", "C", "Blood"],
      intro: "Work with data from other tools. Read 235,000 JSON records or build an object from 5,000 entries.",
      note: "Metal reads a fixed field order with unescaped strings. jq and bjq are general query tools. Sorting keys leaves a single name unchanged.",
      rows: [["name", "Read names"], ["sorted", "Names with -S"], ["project", "Filter and select"],
        ["compact", "Compact JSON"], ["entries", "From entries"]]
    },
    text: {
      columns: ["Metal", "C", "Blood"],
      intro: "Process one million rows of comma-separated numbers.",
      note: "Metal uses a program written for these three columns. mawk and bawk interpret the equivalent expressions.",
      rows: [["sum", "Sum a column"], ["first", "Print first field"], ["count", "Count by key"],
        ["regex", "Match 5xx"], ["status404", "Match 404"]]
    }
  };

  const table = document.querySelector("#workloads");
  const tabs = document.querySelectorAll("[data-suite]");
  const format = (n, unit) => {
    if (unit === "bytes") return (n / 1024).toLocaleString("en-US", {maximumFractionDigits: 1}) + " KiB";
    if (unit === "rss") return (n / 1024).toFixed(2) + " MiB";
    return n.toFixed(2) + " ms";
  };

  function draw(key) {
    const group = groups[key];
    const disk = group.programs;
    const headings = disk ? group.columns : ["Task", ...group.columns];
    const rows = disk ? Object.entries(metalData.cli.apparent)
      .sort((a, b) => a[1].wall - b[1].wall)
      .map(([tool, values]) => [disk[tool], [values.wall, values.rss], ["wall", "rss"]])
      : group.rows.map(([id, label, unit = "wall"]) => {
        const data = metalData.cli[id] || metalData.utilities[id];
        return [label, group.columns.map(tool => data[tool][unit]), group.columns.map(() => unit)];
      });
    for (const tab of tabs) tab.setAttribute("aria-pressed", tab.dataset.suite === key);
    document.getElementById("suite-description").textContent = group.intro;
    document.getElementById("suite-note").textContent = "Earlier Linux runs. See the Blood comparison for the new measurements. " + group.note;
    table.tHead.replaceChildren();
    table.tBodies[0].replaceChildren();
    const head = table.tHead.insertRow();
    headings.forEach(label => {
      const cell = document.createElement("th");
      cell.scope = "col";
      languages.label(cell, label);
      head.append(cell);
    });
    for (const [name, values, units] of rows) {
      const tr = table.tBodies[0].insertRow();
      const label = document.createElement("th");
      label.scope = "row";
      languages.label(label, name);
      tr.append(label);
      values.forEach((n, i) => {
        const cell = tr.insertCell();
        const field = disk ? rows.map(row => row[1][i]) : values;
        const max = Math.max(...field);
        if (n === languages.winner(field)) cell.className = "winner";
        cell.textContent = format(n, units[i]);
        const bar = document.createElement("i");
        bar.style.width = n / max * 100 + "%";
        cell.append(bar);
      });
    }
  }
  for (const tab of tabs) tab.onclick = () => draw(tab.dataset.suite);
  draw("search");
  return groups;
})();

// Compare only implementations that ran the same task. Keep distinct
// runtimes and compiler configurations separate in the selector.
(() => {
  const peer = document.getElementById("peer");
  const program = $("pair-task");
  const measure = document.getElementById("pair-measure");
  const bloodRows = $("blood-rows");
  const options = document.getElementById("pair-options");
  const query = new URLSearchParams(location.search);
  if (Object.hasOwn(metalData.matched, query.get("program"))) program.value = query.get("program");
  if (["cpu", "rss", "sumrss", "pss"].includes(query.get("measure"))) measure.value = query.get("measure");
  if (["utilities", "walk", "lookup", "previous", "all", "original", "search", "followups", "focus", "fields", "words", "columns", "thresholds", "queries", "updates", "compound", "groups", "objects", "awk", "space", "subtrees", "branches", "settled", "ranked", "scale", "regex", "runs", "backrefs", "lookaround", "recursive", "choices", "zstandard", "codec", "glyphs", "annotations", "packed", "lexicon", "catalog", "survey", "indexed", "wide", "multiple", "triples", "streams", "phrases", "folding", "guards"].includes(query.get("rows"))) bloodRows.value = query.get("rows");
  const body = document.querySelector("#paired tbody");
  const field = Object.values(metalRace.field.cases);
  const matchedNames = new Map(Object.keys(matchedData.overall).map(n => [
    n === "ZeroLang" ? "Zero" : n === "Objective-C" ? "ObjC" : n, n
  ]));
  const names = new Set([...Object.keys(metalData.metrics), ...matchedNames.keys(), ...field.map(row => row.name), "Blood"]);
  names.delete("Metal");
  names.delete("Strict");
  const labels = {Zero: "ZeroLang", ObjC: "Objective-C", "ASM x86-64": "Assembly (x86-64)"};
  for (const name of [...names].sort((a, b) => a.localeCompare(b))) {
    peer.add(new Option(labels[name] || name, name));
  }
  const requested = languages.peerName(query);
  peer.value = names.has(requested) ? requested : "Rust";

  function choose(name) {
    peer.value = name;
    peer.dispatchEvent(new Event("change", {bubbles: true}));
  }

  const shortcuts = $("peer-shortcuts");
  for (const name of ["Rust", "Zero", "Lean", "Bend", "Blood"]) {
    if (!names.has(name)) continue;
    const button = document.createElement("button");
    button.value = name;
    button.setAttribute("aria-label", "Compare Metal with " + (labels[name] || name));
    languages.label(button, name, labels[name] || name);
    button.onclick = () => choose(name);
    shortcuts.append(button);
  }

  // Keep the directory in sync with the data behind the charts.
  const proofs = [
    ["induction", "addition", "Addition"], ["sequences", "sequences", "List length"], ["sets", "sets", "Set union"]
  ];
  const covered = {
    All: names,
    "Matched programs": new Set(matchedNames.keys()),
    Tokens: new Set([...Object.keys(metalData.metrics), ...matchedNames.keys()]),
    Clamp: new Set([...Object.keys(metalData.metrics).filter(name => Number.isFinite(metalData.metrics[name].process)),
      ...Object.keys(metalData.matched.clamp)]),
    "Word pairs": new Set(field.map(row => row.name)),
    "Command line": new Set(Object.values({...metalData.utilities, ...metalData.cli}).flatMap(Object.keys)),
    Proofs: new Set(proofs.flatMap(([key]) => metalData[key].results.map(row => row[0])))
  };
  const filters = $("coverage-filters");
  const directory = $("coverage-peers");
  for (const option of peer.options) {
    const name = option.value;
    const link = document.createElement("a");
    link.href = "?compare=" + encodeURIComponent(name === "Zero" ? "ZeroLang" : name) + "#compare";
    link.dataset.name = name;
    languages.label(link, name, option.text);
    link.onclick = event => {
      if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
      event.preventDefault();
      choose(name);
      $("peer-pick").focus({preventScroll: true});
      $("compare").scrollIntoView();
    };
    directory.append(link);
  }
  function filter(key) {
    for (const item of filters.children) item.setAttribute("aria-pressed", item.value === key);
    for (const link of directory.children) link.hidden = !covered[key].has(link.dataset.name);
  }
  for (const [key, group] of Object.entries(covered)) {
    const button = document.createElement("button");
    button.value = key;
    button.textContent = key + " · " + [...names].filter(name => group.has(name)).length;
    button.onclick = () => filter(key);
    filters.append(button);
  }
  filter("All");
  if (location.hash === "#coverage") $("coverage").open = true;

  function add(label, path, a, b, unit, digits, interval) {
    if (!Number.isFinite(a) || !Number.isFinite(b)) return;
    const row = body.insertRow();
    const heading = document.createElement("th");
    heading.scope = "row";
    const link = document.createElement("a");
    link.href = path;
    link.textContent = label;
    if (interval) {
      const [lo, hi] = interval;
      link.title = "Metal / Blood, adjusted 95% interval " + lo.toFixed(3) + " to " + hi.toFixed(3);
      if (lo <= 1 && hi >= 1) {
        link.textContent += " †";
        link.setAttribute("aria-label", label + ", inconclusive");
      }
    }
    heading.append(link);
    row.append(heading);
    for (const n of [a, b]) {
      const text = n.toLocaleString("en-US", {maximumFractionDigits: digits, minimumFractionDigits: digits});
      const cell = row.insertCell();
      cell.textContent = text + unit;
      if (n === languages.winner([a, b])) cell.className = "winner";
    }
  }

  function compare() {
    const name = peer.value;
    for (const button of shortcuts.children) button.setAttribute("aria-pressed", button.value === name);
    for (const link of directory.children) link.setAttribute("aria-current", link.dataset.name === name);
    const counts = tokenScores();
    const scores = counts[name];
    const matched = matchedNames.get(name);
    const sample = matchedData.overall[matched];
    $("pair-encoding-options").hidden = !scores && !sample;
    const runs = metalData.matched[program.value];
    const hasRun = Object.hasOwn(runs, name);
    $("pair-task-options").hidden = !hasRun;
    const impl = field.find(row => row.name === name);
    const notes = [];
    body.replaceChildren();
    languages.label(document.getElementById("metallang-title"), "Metal");
    languages.label(document.getElementById("peer-title"), name, labels[name] || name);
    if (sample) {
      const link = "leaderboard.html?focus=" + encodeURIComponent(matched) + "#matched";
      for (const [i, label] of ["Matched elapsed", "Matched CPU", "Matched peak RSS"].entries()) {
        add(label, link, matchedData.overall.Metal[i], sample[i], i === 2 ? " KiB" : " ms", i === 2 ? 1 : 3);
      }
      const encoding = $("encoding").value;
      const index = matchedData.encodings.indexOf(encoding);
      add("Matched file tokens", "matched-source.csv", matchedData.complete.Metal[index], matchedData.complete[matched][index], "", 0);
      notes.push("Matched times include launch. The " + encoding + " file count includes the driver and all " +
        Object.keys(matchedData.tasks).length + " functions. Open a timing row for uncertainty against C.");
    }
    if (name === "Zero") notes.push("ZeroLang 0.3.4 used release-fast in the matched study and the tiny profile for the original clamp test. The newer machine-code format needs a separate comparison.");
    if (name === "Blood (bawk)") notes.push("The Blood interpreter executes the same AWK file as GNU Awk. Native Blood compiler results are unavailable.");
    if (covered.Proofs.has(name)) {
      for (const [key, file, label] of proofs) {
        const times = new Map(metalData[key].results);
        add(label + " proof", "proof-" + file + ".csv", times.get("Metal"), times.get(name), " ms", 3);
      }
      notes.push("Proof times include tool startup and exclude the separate Lean replay of Metal’s proofs. The checkers provide different guarantees.");
    }
    if (scores) {
      for (const [key, label] of [["program", "Tokens / program"], ["task", "Tokens / task"],
        ["result", "Tokens / pass"], ["build", "Clamp build"], ["process", "Clamp run"],
        ["rss", "Clamp memory"], ["bytes", "Clamp binary"]]) {
        const [unit, digits] = measures[key];
        const recent = unit && hasRun;
        const data = recent ? runs : unit ? metalData.metrics : counts;
        const guide = recent ? "measurements.md#three-programs" :
          unit ? "measurements.md#original-clamp-benchmark-pilot" : "tokens.md";
        const title = recent ? label.replace("Clamp", program.selectedOptions[0].text) : label;
        add(title, "https://github.com/ParkerrDev/metal-lang/blob/master/docs/" + guide,
          data["Metal"][key], data[name][key], unit, digits);
      }
      if (hasRun) {
        add(program.selectedOptions[0].text + " tokens", "https://github.com/ParkerrDev/metal-lang/blob/master/docs/tokens.md",
          counts["Metal"][program.value], scores[program.value], "", 0);
        notes.push("Memory is sampled at the first output write.");
        if (name === "C") notes.push("C uses GCC. See More benchmarks for Clang.");
        if (name === "ASM x86-64") notes.push("Assembly calls libc for input and output.");
      }
      if (name === "Cobalt") notes.push("Cobalt uses co 0.7.1 with LLVM 16.");
      if (name === "HolyC") notes.push("HolyC uses the Linux hcc port.");
      notes.push($("encoding").value + " counts source tokens. Both submissions passed all 112 cases across three programs. Task and pass counts include the brief. Prompts beyond that brief and agent retries were unmeasured.");
    }
    if (impl) {
      for (const key of ["large", "small"]) {
        add(metalRace.field[key].pairs.toLocaleString("en-US") + " word pairs", "levenshtein-field.csv",
          metalRace.field.cases.kern[key].ms, impl[key].ms, " ms", 2);
      }
      notes.push("Word pairs use three runs per implementation.");
    }
    const glyphs = name === "Blood" && bloodRows.value === "glyphs";
    const annotations = name === "Blood" && bloodRows.value === "annotations";
    const packed = name === "Blood" && bloodRows.value === "packed";
    const lexicon = name === "Blood" && bloodRows.value === "lexicon";
    const catalog = name === "Blood" && bloodRows.value === "catalog";
    const survey = name === "Blood" && bloodRows.value === "survey";
    const indexed = name === "Blood" && bloodRows.value === "indexed";
    const wide = name === "Blood" && bloodRows.value === "wide";
    const multiple = name === "Blood" && bloodRows.value === "multiple";
    const triples = name === "Blood" && bloodRows.value === "triples";
    const streams = name === "Blood" && bloodRows.value === "streams";
    const phrases = name === "Blood" && bloodRows.value === "phrases";
    const folding = name === "Blood" && bloodRows.value === "folding";
    const guards = name === "Blood" && bloodRows.value === "guards";
    const codec = name === "Blood" && bloodRows.value === "codec";
    const zstandard = codec || (name === "Blood" && bloodRows.value === "zstandard");
    const choices = name === "Blood" && bloodRows.value === "choices";
    const recursive = name === "Blood" && bloodRows.value === "recursive";
    const lookaround = name === "Blood" && bloodRows.value === "lookaround";
    const backrefs = name === "Blood" && bloodRows.value === "backrefs";
    const byteRuns = name === "Blood" && bloodRows.value === "runs";
    const regex = name === "Blood" && bloodRows.value === "regex";
    const subtrees = name === "Blood" && bloodRows.value === "subtrees";
    const branches = name === "Blood" && bloodRows.value === "branches";
    const settled = name === "Blood" && bloodRows.value === "settled";
    const ranked = name === "Blood" && bloodRows.value === "ranked";
    const scale = name === "Blood" && bloodRows.value === "scale";
    const groupAvailable = scale || branches || ranked || settled;
    $("pair-rss").textContent = groupAvailable ? "Largest process RSS" : "Resident memory";
    for (const key of ["sumrss", "pss"]) {
      const option = $("pair-" + key);
      if (!groupAvailable && measure.value === key) measure.value = "rss";
      option.hidden = option.disabled = !groupAvailable;
    }
    const metric = measure.value;
    const groupMemory = metric === "sumrss" || metric === "pss";
    const memory = metric === "rss" || groupMemory;
    $("blood-options").hidden = name !== "Blood";
    options.hidden = true;
    const featured = [["literal", "Literal search"], ["empty", "Find empty files"],
      ["apparent", "Disk usage"], ["project", "Filter JSON"], ["sum", "Sum a column"]];
    const original = name === "Blood" && bloodRows.value === "original";
    const walk = name === "Blood" && bloodRows.value === "walk";
    const lookup = name === "Blood" && bloodRows.value === "lookup";
    const previous = name === "Blood" && bloodRows.value === "previous";
    const utilities = name === "Blood" && ["summary", "utilities"].includes(bloodRows.value);
    const joint = name === "Blood" && bloodRows.value === "all";
    const all = original || joint || lookup || previous || (utilities && bloodRows.value === "utilities");
    const followups = name === "Blood" && bloodRows.value === "followups";
    const search = name === "Blood" && bloodRows.value === "search";
    const space = name === "Blood" && bloodRows.value === "space";
    const awk = name === "Blood" && bloodRows.value === "awk";
    const updates = name === "Blood" && bloodRows.value === "updates";
    const compound = name === "Blood" && bloodRows.value === "compound";
    const groups = name === "Blood" && bloodRows.value === "groups";
    const objects = name === "Blood" && bloodRows.value === "objects";
    const queries = name === "Blood" && bloodRows.value === "queries";
    const thresholds = name === "Blood" && bloodRows.value === "thresholds";
    const columns = name === "Blood" && bloodRows.value === "columns";
    const words = name === "Blood" && bloodRows.value === "words";
    const fields = name === "Blood" && bloodRows.value === "fields";
    const focus = name === "Blood" && bloodRows.value === "focus";
    const study = utilities || walk ? metalData.bloodUtilities :
      lookup ? metalData.bloodLookup :
      previous ? metalData.bloodPrevious :
      updates ? metalData.bloodUpdates :
      compound ? metalData.bloodCompound :
      groups ? metalData.bloodGroups :
      glyphs ? metalData.bloodGlyphs :
      annotations ? metalData.bloodAnnotations :
      packed ? metalData.bloodPacked :
      lexicon ? metalData.bloodLexicon :
      catalog ? metalData.bloodCatalog :
      survey ? metalData.bloodSurvey :
      indexed ? metalData.bloodIndexed :
      wide ? metalData.bloodWide :
      multiple ? metalData.bloodMultiple :
      triples ? metalData.bloodTriples :
      streams ? metalData.bloodStreams :
      phrases ? metalData.bloodPhrases :
      folding ? metalData.bloodFolding :
      guards ? metalData.bloodGuards :
      codec ? metalData.bloodCodec :
      zstandard ? metalData.bloodZstandard :
      choices ? metalData.bloodChoices :
      recursive ? metalData.bloodRecursive :
      lookaround ? metalData.bloodLookaround :
      settled ? metalData.bloodSettled :
      ranked ? metalData.bloodRanked :
      branches ? metalData.bloodBranches :
      subtrees ? metalData.bloodSubtrees :
      backrefs ? metalData.bloodBackrefs : byteRuns ? metalData.bloodRuns : regex ? metalData.bloodRegex : scale ? metalData.bloodScale : space ? metalData.bloodSpace : awk ? metalData.bloodAwk : objects ? metalData.bloodObjects :
      thresholds ? metalData.bloodThresholds :
      columns ? metalData.bloodFieldPairs :
      words ? metalData.bloodWords :
      queries ? metalData.bloodQueries : fields ? metalData.bloodFields : focus ? metalData.bloodTail : joint ? metalData.bloodJoint : null;
    const bloodFile = utilities || walk ? "blood-recheck.csv" :
      lookup ? "blood-lookup.csv" :
      previous ? "blood-utilities.csv" :
      updates ? "blood-updates.csv" :
      compound ? "blood-compound.csv" :
      groups ? "blood-groups.csv" :
      glyphs ? "blood-glyphs.csv" :
      annotations ? "blood-annotations.csv" :
      packed ? "blood-packed.csv" :
      lexicon ? "blood-lexicon.csv" :
      catalog ? "blood-catalog.csv" :
      survey ? "blood-survey.csv" :
      indexed ? "blood-indexed.csv" :
      wide ? "blood-wide.csv" :
      multiple ? "blood-multiple.csv" :
      triples ? "blood-triples.csv" :
      streams ? "blood-streams.csv" :
      phrases ? "blood-phrases.csv" :
      folding ? "blood-folding.csv" :
      guards ? "blood-guards.csv" :
      codec ? "blood-codec.csv" :
      zstandard ? "blood-zstandard.csv" :
      choices ? "blood-choices.csv" :
      recursive ? "blood-recursive.csv" :
      lookaround ? "blood-lookaround.csv" :
      settled ? "blood-settled.csv" :
      ranked ? "blood-ranked.csv" :
      branches ? "blood-branches.csv" :
      subtrees ? "blood-subtrees.csv" :
      backrefs ? "blood-backrefs.csv" : byteRuns ? "blood-runs.csv" : regex ? "blood-regex.csv" : scale ? "blood-scale.csv" : space ? "blood-space.csv" : awk ? "blood-awk.csv" : objects ? "blood-objects.csv" :
      thresholds ? "blood-thresholds.csv" :
      columns ? "blood-field-pairs.csv" :
      words ? "blood-words.csv" :
      queries ? "blood-queries.csv" : fields ? "blood-fields.csv" : search ? "blood-search.csv" : followups ? "blood-followups.csv" :
      original ? "blood.csv" : focus ? "blood-tail.csv" : "blood-joint.csv";
    $("blood-csv").href = bloodFile;
    const directoryRows = [
      ["default", "Visible paths"], ["unrestricted", "All paths (-u)"], ["paths", "All paths (-H -I)"],
      ["jpg", "JPEG files"], ["links", "Symbolic links"], ["suffix", "Digit before .rs"],
      ["empty", "Find empty files"]
    ];
    const longSearchLabels = {
      vienna: "Vienna street closure",
      report: "French verification report",
      greek: "Greek log entry",
      update: "Cyrillic service update",
      remote: "Deseret and the Kelvin sign",
      queue: "Queue limit in micrometres",
      session: "User session with long s",
      cjk: "Japanese log destination",
      prefix: "128 letters a followed by b",
      sigma: "96 sigmas followed by µ",
      period: "Alternating letters and a rare suffix",
      derive: "Rust derive attribute",
      config: "Rust target architecture",
      create: "Rust constructor with long s",
      compare: "Rust comparison result",
      code: "Rust repository URL",
      import: "Path import",
      raise: "Raise ValueError",
      assert: "Assertion with long s",
      process: "Process call with str",
      target: "AArch64 target flags",
      result: "Return a process result",
      cycle: "Three-letter cycle",
      bracket: "Brackets and braces",
      state: "Repeated status words",
      wide: "Variable-width prefix",
      path: "Resolved file path",
      failure: "ValueError handler"
    };
    const annotationRows = [
      ["ja", "Japanese · 64 names"],
      ["ko", "Korean · 64 names"],
      ["zh", "Chinese · 64 names"],
      ["hi", "Hindi · 64 names"],
      ["th", "Thai · 64 names"],
      ["ta", "Tamil · 64 names"],
      ["ka", "Georgian · 64 names"],
      ["el", "Greek · 64 names"],
      ["ar", "Arabic · 64 names"],
      ["ru", "Russian · 64 names"],
      ["fr", "French · 64 names"],
      ["en", "English · 64 names"],
      ["small", "Japanese · 32 names"],
      ["mixed", "256 names across 12 languages"],
      ["symbols", "128 symbols"],
      ["exclude", "Exclude 64 names"]
    ];
    const catalogRows = [
      ["codes64", "64 character codes"],
      ["codes512", "512 character codes"],
      ["codes1024", "1,024 character codes"],
      ["codes4096", "4,096 character codes"],
      ["names64", "64 character names"],
      ["names256", "256 character names"],
      ["latin", "Spanish, French, German and Vietnamese"],
      ["east", "Japanese, Chinese and Korean"],
      ["cyrillic", "Ukrainian and Russian"],
      ["rtl", "Arabic and Hebrew"],
      ["mixed", "256 names across 18 locales"],
      ["exclude", "Exclude 64 names"]
    ];
    const projectRows = [
      ["flags16", "16 command flags"],
      ["flags17", "17 command flags"],
      ["flags32", "32 command flags"],
      ["flags64", "64 command flags"],
      ["words16", "16 diagnostic words"],
      ["words17", "17 diagnostic words"],
      ["words32", "32 diagnostic words"],
      ["words64", "64 diagnostic words"],
      ["ids17", "17 session IDs"],
      ["ids64", "64 session IDs"],
      ["ids256", "256 session IDs"],
      ["syntax", "Rune · 24 keywords"],
      ["layout", "Rune · 48 layout terms"],
      ["extensions", "Rune · 32 file extensions"],
      ["scripts", "Log · 24 multilingual terms"],
      ["tasks", "Log · 128 task IDs"],
      ...(packed || indexed || survey ? [
        ["actions", "Code · 64 action words"],
        ["geometry", "Code · 77 geometry terms"],
        ["options", "Code · 65 command flags"],
        ["python", "Code · 72 Python names"],
        ["inventory", "Stock · 256 item codes"],
        ["depots", "Stock · 96 depot codes"]
      ] : [])
    ];
    const rows = zstandard ? [
      ["numbered", "Numbered lines in 40 files"],
      ["joined", "Numbered lines in one file"],
      ["source", "Source in one file"],
      ["shards", "Source in 32 files"],
      ["repeated", "Repeated lines"],
      ["literals", "Base64 records"]
    ] : choices ? [
      ["todos", "TODO, FIXME or HACK"],
      ["errors", "Panic and placeholder macros"],
      ["abi", "External calling conventions"],
      ["bounds", "Pointer-sized integers"],
      ["types", "Fixed-width integers"],
      ["test", "Test attributes"],
      ["fields", "Public type definitions"],
      ["docs", "Documentation comments"],
      ["results", "Result and option constructors"],
      ["imports", "Simple imports and modules"],
      ["suffix", "Method calls"],
      ["links", "Repository and library links"]
    ] : recursive ? [
      ["files", "List visible files"],
      ["hidden", "List all files"],
      ["lit", "Lines containing TODO"],
      ["listing", "Files containing unsafe"],
      ["numbered", "Number pub struct lines"],
      ["function", "Find function definitions"],
      ["ref", "Repeated equality operands"],
      ["context", "Methods taking &self"],
      ["project", "Apply project rules"],
      ["projectall", "Bypass project rules"],
      ["projectlit", "TODO with project rules"],
      ["projectfn", "Functions with project rules"],
      ["rust", "List Rust files"],
      ["modules", "TODO in module files"],
      ["filter", "TODO outside test directories"],
      ["select", "Functions in project modules"]
    ] : glyphs || annotations ? annotationRows :
      packed ? [...catalogRows, ...projectRows] :
      lexicon || catalog ? catalogRows :
      wide || indexed || survey ? projectRows :
      multiple ? [
      ["script", "Four scripts"],
      ["cities", "Wien, Osaka and Kelvin"],
      ["pair", "Two service messages"],
      ["messages", "Eight service messages"],
      ["overlap", "Duplicate and overlapping words"],
      ["states", "Three status values"],
      ["targets", "Four CPU names"],
      ["names", "Four language names"],
      ["headers", "Python imports"],
      ["functions", "Four entry points"],
      ["exceptions", "Eight error names"],
      ["options", "Sixteen command flags"],
      ["single_city", "Control · Wien"],
      ["single_state", "Control · status=ok"],
      ["single_phrase", "Control · Vienna closure"],
      ["single_target", "Control · AArch64"],
      ["tools", "Run 2 · Metal utilities"],
      ["editor", "Run 2 · Editor terms"],
      ["control", "Run 2 · Control flow"],
      ["places", "Run 2 · Place names and Kelvin"],
      ["units", "Run 2 · Units"],
      ["services", "Run 2 · Service terms"]
    ] : triples || streams || phrases ? Object.keys(study.scores).map(key =>
      [key, (study.detail[key].reserved ? "Reserved · " : "") + longSearchLabels[key]]) : folding ? [
      ["kelvin", "KELVIN and the Kelvin sign"],
      ["sigma", "Greek word Σίγμα"],
      ["street", "Straße with sharp S"],
      ["data", "Cyrillic word данные"],
      ["angstrom", "ÅNGSTRÖM in two cases"],
      ["micro", "µm and Greek mu"],
      ["deseret", "Deseret letter in 𐐀emo"],
      ["tokyo", "Uncased text 東京"],
      ["sharp", "Single capital ẞ"],
      ["status", "ſtatus with long s"],
      ["umlaut", "Single letter Ä"],
      ["delta", "Greek word ΔΕΛΤΑ"],
      ["table", "Accent inside tábla"],
      ["element", "Two accents in élément"],
      ["omega", "Greek and Latin Ωmega"]
    ] : guards ? [
      ["scope", "Repeated name around ::"],
      ["call", "Call with a repeated name"],
      ["equality", "Full words around =="],
      ["assignment", "Assignment after a space"],
      ["space", "Identical adjacent words"],
      ["field", "Field repeated without ::"],
      ["path", "Adjacent path components"],
      ["range", "Identical range limits"],
      ["member", "Member outside a chain"],
      ["letters", "Repeated lowercase letters"],
      ["colon", "Paired colons in isolation"],
      ["hyphen", "Single hyphen between repeats"],
      ["same", "Equality after a space"],
      ["scoped", "Repeated text before ::"],
      ["struct", "Field before a comma"]
    ] : lookaround ? [
      ["behind", "Names after fn"],
      ["ahead", "pub before fn"],
      ["nonpub", "fn without pub"],
      ["nontest", "Names without test_"],
      ["methods", "Methods taking &self"],
      ["types", "Generic impl"],
      ["todo", "Comments containing TODO"],
      ["comments", "Comments without a third slash"],
      ["unsafe", "Standalone unsafe"],
      ["impl", "impl without for"],
      ["public", "Public functions"],
      ["names", "Lowercase function names"]
    ] : backrefs ? [
      ["equality", "Same text around =="],
      ["doubled", "Repeated word suffix"],
      ["words", "Two identical words"],
      ["scope", "Same text around ::"],
      ["member", "Repeated text after a dot"],
      ["inequality", "Same text around !="],
      ["assignment", "Self-assignment"],
      ["hyphen", "Repeated text after a hyphen"]
    ] : byteRuns ? [
      ["digits", "Five or more digits"],
      ["upper", "Uppercase words"],
      ["indent", "Deep indentation"],
      ["bytes", "Three or more high bytes"],
      ["punct", "Symbol runs"],
      ["camel", "Uppercase inside lowercase"],
      ["enum", "Uppercase names ending in digits"],
      ["tail", "Trailing punctuation"]
    ] : regex ? [
      ["fn", "Function names"],
      ["trait", "Public types and traits"],
      ["derive", "Derive attributes"],
      ["result", "Result and Option returns"],
      ["comment", "Punctuated doc comments"],
      ["impl", "Generic implementations"],
      ["constant", "Constant names"],
      ["unsafe", "Unsafe functions"]
    ] : ranked || settled ? [
      ["source-auto", "Source · top 20 by size, defaults"],
      ["source-one", "Source · top 20 by size, 1 CPU"],
      ["source-disk", "Source · top 64 on disk, 2 CPUs"],
      ["source-deep", "Source · top 256 by size, 2 CPUs"],
      ["source-level", "Source · top 12 to depth 2, 1 CPU"],
      ["mixed-bytes", "Mixed · top 20 by size, 2 CPUs"],
      ["mixed-disk", "Mixed · top 16 on disk, 1 CPU"],
      ["mixed-links", "Mixed · top 100 counting links, 2 CPUs"],
      ["big-bytes", "Linked · top 20 by size, 2 CPUs"],
      ["big-disk", "Linked · top 20 on disk, 2 CPUs"],
      ["big-level", "Linked · top 32 to depth 2, 2 CPUs"],
      ["big-one", "Linked · top 20 by size, 1 CPU"]
    ] : subtrees || branches ? [
      ["source-root", "Source · bytes to depth 1"],
      ["source-disk", "Source · allocated KiB to depth 4"],
      ["source-all", "Source · all 969 directories"],
      ["mixed-bytes", "Mixed · bytes per directory"],
      ["mixed-disk", "Mixed · allocated KiB per directory"],
      ["mixed-links", "Mixed · count every name"],
      ["big-bytes", "Linked · bytes to depth 2"],
      ["big-disk", "Linked · allocated KiB to depth 1"],
      ["big-links", "Linked · count every name to depth 2"],
      ["big-all", "Linked · all 77,601 directories"]
    ] : scale ? [
      ["disk1", "Allocated KiB, 1 CPU"],
      ["disk2", "Allocated KiB, 2 CPUs"],
      ["bytes1", "Apparent bytes, 1 CPU"],
      ["bytes2", "Apparent bytes, 2 CPUs"]
    ] : space ? [
      ["source-disk-1", "Source, allocated KiB, 1 CPU"],
      ["source-disk-2", "Source, allocated KiB, 2 CPUs"],
      ["source-bytes-1", "Source, apparent bytes, 1 CPU"],
      ["source-bytes-2", "Source, apparent bytes, 2 CPUs"],
      ["source-local-1", "Source, allocated KiB with -x, 1 CPU"],
      ["source-local-2", "Source, allocated KiB with -x, 2 CPUs"],
      ["mixed-disk-1", "Mixed, allocated KiB, 1 CPU"],
      ["mixed-disk-2", "Mixed, allocated KiB, 2 CPUs"],
      ["mixed-bytes-1", "Mixed, apparent bytes, 1 CPU"],
      ["mixed-bytes-2", "Mixed, apparent bytes, 2 CPUs"],
      ["mixed-local-1", "Mixed, allocated KiB with -x, 1 CPU"],
      ["mixed-local-2", "Mixed, allocated KiB with -x, 2 CPUs"]
    ] : awk ? [
      ["sum", "Sum a column"],
      ["first", "Print the first field"],
      ["count", "Count by key"],
      ["mask", "Match a status pattern"],
      ["literal", "Find a literal status"],
      ["project", "Reorder three fields"],
      ["printf", "Align two fields"],
      ["freq", "Count words"],
      ["replace", "Replace all matches"],
      ["csv", "Filter and sum CSV"],
      ["sum2", "Sum two columns"],
      ["filter", "Filter two decimals"],
      ["select", "Select columns 1, 2 and 8"],
      ["groupby", "Average by key"],
      ["complex", "Sum weighted maxima"],
      ["stat", "Summarize two columns"],
      ["loop", "Sum ten million terms"],
      ["mandel", "Plot the Mandelbrot set"]
    ] : updates ? [
      ["duration", "Add 7 ms to each duration"],
      ["guest", "Fill missing user names"],
      ["trace", "Delete request traces"],
      ["double", "Double each temperature"],
      ["offset", "Subtract the starting sequence number"],
      ["kind", "Set the event type"],
      ["label", "Append text to titles"],
      ["append", "Append two tags"],
      ["remove", "Delete nested titles"]
    ] : compound ? [
      ["requests", "Group by status and method"],
      ["routes", "Count each method and status"],
      ["accounts", "First request by user name and status"],
      ["readings", "Order by zone and temperature"],
      ["frequencies", "Count each temperature and zone"],
      ["buckets", "Group mixed triples"],
      ["ordered", "Order by rank, flag and key"],
      ["leaders", "First row per flag, key and rank"],
      ["totals", "Count mixed triples"]
    ] : groups ? [
      ["status", "Group by HTTP status"],
      ["methods", "Count requests by method"],
      ["users", "First request per user ID"],
      ["temperature", "Order by temperature"],
      ["zones", "Count readings by zone"],
      ["mixed", "Group mixed keys"],
      ["sort", "Order by mixed keys"],
      ["first", "First record per mixed key"],
      ["counts", "Count each mixed key"]
    ] : objects ? [
      ["name", "22.7 MB · Read user names"],
      ["ordered", "22.7 MB · Read names with key sorting"],
      ["select", "22.7 MB · Select error details"],
      ["compact", "22.7 MB · Compact each record"],
      ["entries", "143 kB · Build one object"],
      ["sorted", "22.7 MB · Sort every object"],
      ["repeat", "434 kB · Replace 2,500 repeated keys"]
    ] : queries ? [
      ["length", "22.7 MB · Count requests"],
      ["errors", "22.7 MB · Count HTTP errors"],
      ["first", "22.7 MB · First request ID"],
      ["last", "22.7 MB · Last request ID"],
      ["sum", "22.7 MB · Sum request times"],
      ["name", "22.7 MB · Read user names"],
      ["select", "22.7 MB · Select error details"],
      ["samples", "2.36 MB · Count readings"],
      ["freeze", "2.36 MB · Count readings at or above zero"],
      ["begin", "2.36 MB · First sequence number"],
      ["end", "2.36 MB · Last sequence number"],
      ["total", "2.36 MB · Sum temperatures"]
    ] : columns || thresholds ? [
      ["two-late", "2 columns · Sum 1 if 2 > 0"],
      ["two-early", "2 columns · Sum 2 if 1 > 0"],
      ["four-late", "4 columns · Sum 1 if 4 > 0"],
      ["four-early", "4 columns · Sum 4 if 1 > 0"],
      ["twelve-late", "12 columns · Sum 1 if 12 > 0"],
      ["twelve-early", "12 columns · Sum 12 if 1 > 0"],
      ["same", "Sum column 12 above 5"],
      ["ordered", "Sum columns 1 and 12"],
      ["reversed", "Sum columns 12 and 1"],
      ["repeated", "Sum column 4 twice"],
      ["above", "Integers · Filter on 4 then 1"],
      ["forward", "Integers · Filter on 1 then 4"],
      ["fractions", "Decimals · Filter on 4 then 1"],
      ["ascending", "Decimals · Filter on 1 then 4"],
      ["negative", "Decimals · Test column 2 twice"],
      ["mean", "Mean of column 4 by column 1"],
      ["sparse", "Sum 8 if 21 > 9,900"],
      ["dense", "Sum 17 if 19 > -9,900"],
      ["interior", "Sum 18 if 5 > 0"],
      ["rotated", "Sum columns 20 and 6"],
      ...(thresholds ? [
        ["single", "Column 1 above 45"],
        ["late", "Column 12 above 45"],
        ["narrow", "Column 21 above 9,500 then 8 above 0"],
        ["broad", "Column 8 above -9,500 then 21 above 0"],
        ["stronger", "Filter on 1, then raise the cutoff on 4"],
        ["weaker", "Lower the cutoff on 4, then test 1"],
        ["apart", "Test 1, then 4, then 1 again"],
        ["run", "Four cutoffs on decimal column 3"]
      ] : [])
    ] : words ? [
      ["first", "Print the first word"],
      ["project", "Print words 6, 2, 4 and 2"],
      ["bytes", "Sum response bytes"],
      ["status", "Match 5xx status codes"],
      ["filter", "Select WARN records"],
      ["errors", "Sum durations for status above 399"],
      ["count", "Count records by host"],
      ["missing", "Find rows missing word 4"],
      ["ragged", "Print words 1, 4 and 8"],
      ["late", "Sum column 64"],
      ["reverse", "Print columns 64, 1 and 32"],
      ["pair", "Sum columns 3 and 59"],
      ["sparse", "Find rare warnings in long rows"],
      ["payload", "Sum values after long payloads"],
      ["tail", "Print words 8 and 6 in long rows"]
    ] : fields ? [
      ["sum", "57 MiB · Sum column 3"],
      ["first", "57 MiB · Print column 1"],
      ["count", "57 MiB · Count by key"],
      ["mask", "57 MiB · Match 5xx status codes"],
      ["literal", "57 MiB · Select 404 responses"],
      ["project", "57 MiB · Print columns 5, 1, 3"],
      ["replace", "57 MiB · Replace api with web"],
      ["errors", "220 MiB · Select WARN records"],
      ["times", "220 MiB · Sum column 6"],
      ["large", "1.13 GB · Sum column 6"]
    ] : focus ? [
      ["jpg", "JPEG files"], ["links", "Symbolic links"], ["suffix", "Digit before .rs"]
    ] : search ? [
      ["alternatives", "Match three patterns"], ["literal", "Literal search"],
      ["matching", "List matching files"], ["lines", "Count matching lines"],
      ["files", "List source files"], ["compressed", "Search compressed files"]
    ] : followups ? [
      ["listing-default", "Visible paths"], ["listing-paths", "All paths (-H -I)"],
      ["listing-unrestricted", "All paths (-u)"], ["listing-empty", "Find empty files"],
      ["listing-jpg", "JPEG files"], ["listing-links", "Symbolic links"],
      ["listing-suffix", "Digit before .rs"], ["suffix", "Digit before .rs, earlier study"],
      ["apparent", "Disk total, automatic"],
      ["apparent", "Disk total, 2 threads", "Blood-2"], ["apparent", "Disk total, 1 thread", "Blood-1"],
      ["apparent", "Disk total, JSON", "Blood-JSON"]
    ] : walk ? directoryRows : all ? [
      ["literal", "Literal search"], ["matching", "Matching files"], ["lines", "Count lines"],
      ["alternatives", "Three literals"], ["files", "List files"], ["compressed", "Search .zst files"],
      ...directoryRows, ["apparent", "Disk usage"], ...workloadGroups.json.rows, ...workloadGroups.text.rows
    ] : featured;
    for (const [key, label, variant = name] of rows) {
      const task = study ? study.scores[key] :
        search ? metalData.bloodSearch.scores[key] :
        followups ? metalData.bloodFollowups[key] :
        name === "Blood" ? metalData.blood[key] : metalData.cli[key] || metalData.utilities[key];
      if (groupMemory && !study.detail[key][metric]) continue;
      if (!task[variant]) continue;
      options.hidden = false;
      const file = name === "Blood" ? bloodFile : key === "literal" ? "utility-results.csv" : "cli.csv";
      const unit = memory ? " KiB" : " ms";
      const digits = groupMemory ? 1 : memory ? 0 : 2;
      const interval = study ? study.detail[key][metric] : null;
      add(label, file, task["Metal"][metric], task[variant][metric], unit, digits, interval);
      const single = task[name + " -j1"];
      if (key === "literal" && single && task["Metal -j1"]) {
        add("Literal search, 1 worker", file, task["Metal -j1"][metric], single[metric], unit, digits);
        notes.push("The first search uses each tool’s defaults. The second limits both to one worker.");
      }
    }
    if (!options.hidden) {
      if (search) {
        const {scores, detail} = metalData.bloodSearch;
        const items = Object.keys(scores);
        const lower = items.filter(key => scores[key]["Metal"][metric] < scores[key].Blood[metric]).length;
        const clear = items.filter(key => detail[key][metric][1] < 1).length;
        notes.push("Metal had the lower median in " + lower + " of six search commands over 30 rounds. " +
          "The adjusted 95% intervals favored Metal in " + clear + " of six for this metric. " +
          "Both tools used the same 3,725 source files. The compressed case used 40 separate files. " +
          "Metal ran zstd in the timed pipeline. Blood handled decompression internally.");
      } else if (followups) {
        const queries = Object.keys(metalData.bloodListing);
        const lower = queries.filter(key => {
          const row = metalData.bloodFollowups[key];
          return row["Metal"][metric] < row.Blood[metric];
        }).length;
        const clear = queries.filter(key => metalData.bloodListing[key][metric][1] < 1).length;
        notes.push("Metal had the lower median in " + lower + " of the seven file queries over 30 rounds. " +
          "After adjusting for 42 comparisons, the 95% intervals favored Metal in " + clear +
          " of seven for this metric. Both all-path commands return the same paths. The earlier .rs study is separate.");
        notes.push("Disk usage used 60 rounds on 3,725 regular files. The same Metal result appears beside four Blood settings. Only Blood’s JSON mode also ranks entries. All three studies ran on a shared Linux laptop.");
      } else if (study) {
        const {scores, detail} = study;
        const keys = walk ? rows.map(([key]) => key) :
          Object.keys(scores).filter(key => !groupMemory || detail[key][metric]);
        const lower = keys.filter(k => scores[k]["Metal"][metric] < scores[k].Blood[metric]).length;
        const clear = keys.filter(k => detail[k][metric][1] < 1).length;
        const uncertain = keys.filter(k => detail[k][metric][0] <= 1 && detail[k][metric][1] >= 1);
        notes.push("Metal had the lower median in " + lower + " of " + keys.length +
          " commands. The adjusted 95% intervals favored Metal in " + clear + " for this metric.");
        if (rows.some(([key]) => uncertain.includes(key))) notes.push("† The paired result is inconclusive.");
        if (walk) notes.push("lfind and bfd searched the same 395,600 entries over 60 rounds. " +
          "Both all-path commands return the same names. The CSV includes all 72 comparisons used for the adjustment.");
        else if (previous || lookup || utilities) notes.push("Build " +
          (previous ? "f68054e" : lookup ? "92c0e3c" : metalData.bloodRevision) + ". " +
          "Five Metal utilities ran 24 commands over 60 rounds on two logical CPUs. " +
          "Both sides decoded Zstandard internally and printed the same disk summary. " +
          "Two commands list the same paths. The shared Linux laptop recorded CPU pressure and throttling.");
        else if (focus) notes.push("These three searches had uncertain elapsed times in the earlier 24-command study. " +
          "This separate replay used 60 rounds and a newer compiler. The CSV includes the previous walker built with that compiler.");
        else if (codec) notes.push("Both lgrep builds and bgrep decode Zstandard directly. The new lgrep uses checked assembly for bit streams, matches and checksum updates. " +
          "One CPU, 30 rounds on a shared Linux laptop. Every line matched Python in order. The CSV also includes ripgrep and the earlier decoder.");
        else if (zstandard) notes.push("This earlier run tested the first Zstandard decoder against bgrep. Python checked every matching line in order. " +
          "One CPU, 30 rounds on a shared Linux laptop. The CSV includes ripgrep and the earlier zstd pipeline.");
        else if (choices) notes.push("Each expression contains alternatives. All four programs matched Python on 3,725 files. " +
          "One CPU, 30 rounds on a shared Linux laptop. The CSV includes each pattern, the previous lgrep " +
          "built with the same compiler and results for ripgrep.");
        else if (recursive) notes.push("Every tool started with one directory. The source tree holds 3,725 files. " +
          "The project adds nine files, ignore rules, links and a pipe. Python checked the complete ordered output. " +
          "One CPU, 30 rounds on a shared Linux laptop. The CSV includes arguments, output counts and ripgrep results.");
        else if (glyphs || annotations) notes.push((annotations ? "First run on 16 reserved searches. " : "Retest after tuning on these 16 searches. ") +
          "Each tool searched 46,752 CLDR 46 annotation rows in 12 languages and returned the same lines in order. " +
          "One CPU, 30 paired rounds. Intervals cover 144 comparisons per run. The laptop recorded CPU pressure.");
        else if (packed) notes.push("34 known Unicode searches, including 12 catalog and 22 project queries. " +
          "One CPU, 30 paired rounds and 61,200 supplemental draws. Intervals cover all 306 comparisons with Blood, ripgrep and the prior Metal build. " +
          "Both Metal versions used the same compiler. The laptop recorded CPU and I/O pressure.");
        else if (lexicon || catalog) notes.push((catalog ? "First run on 12 reserved searches. " : "Retest after tuning on these 12 searches. ") +
          "All four tools read the same pattern files and returned the same lines in order. " +
          "Unicode 16 character data and CLDR 46 names in 18 locales. One CPU, 30 measured rounds.");
        else if (survey) notes.push("22 earlier searches with 16 to 256 Unicode patterns, repeated with the new catalog scanner. " +
          "The CSV includes ripgrep and the previous Metal source built with the same compiler. One CPU, 30 rounds.");
        else if (indexed) notes.push("22 searches with 16 to 256 Unicode patterns. The first run exposed slow searches for action words and stock codes. " +
          "This run repeats all 22 after tuning. All four tools returned the same lines in order. " +
          "One CPU, 30 rounds on a shared Linux laptop. The CSV includes ripgrep and the previous Metal build.");
        else if (wide) notes.push("Each search uses 16 to 256 Unicode patterns. The last five searches were reserved before timing. " +
          "All tools returned the same lines in order. One CPU, 30 rounds on a shared Linux laptop. " +
          "The CSV includes every pattern, ripgrep and the previous Metal build.");
        else if (multiple) notes.push("18 searches use two to sixteen patterns. Four controls use one. Each matching line appears once. " +
          "Six sets first appeared in run 2. All were known by this third run. One CPU, 30 rounds on a shared Linux laptop. " +
          "The CSV includes the patterns, ripgrep and the previous Metal build.");
        else if (triples) notes.push("Metal checks three adjacent bytes before comparing the full pattern. " +
          "Six searches were reserved before timing. The other 22 were measured earlier. One CPU, 30 rounds on a shared Linux laptop. " +
          "Intervals use a supplemental 50,400 draws. The standard 10,000 cannot resolve 252 comparisons. The CSV also includes ripgrep and the previous lgrep.");
        else if (streams) notes.push("Six searches over 245,208 lines of Metal project files were reserved before timing. " +
          "The other 16 guided tuning on logs, repeated text and 3,725 Rust files. All four tools returned identical lines in order. " +
          "One CPU, 30 rounds on a shared Linux laptop. The CSV includes ripgrep and the previous lgrep.");
        else if (phrases) notes.push("Case-insensitive searches cover 90,000 log lines, 12,288 lines with repeated text and a stream from 3,725 Rust files. " +
          "Python checked every matching line in order. One CPU, 30 rounds on a shared Linux laptop. " +
          "All 16 patterns informed tuning. The CSV includes the previous search and ripgrep.");
        else if (folding) notes.push("Unicode simple folding matches ẞ with ß and keeps SS distinct. " +
          "Python checked the exact output from 115,000 generated log lines. One CPU, 30 rounds on a shared Linux laptop. " +
          "The CSV includes the ripgrep results. These patterns also guided tuning.");
        else if (guards) notes.push("Each pattern checks the text around a repeated name, word or number. " +
          "All three tools matched Python line for line on 3,725 files. One CPU, 30 rounds on a shared Linux laptop. " +
          "The CSV includes each pattern, line count and ripgrep result.");
        else if (lookaround) notes.push("Lookahead and lookbehind test the text beside a match. " +
          "These local patterns ran on 3,725 files in 30 rounds on one CPU. All outputs matched Python. " +
          "The CSV includes each pattern, matching line count and ripgrep results.");
        else if (backrefs) notes.push("The first two patterns come from Blood’s bgrep benchmarks. " +
          "Each searches for text that repeats across a separator. All three tools matched Python on 3,725 files. " +
          "The CSV includes ripgrep with PCRE2. One CPU, 30 rounds on a shared laptop. lgrep supports one capture.");
        else if (byteRuns) notes.push("These patterns require consecutive bytes from a set, such as five digits. " +
          "All four tools matched Python on 3,725 files over 30 rounds on a shared laptop. " +
          "The CSV includes ripgrep and the previous lgrep built with the same compiler.");
        else if (regex) notes.push("lgrep and bgrep searched the same 3,725 source files in order on one CPU. " +
          "Every output matched Python and ripgrep. The CSV includes both baselines across 30 rounds on a shared laptop.");
        else if (settled) notes.push(groupMemory ?
          "The four reports on 77,601 directories ran long enough to sample all processes. Each pair ran 30 times in a separate memory test." :
          "Both tools ranked files, directories and the two together over 60 rounds. Workers finished totals locally where no shared file could change them. " +
          "Size means apparent bytes. On disk means allocated bytes. Defaults ran on two CPUs. " +
          "The linked tree has 77,601 directories. The CSV also compares the previous Metal build.");
        else if (ranked) notes.push("Both tools ranked files, directories and the two together over 30 paired rounds. " +
          "Size means apparent bytes. On disk means allocated bytes. The default worker settings shared two CPUs. " +
          (groupMemory ? "Only the four reports on 77,601 directories ran long enough for whole-group sampling. " :
            "The linked tree has 77,601 directories. ") +
          "An independent walk checked the rows and allowed different paths tied at the cutoff.");
        else if (branches) notes.push("Both tools used two CPUs over 30 paired rounds. An independent walk checked every path and size. " +
          (groupMemory ? "Only the four reports on 77,601 directories ran long enough to sample the whole group reliably. " :
            "The largest tree has 77,601 directories and 298,000 hard-link visits. ") +
          "Rows labeled count every name charge each link separately. Other rows count each file once.");
        else if (subtrees) notes.push("An independent walk checked every directory path and size on three trees. " +
          "The largest has 77,601 directories and 298,000 hard-link visits. One CPU, 30 paired rounds. " +
          "Rows labeled count every name charge each hard link separately. Other rows count each file once.");
        else if (scale) notes.push("Both tools matched GNU du over 30 rounds on a warm local tree with 298,000 hard-link visits. " +
          "The tree contains 3,725 distinct linked files. Blood used a different tree for its published benchmark. " +
          (groupMemory ? "Memory was sampled in separate runs." : "Choose a measure labeled “All workers” to include every process."));
        else if (space) notes.push("ldu and bdu matched GNU du on two local trees over 30 rounds. " +
          "The source tree has 3,725 files. The mixed tree includes 2,112 extra hard links and a 32 GiB sparse file. " +
          "Both trees stay on one device. The -x flag checks that boundary. " +
          "The shared laptop recorded CPU pressure. Peak RSS covers the largest process only.");
        else if (awk) notes.push("These are local versions of Blood’s 18 workload categories. " +
          "Sixteen use lfields on generated data around 57 MiB. Two use standalone Metal programs. " +
          "Every output matched GNU awk. One logical CPU, 30 rounds on a shared laptop under load. " +
          "Seven operations overlap the earlier field study. Blood’s original inputs remain unavailable.");
        else if (updates) notes.push("Every edit produced one record per input. Python checked all 864 outputs on generated data, including 150,000 access log entries. " +
          "Metal accepts a field path and one operation. Blood and jq accept general expressions. " +
          "The tools ran on one CPU for 30 rounds on a shared laptop under load. The CSV includes jq and the exact expressions.");
        else if (compound) notes.push("Two or three fields decide the order. Ties keep the original row order. " +
          "The inputs contain 150,000 requests, 65,536 readings and 8,193 mixed records. " +
          "Python checked the complete output of all three tools in 30 measured rounds on one CPU. The CSV includes jq and both expressions.");
        else if (groups) notes.push("Three generated inputs contain 150,000 access logs, 65,536 sensor readings and 8,193 mixed records. " +
          "The programs preserve input order for equal keys. Python checked every output byte. " +
          "One CPU, 30 rounds on a shared Linux laptop. The CSV includes jq and the exact queries.");
        else if (objects) notes.push("The first five rows use Blood’s bjq commands on generated inputs of the published sizes. " +
          "Both name queries return the same scalars. The last two rows test recursive sorting and repeated keys. " +
          "One logical CPU, 30 rounds, full output checks. The shared laptop recorded CPU and I/O pressure and throttling. The CSV includes the previous compiler.");
        else if (queries) notes.push("ljson and bjq read generated access logs and sensor readings on one logical CPU. " +
          "All 30 rounds checked every output byte. The shared laptop recorded CPU pressure and throttling. " +
          "These queries cover a subset of jq.");
        else if (thresholds) notes.push("The first 20 commands repeat the column comparison. Eight more test single, repeated and widely separated fields. " +
          "All 30 rounds checked the complete output. The CSV includes the previous utility. Local, unscored results on one CPU of a shared Linux laptop.");
        else if (columns) notes.push("lfields and bawk read five generated tab-separated files. Each of 30 rounds checked the full output. " +
          "The CSV includes the previous utility and a build with only the column scan changed. Local, unscored results on one logical CPU of a shared Linux laptop.");
        else if (words) notes.push("lfields and bawk split on runs of spaces and tabs in four generated files. " +
          "Python and GNU awk checked the outputs. Host counts can appear in any order. " +
          "30 rounds on one logical CPU. The shared laptop recorded CPU and I/O pressure and throttling.");
        else if (fields) notes.push("lfields and bawk read the same generated tab-separated records on one logical CPU. " +
          "Each of 30 rounds checked the complete output. These ten operations cover part of AWK. Blood’s own benchmark uses different inputs.");
        else notes.push("One build, 30 rounds on a shared Linux laptop. Two commands list the same paths. " +
          "Metal uses fixed text and JSON formats and an external zstd decoder. Blood reports extra disk details.");
      } else if (original) {
        const cases = Object.values(metalData.blood);
        const lower = cases.filter(row => row["Metal"][metric] < row.Blood[metric]).length;
        notes.push("In the original study Metal had the lower median in " + lower + " of " + cases.length + " comparisons, including two ways to list all paths. The text and JSON programs use fixed formats. Local runs used 30 rounds for records and 9 for file tools. Close results can change with load.");
      } else notes.push("One task per shared command-line group. See Everyday tasks for tool differences.");
      if (metric === "cpu") notes.push("CPU time adds user and system time across workers.");
      if (groupMemory) {
        notes.push(metric === "pss" ? "Proportional set size (PSS) divides each shared page among the processes using it." :
          "Summed RSS counts a shared page once per process that maps it.");
        notes.push("The table shows median sampled peaks. Brief peaks can fall between samples.");
      } else if (memory) {
        notes.push("Memory shows median peak RSS.");
        if (name === "Blood") notes.push("Peak RSS does not sum memory across workers.");
        else if (metalData.utilities.literal[name]) notes.push("Literal search uses sampled process totals and may miss brief peaks.");
      }
    }
    const note = document.getElementById("pair-note");
    note.textContent = notes.join(" ");
    if (name === "Blood" || name === "Blood (bawk)") {
      const link = document.createElement("a");
      const tools = name === "Blood";
      link.href = "?compare=" + encodeURIComponent(tools ? "Blood (bawk)" : "Blood") + "#compare";
      link.textContent = tools ? "Compare Blood’s bawk on the matched programs" : "Compare Blood utilities";
      note.append(" ", link);
    }
  }
  function update() {
    compare();
    if (location.protocol === "https:" || location.protocol === "http:") {
      const url = new URL(location.href);
      url.searchParams.set("compare", peer.value === "Zero" ? "ZeroLang" : peer.value);
      if ($("pair-task-options").hidden || program.value === "clamp") url.searchParams.delete("program");
      else url.searchParams.set("program", program.value);
      if (options.hidden || measure.value === "wall") url.searchParams.delete("measure");
      else url.searchParams.set("measure", measure.value);
      if (peer.value === "Blood" && bloodRows.value !== "summary") url.searchParams.set("rows", bloodRows.value);
      else url.searchParams.delete("rows");
      url.hash = "compare";
      history.replaceState(history.state, "", url);
    }
  }
  const chart = $("encoding");
  const pair = $("pair-encoding");
  pair.value = chart.value;
  for (const control of [pair, chart]) {
    control.addEventListener("change", () => {
      const other = control === chart ? pair : chart;
      if (control.value === other.value) return;
      other.value = control.value;
      other.dispatchEvent(new Event("change"));
      showMetric();
      compare();
      if (location.protocol === "https:" || location.protocol === "http:") {
        const url = new URL(location.href);
        if (control.value === "o200k_base") url.searchParams.delete("encoding");
        else url.searchParams.set("encoding", control.value);
        history.replaceState(history.state, "", url);
      }
    });
  }
  peer.addEventListener("change", update);
  measure.addEventListener("change", update);
  bloodRows.addEventListener("change", update);
  program.addEventListener("change", update);
  compare();
  document.getElementById("compare").hidden = false;
})();
