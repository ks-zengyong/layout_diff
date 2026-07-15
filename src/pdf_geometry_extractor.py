"""
pdf_geometry_extractor.py — 使用 PyMuPDF 提取 PDF 文本布局几何信息

依赖: pip install pymupdf
"""

import json
from pathlib import Path
from typing import Dict, List, Any, Optional

import fitz  # PyMuPDF


# ---------------------------------------------------------------------------
# PDF 几何提取器
# ---------------------------------------------------------------------------

class PDFGeometryExtractor:
    """从 PDF 中提取文本及其精确包围盒"""

    def __init__(self, pdf_path: str, label: str = ""):
        self.pdf_path = pdf_path
        self.label = label
        self.doc = fitz.open(pdf_path)

    def extract_all(self) -> Dict[str, Any]:
        """直接返回抽取后的结构化完整数据（含 pages 下的 blocks→lines→spans）"""
        result = {
            "file": self.pdf_path,
            "label": self.label,
            "total_pages": self.doc.page_count,
            "pages": {}
        }
        for page_num in range(self.doc.page_count):
            page = self.doc[page_num]
            page_data = self._extract_page(page, page_num)
            result["pages"][str(page_num)] = page_data
        return result

    def _extract_page(self, page: fitz.Page, page_num: int) -> Dict:
        """提取单页的文本布局信息"""
        page_rect = page.rect
        page_dict = {
            "page_number": page_num,
            "width": page_rect.width,
            "height": page_rect.height,
            "blocks": []
        }

        text_page = page.get_text("dict")
        for block in text_page.get("blocks", []):
            if block.get("type") != 0:
                continue

            block_data = {
                "bbox": list(block["bbox"]),
                "lines": []
            }

            for line in block.get("lines", []):
                line_data = {
                    "bbox": list(line["bbox"]),
                    "direction": line.get("dir", [1, 0]),
                    "spans": []
                }
                for span in line.get("spans", []):
                    span_data = {
                        "text": span["text"],
                        "font": span["font"],
                        "size": span["size"],
                        "bbox": list(span["bbox"]),
                        "origin": list(span["origin"]),
                        "flags": span.get("flags", 0),
                        "color": span.get("color", 0)
                    }
                    line_data["spans"].append(span_data)
                block_data["lines"].append(line_data)

            if block_data["lines"]:
                page_dict["blocks"].append(block_data)

        return page_dict

    def extract_blocks_flat(self, page_num: int) -> List[Dict]:
        """将某页提取为 block 列表，每 block 内含扁平行列表（带 block_id 和 block_text）"""
        page_data = self._extract_page(self.doc[page_num], page_num)
        blocks = []
        for bi, block in enumerate(page_data["blocks"]):
            lines = []
            block_text = ""
            for line in block["lines"]:
                line_text = "".join(s["text"] for s in line["spans"])
                lines.append({
                    "page": page_num,
                    "text": line_text,
                    "bbox": line["bbox"],
                    "y0": line["bbox"][1],
                    "x0": line["bbox"][0],
                    "width": line["bbox"][2] - line["bbox"][0],
                    "spans": line["spans"]
                })
                if not block_text:
                    block_text = line_text
                else:
                    block_text += "\n" + line_text
            blocks.append({
                "block_id": bi,
                "page": page_num,
                "block_text": block_text,   # 第一行作为段落标签
                "block_bbox": block["bbox"],
                "lines": lines
            })
        return blocks

    def extract_spatial_elements(self, page_num: int) -> Dict:
        """提取某页的非文本元素：图片 + 矢量图形"""
        page = self.doc[page_num]
        images = []
        for img in page.get_image_info():
            bbox = img.get("bbox")
            if bbox:
                images.append({
                    "type": "image",
                    "bbox": list(bbox),
                    "width_px": img.get("width"),
                    "height_px": img.get("height"),
                    "size_bytes": img.get("size"),
                })
        drawings = []
        for d in page.get_drawings():
            r = d.get("rect")
            if r:
                drawings.append({
                    "type": "drawing",
                    "rect": list(r),
                    "items_count": len(d.get("items", [])),
                    "fill": d.get("fill"),
                    "color": d.get("color"),
                })
        return {"images": images, "drawings": drawings}

    def close(self):
        if self.doc:
            self.doc.close()


