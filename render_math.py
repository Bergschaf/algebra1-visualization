#!/usr/bin/env python3
"""Build-time math rendering for the Algebra 1 visualization.

Reads theorems_v2.json, segments every summary/proof/statement into
prose + math runs, converts math runs LaTeX -> Typst (tex2typst),
compiles once with Typst's HTML export (MathML Core output), extracts
one <math> fragment per snippet and writes:

  rendered_math.json  {"sum": {id: html}, "proof": {id: html}, "stmt": {id: html}}
  typst_math.css      MathML support CSS emitted by Typst
"""
import html
import json
import os
import re
import subprocess
import sys
import warnings

sys.path.insert(0, '/home/bergschaf/.local/lib/python3.14/site-packages')
warnings.filterwarnings('ignore')
from tex2typst import tex2typst  # noqa: E402

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'theorems_v2.json')
OUT_JSON = os.path.join(BASE, 'rendered_math.json')
OUT_CSS = os.path.join(BASE, 'typst_math.css')
WORK = '/tmp/typstwork'

# ---------------------------------------------------------------- unicode map
GREEK = {
    'α': r' \alpha ', 'β': r' \beta ', 'γ': r' \gamma ', 'δ': r' \delta ',
    'ε': r' \varepsilon ', 'ζ': r' \zeta ', 'η': r' \eta ', 'θ': r' \theta ',
    'ι': r' \iota ', 'κ': r' \kappa ', 'λ': r' \lambda ', 'μ': r' \mu ',
    'ν': r' \nu ', 'ξ': r' \xi ', 'π': r' \pi ', 'ρ': r' \rho ',
    'σ': r' \sigma ', 'τ': r' \tau ', 'υ': r' \upsilon ', 'φ': r' \varphi ',
    'χ': r' \chi ', 'ψ': r' \psi ', 'ω': r' \omega ',
    'Γ': r' \Gamma ', 'Δ': r' \Delta ', 'Θ': r' \Theta ', 'Λ': r' \Lambda ',
    'Ξ': r' \Xi ', 'Π': r' \Pi ', 'Σ': r' \Sigma ', 'Φ': r' \Phi ',
    'Ψ': r' \Psi ', 'Ω': r' \Omega ',
}
UNI2TEX = {
    '≅': r' \cong ', '≃': r' \simeq ', '≈': r' \approx ',
    '⟺': r' \iff ', '⇔': r' \iff ', '↔': r' \leftrightarrow ',
    '⟹': r' \Rightarrow ', '⇒': r' \Rightarrow ',
    '⟸': r' \Leftarrow ', '⇐': r' \Leftarrow ',
    '⟷': r' \longleftrightarrow ',
    '→': r' \to ', '↦': r' \mapsto ',
    '∈': r' \in ', '∉': r' \notin ',
    '⊆': r' \subseteq ', '⊊': r' \subsetneq ', '⊂': r' \subset ',
    '⊇': r' \supseteq ', '⊃': r' \supset ',
    '⊴': r' \trianglelefteq ', '⊲': r' \triangleleft ',
    '∩': r' \cap ', '∪': r' \cup ', '∖': r' \setminus ',
    '≠': r' \neq ', '≤': r' \leq ', '≥': r' \geq ', '≲': r' \lesssim ',
    '±': r' \pm ', '∅': r' \emptyset ', '∞': r' \infty ',
    '⟨': r' \langle ', '⟩': r' \rangle ',
    '…': r' \ldots ', '⋯': r' \cdots ', '′': "'", '’': "'",
    '∣': r' \mid ', '∤': r' \nmid ',
    'ℤ': r' \mathbb{Z} ', 'ℕ': r' \mathbb{N} ', 'ℚ': r' \mathbb{Q} ',
    'ℝ': r' \mathbb{R} ', '𝔽': r' \mathbb{F} ', 'ℂ': r' \mathbb{C} ',
    '·': r' \cdot ', '⋅': r' \cdot ', '∙': r' \cdot ', '∗': r' \cdot ',
    '•': r' \cdot ', '×': r' \times ', '−': '-', '–': '-', '—': '-',
    '∧': r' \wedge ', '∨': r' \vee ', '¬': r' \neg ',
    '⊕': r' \oplus ', '⊗': r' \otimes ', '∘': r' \circ ',
    '∂': r' \partial ', '∀': r' \forall ', '∃': r' \exists ',
}
SUPER = {'⁻': '-', '¹': '1', '²': '2', '³': '3', '⁴': '4', '⁵': '5',
         '⁶': '6', '⁷': '7', '⁸': '8', '⁹': '9', '⁰': '0',
         'ⁿ': 'n', 'ⁱ': 'i', '⁺': '+'}
