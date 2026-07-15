path = r'src/pdf_geometry_extractor.py'
with open(path, encoding='utf-8') as f:
    c = f.read()

# Find _compare_page_blocks method start
start = c.find('    def _compare_page_blocks(self, page: int,')
# Find next method after it
next_method = c.find('\n    def ', start + 100)
if next_method < 0:
    next_method = c.find('\n    # ----------', start + 100)
if next_method < 0:
    next_method = c.find('\n    def _compare_spatial', start + 100)

old_body = c[start:next_method]

new_body = '''    def _compare_page_blocks(self, page: int,
                             bl_blocks: List[Dict], cd_blocks: List[Dict]) -> PageDiff:
        page_diff = PageDiff(page)

        import difflib

        # 按段落（block）拼接完整文本，做 block 级对齐
        bl_full_texts = []  # (bi, bb, full_text)
        for bi, bb in enumerate(bl_blocks):
            full = "\n".join(l["text"] for l in bb["lines"])
            bl_full_texts.append((bi, bb, full))
        cd_full_texts = []
        for ci, cb in enumerate(cd_blocks):
            full = "\n".join(l["text"] for l in cb["lines"])
            cd_full_texts.append((ci, cb, full))

        bl_flat = [x[2] for x in bl_full_texts]
        cd_flat = [x[2] for x in cd_full_texts]
        matcher = difflib.SequenceMatcher(None, bl_flat, cd_flat)

        for tag, bi1, bi2, cj1, cj2 in matcher.get_opcodes():
            if tag == "equal":
                for k in range(bi2 - bi1):
                    bi, bb, bfull = bl_full_texts[bi1 + k]
                    ci, cb, cfull = cd_full_texts[cj1 + k]
                    bd = BlockDiff(page, bi, bfull.replace("", ""))  # hack: remove "" to keep newline
                    bd.baseline_block_bbox = bb["block_bbox"]
                    bd.candidate_block_bbox = cb["block_bbox"]
                    bl_lines = bb["lines"]; cd_lines = cb["lines"]
                    if len(bl_lines) == len(cd_lines):
                        for li, (bl, cd) in enumerate(zip(bl_lines, cd_lines)):
                            item = self._diff_single_line(page, li, bl, cd)
                            if item: bd.line_diffs.append(item)
                    else:
                        # 行数不同（断行差异）：子对齐
                        sub_bl = [l["text"] for l in bl_lines]
                        sub_cd = [l["text"] for l in cd_lines]
                        sm = difflib.SequenceMatcher(None, sub_bl, sub_cd)
                        for stag2, si1, si2, sj1, sj2 in sm.get_opcodes():
                            if stag2 == "equal":
                                for k2 in range(si2 - si1):
                                    item = self._diff_single_line(page, si1+k2, bl_lines[si1+k2], cd_lines[sj1+k2])
                                    if item: bd.line_diffs.append(item)
                            elif stag2 == "delete":
                                for k2 in range(si1, si2):
                                    bd.missing_lines.append({"text": bl_lines[k2]["text"], "bbox": bl_lines[k2]["bbox"]})
                            elif stag2 == "insert":
                                for k2 in range(sj1, sj2):
                                    bd.extra_lines.append({"text": cd_lines[k2]["text"], "bbox": cd_lines[k2]["bbox"]})
                            elif stag2 == "replace":
                                for k2 in range(si1, si2):
                                    bd.missing_lines.append({"text": bl_lines[k2]["text"], "bbox": bl_lines[k2]["bbox"]})
                                for k2 in range(sj1, sj2):
                                    bd.extra_lines.append({"text": cd_lines[k2]["text"], "bbox": cd_lines[k2]["bbox"]})
                    if bd.line_diffs or bd.missing_lines or bd.extra_lines:
                        bd.severity = self._block_severity(bd)
                        page_diff.block_diffs.append(bd)
            elif tag == "delete":
                for k in range(bi1, bi2):
                    bi, bb, bfull = bl_full_texts[k]
                    bd = BlockDiff(page, bi, bfull.replace("", ""))
                    bd.baseline_block_bbox = bb["block_bbox"]
                    for l in bb["lines"]:
                        bd.missing_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)
            elif tag == "insert":
                for k in range(cj1, cj2):
                    ci, cb, cfull = cd_full_texts[k]
                    bd = BlockDiff(page, ci, cfull.replace("", ""))
                    bd.candidate_block_bbox = cb["block_bbox"]
                    for l in cb["lines"]:
                        bd.extra_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)
            elif tag == "replace":
                # 段落文本不同但位置对应：逐行子对齐
                for k in range(min(bi2 - bi1, cj2 - cj1)):
                    bi, bb, bfull = bl_full_texts[bi1 + k]
                    ci, cb, cfull = cd_full_texts[cj1 + k]
                    bd = BlockDiff(page, bi, bfull.replace("", ""))
                    bd.baseline_block_bbox = bb["block_bbox"]
                    bd.candidate_block_bbox = cb["block_bbox"]
                    sub_bl = [l["text"] for l in bb["lines"]]
                    sub_cd = [l["text"] for l in cb["lines"]]
                    sm = difflib.SequenceMatcher(None, sub_bl, sub_cd)
                    for stag2, si1, si2, sj1, sj2 in sm.get_opcodes():
                        if stag2 == "equal":
                            for k2 in range(si2 - si1):
                                item = self._diff_single_line(page, si1+k2, bb["lines"][si1+k2], cb["lines"][sj1+k2])
                                if item: bd.line_diffs.append(item)
                        elif stag2 == "delete":
                            for k2 in range(si1, si2):
                                bd.missing_lines.append({"text": bb["lines"][k2]["text"], "bbox": bb["lines"][k2]["bbox"]})
                        elif stag2 == "insert":
                            for k2 in range(sj1, sj2):
                                bd.extra_lines.append({"text": cb["lines"][k2]["text"], "bbox": cb["lines"][k2]["bbox"]})
                        elif stag2 == "replace":
                            for k2 in range(si1, si2):
                                bd.missing_lines.append({"text": bb["lines"][k2]["text"], "bbox": bb["lines"][k2]["bbox"]})
                            for k2 in range(sj1, sj2):
                                bd.extra_lines.append({"text": cb["lines"][k2]["text"], "bbox": cb["lines"][k2]["bbox"]})
                    if bd.line_diffs or bd.missing_lines or bd.extra_lines:
                        bd.severity = self._block_severity(bd)
                        page_diff.block_diffs.append(bd)

        return page_diff
'''

c = c[:start] + new_body + c[next_method:]
with open(path, 'w', encoding='utf-8') as f:
    f.write(c)
print("OK: clean block-level alignment — no more duplicate reporting")
