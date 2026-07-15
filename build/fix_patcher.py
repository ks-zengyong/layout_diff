"""patch the clean_align.py file to use chr(10) instead of literal newline"""
path = r'build/patch_clean_align.py'
with open(path, encoding='utf-8') as f:
    c = f.read()

new = r"""            full = chr(10).join(l["text"] for l in bb["lines"])
            bl_full_texts.append((bi, bb, full))
        cd_full_texts = []
        for ci, cb in enumerate(cd_blocks):
            full = chr(10).join(l["text"] for l in cb["lines"])"""

if '            full = "\\n".join(l["text"] for l in bb["lines"])' in c:
    c = c.replace(
        '            full = "\\n".join(l["text"] for l in bb["lines"])',
        '            full = chr(10).join(l["text"] for l in bb["lines"])')
    c = c.replace(
        '            full = "\\n".join(l["text"] for l in cb["lines"])',
        '            full = chr(10).join(l["text"] for l in cb["lines"])')
else:
    # literal newline version
    c = c.replace(
        '            full = "\n".join(l["text"] for l in bb["lines"])',
        '            full = chr(10).join(l["text"] for l in bb["lines"])')
    c = c.replace(
        '            full = "\n".join(l["text"] for l in cb["lines"])',
        '            full = chr(10).join(l["text"] for l in cb["lines"])')

with open(path, 'w', encoding='utf-8') as f:
    f.write(c)
print("OK")
