import fitz

for label,path in [("MS","tests/baseline/tc01_sample_ms.pdf"),
                    ("LO","tests/lo_pdf/tc01_sample.pdf")]:
    doc = fitz.open(path)
    page = doc[0]
    text = page.get_text('dict')
    targets = [(i,b) for i,b in enumerate(text['blocks'])
               if b.get('type')==0
               and any('Share your' in s['text']
                       for l in b['lines'] for s in l['spans'])]
    for bi, block in targets:
        print(f"\n=== {label} PDF, block index {bi} ===")
        for li, l in enumerate(block['lines']):
            t = "".join(s['text'] for s in l['spans'])
            print(f"  L{li}: {repr(t)}")
