// The test-run log's page – inlined by tools/run_report.py. Every value from the data is inserted
// as text (el() makes text nodes), never as markup.
const D = JSON.parse(document.getElementById("data").textContent);
const SVG = "http://www.w3.org/2000/svg";

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    node.setAttribute(k, String(v));
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    node.append(typeof kid === "string" || typeof kid === "number" ? String(kid) : kid);
  }
  return node;
}

function svg(tag, attrs, ...kids) {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, String(v));
  for (const kid of kids) node.append(kid);
  return node;
}

const SUITE = { python: "Python", web: "Screens" };
const suiteName = (s) => SUITE[s] || String(s || "unknown");
const short = (sha) => (typeof sha === "string" && sha ? sha.slice(0, 7) : "no commit");
const n = (v) => (typeof v === "number" ? v : 0);

function when(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return d.toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function tick(s) {
  if (s === 0) return "0";
  if (s >= 60 && s % 60 === 0) return `${s / 60} min`;
  return seconds(s);
}

function seconds(s) {
  if (typeof s !== "number") return "–";
  if (s < 1) return `${Math.round(s * 1000)} ms`;
  if (s < 60) return `${s.toFixed(1)} s`;
  return `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`;
}

function countsText(c) {
  const parts = [`${n(c.passed)} passed`];
  if (n(c.failed)) parts.push(`${n(c.failed)} failed`);
  if (n(c.errors)) parts.push(`${n(c.errors)} errors`);
  if (n(c.skipped)) parts.push(`${n(c.skipped)} skipped`);
  if (n(c.xfail)) parts.push(`${n(c.xfail)} expected failures`);
  if (n(c.xpassed)) parts.push(`${n(c.xpassed)} unexpected passes`);
  return parts.join(" · ");
}

const view = document.getElementById("view");

function section(id, title, intro) {
  const s = el("section", { id }, el("h2", {}, title));
  if (intro) s.append(el("p", { class: "note" }, intro));
  view.append(s);
  return s;
}

function table(headers, rows) {
  const t = el(
    "table",
    { class: "plain" },
    el(
      "thead",
      {},
      el(
        "tr",
        {},
        headers.map(([h, num]) => el("th", { class: num ? "num" : null }, h)),
      ),
    ),
  );
  const body = el("tbody");
  for (const r of rows)
    body.append(
      el(
        "tr",
        {},
        r.map((cell, i) =>
          el(
            "td",
            { class: headers[i][1] ? "num" : null, "data-label": i ? headers[i][0] : null },
            cell,
          ),
        ),
      ),
    );
  t.append(body);
  return t;
}

// ------------------------------------------------------------------ contents

view.append(
  el(
    "nav",
    { class: "legend", "aria-label": "On this page", style: "margin-top:24px;font-size:16px" },
    [
      ["#durations", "Duration over time"],
      ["#runs", "Runs"],
      ["#failing", "Failure rate"],
      ["#flaky", "Flaky tests"],
      ["#slowest", "Slowest tests"],
    ].map(([href, label]) => el("a", { href, class: "button" }, label)),
  ),
);

// ------------------------------------------------------------------ duration over time

function chart(suite, points) {
  const W = 560;
  const H = 220;
  const left = 56;
  const bottom = 28;
  const top = 12;
  const max = Math.max(...points.map((p) => p.duration), 1);
  const step =
    [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600].find((s) => max / s <= 4) || 3600;
  const ceil = Math.ceil(max / step) * step;
  const y = (v) => top + (H - top - bottom) * (1 - v / ceil);
  const box = svg("svg", {
    viewBox: `0 0 ${W} ${H}`,
    role: "img",
    "aria-label": `${suiteName(suite)} suite: total duration of its last ${points.length} runs`,
  });
  for (let v = 0; v <= ceil; v += step) {
    box.append(svg("line", { class: "grid-line", x1: left, x2: W, y1: y(v), y2: y(v) }));
    box.append(
      svg("text", { class: "axis", x: left - 6, y: y(v) + 4, "text-anchor": "end" }, tick(v)),
    );
  }
  const slot = (W - left) / points.length;
  const width = Math.max(2, Math.min(18, slot - 2));
  points.forEach((p, i) => {
    const x = left + i * slot + (slot - width) / 2;
    const g = svg("g", {});
    g.append(svg("title", {}, `${when(p.started)} – ${seconds(p.duration)}, ${short(p.commit)}`));
    g.append(
      svg("rect", {
        class: "hit",
        x: left + i * slot,
        y: top,
        width: slot,
        height: H - top - bottom,
      }),
    );
    const h = Math.max(1, y(0) - y(p.duration));
    g.append(
      svg("rect", { class: "mark", x, y: y(0) - h, width, height: h, rx: Math.min(2, width / 2) }),
    );
    box.append(g);
  });
  if (points.length) {
    box.append(svg("text", { class: "axis", x: left, y: H - 8 }, when(points[0].started)));
    box.append(
      svg(
        "text",
        { class: "axis", x: W, y: H - 8, "text-anchor": "end" },
        when(points[points.length - 1].started),
      ),
    );
  }
  return el(
    "figure",
    { class: "chart", style: "margin:0" },
    el("h3", { style: "margin-top:0" }, `${suiteName(suite)} suite`),
    box,
  );
}

{
  const s = section(
    "durations",
    "Duration over time",
    "Each bar is one run's total duration, oldest on the left – the last 60 runs of each suite. " +
      "A run of only part of a suite is shorter, so compare runs of the same command.",
  );
  const box = el("div", { class: "charts" });
  for (const suite of ["python", "web"]) {
    const points = D.timeline.filter((p) => p.suite === suite).slice(-60);
    if (points.length) box.append(chart(suite, points));
  }
  if (!box.children.length) s.append(el("p", { class: "empty" }, "No runs yet."));
  s.append(box);
}

// ------------------------------------------------------------------ runs

{
  const s = section(
    "runs",
    "Runs",
    D.total_runs > D.shown_runs
      ? `The newest ${D.shown_runs} of ${D.total_runs} runs; the figures below use them all.`
      : "Newest first. Open a run to see its failures.",
  );
  if (!D.runs.length) s.append(el("p", { class: "empty" }, "No runs yet."));
  for (const r of D.runs) {
    const c = r.counts || {};
    const bad = n(c.failed) + n(c.errors);
    const meta = el(
      "span",
      { class: "meta" },
      el("span", { class: "tag" }, suiteName(r.suite)),
      el("span", { class: "tag mono" }, short(r.commit)),
      r.dirty === false
        ? el("span", { class: "tag" }, "Clean")
        : el("span", { class: "tag" }, r.dirty ? "Uncommitted changes" : "Tree unknown"),
      r.private_set ? el("span", { class: "tag" }, "Private set") : null,
      el("span", { class: bad ? "tag bad" : "tag good" }, bad ? `${bad} failing` : "All passed"),
      el("span", { class: "tag" }, seconds(r.duration)),
    );
    const details = el(
      "details",
      { class: "row" },
      el(
        "summary",
        {},
        el("span", { class: "title-line" }, `${when(r.started)} – ${countsText(c)}`),
        meta,
      ),
    );
    const body = el("div", { class: "body" });
    if (r.failures.length) {
      body.append(
        el(
          "ul",
          { class: "failures" },
          r.failures.map((f) =>
            el(
              "li",
              {},
              el("span", { class: "mono" }, f.key),
              f.outcome === "error" ? " (error)" : "",
              f.message ? el("div", { class: "note" }, f.message) : null,
            ),
          ),
        ),
      );
    } else body.append(el("p", { class: "note" }, "No failures."));
    const dl = el("dl", { style: "margin-top:12px" });
    const row = (k, v) => dl.append(el("dt", {}, k), el("dd", {}, v));
    row("Command arguments", Array.isArray(r.args) && r.args.length ? r.args.join(" ") : "none");
    row("Branch", r.branch || "unknown");
    row("Commit", r.commit || "unknown");
    row("Log file", r.file);
    body.append(dl);
    details.append(body);
    s.append(details);
  }
}

// ------------------------------------------------------------------ failure rate

{
  const s = section(
    "failing",
    "Failure rate",
    "Every test that failed or errored at least once, by the share of its runs that failed " +
      "(skipped runs not counted).",
  );
  if (!D.failing.length) s.append(el("p", { class: "empty" }, "No test has failed."));
  else
    s.append(
      table(
        [["Test"], ["Suite"], ["Failed", true], ["Rate", true], ["Last failed"], ["Last message"]],
        D.failing.map((f) => [
          el("span", { class: "mono" }, f.key),
          suiteName(f.suite),
          `${f.failed} of ${f.runs}`,
          `${Math.round(f.rate * 100)}%`,
          f.last_failed ? when(f.last_failed) : "–",
          f.last_message || "–",
        ]),
      ),
    );
}

// ------------------------------------------------------------------ flaky

{
  const s = section(
    "flaky",
    "Flaky tests",
    "A test that both passed and failed on the same commit with a clean working tree – the code " +
      "did not change, so the test or its surroundings did.",
  );
  if (!D.flaky.length) s.append(el("p", { class: "empty" }, "None found."));
  else
    s.append(
      table(
        [["Test"], ["Commit"], ["Passed", true], ["Failed", true]],
        D.flaky.map((f) => [
          el("span", { class: "mono" }, f.key),
          short(f.commit),
          String(f.passed),
          String(f.failed),
        ]),
      ),
    );
}

// ------------------------------------------------------------------ slowest

{
  const s = section("slowest", "Slowest tests", "Mean duration over the runs where it ran.");
  if (!D.slowest.length) s.append(el("p", { class: "empty" }, "No durations yet."));
  else
    s.append(
      table(
        [["Test"], ["Suite"], ["Mean", true], ["Longest", true], ["Runs", true]],
        D.slowest.map((t) => [
          el("span", { class: "mono" }, t.key),
          suiteName(t.suite),
          seconds(t.mean),
          seconds(t.max),
          String(t.runs),
        ]),
      ),
    );
}