# ---------------------------------------------------------------------------
# 结构化差异
# ---------------------------------------------------------------------------

class BlockDiff:
    """一个段落的对比结果"""
    def __init__(self, page: int, block_id: int, block_text: str):
        self.page = page
        self.block_id = block_id
        self.block_text = block_text
        self.baseline_block_bbox = None
        self.candidate_block_bbox = None
        self.line_diffs: List[Dict] = []        # LINE_GEOMETRY_DIFF 条目
        self.missing_lines: List[Dict] = []      # 仅在 baseline 中存在的行
        self.extra_lines: List[Dict] = []        # 仅在 candidate 中存在的行
        self.severity = "LOW"

    def to_dict(self) -> Dict:
        return {
            "block_id": self.block_id,
            "page": self.page,
            "block_text": self.block_text,
            "baseline_block_bbox": self.baseline_block_bbox,
            "candidate_block_bbox": self.candidate_block_bbox,
            "line_diffs": self.line_diffs,
            "missing_lines": self.missing_lines,
            "extra_lines": self.extra_lines,
            "line_diff_count": len(self.line_diffs),
            "missing_count": len(self.missing_lines),
            "extra_count": len(self.extra_lines),
            "severity": self.severity,
        }


class PageDiff:
    """一页的对比结果"""
    def __init__(self, page: int):
        self.page = page
        self.block_diffs: List[BlockDiff] = []
        self.page_count_mismatch = None
        self.spatial_diffs: List[Dict] = []  # 图片/图形差异

    def to_dict(self) -> Dict:
        result = {
            "page": self.page,
            "total_blocks_with_diffs": len(self.block_diffs),
        }
        if self.page_count_mismatch:
            result["page_count_mismatch"] = self.page_count_mismatch
        result["blocks"] = [b.to_dict() for b in self.block_diffs]
        if self.spatial_diffs:
            result["spatial_diffs"] = self.spatial_diffs

        # 汇总统计
        totals = {"LINE_GEOMETRY_DIFF": 0, "LINE_MISSING": 0, "LINE_EXTRA": 0,
                  "severity": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}}
        for b in self.block_diffs:
            totals["LINE_GEOMETRY_DIFF"] += len(b.line_diffs)
            totals["LINE_MISSING"] += len(b.missing_lines)
            totals["LINE_EXTRA"] += len(b.extra_lines)
            totals["severity"][b.severity] = totals["severity"].get(b.severity, 0) + 1
        result["summary"] = totals
        return result


class StructuredReport:
    """多页结构化差异报告"""
    def __init__(self, baseline_file: str, candidate_file: str, tolerance_pt: float):
        self.baseline_file = baseline_file
        self.candidate_file = candidate_file
        self.tolerance_pt = tolerance_pt
        self.page_diffs: Dict[int, PageDiff] = {}
        self.total_page_count_mismatch = None

    def to_dict(self) -> Dict:
        result = {
            "baseline": self.baseline_file,
            "candidate": self.candidate_file,
            "tolerance_pt": self.tolerance_pt,
            "pages": {}
        }
        # 汇总
        global_summary = {"LINE_GEOMETRY_DIFF": 0, "LINE_MISSING": 0, "LINE_EXTRA": 0,
                          "severity": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}}
        for p, pd in sorted(self.page_diffs.items()):
            d = pd.to_dict()
            result["pages"][str(p)] = d
            s = d["summary"]
            global_summary["LINE_GEOMETRY_DIFF"] += s["LINE_GEOMETRY_DIFF"]
            global_summary["LINE_MISSING"] += s["LINE_MISSING"]
            global_summary["LINE_EXTRA"] += s["LINE_EXTRA"]
            for sev, cnt in s["severity"].items():
                global_summary["severity"][sev] += cnt
        if self.total_page_count_mismatch:
            result["page_count_mismatch"] = self.total_page_count_mismatch
        result["global_summary"] = global_summary
        return result


# ---------------------------------------------------------------------------
# 对比引擎
# ---------------------------------------------------------------------------

