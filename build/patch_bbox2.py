path = r'src/pdf_geometry_extractor.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

old = '''    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");


# ---------------------------------------------------------------------------
# 命令行入口
# ---------------------------------------------------------------------------'''

new = '''    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");


def _bbox_iou(a, b):
    """两个 bbox 的交并比 (IoU)"""
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1])
    x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    if x2 <= x1 or y2 <= y1:
        return 0.0
    inter = (x2 - x1) * (y2 - y1)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


# ---------------------------------------------------------------------------
# 命令行入口
# ---------------------------------------------------------------------------'''

count = content.count(old)
if count == 1:
    content = content.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("OK: _bbox_iou added")
else:
    print(f"Found {count} matches, expected 1")
