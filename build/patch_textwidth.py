path = r"C:\Users\A\lo\libo-core\vcl\source\outdev\text.cxx"
with open(path, encoding='utf-8') as f:
    content = f.read()

old = '''{
    double nWidth = GetTextWidthDouble(rStr, nIndex, nLen, pLayoutCache, pSalLayoutCache);
    return basegfx::fround<tools::Long>(nWidth);
}'''

new = '''{
    double nWidth = GetTextWidthDouble(rStr, nIndex, nLen, pLayoutCache, pSalLayoutCache);
    // HARDCODE: +5% width to test if line-breaking diff is from narrower LO glyphs.
    nWidth *= 1.05;
    return basegfx::fround<tools::Long>(nWidth);
}'''

count = content.count(old)
if count >= 1:
    content = content.replace(old, new, 1)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"OK: patched (found {count} occurrences)")
else:
    print("ERROR: not found")
    # try to find similar
    lines = content.splitlines()
    for i, line in enumerate(lines):
        if 'GetTextWidthDouble' in line:
            snippet = '\n'.join(lines[max(0,i-2):i+6])
            print(f"\nMatch near line {i+1}:\n{snippet}")
