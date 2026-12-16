"use strict";

// Each contest compares the same input, quantity and units within one study.
// Keep different builds separate until calculating a language's share of wins.
const standings = (() => {
  const objectives = {
    time: "Run time", cpu: "CPU time", memory: "Memory", build: "Build time",
    buildCpu: "Build CPU time", buildRss: "Build memory", bytes: "Executable size",
    tokens: "Token cost", proof: "Proof time"
  };
  const mean = values => values.reduce((a, b) => a + b, 0) / values.length;
  const entries = Object.entries;
  function collect(data, race) {
    const contests = [];
    function add(family, task, objective, unit, rows) {
      const field = rows.filter(([, n]) => Number.isFinite(n) && n > 0);
      if (new Set(field.map(([name]) => languages.language(name))).size > 1)
        contests.push({family, task, objective, unit, field});
    }
    function measures(family, task, rows, columns) {
      for (const [key, objective, unit] of columns) {
        add(family, task + "/" + key, objective, unit, rows.map(([name, row]) => [name, row[key]]));
      }
    }

    measures("Programs", "Source", entries(data.metrics), [
      ["clamp", "tokens", "tokens"], ["median", "tokens", "tokens"], ["between", "tokens", "tokens"]
    ]);
    const performance = [
      ["process", "time", "us"], ["rss", "memory", "KiB"], ["build", "build", "ms"], ["bytes", "bytes", "B"]
    ];
    measures("Programs", "Original clamp", entries(data.metrics), performance);
    for (const [task, runs] of entries(data.matched))
      measures("Programs", task, entries(runs), performance);
    for (const task of ["induction", "sequences", "sets"]) {
      const proofs = data[task].results.map(([name, wall, tokens, cpu, rss]) => [name, {wall, tokens, cpu, rss}]);
      measures("Proofs", task, proofs, [
        ["wall", "proof", "ms"], ["cpu", "cpu", "ms"], ["rss", "memory", "KiB"], ["tokens", "tokens", "tokens"]
      ]);
    }
    const run = [["wall", "time", "ms"], ["cpu", "cpu", "ms"], ["rss", "memory", "KiB"]];
    for (const [task, tools] of entries(data.cli)) measures("CLI", task, entries(tools), run);
    for (const [task, tools] of entries(data.utilities)) {
      for (const single of [true, false]) {
        const rows = entries(tools).filter(([name]) => name.endsWith(" -j1") === single);
        measures("CLI", task + (single ? "/j1" : ""), rows, [...run, ["pss", "memory", "KiB"]]);
        // Several inputs exercise the same executable. Count each set of binaries once.
        if (!single && ["literal", "files", "paths"].includes(task))
          measures("CLI", task, rows, [["bytes", "bytes", "B"]]);
      }
    }

    for (const [study, dataSet] of [["original", race], ...entries(race).filter(([, v]) => v.cases)]) {
      const cases = entries(dataSet.cases).filter(([key]) => !/^(old|frame|rowKern)|Prior$/.test(key));
      for (const size of ["large", "small"]) {
        const rows = cases.map(([, row]) => [row.name, row[size]]);
        measures("Word pairs", study + "/" + size, rows,
          [["ms", "time", "ms"], ["cpu", "cpu", "ms"], ["rss", "memory", "KiB"]]);
      }
      measures("Word pairs", study, cases.map(([, row]) => [row.name, row]), [
        ["build", "build", "ms"], ["buildCpu", "buildCpu", "ms"], ["buildRss", "buildRss", "KiB"],
        ["tokens", "tokens", "tokens"], ["bytes", "bytes", "B"]
      ]);
    }

    for (const study of ["cpu", "decimal", "queries", "sorting"]) {
      for (const [key, rows] of entries(data[study])) {
        const [, peer] = key.split("/");
        if (peer === "Previous") continue;
        for (const [task, baseline, kern] of rows)
          add("Operations", study + "/" + key + "/" + task, "time", "us", [[peer, baseline], ["Metal Lang", kern]]);
      }
    }
    for (const profile of ["cpuPrograms", "patternPrograms"]) {
      const rows = data[profile].filter(([name]) => name !== "Previous Metal Lang");
      add("Operations", profile, "bytes", "B", rows.map(([name, , bytes]) => [name, bytes]));
      if (profile === "cpuPrograms")
        add("Operations", profile, "tokens", "tokens", rows.map(([name, tokens]) => [name, tokens]));
    }
    const current = rows => rows.filter(([name]) => !["Prior Metal Lang", "Previous"].includes(name));
    for (const task of Object.keys(data.launchSizes)) {
      add("Scale", task, "build", "ms", current(data.scale[task]));
      add("Scale", task, "time", "ms", current(data.process.ms[task]));
      add("Scale", task, "memory", "KiB", current(data.process.kib[task]));
      add("Scale", task, "bytes", "B", current(entries(data.launchSizes[task])));
    }
    for (const [state, {rows, rust}] of entries(data.orders)) {
      const [, z3, order] = rows.find(([name]) => name === "Full clamp");
      add("Programs", "Full clamp/" + state, "build", "ms", [["Metal Lang Z3", z3], ["Metal Lang order", order], ["Rust", rust]]);
    }
    return contests;
  }

  function points(field) {
    const groups = new Map();
    for (const [program, value] of field) {
      const name = languages.language(program);
      if (!groups.has(name)) groups.set(name, []);
      groups.get(name).push(value);
    }
    const scores = new Map();
    for (const [name, values] of groups) {
      const peers = [];
      for (const [other, targets] of groups) {
        if (other === name) continue;
        peers.push(mean(values.map(a => mean(targets.map(b => a === b ? 0.5 : Number(a < b))))));
      }
      if (peers.length) scores.set(name, mean(peers));
    }
    return scores;
  }

  function rank(contests, choice = "all") {
    const board = new Map();
    for (const {family, objective, field} of contests) {
      if (choice !== "all" && choice !== objective) continue;
      for (const [name, score] of points(field)) {
        if (!board.has(name)) board.set(name, {name, count: 0, groups: {}});
        const row = board.get(name);
        const groups = row.groups[objective] ??= {};
        (groups[family] ??= []).push(score);
        row.count++;
      }
    }
    const result = Array.from(board.values(), ({name, count, groups}) => {
      const scores = Object.values(groups).map(group => mean(Object.values(group).map(mean)));
      return {name, count, coverage: scores.length, score: mean(scores) * 100};
    });
    result.sort((a, b) => b.score - a.score || a.name.localeCompare(b.name));
    for (const [i, row] of result.entries())
      row.rank = i && result[i - 1].score === row.score ? result[i - 1].rank : i + 1;
    return result;
  }

  // Both axes are costs. Equal points cannot dominate each other.
  function pareto(rows) {
    const field = rows.filter(({x, y}) => Number.isFinite(x) && x > 0 && Number.isFinite(y) && y > 0);
    const dominates = (a, b) => a.x <= b.x && a.y <= b.y && (a.x < b.x || a.y < b.y);
    return field.map(row => ({
      ...row, better: field.filter(other => dominates(other, row)).map(other => other.name),
      beaten: field.filter(other => dominates(row, other)).length
    }));
  }
  return {objectives, collect, points, rank, pareto};
})();
