"use strict";

(() => {
  const get = id => document.getElementById(id);
  const section = get("sprint");
  const task = get("sprint-task");
  const replay = get("sprint-replay");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const baseline = slopData.blood;
  const studies = slopData.bloodFollowups;
  const changes = {
    apparent: {
      rows: studies.apparent, rounds: 60,
      labels: ["2 workers", "2 threads", "1 worker"],
      blood: "Blood-2",
      summary: (drop, cpu) => "A second worker cut the time to add up 3,725 file sizes by " +
        drop + "%. CPU time rose " + cpu + "%. Blood also printed the path.",
    },
    suffix: {
      rows: studies["listing-suffix"], rounds: 30,
      labels: ["lfind", "bfd", "Earlier build"],
      summary: () => "Both tools found the same 13,680 numbered Rust files. SlopLang finished ahead of Blood in 19 of 30 rounds. Its earlier build had the lowest median.",
    },
    matching: {
      rows: baseline.matching, rounds: 9,
      labels: ["lgrep", "bgrep"],
      summary: () => "Both tools search for the same text and print the names of the files that contain it.",
    },
    paths: {
      rows: studies["listing-paths"], rounds: 30,
      labels: ["lfind", "bfd -H -I", "Earlier build"],
      summary: drop => "SlopLang listed 395,600 paths " + drop + "% sooner than its earlier build. Blood had the lower median with these flags. The gap varied across rounds.",
    },
    unrestricted: {
      rows: studies["listing-unrestricted"], rounds: 30,
      labels: ["lfind", "bfd -u", "Earlier build"],
      summary: () => "The same 395,600 paths as the other all-path run. SlopLang had the lower median here. The two runs disagree on which tool finishes sooner.",
    },
    default: {
      rows: studies["listing-default"], rounds: 30,
      labels: ["lfind", "bfd", "Earlier build"],
      summary: drop => "SlopLang listed 385,040 visible paths " + drop + "% sooner than its earlier build. Blood finished first in 18 of 30 rounds.",
    },
    empty: {
      rows: studies["listing-empty"], rounds: 30,
      labels: ["lfind", "bfd", "Earlier build"],
      summary: drop => "Both tools found 16,400 empty files. SlopLang cut its median time by " + drop + "% and finished ahead of Blood in 20 of 30 rounds. The lead remains uncertain.",
    },
  };

  const comparisons = Object.values(baseline);
  const wins = comparisons.filter(row => row.SlopLang.wall < row.Blood.wall).length;
  get("sprint-tally").textContent = "In the original " + comparisons.length +
    " command variants, SlopLang had the lower median time in " + wins + ". Blood won " +
    (comparisons.length - wins) + ". The follow-ups are separate.";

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
      const progress = Math.min(1, Math.max(0, (now - start) / 2450));
      for (const {li, ms, runner, number} of lanes) {
        const elapsed = Math.min(progress * slowest, ms);
        li.style.setProperty("--elapsed", (100 * elapsed / slowest) + "%");
        number.textContent = elapsed.toFixed(2);
        const pose = elapsed < ms ? Math.floor(progress * 120) % 24 : 0;
        runner.style.backgroundPosition = (pose % 6 * 20) + "% " + (Math.floor(pose / 6) * 100 / 3) + "%";
      }
      if (progress < 1) frame = requestAnimationFrame(tick);
    }
    tick(start + (animate && !motion.matches ? 0 : 2450));
    replay.hidden = motion.matches;
  }

  function select(animate) {
    const {rows, labels, rounds, blood, summary} = changes[task.value];
    const {SlopLang: current, Previous: old} = rows;
    get("sprint-times").replaceChildren();
    lanes = [
      lane("SlopLang", labels[0], "current", current.wall),
      lane("Blood", labels[1], "blood", rows[blood || "Blood"].wall),
    ];
    if (old) lanes.push(lane("SlopLang", labels[2], "previous", old.wall));
    get("sprint-summary").textContent = old ?
      summary(Math.round(100 * (1 - current.wall / old.wall)), Math.round(100 * (current.cpu / old.cpu - 1))) :
      summary();
    get("sprint-note").textContent = "Median elapsed time over " + rounds +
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