SUB = {'₀': '0', '₁': '1', '₂': '2', '₃': '3', '₄': '4', '₅': '5',
       '₆': '6', '₇': '7', '₈': '8', '₉': '9', '₊': '+', '₋': '-',
       'ₙ': 'n', 'ᵢ': 'i', 'ₚ': 'p', 'ₘ': 'm', 'ₖ': 'k', 'ₗ': 'l',
       'ₐ': 'a', 'ₑ': 'e', 'ₒ': 'o', 'ₓ': 'x', 'ₛ': 's', 'ₜ': 't'}
MATH_UNI = set(UNI2TEX) | set(GREEK) | set(SUPER) | set(SUB)


def uni_to_tex(s: str) -> str:
    s = re.sub(r'(.)\u0303', r'\\tilde{\1}', s)   # combining tilde
    s = re.sub(r'(.)\u0304', r'\\bar{\1}', s)     # combining macron
    s = re.sub(r'(.)\u0307', r'\\dot{\1}', s)     # combining dot
    sup_re = re.compile('[' + re.escape(''.join(SUPER)) + ']+')
    s = sup_re.sub(lambda m: '^{' + ''.join(SUPER[c] for c in m.group(0)) + '}', s)
    sub_re = re.compile('[' + re.escape(''.join(SUB)) + ']+')
    s = sub_re.sub(lambda m: '_{' + ''.join(SUB[c] for c in m.group(0)) + '}', s)
    for u, t in sorted(UNI2TEX.items(), key=lambda kv: -len(kv[0])):
        s = s.replace(u, t)
    for u, t in GREEK.items():
        s = s.replace(u, t)
    # Sub-/Superskripte direkt an das Symbol binden (Padding aufheben)
    s = s.replace(' _', '_').replace(' ^', '^')
    s = s.replace('^ ', '^').replace('_ ', '_')
    return s

# ---------------------------------------------------------------- segmenter
WORD = 'A-Za-zÄÖÜäöüßáéíóúàèìòù'


def is_punct(tok: str) -> bool:
    return bool(re.fullmatch(r'[.,;:!?„“"\'()\[\]]*', tok)) and tok != ''


def segment(text: str):
    """Split text into runs: [(kind, content)] with kind in {'prose','math'}."""
    tokens = [t for t in text.split(' ') if t]
    runs = []
    cur_kind, cur = None, []

    def flush():
        nonlocal cur_kind, cur
        if cur:
            runs.append((cur_kind, ' '.join(cur)))
        cur_kind, cur = None, []

    for tok in tokens:
        if is_math_token(tok):
            kind = 'math'
        elif is_punct(tok) and cur_kind == 'math':
            kind = 'math'   # bare punctuation directly after math stays in the run
        else:
            kind = 'prose'
        if cur_kind is None or kind == cur_kind:
            cur_kind = kind
            cur.append(tok)
        else:
            flush()
            cur_kind, cur = kind, [tok]
    flush()
    return runs

