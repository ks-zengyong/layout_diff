import fitz

for label, path in [
    ("MS", r"C:\Users\A\lo\layout_diff\tests\baseline\tc01_sample_ms.pdf"),
    ("LO", r"C:\Users\A\lo\layout_diff\tests\lo_pdf\tc01_sample.pdf"),
]:
    doc = fitz.open(path)
    page = doc[0]
    print("===", label, "===")
    for bi, b in enumerate(page.get_text("dict")["blocks"]):
        if b.get("type") != 0:
            continue
        for li, line in enumerate(b.get("lines", [])):
            spans = line["spans"]
            t = "".join(s["text"] for s in spans)
            if "Welcome" in t or t.startswith("WPS Office") or "lightweight" in t:
                bb = line["bbox"]
                print(
                    f"  b{bi} l{li}: y0={bb[1]:.2f} h={bb[3]-bb[1]:.3f} "
                    f"fonts={[(s['font'], s['size'], round(s['bbox'][3]-s['bbox'][1], 2)) for s in spans]}"
                )
                print(f"    text={t[:70]!r}")
