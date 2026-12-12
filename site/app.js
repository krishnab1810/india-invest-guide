// Sortable, filterable tables and category tabs. No libraries.
(function () {
  function sortTable(table, col, th) {
    const tbody = table.tBodies[0];
    const dir = th.getAttribute("aria-sort") === "descending" ? "ascending" : "descending";
    table.querySelectorAll("thead th").forEach((h) => h.removeAttribute("aria-sort"));
    th.setAttribute("aria-sort", dir);
    const rows = Array.from(tbody.rows);
    const val = (r) => {
      const cell = r.cells[col];
      const raw = cell.dataset.v;
      if (raw === undefined || raw === "") return null;
      const n = Number(raw);
      return Number.isNaN(n) ? raw.toLowerCase() : n;
    };
    rows.sort((a, b) => {
      const x = val(a), y = val(b);
      if (x === null && y === null) return 0;
      if (x === null) return 1;            // blanks always last
      if (y === null) return -1;
      const c = x < y ? -1 : x > y ? 1 : 0;
      return dir === "ascending" ? c : -c;
    });
    rows.forEach((r) => tbody.appendChild(r));
  }

  document.querySelectorAll("table.sortable").forEach((table) => {
    table.querySelectorAll("thead th").forEach((th, i) => {
      const label = th.innerHTML;
      th.innerHTML = "";
      const b = document.createElement("button");
      b.type = "button";
      b.innerHTML = label;
      b.addEventListener("click", () => sortTable(table, i, th));
      th.appendChild(b);
    });
  });

  // Filters: any [data-filter-for] input or select filters rows of the named table.
  function applyFilters(tableId) {
    const table = document.getElementById(tableId);
    if (!table) return;
    const controls = document.querySelectorAll(`[data-filter-for="${tableId}"]`);
    let shown = 0;
    Array.from(table.tBodies[0].rows).forEach((row) => {
      let ok = true;
      controls.forEach((c) => {
        const v = c.value.trim().toLowerCase();
        if (!v) return;
        const field = c.dataset.field;
        const hay = (field ? row.dataset[field] || "" : row.textContent).toLowerCase();
        if (field ? hay !== v : !hay.includes(v)) ok = false;
      });
      row.hidden = !ok;
      if (ok) shown++;
    });
    const counter = document.querySelector(`[data-count-for="${tableId}"]`);
    if (counter) counter.textContent = `${shown} shown`;
  }
  const ids = new Set();
  document.querySelectorAll("[data-filter-for]").forEach((c) => {
    ids.add(c.dataset.filterFor);
    c.addEventListener("input", () => applyFilters(c.dataset.filterFor));
  });

  // Tabs set the value of a hidden filter control.
  document.querySelectorAll("[role=tablist]").forEach((list) => {
    const target = document.getElementById(list.dataset.controls);
    const buttons = Array.from(list.querySelectorAll("button"));
    function select(btn) {
      buttons.forEach((b) => b.setAttribute("aria-selected", String(b === btn)));
      target.value = btn.dataset.value;
      target.dispatchEvent(new Event("input"));
      const note = document.getElementById(list.dataset.note);
      if (note) note.innerHTML = btn.dataset.note || "";
    }
    buttons.forEach((b, i) => {
      b.addEventListener("click", () => select(b));
      b.addEventListener("keydown", (e) => {
        const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (!step) return;
        const next = buttons[(i + step + buttons.length) % buttons.length];
        next.focus();
        select(next);
      });
    });
    if (buttons.length) select(buttons[0]);
  });
  ids.forEach(applyFilters);

  // The big search box on the home page cover opens the site search in the header.
  document.querySelectorAll("[data-focus-search]").forEach((b) => {
    b.addEventListener("click", () => {
      const input = document.querySelector("#site-search input");
      if (!input) return;
      input.scrollIntoView({ block: "center", behavior: "smooth" });
      input.focus({ preventScroll: true });
    });
  });

  // Buttons that set a filter elsewhere on the page, e.g. a sector in the overview table.
  document.querySelectorAll("[data-set-filter]").forEach((b) => {
    b.addEventListener("click", () => {
      const sel = document.querySelector(
        `select[data-filter-for="${b.dataset.setFilter}"][data-field="${b.dataset.field}"]`);
      if (!sel) return;
      sel.value = b.dataset.value;
      sel.dispatchEvent(new Event("input", { bubbles: true }));
      const target = document.getElementById("all-stocks") || sel;
      target.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });
})();

// Dark / light theme: remembered in this browser only.
(function () {
  const btn = document.querySelector("[data-theme-toggle]");
  if (!btn) return;
  const root = document.documentElement;
  const paint = () => { btn.textContent = root.dataset.theme === "dark" ? "Light mode" : "Dark mode"; };
  btn.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("iig-theme", root.dataset.theme); } catch (e) { /* private mode */ }
    paint();
  });
  paint();
})();