# ------------------------------------------------------------- math -> typst
PRE_SUB = [
    (re.compile(r'\\colon='), r':='),
    (re.compile(r'\\Kern\b'), r'\operatorname{Kern}'),
    (re.compile(r'\\Bild\b'), r'\operatorname{Bild}'),
    (re.compile(r'\\ggT\b'), r'\operatorname{ggT}'),
    (re.compile(r'\\kgV\b'), r'\operatorname{kgV}'),
    (re.compile(r'\\deg\b'), r'\operatorname{deg}'),
    (re.compile(r'\\char\b'), r'\operatorname{char}'),
    (re.compile(r'\\ord\b'), r'\operatorname{ord}'),
    (re.compile(r'\\Hom\b'), r'\operatorname{Hom}'),
    (re.compile(r'\\Aut\b'), r'\operatorname{Aut}'),
    (re.compile(r'\\Gal\b'), r'\operatorname{Gal}'),
    (re.compile(r'\\Norm\b'), r'\operatorname{Norm}'),
    (re.compile(r'(?<![a-zA-Z\\{])(Kern|Bild|ggT|kgV|deg|char|ord|Hom|Aut|Gal|Norm|sgn|grad|Rang|rad)\b(?![a-zA-Z}])'),
     r'\operatorname{\1}'),
    (re.compile(r'\\L\b'), r'\mathfrak{L}'),
    (re.compile(r'\\P\b'), r'\mathfrak{P}'),
    (re.compile(r'\\G\b'), r'\mathfrak{G}'),
    (re.compile(r'\\\\\s*'), ' '),
]

OPS = ['Kern', 'Bild', 'ggT', 'kgV', 'deg', 'char', 'ord', 'Hom', 'Aut',
       'Gal', 'Norm', 'rad', 'sgn', 'grad', 'Rang', 'Spec', 'max', 'min',
       'sup', 'inf']
OPS_SET = set(OPS)
STOP = set('''der die das ein eine einen einem einer eines und oder ist sind
war seien sei seien mit für alle wenn dann also folgt aus dem des den wie wir
ihr es gibt über unter durch nach vor bei von zu in an auf als dass so hier
gilt zeigt nun nur kein keine nicht mehr weniger erste zweite dritte wobei
damit daher deshalb dieser diese dieses jeder jedes jedes man kann muss
werden wird aber sowie usw weil denn doch ja genau beide zwischen gegen ohne
bis seit etwa sogar wirklich stets je man nun noch schon sehr viel wenig
jeweils abhängig weiterhin außerdem dabei dafür deren dessen seine ihre
ihm ihm uns euch sich mich dich eines beide manche solche solche gleich
dann sagt behauptung behaupten bekanntlich offensichtlich trivial klaren
klar setzt setzen sei beachten bemerken bemerkt erhalten erhält bekommen
existiert existieren folgendermaßen folgende folgender folgendes bestimmter
bestimmte bestimmtes nächsten nächste nächstes zweiten ersten etwaige
beliebig beliebiges beliebige beliebigem element elemente menge mengen
abbildung abbildungen gruppe gruppen ring ringe körper körpern ideal ideale
polynom polynome erweiterung erweiterungen zerlegung elementares'''.split())


def is_math_token(tok: str) -> bool:
    core = tok.strip('.,;:!?„“"\'')
    if not core:
        return False
    if any(c in MATH_UNI for c in core):
        return True
    if re.search(r'\\[a-zA-Z]+', core):
        return True
    # Klammern: Inhalt entscheidet (vor den Indikatoren, sonst '{Untergruppen' → math)
    if re.fullmatch(r'[()\[\]{}0-9.,]+', core) and re.search(r'[()\[\]{}]', core):
        return True                                    # (0,, 0)), {1, 2}, …
    if re.search(r'[()\[\]]', core):
        # Funktionsname am Anfang?  Bild(f), ggT(x), deg(fg), char(K)
        m = re.match(rf'^([{WORD}]+)[()\[\]]', core)
        if m and m.group(1) in OPS_SET:
            return True
        inner = re.sub(r'[()\[\]]', '', core).strip('.,;:')
        if not inner:
            return False
        if re.fullmatch(r'[ivxlIVXL]+', inner):        # (i), (ii), (iv)
            return False
        if re.fullmatch(r'[0-9.]+', inner):            # (3), (3.5)
            return False
        if re.fullmatch(rf'[{WORD}]+', inner):
            if len(inner) == 1:
                return True                            # (f), (G), (a)
            return len(inner) <= 4 and inner.isupper()  # (RT) math, (Satz) prose
        return True                                    # (G:H), (a,b) etc.
    if re.search(r'[\\^_{}=<>|+]', core):
        return True
    if core in ('-', '–', '—'):
        return True                                    # Minus in Formeln
    if re.fullmatch(r'[0-9]+([.,][0-9]+)*', core):
        return True                                    # Zahlen in Formeln
    if re.fullmatch(rf'[{WORD}]+/[{WORD}0-9]+', core):
        return True                                    # L/K, G/H, R/p
    if re.fullmatch(rf'[{WORD}]+', core):
        if len(core) == 1:
            return True                                # Variablen: G, f, e, …
        if len(core) <= 4:
            lo = core[0].islower()
            has_up = any(c.isupper() for c in core)
            if lo and has_up:                          # aH, ggT, gK
                return True
            if core.isupper():                         # RT, HN, GL
                return True
        return False                                   # echte Wörter
    return False


