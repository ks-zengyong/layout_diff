"""用于替换 _align_lines — 把 replace 操作也纳入 matched 配对"""
def smart_align_lines(bl_lines, cd_lines):
    import difflib
    bl_texts = [l["text"] for l in bl_lines]
    cd_texts = [l["text"] for l in cd_lines]
    matcher = difflib.SequenceMatcher(None, bl_texts, cd_texts)
    pairs = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                pairs.append({"type": "match", "idx_bl": i1+k, "bl": bl_lines[i1+k], "cd": cd_lines[j1+k]})
        elif tag == "delete":
            for k in range(i1, i2):
                pairs.append({"type": "missing_in_candidate", "bl": bl_lines[k]})
        elif tag == "insert":
            for k in range(j1, j2):
                pairs.append({"type": "extra_in_candidate", "cd": cd_lines[k]})
        elif tag == "replace":
            # replace = 内容不同 + 行数可能不同。走对齐匹配
            n_r = min(i2 - i1, j2 - j1)
            for k in range(n_r):
                pairs.append({"type": "match", "idx_bl": i1+k, "bl": bl_lines[i1+k], "cd": cd_lines[j1+k]})
            for k in range(n_r, i2 - i1):
                pairs.append({"type": "missing_in_candidate", "bl": bl_lines[i1+k]})
            for k in range(n_r, j2 - j1):
                pairs.append({"type": "extra_in_candidate", "cd": cd_lines[j1+k]})
    return pairs
