# Algebra 1 Theorem Visualization — Agent Guide

A static, dark-themed visualization of the Algebra 1 course (PDFs in this
directory): nested condition boxes, theorem cards with German summaries, proof
dependency edges, and click-to-open statement+proof rendered as MathML.

**Live at https://bergschaf.github.io/algebra1-visualization/** — GitHub repo
`Bergschaf/algebra1-visualization` (branch `main`, Pages serves the repo root;
`build.py` writes an `index.html` copy for this). The repo is git-initialized
here; PDFs, `*.bak`, `err.log` and `__pycache__/` are gitignored.

**Main deliverable: `algebra1_nested.html`** — fully self-contained, no server,
no force simulation, no canvas. Pure DOM + SVG.

## Architecture

```
theorems_v2.json          single source of truth (data model below)
render_math.py            build-time math rendering: LaTeX → Typst → MathML
  → rendered_math.json    {sum, proof, stmt} → {theorem_id: HTML string}
  → typst_math.css        Typst's MathML support CSS (optional, not inlined)
app_template_nested.html  the app template (source of truth for UI code)
build.py                  injects DATA, RENDERED, stats into the template
  → algebra1_nested.html  the built, self-contained file
algebra1_theoreme.html    OLD Cytoscape version (kept for reference, do not edit)
app_template.html         OLD template (superseded)
```

**Never edit `algebra1_nested.html` directly.** Edit data + template, then
rebuild:

```bash
python3 render_math.py                       # only needed if theorems_v2.json changed
python3 build.py app_template_nested.html algebra1_nested.html
```

Both are idempotent and deterministic. Template placeholders: `__DATA__`,
`__RENDERED__`, `__STATS__` (Temml/Cytoscape placeholders are optional legacy).

## Data model (`theorems_v2.json`)

- `results[]`: `{id, name, summary, latex, proof, proved, assumes[], cluster,
  family, note, diagram}` — one entry per theorem/lemma/korollar.
  - `id` like `"Satz 2.9"` (displayed, used as edge endpoint key).
  - `summary`: German, ≤60 chars, shown on the card; may mix prose and `$…$`
    math. Falls back to `name`, then `id`.
  - `name`: only for named theorems ("Homomorphiesatz"); shown bold next to id.
  - `latex`/`proof`: LaTeX source, used only as fallback when no rendered HTML.
  - `assumes[]`: condition tags (e.g. `"Untergruppe"`) shown as clickable chips.
  - `diagram`: optional chain schema (see "Diagram format").
- `defs[]`: `{id, name, defines, latex, cluster, family}` — definition chips.
- `clusters[]`: `{id, title, family, parent}` — condition boxes.
  `parent` builds the containment tree (inner box = stronger condition, e.g.
  euklidisch ⊂ HIR ⊂ faktoriell ⊂ nullteilerfrei ⊂ ringe-ideale).
- `edges[]`: `{from, to, evidence}` — proof dependency; `from` uses `to`.
  Evidence is a quote from the notes; `depRow()` in the template strips a
  leading `Beweis:`/`Beweis (x):` prefix and only adds `„…“` if absent.
- `hierarchy[]`: `{from, to, via, label}` — the thick implication arrows
  between condition boxes (anchored to `.boxtitle` spans).

### Diagram format (for equivalence/implication theorems)

Array of rows; each row is an array of `{n:'label'}` nodes and
`{a:'iff'|'imp'|'rev'|'and'|'or', l?:'label'}` arrows. Rendered by
`schemaHtml()` in the detail panel only (never in the main view).

## Math rendering pipeline (`render_math.py`)

Renders three views — `sum` (card summaries), `stmt` (statement), `proof` —
by splitting each string into prose + `$…$` math runs, converting math via
`tex2typst`, compiling once with `typst compile --format html --features html`
(typst 0.15 emits **MathML Core**, not SVG), then extracting `<math>` fragments
by `⟦M<i>⟧` markers. Target: 0 fallbacks (fallback = raw escaped text).

