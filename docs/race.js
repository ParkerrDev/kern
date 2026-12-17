// Measured rows shared by the browser and the optional offline exporter.
const distanceRace = (() => {
  const styles = {
    kernFixed: [null, "#148572"], kernPrior: [null, "#769684"],
    cWordFixed: [6, "#616ab1"], cWordPrior: [6, "#64a3d1"],
    rustWordFixed: [7, "#c99260"], rustWordPrior: [7, "#8b5e56"],
    direct: [null, "#148572"], oldBuffer: [null, "#7b72ba"], oldDirect: [null, "#829291"],
    cWord: [6, "#2685c8"], rustWord: [7, "#935832"], rowKern: [null, "#829291"],
    frame: [null, "#829291"], asm: [1, "#7a34f1"], mk: [2, "#00b398"],
    scalar: [3, "#5a5fe6"], zig: [5, "#dcb67c"],
    cpp: ["cplusplus.svg", "#498dff"], c: [6, "#64a3d1"], rust: [7, "#d3a07b"], objc: [8, "#bf875e"],
    kova: ["kova.png", "#de5946"], pomar: ["pomarlang.svg", "#e89b3c"],
    swift: [9, "#c99260"], go: [10, "#5bd1e9"], deno: [11, "#c3c8c9"],
    node: [12, "#21bb4c"], bunexe: [13, "#f7d7c2"], bun: [14, "#e1aab6"],
    jit: [15, "#a2a9da"], php: [16, "#8183b6"], python: [17, "#ffe876"],
    ruby: [18, "#ab6a4b"], clever: [19, "#d69c69"], kern: [null, "#a4eb44"]
  };

  const metrics = {
    ms: "Elapsed time", cpu: "CPU time", rss: "Peak memory", build: "Build time",
    buildCpu: "Build CPU time", buildRss: "Peak build memory",
    bytes: "Executable size", tokens: "Source tokens"
  };

  function format(value, metric) {
    if (metric === "tokens") return value.toLocaleString("en-US");
    if (["bytes", "rss", "buildRss"].includes(metric)) {
      const size = metric === "bytes" ? value : value * 1024;
      return size < 1048576 ? (size / 1024).toFixed(1) + " KiB" : (size / 1048576).toFixed(2) + " MiB";
    }
    if (value >= 1000) return (value / 1000).toFixed(2) + " s";
    if (value < 1) return Math.round(value * 1000) + "µs";
    return value.toFixed(value < 100 ? 2 : 1) + " ms";
  }

  function rows(data, source, metric) {
    const values = Object.fromEntries(Object.entries(data.cases).map(
      ([key, entry]) => [key, entry[source][metric] ?? entry[metric]]));
    return Object.entries(values).filter(([, v]) => v > 0).sort((a, b) => a[1] - b[1])
      .map(([key, value]) => {
        const label = format(value, metric);
        const [icon, color] = styles[key];
        return { key, name: data.cases[key].name, icon, color, value, label };
      });
  }

  function position(seconds, duration) {
    const traversals = Math.max(0, seconds - 0.5) * 500 / duration;
    return 1 - Math.abs(1 - traversals % 2);
  }

  const files = {
    myers: "levenshtein-myers", rows: "levenshtein-rows",
    field: "levenshtein-field", oriented: "levenshtein-oriented",
    scan: "levenshtein-scan",
    stream: "levenshtein-stream",
    vector: "levenshtein-vector",
    optimized: "levenshtein-optimized", rotation: "levenshtein-rotation", calls: "levenshtein-calls", registers: "levenshtein-registers", focus: "levenshtein-focus",
    words: "levenshtein-words", paired: "levenshtein-loops", original: "levenshtein"
  };
  return { rows, position, metrics, format, files };
})();
if (typeof module !== "undefined") module.exports = distanceRace;
