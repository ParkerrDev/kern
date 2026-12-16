"use strict";

(() => {
  const get = id => document.getElementById(id);
  const section = get("sprint");
  const task = get("sprint-task");
  const replay = get("sprint-replay");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const baseline = metalData.blood;
  const studies = metalData.bloodFollowups;
  function listing(key, label, what) {
    return trial(studies["listing-" + key], metalData.bloodListing["listing-" + key], "lfind", label, what);
  }
  function search(key, what) {
    const {scores, detail} = metalData.bloodSearch;
    const tool = key === "files" ? "lfind" : key === "compressed" ? "zstd + lgrep" : "lgrep";
    return trial(scores[key], detail[key], tool, "bgrep", what);
  }
  function trial(rows, {count, rounds, sooner, wall, bytes, rows: records}, tool, label, what, key) {
    return {
      rows, rounds, labels: [tool, label, "Earlier build"],
      summary: () => {
        const lead = wall[1] < 1 ? "The adjusted interval favors Metal Lang." :
          wall[0] > 1 ? "The adjusted interval favors Blood." : "The adjusted interval leaves the lead uncertain.";
        const result = key === "apparent" ? "Both tools counted " + bytes.toLocaleString("en-US") +
          (tool === "ldu" ? " bytes and printed the same path." : " bytes. Blood also ranked entries.") :
          key === "sum" ? "Both tools returned the same sum for a million rows." :
          key === "entries" ? "Both tools built the same object from 5,000 entries." :
          key === "ranked" ? "Both tools matched the independent walk. The combined list contains " + count + " ranked entries." :
          key === "subtrees" ? "Both tools matched the independent walk on " + count.toLocaleString("en-US") + " directory rows." :
          tool === "ldu" ? "Both tools matched GNU du on " + records.toLocaleString("en-US") + " entries including the root." :
          rows.jq && what === "array" ? "Equal keys retain their original input order." :
          count === 1 && tool === "ljson" ? "Both tools returned the same " + what + " for " +
            records.toLocaleString("en-US") + " records." :
          what === "sum" ? "Both tools returned the same sum for " + records.toLocaleString("en-US") + " rows." :
          (rows.ripgrep || rows.jq ? "All tools returned " : "Both tools returned ") + count.toLocaleString("en-US") + " " + what + ".";
        return result + " Metal Lang finished before Blood in " + sooner + " of " + rounds + " rounds. " + lead;
      },
    };
  }
  const changes = {
    apparent: {
      rows: studies.apparent, rounds: 60,
      labels: ["2 workers", "2 threads", "1 worker"],
      blood: "Blood-2",
      summary: (drop, cpu) => "A second worker cut the time to add up 3,725 file sizes by " +
        drop + "%. CPU time rose " + cpu + "%. Blood also printed the path.",
    },
    literal: search("literal", "matching lines"),
    matching: search("matching", "file names"),
    lines: search("lines", "per-file counts"),
    alternatives: search("alternatives", "matching lines across three patterns"),
    files: search("files", "file names"),
    compressed: search("compressed", "lines from 40 compressed files"),
    original: {
      rows: baseline.matching, rounds: 9,
      labels: ["lgrep", "bgrep"],
      summary: () => "Both tools search for the same text and print the names of the files that contain it.",
    },
    paths: listing("paths", "bfd -H -I", "paths"),
    unrestricted: listing("unrestricted", "bfd -u", "paths"),
    default: listing("default", "bfd", "visible paths"),
    empty: listing("empty", "bfd", "empty files"),
    jpg: listing("jpg", "bfd", "JPEG files"),
    links: listing("links", "bfd", "symbolic links"),
    suffix: listing("suffix", "bfd", "numbered Rust files"),
  };

  const titles = {
    literal: "matching lines", matching: "file names", lines: "per-file counts",
    alternatives: "matches across three patterns", files: "source files", compressed: "matches in compressed files",
    paths: "paths", unrestricted: "paths", default: "visible paths", empty: "empty files", jpg: "JPEG files",
    links: "symbolic links", suffix: "numbered Rust files", first: "first fields", count: "key counts",
    regex: "5xx responses", status404: "404 responses", name: "names", sorted: "names",
    project: "filtered records", compact: "compact records"
  };
  function registerStudy(group, {scores, detail}) {
    for (const [key, rows] of Object.entries(scores)) {
      const {tool, peer} = detail[key];
      changes[group + "-" + key] = trial(rows, detail[key], tool, peer, titles[key], key);
    }
    const wins = Object.values(scores).filter(row => row["Metal Lang"].wall < row.Blood.wall).length;
    const clear = Object.values(detail).filter(row => row.wall[1] < 1).length;
    return "Metal Lang had lower median elapsed time on " + wins + " of 24 commands. " +
      "Adjusted 95% intervals supported a lead on " + clear + ".";
  }
  const latestTally = registerStudy("utilities", metalData.bloodUtilities);
  const earlierTally = registerStudy("joint", metalData.bloodJoint);
  const followup = metalData.bloodTail;
  for (const [key, rows] of Object.entries(followup.scores)) {
    changes["focus-" + key] = trial(rows, followup.detail[key], "lfind", "bfd", titles[key]);
  }
  const updates = metalData.bloodUpdates;
  for (const [key, rows] of Object.entries(updates.scores)) {
    changes["updates-" + key] = trial(rows, updates.detail[key], "ljson", "bjq", "updated records");
  }
  const groupedQueries = {};
  for (const [prefix, study] of [["groups", metalData.bloodGroups], ["compound", metalData.bloodCompound]]) {
    for (const [key, rows] of Object.entries(study.scores)) {
      const id = prefix + "-" + key;
      groupedQueries[id] = study.detail[key];
      changes[id] = trial(rows, study.detail[key], "ljson", "bjq", "array");
    }
  }
  const objects = metalData.bloodObjects;
  const objectTitles = {name: "name results", ordered: "name results", select: "matching objects",
    compact: "compact records", entries: "object", sorted: "sorted records", repeat: "object"};
  for (const [key, rows] of Object.entries(objects.scores)) {
    changes["objects-" + key] = trial(rows, objects.detail[key], "ljson", "bjq", objectTitles[key]);
  }
  const queries = metalData.bloodQueries;
  const queryTitles = {length: "count", errors: "error count", first: "first ID", last: "last ID",
    sum: "sum", name: "name results", select: "matching objects", samples: "count",
    freeze: "count at or above zero", begin: "first sequence number", end: "last sequence number", total: "sum"};
  for (const [key, rows] of Object.entries(queries.scores)) {
    changes["queries-" + key] = trial(rows, queries.detail[key], "ljson", "bjq", queryTitles[key]);
  }
  const words = metalData.bloodWords;
  const wordTitles = {first: "first words", project: "projected rows", bytes: "sum",
    status: "5xx responses", filter: "warnings", errors: "sum", count: "host counts",
    missing: "rows without a fourth word", ragged: "projected rows", late: "sum",
    reverse: "projected rows", pair: "pair of sums", sparse: "warnings", payload: "sum", tail: "projected rows"};
  for (const [key, rows] of Object.entries(words.scores)) {
    changes["words-" + key] = trial(rows, words.detail[key], "lfields", "bawk", wordTitles[key]);
  }
  const fields = metalData.bloodFields;
  const fieldTitles = {sum: "sum", first: "first fields", count: "key counts", mask: "5xx responses",
    literal: "404 responses", project: "rows with three selected fields", replace: "rewritten rows",
    errors: "warning records", times: "sum", large: "sum"};
  for (const [key, rows] of Object.entries(fields.scores)) {
    changes["fields-" + key] = trial(rows, fields.detail[key], "lfields", "bawk", fieldTitles[key]);
  }
  const awk = metalData.bloodAwk;
  const awkTitles = {...fieldTitles, printf: "formatted rows", freq: "word counts", csv: "sum",
    sum2: "pair of sums", filter: "matching records", select: "projected rows", groupby: "group means",
    complex: "weighted sum", stat: "summary lines", loop: "sum of ten million terms", mandel: "image rows"};
  for (const [key, rows] of Object.entries(awk.scores)) {
    const tool = key === "loop" ? "progression" : key === "mandel" ? "mandelbrot" : "lfields";
    changes["awk-" + key] = trial(rows, awk.detail[key], tool, "bawk", awkTitles[key]);
  }
  const searches = {
    glyphs: metalData.bloodGlyphs,
    annotations: metalData.bloodAnnotations,
    packed: metalData.bloodPacked,
    lexicon: metalData.bloodLexicon,
    catalog: metalData.bloodCatalog,
    survey: metalData.bloodSurvey,
    indexed: metalData.bloodIndexed,
    wide: metalData.bloodWide,
    multiple: metalData.bloodMultiple,
    triples: metalData.bloodTriples,
    streams: metalData.bloodStreams,
    phrases: metalData.bloodPhrases,
    folding: metalData.bloodFolding,
    guards: metalData.bloodGuards,
    codec: metalData.bloodCodec,
    zstandard: metalData.bloodZstandard,
    choices: metalData.bloodChoices,
    recursive: metalData.bloodRecursive,
    lookaround: metalData.bloodLookaround, backrefs: metalData.bloodBackrefs,
    runs: metalData.bloodRuns, regex: metalData.bloodRegex,
  };
  for (const [group, search] of Object.entries(searches)) {
    for (const [key, rows] of Object.entries(search.scores)) {
      changes[group + "-" + key] = trial(rows, search.detail[key], "lgrep", "bgrep", search.detail[key].unit || "matching lines");
      if (group === "zstandard") changes[group + "-" + key].labels[2] = "zstd + lgrep";
    }
  }
  for (const [group, reports] of [["subtrees", metalData.bloodSubtrees], ["branches", metalData.bloodBranches]]) {
    for (const [key, rows] of Object.entries(reports.scores)) {
      changes[group + "-" + key] = trial(rows, reports.detail[key], "ldu", "bdu", "directory rows", "subtrees");
    }
  }
  const rankings = {ranked: metalData.bloodRanked, settled: metalData.bloodSettled};
  for (const [group, ranking] of Object.entries(rankings)) {
    for (const [key, rows] of Object.entries(ranking.scores)) {
      const run = trial(rows, ranking.detail[key], "ldu", "bdu", "ranked entries", "ranked");
      run.ranking = ranking.detail[key];
      run.transfer = ranking.transfers?.[key];
      changes[group + "-" + key] = run;
    }
  }
  const scale = metalData.bloodScale;
  for (const [key, rows] of Object.entries(scale.scores)) {
    changes["scale-" + key] = trial(rows, scale.detail[key], "ldu", "bdu", "disk total");
  }
  const space = metalData.bloodSpace;
  for (const [key, rows] of Object.entries(space.scores)) {
    changes["space-" + key] = trial(rows, space.detail[key], "ldu", "bdu", "disk total");
  }

  let frame;
  let lanes;
  function lane(name, label, kind, ms) {
    const li = document.createElement("li");
    li.className = "sprint-" + kind;
    li.innerHTML = '<div><b></b><small></small></div>' +
      '<div class="sprint-track" aria-hidden="true"><i></i><span></span></div>' +
      '<strong><span></span> ms</strong>';
    li.querySelector("b").textContent = name;
    li.querySelector("small").textContent = label;
    const number = li.querySelector("strong span");
    const runner = li.querySelector(".sprint-track span");
    get("sprint-times").append(li);
    return {li, ms, runner, number};
  }

  function play(animate) {
    cancelAnimationFrame(frame);
    const slowest = Math.max(...lanes.map(row => row.ms));
    const start = performance.now();
    function tick(now) {
      const progress = !animate || motion.matches ? 1 : Math.min(1, Math.max(0, (now - start) / 2450));
      for (const {li, ms, runner, number} of lanes) {
        const elapsed = Math.min(progress * slowest, ms);
        li.style.setProperty("--elapsed", (100 * elapsed / slowest) + "%");
        number.textContent = elapsed.toFixed(2);
        if (li.className === "sprint-current" || li.className === "sprint-previous") {
          const pose = elapsed < ms ? Math.floor(progress * 120) % 24 : 0;
          runner.style.backgroundPosition = (pose % 6 * 20) + "% " + (Math.floor(pose / 6) * 100 / 3) + "%";
        }
      }
      if (progress < 1) frame = requestAnimationFrame(tick);
    }
    tick(start);
    replay.hidden = motion.matches;
  }

  function select(animate) {
    const {rows, labels, rounds, blood, summary} = changes[task.value];
    const {"Metal Lang": current, Previous: old} = rows;
    const whitespace = task.value.startsWith("words-");
    const field = task.value.startsWith("fields-");
    const query = task.value.startsWith("queries-");
    const updated = task.value.startsWith("updates-") && updates.detail[task.value.slice("updates-".length)];
    const grouped = groupedQueries[task.value];
    const object = task.value.startsWith("objects-");
    const category = task.value.startsWith("awk-");
    const {ranking, transfer} = changes[task.value];
    const parallelReport = task.value.startsWith("branches-");
    const directoryReport = parallelReport || task.value.startsWith("subtrees-");
    const disk = task.value.startsWith("space-");
    const large = task.value.startsWith("scale-");
    const expression = task.value.startsWith("regex-");
    const run = task.value.startsWith("runs-");
    const glyphs = task.value.startsWith("glyphs-") ? searches.glyphs.detail[task.value.slice("glyphs-".length)] : null;
    const annotations = task.value.startsWith("annotations-") ? searches.annotations.detail[task.value.slice("annotations-".length)] : null;
    const packed = task.value.startsWith("packed-") ? searches.packed.detail[task.value.slice("packed-".length)] : null;
    const catalog = task.value.startsWith("catalog-") ? searches.catalog.detail[task.value.slice("catalog-".length)] : null;
    const lexicon = task.value.startsWith("lexicon-") ? searches.lexicon.detail[task.value.slice("lexicon-".length)] : null;
    const survey = task.value.startsWith("survey-") ? searches.survey.detail[task.value.slice("survey-".length)] : null;
    const entry = glyphs || annotations || lexicon || catalog;
    const indexed = task.value.startsWith("indexed-") ? searches.indexed.detail[task.value.slice("indexed-".length)] : null;
    const wide = task.value.startsWith("wide-") ? searches.wide.detail[task.value.slice("wide-".length)] : null;
    const multiple = task.value.startsWith("multiple-") ? searches.multiple.detail[task.value.slice("multiple-".length)] : null;
    const triples = task.value.startsWith("triples-");
    const streams = task.value.startsWith("streams-");
    const phrases = task.value.startsWith("phrases-");
    const folding = task.value.startsWith("folding-");
    const guards = task.value.startsWith("guards-");
    const repeated = task.value.startsWith("backrefs-");
    const lookaround = task.value.startsWith("lookaround-");
    const recursive = task.value.startsWith("recursive-");
    const choices = task.value.startsWith("choices-");
    const zstandard = task.value.startsWith("zstandard-");
    const codec = task.value.startsWith("codec-");
    const utilities = task.value.startsWith("utilities-");
    get("sprint-tally").textContent = utilities ? latestTally : updated ?
      "JSON update " + updated.query + ". All three tools matched Python on " +
      updated.rows.toLocaleString("en-US") + " output records." :
      grouped ?
      (grouped.jq ? "JSON query in bjq " + grouped.query + ". In jq " + grouped.jq : "JSON query " + grouped.query) +
      " on " + grouped.rows.toLocaleString("en-US") +
      " records. All three tools matched Python on all " + grouped.elements.toLocaleString("en-US") + " output elements." :
      codec ?
      "Zstandard search for fn followed by a space. Both lgrep builds used the same compiler and compressed bytes. The newer one decodes four independent bit streams together." :
      zstandard ?
      "Zstandard search for fn followed by a space. The earlier lgrep used Bash and zstd. Both current tools decode frames directly." :
      choices ?
      "Regex alternatives in " + searches.choices.detail[task.value.slice("choices-".length)].pattern +
      ". Both lgrep builds, bgrep and ripgrep matched Python on 3,725 files." :
      recursive ?
      "Recursive search with " + searches.recursive.detail[task.value.slice("recursive-".length)].pattern +
      ". Each tool walked one directory tree. Python checked every path and line in order." :
      packed ?
      "Unicode fixed strings. " + packed.patterns.toLocaleString("en-US") + " patterns. One of 34 known searches. " +
        (packed.inverted ? "Return lines without a match." : "Return each matching line once.") :
      entry ?
      "Unicode pattern file. " + entry.patterns.toLocaleString("en-US") + " patterns. " +
        (annotations || catalog ? "First run on reserved inputs. " : "Retested after tuning. ") +
        (entry.inverted ? "Return lines without a match." : "Return each matching line once.") :
      survey ?
      "Unicode fixed strings. " + survey.patterns.length + " patterns. Project search retested with the catalog scanner." :
      indexed ?
      "Unicode fixed strings. " + indexed.patterns.length + " patterns. " +
        (indexed.reservedFirstRun ? "Reserved in the first run. " : "") + "Retested after tuning. Each matching line appears once." :
      wide ?
      "Unicode fixed strings. " + wide.patterns.length + " patterns. " +
        (wide.reserved ? "Reserved before timing. " : "Used during tuning. ") + "Each matching line appears once." :
      multiple ?
      "Unicode fixed strings. " + (multiple.patterns.length === 1 ? "Single-pattern control. " :
        multiple.patterns.length + " patterns. " + (multiple.added_in_second_run ? "Added in run 2. " : "Used during tuning. ")) +
        "Each matching line appears once." :
      triples ?
      "Three-byte check, " + Array.from(searches.triples.detail[task.value.slice("triples-".length)].pattern).length +
      " code points. " + (searches.triples.detail[task.value.slice("triples-".length)].reserved ?
        "Reserved before timing." : "Previously measured pattern.") :
      streams ?
      "Case-insensitive search, " + Array.from(searches.streams.detail[task.value.slice("streams-".length)].pattern).length +
      " code points. " + (searches.streams.detail[task.value.slice("streams-".length)].reserved ?
        "Reserved before timing on 245,208 lines of project files." : "This pattern guided tuning.") :
      phrases ?
      "Long Unicode search, " + Array.from(searches.phrases.detail[task.value.slice("phrases-".length)].pattern).length +
      " code points. All four tools returned the same lines in order. These searches guided tuning." :
      folding ?
      "Unicode search for " + searches.folding.detail[task.value.slice("folding-".length)].pattern +
      ". Python checked every matching line in order from 115,000 generated log lines." :
      guards ?
      "Repeated text with context checks " + searches.guards.detail[task.value.slice("guards-".length)].pattern +
      ". Python checked the order and content of every matching line in 3,725 files." :
      lookaround ?
      "Lookaround pattern " + searches.lookaround.detail[task.value.slice("lookaround-".length)].pattern +
      ". lgrep, bgrep and ripgrep matched Python on 3,725 files." :
      repeated ?
      "Repeated text matching " + searches.backrefs.detail[task.value.slice("backrefs-".length)].pattern +
      ". lgrep, bgrep and ripgrep matched Python on 3,725 files. lgrep supports one capture." :
      run ?
      "Eight searches without fixed text. Both versions of lgrep used the same compiler. The newer one skips lines missing a required run of bytes." :
      expression ?
      "Eight byte regex searches over 3,725 source files. Python and ripgrep agreed on every matching line and its position in the output." :
      transfer ?
      "Ranked JSON reports. Metal Lang workers sent " + transfer["Metal Lang"].toLocaleString("en-US") +
      " bytes to the parent. The earlier build sent " + transfer.Previous.toLocaleString("en-US") + " bytes for the same output." :
      ranking && old ?
      "Ranked JSON reports. With one worker, both Metal Lang builds run in the parent and send no worker records." :
      ranking ?
      "Ranked JSON reports. Each tool lists the largest files, directories and both together. Equal sizes can give different names at the cutoff." :
      directoryReport ?
      "Directory sizes. The depth limit controls which rows print. Both tools still visit the whole tree." :
      large ?
      "One local tree with 395,600 entries below the root. The tools counted each linked file once across 80 copies." :
      disk ?
      "Two local trees, one or two CPUs. The mixed tree contains hard links, symlinks and a 32 GiB sparse file." :
      category ?
      "Local versions of 18 bawk workloads. The field tool and two numerical programs matched GNU awk. Blood’s original inputs remain unavailable." :
      object ?
      "Five published bjq commands and two extra cases. Both Metal Lang builds use the same program. The new writer collects repeated fields once." :
      query ?
      "One ljson executable handled 12 queries on generated access logs and sensor readings. Every output matched the reference." :
      whitespace ?
      "Spaces and tabs separate words. Python and GNU awk checked all 15 commands on generated records." :
      field ?
      "One lfields executable handled ten operations on generated tab-separated data. The test covers a subset of AWK." : earlierTally;
    get("sprint-times").replaceChildren();
    lanes = [
      lane("Metal Lang", labels[0], "current", current.wall),
      lane("Blood", labels[1], "blood", rows[blood || "Blood"].wall),
    ];
    if (old) lanes.push(lane("Metal Lang", labels[2], "previous", old.wall));
    if (rows.ripgrep) lanes.push(lane("Rust", "ripgrep", "rust", rows.ripgrep.wall));
    if (rows.jq) lanes.push(lane("C", "jq", "c", rows.jq.wall));
    get("sprint-summary").textContent = old ?
      summary(Math.round(100 * (1 - current.wall / old.wall)), Math.round(100 * (current.cpu / old.cpu - 1))) :
      summary();
    get("sprint-note").textContent = (utilities ? "Two CPUs, build " + metalData.bloodRevision + ". " : disk || large ? (task.value.endsWith("2") ? "Two CPUs. " : "One CPU. ") :
      ranking ? (ranking.cpus === 2 ? "Two CPUs. " : "One CPU. ") :
      parallelReport ? "Two CPUs. " :
      directoryReport || whitespace || field || query || updated || grouped || object || category || expression || run || packed || entry || survey || indexed || wide || multiple || triples || streams || phrases || folding || guards || repeated || lookaround || recursive || choices || zstandard || codec ? "One CPU. " : task.value.startsWith("joint-") ? "Earlier 24-command study. " :
      task.value.startsWith("focus-") ? "Directory follow-up. " : "Earlier study. ") +
      "Median elapsed time over " + rounds +
      " rounds on one shared Linux laptop. Shorter is faster.";
    play(animate);
  }

  select(false);
  section.hidden = false;
  const observer = new IntersectionObserver(entries => {
    if (entries.some(entry => entry.isIntersecting && entry.intersectionRatio >= 0.5)) {
      observer.disconnect();
      play(true);
    }
  }, {threshold: 0.5});
  observer.observe(get("sprint-times"));
  replay.addEventListener("click", () => { observer.disconnect(); play(true); });
  task.addEventListener("change", () => { observer.disconnect(); select(true); });
  motion.addEventListener("change", () => play(false));
})();
