// Watchlist kept in this browser only (localStorage): no account, nothing sent anywhere.
// Keys look like "s:TCS" (stock) or "f:122639" (fund).
(function () {
  const KEY = "iig-watchlist";
  const read = () => { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } };
  const write = (list) => { try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) { /* private mode */ } };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (v, d = 1) => (v == null ? "–" : (v * 100).toFixed(d).replace("-", "−") + "%");
  const sign = (v) => (v == null ? "" : v > 0 ? "pos" : v < 0 ? "neg" : "");
  const base = (document.getElementById("site-search") || {}).dataset?.base || "";

  function updateCount() {
    const n = read().length;
    document.querySelectorAll("[data-watch-count]").forEach((el) => { el.textContent = n ? `(${n})` : ""; });
  }

  // Star buttons on stock and fund pages
  document.querySelectorAll("[data-watch]").forEach((b) => {
    const k = b.dataset.watch;
    const paint = () => {
      const on = read().includes(k);
      b.setAttribute("aria-pressed", String(on));
      b.querySelector(".lbl").textContent = on ? "On my list" : "Add to my list";
      b.querySelector(".ico").textContent = on ? "★" : "☆";
    };
    b.addEventListener("click", () => {
      const list = read();
      write(list.includes(k) ? list.filter((x) => x !== k) : list.concat(k));
      paint();
      updateCount();
    });
    paint();
  });
  updateCount();

  // The "My list" page
  const out = document.getElementById("mylist");
  if (!out) return;
  Promise.all([fetch(base + "data/stocks.json").then((r) => r.json()), fetch(base + "data/fundlist.json").then((r) => r.json())])
    .then(([stocks, funds]) => {
      const byKey = {};
      stocks.forEach((s) => { byKey["s:" + s.s] = { kind: "Stock", href: `stocks/${encodeURIComponent(s.s)}.html`, name: s.n, sub: s.s + " · " + (s.sec || ""), d: s }; });
      funds.forEach((f) => { byKey["f:" + f.c] = { kind: "Fund", href: `funds/${f.c}.html`, name: f.n, sub: (f.h || "") + " · " + f.cat, d: f }; });
      function render() {
        const list = read().filter((k) => byKey[k]);
        if (!list.length) {
          out.innerHTML = `<div class="empty"><p>Your list is empty. Press <strong>☆ Add to my list</strong> on any stock or fund page,
            or start from the <a href="screener.html">screener</a>.</p></div>`;
          return;
        }
        const rows = list.map((k) => {
          const it = byKey[k], d = it.d;
          return `<tr><td class="name" data-v="${esc(it.name)}"><a class="block" href="${it.href}"><strong>${esc(it.name)}</strong><div class="small">${esc(it.kind)} · ${esc(it.sub)}</div></a></td>` +
            `<td data-v="${d.r1 ?? ""}" class="${sign(d.r1)}">${pct(d.r1)}</td><td data-v="${d.r3 ?? ""}" class="${sign(d.r3)}">${pct(d.r3)}</td>` +
            `<td data-v="${d.r5 ?? ""}" class="${sign(d.r5)}">${pct(d.r5)}</td><td data-v="${d.vol ?? ""}">${pct(d.vol)}</td>` +
            `<td data-v="${d.dd ?? ""}">${pct(d.dd, 0)}</td>` +
            `<td><button type="button" class="linkish" data-drop="${esc(k)}" aria-label="Remove ${esc(it.name)}">Remove</button></td></tr>`;
        }).join("");
        const cmp = list.slice(0, 3);
        out.innerHTML = `<p class="screen-count">${list.length} on your list.` +
          (cmp.length >= 2 ? ` <a href="compare.html?items=${encodeURIComponent(cmp.join(","))}">Compare the first ${cmp.length}</a>` : "") + `</p>` +
          `<div class="scroll"><table class="metrics"><thead><tr><th class="text">Name</th><th>1 year</th><th>3 years a year</th>` +
          `<th>5 years a year</th><th>Volatility</th><th>Worst fall</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`;
      }
      out.addEventListener("click", (e) => {
        const b = e.target.closest("[data-drop]");
        if (!b) return;
        write(read().filter((k) => k !== b.dataset.drop));
        render();
        updateCount();
      });
      render();
    })
    .catch(() => { out.innerHTML = "<p>Your list could not be loaded. Try reloading the page.</p>"; });
})();
