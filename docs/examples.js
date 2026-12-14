"use strict";

(() => {
  const get = id => document.getElementById(id);
  const policies = document.querySelectorAll("[data-policy]");
  const checks = document.querySelectorAll("#build-checks [data-checks]");
  const notes = [
    "Rust warns about unused variables. A warning still lets the build finish.",
    "Warnings now stop the build. Arithmetic and shadowing still pass.",
    "Our Clippy rules also flag arithmetic that could overflow or divide by zero.",
    "Clippy also rejects a new variable that hides an existing name. Both setups now stop all six."
  ];

  function showChecks(button) {
    const policy = Number(button.dataset.policy);
    for (const item of policies) item.setAttribute("aria-pressed", item === button);
    let blocked = 0;
    for (const row of checks) {
      const result = row.dataset.checks.split(" ")[policy];
      row.lastElementChild.textContent = result;
      row.classList.toggle("ahead", result !== "Blocked");
      if (result === "Blocked") blocked++;
    }
    get("rust-blocked").textContent = `${blocked} of ${checks.length}`;
    get("rust-blocked").parentElement.classList.toggle("ahead", blocked < checks.length);
    get("policy-note").textContent = notes[policy];
  }

  for (const button of policies) button.addEventListener("click", () => showChecks(button));
  if (policies.length) showChecks(policies[0]);

  const ties = document.querySelectorAll("[data-tie]");
  for (const button of ties) {
    button.addEventListener("click", () => {
      const stable = button.dataset.tie === "lower";
      for (const item of ties) item.setAttribute("aria-pressed", item === button);
      get("second-job").textContent = stable ? "Job 7" : "Job 12";
      get("tie-icon").setAttribute("href", stable ? "#tick" : "#cross");
      get("tie-demo").querySelector(".outcome").classList.toggle("error", !stable);
      get("tie-verdict").textContent = stable ? "Proved · Same winner" : "E34 · The winner changes";
      get("tie-detail").textContent = stable
        ? "Job 7 wins both times. Kern proved that swapping any two jobs preserves the winner."
        : "Reversing the order switches the winner from job 7 to job 12.";
    });
  }

  const budgets = document.querySelectorAll("[data-budget]");
  for (const button of budgets) {
    button.addEventListener("click", () => {
      const budget = button.dataset.budget;
      const valid = budget === "50";
      for (const other of budgets) other.setAttribute("aria-pressed", other === button);
      get("budget-amount").textContent = budget;
      get("budget-verdict").classList.toggle("error", !valid);
      get("budget-icon").setAttribute("href", valid ? "#tick" : "#cross");
      get("budget-title").textContent = valid ? "Within budget" : "Check failed";
      get("budget-detail").textContent = valid ? "$47 total. You have $3 left." :
        "$47 total. The order is $7 over budget.";
      get("cart-download").href = valid ? "examples/cart.kn" :
        "data:text/plain;charset=utf-8," + encodeURIComponent(get("cart-source").textContent + "\n");
    });
  }

  const tasks = [
    "Absolute sum", "Clipped difference", "Squared sum", "Range of three",
    "Minimum product", "Sign of a sum", "Maximum difference", "Sum of squares"
  ];

  // Accept just the fixed integer schema from the downloadable Kern program.
  function trials(text) {
    const body = /table trials \{\s*task seed before after\n([^}]+)\}/.exec(text);
    if (!body) return null;
    const rows = body[1].trim().split("\n").map(line => line.trim().split(/\s+/).map(Number));
    if (rows.length !== tasks.length * 24 || rows.some((row, i) =>
      row.length !== 4 || row[0] !== Math.floor(i / 24) || row[1] !== 901 + i % 24 ||
      ![0, 1].includes(row[2]) || ![0, 1].includes(row[3]))) return null;
    return rows;
  }

  function draw(rows) {
    if (!rows) return;
    const modes = get("search-modes").querySelectorAll("button");
    const groups = tasks.map((label, i) => {
      const group = document.createElement("div");
      const cells = document.createElement("span");
      const count = document.createElement("span");
      const name = document.createElement("span");
      name.textContent = label;
      cells.className = "search-cells";
      cells.setAttribute("aria-hidden", "true");
      const runs = rows.slice(i * 24, i * 24 + 24);
      for (const row of runs) cells.append(document.createElement("i"));
      group.className = "search-task";
      group.append(name, cells, count);
      return {group, cells, count, runs};
    });
    get("search-matrix").replaceChildren(...groups.map(t => t.group));

    function select(mode) {
      const column = mode === "before" ? 2 : 3;
      const total = rows.reduce((sum, row) => sum + row[column], 0);
      const original = rows.reduce((sum, row) => sum + row[2], 0);
      get("solved-count").textContent = total;
      get("search-change").textContent = column === 2 ? "Original" : "+" + (total - original) + " runs";
      get("search-change").classList.toggle("gain", total > original);
      for (const other of modes) other.setAttribute("aria-pressed", other.dataset.search === mode);
      for (const {cells, runs, count} of groups) {
        count.textContent = runs.reduce((sum, row) => sum + row[column], 0);
        runs.forEach((row, i) => {
          const cell = cells.children[i];
          cell.classList.toggle("solved", row[column] === 1);
          cell.title = "Run " + (i + 1) + (row[column] ? " solved" : " missed");
        });
      }
    }

    for (const button of modes) button.addEventListener("click", () => select(button.dataset.search));
    select("after");
    get("search-key").hidden = false;
    get("search-modes").hidden = false;
  }

  // Leave the recorded totals in place if the data file is unavailable.
  if (location.protocol !== "file:") {
    fetch("examples/search.kn").then(response => response.ok ? response.text() : "")
      .catch(() => "").then(trials).then(draw);
  }
})();
