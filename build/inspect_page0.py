import fitz

ms = fitz.open(r"C:\Users\A\lo\layout_diff\tests\baseline\tc01_sample_ms.pdf")
lo = fitz.open(r"C:\Users\A\lo\layout_diff\tests\lo_pdf\tc01_sample.pdf")
print("page size MS", ms[0].rect, "LO", lo[0].rect)
for label, doc in [("MS", ms), ("LO", lo)]:
    print("===", label, "first lines ===")
    n = 0
    for b in doc[0].get_text("dict")["blocks"]:
        if b.get("type") != 0:
            continue
        for line in b["lines"]:
            t = "".join(s["text"] for s in line["spans"])
            s0 = line["spans"][0]
            bb = line["bbox"]
            print(
                f"  y0={bb[1]:7.2f} h={bb[3]-bb[1]:6.2f} "
                f"font={s0['font']:20s} sz={s0['size']:5.1f} {t[:55]!r}"
            )
            n += 1
            if n >= 12:
                break
        if n >= 12:
            break
