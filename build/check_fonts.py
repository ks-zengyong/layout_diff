import zipfile, re
with zipfile.ZipFile('tests/test_docs/tc01_sample.docx') as z:
    xml = z.read('word/fontTable.xml').decode('utf-8')
names = re.findall(r'w:name="([^"]+)"', xml)
print('Fonts declared in fontTable.xml:')
for n in names:
    print(f'  {n}')
print()
print('"fony family" present:', 'fony family' in [n.lower() for n in names])
print()

# Check document.xml for w:rFonts references
doc_xml = z.read('word/document.xml').decode('utf-8')
font_refs = set(re.findall(r'w:ascii="([^"]+)"', doc_xml))
font_refs.update(re.findall(r'w:hAnsi="([^"]+)"', doc_xml))
font_refs.update(re.findall(r'w:eastAsia="([^"]+)"', doc_xml))
print('Fonts referenced in document.xml:')
for f in sorted(font_refs):
    print(f'  {f}')
print()
print('"fony family" referenced:', 'fony family' in [f.lower() for f in font_refs])