class GeometryDiffEngine:
    """比对两份 PDF 的行/段落几何差异，输出结构化报告"""

    def __init__(self, baseline: PDFGeometryExtractor, candidate: PDFGeometryExtractor,
                 tolerance_pt: float = 0.5):
        self.baseline = baseline
        self.candidate = candidate
        self.tolerance = tolerance_pt

    def compare_structured(self) -> StructuredReport:
        """返回 StructuredReport (页面→段落→行)"""
        report = StructuredReport(
            self.baseline.pdf_path, self.candidate.pdf_path, self.tolerance)

        total = min(self.baseline.doc.page_count, self.candidate.doc.page_count)
        if self.baseline.doc.page_count != self.candidate.doc.page_count:
            report.total_page_count_mismatch = {
                "baseline_pages": self.baseline.doc.page_count,
                "candidate_pages": self.candidate.doc.page_count,
            }

        for p in range(total):
            bl_blocks = self.baseline.extract_blocks_flat(p)
            cd_blocks = self.candidate.extract_blocks_flat(p)
            bl_spatial = self.baseline.extract_spatial_elements(p)
            cd_spatial = self.candidate.extract_spatial_elements(p)
            page_diff = self._compare_page_blocks(p, bl_blocks, cd_blocks)
            # 对比空间元素(图片+图形)
            spatial_diffs = self._compare_spatial(bl_spatial, cd_spatial)
            if spatial_diffs:
                page_diff.spatial_diffs = spatial_diffs
            if page_diff.block_diffs or page_diff.spatial_diffs:
                report.page_diffs[p] = page_diff

        return report

    def _compare_page_blocks(self, page: int,
                             bl_blocks: List[Dict], cd_blocks: List[Dict]) -> PageDiff:
        page_diff = PageDiff(page)

        import difflib

        # 按段落（block）拼接完整文本，做 block 级对齐
        bl_full_texts = []  # (bi, bb, full_text)
        for bi, bb in enumerate(bl_blocks):
            full = "\\n".join(l["text"] for l in bb["lines"])
            bl_full_texts.append((bi, bb, full))
        cd_full_texts = []
        for ci, cb in enumerate(cd_blocks):
            full = "\\n".join(l["text"] for l in cb["lines"])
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

    def _diff_single_line(self, page, line_idx, bl, cd) -> Optional[Dict]:
        diffs = []
        dy = bl["y0"] - cd["y0"]
        if abs(dy) > self.tolerance:
            diffs.append({"metric": "Y_OFFSET", "baseline": round(bl["y0"], 3),
                          "candidate": round(cd["y0"], 3), "delta_pt": round(dy, 3),
                          "direction": "down" if dy < 0 else "up"})
        dx = bl["x0"] - cd["x0"]
        if abs(dx) > self.tolerance:
            diffs.append({"metric": "X_OFFSET", "baseline": round(bl["x0"], 3),
                          "candidate": round(cd["x0"], 3), "delta_pt": round(dx, 3),
                          "direction": "right" if dx < 0 else "left"})
        dw = bl["width"] - cd["width"]
        if abs(dw) > self.tolerance:
            diffs.append({"metric": "LINE_WIDTH", "baseline": round(bl["width"], 3),
                          "candidate": round(cd["width"], 3), "delta_pt": round(dw, 3)})
        if not diffs:
            return None
        return {
            "line_text": bl["text"],
            "baseline_bbox": bl["bbox"],
            "candidate_bbox": cd["bbox"],
            "differences": diffs,
        }

    def _block_severity(self, bd: BlockDiff) -> str:
        max_delta = 0.0
        for d in bd.line_diffs:
            for sub in d["differences"]:
                max_delta = max(max_delta, abs(sub["delta_pt"]))
        if len(bd.missing_lines) >= 3 or len(bd.extra_lines) >= 3:
            return "CRITICAL" if max_delta > 5 else "HIGH"
        if max_delta > 5.0:
            return "CRITICAL"
        elif max_delta > 2.0:
            return "HIGH"
        elif max_delta > 1.0:
            return "MEDIUM"
        else:
            return "LOW"

    def _compare_spatial(self, bl_spatial: Dict, cd_spatial: Dict) -> List[Dict]:
        """对比图片和矢量图形的位置和尺寸差异"""
        diffs = []
                # 图片/图形对比：按序号直接匹配（PDF 元素排列顺序两方一致）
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

    # ---------- 向后兼容的扁平 API ----------
    def compare_all_pages(self) -> List[Dict]:
        """扁平列表（向后兼容旧调用方）"""
        report = self.compare_structured()
        flat = []
        for pd in report.page_diffs.values():
            for bd in pd.block_diffs:
                for d in bd.line_diffs:
                    flat.append({"type": "LINE_GEOMETRY_DIFF", "page": bd.page,
                                 "block_id": bd.block_id, "block_text": bd.block_text,
                                 **d})
                for m in bd.missing_lines:
                    flat.append({"type": "LINE_MISSING", "page": bd.page,
                                 "block_id": bd.block_id, "block_text": bd.block_text,
                                 "line_text": m["text"], "baseline_bbox": m["bbox"],
                                 "severity": "HIGH"})
                for e in bd.extra_lines:
                    flat.append({"type": "LINE_EXTRA", "page": bd.page,
                                 "block_id": bd.block_id, "block_text": bd.block_text,
                                 "line_text": e["text"], "candidate_bbox": e["bbox"],
                                 "severity": "MEDIUM"})
        return flat


