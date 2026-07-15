"""Analyze diff patterns and OOXML attributes to build root cause map."""
import json, subprocess, sys
from collections import defaultdict

REPORT = 'tests/reports/tc01_sample.json'
DOCX  = 'tests/test_docs/tc01_sample.docx'

with open(REPORT, encoding='utf-8') as f:
    diffs = json.load(f)

# 1. Y_OFFSET patterns per page
page_patterns = defaultdict(list)
for d in diffs:
    if d['type'] == 'LINE_GEOMETRY_DIFF':
        for sub in d['differences']:
            if sub['metric'] == 'Y_OFFSET':
                page_patterns[d['page']].append({
                    'line_idx': d['line_idx'],
                    'text': d['line_text'][:60],
                    'delta': sub['delta_pt'],
                    'direction': sub['direction'],
                    'ms_y': sub['baseline'],
                    'lo_y': sub['candidate'],
                })

for page in sorted(page_patterns.keys()):
    items = page_patterns[page]
    print(f'\n=== Page {page} ({len(items)} Y_OFFSET diffs) ===')
    for i in range(min(3, len(items))):
        it = items[i]
        print(f'  [{it["line_idx"]}] Δ={it["delta"]:+.2f}pt ({it["direction"]}) MS={it["ms_y"]:.1f} LO={it["lo_y"]:.1f}  "{it["text"]}"')
    if len(items) > 6:
        print(f'  ... ({len(items)-6} more) ...')
        for i in range(len(items)-3, len(items)):
            it = items[i]
            print(f'  [{it["line_idx"]}] Δ={it["delta"]:+.2f}pt ({it["direction"]}) MS={it["ms_y"]:.1f} LO={it["lo_y"]:.1f}  "{it["text"]}"')
    elif len(items) > 3:
        for i in range(3, len(items)):
            it = items[i]
            print(f'  [{it["line_idx"]}] Δ={it["delta"]:+.2f}pt ({it["direction"]}) MS={it["ms_y"]:.1f} LO={it["lo_y"]:.1f}  "{it["text"]}"')

# 2. MISSING/EXTRA clustering
print('\n=== Pages with MISSING/EXTRA ===')
missing_pages = defaultdict(lambda: {'MISSING': 0, 'EXTRA': 0})
for d in diffs:
    if d['type'] in ('LINE_MISSING', 'LINE_EXTRA'):
        k = 'MISSING' if d['type'] == 'LINE_MISSING' else 'EXTRA'
        missing_pages[d['page']][k] += 1
for p, v in sorted(missing_pages.items()):
    print(f'  Page {p}: {v["MISSING"]} MISSING, {v["EXTRA"]} EXTRA')

# 3. Extract OOXML for affected paragraphs (use --all for broad coverage)
print('\n=== OOXML snapshot (first 5 paragraphs) ===')
result = subprocess.run(
    ['python', 'src/ooxml_property_extractor.py', '--docx', DOCX, '--paragraphs', '0,1,2,3,4'],
    capture_output=True, text=True
)
if result.returncode == 0:
    data = json.loads(result.stdout)
    for idx, info in data.get('paragraphs', {}).items():
        pPr = info.get('pPr', {})
        spacing = pPr.get('spacing', {})
        font = '?'
        for r in info.get('runs', []):
            if r.get('rPr', {}).get('font', {}):
                font = r['rPr']['font'].get('ascii', '?')
                break
        print(f'  P{idx}: font={font}  spacing={spacing}  align={pPr.get("alignment","?")}'
              f'  indent={pPr.get("indent","")}')
    compat = data.get('compatibilitySettings', {})
    print(f'\n  Compat settings: {compat}')
else:
    print(f'  OOXML extraction failed: {result.stderr}')

# 4. Summarize root cause mapping
print('\n' + '='*60)
print('ROOT CAUSE MAP')
print('='*60)
print(f'''
1. FONT FALLBACK ("fony family" → unknown font):
   - OOXML paragraphs 0,4 use rFonts ascii="fony family" (not a real font)
   - MS Word and LO will resolve to different fallback fonts
   - This causes BOTH width differences (→ line break divergence) AND
     height differences (→ Y_OFFSET)
   - Source: vcl/source/outdev/font.cxx (font fallback logic)
   - Fix: ensure same fallback font on both systems, or patch font
     substitution table in LO

2. LINE SPACING DRIFT (pages 0,2,3,4):
   - Y_OFFSET grows monotonically down each page (step ~3.5-4pt/line)
   - Pages 2,5 have "auto" lineRule (w:line=240) → LO interprets
     240/240 = 1x differently than Word
   - Source: PropertyMap.cxx (w:spacing → RES_LR_SPACE conversion)
             + flowfrm.cxx (SwTextFrame::CalcLineSpace)
   - Fix target: align LO's auto line spacing formula with Word

3. SECTION HEADING BEFORE-SPACE (page 5):
   - Section titles shift DOWN consistently (~15.5pt)
   - But body text shifts UP slightly
   - Source: PropertyMap.cxx (w:spacing/@w:before → RES_UL_SPACE)
   - Possible compat setting: autoSpacingDE / addSpacing
   - Fix target: check if compat setting "compatSetting=1" (=Word 2007
     mode) triggers different before-space behavior
''')
