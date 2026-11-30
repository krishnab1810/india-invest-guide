// Site-wide search: loads search.json on first use, matches in the browser. No libraries.
(function () {
  const form = document.getElementById("site-search");
  if (!form) return;
  const input = form.querySelector("input");
  const box = form.querySelector(".results");
  const base = form.dataset.base || "";
  let index = null, loading = null, active = -1, shown = [];

  function load() {
    if (index) return Promise.resolve(index);
    if (!loading) {
      loading = fetch(base + "search.json").then((r) => r.json()).then((d) => (index = d))
        .catch(() => { loading = null; index = []; box.innerHTML = "<p class='none'>Search is not available right now.</p>"; return index; });
    }
    return loading;
  }

  const norm = (s) => s.toLowerCase().replace(/[^a-z0-9₹ ]+/g, " ").replace(/\s+/g, " ").trim();
  const ORDER = { Stock: 0, Fund: 1, Commodity: 2, Bond: 3, Market: 4, Tool: 5, Term: 6, Page: 7 };

  // Every word typed must appear (as a prefix of a word) in the title or keywords.
  function score(entry, words, q) {
    const title = norm(entry[1]), hay = " " + title + " " + norm(entry[4]);
    let s = 0;
    for (const w of words) {
      if (!hay.includes(" " + w)) { if (!hay.includes(w)) return -1; s += 1; }
      else s += title.startsWith(w) || title.includes(" " + w) ? 6 : 3;
    }
    if (title.startsWith(q)) s += 10;
    if (norm(entry[4]).split(" ")[0] === q) s += 12;      // exact stock symbol
    return s;
  }

  function search(text) {
    const q = norm(text);
    if (!q) return [];
    const words = q.split(" ");
    const hits = [];
    for (const e of index) {
      const s = score(e, words, q);
      if (s >= 0) hits.push([s, e]);
    }
    hits.sort((a, b) => b[0] - a[0] || (ORDER[a[1][0]] ?? 9) - (ORDER[b[1][0]] ?? 9) || a[1][1].localeCompare(b[1][1]));
    return hits.slice(0, 12).map((h) => h[1]);
  }

  function esc(s) { return s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

  function render() {
    if (!input.value.trim()) { close(); return; }
    shown = search(input.value);
    active = shown.length ? 0 : -1;
    box.innerHTML = shown.length
      ? "<ul role='listbox'>" + shown.map((e, i) =>
          `<li role="option" id="sr-${i}"${i === active ? " aria-selected='true'" : ""}><a href="${base + e[3]}">` +
          `<span class="kind">${esc(e[0])}</span><span class="t">${esc(e[1])}</span>` +
          `<span class="s">${esc(e[2])}</span></a></li>`).join("") + "</ul>"
      : "<p class='none'>Nothing found. Try a company name, a fund house, “gold” or “10 year bond”.</p>";
    box.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  function close() { box.hidden = true; input.setAttribute("aria-expanded", "false"); }

  function mark(i) {
    const items = box.querySelectorAll("li");
    items.forEach((li, j) => li.toggleAttribute("aria-selected", j === i));
    active = i;
    if (items[i]) { items[i].scrollIntoView({ block: "nearest" }); input.setAttribute("aria-activedescendant", items[i].id); }
  }

  input.addEventListener("focus", () => load().then(render));
  input.addEventListener("input", () => load().then(render));
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" && shown.length) { e.preventDefault(); mark((active + 1) % shown.length); }
    else if (e.key === "ArrowUp" && shown.length) { e.preventDefault(); mark((active - 1 + shown.length) % shown.length); }
    else if (e.key === "Escape") { close(); input.blur(); }
  });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (index && shown[Math.max(active, 0)]) location.href = base + shown[Math.max(active, 0)][3];
  });
  document.addEventListener("click", (e) => { if (!form.contains(e.target)) close(); });
  document.addEventListener("keydown", (e) => {
    const tag = (document.activeElement || {}).tagName;
    if (e.key === "/" && tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") { e.preventDefault(); input.focus(); }
  });
})();
