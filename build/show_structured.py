import json

r = json.load(open('tests/reports/tc01_sample.json', encoding='utf-8'))

print('=== Global Summary ===')
gs = r['global_summary']
print(f'  LINE_GEOMETRY_DIFF: {gs["LINE_GEOMETRY_DIFF"]}')
print(f'  LINE_MISSING:       {gs["LINE_MISSING"]}')
print(f'  LINE_EXTRA:         {gs["LINE_EXTRA"]}')
print(f'  CRITICAL blocks:    {gs["severity"]["CRITICAL"]}')
print(f'  HIGH blocks:        {gs["severity"]["HIGH"]}')
print(f'  MEDIUM blocks:      {gs["severity"]["MEDIUM"]}')
print(f'  LOW blocks:         {gs["severity"]["LOW"]}')

for i in range(min(3, 7)):
    pg = r['pages'].get(str(i))
    if not pg:
        continue
    s = pg['summary']
    print(f'\n========== Page {i} ({pg["total_blocks_with_diffs"]} blocks) ==========')
    print(f'  GEO:{s["LINE_GEOMETRY_DIFF"]}  MISS:{s["LINE_MISSING"]}  EXTRA:{s["LINE_EXTRA"]}')

    for bi, bd in enumerate(pg['blocks'][:5]):
        print(f'\n  --- Block {bd["block_id"]} [{bd["severity"]}] ---')
        print(f'    Text: "{bd["block_text"][:80]}"')
        print(f'    GEO:{bd["line_diff_count"]}  MISS:{bd["missing_count"]}  EXTRA:{bd["extra_count"]}')
        if bd.get('baseline_block_bbox'):
            print(f'    MS bbox: {[round(x,1) for x in bd["baseline_block_bbox"]]}')
        if bd.get('candidate_block_bbox'):
            print(f'    LO bbox: {[round(x,1) for x in bd["candidate_block_bbox"]]}')

        for ld in bd['line_diffs'][:2]:
            for sub in ld.get('differences', []):
                print(f'    geo: {sub["metric"]} Δ={sub["delta_pt"]:+.2f}pt  "{ld["line_text"][:60]}"')

        for ml in bd['missing_lines'][:2]:
            print(f'    MISSING: "{ml["text"][:60]}"')
        for el in bd['extra_lines'][:2]:
            print(f'    EXTRA:   "{el["text"][:60]}"')

    if len(pg['blocks']) > 5:
        print(f'\n  ... ({len(pg["blocks"])-5} more blocks) ...')
