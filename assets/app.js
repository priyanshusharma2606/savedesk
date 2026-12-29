/* SaveDesk website. It only reads files prepared by build.py.
   All scoring happens in src/engine.py. This file shows results and never works out a score. */

"use strict";

(function () {
  // ---------- small helpers ----------

  const main = document.getElementById("main");
  const tooltip = document.getElementById("tooltip");
  const SVG = "http://www.w3.org/2000/svg";

  /** Make an element. Text always goes in as text, never as HTML. */
  function el(tag, props, ...children) {
    const node = document.createElement(tag);
    setProps(node, props);
    node.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
    return node;
  }

  function svg(tag, props, ...children) {
    const node = document.createElementNS(SVG, tag);
    setProps(node, props);
    node.append(...children);
    return node;
  }

  function setProps(node, props) {
    for (const [key, value] of Object.entries(props || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : value);
    }
  }

  const wholeNumber = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  const number = (value) => wholeNumber.format(value);
  const money = (value) => "$" + wholeNumber.format(value);
  const decimal = (value) => value.toFixed(1);
  const percent = (value) => (value * 100).toFixed(1) + "%";
  const plural = (count, word) => `${number(count)} ${word}${count === 1 ? "" : "s"}`;

  const MONTHS = ["January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December"];

  /** 2026-12-21 becomes 21 December 2026. No Date object, so no time zone surprises. */
  function longDate(text) {
    const [year, month, day] = text.split("-").map(Number);
    return `${day} ${MONTHS[month - 1]} ${year}`;
  }

  function shortDate(text, withYear = true) {
    const [year, month, day] = text.split("-").map(Number);
    return `${day} ${MONTHS[month - 1].slice(0, 3)}${withYear ? " " + year : ""}`;
  }

  // ---------- loading ----------

  const cache = new Map();

  function load(path, kind) {
    if (!cache.has(path)) {
      const request = fetch(path, { cache: "no-cache" }).then((response) => {
        if (!response.ok) throw new Error(`${path} answered ${response.status}`);
        return kind === "text" ? response.text() : response.json();
      });
      request.catch(() => cache.delete(path)); // a later visit tries again
      cache.set(path, request);
    }
    return cache.get(path);
  }

  const data = (name) => load(`site_data/${name}.json`, "json");

  /** Load files into one box. A failure shows a message there and nowhere else. */
  function fill(box, names, render) {
    box.replaceChildren(el("p", { class: "loading", role: "status" }, "Loading…"));
    return Promise.all(names.map(data))
      .then((results) => {
        box.replaceChildren(...[render(...results)].flat().filter(Boolean));
        restoreFocus(box);
      })
      .catch((error) => {
        console.error(error);
        box.replaceChildren(errorMessage(names.map((name) => `site_data/${name}.json`)));
      });
  }

  function errorMessage(paths) {
    return el("p", { class: "message error", role: "alert" },
      "This part could not be loaded. The rest of the page still works. Reload to try again. ",
      "Needed: ", el("code", null, paths.join(", ")));
  }

  // A picker can rebuild the view it sits in. Keep the keyboard where it was.
  let focusAfterLoad = null;
  function restoreFocus(box) {
    const target = focusAfterLoad && box.querySelector("#" + focusAfterLoad);
    if (target) {
      focusAfterLoad = null;
      target.focus();
    }
  }

  // ---------- shared pieces ----------

  function viewHead(title, intro) {
    return el("div", { class: "view-head" }, el("h1", { tabindex: "-1" }, title), intro && el("p", null, intro));
  }

  function section(title, note, names, render) {
    const body = el("div", { class: "body" });
    const node = el("section", { class: "section" }, el("h2", null, title),
      note && el("p", { class: "section-note" }, note), body);
    fill(body, names, render);
    return node;
  }

  const CHIP_CLASS = {
    "Healthy": "good", "Watch": "warn", "At Risk": "bad",
    "OK": "good", "Break": "bad", "Not enough data": "",
    "Green": "good", "Amber": "warn", "Red": "bad", "Status not true": "bad",
    "Ready now": "good", "Fix first": "warn", "Nothing to add": "",
  };
  const chip = (word) => el("span", { class: `chip ${CHIP_CLASS[word] || ""}` }, word);

  const accountHash = (id) => `#/account/${id}`;

  function accountCell(row) {
    return [el("a", { href: accountHash(row.account_id) }, row.group_name),
      el("span", { class: "muted" }, row.account_id)];
  }

  /** columns: {label, cell(row), num, sort(row), cls, head}. Give `sort` to make a column sortable. */
  function table(columns, rows, options = {}) {
    let { sortBy = null, down = false } = options;
    const headRow = el("tr");
    const body = el("tbody");

    function draw() {
      headRow.replaceChildren(...columns.map((column, index) => {
        const props = { scope: "col", class: column.num ? "num" : null };
        if (!column.sort) return el("th", props, column.label);
        const active = sortBy === index;
        if (active) props["aria-sort"] = down ? "descending" : "ascending";
        return el("th", props, el("button", {
          class: "sort", type: "button",
          onclick: () => {
            down = active ? !down : Boolean(column.num);
            sortBy = index;
            draw();
            headRow.children[index].querySelector("button").focus();
          },
        }, column.label, active && el("span", { "aria-hidden": "true" }, down ? "▼" : "▲")));
      }));

      let sorted = rows;
      if (sortBy !== null) {
        const key = columns[sortBy].sort;
        const compare = (a, b) => (typeof a === "string" ? a.localeCompare(b) : a - b);
        sorted = [...rows].sort((a, b) => (down ? -1 : 1) * compare(key(a), key(b)));
      }
      body.replaceChildren(...sorted.map((row) => el("tr", null, columns.map((column) =>
        el(column.head ? "th" : "td", {
          scope: column.head ? "row" : null,
          class: [column.num && "num", column.cls].filter(Boolean).join(" ") || null,
        }, column.cell(row))))));
    }

    draw();
    return el("div", { class: "table-wrap", tabindex: "0", role: "region", "aria-label": options.label },
      el("table", { class: options.cls }, el("thead", null, headRow), body, options.foot));
  }

  function select(id, label, choices, value, onchange, cls) {
    const box = el("select", { id, onchange: (event) => onchange(event.target.value) },
      choices.map(([key, text]) => el("option", { value: key }, text)));
    box.value = value;
    return el("label", { class: `field ${cls || ""}`, for: id }, label, box);
  }

  /** Draw a chart at the real width of its box, and again when the width changes. */
  function chart(draw) {
    const box = el("div", { class: "chart" });
    let width = 0;
    new ResizeObserver(([entry]) => {
      const next = Math.floor(entry.contentRect.width);
      if (next > 0 && next !== width) {
        width = next;
        box.replaceChildren(draw(width));
      }
    }).observe(box);
    return box;
  }

  function showTooltip(x, y, lines) {
    tooltip.replaceChildren(...lines.map((line) => el("div", null, line)));
    tooltip.hidden = false;
    const { width, height } = tooltip.getBoundingClientRect();
    const left = x + 14 + width > window.innerWidth ? x - width - 14 : x + 14;
    tooltip.style.left = Math.max(8, Math.min(left, window.innerWidth - width - 8)) + "px";
    tooltip.style.top = (y - height - 12 < 8 ? y + 18 : y - height - 12) + "px";
  }

  const hideTooltip = () => { tooltip.hidden = true; };

  // ---------- documents ----------

  /** The only place that uses innerHTML, and only for files prepared by export_site.py. */
  function documentBody(path) {
    const body = el("div", { class: "doc-body" }, el("p", { class: "loading", role: "status" }, "Loading…"));
    if (!path.startsWith("site_data/html/")) throw new Error(`Not a prepared document: ${path}`);
    load(path, "text").then((html) => {
      body.innerHTML = html;
      // The view already has the only h1, so every heading moves down one level.
      for (const level of [3, 2, 1]) {
        for (const old of body.querySelectorAll("h" + level)) {
          const heading = el("h" + (level + 1));
          heading.append(...old.childNodes);
          old.replaceWith(heading);
        }
      }
      for (const old of body.querySelectorAll("table")) {
        const wrap = el("div", { class: "table-wrap", tabindex: "0", role: "region", "aria-label": "Table" });
        old.replaceWith(wrap);
        wrap.append(old);
      }
      for (const link of body.querySelectorAll("a")) {
        const section = { "docs/ASSUMPTIONS.md": "assumptions", "docs/SOURCES.md": "sources" }[link.getAttribute("href")];
        if (section) link.setAttribute("href", `#/assumptions/${section}`);
        else setProps(link, { target: "_blank", rel: "noopener" });
      }
    }).catch((error) => {
      console.error(error);
      body.replaceChildren(errorMessage([path]));
    });
    return body;
  }

  function documentPanel(paths, label, closeHash) {
    return el("article", { class: "doc", id: "document", tabindex: "-1", "aria-label": label },
      el("div", { class: "doc-bar" }, downloadLink(paths, label), el("a", { href: closeHash }, "Close")),
      documentBody(paths.html));
  }

  function downloadLink(paths, label) {
    return el("a", { href: paths.markdown, download: paths.markdown.split("/").pop() },
      `Download ${label} (markdown)`);
  }

  function documentButtons(paths, label, hash) {
    return el("li", null, el("a", { class: "button", href: hash }, `View ${label}`), downloadLink(paths, label));
  }

  function goToDocument(node) {
    node.scrollIntoView({ block: "start" });
    node.focus({ preventScroll: true });
  }

  // ---------- 1. Monday ----------

  const BRIEFS = {
    brief: { key: "monday_brief", label: "Monday brief" },
    investors: { key: "investor_update", label: "investor update" },
  };

  function mondayView(open) {
    const tiles = el("div");
    fill(tiles, ["kpis"], (kpis) => {
      const tiers = kpis.accounts_by_tier;
      const tile = (label, figure, hint) => el("div", { class: "tile" }, el("dt", null, label),
        el("dd", { class: "figure" }, figure), el("dd", { class: "hint" }, hint));
      return el("dl", { class: "tiles", style: null },
        tile("Total MRR", money(kpis.total_mrr), `${tiers["Healthy"]} Healthy, ${tiers["Watch"]} Watch, ${tiers["At Risk"]} At Risk`),
        tile("MRR at risk", money(kpis.mrr_at_risk),
          `${percent(kpis.mrr_at_risk / kpis.total_mrr)} of MRR, at ${plural(tiers["At Risk"], "account")}`),
        tile("Ready-now expansion", money(kpis.ready_now_expansion_mrr), "A month. Potential, not a forecast"),
        tile("Ladder steps per rooftop", decimal(kpis.average_ladder_steps_per_rooftop), "Average, out of 6 steps"),
        tile("Manual hours covered", number(kpis.hours_covered), "A month. An estimate, not measured"));
    });

    const documents = section("Documents for this week", "Prepared in advance. Nothing is written while you wait.",
      ["reference"], (reference) => {
        const opened = BRIEFS[open];
        const nodes = [el("ul", { class: "doc-list" }, Object.entries(BRIEFS).map(([slug, brief]) =>
          documentButtons(reference.documents[brief.key], brief.label, `#/monday/${slug}`)))];
        if (opened) {
          const panel = documentPanel(reference.documents[opened.key], opened.label, "#/monday");
          nodes.push(panel);
          requestAnimationFrame(() => goToDocument(panel));
        }
        return nodes;
      });

    return [
      viewHead("Monday dashboard", "What needs attention this week, across 60 dealer groups. Most of the problems were planted in the synthetic data, to test whether the rules find them."),
      tiles,
      section("Act on these accounts first", "At Risk VIPs come first, then VIPs with a handoff break, then other At Risk accounts.",
        ["priority"], (rows) => el("ol", { class: "priority" }, rows.map((row, index) => el("li", null,
          el("span", { class: "rank" }, String(index + 1)),
          el("div", { class: "who" }, el("a", { href: accountHash(row.account_id) }, row.group_name),
            el("span", null, `${row.why}. Account manager: ${row.csm_owner}`)),
          el("div", { class: "what" }, el("span", null, "Biggest problem"), row.biggest_problem),
          el("div", { class: "health" }, chip(row.tier), " ", el("span", { class: "nowrap muted" }, `Score ${row.score}`)),
          el("div", { class: "money" }, money(row.mrr_usd), el("span", null, "a month")))))),
      section("Initiatives", "Each reported status is checked against its own dates.", ["initiatives"], (rows) => {
        const untrue = rows.filter((row) => row.truth !== "OK");
        const ordered = [...untrue, ...rows.filter((row) => row.truth === "OK")];
        return [
          el("p", { class: "strong" }, `${untrue.length} of ${rows.length} reported statuses are not true.`),
          table([
            { label: "Initiative", head: true, cls: "wide", cell: (r) => r.initiative },
            { label: "Check", cell: (r) => chip(r.truth) },
            { label: "Reason", cls: "wide", cell: (r) => r.reason },
            { label: "Reported", cell: (r) => chip(r.reported_status) },
            { label: "Owner", cell: (r) => r.owner },
            { label: "Due", num: true, cell: (r) => shortDate(r.due_date) },
            { label: "Done", num: true, cell: (r) => `${r.pct_complete}%` },
            { label: "Next step", cls: "wide", cell: (r) => r.next_step },
          ], ordered, { label: "Initiatives" }),
        ];
      }),
      documents,
    ];
  }

  // ---------- 2. accounts ----------

  const filters = { segment: "", csm_owner: "", tier: "" }; // kept while you move between views
  const TIER_CLASS = { "Healthy": "healthy", "Watch": "watch", "At Risk": "at-risk" };

  function accountsView() {
    const body = el("div", { class: "body" });
    fill(body, ["accounts", "reference"], (accounts, reference) => {
      const results = el("div", { class: "body" });
      const status = el("p", { class: "muted", role: "status" });
      const choices = (key, order) => {
        const found = [...new Set(accounts.map((a) => a[key]))];
        return [["", "All"], ...(order || found.sort()).filter((v) => found.includes(v)).map((v) => [v, v])];
      };
      const picker = (key, label, order) => select(`filter-${key}`, label, choices(key, order), filters[key],
        (value) => { filters[key] = value; draw(); });

      function draw() {
        const shown = accounts.filter((a) => Object.entries(filters).every(([key, value]) => !value || a[key] === value));
        status.textContent = `Showing ${shown.length} of ${accounts.length} accounts.`;
        if (!shown.length) {
          results.replaceChildren(el("p", { class: "message" }, "No account matches these filters. Set one of them back to All."));
          return;
        }
        const breaks = (a) => a.handoffs.filter((h) => h.status === "Broken").length;
        results.replaceChildren(
          el("div", { class: "panel body" },
            el("h2", null, "Monthly revenue against health score"),
            el("div", { class: "legend" }, Object.entries(TIER_CLASS).map(([tier, cls]) =>
              el("span", null, el("i", { class: cls }), tier)), el("span", null, "Bigger dot: more rooftops")),
            chart((width) => scatter(shown, accounts, reference, width))),
          table([
            { label: "Account", head: true, cls: "name-cell", cell: accountCell, sort: (a) => a.group_name },
            { label: "Tier", cell: (a) => chip(a.tier), sort: (a) => Object.keys(TIER_CLASS).indexOf(a.tier) },
            { label: "Score", num: true, cell: (a) => String(a.score), sort: (a) => a.score },
            { label: "MRR", num: true, cell: (a) => money(a.mrr_usd), sort: (a) => a.mrr_usd },
            { label: "Segment", cell: (a) => a.segment, sort: (a) => a.rooftop_count },
            { label: "Manager", cell: (a) => a.csm_owner, sort: (a) => a.csm_owner },
            { label: "Rooftops", num: true, cell: (a) => String(a.rooftop_count), sort: (a) => a.rooftop_count },
            { label: "Handoff breaks", num: true, cell: (a) => String(breaks(a)), sort: breaks },
            { label: "Renewal", num: true, cell: (a) => shortDate(a.renewal_date), sort: (a) => a.renewal_date },
          ], shown, { label: "Accounts", sortBy: 2 }));
      }

      draw();
      return [el("div", { class: "filters" }, picker("segment", "Segment", ["Single", "Small", "Mid", "VIP"]),
        picker("csm_owner", "Account manager"), picker("tier", "Tier", Object.keys(TIER_CLASS))), status, results];
    });
    return [viewHead("Accounts", "A lower score means more warning signs. Pick an account to see why."), body];
  }

  function scatter(shown, all, reference, width) {
    const height = width < 600 ? 340 : 400;
    const edge = { left: 52, right: 18, top: 24, bottom: 46 };
    // Scales use every account, so dots do not move when a filter changes.
    const lowest = Math.min(reference.watch_from - 10, Math.floor(Math.min(...all.map((a) => a.score)) / 10) * 10) - 5;
    const highest = Math.max(...all.map((a) => a.mrr_usd));
    const ticks = [500, 1000, 2000, 5000, 10000, 20000, 50000, 100000, 200000];
    const top = ticks.find((t) => t >= highest) || highest;
    const x = (score) => edge.left + ((score - lowest) / (102 - lowest)) * (width - edge.left - edge.right);
    const y = (mrr) => edge.top + (1 - Math.log(mrr / 400) / Math.log(top / 400)) * (height - edge.top - edge.bottom);
    const radius = (rooftops) => 3 + Math.sqrt(rooftops) * (width < 600 ? 1.7 : 2.3);

    const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img",
      "aria-label": `Scatter chart of ${shown.length} accounts by health score and monthly revenue. The table below has the same numbers.` });
    for (const tick of ticks.filter((t) => t <= top)) {
      root.append(svg("line", { class: "grid", x1: edge.left, x2: width - edge.right, y1: y(tick), y2: y(tick) }),
        svg("text", { x: edge.left - 8, y: y(tick) + 4, "text-anchor": "end" }, tick < 1000 ? `$${tick}` : `$${tick / 1000}K`));
    }
    const base = height - edge.bottom;
    root.append(svg("line", { class: "axis", x1: edge.left, x2: width - edge.right, y1: base, y2: base }));
    for (let score = Math.ceil(lowest / 10) * 10; score <= 100; score += 10) {
      root.append(svg("text", { x: x(score), y: base + 18, "text-anchor": "middle" }, String(score)));
    }
    for (const [limit, word] of [[reference.watch_from, "Watch"], [reference.healthy_from, "Healthy"]]) {
      root.append(svg("line", { class: "limit", x1: x(limit), x2: x(limit), y1: edge.top, y2: base }),
        svg("text", { x: x(limit), y: 14, "text-anchor": "middle" }, width < 600 ? `${word} ${limit}+` : `${word} from ${limit}`));
    }
    root.append(svg("text", { x: width - edge.right, y: height - 6, "text-anchor": "end" },
      width < 600 ? "Health score. MRR is on a log scale" : "Health score. MRR is on a log scale, so each step up is a bigger jump in dollars"));

    // Large dots first, so small ones stay on top.
    const dots = [...shown].sort((a, b) => b.rooftop_count - a.rooftop_count).map((account) => ({
      account, cx: x(account.score), cy: y(account.mrr_usd), r: radius(account.rooftop_count),
    }));
    for (const dot of dots) {
      dot.node = svg("circle", { class: `dot ${TIER_CLASS[dot.account.tier]}`, cx: dot.cx, cy: dot.cy, r: dot.r });
      root.append(dot.node);
    }

    let hot = null;
    function nearest(event) {
      const box = root.getBoundingClientRect();
      const px = event.clientX - box.left, py = event.clientY - box.top;
      let best = null, bestGap = 16; // up to 16 px outside a dot still counts
      for (const dot of dots) {
        const distance = Math.hypot(dot.cx - px, dot.cy - py);
        // Inside overlapping dots, the closest centre relative to its size wins.
        const gap = distance <= dot.r ? distance / dot.r - 1 : distance - dot.r;
        if (gap < bestGap) [best, bestGap] = [dot, gap];
      }
      return best;
    }
    function mark(dot) {
      if (hot) hot.node.classList.remove("hot");
      hot = dot;
      if (hot) hot.node.classList.add("hot");
      root.style.cursor = hot ? "pointer" : "";
    }
    root.addEventListener("pointermove", (event) => {
      mark(nearest(event));
      if (!hot) return hideTooltip();
      const a = hot.account;
      const hidden = dots.filter((d) => d !== hot && Math.hypot(d.cx - hot.cx, d.cy - hot.cy) < 4).length;
      showTooltip(event.clientX, event.clientY, [a.group_name, `Score ${a.score}, ${a.tier}`,
        `${money(a.mrr_usd)} a month`, plural(a.rooftop_count, "rooftop"),
        ...(hidden ? [`${plural(hidden, "more account")} at this spot. See the table.`] : [])]);
    });
    root.addEventListener("pointerleave", () => { mark(null); hideTooltip(); });
    root.addEventListener("click", (event) => {
      const dot = nearest(event);
      if (dot) location.hash = accountHash(dot.account.account_id);
    });
    return root;
  }

  // ---------- 3. account page ----------

  const ACCOUNT_DOCUMENTS = {
    "review": { key: "review", label: "account review" },
    "save-plan": { key: "save_plan", label: "48-hour save plan" },
    "expansion": { key: "expansion_case", label: "expansion case" },
  };

  function missingReason(kind, account) {
    if (kind === "save_plan") return "No save plan: this account is not flagged.";
    if (kind === "expansion_case" && account.timing === "Fix first") {
      return `No expansion case: this account is ${account.tier}, so it must be fixed first.`;
    }
    if (kind === "expansion_case") return "No expansion case: this account already owns every step.";
    return "No review: the file is missing.";
  }

  function accountView(id, open) {
    const body = el("div");
    fill(body, ["accounts"], (accounts) => {
      const account = accounts.find((a) => a.account_id === id);
      if (id && !account) {
        goToMonday(`There is no account called "${id}", so this is the Monday view.`);
        return [];
      }
      const picker = select("account-picker", "Choose an account",
        [...(account ? [] : [["", "Pick one"]]), ...accounts.map((a) => [a.account_id, `${a.account_id}  ${a.group_name}`])],
        id || "", (value) => {
          if (!value) return;
          focusAfterLoad = "account-picker";
          location.hash = accountHash(value);
        }, "full");
      if (!account) return [viewHead("Account page"), el("div", { class: "filters" }, picker)];
      document.title = `${account.group_name} | SaveDesk`;
      return accountPage(account, picker, open);
    });
    return [body];
  }

  function accountPage(account, picker, open) {
    const opened = ACCOUNT_DOCUMENTS[open];
    const openPaths = opened && account.documents[opened.key];
    const panel = openPaths && documentPanel(openPaths, opened.label, accountHash(account.account_id));
    if (panel) requestAnimationFrame(() => goToDocument(panel));

    const block = (title, ...content) => el("section", { class: "section" }, el("h2", null, title),
      el("div", { class: "body" }, ...content));
    const pair = (label, value) => el("div", null, el("dt", null, label), el("dd", null, value));

    const lost = account.rules.reduce((sum, rule) => sum + rule.points, 0);
    const rules = account.rules.length
      ? table([
        { label: "Rule that fired", head: true, cls: "wide", cell: (r) => r.rule },
        { label: "Value", cell: (r) => r.value_text },
        { label: "Points lost", num: true, cell: (r) => `-${r.points}` },
      ], account.rules, { label: "Points lost per rule",
        foot: el("tfoot", null, el("tr", null, el("td", { colspan: "2" }, "Total, from a start of 100"), el("td", { class: "num" }, `-${lost}`))) })
      : el("p", { class: "message" }, "No rule fired, so no points were lost.");

    const usage = el("div", { class: "body" });
    fill(usage, ["reference"], (reference) => [
      el("div", { class: "panel" }, chart((width) => usageChart(account, reference.recent_weeks, width))),
      el("details", null, el("summary", null, "Show the weekly numbers"), table([
        { label: "Week starting", head: true, cell: (w) => shortDate(w.week_start) },
        { label: "Agent actions", num: true, cell: (w) => number(w.agent_actions) },
      ], account.weekly_usage, { label: "Weekly agent actions" })),
    ]);

    return [
      el("div", { class: "filters" }, picker),
      el("div", { class: "view-head section" }, el("h1", { tabindex: "-1" }, account.group_name),
        el("div", { class: "facts" },
          el("span", null, account.account_id),
          el("span", null, account.is_vip ? `VIP, ${plural(account.rooftop_count, "rooftop")}` : `${account.segment}, ${plural(account.rooftop_count, "rooftop")}`),
          el("span", null, `${money(account.mrr_usd)} a month`),
          el("span", null, `Account manager: ${account.csm_owner}`),
          el("span", null, `Renewal: ${longDate(account.renewal_date)}`),
          el("span", null, `Owns: ${account.products.join(", ")}`))),
      block("Health score", el("div", { class: "score-row" },
        el("div", null, el("div", { class: "big-score" }, String(account.score)), chip(account.tier)), rules)),
      block("Documents", el("ul", { class: "doc-list" }, Object.entries(ACCOUNT_DOCUMENTS).map(([slug, item]) => {
        const paths = account.documents[item.key];
        return paths ? documentButtons(paths, item.label, `${accountHash(account.account_id)}/${slug}`)
          : el("li", { class: "muted" }, missingReason(item.key, account));
      })), panel, opened && !panel && el("p", { class: "message" }, missingReason(opened.key, account))),
      el("section", { class: "section" }, el("h2", null, "Agent use over 12 weeks"), usage),
      block("Handoffs between departments", table([
        { label: "Handoff", head: true, cls: "name-cell", cell: (h) => `${h.code} ${h.handoff}` },
        { label: "Value", num: true, cell: (h) => (h.value === null ? "None" : percent(h.value)) },
        { label: "Threshold", num: true, cell: (h) => thresholdText(h.broken_when, h.threshold) },
        { label: "Result", cell: (h) => chip(resultWord(h.status)) },
        { label: "Records checked", num: true, cell: (h) => number(h.sample_size) },
        { label: "Suggested owners", cls: "wide", cell: (h) => h.suggested_owner },
      ], account.handoffs, { label: "Handoffs" })),
      block("Next best agent", el("div", { class: "panel body" },
        el("dl", { class: "pairs" },
          pair("Next agent", account.next_agent),
          pair("Timing", chip(account.timing)),
          pair("Reason", account.next_agent_reason),
          account.metric_to_watch && pair("Number to watch", account.metric_to_watch),
          pair("Added revenue a month", money(account.uplift_mrr)),
          pair("Yearly revenue per rooftop", account.yearly_per_rooftop_next === account.yearly_per_rooftop_now
            ? money(account.yearly_per_rooftop_now)
            : `${money(account.yearly_per_rooftop_now)} now, ${money(account.yearly_per_rooftop_next)} after`)),
        account.process_fixes.length > 0 && el("ul", { class: "plain-list" },
          account.process_fixes.map((fix) => el("li", null, `${fix.code} ${fix.handoff}: ${fix.fix}`))),
        el("p", { class: "muted" }, "Added revenue is potential, not a forecast. Prices are assumptions."))),
    ];
  }

  const resultWord = (status) => (status === "Broken" ? "Break" : status);
  const thresholdText = (brokenWhen, limit) => `${brokenWhen === "below" ? "at least" : "at most"} ${percent(limit)}`;

  function usageChart(account, recentWeeks, width) {
    const weeks = account.weekly_usage;
    const height = 260;
    const edge = { left: 52, right: 56, top: 28, bottom: 30 };
    const highest = Math.max(...weeks.map((w) => w.agent_actions));
    const step = niceStep(highest / 4);
    const top = Math.ceil((highest * 1.05) / step) * step;
    const base = height - edge.bottom;
    const x = (index) => edge.left + (index / (weeks.length - 1)) * (width - edge.left - edge.right);
    const y = (value) => base - (value / top) * (base - edge.top);

    const first = weeks.length - recentWeeks;
    const bandStart = (x(first) + x(first - 1)) / 2;
    const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img",
      "aria-label": `Line chart of weekly agent actions, from ${number(weeks[0].agent_actions)} to ${number(weeks.at(-1).agent_actions)}. The last ${recentWeeks} weeks are marked.` },
    svg("rect", { class: "band", x: bandStart, y: edge.top, width: x(weeks.length - 1) + 8 - bandStart, height: base - edge.top }),
    svg("text", { x: bandStart, y: edge.top - 9 }, `Last ${recentWeeks} weeks`));
    for (let tick = 0; tick <= top; tick += step) {
      root.append(svg("line", { class: tick ? "grid" : "axis", x1: edge.left, x2: x(weeks.length - 1) + 8, y1: y(tick), y2: y(tick) }),
        svg("text", { x: edge.left - 8, y: y(tick) + 4, "text-anchor": "end" }, number(tick)));
    }
    const every = width < 600 ? 4 : 2;
    weeks.forEach((week, index) => {
      if ((weeks.length - 1 - index) % every === 0) {
        root.append(svg("text", { x: x(index), y: height - 8, "text-anchor": "middle" }, shortDate(week.week_start, false)));
      }
    });
    const crosshair = svg("line", { class: "crosshair", y1: edge.top, y2: base, visibility: "hidden" });
    const last = weeks.length - 1;
    const dot = svg("circle", { class: "usage-dot", r: 5, cx: x(last), cy: y(weeks[last].agent_actions) });
    root.append(crosshair,
      svg("polyline", { class: "usage-line", points: weeks.map((w, i) => `${x(i)},${y(w.agent_actions)}`).join(" ") }),
      dot, svg("text", { class: "value", x: x(last) + 13, y: y(weeks[last].agent_actions) + 4 }, number(weeks[last].agent_actions)));

    const place = (index) => {
      dot.setAttribute("cx", x(index));
      dot.setAttribute("cy", y(weeks[index].agent_actions));
      crosshair.setAttribute("x1", x(index));
      crosshair.setAttribute("x2", x(index));
    };
    root.addEventListener("pointermove", (event) => {
      const px = event.clientX - root.getBoundingClientRect().left;
      const share = (px - edge.left) / (width - edge.left - edge.right);
      const index = Math.max(0, Math.min(last, Math.round(share * last)));
      place(index);
      crosshair.setAttribute("visibility", "visible");
      showTooltip(event.clientX, event.clientY, [`${number(weeks[index].agent_actions)} agent actions`,
        `Week starting ${shortDate(weeks[index].week_start)}`]);
    });
    root.addEventListener("pointerleave", () => {
      place(last);
      crosshair.setAttribute("visibility", "hidden");
      hideTooltip();
    });
    return root;
  }

  /** Round up to 1, 2 or 5 times a power of ten. */
  function niceStep(rough) {
    const power = 10 ** Math.floor(Math.log10(rough));
    return [1, 2, 5, 10].map((n) => n * power).find((n) => n >= rough);
  }

  // ---------- 4. handoffs ----------

  let showAllHandoffs = false;

  function handoffsView() {
    return [
      viewHead("Handoffs", "Where work gets lost between sales, service, F&I and parts."),
      section("Accounts by handoff", null, ["accounts", "reference"], (accounts, reference) => {
        const broken = accounts.filter((a) => a.handoffs.some((h) => h.status === "Broken"));
        const status = el("p", { class: "muted", role: "status" });
        const grid = el("div");
        const draw = () => {
          const rows = showAllHandoffs ? accounts : broken;
          status.textContent = showAllHandoffs ? `Showing all ${accounts.length} accounts.`
            : `Showing the ${plural(broken.length, "account")} with a break, out of ${accounts.length}.`;
          grid.replaceChildren(table([
            { label: "Account", head: true, cls: "name-cell", cell: accountCell },
            ...reference.handoff_rules.map((rule, index) => ({
              label: `${rule.code} ${rule.handoff}`,
              cell: ({ handoffs }) => {
                const result = handoffs[index];
                return [chip(resultWord(result.status)),
                  result.value !== null && el("span", { class: "rate" }, percent(result.value))];
              },
            })),
          ], rows, { label: "Accounts by handoff", cls: "grid-table" }));
        };
        draw();
        const box = el("input", { type: "checkbox", id: "show-all", onchange: () => { showAllHandoffs = box.checked; draw(); } });
        box.checked = showAllHandoffs;
        return [el("label", { class: "check", for: "show-all" }, box, "Show all accounts"), status, grid];
      }),
      section("The rule behind each handoff", null, ["reference", "accounts"], (reference, accounts) => [
        el("p", { class: "section-note" }, `Each rule looks at the last ${reference.handoff_weeks} weeks. `
          + `With fewer than ${reference.min_sample} records, the result is "Not enough data".`),
        table([
          { label: "Handoff", head: true, cls: "name-cell", cell: (r) => `${r.code} ${r.handoff}` },
          { label: "Counts as OK", num: true, cell: (r) => thresholdText(r.broken_when, r.limit) },
          { label: "Accounts with a break", num: true, cell: (r) => String(accounts.filter((a) =>
            a.handoffs.some((h) => h.code === r.code && h.status === "Broken")).length) },
          { label: "Break rule", cls: "wide", cell: (r) => `${reference.assumptions[r.assumption].value} (${r.assumption})` },
          { label: "Where it comes from", cls: "wide", cell: (r) => ruleOrigin(r, reference.assumptions) },
        ], reference.handoff_rules, { label: "Handoff rules" }),
        el("p", null, el("a", { href: "#/assumptions" }, "See every assumption and source")),
      ]),
    ];
  }

  /** "My own choice, 5 points under A1. A1: ... 23% (Cox ...)" */
  function ruleOrigin(rule, assumptions) {
    const row = assumptions[rule.assumption];
    const benchmark = (row.note.match(/A\d+/) || [])[0];
    const own = `Assumption. ${row.source}${row.note ? ", " + row.note : ""}.`;
    if (!benchmark) return own;
    const cited = assumptions[benchmark];
    return `${own} ${benchmark}: ${cited.parameter.toLowerCase()}, ${cited.value} (${cited.source}).`;
  }

  // ---------- 5. expansion ----------

  function expansionView() {
    const groups = el("div");
    data("public_groups").then((rows) => {
      if (!rows.length) return;
      groups.append(section("Real public companies, for scale only",
        "These are not customers. Revenue is each company's latest yearly figure from its SEC filings. "
        + "Store counts come from Automotive News, and some include stores outside the United States.",
        ["public_groups"], () => table([
          { label: "Company", head: true, cls: "name-cell", cell: (r) => [r.company || r.ticker, el("span", { class: "muted" }, r.ticker)] },
          { label: "Year ended", num: true, cell: (r) => (r.period_end ? shortDate(r.period_end) : "Not available") },
          { label: "Yearly revenue", num: true, cell: (r) => (r.revenue_usd === null ? "Not available" : money(r.revenue_usd)) },
          { label: "Stores", num: true, cell: (r) => (r.store_count === null ? "Not listed" : number(r.store_count)) },
        ], rows, { label: "Public dealer groups" })));
    }).catch((error) => {
      console.error(error);
      groups.append(el("section", { class: "section" }, el("h2", null, "Real public companies, for scale only"),
        errorMessage(["site_data/public_groups.json"])));
    });

    const offer = [
      { label: "Account", head: true, cls: "name-cell", cell: accountCell, sort: (a) => a.group_name },
      { label: "Next agent", cell: (a) => a.next_agent, sort: (a) => a.next_agent },
      { label: "Added a month", num: true, cell: (a) => money(a.uplift_mrr), sort: (a) => a.uplift_mrr },
    ];
    const total = (rows) => money(rows.reduce((sum, a) => sum + a.uplift_mrr, 0));

    return [
      viewHead("Expansion", "What each account could add next, and which accounts must be fixed before that."),
      section("The six ladder steps", "Yearly revenue per rooftop once each step is added to the ones before it. Prices are assumptions (A9, A10).",
        ["reference"], (reference) => [
          el("div", { class: "panel" }, chart((width) => ladderChart(reference.ladder, width))),
          el("details", null, el("summary", null, "Show the prices"), table([
            { label: "Step", head: true, cell: (s) => s.agent },
            { label: "Price per rooftop a month", num: true, cell: (s) => money(s.monthly_price) },
            { label: "Yearly per rooftop, all steps so far", num: true, cell: (s) => money(s.yearly_per_rooftop) },
          ], reference.ladder, { label: "Ladder prices" })),
        ]),
      section("Ready now", "Healthy accounts only. The added revenue is potential, not a forecast.", ["accounts"], (accounts) => {
        const rows = accounts.filter((a) => a.timing === "Ready now");
        const done = accounts.filter((a) => a.timing === "Nothing to add").length;
        return [
          el("p", { class: "strong" }, `${plural(rows.length, "account")}, worth ${total(rows)} a month.`),
          table([...offer,
            { label: "Yearly per rooftop now", num: true, cell: (a) => money(a.yearly_per_rooftop_now), sort: (a) => a.yearly_per_rooftop_now },
            { label: "After", num: true, cell: (a) => money(a.yearly_per_rooftop_next), sort: (a) => a.yearly_per_rooftop_next },
            { label: "Reason", cls: "wide", cell: (a) => a.next_agent_reason },
          ], rows, { label: "Accounts ready now", sortBy: 2, down: true }),
          done > 0 && el("p", { class: "muted" }, `${plural(done, "more account")} already ${done === 1 ? "owns" : "own"} every step.`),
        ];
      }),
      section("Fix first", "At Risk and Watch accounts. Solve the problem before offering anything new (A29).", ["accounts"], (accounts) => {
        const rows = accounts.filter((a) => a.timing === "Fix first");
        if (!rows.length) return el("p", { class: "message" }, "No account needs fixing first.");
        return [
          el("p", { class: "strong" }, `${plural(rows.length, "account")}, with ${total(rows)} a month on hold.`),
          table([offer[0],
            { label: "Tier", cell: (a) => chip(a.tier), sort: (a) => a.tier },
            { label: "Score", num: true, cell: (a) => String(a.score), sort: (a) => a.score },
            { label: "Points lost on", cls: "wide", cell: (a) => a.rules.map((r) => r.rule).join("; ") },
            offer[1], { ...offer[2], label: "On hold a month" },
          ], rows, { label: "Accounts to fix first", sortBy: 2 }),
        ];
      }),
      groups,
    ];
  }

  function ladderChart(ladder, width) {
    const narrow = width < 600;
    const slot = narrow ? 50 : 40;
    const bar = 20;
    const left = narrow ? 0 : 190;
    const right = 66;
    const height = ladder.length * slot;
    const top = Math.max(...ladder.map((s) => s.yearly_per_rooftop));
    const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img",
      "aria-label": "Bar chart: " + ladder.map((s) => `${s.agent} ${money(s.yearly_per_rooftop)}`).join(", ") });
    ladder.forEach((step, index) => {
      const y = index * slot + (narrow ? 22 : (slot - bar) / 2);
      const length = (step.yearly_per_rooftop / top) * (width - left - right);
      const end = left + length;
      root.append(
        svg("text", narrow ? { x: 0, y: y - 6 } : { x: left - 12, y: y + bar / 2 + 4, "text-anchor": "end" }, `${index + 1}. ${step.agent}`),
        // Square at the baseline, rounded at the data end.
        svg("path", { class: "bar", d: `M${left},${y}H${end - 4}q4,0 4,4V${y + bar - 4}q0,4 -4,4H${left}Z` }),
        svg("text", { class: "value", x: end + 8, y: y + bar / 2 + 4 }, money(step.yearly_per_rooftop)));
    });
    root.addEventListener("pointermove", (event) => {
      const index = Math.floor((event.clientY - root.getBoundingClientRect().top) / slot);
      const step = ladder[index];
      if (!step) return hideTooltip();
      showTooltip(event.clientX, event.clientY, [step.agent, `Adds ${money(step.monthly_price)} per rooftop a month`,
        `${money(step.yearly_per_rooftop)} a year with all steps so far`]);
    });
    root.addEventListener("pointerleave", hideTooltip);
    return root;
  }

  // ---------- 6. recalls ----------

  /** honda, cr-v, santa fe become Honda, CR-V, Santa Fe */
  const vehicleName = (text) => text.split(" ").map((word) =>
    (word.includes("-") ? word.toUpperCase() : word[0].toUpperCase() + word.slice(1))).join(" ");

  function recallsView(make, model, year) {
    return [
      viewHead("Recalls", "Real recall campaigns from NHTSA, the US road safety agency."),
      section("Find a vehicle", null, ["recall_summary", "recalls", "meta"], (summary, campaigns, meta) =>
        recallPicker(summary, campaigns, meta, { make, model, year: Number(year) })),
      section("What open recall work could be worth", null, ["recall_value", "reference", "accounts"], recallValue),
    ];
  }

  function recallPicker(summary, campaigns, meta, wanted) {
    const unique = (rows, key) => [...new Set(rows.map((row) => row[key]))];
    const makes = unique(summary, "make").sort();
    const modelsOf = (make) => unique(summary.filter((r) => r.make === make), "model").sort();
    const yearsOf = (make, model) => unique(summary.filter((r) => r.make === make && r.model === model), "model_year").sort((a, b) => b - a);
    const keep = (list, value) => (list.includes(value) ? value : list[0]);
    const known = !wanted.make || summary.some((r) => r.make === wanted.make && r.model === wanted.model && r.model_year === wanted.year);

    const picked = { ...wanted };
    const controls = el("div", { class: "filters" });
    const results = el("div", { class: "body" });

    function draw(focusId) {
      picked.make = keep(makes, picked.make);
      picked.model = keep(modelsOf(picked.make), picked.model);
      picked.year = keep(yearsOf(picked.make, picked.model), picked.year);
      const change = (key, convert = (v) => v) => (value) => {
        picked[key] = convert(value);
        draw(`recall-${key}`);
        // Shareable link, without a new history entry for every choice.
        history.replaceState(null, "", "#/recalls/" + [picked.make, picked.model, picked.year].map(encodeURIComponent).join("/"));
      };
      controls.replaceChildren(
        select("recall-make", "Make", makes.map((v) => [v, vehicleName(v)]), picked.make, change("make")),
        select("recall-model", "Model", modelsOf(picked.make).map((v) => [v, vehicleName(v)]), picked.model, change("model")),
        select("recall-year", "Model year", yearsOf(picked.make, picked.model).map((v) => [v, String(v)]), picked.year, change("year", Number)));
      if (focusId) controls.querySelector("#" + focusId).focus();

      const found = campaigns.filter((c) => c.vehicles.some((v) =>
        v.make === picked.make && v.model === picked.model && v.model_year === picked.year));
      const name = `${picked.year} ${vehicleName(picked.make)} ${vehicleName(picked.model)}`;
      results.replaceChildren(
        el("p", { role: "status" }, el("span", { class: "strong" }, `${plural(found.length, "campaign")} for the ${name}. `),
          el("span", { class: "muted" }, `Source: NHTSA recalls API, retrieved ${longDate(meta.recall_retrieval_date)}.`)),
        el("div", { class: "campaigns" }, found.map((c) => el("article", { class: "panel campaign" },
          el("h3", null, c.component.replaceAll(":", ": ")),
          el("div", { class: "facts" }, el("span", null, `Reported ${longDate(c.report_date)}`), el("span", null, `Campaign ${c.campaign}`),
            c.park_it && el("span", null, chipBad("Do not drive")), c.park_outside && el("span", null, chipBad("Park outside"))),
          el("p", null, el("span", { class: "strong" }, "Problem: "), c.summary),
          el("p", null, el("span", { class: "strong" }, "Remedy: "), c.remedy)))));
    }

    draw();
    return [!known && el("p", { class: "message" }, "That vehicle is not in the download, so this is the closest match."), controls, results];
  }

  const chipBad = (word) => el("span", { class: "chip bad" }, word);

  function recallValue(value, reference, accounts) {
    const r = reference.recall;
    const rooftops = new Map(accounts.map((a) => [a.account_id, a.rooftop_count]));
    return [
      el("p", { class: "strong" }, `${value.label}, based on assumptions. Not a forecast.`),
      el("p", null, `${value.note} The result depends mostly on the ${percent(r.base_share)} assumption (A26), not on the NHTSA data.`),
      el("div", { class: "panel body" }, el("h3", null, "The full formula, for each rooftop"),
        el("ol", { class: "formula" },
          el("li", null, `Open vehicles = vehicles in the service base × ${percent(r.base_share)} affected by a recall (A26) `
            + `× share of the make's model years with a recall in the NHTSA data × ${percent(1 - r.repaired_share)} not yet repaired (100% minus ${percent(r.repaired_share)}, A8)`),
          el("li", null, `Recall labour = open vehicles × ${decimal(r.labour_hours)} hour (A24) × ${money(r.labour_rate)} an hour (A6)`),
          el("li", null, `Extra work = open vehicles × ${percent(r.addon_share)} that add customer-paid work (A25) × ${money(r.repair_spend)} (A7)`),
          el("li", null, "Value = recall labour + extra work, added up over the account's rooftops"))),
      table([
        { label: "Account", head: true, cls: "name-cell", cell: accountCell, sort: (a) => a.group_name },
        { label: "Rooftops", num: true, cell: (a) => number(rooftops.get(a.account_id)), sort: (a) => rooftops.get(a.account_id) },
        { label: "Open vehicles", num: true, cell: (a) => number(a.open_vehicles), sort: (a) => a.open_vehicles },
        { label: "Recall labour", num: true, cell: (a) => money(a.labour_value), sort: (a) => a.labour_value },
        { label: "Extra work", num: true, cell: (a) => money(a.addon_value), sort: (a) => a.addon_value },
        { label: "Illustrative value", num: true, cell: (a) => money(a.total_value), sort: (a) => a.total_value },
      ], value.accounts, { label: "Illustrative recall value per account", sortBy: 5, down: true }),
    ];
  }

  // ---------- 7. agent runs ----------

  const AGENT_WORK = {
    "Account review": ["Account Review", "Checks health, handoffs, usage and tickets, then writes questions for the general manager"],
    "Save plan": ["Save Plan", "Writes a 48-hour plan for each flagged account"],
    "Expansion case": ["Expansion Case", "Writes the case for the next agent at each account that is ready now"],
    "Monday brief": ["Monday Brief", "Picks the accounts, initiatives and decisions for the week"],
    "Investor update": ["Investor Update", "Writes the monthly revenue and retention summary"],
  };
  let runFilter = "";

  function runLink(run) {
    const slug = { "Account Review": "review", "Save Plan": "save-plan", "Expansion Case": "expansion" }[run.agent];
    if (slug) return `${accountHash(run.account_id)}/${slug}`;
    return run.agent === "Monday Brief" ? "#/monday/brief" : "#/monday/investors";
  }

  function runsView() {
    return [
      viewHead("Agent runs", "What each agent did, and the manual work it stands in for. Each agent is a set of written rules, not a live AI model."),
      section("Estimated manual hours covered", null, ["kpis", "agent_runs"], (kpis, runs) => [
        el("p", { class: "message" }, "These hours are estimates, not measurements. They are minutes per task (A22) × how often a person "
          + "would do the task each month (A23). Running an agent more often does not add hours."),
        table([
          { label: "Agent", head: true, cell: (t) => t.task },
          { label: "What it does", cls: "wide", cell: (t) => AGENT_WORK[t.task][1] },
          { label: "Documents in this run", num: true, cell: (t) => String(runs.filter((r) => r.agent === AGENT_WORK[t.task][0]).length) },
          { label: "Minutes per task", num: true, cell: (t) => number(t.minutes_each) },
          { label: "Times a month", num: true, cell: (t) => (Number.isInteger(t.times_per_month) ? number(t.times_per_month) : decimal(t.times_per_month)) },
          { label: "Hours a month", num: true, cell: (t) => decimal(t.hours) },
        ], kpis.hours_covered_tasks, { label: "Estimated hours by agent",
          foot: el("tfoot", null, el("tr", null, el("td", { colspan: "5" }, "Estimated total, added up before rounding"), el("td", { class: "num" }, decimal(kpis.hours_covered)))) }),
      ]),
      section("Run log", null, ["agent_runs"], (runs) => {
        const rows = el("div", { class: "body" });
        const draw = () => {
          const shown = runs.filter((r) => !runFilter || r.agent === runFilter);
          rows.replaceChildren(el("p", { class: "muted", role: "status" }, `Showing ${shown.length} of ${runs.length} runs.`), table([
            { label: "Run", head: true, cell: (r) => r.run_id },
            { label: "Agent", cell: (r) => r.agent },
            { label: "Account", cell: (r) => (r.account_id === "portfolio" ? "Whole portfolio" : el("a", { href: accountHash(r.account_id) }, r.account_id)) },
            { label: "As of", num: true, cell: (r) => shortDate(r.as_of_date) },
            { label: "Document", cell: (r) => el("a", { href: runLink(r), "aria-label": `View ${r.agent} for ${r.account_id}` }, "View") },
          ], shown, { label: "Run log" }));
        };
        draw();
        const names = [...new Set(runs.map((r) => r.agent))];
        return [el("div", { class: "filters" }, select("run-agent", "Agent", [["", "All"], ...names.map((n) => [n, n])], runFilter,
          (value) => { runFilter = value; draw(); })), rows];
      }),
    ];
  }

  // ---------- 8. assumptions and sources ----------

  function assumptionsView(target) {
    const body = el("div");
    fill(body, ["reference"], ({ documents }) => {
      const wanted = Object.entries({ assumptions: "assumptions", sources: "sources", playbook: "playbook" })
        .filter(([key]) => documents[key]);
      const panels = wanted.map(([key, label]) => el("article", { class: "doc", id: `doc-${key}`, tabindex: "-1", "aria-label": label },
        el("div", { class: "doc-bar" }, downloadLink(documents[key], label)), documentBody(documents[key].html)));
      const aim = panels.find((panel) => panel.id === `doc-${target}`);
      if (aim) {
        // Wait for the documents above it, so the page does not move afterwards.
        Promise.allSettled(wanted.map(([key]) => load(documents[key].html, "text")))
          .then(() => requestAnimationFrame(() => goToDocument(aim)));
      }
      return [el("div", { class: "facts" }, wanted.map(([key, label]) =>
        el("a", { href: `#/assumptions/${key}` }, `Go to ${label}`))), ...panels];
    });
    return [viewHead("Assumptions and sources", "Every threshold, price and benchmark, and where it came from."), body];
  }

  // ---------- links ----------

  const VIEWS = {
    monday: { title: "Monday", render: mondayView, valid: (a) => !a[0] || (a[0] in BRIEFS && a.length === 1) },
    accounts: { title: "Accounts", render: accountsView, valid: (a) => !a.length },
    account: { title: "Account", nav: "accounts", render: accountView, valid: (a) => a.length < 2 || (a[1] in ACCOUNT_DOCUMENTS && a.length === 2) },
    handoffs: { title: "Handoffs", render: handoffsView, valid: (a) => !a.length },
    expansion: { title: "Expansion", render: expansionView, valid: (a) => !a.length },
    recalls: { title: "Recalls", render: recallsView, valid: (a) => a.length === 0 || a.length === 3 },
    runs: { title: "Agent runs", render: runsView, valid: (a) => !a.length },
    assumptions: { title: "Assumptions and sources", render: assumptionsView,
      valid: (a) => !a.length || (a.length === 1 && ["assumptions", "sources", "playbook"].includes(a[0])) },
  };

  function goToMonday(message) {
    history.replaceState(null, "", "#/monday");
    show("monday", [], message);
  }

  function show(name, args, message) {
    const view = VIEWS[name];
    hideTooltip();
    document.title = `${view.title} | SaveDesk`;
    main.replaceChildren(...[message && el("p", { class: "message notice", role: "status" }, message), ...view.render(...args)].filter(Boolean));
    for (const link of document.querySelectorAll("#site-nav a")) {
      const active = link.dataset.view === (view.nav || name);
      if (active) {
        link.setAttribute("aria-current", "page");
        // Bring the active link into view on phones, without moving the page.
        const nav = link.parentElement;
        nav.scrollLeft = link.offsetLeft - nav.offsetLeft - 16;
      } else link.removeAttribute("aria-current");
    }
  }

  let firstView = true;
  function route() {
    const parts = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
    let name, args;
    try {
      [name = "monday", ...args] = parts.map(decodeURIComponent);
    } catch {
      name = null; // broken % code in the link
    }
    if (name && Object.hasOwn(VIEWS, name) && VIEWS[name].valid(args)) show(name, args);
    else goToMonday("That link does not match any view, so this is the Monday view.");

    if (!firstView && !focusAfterLoad) {
      window.scrollTo(0, 0);
      main.focus({ preventScroll: true });
    }
    firstView = false;
  }

  // ---------- start ----------

  document.getElementById("skip-link").addEventListener("click", (event) => {
    event.preventDefault(); // the address after # belongs to the views
    main.focus();
    main.scrollIntoView();
  });

  if (location.protocol === "file:") {
    main.replaceChildren(
      viewHead("This page needs the preview command", "You opened the file by double-clicking it. Browsers block saved data files in that mode."),
      el("div", { class: "panel body" },
        el("p", null, "1. Open a terminal in the folder above savedesk."),
        el("p", null, "2. Run: ", el("code", null, "python -m http.server 8000 --bind 127.0.0.1")),
        el("p", null, "3. Open the address it prints, then choose the savedesk folder.")));
    document.getElementById("site-nav").hidden = true;
    return;
  }

  data("meta").then((meta) => {
    document.getElementById("as-of").textContent = `As of ${longDate(meta.as_of_date)}`;
  }).catch((error) => {
    console.error(error);
    document.getElementById("as-of").textContent = "Date not available";
  });

  window.addEventListener("hashchange", route);
  route();
})();