# ---------------------------------------------------------------------------
# 报告生成
# ---------------------------------------------------------------------------

class DiffReportGenerator:

    @staticmethod
    def to_json(report: StructuredReport, output_path: str):
        """输出结构化 JSON"""
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report.to_dict(), f, indent=2, ensure_ascii=False)
        summary = report.to_dict().get("global_summary", {})
        print(f"JSON report saved to {output_path}")
        print(f"  Summary: {summary}")

    @staticmethod
    def to_html(report: StructuredReport, output_path: str):
        """输出结构化 HTML"""
        data = report.to_dict()
        summary = data.get("global_summary", {})

        html = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Layout Diff Report</title>
<style>
body{font-family:system-ui;margin:2em;background:#fafafa}
h1{color:#333}
.page{background:#fff;border:1px solid #ddd;border-radius:8px;padding:1em;margin:1em 0;box-shadow:0 2px 4px rgba(0,0,0,.05)}
.page-header{font-size:1.3em;font-weight:bold;margin-bottom:.5em;color:#0366d6}
.block{border-left:3px solid #ddd;margin:1em 0;padding-left:1em}
.block-header{font-weight:bold;color:#555;margin-bottom:.3em}
.block-meta{font-size:.85em;color:#888;margin-bottom:.5em}
.severity-CRITICAL{border-left-color:#d73a49}
.severity-HIGH{border-left-color:#e36209}
.severity-MEDIUM{border-left-color:#ffd33d}
.severity-LOW{border-left-color:#ccc}
.line-diff{margin:2px 0;padding:4px 8px;font-family:monospace;font-size:.85em;border-radius:3px}
.Y_OFFSET{background:#ffeef0}
.X_OFFSET{background:#eef0ff}
.LINE_WIDTH{background:#eeffee}
.line-missing{background:#fff5f5;border-left:2px solid #d73a49;padding:2px 8px;margin:2px 0;font-size:.85em}
.line-extra{background:#fffff0;border-left:2px solid #e36209;padding:2px 8px;margin:2px 0;font-size:.85em}
.delta-badge{display:inline-block;padding:2px 6px;border-radius:4px;font-weight:bold;margin-right:.5em;font-size:.8em}
.delta-CRITICAL{background:#d73a49;color:#fff}
.delta-HIGH{background:#e36209;color:#fff}
.delta-MEDIUM{background:#ffd33d;color:#333}
.delta-LOW{background:#eee;color:#666}
.summary-box{background:#fff;padding:1em;border-radius:8px;box-shadow:0 2px 4px rgba(0,0,0,.05);margin-bottom:1em}
table.summary{margin:0 auto}
table.summary td,table.summary th{padding:4px 16px;text-align:center}
</style></head><body>
<h1>Layout Diff Report</h1>"""

        # Global summary
        html += '<div class="summary-box"><h2>Global Summary</h2><table class="summary"><tr>'
        html += '<th>LINE_GEOMETRY_DIFF</th><th>LINE_MISSING</th><th>LINE_EXTRA</th>'
        html += '<th>CRITICAL</th><th>HIGH</th><th>MEDIUM</th><th>LOW</th></tr><tr>'
        html += f'<td>{summary.get("LINE_GEOMETRY_DIFF",0)}</td>'
        html += f'<td>{summary.get("LINE_MISSING",0)}</td>'
        html += f'<td>{summary.get("LINE_EXTRA",0)}</td>'
        sev = summary.get("severity", {})
        html += f'<td>{sev.get("CRITICAL",0)}</td>'
        html += f'<td>{sev.get("HIGH",0)}</td>'
        html += f'<td>{sev.get("MEDIUM",0)}</td>'
        html += f'<td>{sev.get("LOW",0)}</td></tr></table></div>'

        pages = data.get("pages", {})
        for page_key in sorted(pages.keys(), key=int):
            pg = pages[page_key]
            pg_summary = pg.get("summary", {})
            html += f'<div class="page"><div class="page-header">'
            html += f'Page {pg["page"]} &mdash; {pg["total_blocks_with_diffs"]} block(s) with diffs'
            html += f' (G:{pg_summary.get("LINE_GEOMETRY_DIFF",0)} M:{pg_summary.get("LINE_MISSING",0)} E:{pg_summary.get("LINE_EXTRA",0)})'
            html += f'</div>'

            for bd in pg.get("blocks", []):
                sev_class = bd.get("severity", "LOW")
                html += f'<div class="block severity-{sev_class}">'
                html += f'<div class="block-header">Block {bd["block_id"]}: '
                html += f'<span class="delta-badge delta-{sev_class}">{sev_class}</span>'
                html += f'{_escape(bd["block_text"])}</div>'
                html += f'<div class="block-meta">'
                html += f'{bd.get("line_diff_count",0)} geometry diffs, '
                html += f'{bd.get("missing_count",0)} missing, '
                html += f'{bd.get("extra_count",0)} extra</div>'

                # Missing lines first (baseline has them, candidate doesn't)
                for m in bd.get("missing_lines", []):
                    html += f'<div class="line-missing">❌ MISSING: {_escape(m["text"])}'
                    if "bbox" in m:
                        html += f' <small>MS bbox={[round(x,1) for x in m["bbox"]]}</small>'
                    html += '</div>'

                # Extra lines (candidate has them, baseline doesn't)
                for e in bd.get("extra_lines", []):
                    html += f'<div class="line-extra">➕ EXTRA: {_escape(e["text"])}'
                    if "bbox" in e:
                        html += f' <small>LO bbox={[round(x,1) for x in e["bbox"]]}</small>'
                    html += '</div>'

                # Geometry diffs
                for ld in bd.get("line_diffs", []):
                    for sub in ld.get("differences", []):
                        metric = sub.get("metric", "?")
                        delta = sub["delta_pt"]
                        d_sev = "CRITICAL" if abs(delta)>5 else "HIGH" if abs(delta)>2 else "MEDIUM" if abs(delta)>1 else "LOW"
                        html += (f'<div class="line-diff {metric}">'
                                 f'<span class="delta-badge delta-{d_sev}">Δ={delta:+.2f}pt</span>'
                                 f'{_escape(ld.get("line_text",""))}'
                                 f' <small>(MS y={sub.get("baseline","?")}, LO y={sub.get("candidate","?")})</small>'
                                 f'</div>')
                html += '</div>'  # block

            # spatial_diffs
            sd_list = pg.get("spatial_diffs", [])
            if sd_list:
                html += f'<div style="background:#f8f8ff;padding:8px;margin-top:8px;border-radius:4px">'
                html += f'<b>Images &amp; Drawings ({len(sd_list)} diffs)</b>'
                for sd in sd_list:
                    t = sd["type"]
                    elem = sd.get("element","?")
                    ysd = sd.get("delta_y_pt", sd.get("delta_x_pt", ""))
                    html += f'<div style="font-size:.85em;padding:2px 0">'
                    if "MISSING" in t:
                        bb = sd.get("baseline_bbox", sd.get("baseline_rect", []))
                        html += f'MISSING [{elem}] MS bbox={[round(x,1) for x in bb]}'
                    elif "EXTRA" in t:
                        bb = sd.get("candidate_bbox", sd.get("candidate_rect", []))
                        html += f'EXTRA [{elem}] LO bbox={[round(x,1) for x in bb]}'
                    else:
                        bb_ms = sd.get("baseline_bbox", sd.get("baseline_rect", []))
                        bb_lo = sd.get("candidate_bbox", sd.get("candidate_rect", []))
                        html += f'{t} [{elem}] Y={ysd:+.2f}pt MS={[round(x,1) for x in bb_ms]} LO={[round(x,1) for x in bb_lo]}'
                    html += '</div>'
                html += '</div>'

            html += '</div>'  # page

        html += "</body></html>"
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"HTML report saved to {output_path}")

    @staticmethod
    def to_csv(report: StructuredReport, output_path: str):
        import csv
        fieldnames = ["page", "block_id", "block_text", "type", "severity",
                      "metric", "delta_pt", "baseline_value", "candidate_value",
                      "line_text"]
        rows = []
        for pd in report.page_diffs.values():
            for bd in pd.block_diffs:
                for ld in bd.line_diffs:
                    for sub in ld.get("differences", []):
                        rows.append({
                            "page": bd.page, "block_id": bd.block_id,
                            "block_text": bd.block_text,
                            "type": "LINE_GEOMETRY_DIFF", "severity": bd.severity,
                            "metric": sub["metric"], "delta_pt": sub["delta_pt"],
                            "baseline_value": sub.get("baseline", ""),
                            "candidate_value": sub.get("candidate", ""),
                            "line_text": ld.get("line_text", ""),
                        })
                for m in bd.missing_lines:
                    rows.append({
                        "page": bd.page, "block_id": bd.block_id,
                        "block_text": bd.block_text,
                        "type": "LINE_MISSING", "severity": "HIGH",
                        "metric": "", "delta_pt": "",
                        "baseline_value": str(m.get("bbox","")),
                        "candidate_value": "",
                        "line_text": m.get("text", ""),
                    })
                for e in bd.extra_lines:
                    rows.append({
                        "page": bd.page, "block_id": bd.block_id,
                        "block_text": bd.block_text,
                        "type": "LINE_EXTRA", "severity": "MEDIUM",
                        "metric": "", "delta_pt": "",
                        "baseline_value": "",
                        "candidate_value": str(e.get("bbox","")),
                        "line_text": e.get("text", ""),
                    })
            # Spatial diffs per page (images + drawings)
            for sd in pd.spatial_diffs:
                rows.append({
                    "page": pd.page, "block_id": "", "block_text": sd.get("element", ""),
                    "type": sd["type"], "severity": "MEDIUM",
                    "metric": sd.get("metric", ""), "delta_pt": sd.get("delta_y_pt", sd.get("delta_x_pt", "")),
                    "baseline_value": str(sd.get("baseline_bbox", sd.get("baseline_rect", ""))),
                    "candidate_value": str(sd.get("candidate_bbox", sd.get("candidate_rect", ""))),
                    "line_text": sd.get("detail", ""),
                })
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in rows:
                writer.writerow(r)
        print(f"CSV report saved to {output_path}")


def _escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------------------
# 命令行入口
# ---------------------------------------------------------------------------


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

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Compare PDF layout geometry (structured)")
    parser.add_argument("--baseline", required=True, help="Baseline PDF (MS Word)")
    parser.add_argument("--candidate", required=True, help="Candidate PDF (LO Writer)")
    parser.add_argument("--tolerance", type=float, default=0.5,
                        help="Tolerance in pt (default: 0.5)")
    parser.add_argument("--output", default="diff_report", help="Output base path")
    args = parser.parse_args()

    baseline_ext = PDFGeometryExtractor(args.baseline, label="MS_Word")
    candidate_ext = PDFGeometryExtractor(args.candidate, label="LO_Writer")
    print(f"Extracting: {args.baseline}")
    print(f"Extracting: {args.candidate}")

    engine = GeometryDiffEngine(baseline_ext, candidate_ext, tolerance_pt=args.tolerance)
    report = engine.compare_structured()

    data = report.to_dict()
    summary = data.get("global_summary", {})
    print(f"Pages with diffs: {len(data['pages'])}")
    print(f"Global summary: {summary}")

    DiffReportGenerator.to_json(report, f"{args.output}.json")
    DiffReportGenerator.to_csv(report, f"{args.output}.csv")
    DiffReportGenerator.to_html(report, f"{args.output}.html")

    baseline_ext.close()
    candidate_ext.close()


if __name__ == "__main__":
    main()