def _t2t(s: str):
    """tex2typst with unicode prep; returns None on failure."""
    try:
        return tex2typst(s)
    except Exception:
        return None


def math_run_to_typst(run: str, envs=()) -> str:
    # cases-Umgebungen zurücksetzen (Platzhalter → Original-Latex)
    for i, env in enumerate(envs):
        run = run.replace(f'(CASES{i})', env)
    # normalise ellipsis first (raw '...' inside math runs)
    run = re.sub(r'\.\.\.', r'\\ldots', run)
    run = uni_to_tex(run)
    run = run.replace('\\ss', 'ß')
    for rx, rep in PRE_SUB:
        run = rx.sub(lambda m, rep=rep: re.sub(
            r'\\(\d)', lambda g: m.group(int(g.group(1))) or '', rep), run)
    # trailing '.' breaks tex2typst on constructs like '...}' → strip & re-append
    stripped = run.rstrip()
    trailing = ''
    if stripped.endswith('.') and not stripped.endswith('\\ldots'):
        run, trailing = stripped[:-1], '.'
    # \begin{cases} … \end{cases} → cases(…) (convert rows individually)
    m = re.search(r'\\begin\{cases\}(.*?)\\end\{cases\}', run, re.S)
    if m:
        inner = m.group(1)
        rows = [r for r in re.split(r'\\\\', inner) if r.strip()]
        trows = []
        ok = True
        for row in rows:
            tcells = []
            for cell in row.split('&'):
                cell = cell.strip().rstrip(',').strip()
                if not cell:
                    continue
                tc = _t2t(cell)
                if tc is None:
                    ok = False
                    break
                tcells.append(tc)
            if not ok:
                break
            trows.append(' & '.join(tcells))
        if ok:
            pre = _t2t(run[:m.start()]) or ''
            post = _t2t(run[m.end():]) or ''
            out = pre + (' ' if pre and not pre.endswith(' ') else '') \
                + 'cases(' + ', '.join(trows) + ')' + post
            return out + trailing
        return None
    out = _t2t(run)
    if out is None:
        return None
    # manuelle Ausgabe-Fixes (tex2typst-Artefakte)
    out = out.replace('#none_', '_').replace('#none', '')
    # xrightarrow/xhookrightarrow erst NACH tex2typst ersetzen (der Backslash-
    #lose Name 'arrow...' würde sonst den Prosa-Modus auslösen)
    out = re.sub(r'xhookrightarrow\s*([^\s]+)', r'arrow.r.hook^\1', out)
    out = re.sub(r'xrightarrow\s*([^\s]+)', r'-->^\1', out)
    return out + trailing

# ------------------------------------------------------------------- prose
TYPST_ESCAPE = [('\\', '\\\\'), ('#', '\\#'), ('$', '\\$'), ('*', '\\*'),
                ('_', '\\_'), ('`', '\\`'), ('[', '\\['), (']', '\\]'),
                ('<', '\\<'), ('>', '\\>'), ('@', '\\@'), ('~', '\\~'),
                ("'", "\\'"), ('"', '\\"')]


def typst_escape_prose(s: str) -> str:
    for a, b in TYPST_ESCAPE:
        s = s.replace(a, b)
    return s


