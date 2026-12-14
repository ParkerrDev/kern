"use strict";

(async () => {
  const el = id => document.getElementById(id);
  const source = el("race-source");
  const metric = el("race-metric");
  const canvas = el("race-canvas");
  const toggle = el("race-toggle");
  const seek = el("race-time");
  const table = el("race-table");
  const player = el("race-player");
  const narrow = matchMedia("(max-width: 550px)");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const descriptions = {
    ms: "Launch through exit, including reading the words and printing every distance.",
    cpu: "User and system CPU time for the whole process.",
    rss: "Peak resident memory for the process, including shared pages.",
    build: "Three warm builds with the output removed each time. Scripts have no separate build.",
    buildCpu: "User and system CPU time during a warm build, including child processes.",
    buildRss: "Largest resident memory reading for a single process during a warm build. Shared pages count.",
    bytes: "Executable on disk, excluding shared libraries. Scripts have no separate executable.",
    tokens: "Whole program in o200k_base tokens, including input, output and comments."
  };
  const makeCanvas = (width, height) => Object.assign(document.createElement("canvas"), { width, height });
  const icons = new Image();
  const mark = new Image();
  icons.src = "race-icons.png";
  mark.src = "mark.svg";
  let draw;
  let seconds = 0;
  let playing = !motion.matches;
  let visible = false;
  let request;
  let last;
  let chosen = metric.value;

  function frame(now) {
    if (last != null) seconds = (seconds + (now - last) / 1000 * Number(el("race-rate").value)) % 16;
    last = now;
    draw(seconds);
    seek.value = seconds;
    request = requestAnimationFrame(frame);
  }

  function sync() {
    cancelAnimationFrame(request);
    last = null;
    const label = playing ? "Pause" : "Play";
    toggle.setAttribute("aria-label", label);
    toggle.title = label;
    el("race-glyph").setAttribute("d", playing ? "M6 4h4v16H6zM14 4h4v16h-4z" : "M6 4v16l13-8Z");
    if (playing && visible && !document.hidden && !player.hidden && draw) request = requestAnimationFrame(frame);
  }

  function jump(value) {
    seconds = value;
    seek.value = seconds;
    draw?.(seconds);
    sync();
  }

  const methods = {
    oriented: "Kern, C and Rust choose the direction with fewer 64-column block updates. Fixed uses input order with the new storage and output code. Prior runs the earlier program. Kern checks the scheduling laws during each build. Neither list shows a clear elapsed time advantage for Kern, C or Rust.",
    scan: "Kern scan reads arguments in 16-byte blocks and shortens some instructions. Prior stream uses the previous compiler. Both batch output. Direct entries print each distance separately.",
    stream: "Kern stream checks the bounds once before eligible loops. Prior SIMD uses the preceding compiler. Both batch output. Direct entries print each distance separately.",
    vector: "Kern SIMD processes four words per step when the checks permit it. Kern scalar uses the same source with vectorization disabled. Both batch output. Direct entries print each distance separately.",
    optimized: "Kern --opt and Kern default batch output. The two direct entries print each distance separately. Both profiles use the same compiler.",
    rotation: "Kern tests eligible loops at the bottom after an initial check and simplifies division and array reads. Prior uses the preceding compiler. Buffered batches output. Direct prints each value separately.",
    calls: "Kern keeps locals in registers across procedure calls and reuses index checks. Prior uses the earlier compiler. Buffered batches output. Direct prints each value separately.",
    registers: "Kern reuses registers after the last read. Prior keeps a stack copy. Buffered batches output. Direct writes each value and newline separately.",
    focus: "Prior uses the earlier loop code. Buffered batches results. Direct writes each number and newline separately.",
    words: "Kern, C and Rust entries marked u64 use the same 64-column algorithm. Kern (row) updates one cell at a time.",
    paired: "Kern (frame) runs the same source with loop register reuse disabled.",
    original: "This earlier race used a previous Kern compiler."
  };

  function show() {
    const ref = Boolean(distanceRace.clips[source.value]);
    const [prefix, list] = source.value.split("-");
    const study = list ? prefix : "original";
    const data = list ? raceData[study] : raceData;
    const size = list || source.value;
    for (const option of metric.options) {
      option.disabled = !ref && !Object.values(data.cases).some(row =>
        (row[size][option.value] ?? row[option.value]) > 0);
    }
    metric.disabled = ref;
    metric.value = ref || metric.querySelector('[value="' + chosen + '"]').disabled ? "ms" : chosen;
    const download = distanceRace.files[study];
    el("race-video").href = download + ".mp4";
    el("race-csv").href = download + ".csv";
    el("race-video").hidden = el("race-csv").hidden = ref;
    const unit = metric.value;
    const title = distanceRace.metrics[unit];
    const entries = distanceRace.rows(data, size, unit);
    const kern = entries.find(row => row.key === "kern");
    const fixture = data[size];
    const estimated = source.value === "asmClip";
    const note = ref ? (estimated ? "~ ASM estimates scaled to C (391.5 ms)" : "Reference video  /  reported times")
      : unit === "ms" ? fixture.note : title + "  /  lower is better";
    el("race-heading").textContent = ref ? "Reference video" : title + " · " + entries.length + " entries";
    el("race-result").textContent = ref ? "Original figures only" :
      kern.name + " · " + kern.label + " · " + (1 + entries.filter(row => row.value < kern.value).length) + " of " + entries.length;
    const description = Object.hasOwn(data.cases.kern, "buildCpu") && unit.startsWith("build")
      ? (unit === "build" ? "Compiler launch through link and exit." : descriptions[unit]) +
        " Median of 30 warm builds per program. Each starts with the executable removed and checks both lists afterward."
      : descriptions[unit];
    el("race-method").textContent = ref
      ? "These times come from the supplied video. The hardware and timing rules may differ from the local run." +
        (estimated ? " Both assembly times are estimates." : "")
      : description + " " + methods[study];
    el("race-caption").textContent = ref ? "Select a measured workload to compare Kern." :
      data.model.replace(/\(R\)|\(TM\)/g, "") + " · Linux x86-64 · " + (player.hidden
        ? "Ratios divide each value by " + kern.name + "’s. Below 1× means a smaller value."
        : "Faster dots mean smaller values.") +
      (unit === "ms" ? " Blood and AVX-512 appear only in the references." : "");
    el("race-unit").textContent = title;
    el("race-ratio").hidden = ref;
    const body = table.tBodies[0];
    body.replaceChildren();
    for (const entry of entries) {
      const tr = body.insertRow();
      if (entry.key === "kern") tr.className = "kern";
      const th = document.createElement("th");
      th.scope = "row";
      th.textContent = entry.name;
      tr.append(th);
      tr.insertCell().textContent = entry.label;
      if (kern) {
        const ratio = entry.value / kern.value;
        tr.insertCell().textContent = ratio.toLocaleString("en-US", { maximumSignificantDigits: 3 }) + "×";
      }
    }
    if (icons.naturalWidth && mark.naturalWidth) {
      canvas.width = narrow.matches ? 660 : 1080;
      draw = distanceRace.scene(canvas.getContext("2d"), makeCanvas, icons, mark, entries, unit, note, narrow.matches);
    }
    jump(0);
  }

  function view(asTable) {
    player.hidden = asTable;
    table.hidden = !asTable;
    el("view-race").setAttribute("aria-pressed", !asTable);
    el("view-table").setAttribute("aria-pressed", asTable);
    show();
  }
  el("view-race").onclick = () => view(false);
  el("view-table").onclick = () => view(true);
  source.onchange = show;
  metric.onchange = () => { chosen = metric.value; show(); };
  toggle.onclick = () => { playing = !playing; sync(); };
  el("race-reset").onclick = () => { playing = true; jump(0); };
  seek.oninput = () => { playing = false; jump(Number(seek.value)); };
  narrow.onchange = show;
  motion.onchange = () => { if (motion.matches) { playing = false; sync(); } };
  document.addEventListener("visibilitychange", sync);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  }).observe(canvas);
  try {
    await Promise.all([icons.decode(), mark.decode()]);
  } catch (error) {
    view(true);
    el("view-race").disabled = true;
    console.error(error);
    return;
  }
  show();
})();
