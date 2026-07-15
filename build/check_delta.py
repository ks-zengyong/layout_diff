import json

with open('tests/reports/tc01_sample.json', encoding='utf-8') as f:
    diffs = json.load(f)

print(f'Total: {len(diffs)}')
print()

# Check page 0 Y_OFFSET deltas specifically
for d in diffs:
    if d.get('page') == 0 and d['type'] == 'LINE_GEOMETRY_DIFF':
        for sub in d['differences']:
            if sub['metric'] == 'Y_OFFSET':
                print(f"P0 L{d['line_idx']:2d}: Δ={sub['delta_pt']:+8.2f}pt {sub['direction']:4s} MSy={sub['baseline']:7.1f} LOy={sub['candidate']:7.1f}  \"{d['line_text'][:50]}\"")