def html_escape_prose(s: str) -> str:
    return html.escape(s, quote=False)

# ------------------------------------------------------------------- driver


ARROW_SPLIT = re.compile(r'(\u27fa|\u27f9|\u27f8|\u27f7)')
CASES_RX = re.compile(r'\\begin\{cases\}.*?\\end\{cases\}', re.S)


def collect_snippets():
    data = json.load(open(DATA, encoding='utf-8'))

    def fix(t: str) -> str:
        # manuelle Daten-Fixes: leerer \hat{} (Platzhalter „Faktor auslassen“)
        # und \widehat{=} („per definitionem gleich“)
        return (t.replace('\\ss', 'ß')
                 .replace('\\hat{ }', '\\hat{\\square}')
                 .replace('\\widehat{=}', '\\widehat{\\equal}'))

    snips = []          # (kind, id, text, envs)
    for r in data['results']:
        for kind, field in (('stmt', 'latex'), ('sum', 'summary'),
                            ('proof', 'proof')):
            t = r.get(field)
            if not t:
                continue
            t = fix(t)
            envs = CASES_RX.findall(t)
            for i, env in enumerate(envs):
                t = t.replace(env, f' (CASES{i}) ', 1)
            snips.append((kind, r['id'], t, envs))
        for i, t in enumerate(r.get('prerequisites', [])):
            t = fix(t)
            snips.append(('stmt', f"{r['id']}::pre{i}", t, []))
        if r.get('statement'):
            snips.append(('stmt', f"{r['id']}::conclusion", fix(r['statement']), []))
        if r.get('equiv_intro'):
            snips.append(('stmt', f"{r['id']}::equivIntro", fix(r['equiv_intro']), []))
        for i, item in enumerate(r.get('equiv_items', [])):
            snips.append(('stmt', f"{r['id']}::equiv{i}", fix(item['text']), []))
        if r.get('equiv_after'):
            snips.append(('stmt', f"{r['id']}::equivAfter", fix(r['equiv_after']), []))
        sl = r.get('statement_list') or {}
        for field, suffix in (('before', 'listBefore'), ('intro', 'listIntro'),
                              ('after', 'listAfter')):
            if sl.get(field):
                snips.append(('stmt', f"{r['id']}::{suffix}", fix(sl[field]), []))
        for i, item in enumerate(sl.get('items', [])):
            snips.append(('stmt', f"{r['id']}::listItem{i}", fix(item['text']), []))
    for x in data['defs']:
        t = fix(x.get('latex') or '')
        envs = CASES_RX.findall(t)
        for i, env in enumerate(envs):
            t = t.replace(env, f' (CASES{i}) ', 1)
        snips.append(('stmt', x['id'], t, envs))
    return snips


def build_typ_source(prepared):
    """prepared: list of (kind, id, [(prose|math, content)]).
    Returns (source_text, line_to_index dict)."""
    lines = ['#set text(size: 13pt)', '']
    line_map = {}
    for i, (kind, sid, runs, _orig, _hm, envs) in enumerate(prepared):
        line_map[len(lines) + 1] = i
        parts = [f'⟦M{i}⟧ ']
        for j, (k, content) in enumerate(runs):
            if j:
                parts.append(' ')
            if k == 'prose':
                parts.append(typst_escape_prose(content))
            else:
                # lange Mathematik-Läufe an ⟺/⟹/⟸/⟷ teilen, damit der
                # Browser zwischen den <math>-Elementen umbrechen kann
                subruns = [p for p in ARROW_SPLIT.split(content) if p]
                for p in subruns:
                    t = math_run_to_typst(p, envs)
                    if t is None or not t.strip():
                        parts.append(typst_escape_prose(p))
                    else:
                        parts.append('$' + t.strip().strip('$') + '$')
        lines.append(''.join(parts))
    return '\n'.join(lines) + '\n', line_map