Hard-won gotchas — do not "fix" these blindly:

- tex2typst enters a letter-spaced "prose mode" on any backslash-less
  multi-letter word. `\xrightarrow`/`\xhookrightarrow` must be substituted
  **post**-tex2typst (`-->^p`, `arrow.r.hook^i`).
- Trailing `.` must be stripped before tex2typst.
- Unicode sub/superscripts must be braced `_{}` / `^{}`.
- `\begin{cases}` is protected via `(CASES<i>)` placeholders, then converted
  to Typst `cases(a & b, c & d)`.
- Math runs are split at `⟺⟹⟸⟷` (ARROW_SPLIT) so `<math>` elements can wrap.
- Manual data-level fixes live in the JSON: `\ss`→ß, `\hat{ }`→`\hat{\square}`,
  `\widehat{=}`→`\widehat{\equal}`.
- If conversion fails, `render_math.py` reports a count — investigate rather
  than accept fallbacks.

## Template structure (`app_template_nested.html`)

- Layout: fixed `#topbar`, fixed `#main` (left board), fixed `#detail` panel
  (right, 400px; class `wide` = 50vw with full statement+proof when a theorem
  is clicked — this is what makes proofs render "fully, not truncated").
- `#board` is transformed for zoom (Ctrl+wheel) / pan (drag); plain wheel
  scrolls the page natively. **No force simulation, no fit-shrinking** — labels
  must be readable at 100%.
- `makeCard()` renders summary via `RENDERED.sum[id]` innerHTML
  (fallback: escaped text); `showDetail()` uses `RENDERED.stmt`/`RENDERED.proof`.
- Box definition tooltip appears **only** on `.boxhead` hover (deepest box).
- `RENDERED` HTML strings are safe by contract — never feed them user input.

## Verification workflow

Headless **Firefox is broken on this machine** (even trivial pages produce no
screenshot). Chrome is the preferred check when it works:

```bash
python3 build.py app_template_nested.html algebra1_nested.html
python3 - <<'EOF'                     # optional: auto-jump to a theorem
src = open('algebra1_nested.html').read()
inj = '<script>window.addEventListener("load",()=>setTimeout(()=>{try{jump("Satz 2.9")}catch(e){document.title="ERR:"+e}},600));</script>'
open('/tmp/t.html','w').write(src.replace('</body>', inj+'</body>'))
EOF
rm -rf /tmp/fresh-prof && mkdir -p /tmp/fresh-prof
google-chrome-stable --headless=new --disable-gpu --no-sandbox \
  --user-data-dir=/tmp/fresh-prof --screenshot=/tmp/out.png \
  --window-size=1600,1000 --virtual-time-budget=5000 file:///tmp/t.html
```

Then **read the screenshot** — never claim a check ran without looking at it.
The profile dir must pre-exist. A `#errbox` overlay catches `window.onerror`.

Current agent-session status (2026-11-27, late): **headless Chrome works again** in
this sandbox (`google-chrome-stable --headless=new --disable-gpu --no-sandbox`
with a pre-existing `--user-data-dir`). Firefox/WPE may still be broken; Chrome
is the preferred visual check. Note: the current template has **no `#errbox`
overlay** — capture JS errors by injecting an early `window.onerror` handler
(before the main script) plus a load-time probe `<pre>`, then `--dump-dom`.

## Conventions & standing user preferences

- Content language: German (summaries, notes, UI labels); summaries ≤60 chars.
- Diagrams only in the detail panel on click; keep the main view uncluttered.
- Don't kill processes without asking the user first.
- Don't overengineer; prefer small manual data fixes over perfect converters.
- Parked ideas (ask user before starting): grid view, technique-tagging
  (Zorn/Induktion) as x-axis.

## Extension recipes

- **New theorem**: add to `theorems_v2.json` → `results[]` (with `summary`,
  `latex`, `proof`, `assumes`, `cluster`, `family`) → `render_math.py` →
  `build.py` → screenshot-verify.
