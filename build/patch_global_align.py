path = r'src/pdf_geometry_extractor.py'
with open(path, encoding='utf-8') as f:
    c = f.read()

# ── 替换 _compare_page_blocks + _compare_lines_in_block + _align_lines ──

old1 = '    def _compare_page_blocks(self, page: int,\n                             bl_blocks: List[Dict], cd_blocks: List[Dict]) -> PageDiff:\n        page_diff = PageDiff(page)\n\n        # 逐块对比：按 block_id 对齐（PDF 块序号在两方一般一致）\n        max_b = max(len(bl_blocks), len(cd_blocks))\n        for bi in range(max_b):\n            bl_block = bl_blocks[bi] if bi < len(bl_blocks) else None\n            cd_block = cd_blocks[bi] if bi < len(cd_blocks) else None\n\n            if bl_block is None and cd_block is None:\n                continue\n\n            block_text = ""\n            if bl_block:\n                block_text = bl_block["block_text"]\n            elif cd_block:\n                block_text = cd_block["block_text"]\n\n            bd = BlockDiff(page, bi, block_text)\n\n            if bl_block:\n                bd.baseline_block_bbox = bl_block["block_bbox"]\n                bl_lines = bl_block["lines"]\n            else:\n                bl_lines = []\n\n            if cd_block:\n                bd.candidate_block_bbox = cd_block["block_bbox"]\n                cd_lines = cd_block["lines"]\n            else:\n                cd_lines = []\n\n            # 块内逐行对比\n            if bl_lines and cd_lines:\n                self._compare_lines_in_block(bd, bl_lines, cd_lines)\n            elif bl_lines and not cd_lines:\n                for l in bl_lines:\n                    bd.missing_lines.append({"text": l["text"], "bbox": l["bbox"]})\n            elif cd_lines and not bl_lines:\n                for l in cd_lines:\n                    bd.extra_lines.append({"text": l["text"], "bbox": l["bbox"]})\n\n            # 只在有差异时保留此 block\n            if bd.line_diffs or bd.missing_lines or bd.extra_lines:\n                bd.severity = self._block_severity(bd)\n                page_diff.block_diffs.append(bd)\n\n        return page_diff'

new1 = """\
    def _compare_page_blocks(self, page: int,
                             bl_blocks: List[Dict], cd_blocks: List[Dict]) -> PageDiff:
        page_diff = PageDiff(page)

        # 将整个页面的所有行扁平化（保留 block_id 归属）
        all_bl = []  # (block_id, line_dict)
        all_cd = []
        for bl_block in bl_blocks:
            for line in bl_block["lines"]:
                all_bl.append((bl_block["block_id"], line))
        for cd_block in cd_blocks:
            for line in cd_block["lines"]:
                all_cd.append((cd_block["block_id"], line))

        # 全局文本序列对齐
        import difflib
        bl_texts = [l[1]["text"] for l in all_bl]
        cd_texts = [l[1]["text"] for l in all_cd]
        matcher = difflib.SequenceMatcher(None, bl_texts, cd_texts)

        # 按 block_id 聚合结果
        blocks: Dict[int, BlockDiff] = {}
        def get_block(bid, default_text=""):
            if bid not in blocks:
                blocks[bid] = BlockDiff(page, bid, default_text)
            return blocks[bid]

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for k in range(i2 - i1):
                    bi, bl_line = all_bl[i1 + k]
                    ci, cd_line = all_cd[j1 + k]
                    bd = get_block(bi, bl_line["text"])
                    item = self._diff_single_line(page, i1 + k, bl_line, cd_line)
                    if item:
                        bd.line_diffs.append(item)
            elif tag == "delete":
                for k in range(i1, i2):
                    bi, bl_line = all_bl[k]
                    bd = get_block(bi, bl_line["text"])
                    bd.missing_lines.append({"text": bl_line["text"], "bbox": bl_line["bbox"]})
            elif tag == "insert":
                for k in range(j1, j2):
                    ci, cd_line = all_cd[k]
                    bd = get_block(ci, cd_line["text"])
                    bd.extra_lines.append({"text": cd_line["text"], "bbox": cd_line["bbox"]})
            elif tag == "replace":
                n_match = min(i2 - i1, j2 - j1)
                for k in range(n_match):
                    bi, bl_line = all_bl[i1 + k]
                    ci, cd_line = all_cd[j1 + k]
                    bd = get_block(bi, bl_line["text"])
                    item = self._diff_single_line(page, i1 + k, bl_line, cd_line)
                    if item:
                        bd.line_diffs.append(item)
                for k in range(n_match, i2 - i1):
                    bi, bl_line = all_bl[i1 + k]
                    bd = get_block(bi, bl_line["text"])
                    bd.missing_lines.append({"text": bl_line["text"], "bbox": bl_line["bbox"]})
                for k in range(n_match, j2 - j1):
                    ci, cd_line = all_cd[j1 + k]
                    bd = get_block(ci, cd_line["text"])
                    bd.extra_lines.append({"text": cd_line["text"], "bbox": cd_line["bbox"]})

        # 补充 block 的 bbox 信息
        block_info = {}
        for bl_block in bl_blocks:
            block_info[bl_block["block_id"]] = {"bl_bbox": bl_block["block_bbox"],
                                                  "bl_text": bl_block["block_text"]}
        for cd_block in cd_blocks:
            info = block_info.setdefault(cd_block["block_id"], {})
            info["cd_bbox"] = cd_block["block_bbox"]
            if "bl_text" not in info:
                info["bl_text"] = cd_block["block_text"]

        for bid, bd in sorted(blocks.items()):
            info = block_info.get(bid, {})
            bd.block_text = info.get("bl_text", bd.block_text)
            bd.baseline_block_bbox = info.get("bl_bbox")
            bd.candidate_block_bbox = info.get("cd_bbox")
            if bd.line_diffs or bd.missing_lines or bd.extra_lines:
                bd.severity = self._block_severity(bd)
                page_diff.block_diffs.append(bd)

        return page_diff"""

