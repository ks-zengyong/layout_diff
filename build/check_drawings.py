import fitz, json

for label, path in [("MS", "tests/baseline/tc01_sample_ms.pdf"),
                     ("LO", "tests/lo_pdf/tc01_sample.pdf")]:
    doc = fitz.open(path)
    print(f"\n=== {label} PDF ===")

    for pi in range(min(3, doc.page_count)):
        page = doc[pi]
        # Images
        imgs = page.get_image_info()
        print(f"  Page {pi}: {len(imgs)} images")
        for img in imgs[:3]:
            print(f"    image xref={img['xref']} bbox={[round(x,1) for x in img['bbox']]} size={img['width']}x{img['height']}")

        # Drawings / paths (vector graphics)
        drawings = page.get_drawings()
        print(f"  Page {pi}: {len(drawings)} drawings")
        for d in drawings[:3]:
            print(f"    drawing rect={[round(x,1) for x in d['rect']]} fill={d.get('fill','')} stroke={d.get('color','')}")
            items = d.get('items', [])
            for item in items[:2]:
                print(f"      item type={item[0]} close={item[1]} area={item[2]:.1f}")

    doc.close()
