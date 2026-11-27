#!/usr/bin/env python3
"""Build the Algebra 1 visualization from a template by injecting libs + data.
Usage: python3 build.py [template] [output]
Defaults: app_template.html -> algebra1_theoreme.html"""
import json, re, sys

BASE = '/home/bergschaf/ai_test/algebra'
TEMPLATE = sys.argv[1] if len(sys.argv) > 1 else f'{BASE}/app_template.html'
OUT = sys.argv[2] if len(sys.argv) > 2 else f'{BASE}/algebra1_theoreme.html'
LIBS = {
    '__CYTOSCAPE__': '/tmp/cytoscape.min.js',
    '__DAGRE__': '/tmp/dagre.min.js',
    '__CYTOSCAPEDAGRE__': '/tmp/cytoscape-dagre.js',
    '__TEMMML_JS__': '/tmp/temml.min.js',
    '__TEMMML_CSS__': '/tmp/temml.css',
}

tpl = open(TEMPLATE, encoding='utf-8').read()
data = open(f'{BASE}/theorems_v2.json', encoding='utf-8').read()

# sanity: data is valid JSON
d = json.loads(data)

# fill __STATS__ in template header
proved = sum(1 for r in d['results'] if r.get('proved'))
stats = (f"{len(d['results'])} Theoreme ({proved} mit Beweis in den Noten), "
         f"{len(d['defs'])} Definitionen, {len(d['edges'])} Beweisabhängigkeiten, "
         f"{len(d['hierarchy'])} Bedingungs-Implikationen — Wochen 1–7.")
tpl = tpl.replace('__STATS__', stats, 1)
print('stats:', stats)

# pre-rendered LaTeX HTML (sum / proof / stmt per result or def id)
# if the file is missing (e.g. renderer not yet run), fall back to an empty object
try:
    rendered = open(f'{BASE}/rendered_math.json', encoding='utf-8').read()
    json.loads(rendered)  # sanity: must be valid JSON (raises otherwise, which is desired)
except FileNotFoundError:
    rendered = '{}'
if '__RENDERED__' in tpl:
    tpl = tpl.replace('__RENDERED__', rendered, 1)

for ph, path in LIBS.items():
    if ph not in tpl:
        continue  # optional lib for this template
    lib = open(path, encoding='utf-8').read()
    assert '</script' not in lib.lower(), f'{path} contains </script>'
    tpl = tpl.replace(ph, lib, 1)

assert '__DATA__' in tpl
tpl = tpl.replace('__DATA__', data, 1)

# no placeholders left (checked only for the known placeholder names)
for ph in list(LIBS) + ['__DATA__', '__STATS__', '__RENDERED__']:
    assert ph not in tpl, f'unreplaced placeholder: {ph}'

open(OUT, 'w', encoding='utf-8').write(tpl)
print('wrote', OUT, len(tpl), 'bytes')

# keep an index.html copy for GitHub Pages (served from repo root)
if OUT.endswith('.html'):
    idx = OUT.rsplit('/', 1)[-1]
    idx = OUT[:OUT.rfind('/')+1 if '/' in OUT else 0] + 'index.html'
    open(idx, 'w', encoding='utf-8').write(tpl)
    print('wrote', idx, len(tpl), 'bytes')
