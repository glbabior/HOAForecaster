"""The look shared by the test catalogue and the test-run pages – one self-contained HTML file
each, the data inlined as JSON, light and dark, readable on a phone."""

from __future__ import annotations

import html
import json
from typing import Any

FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
    'family=Inter:wght@400;500;600&family=Spectral:wght@500&display=swap">\n'
)

CSS = """
:root {
  color-scheme: light dark;
  --ground: light-dark(#ffffff, #0d0e18);
  --raised: light-dark(#f4f5f8, #151728);
  --ink: light-dark(#14110f, #ecebf3);
  --muted: light-dark(#525a6a, #a7acbd);
  --rule: light-dark(#d5d9e1, #2b2f45);
  --accent: light-dark(#1d2bd8, #9ea6ff);
  --accent-soft: light-dark(#eceefd, #1c2046);
  --k-happy: light-dark(#257de0, #338ced);
  --k-sad: light-dark(#f47230, #e76624);
  --k-edge: light-dark(#00b894, #00a888);
  --k-security: light-dark(#f2a600, #d28e05);
  --bad: light-dark(#b42318, #ff8f85);
  --good: light-dark(#0b6e2a, #74d391);
  --serif: "Spectral", Georgia, "Times New Roman", serif;
  --sans: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --mono: ui-monospace, "Cascadia Mono", Consolas, Menlo, monospace;
}
:root[data-theme="light"] { color-scheme: light; }
:root[data-theme="dark"] { color-scheme: dark; }
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0; background: var(--ground); color: var(--ink);
  font: 16px/1.5 var(--sans); overflow-wrap: anywhere;
}
a { color: var(--accent); }
a, button, summary, input, select { touch-action: manipulation; }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; border-radius: 4px; }
.wrap { max-width: 1180px; margin: 0 auto; padding: 24px 20px 64px; }
h1, h2, h3 { font-family: var(--serif); font-weight: 500; line-height: 1.15; margin: 0; }
h1 { font-size: clamp(32px, 5.4vw, 52px); letter-spacing: -0.01em; max-width: 32ch; }
h2 { font-size: clamp(24px, 3.2vw, 32px); margin: 40px 0 12px; }
h3 { font-size: 20px; margin: 28px 0 6px; }
.lede { color: var(--muted); margin: 12px 0 0; max-width: 70ch; }
.mono { font-family: var(--mono); font-size: 14px; }
.muted { color: var(--muted); }
.layout { display: grid; grid-template-columns: 250px minmax(0, 1fr); gap: 36px; margin-top: 32px; }
@media (max-width: 880px) { .layout { grid-template-columns: minmax(0, 1fr); gap: 20px; } }
nav.side h2 { font-size: 20px; margin: 0 0 8px; }
@media (max-width: 880px) {
  nav.side {
    display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 0 12px;
  }
  nav.side > :not(a) { grid-column: 1 / -1; }
}
nav.side a {
  display: block; min-height: 44px; padding: 8px 10px; border-radius: 8px;
  text-decoration: none; color: var(--ink);
}
nav.side a:hover { background: var(--raised); }
nav.side a[aria-current="page"] { background: var(--accent-soft); color: var(--accent); }
nav.side .count { float: right; color: var(--muted); font-variant-numeric: tabular-nums; }
.bar { display: flex; height: 6px; margin-top: 6px; gap: 2px; }
.bar span { display: block; height: 100%; border-radius: 3px; min-width: 3px; }
.k-happy { background: var(--k-happy); }
.k-sad { background: var(--k-sad); }
.k-edge { background: var(--k-edge); }
.k-security { background: var(--k-security); }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 14px; color: var(--muted); }
.legend i {
  display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px;
}
.filters { display: flex; flex-wrap: wrap; gap: 10px; align-items: end; margin: 0 0 16px; }
.filters label { display: flex; flex-direction: column; font-size: 14px; color: var(--muted); }
.filters input, .filters select {
  font: inherit; font-size: 16px; min-height: 44px; padding: 8px 10px; color: var(--ink);
  background: var(--ground); border: 1px solid var(--rule); border-radius: 8px; max-width: 100%;
}
.filters label { max-width: 100%; }
.filters .search { flex: 1 1 260px; }
.filters .search input { width: 100%; }
button.link, a.button {
  font: inherit; min-height: 44px; padding: 8px 14px; border-radius: 999px; cursor: pointer;
  border: 1px solid var(--accent); background: transparent; color: var(--accent);
  text-decoration: none; display: inline-flex; align-items: center;
}
.tag {
  display: inline-block; font-size: 13px; line-height: 1.6; padding: 0 8px;
  border: 1px solid var(--rule); border-radius: 999px; color: var(--muted); white-space: nowrap;
}
.tag i { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 5px; }
.tag.todo { border-style: dashed; }
.tag.bad { color: var(--bad); border-color: currentColor; }
.tag.good { color: var(--good); border-color: currentColor; }
details.row { border-top: 1px solid var(--rule); }
details.row:last-of-type { border-bottom: 1px solid var(--rule); }
details.row > summary {
  list-style: none; cursor: pointer; min-height: 44px; padding: 10px 4px 10px 28px;
  position: relative;
}
details.row > summary::-webkit-details-marker { display: none; }
details.row > summary::before {
  content: ""; position: absolute; left: 8px; top: 18px; width: 7px; height: 7px;
  border-right: 2px solid var(--muted); border-bottom: 2px solid var(--muted);
  transform: rotate(-45deg); transition: transform 0.15s;
}
details.row[open] > summary::before { transform: rotate(45deg); }
details.row > summary:hover { background: var(--raised); }
.title-line { display: block; }
.meta { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
.body { padding: 4px 4px 18px 28px; }
.body dl { display: grid; grid-template-columns: 150px minmax(0, 1fr); gap: 6px 16px; margin: 0; }
.body dt { color: var(--muted); }
.body dd { margin: 0; white-space: pre-wrap; }
@media (max-width: 600px) {
  .wrap { padding: 16px 14px 48px; }
  .body { padding-left: 4px; }
  .body dl { grid-template-columns: minmax(0, 1fr); gap: 2px; }
  .body dd { margin-bottom: 8px; }
}
table.plain { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
table.plain th, table.plain td {
  text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--rule); vertical-align: top;
}
table.plain th { font-weight: 600; }
table.plain th, table.plain td { overflow-wrap: normal; }
table.plain td .mono { overflow-wrap: anywhere; }
table.plain .num, table.plain .nowrap { white-space: nowrap; }
table.plain td.num, table.plain th.num { text-align: right; }
@media (max-width: 600px) {
  table.plain thead { display: none; }
  table.plain, table.plain tbody, table.plain tr, table.plain td { display: block; width: 100%; }
  table.plain tr { border-bottom: 1px solid var(--rule); padding: 8px 0; }
  table.plain td { border: 0; padding: 2px 0; text-align: left; }
  table.plain td.num { text-align: left; }
  table.plain td[data-label]::before { content: attr(data-label) " – "; color: var(--muted); }
}
.note { color: var(--muted); font-size: 14px; }
.empty { padding: 16px 0; color: var(--muted); }
"""


def embed(data: Any) -> str:
    """JSON safe inside a <script> element – no `<` survives, so nothing can close it."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def page(
    *,
    title: str,
    search: str,
    head: str,
    body: str,
    data: Any,
    script: str,
    css: str = "",
    fonts: bool = True,
) -> str:
    """The whole document – `head` and `body` are trusted markup made by the tools; every value
    from the data reaches the page through `data`, inserted by the script with textContent.
    Without `fonts` the page asks for nothing from the network – the system's fonts only."""
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{html.escape(title)}</title>\n"
        f'<meta name="claude:search" content="{html.escape(search)}">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        f"{FONTS if fonts else ''}<style>{CSS}{css}</style>\n{head}</head>\n<body>\n{body}\n"
        f'<script type="application/json" id="data">{embed(data)}</script>\n'
        f"<script>\n{{\n{script}\n}}\n</script>\n</body>\n</html>\n"
    )