if old1 not in c:
    print("ERROR: old1 not found")
    # find approximate
    idx = c.find('_compare_page_blocks')
    print(c[idx:idx+300])
else:
    c = c.replace(old1, new1)

# ── 删除不再需要的 _compare_lines_in_block ──
old2 = '    def _compare_lines_in_block(self, bd: BlockDiff,\n                                bl_lines: List[Dict], cd_lines: List[Dict]):\n        if len(bl_lines) == len(cd_lines):\n            for i, (bl, cd) in enumerate(zip(bl_lines, cd_lines)):\n                item = self._diff_single_line(bd.page, i, bl, cd)\n                if item:\n                    bd.line_diffs.append(item)\n        else:\n            aligned = self._align_lines(bl_lines, cd_lines)\n            for pair in aligned:\n                if pair[\"type\"] == \"match\":\n                    item = self._diff_single_line(\n                        bd.page, pair[\"idx_bl\"], pair[\"bl\"], pair[\"cd\"])\n                    if item:\n                        bd.line_diffs.append(item)\n                elif pair[\"type\"] == \"missing_in_candidate\":\n                    bd.missing_lines.append({\n                        \"text\": pair[\"bl\"][\"text\"],\n                        \"bbox\": pair[\"bl\"][\"bbox\"],\n                    })\n                elif pair[\"type\"] == \"extra_in_candidate\":\n                    bd.extra_lines.append({\n                        \"text\": pair[\"cd\"][\"text\"],\n                        \"bbox\": pair[\"cd\"][\"bbox\"],\n                    })\n\n    def _align_lines(self, bl_lines, cd_lines) -> List[Dict]:\n        import difflib\n        bl_texts = [l[\"text\"] for l in bl_lines]\n        cd_texts = [l[\"text\"] for l in cd_lines]\n        matcher = difflib.SequenceMatcher(None, bl_texts, cd_texts)\n        pairs = []\n        for tag, i1, i2, j1, j2 in matcher.get_opcodes():\n            if tag == \"equal\":\n                for k in range(i2 - i1):\n                    pairs.append({\"type\": \"match\", \"idx_bl\": i1+k, \"bl\": bl_lines[i1+k], \"cd\": cd_lines[j1+k]})\n            elif tag == \"delete\":\n                for k in range(i1, i2):\n                    pairs.append({\"type\": \"missing_in_candidate\", \"bl\": bl_lines[k]})\n            elif tag == \"insert\":\n                for k in range(j1, j2):\n                    pairs.append({\"type\": \"extra_in_candidate\", \"cd\": cd_lines[k]})\n            elif tag == \"replace\":\n                for k in range(i1, i2):\n                    pairs.append({\"type\": \"missing_in_candidate\", \"bl\": bl_lines[k]})\n                for k in range(j1, j2):\n                    pairs.append({\"type\": \"extra_in_candidate\", \"cd\": cd_lines[k]})\n        return pairs\n\n'
if old2 in c:
    c = c.replace(old2, '\n')  # remove the methods
else:
    print("WARN: old2 not found (may already be clean)")

with open(path, 'w', encoding='utf-8') as f:
    f.write(c)
print("OK: global line-level alignment with replace matching")
