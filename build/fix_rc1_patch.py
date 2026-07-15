"""RC1 fix: patch 'fony family' to 'Calibri' in the test docx, regenerate LO PDF, compare."""
import zipfile, shutil, os, subprocess, json
from pathlib import Path

ROOT = Path('C:/Users/A/lo/layout_diff')
DOCX_SRC = ROOT / 'tests/test_docs/tc01_sample.docx'
DOCX_PATCHED = ROOT / 'tests/test_docs/tc01_sample_patched.docx'
LO_INSTDIR = ROOT.parent / 'libo-core/instdir'
SOFFICE = LO_INSTDIR / 'program/soffice.exe'

# 1. Patch the docx: replace every occurrence of "fony family" with "Calibri"
print('=== Step 1: Patching "fony family" → "Calibri" ===')
shutil.copy(DOCX_SRC, DOCX_PATCHED)
count = 0
with zipfile.ZipFile(DOCX_PATCHED, 'r') as zin:
    files = {n: zin.read(n) for n in zin.namelist()}
for name, data in files.items():
    new_data = data.replace(b'fony family', b'Calibri')
    if new_data != data:
        count += data.count(b'fony family')
with zipfile.ZipFile(DOCX_PATCHED, 'w', zipfile.ZIP_DEFLATED) as zout:
    for name, data in files.items():
        new_data = data.replace(b'fony family', b'Calibri')
        zout.writestr(name, new_data)
print(f'  Replaced {count} occurrences in {DOCX_PATCHED}')

# 2. Generate LO PDF from patched docx
print('\n=== Step 2: LO PDF export (patched) ===')
env = os.environ.copy()
env['SAL_DISABLE_OPENCL'] = '1'
env['SAL_USE_VCLPLUGIN'] = 'svp'
result = subprocess.run(
    [str(SOFFICE), '--headless', '--norestore', '--nofirststartwizard',
     '--convert-to', 'pdf', '--outdir', str(ROOT / 'tests/lo_pdf'), str(DOCX_PATCHED)],
    env=env, capture_output=True, text=True, timeout=120
)
pdf_path = ROOT / 'tests/lo_pdf/tc01_sample_patched.pdf'
if pdf_path.exists():
    print(f'  PDF generated: {pdf_path} ({pdf_path.stat().st_size} bytes)')
else:
    print(f'  ERROR: PDF not found. stderr: {result.stderr[:500]}')
    exit(1)

# 3. Run geometry diff
print('\n=== Step 3: Geometry diff (patched vs baseline) ===')
result = subprocess.run(
    ['python', str(ROOT / 'src/pdf_geometry_extractor.py'),
     '--baseline', str(ROOT / 'tests/baseline/tc01_sample_ms.pdf'),
     '--candidate', str(pdf_path),
     '--tolerance', '0.5',
     '--output', str(ROOT / 'tests/reports/tc01_sample_patched')],
    capture_output=True, text=True, timeout=120
)
print(result.stdout)
if result.stderr:
    print('stderr:', result.stderr[:500])

# 4. Compare diff counts
print('\n=== Step 4: Before/After comparison ===')
for label, fname in [('BEFORE (original)', 'tc01_sample.json'),
                      ('AFTER (patched)', 'tc01_sample_patched.json')]:
    path = ROOT / 'tests/reports' / fname
    if not path.exists():
        print(f'  {label}: report not found')
        continue
    with open(path, encoding='utf-8') as f:
        diffs = json.load(f)
    from collections import Counter
    types = Counter(d['type'] for d in diffs)
    severities = Counter(d.get('severity','?') for d in diffs)
    print(f'  {label}: {len(diffs)} diffs — Types: {dict(types)} — Severities: {dict(severities)}')
