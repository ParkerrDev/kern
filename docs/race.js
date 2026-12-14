// Shared by the site's canvas and the 60 fps movie exporter.
const distanceRace = (() => {
  const styles = {
    kernFixed: [null, "#148572"], kernPrior: [null, "#769684"],
    cWordFixed: [6, "#616ab1"], cWordPrior: [6, "#64a3d1"],
    rustWordFixed: [7, "#e88520"], rustWordPrior: [7, "#8b5e56"],
    direct: [null, "#148572"], oldBuffer: [null, "#7b72ba"], oldDirect: [null, "#829291"],
    cWord: [6, "#2685c8"], rustWord: [7, "#a4441a"], rowKern: [null, "#829291"],
    frame: [null, "#829291"], avx: [0, "#f90083"], asm: [1, "#7a34f1"], mk: [2, "#00b398"],
    scalar: [3, "#5a5fe6"], blood: [4, "#e2173d"], zig: [5, "#ffaa00"],
    c: [6, "#64a3d1"], rust: [7, "#39130b"], objc: [8, "#f57c3b"],
    swift: [9, "#e88520"], go: [10, "#5bd1e9"], deno: [11, "#000000"],
    node: [12, "#21bb4c"], bunexe: [13, "#f7d7c2"], bun: [14, "#e1aab6"],
    jit: [15, "#a2a9da"], php: [16, "#8183b6"], python: [17, "#ffe876"],
    ruby: [18, "#dc3013"], clever: [19, "#ff7c16"], kern: [null, "#a4eb44"]
  };

  // Transcriptions of the three supplied clips, in milliseconds.
  const mkClip = {
    mk: 58.4, scalar: 271.7, blood: 304.9, zig: 379.5, c: 391.5,
    rust: 399.3, objc: 485.3, swift: 494.7, go: 783.7, deno: 821.7, node: 873.1,
    bunexe: 1070, bun: 1070, jit: 4980, php: 12390, python: 24500, ruby: 35900
  };
  const clips = {
    mkClip,
    asmClip: { avx: 8.23, asm: 21.28, ...mkClip },
    cleverClip: {
      clever: 30.2, objc: 378.1, rust: 446.1, swift: 453.9, c: 461.8, zig: 732.4,
      bunexe: 746.6, go: 817.2, bun: 864.4, deno: 1070, node: 1900, jit: 7460,
      php: 21980, ruby: 37220, python: 46820
    }
  };

  const metrics = {
    ms: "Wall time", cpu: "CPU time", rss: "Peak memory", build: "Build time",
    buildCpu: "Build CPU time", buildRss: "Peak build memory",
    bytes: "Executable size", tokens: "Source tokens"
  };

  function format(value, metric) {
    if (metric === "tokens") return value.toLocaleString("en-US");
    if (["bytes", "rss", "buildRss"].includes(metric)) {
      const size = metric === "bytes" ? value : value * 1024;
      return size < 1048576 ? (size / 1024).toFixed(1) + " KiB" : (size / 1048576).toFixed(2) + " MiB";
    }
    if (value >= 1000) return (value / 1000).toFixed(2) + "s";
    if (value < 1) return Math.round(value * 1000) + "µs";
    return value.toFixed(value < 10 ? 2 : 1) + "ms";
  }

  function rows(data, source, metric) {
    const names = { avx: "ASM AVX-512", blood: "Blood" };
    const values = clips[source] || Object.fromEntries(Object.entries(data.cases).map(
      ([key, entry]) => [key, entry[source][metric] ?? entry[metric]]));
    return Object.entries(values).filter(([, v]) => v > 0).sort((a, b) => a[1] - b[1])
      .map(([key, value]) => {
        const estimate = source === "asmClip" && (key === "avx" || key === "asm");
        const label = (estimate ? "~" : "") + format(value, metric);
        const [icon, color] = styles[key];
        return { key, name: names[key] || data.cases[key].name, icon, color, value, label, estimate };
      });
  }

  function position(seconds, duration) {
    const traversals = Math.max(0, seconds - 0.5) * 500 / duration;
    return 1 - Math.abs(1 - traversals % 2);
  }

  function scene(ctx, makeCanvas, icons, mark, entries, metric, note, compact = false) {
    const width = compact ? 660 : 1080;
    const start = compact ? 294 : 434;
    const bg = makeCanvas(width, 1350);
    const base = bg.getContext("2d");
    const mono = '"Nimbus Mono PS", "Courier New", "Liberation Mono", monospace';
    base.fillStyle = "#fafafa";
    base.fillRect(0, 0, width, 1350);
    base.textAlign = "center";
    base.fillStyle = "#1b1b1c";
    base.font = (compact ? "bold 42px " : "bold 51px ") + mono;
    base.fillText("Levenshtein Distance", width / 2, 99);
    base.fillStyle = "#ececec";
    base.fillRect(compact ? 10 : 34, 156, width - (compact ? 20 : 68), 1105);
    base.fillStyle = "#545458";
    base.font = "24px " + mono;
    base.fillText(note, width / 2, 1314, width - 50);
    base.textAlign = "left";
    const offset = compact ? -24 : 0;
    const step = 1083 / entries.length;
    const radius = Math.min(40, step * 0.65);
    const dots = entries.map((row, index) => {
      const y = Math.round(167 + (index + 0.5) * step);
      const kern = row.key === "kern";
      const accent = kern || row.estimate;
      if (row.icon === null) base.drawImage(mark, 45 + offset, y - 24, 48, 48);
      else base.drawImage(icons, 0, row.icon * 57, 60, 57, 39 + offset, y - 28, 60, 57);
      base.fillStyle = kern ? "#1b321c" : row.estimate ? "#281636" : "#404042";
      base.fillRect(106 + offset, y - 24, start - 106 - offset, 48);
      if (accent) {
        base.fillStyle = row.color;
        base.fillRect(106 + offset, y - 24, 6, 48);
      }
      base.fillStyle = "#fff";
      base.font = (accent ? "bold " : "") + "24px " + mono;
      if (compact) {
        base.font = "bold 23px " + mono;
        base.fillText(row.name, 95, y - 3, 190);
        base.font = "22px " + mono;
        base.fillText(row.label, 95, y + 19, 190);
      } else {
        base.fillText(row.name + " (" + row.label + ")", 119, y + 8, 303);
      }
      const dot = makeCanvas(112, 112);
      const c = dot.getContext("2d");
      c.shadowColor = "#0003";
      c.shadowOffsetX = 3;
      c.shadowOffsetY = 6;
      c.shadowBlur = 10;
      c.fillStyle = row.color;
      c.beginPath();
      c.arc(56, 56, radius, 0, 2 * Math.PI);
      c.fill();
      if (kern) {
        c.shadowColor = "transparent";
        c.strokeStyle = "#355615";
        c.lineWidth = 2;
        c.stroke();
      }
      return { dot, y, value: row.value };
    });
    // Only measured time has a natural playback rate. Normalize other units
    // to the median lane so very different scales remain readable.
    // Slow down the short output comparison so the fastest dot remains trackable at 60 fps.
    const multiplier = entries.some(row => row.key === "oldDirect") ? 8 : 1;
    const scale = ["ms", "cpu"].includes(metric) ? multiplier : 500 / entries[Math.floor(entries.length / 2)].value;
    return seconds => {
      ctx.drawImage(bg, 0, 0);
      for (const { dot, y, value } of dots) {
        const duration = value * scale;
        const at = time => start + radius + (width - start - (compact ? 16 : 68) - radius * 2) * position(time, duration);
        // Sample the preceding frame for lanes that travel over a diameter per frame.
        if (seconds > 0.5 && duration < 55) {
          for (let i = 10; i > 0; i--) {
            ctx.globalAlpha = (11 - i) / 120;
            ctx.drawImage(dot, at(seconds - i / 600) - 56, y - 56);
          }
          ctx.globalAlpha = 1;
        }
        ctx.drawImage(dot, at(seconds) - 56, y - 56);
      }
    };
  }
  const files = {
    oriented: "levenshtein-oriented",
    scan: "levenshtein-scan",
    stream: "levenshtein-stream",
    vector: "levenshtein-vector",
    optimized: "levenshtein-optimized", rotation: "levenshtein-rotation", calls: "levenshtein-calls", registers: "levenshtein-registers", focus: "levenshtein-focus",
    words: "levenshtein-words", paired: "levenshtein-loops", original: "levenshtein"
  };
  return { rows, position, scene, metrics, format, clips, files };
})();
if (typeof module !== "undefined") module.exports = distanceRace;
