path = r'src/pdf_geometry_extractor.py'
with open(path, encoding='utf-8') as f:
    c = f.read()

old = '''                # replace 块内的行需要按文本相似度重新配对（类似 git diff），
                # 不能简单按位置 1:1 匹配。
                sub_bl = [all_bl[k][1]["text"] for k in range(i1, i2)]
                sub_cd = [all_cd[k][1]["text"] for k in range(j1, j2)]
                sub_matcher = difflib.SequenceMatcher(None, sub_bl, sub_cd)
                for stag, si1, si2, sj1, sj2 in sub_matcher.get_opcodes():
                    if stag == "equal":
                        for k in range(si2 - si1):
                            bi, bl_line = all_bl[i1 + si1 + k]
                            ci, cd_line = all_cd[j1 + sj1 + k]
                            bd = get_block(bi, bl_line["text"])
                            item = self._diff_single_line(page, i1 + si1 + k, bl_line, cd_line)
                            if item:
                                bd.line_diffs.append(item)
                    elif stag == "delete":
                        for k in range(si1, si2):
                            bi, bl_line = all_bl[i1 + k]
                            bd = get_block(bi, bl_line["text"])
                            bd.missing_lines.append({"text": bl_line["text"], "bbox": bl_line["bbox"]})
                    elif stag == "insert":
                        for k in range(sj1, sj2):
                            ci, cd_line = all_cd[j1 + k]
                            bd = get_block(ci, cd_line["text"])
                            bd.extra_lines.append({"text": cd_line["text"], "bbox": cd_line["bbox"]})
                    elif stag == "replace":
                        # 子命中仍有 replace：两边行数不同且内容不同的复杂情况，
                        # 保守处理：全部报告为 MISSING + EXTRA
                        for k in range(si1, si2):
                            bi, bl_line = all_bl[i1 + k]
                            bd = get_block(bi, bl_line["text"])
                            bd.missing_lines.append({"text": bl_line["text"], "bbox": bl_line["bbox"]})
                        for k in range(sj1, sj2):
                            ci, cd_line = all_cd[j1 + k]
                            bd = get_block(ci, cd_line["text"])
                            bd.extra_lines.append({"text": cd_line["text"], "bbox": cd_line["bbox"]})'''

new = '''                # replace 块内按文本相似度重新配对（语义级，类似 git diff）
                sub_bl = [all_bl[k][1] for k in range(i1, i2)]
                sub_cd = [all_cd[k][1] for k in range(j1, j2)]
                bl_texts = [l["text"] for l in sub_bl]
                cd_texts = [l["text"] for l in sub_cd]
                sub_matcher = difflib.SequenceMatcher(None, bl_texts, cd_texts)
                for stag, si1, si2, sj1, sj2 in sub_matcher.get_opcodes():
                    if stag == "equal":
                        for k in range(si2 - si1):
                            bl_line = sub_bl[si1 + k]; cd_line = sub_cd[sj1 + k]
                            bi = all_bl[i1 + si1 + k][0]
                            bd = get_block(bi, bl_line["text"])
                            item = self._diff_single_line(page, i1 + si1 + k, bl_line, cd_line)
                            if item: bd.line_diffs.append(item)
                    elif stag == "delete":
                        for k in range(si1, si2):
                            bi = all_bl[i1 + k][0]; bl_line = sub_bl[k]
                            bd = get_block(bi, bl_line["text"])
                            bd.missing_lines.append({"text": bl_line["text"], "bbox": bl_line["bbox"]})
                    elif stag == "insert":
                        for k in range(sj1, sj2):
                            ci = all_cd[j1 + k][0]; cd_line = sub_cd[k]
                            bd = get_block(ci, cd_line["text"])
                            bd.extra_lines.append({"text": cd_line["text"], "bbox": cd_line["bbox"]})
                    elif stag == "replace":
                        n_rep = min(si2 - si1, sj2 - sj1)
                        import difflib as _d
                        for k in range(n_rep):
                            bl_line = sub_bl[si1 + k]; cd_line = sub_cd[sj1 + k]
                            ratio = _d.SequenceMatcher(None, bl_line["text"], cd_line["text"]).ratio()
                            if ratio > 0.4:
                                bi = all_bl[i1 + si1 + k][0]
                                bd = get_block(bi, bl_line["text"])
                                item = self._diff_single_line(page, i1 + si1 + k, bl_line, cd_line)
                                if item: bd.line_diffs.append(item)
                            else:
                                bi = all_bl[i1 + si1 + k][0]
                                bd = get_block(bi, bl_line["text"])
                                bd.missing_lines.append({"text": bl_line["text"], "bbox": bl_line["bbox"]})
                                ci = all_cd[j1 + sj1 + k][0]
                                cb = get_block(ci, cd_line["text"])
                                cb.extra_lines.append({"text": cd_line["text"], "bbox": cd_line["bbox"]})
                        for k in range(n_rep, si2 - si1):
                            bi = all_bl[i1 + si1 + k][0]; bl_line = sub_bl[si1 + k]
                            bd = get_block(bi, bl_line["text"])
                            bd.missing_lines.append({"text": bl_line["text"], "bbox": bl_line["bbox"]})
                        for k in range(n_rep, sj2 - sj1):
                            ci = all_cd[j1 + sj1 + k][0]; cd_line = sub_cd[sj1 + k]
                            bd = get_block(ci, cd_line["text"])
                            bd.extra_lines.append({"text": cd_line["text"], "bbox": cd_line["bbox"]})'''

if old in c:
    c = c.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(c)
    print("OK")
else:
    print("NOT FOUND")
