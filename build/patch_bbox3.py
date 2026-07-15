path = r'src/pdf_geometry_extractor.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

# Find the last function/bare code before "if __name__"
# Insert _bbox_iou right before main()
marker = '\ndef main():'
bbox_func = '''

def _bbox_iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1])
    x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    if x2 <= x1 or y2 <= y1:
        return 0.0
    inter = (x2 - x1) * (y2 - y1)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0
'''

if marker in content:
    content = content.replace(marker, bbox_func + marker)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("OK: _bbox_iou inserted before main()")
else:
    print(f"marker not found. Lines near end:")
    lines = content.splitlines()
    for i in range(max(0,len(lines)-10), len(lines)):
        print(f'{i+1}: {lines[i]}')