- **New condition box**: add `cluster` with `parent` pointing at the weaker
  box; place theorems via their `cluster` field.
- **New implication arrow** between boxes: append to `hierarchy[]`.
- **New dependency**: append `{from, to, evidence}` to `edges[]`.
- **New chain diagram**: write `diagram` rows in the format above; verify in
  the detail panel, not the overview.

## Conversation handoff (2026-11-27)

### User requirements from this conversation

- In theorem details, split the text itself into **Voraussetzungen** and
  **Aussage**. Do not derive the Voraussetzungen from generic `assumes` tags.
- Manually inspect and split every statement; do not use a script to infer the
  boundaries. Keep mathematical expressions rendered through Typst, without
  visible `$` delimiters.
- Make equivalence lists such as `(i)…(ii)…` readable as aligned, separated
  rows. Apply list styling to the **Aussage** section only, never to the
  Voraussetzungen section. Apply the same row treatment to other enumerated
  statements such as Satz 3.69.
- Clicking a definition must open the right sidebar and show the full
  definition text. When the sidebar widens, the graph viewport must reserve
  the same width so nodes do not sit underneath it and remain horizontally
  scrollable.
- Keep the detail view visually clear: render Voraussetzungen as a clean list,
  then show a distinct, highlighted **Aussage** section. Preserve the meaning
  and order of each original statement while manually deciding which clauses
  are prerequisites and which form the assertion.
- Incorporate Week 7 and visually inspect the result before calling the layout
  complete. The user asked to use the installed Lit/WPE rendering option to
  inspect the actual page and iterate until the layout is visually right; a
  successful build or static check alone does not satisfy this request.

### Implemented state

- All 104 original theorem entries in `theorems_v2.json` have explicit
  `prerequisites` and `statement` fields. Twelve equivalence statements and
  eight other numbered lists have structured display rows. The list rendering
  is kept inside the statement box.
- Definitions now use the rendered full `latex` content in the sidebar. The
  redundant short `defines` label is not shown as if it were the definition.
- The detail sidebar widens for definitions and theorem results; the board
  viewport reserves the matching width. This was implemented in
  `app_template_nested.html` and rebuilt to `algebra1_nested.html`.
- Week 7 data from `Algebra 1-Schmidt-Woche 7.pdf` was added: results through
  Satz 3.113, Bemerkung 3.108, Definitionen 3.103, 3.105, and 4.1, plus Lemma
  4.2. `build.py` now labels the data as Wochen 1–7.
- An initial Week 7 layout added three condition boxes and 18 dependency edges,
  plus a cross-box implication arrow. The user reported that arrows appeared
  and the field area disappeared. Those three boxes, the new arrow, and the 18
  added dependency edges were removed. Week 7 results are now placed in the
  existing field theory boxes. Current data totals: 117 results, 50
  definitions, 17 clusters, 82 proof dependencies, and 7 hierarchy arrows.
- `render_math.py` and `build.py` completed successfully after these changes;
  the latest Typst run rendered 469 statement fragments with zero fallbacks.
  JavaScript syntax and data-to-cluster references were also checked.

### Remaining work

- None currently open. The board layout was visually verified on 2026-11-27
  (late session) with headless Chrome screenshots: full board overview, Körper
  band at 100% zoom, Satz 3.113 / Satz 3.69 / Satz 3.87 detail panels
  (Voraussetzungen/Aussage split, list rows, schema), Definition 3.103 sidebar
  with widened panel and reserved board width. Zero JS errors, 117/117 cards,
  edges drawn.
- Bugs fixed in this session: 12 Week 7 entries had `assumes` as a string
  instead of an array (aborted body build at the first Körper card — cards,
  edges and `window.jump` were missing); `showDetail` crashed on definitions
  with no `proof` field (`escapeHtml(undefined)`), so definition clicks left
  the sidebar empty. Both fixed in `theorems_v2.json` /
  `app_template_nested.html` and rebuilt.
