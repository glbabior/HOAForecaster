// The test catalogue's page – inlined by tools/catalogue.py. Every value from the data is
// inserted as text (el() makes text nodes), never as markup.
const D = JSON.parse(document.getElementById("data").textContent);
const KINDS = ["happy", "sad", "edge", "security"];
const KIND_LABEL = {
  happy: "Happy path",
  sad: "Sad path",
  edge: "Edge case",
  security: "Security",
};
const ORACLE_LABEL = {
  hand: "Worked out by hand from the spec",
  spreadsheet: "Recalculated by LibreOffice or Excel",
  engine: "Compared with the engine's own output",
  rule: "Checks a behaviour or property – no expected figures",
};
const NEED_LABEL = { libreoffice: "LibreOffice", excel: "Excel", private: "Private data set" };
const LIMIT = 300;

const slug = (id) => String(id).replace(/\./g, "-");
const sections = D.sections;
const sectionBySlug = new Map(sections.map((s) => [slug(s.id), s]));
const sectionById = new Map(sections.map((s) => [s.id, s]));
const areaById = new Map(D.areas.map((a) => [a.id, a]));

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    node.setAttribute(k, v === true ? "" : String(v));
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    node.append(typeof kid === "string" || typeof kid === "number" ? String(kid) : kid);
  }
  return node;
}

const str = (v) => (typeof v === "string" ? v : "");
const plural = (n, one, many) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

const tests = D.tests.map((t) => {
  const e = t.entry && typeof t.entry === "object" ? t.entry : null;
  const kind = e && KINDS.includes(e.kind) ? e.kind : null;
  const spec = e && Array.isArray(e.spec) ? e.spec.filter((s) => typeof s === "string") : [];
  const hay = [t.key, t.name, t.doc, e && e.description, e && e.expected, e && e.notes]
    .map(str)
    .join("\n")
    .toLowerCase();
  return { ...t, e, kind, spec, hay };
});

// ------------------------------------------------------------------ filters

const state = { q: "", kind: "", area: "", need: "", oracle: "" };

function select(name, label, options) {
  const s = el("select", { name }, el("option", { value: "" }, "Any"));
  for (const [value, text] of options) s.append(el("option", { value }, text));
  s.addEventListener("change", () => {
    state[name] = s.value;
    changed();
  });
  return el("label", {}, label, s);
}

function buildFilters() {
  const box = document.getElementById("filters");
  const input = el("input", {
    type: "search",
    name: "q",
    placeholder: "Names, descriptions, expected results",
    autocomplete: "off",
  });
  let timer = 0;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      state.q = input.value.trim().toLowerCase();
      changed();
    }, 150);
  });
  box.append(
    el("label", { class: "search" }, "Search", input),
    select("kind", "Kind", [
      ...KINDS.map((k) => [k, KIND_LABEL[k]]),
      ["none", "Not yet described"],
    ]),
    select(
      "area",
      "Area",
      D.areas.map((a) => [a.id, a.title]),
    ),
    select(
      "need",
      "Needs",
      Object.entries(NEED_LABEL).concat([["nothing", "Nothing outside the repository"]]),
    ),
    select("oracle", "Expected figures", Object.entries(ORACLE_LABEL)),
  );
}

const filtering = () => Object.values(state).some(Boolean);

function passes(t) {
  if (state.q && !state.q.split(/\s+/).every((w) => t.hay.includes(w))) return false;
  if (state.kind === "none" ? t.e : state.kind && t.kind !== state.kind) return false;
  if (state.area && t.area !== state.area) return false;
  if (state.need === "nothing" ? Object.keys(t.needs).length : state.need && !t.needs[state.need])
    return false;
  if (state.oracle && (!t.e || t.e.oracle !== state.oracle)) return false;
  return true;
}

function changed() {
  if (route().type === "overview" && filtering()) location.hash = "#all";
  else render();
}

// ------------------------------------------------------------------ routing

