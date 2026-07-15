path = r'src/pdf_geometry_extractor.py'
with open(path, encoding='utf-8') as f:
    c = f.read()

# Replace entire _compare_page_blocks with paragraph-level matching
old_start = '    def _compare_page_blocks(self, page: int,\n                             bl_blocks: List[Dict], cd_blocks: List[Dict]) -> PageDiff:'
old_end = '        return page_diff\n\n'

si = c.find(old_start)
if si < 0:
    print("ERROR: _compare_page_blocks not found")
    exit(1)
# find the method body end (next def or class at same indent level)
rest = c[si:]
lines = rest.splitlines(True)
i = len(lines)
for j in range(4, len(lines)):
    if lines[j].startswith('    def ') or lines[j].startswith('    class '):
        i = j
        break
old_body = ''.join(lines[:i])

new_body = '''    def _compare_page_blocks(self, page: int,
                             bl_blocks: List[Dict], cd_blocks: List[Dict]) -> PageDiff:
        page_diff = PageDiff(page)

        # 以整个 block（段落）为单位匹配：拼接每个 block 的所有行文本，
        # 用 SequenceMatcher 在 block 级别做对齐。
        import difflib
        bl_block_texts = []
        for bb in bl_blocks:
            full = "".join(l["text"] for l in bb["lines"])
            bl_block_texts.append(full)
        cd_block_texts = []
        for cb in cd_blocks:
            full = "".join(l["text"] for l in cb["lines"])
            cd_block_texts.append(full)

        matcher = difflib.SequenceMatcher(None, bl_block_texts, cd_block_texts)
        for tag, bi1, bi2, cj1, cj2 in matcher.get_opcodes():
            if tag == "equal":
                for k in range(bi2 - bi1):
                    bb = bl_blocks[bi1 + k]; cb = cd_blocks[cj1 + k]
                    bd = BlockDiff(page, bi1 + k, bb["block_text"])
                    bd.baseline_block_bbox = bb["block_bbox"]
                    bd.candidate_block_bbox = cb["block_bbox"]
                    # 逐行对比位置（行数相同时逐对匹配，不同时报 MISSING/EXTRA）
                    bl_lines = bb["lines"]; cd_lines = cb["lines"]
                    if len(bl_lines) == len(cd_lines):
                        for li, (bl, cd) in enumerate(zip(bl_lines, cd_lines)):
                            item = self._diff_single_line(page, li, bl, cd)
                            if item:
                                bd.line_diffs.append(item)
                            # also check line text mismatch
                            if bl["text"] != cd["text"]:
                                bd.missing_lines.append({"text": bl["text"], "bbox": bl["bbox"]})
                                bd.extra_lines.append({"text": cd["text"], "bbox": cd["bbox"]})
                    else:
                        # 行数不同但 block 文本相同 → 按行作子对齐
                        sub_bl = [l["text"] for l in bl_lines]
                        sub_cd = [l["text"] for l in cd_lines]
                        sm = difflib.SequenceMatcher(None, sub_bl, sub_cd)
                        for stag, si1, si2, sj1, sj2 in sm.get_opcodes():
                            if stag == "equal":
                                for k in range(si2 - si1):
                                    item = self._diff_single_line(page, si1+k, bl_lines[si1+k], cd_lines[sj1+k])
                                    if item: bd.line_diffs.append(item)
                            elif stag == "delete":
                                for k in range(si1, si2):
                                    bd.missing_lines.append({"text": bl_lines[k]["text"], "bbox": bl_lines[k]["bbox"]})
                            elif stag == "insert":
                                for k in range(sj1, sj2):
                                    bd.extra_lines.append({"text": cd_lines[k]["text"], "bbox": cd_lines[k]["bbox"]})
                            elif stag == "replace":
                                n = min(si2-si1, sj2-sj1)
                                for k in range(n):
                                    item = self._diff_single_line(page, si1+k, bl_lines[si1+k], cd_lines[sj1+k])
                                    if item: bd.line_diffs.append(item)
                                for k in range(n, si2-si1):
                                    bd.missing_lines.append({"text": bl_lines[si1+k]["text"], "bbox": bl_lines[si1+k]["bbox"]})
                                for k in range(n, sj2-sj1):
                                    bd.extra_lines.append({"text": cd_lines[sj1+k]["text"], "bbox": cd_lines[sj1+k]["bbox"]})
                    if bd.line_diffs or bd.missing_lines or bd.extra_lines:
                        bd.severity = self._block_severity(bd)
                        page_diff.block_diffs.append(bd)
            elif tag == "delete":
                for k in range(bi1, bi2):
                    bb = bl_blocks[k]
                    bd = BlockDiff(page, k, bb["block_text"])
                    bd.baseline_block_bbox = bb["block_bbox"]
                    for l in bb["lines"]:
                        bd.missing_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)
            elif tag == "insert":
                for k in range(cj1, cj2):
                    cb = cd_blocks[k]
                    bd = BlockDiff(page, k, cb["block_text"])
                    bd.candidate_block_bbox = cb["block_bbox"]
                    for l in cb["lines"]:
                        bd.extra_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)
            elif tag == "replace":
                # block 内容不同但位置对应：子对齐行
                import difflib as _d
                n_match = min(bi2-bi1, cj2-cj1)
                for k in range(n_match):
                    bb = bl_blocks[bi1+k]; cb = cd_blocks[cj1+k]
                    bd = BlockDiff(page, bi1+k, bb["block_text"])
                    bd.baseline_block_bbox = bb["block_bbox"]
                    bd.candidate_block_bbox = cb["block_bbox"]
                    sub_bl = [l["text"] for l in bb["lines"]]
                    sub_cd = [l["text"] for l in cb["lines"]]
                    sm = _d.SequenceMatcher(None, sub_bl, sub_cd)
                    for stag, si1, si2, sj1, sj2 in sm.get_opcodes():
                        if stag == "equal":
                            for k2 in range(si2-si1):
                                item = self._diff_single_line(page, si1+k2, bb["lines"][si1+k2], cb["lines"][sj1+k2])
                                if item: bd.line_diffs.append(item)
                        elif stag == "delete":
                            for k2 in range(si1, si2):
                                bd.missing_lines.append({"text": bb["lines"][k2]["text"], "bbox": bb["lines"][k2]["bbox"]})
                        elif stag == "insert":
                            for k2 in range(sj1, sj2):
                                bd.extra_lines.append({"text": cb["lines"][k2]["text"], "bbox": cb["lines"][k2]["bbox"]})
                        elif stag == "replace":
                            n2 = min(si2-si1, sj2-sj1)
                            for k2 in range(n2):
                                item = self._diff_single_line(page, si1+k2, bb["lines"][si1+k2], cb["lines"][sj1+k2])
                                if item: bd.line_diffs.append(item)
                                if bb["lines"][si1+k2]["text"] != cb["lines"][sj1+k2]["text"]:
                                    bd.missing_lines.append({"text": bb["lines"][si1+k2]["text"], "bbox": bb["lines"][si1+k2]["bbox"]})
                                    bd.extra_lines.append({"text": cb["lines"][sj1+k2]["text"], "bbox": cb["lines"][sj1+k2]["bbox"]})
                            for k2 in range(n2, si2-si1):
                                bd.missing_lines.append({"text": bb["lines"][si1+k2]["text"], "bbox": bb["lines"][si1+k2]["bbox"]})
                            for k2 in range(n2, sj2-sj1):
                                bd.extra_lines.append({"text": cb["lines"][sj1+k2]["text"], "bbox": cb["lines"][sj1+k2]["bbox"]})
                    if bd.line_diffs or bd.missing_lines or bd.extra_lines:
                        bd.severity = self._block_severity(bd)
                        page_diff.block_diffs.append(bd)
                for k in range(n_match, bi2-bi1):
                    bb = bl_blocks[bi1+k]
                    bd = BlockDiff(page, bi1+k, bb["block_text"])
                    bd.baseline_block_bbox = bb["block_bbox"]
                    for l in bb["lines"]:
                        bd.missing_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)
                for k in range(n_match, cj2-cj1):
                    cb = cd_blocks[cj1+k]
                    bd = BlockDiff(page, cj1+k, cb["block_text"])
                    bd.candidate_block_bbox = cb["block_bbox"]
                    for l in cb["lines"]:
                        bd.extra_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)

        return page_diff

'''

c = c[:si] + new_body + c[si+len(old_body):]
with open(path, 'w', encoding='utf-8') as f:
    f.write(c)
print("OK: paragraph-level block matching")
