import fitz, json

# Check LO PDF
doc = fitz.open('C:/Users/A/lo/layout_diff/tests/lo_pdf/tc01_sample.pdf')
page = doc[0]
text = page.get_text('dict')

print("=== LO PDF: spans containing 'lightweight' / 'compatibility' / 'high c' ===")
for b in text['blocks']:
    if b.get('type') != 0:
        continue
    for l in b['lines']:
        for s in l['spans']:
            t = s['text']
            if 'lightweight' in t or 'compatibility' in t or 'high c' in t:
                print(f'  font={s["font"]:20s} size={s["size"]:5.1f}  text="{t}"')

# Check MS PDF
doc2 = fitz.open('C:/Users/A/lo/layout_diff/tests/baseline/tc01_sample_ms.pdf')
page2 = doc2[0]
text2 = page2.get_text('dict')
print("\n=== MS PDF: same search ===")
for b in text2['blocks']:
    if b.get('type') != 0:
        continue
    for l in b['lines']:
        for s in l['spans']:
            t = s['text']
            if 'lightweight' in t or 'compatibility' in t or 'high c' in t:
                print(f'  font={s["font"]:20s} size={s["size"]:5.1f}  text="{t}"')

# Check JSON report
with open('C:/Users/A/lo/layout_diff/tests/reports/tc01_sample.json', encoding='utf-8') as f:
    diffs = json.load(f)
print("\n=== Report: entries with 'lightweight' ===")
for d in diffs:
    lt = d.get('line_text', '')
    if 'lightweight' in lt:
        print(f"  type={d['type']:20s} text=\"{lt}\"")