function route() {
  let h = "";
  try {
    h = decodeURIComponent(location.hash.replace(/^#/, ""));
  } catch {
    return { type: "overview" }; // a broken escape such as #%E0
  }
  if (!/^[a-z0-9-]*$/.test(h) || h === "" || h === "overview") return { type: "overview" };
  if (h === "all") return { type: "all" };
  if (h === "undescribed") return { type: "undescribed" };
  if (h === "nospec") return { type: "nospec" };
  if (areaById.has(h)) return { type: "area", area: areaById.get(h) };
  if (h.startsWith("spec-")) {
    const rest = h.slice(5);
    if (sectionBySlug.has(rest)) return { type: "spec", section: sectionBySlug.get(rest) };
    const m = rest.match(/^(.+)-(happy|sad|edge|security)$/);
    if (m && sectionBySlug.has(m[1]))
      return { type: "spec", section: sectionBySlug.get(m[1]), kind: m[2] };
  }
  return { type: "overview" };
}

// ------------------------------------------------------------------ pieces

function kindTag(t) {
  if (!t.e) return el("span", { class: "tag todo" }, "Not yet described");
  if (!t.kind) return el("span", { class: "tag bad" }, "Kind missing");
  return el("span", { class: "tag" }, el("i", { class: `k-${t.kind}` }), KIND_LABEL[t.kind]);
}

function sectionLabel(id) {
  const s = sectionById.get(id);
  return s ? `${s.id} ${s.title}` : `${id} (not a section)`;
}

function sourceLink(t) {
  if (!D.repo || !D.commit || !/^https:\/\/github\.com\//.test(D.repo)) return null;
  const path = t.file.split("/").map(encodeURIComponent).join("/");
  const href = `${D.repo}/blob/${encodeURIComponent(D.commit)}/${path}#L${Number(t.line) || 1}`;
  return el("a", { href }, `${t.file}, line ${t.line}`);
}

function body(t) {
  const dl = el("dl");
  const row = (label, ...value) => dl.append(el("dt", {}, label), el("dd", {}, ...value));
  row("Test", el("span", { class: "mono" }, t.name));
  if (t.e) {
    if (str(t.e.description)) row("What it checks", t.e.description);
    row("Expected result", str(t.e.expected) || "Not given");
    row("Kind", t.kind ? KIND_LABEL[t.kind] : `Not a known kind (${String(t.e.kind)})`);
    if (t.spec.length) {
      const links = t.spec.map((id, i) => [
        i ? ", " : "",
        sectionById.has(id)
          ? el("a", { href: `#spec-${slug(id)}` }, sectionLabel(id))
          : sectionLabel(id),
      ]);
      row("Spec sections", links);
    } else row("Spec sections", "None cited");
    row(
      "Expected figures",
      ORACLE_LABEL[t.e.oracle] || `Not a known source (${String(t.e.oracle)})`,
    );
  } else {
    row("Description", "Not yet described – no entry in tests/catalogue.");
  }
  const needs = Object.entries(t.needs).map(([n, count]) =>
    t.cases > 1 && count < t.cases
      ? `${NEED_LABEL[n] || n} (${count} of ${t.cases} cases)`
      : NEED_LABEL[n] || n,
  );
  row("Needs", needs.length ? needs.join(", ") : "Nothing outside the repository");
  if (t.e && str(t.e.notes)) row("Notes", t.e.notes);
  if (t.doc) row("Docstring", t.doc);
  if (t.cases > 1) row("Runs as", plural(t.cases, "case", "cases"));
  const link = sourceLink(t);
  row("Source", link || `${t.file}, line ${t.line}`);
  return el("div", { class: "body" }, dl);
}

function testRow(t, showArea) {
  const meta = el("span", { class: "meta" }, kindTag(t));
  if (showArea)
    meta.append(el("span", { class: "tag" }, (areaById.get(t.area) || {}).title || t.area));
  for (const n of Object.keys(t.needs))
    meta.append(el("span", { class: "tag" }, NEED_LABEL[n] || n));
  for (const id of t.spec) meta.append(el("span", { class: "tag" }, `§ ${id}`));
  const title = t.e && str(t.e.description) ? t.e.description : t.name;
  const summary = el(
    "summary",
    {},
    el("span", { class: t.e ? "title-line" : "title-line mono" }, title),
    meta,
  );
  const details = el("details", { class: "row" }, summary);
  details.addEventListener("toggle", () => {
    if (details.open && details.children.length === 1) details.append(body(t));
  });
  return details;
}

function bar(list) {
  const counts = KINDS.map((k) => list.filter((t) => t.kind === k).length);
  const total = counts.reduce((a, b) => a + b, 0);
  const b = el("span", { class: "bar", "aria-hidden": "true" });
  KINDS.forEach((k, i) => {
    if (counts[i]) b.append(el("span", { class: `k-${k}`, style: `flex:${counts[i]}` }));
  });
  if (!total) b.append(el("span", { style: "flex:1;background:var(--rule)" }));
  return b;
}

function legend() {
  return el(
    "div",
    { class: "legend" },
    KINDS.map((k) => el("span", {}, el("i", { class: `k-${k}` }), KIND_LABEL[k])),
  );
}

// ------------------------------------------------------------------ navigation

function buildNav() {
  const nav = document.getElementById("nav");
  const link = (hash, label, list, withBar) => {
    const a = el(
      "a",
      { href: `#${hash}`, "data-hash": hash },
      el("span", { class: "count" }, list.length.toLocaleString("en-US")),
      label,
    );
    if (withBar) {
      const counts = KINDS.map((k) => `${list.filter((t) => t.kind === k).length} ${k}`);
      a.setAttribute("aria-label", `${label}, ${list.length} tests: ${counts.join(", ")}`);
      a.append(bar(list));
    }
    return a;
  };
  nav.append(el("h2", {}, "Areas"));
  nav.append(link("overview", "Coverage by section", tests, false));
  nav.append(link("all", "All tests", tests, false));
  for (const a of D.areas) {
    const list = tests.filter((t) => t.area === a.id);
    if (list.length) nav.append(link(a.id, a.title, list, true));
  }
  const todo = tests.filter((t) => !t.e);
  nav.append(link("undescribed", "Not yet described", todo, false));
  nav.append(el("p", { class: "note" }, "Bars: ", legend()));
}

function markNav() {
  const r = route();
  const current =
    r.type === "area"
      ? r.area.id
      : r.type === "spec"
        ? ""
        : r.type === "overview"
          ? "overview"
          : r.type;
  for (const a of document.querySelectorAll("#nav a")) {
    if (a.dataset.hash === current) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
}

// ------------------------------------------------------------------ views

function overview(view) {
  const counts = new Map(sections.map((s) => [s.id, Object.fromEntries(KINDS.map((k) => [k, 0]))]));
  const totals = new Map(sections.map((s) => [s.id, 0]));
  for (const t of tests) {
    if (!t.kind) continue;
    for (const id of new Set(t.spec)) {
      if (!counts.has(id)) continue;
      counts.get(id)[t.kind] += 1;
      totals.set(id, totals.get(id) + 1);
    }
  }
  view.append(
    el("h2", {}, "Coverage by spec section"),
    el(
      "p",
      { class: "note" },
      "Each number counts the described tests of that kind that cite the section; choose one to " +
        "list them. A dashed cell is a gap – no test of that kind cites the section.",
    ),
    legend(),
  );
  const grid = el("div", {
    class: "grid",
    role: "table",
    "aria-label": "Tests by section and kind",
  });
  grid.append(
    el(
      "div",
      { class: "gr head", role: "row" },
      el("span", { class: "gh", role: "columnheader" }, "Section"),
      KINDS.map((k) =>
        el(
          "span",
          { class: "gh", role: "columnheader" },
          el("i", {
            class: `k-${k}`,
            style: "display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:4px",
          }),
          KIND_LABEL[k].split(" ")[0],
        ),
      ),
      el("span", { class: "gh", role: "columnheader" }, "All"),
    ),
  );
  for (const s of sections) {
    const c = counts.get(s.id);
    const total = totals.get(s.id);
    const row = el("div", { class: total ? "gr" : "gr untested", role: "row" });
    row.append(
      el(
        "span",
        { class: `sec l${s.level}`, role: "rowheader" },
        el("a", { href: `#spec-${slug(s.id)}` }, el("span", { class: "num" }, s.id), s.title),
      ),
    );
    for (const k of KINDS) {
      const label = `${KIND_LABEL[k]} tests citing ${s.id}`;
      row.append(
        c[k]
          ? el(
              "a",
              {
                class: "cell",
                role: "cell",
                href: `#spec-${slug(s.id)}-${k}`,
                "aria-label": `${c[k]} ${label}`,
              },
              String(c[k]),
              el("span", { class: "lbl" }, k),
            )
          : el(
              "span",
              { class: "cell gap", role: "cell", "aria-label": `No ${label} – a gap` },
              "gap",
              el("span", { class: "lbl" }, k),
            ),
      );
    }
    row.append(
      total
        ? el(
            "a",
            {
              class: "cell",
              role: "cell",
              href: `#spec-${slug(s.id)}`,
              "aria-label": `${total} tests citing ${s.id}`,
            },
            String(total),
            el("span", { class: "lbl" }, "all"),
          )
        : el(
            "span",
            { class: "cell zero", role: "cell" },
            "0",
            el("span", { class: "lbl" }, "all"),
          ),
    );
    grid.append(row);
  }
  const nospec = tests.filter((t) => t.e && !t.spec.length).length;
  const todo = tests.filter((t) => !t.e).length;
  for (const [hash, label, n] of [
    ["nospec", "Described, no section cited", nospec],
    ["undescribed", "Not yet described", todo],
  ]) {
    grid.append(
      el(
        "div",
        { class: "gr", role: "row" },
        el("span", { class: "sec l2", role: "rowheader" }, el("a", { href: `#${hash}` }, label)),
        KINDS.map(() => el("span", { role: "cell" })),
        n
          ? el(
              "a",
              { class: "cell", role: "cell", href: `#${hash}` },
              String(n),
              el("span", { class: "lbl" }, "all"),
            )
          : el("span", { class: "cell zero", role: "cell" }, "0"),
      ),
    );
  }
  view.append(grid);
}

function list(view, r) {
  let title = "All tests";
  let pool = tests;
  let intro = null;
  if (r.type === "area") {
    title = r.area.title;
    pool = tests.filter((t) => t.area === r.area.id);
    intro = `Tests in ${r.area.path}.`;
  } else if (r.type === "spec") {
    title =
      `${r.section.id} ${r.section.title}` +
      (r.kind ? ` – ${KIND_LABEL[r.kind].toLowerCase()}` : "");
    pool = tests.filter((t) => t.spec.includes(r.section.id) && (!r.kind || t.kind === r.kind));
    intro = "Described tests that cite this section of the requirements.";
  } else if (r.type === "undescribed") {
    title = "Not yet described";
    pool = tests.filter((t) => !t.e);
    intro = "Tests with no entry in tests/catalogue yet.";
  } else if (r.type === "nospec") {
    title = "Described, no section cited";
    pool = tests.filter((t) => t.e && !t.spec.length);
  }
  const shown = pool.filter(passes);
  view.append(el("h2", {}, title));
  const todo = shown.filter((t) => !t.e).length;
  view.append(
    el(
      "p",
      { class: "note" },
      intro ? `${intro} ` : "",
      filtering()
        ? `${shown.length.toLocaleString("en-US")} of ${plural(pool.length, "test", "tests")} match the filters.`
        : plural(pool.length, "test", "tests") + ".",
      todo && r.type !== "undescribed" ? ` ${todo.toLocaleString("en-US")} not yet described.` : "",
    ),
  );
  if (!shown.length) {
    view.append(el("p", { class: "empty" }, "No tests match."));
    return;
  }
  const capped = shown.slice(0, LIMIT);
  const groupBy =
    r.type === "area" ? (t) => t.file : (t) => (areaById.get(t.area) || {}).title || t.area;
  let group = null;
  let box = null;
  for (const t of capped) {
    const g = groupBy(t);
    if (g !== group) {
      group = g;
      box = el(
        "section",
        { class: "group" },
        el("h3", { class: r.type === "area" ? "mono" : "" }, g),
      );
      view.append(box);
    }
    box.append(testRow(t, r.type !== "area"));
  }
  if (shown.length > LIMIT)
    view.append(
      el(
        "p",
        { class: "note" },
        `Showing the first ${LIMIT} of ${shown.length.toLocaleString("en-US")} – choose an area or a section, or narrow the search.`,
      ),
    );
}

function render() {
  const view = document.getElementById("view");
  view.replaceChildren();
  const r = route();
  markNav();
  if (r.type === "overview") overview(view);
  else list(view, r);
}

buildFilters();
buildNav();
render();
addEventListener("hashchange", () => {
  render();
  scrollTo(0, 0);
});