def compile_typst(src: str):
    os.makedirs(WORK, exist_ok=True)
    tpath = os.path.join(WORK, 't.typ')
    hpath = os.path.join(WORK, 't.html')
    with open(tpath, 'w', encoding='utf-8') as f:
        f.write(src)
    proc = subprocess.run(
        ['typst', 'compile', '--format', 'html', '--features', 'html',
         tpath, hpath],
        capture_output=True, text=True, timeout=180)
    return proc, hpath


ERR_LINE = re.compile(r't\.typ:(\d+):(\d+)')


def failing_indices(stderr: str, line_map):
    idx = set()
    for m in ERR_LINE.finditer(stderr):
        ln = int(m.group(1))
        if ln in line_map:
            idx.add(line_map[ln])
    return idx


def extract(html_text: str, n):
    m = re.search(r'<style>(.*?)</style>', html_text, re.S)
    css = m.group(1) if m else ''
    body_m = re.search(r'<body>(.*)</body>', html_text, re.S)
    body = body_m.group(1) if body_m else html_text
    chunks = re.split(r'⟦M(\d+)⟧', body)
    out = {}
    # chunks: [pre, '0', content0, '1', content1, ...]
    for k in range(1, len(chunks) - 1, 2):
        i = int(chunks[k])
        frag = chunks[k + 1]
        frag = re.sub(r'^\s*<p[^>]*>', '', frag)
        frag = re.sub(r'</p>\s*$', '', frag)
        frag = frag.strip()
        if re.fullmatch(r'<p[^>]*>.*</p>', frag, re.S):
            frag = re.sub(r'^<p[^>]*>|</p>$', '', frag).strip()
        out[i] = frag
    return out, css


def main():
    snips = collect_snippets()
    prepared = []
    for kind, sid, text, envs in snips:
        runs = [(k, c) for k, c in segment(text)]
        has_math = any(k == 'math' for k, c in runs)
        prepared.append([kind, sid, runs, text, has_math, envs])

    # iterate compile: demote failing snippets to full prose fallback
    demoted = set()
    for attempt in range(6):
        active = []
        for i, (kind, sid, runs, orig, hm, envs) in enumerate(prepared):
            if i in demoted:
                runs = [('prose', orig)]
            active.append([kind, sid, runs, orig, hm, envs])
        src, line_map = build_typ_source(active)
        proc, hpath = compile_typst(src)
        if proc.returncode == 0:
            break
        bad = failing_indices(proc.stderr, line_map)
        newly = bad - demoted
        if not newly or bad == demoted:
            print('UNFIXABLE typst errors remain; demoting all failing',
                  file=sys.stderr)
            demoted |= bad
            if not newly:
                break
        demoted |= newly
        print(f'attempt {attempt}: demoting {len(newly)} snippet(s)',
              file=sys.stderr)
    else:
        proc, hpath = compile_typst(src)

    if proc.returncode != 0:
        html_text = None
        print(proc.stderr[:4000], file=sys.stderr)
    else:
        html_text = open(hpath, encoding='utf-8').read()

    if html_text is None:
        frags, css = {}, ''
    else:
        frags, css = extract(html_text, len(prepared))

    result = {'sum': {}, 'proof': {}, 'stmt': {}}
    fallbacks = []
    for i, (kind, sid, runs, orig, has_math, envs) in enumerate(prepared):
        frag = frags.get(i)
        has_math_mml = frag and '<math' in frag
        if has_math and not has_math_mml:
            fallbacks.append((sid, kind))
            continue
        if not has_math_mml:
            frag = html_escape_prose(orig)   # reiner Prosa-Snippet
        result[kind][sid] = frag
    with open(OUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False)
    with open(OUT_CSS, 'w', encoding='utf-8') as f:
        f.write(css)

    counts = {k: len(result[k]) for k in result}
    total = {'sum': 0, 'proof': 0, 'stmt': 0}
    for kind, sid, runs, orig, hm, envs in prepared:
        total[kind] += 1
    print('rendered:', counts)
    print('expected:', total)
    print('fallbacks (plain text):', len(fallbacks))
    for sid, kind in fallbacks[:15]:
        print('  fallback:', kind, sid)
    return 0


if __name__ == '__main__':
    sys.exit(main())
