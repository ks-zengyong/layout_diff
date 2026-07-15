import fitz

for label, path in [("MS", "tests/baseline/tc01_sample_ms.pdf"),
                     ("LO", "tests/lo_pdf/tc01_sample.pdf")]:
    doc = fitz.open(path)
    print(f"\n=== {label} PDF ===")
    for pi in range(min(2, doc.page_count)):
        page = doc[pi]
        imgs = page.get_image_info()
        print(f"  Page {pi}: {len(imgs)} images")
        for img in imgs[:2]:
            print(f"    image dict: { {k:v for k,v in img.items() if not k.startswith('__')} }")
        drawings = page.get_drawings()
        print(f"  Page {pi}: {len(drawings)} drawings")
        for d in drawings[:2]:
            r = d.get('rect')
            print(f"    drawing rect={[round(x,1) for x in r] if r else 'N/A'} items={len(d.get('items',[]))}")
    doc.close()
