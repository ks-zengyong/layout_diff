path = r'src/pdf_geometry_extractor.py'
with open(path, encoding='utf-8') as f:
    c = f.read()

old_start = '# 图片对比：按 bbox 重合度匹配'
end_marker = "        return diffs\n\n    # ---------- 向后兼容的扁平 API ----------"

si = c.find(old_start)
ei_start = c.find(end_marker, si)
if ei_start < 0:
    print("ERROR: end marker not found")
    exit(1)
ei = ei_start + len("        return diffs\n")

new_block = """        # 图片/图形对比：按序号直接匹配（PDF 元素排列顺序两方一致）
        bl_imgs = bl_spatial.get("images", [])
        cd_imgs = cd_spatial.get("images", [])
        n = min(len(bl_imgs), len(cd_imgs))
        for i in range(n):
            entry = {"type": "IMAGE_DIFF", "element": "image",
                     "baseline_bbox": bl_imgs[i]["bbox"],
                     "candidate_bbox": cd_imgs[i]["bbox"]}
            has_diff = False
            for dim, idx in [("X", 0), ("Y", 1), ("W", 2), ("H", 3)]:
                bl_bb = bl_imgs[i]["bbox"]; cd_bb = cd_imgs[i]["bbox"]
                if dim in ("W", "H"):
                    db = bl_bb[2]-bl_bb[0] if dim=="W" else bl_bb[3]-bl_bb[1]
                    dc = cd_bb[2]-cd_bb[0] if dim=="W" else cd_bb[3]-cd_bb[1]
                else:
                    db = bl_bb[idx]; dc = cd_bb[idx]
                if abs(db - dc) > self.tolerance:
                    entry["delta_" + dim.lower() + "_pt"] = round(db - dc, 3)
                    has_diff = True
            if has_diff:
                diffs.append(entry)
        for i in range(n, len(bl_imgs)):
            diffs.append({"type": "IMAGE_MISSING", "element": "image", "baseline_bbox": bl_imgs[i]["bbox"]})
        for i in range(n, len(cd_imgs)):
            diffs.append({"type": "IMAGE_EXTRA", "element": "image", "candidate_bbox": cd_imgs[i]["bbox"]})
        bl_draws = bl_spatial.get("drawings", [])
        cd_draws = cd_spatial.get("drawings", [])
        nd = min(len(bl_draws), len(cd_draws))
        for i in range(nd):
            entry = {"type": "DRAWING_DIFF", "element": "drawing",
                     "baseline_rect": bl_draws[i]["rect"], "candidate_rect": cd_draws[i]["rect"]}
            has_diff = False
            for dim, idx in [("X", 0), ("Y", 1), ("W", 2), ("H", 3)]:
                bl_r = bl_draws[i]["rect"]; cd_r = cd_draws[i]["rect"]
                if dim in ("W", "H"):
                    db = bl_r[2]-bl_r[0] if dim=="W" else bl_r[3]-bl_r[1]
                    dc = cd_r[2]-cd_r[0] if dim=="W" else cd_r[3]-cd_r[1]
                else:
                    db = bl_r[idx]; dc = cd_r[idx]
                if abs(db - dc) > self.tolerance:
                    entry["delta_" + dim.lower() + "_pt"] = round(db - dc, 3)
                    has_diff = True
            if has_diff:
                diffs.append(entry)
        for i in range(nd, len(bl_draws)):
            diffs.append({"type": "DRAWING_MISSING", "element": "drawing", "baseline_rect": bl_draws[i]["rect"]})
        for i in range(nd, len(cd_draws)):
            diffs.append({"type": "DRAWING_EXTRA", "element": "drawing", "candidate_rect": cd_draws[i]["rect"]})

        return diffs
"""

c = c[:si] + new_block + c[ei:]
with open(path, 'w', encoding='utf-8') as f:
    f.write(c)
print("OK: spatial comparison updated to order-based matching")
