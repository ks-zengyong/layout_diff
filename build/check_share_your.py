import fitz, json

for label, path in [("MS", "tests/baseline/tc01_sample_ms.pdf"),
                     ("LO", "tests/lo_pdf/tc01_sample.pdf")]:
    doc = fitz.open(path)
    page = doc[0]
    text = page.get_text('dict')
    print(f"\n=== {label} blocks containing 'Share your' ===")
    for bi, b in enumerate(text['blocks']):
        if b.get('type') != 0: continue
        bt = ''.join(s['text'] for l in b['lines'] for s in l['spans'])
        if 'Share your' not in bt: continue
        print(f"  Block {bi}: bbox={[round(x,1) for x in b['bbox']]}")
        for li, l in enumerate(b['lines']):
            lt = ''.join(s['text'] for s in l['spans'])
            print(f"    Line {li}: bbox={[round(x,1) for x in l['bbox']]}  font={l['spans'][0]['font'] if l['spans'] else '?'}  text=\"{lt}\"")
