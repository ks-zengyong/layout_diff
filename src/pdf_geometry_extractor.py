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
    def __init__(self, page: int, block_id: int, block_text: str,
                 block_role: str = "paired"):
        self.page = page
        self.block_id = block_id
        self.block_text = block_text
        self.block_role = block_role  # paired | BLOCK_MISSING | BLOCK_EXTRA
        self.baseline_block_bbox = None
        self.candidate_block_bbox = None
        self.line_diffs: List[Dict] = []
        self.missing_lines: List[Dict] = []
        self.extra_lines: List[Dict] = []
        self.severity = "LOW"
        self.categories: List[str] = []
        self.suggested_lo_modules: List[str] = []
        self.ooxml: Optional[Dict] = None

    def to_dict(self) -> Dict:
        d = {
            "block_id": self.block_id,
            "page": self.page,
            "block_text": self.block_text,
            "block_role": self.block_role,
            "baseline_block_bbox": self.baseline_block_bbox,
            "candidate_block_bbox": self.candidate_block_bbox,
            "line_diffs": self.line_diffs,
            "missing_lines": self.missing_lines,
            "extra_lines": self.extra_lines,
            "line_diff_count": len(self.line_diffs),
            "missing_count": len(self.missing_lines),
            "extra_count": len(self.extra_lines),
            "severity": self.severity,
            "categories": self.categories,
            "suggested_lo_modules": self.suggested_lo_modules,
        }
        if self.ooxml:
            d["ooxml"] = self.ooxml
        return d


class PageDiff:
    """一页的对比结果"""
    def __init__(self, page: int):
        self.page = page
        self.block_diffs: List[BlockDiff] = []
        self.page_count_mismatch = None
        self.spatial_diffs: List[Dict] = []
        self.page_geometry: Optional[Dict] = None
        self.cumulative_y_drift: Optional[Dict] = None

    def to_dict(self) -> Dict:
        result = {
            "page": self.page,
            "total_blocks_with_diffs": len(self.block_diffs),
        }
        if self.page_count_mismatch:
            result["page_count_mismatch"] = self.page_count_mismatch
        if self.page_geometry:
            result["page_geometry"] = self.page_geometry
        if self.cumulative_y_drift:
            result["cumulative_y_drift"] = self.cumulative_y_drift
        result["blocks"] = [b.to_dict() for b in self.block_diffs]
        if self.spatial_diffs:
            result["spatial_diffs"] = self.spatial_diffs

        totals = {
            "LINE_GEOMETRY_DIFF": 0, "LINE_MISSING": 0, "LINE_EXTRA": 0,
            "BLOCK_MISSING": 0, "BLOCK_EXTRA": 0,
            "severity": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0},
            "categories": {},
        }
        for b in self.block_diffs:
            totals["LINE_GEOMETRY_DIFF"] += len(b.line_diffs)
            totals["LINE_MISSING"] += len(b.missing_lines)
            totals["LINE_EXTRA"] += len(b.extra_lines)
            if b.block_role == "BLOCK_MISSING":
                totals["BLOCK_MISSING"] += 1
            elif b.block_role == "BLOCK_EXTRA":
                totals["BLOCK_EXTRA"] += 1
            totals["severity"][b.severity] = totals["severity"].get(b.severity, 0) + 1
            for c in b.categories:
                totals["categories"][c] = totals["categories"].get(c, 0) + 1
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
        self.docx_path: Optional[str] = None

    def to_dict(self) -> Dict:
        result = {
            "baseline": self.baseline_file,
            "candidate": self.candidate_file,
            "tolerance_pt": self.tolerance_pt,
            "pages": {}
        }
        if self.docx_path:
            result["docx"] = self.docx_path
        global_summary = {
            "LINE_GEOMETRY_DIFF": 0, "LINE_MISSING": 0, "LINE_EXTRA": 0,
            "BLOCK_MISSING": 0, "BLOCK_EXTRA": 0,
            "severity": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0},
            "categories": {},
        }
        for p, pd in sorted(self.page_diffs.items()):
            d = pd.to_dict()
            result["pages"][str(p)] = d
            s = d["summary"]
            for k in ("LINE_GEOMETRY_DIFF", "LINE_MISSING", "LINE_EXTRA",
                      "BLOCK_MISSING", "BLOCK_EXTRA"):
                global_summary[k] += s.get(k, 0)
            for sev, cnt in s["severity"].items():
                global_summary["severity"][sev] += cnt
            for c, cnt in s.get("categories", {}).items():
                global_summary["categories"][c] = global_summary["categories"].get(c, 0) + cnt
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
                 tolerance_pt: float = 0.5, docx_path: Optional[str] = None):
        self.baseline = baseline
        self.candidate = candidate
        self.tolerance = tolerance_pt
        self.docx_path = docx_path
        self._ooxml_paragraphs: Optional[Dict] = None
        if docx_path:
            try:
                from ooxml_property_extractor import extract_all_paragraph_props
                raw = extract_all_paragraph_props(docx_path)
                # normalize to index→props with runs text for matching
                self._ooxml_paragraphs = {}
                for entry in raw:
                    idx = str(entry.get("index", ""))
                    props = {"pPr": entry.get("pPr"), "runs": []}
                    if entry.get("firstText"):
                        props["runs"] = [{"text": entry["firstText"],
                                          "rPr": entry.get("firstRun_rPr")}]
                    self._ooxml_paragraphs[idx] = props
                # richer extract for selected indices used later via attach
                from ooxml_property_extractor import extract_paragraph_props
                indices = list(range(min(len(raw), 200)))
                rich = extract_paragraph_props(docx_path, indices)
                self._ooxml_paragraphs.update(rich)
            except Exception as exc:  # noqa: BLE001 — keep compare usable without OOXML
                print(f"[WARN] OOXML attach skipped: {exc}")
                self._ooxml_paragraphs = None

    def compare_structured(self) -> StructuredReport:
        """返回 StructuredReport (页面→段落→行)"""
        from diff_classify import (
            attach_ooxml_to_block,
            classify_block_diff,
            classify_spatial,
            modules_for_categories,
        )

        report = StructuredReport(
            self.baseline.pdf_path, self.candidate.pdf_path, self.tolerance)
        report.docx_path = self.docx_path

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

            # page geometry (size + content box margins)
            bl_page = self.baseline.doc[p]
            cd_page = self.candidate.doc[p]
            page_diff.page_geometry = self._diff_page_geometry(bl_page, cd_page)

            spatial_diffs = self._compare_spatial(bl_spatial, cd_spatial)
            for sd in spatial_diffs:
                sd["categories"] = classify_spatial(sd)
                sd["suggested_lo_modules"] = modules_for_categories(sd["categories"])
            if spatial_diffs:
                page_diff.spatial_diffs = spatial_diffs

            drift = self._compute_cumulative_y_drift(page_diff)
            if drift:
                page_diff.cumulative_y_drift = drift

            for bd in page_diff.block_diffs:
                bd.categories = classify_block_diff(bd)
                bd.suggested_lo_modules = modules_for_categories(bd.categories)
                if self._ooxml_paragraphs:
                    bd.ooxml = attach_ooxml_to_block(bd.block_text, self._ooxml_paragraphs)

            if page_diff.block_diffs or page_diff.spatial_diffs or page_diff.page_geometry:
                # keep page if geometry-only differs
                if page_diff.page_geometry and not page_diff.block_diffs and not page_diff.spatial_diffs:
                    if not page_diff.page_geometry.get("has_diff"):
                        continue
                report.page_diffs[p] = page_diff

        return report

    def _diff_page_geometry(self, bl_page, cd_page) -> Dict:
        br, cr = bl_page.rect, cd_page.rect
        entry = {
            "baseline_size": [round(br.width, 3), round(br.height, 3)],
            "candidate_size": [round(cr.width, 3), round(cr.height, 3)],
            "delta_width_pt": round(br.width - cr.width, 3),
            "delta_height_pt": round(br.height - cr.height, 3),
            "has_diff": False,
        }
        if (abs(entry["delta_width_pt"]) > self.tolerance
                or abs(entry["delta_height_pt"]) > self.tolerance):
            entry["has_diff"] = True
            entry["categories"] = ["4D.1"]
        return entry

    def _compute_cumulative_y_drift(self, page_diff: PageDiff) -> Optional[Dict]:
        """Detect monotonic Y_OFFSET growth across paired lines (RC2 pattern)."""
        deltas = []
        for bd in page_diff.block_diffs:
            for ld in bd.line_diffs:
                for sub in ld.get("differences", []):
                    if sub.get("metric") == "Y_OFFSET":
                        deltas.append(sub["delta_pt"])
        if len(deltas) < 4:
            return None
        # growing absolute drift in same sign
        growing = 0
        for i in range(1, len(deltas)):
            if abs(deltas[i]) > abs(deltas[i - 1]) + 0.2 and (
                    deltas[i] * deltas[i - 1] > 0 or deltas[i - 1] == 0):
                growing += 1
        ratio = growing / (len(deltas) - 1)
        if ratio < 0.5:
            return None
        return {
            "sample_count": len(deltas),
            "growing_steps_ratio": round(ratio, 3),
            "first_delta_pt": round(deltas[0], 3),
            "last_delta_pt": round(deltas[-1], 3),
            "span_pt": round(deltas[-1] - deltas[0], 3),
            "hint": "4A.1 / RC2-like cumulative line-spacing drift",
            "categories": ["4A.1"],
        }

    def _compare_page_blocks(self, page: int,
                             bl_blocks: List[Dict], cd_blocks: List[Dict]) -> PageDiff:
        page_diff = PageDiff(page)

        import difflib

        bl_full_texts = []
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
                    bd = BlockDiff(page, bi, bfull)
                    bd.baseline_block_bbox = bb["block_bbox"]
                    bd.candidate_block_bbox = cb["block_bbox"]
                    self._align_lines_into_block(bd, bb["lines"], cb["lines"], page)
                    if bd.line_diffs or bd.missing_lines or bd.extra_lines:
                        bd.severity = self._block_severity(bd)
                        page_diff.block_diffs.append(bd)
            elif tag == "delete":
                for k in range(bi1, bi2):
                    bi, bb, bfull = bl_full_texts[k]
                    bd = BlockDiff(page, bi, bfull, block_role="BLOCK_MISSING")
                    bd.baseline_block_bbox = bb["block_bbox"]
                    for l in bb["lines"]:
                        bd.missing_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)
            elif tag == "insert":
                for k in range(cj1, cj2):
                    ci, cb, cfull = cd_full_texts[k]
                    bd = BlockDiff(page, ci, cfull, block_role="BLOCK_EXTRA")
                    bd.candidate_block_bbox = cb["block_bbox"]
                    for l in cb["lines"]:
                        bd.extra_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)
            elif tag == "replace":
                n_pair = min(bi2 - bi1, cj2 - cj1)
                for k in range(n_pair):
                    bi, bb, bfull = bl_full_texts[bi1 + k]
                    ci, cb, cfull = cd_full_texts[cj1 + k]
                    bd = BlockDiff(page, bi, bfull)
                    bd.baseline_block_bbox = bb["block_bbox"]
                    bd.candidate_block_bbox = cb["block_bbox"]
                    self._align_lines_into_block(bd, bb["lines"], cb["lines"], page)
                    if bd.line_diffs or bd.missing_lines or bd.extra_lines:
                        bd.severity = self._block_severity(bd)
                        page_diff.block_diffs.append(bd)
                # B3: leftovers must not be silent
                for k in range(n_pair, bi2 - bi1):
                    bi, bb, bfull = bl_full_texts[bi1 + k]
                    bd = BlockDiff(page, bi, bfull, block_role="BLOCK_MISSING")
                    bd.baseline_block_bbox = bb["block_bbox"]
                    for l in bb["lines"]:
                        bd.missing_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)
                for k in range(n_pair, cj2 - cj1):
                    ci, cb, cfull = cd_full_texts[cj1 + k]
                    bd = BlockDiff(page, ci, cfull, block_role="BLOCK_EXTRA")
                    bd.candidate_block_bbox = cb["block_bbox"]
                    for l in cb["lines"]:
                        bd.extra_lines.append({"text": l["text"], "bbox": l["bbox"]})
                    bd.severity = "HIGH"
                    page_diff.block_diffs.append(bd)

        return page_diff

    def _align_lines_into_block(self, bd: BlockDiff, bl_lines: List[Dict],
                                cd_lines: List[Dict], page: int) -> None:
        import difflib
        if len(bl_lines) == len(cd_lines):
            prev_pair = None
            for li, (bl, cd) in enumerate(zip(bl_lines, cd_lines)):
                item = self._diff_single_line(page, li, bl, cd, prev_pair)
                if item:
                    bd.line_diffs.append(item)
                prev_pair = (bl, cd)
            return
        sub_bl = [l["text"] for l in bl_lines]
        sub_cd = [l["text"] for l in cd_lines]
        sm = difflib.SequenceMatcher(None, sub_bl, sub_cd)
        prev_pair = None
        for stag2, si1, si2, sj1, sj2 in sm.get_opcodes():
            if stag2 == "equal":
                for k2 in range(si2 - si1):
                    bl = bl_lines[si1 + k2]
                    cd = cd_lines[sj1 + k2]
                    item = self._diff_single_line(page, si1 + k2, bl, cd, prev_pair)
                    if item:
                        bd.line_diffs.append(item)
                    prev_pair = (bl, cd)
            elif stag2 == "delete":
                for k2 in range(si1, si2):
                    bd.missing_lines.append(
                        {"text": bl_lines[k2]["text"], "bbox": bl_lines[k2]["bbox"]})
                prev_pair = None
            elif stag2 == "insert":
                for k2 in range(sj1, sj2):
                    bd.extra_lines.append(
                        {"text": cd_lines[k2]["text"], "bbox": cd_lines[k2]["bbox"]})
                prev_pair = None
            elif stag2 == "replace":
                for k2 in range(si1, si2):
                    bd.missing_lines.append(
                        {"text": bl_lines[k2]["text"], "bbox": bl_lines[k2]["bbox"]})
                for k2 in range(sj1, sj2):
                    bd.extra_lines.append(
                        {"text": cd_lines[k2]["text"], "bbox": cd_lines[k2]["bbox"]})
                prev_pair = None

    @staticmethod
    def _dominant_font(line: Dict) -> tuple:
        spans = line.get("spans") or []
        if not spans:
            return None, None
        # longest span wins
        best = max(spans, key=lambda s: len(s.get("text") or ""))
        return best.get("font"), best.get("size")

    def _diff_single_line(self, page, line_idx, bl, cd,
                          prev_pair=None) -> Optional[Dict]:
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

        bl_h = bl["bbox"][3] - bl["bbox"][1]
        cd_h = cd["bbox"][3] - cd["bbox"][1]
        dh = bl_h - cd_h
        if abs(dh) > self.tolerance:
            diffs.append({"metric": "LINE_HEIGHT", "baseline": round(bl_h, 3),
                          "candidate": round(cd_h, 3), "delta_pt": round(dh, 3)})

        if prev_pair is not None:
            pbl, pcd = prev_pair
            bl_gap = bl["y0"] - (pbl["bbox"][3])
            cd_gap = cd["y0"] - (pcd["bbox"][3])
            dgap = bl_gap - cd_gap
            if abs(dgap) > self.tolerance:
                diffs.append({"metric": "INTERLINE_GAP", "baseline": round(bl_gap, 3),
                              "candidate": round(cd_gap, 3), "delta_pt": round(dgap, 3)})

        bf, bs = self._dominant_font(bl)
        cf, cs = self._dominant_font(cd)
        if bf and cf and bf != cf:
            diffs.append({"metric": "FONT_NAME", "baseline": bf, "candidate": cf,
                          "delta_pt": 0.0})
        if bs is not None and cs is not None and abs(bs - cs) > self.tolerance:
            diffs.append({"metric": "FONT_SIZE", "baseline": round(bs, 3),
                          "candidate": round(cs, 3), "delta_pt": round(bs - cs, 3)})

        if (bl.get("text") or "") != (cd.get("text") or ""):
            diffs.append({
                "metric": "TEXT_MISMATCH",
                "baseline": bl.get("text", ""),
                "candidate": cd.get("text", ""),
                "delta_pt": 0.0,
            })

        if not diffs:
            return None
        return {
            "line_index": line_idx,
            "line_text": bl["text"],
            "candidate_line_text": cd.get("text"),
            "baseline_bbox": bl["bbox"],
            "candidate_bbox": cd["bbox"],
            "baseline_font": bf,
            "candidate_font": cf,
            "differences": diffs,
        }

    def _block_severity(self, bd: BlockDiff) -> str:
        max_delta = 0.0
        for d in bd.line_diffs:
            for sub in d["differences"]:
                if isinstance(sub.get("delta_pt"), (int, float)):
                    max_delta = max(max_delta, abs(sub["delta_pt"]))
        if bd.block_role in ("BLOCK_MISSING", "BLOCK_EXTRA"):
            return "HIGH"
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

    def _match_by_iou(self, bl_items: List[Dict], cd_items: List[Dict],
                      bbox_key: str) -> List[tuple]:
        """Greedy IoU matching; returns list of (bl_idx, cd_idx, iou)."""
        pairs = []
        used_cd = set()
        scores = []
        for i, bi in enumerate(bl_items):
            bb = bi.get(bbox_key)
            if not bb:
                continue
            for j, ci in enumerate(cd_items):
                if j in used_cd:
                    continue
                cb = ci.get(bbox_key)
                if not cb:
                    continue
                iou = _bbox_iou(bb, cb)
                scores.append((iou, i, j))
        scores.sort(reverse=True)
        used_bl = set()
        for iou, i, j in scores:
            if i in used_bl or j in used_cd:
                continue
            if iou < 0.05 and abs(
                    (bl_items[i][bbox_key][0] + bl_items[i][bbox_key][2]) / 2
                    - (cd_items[j][bbox_key][0] + cd_items[j][bbox_key][2]) / 2) > 50:
                # very weak match — skip pairing
                continue
            used_bl.add(i)
            used_cd.add(j)
            pairs.append((i, j, iou))
        return pairs, used_bl, used_cd

    def _bbox_dim_deltas(self, bl_bb, cd_bb, entry: Dict) -> bool:
        has_diff = False
        for dim, idx in [("X", 0), ("Y", 1), ("W", 2), ("H", 3)]:
            if dim in ("W", "H"):
                db = bl_bb[2] - bl_bb[0] if dim == "W" else bl_bb[3] - bl_bb[1]
                dc = cd_bb[2] - cd_bb[0] if dim == "W" else cd_bb[3] - cd_bb[1]
            else:
                db = bl_bb[idx]
                dc = cd_bb[idx]
            if abs(db - dc) > self.tolerance:
                entry["delta_" + dim.lower() + "_pt"] = round(db - dc, 3)
                has_diff = True
        return has_diff

    def _compare_spatial(self, bl_spatial: Dict, cd_spatial: Dict) -> List[Dict]:
        """对比图片和矢量图形（IoU 贪心匹配）"""
        diffs = []
        bl_imgs = bl_spatial.get("images", [])
        cd_imgs = cd_spatial.get("images", [])
        pairs, used_bl, used_cd = self._match_by_iou(bl_imgs, cd_imgs, "bbox")
        for i, j, iou in pairs:
            entry = {
                "type": "IMAGE_DIFF", "element": "image",
                "baseline_bbox": bl_imgs[i]["bbox"],
                "candidate_bbox": cd_imgs[j]["bbox"],
                "iou": round(iou, 4),
            }
            if self._bbox_dim_deltas(bl_imgs[i]["bbox"], cd_imgs[j]["bbox"], entry):
                diffs.append(entry)
        for i in range(len(bl_imgs)):
            if i not in used_bl:
                diffs.append({"type": "IMAGE_MISSING", "element": "image",
                              "baseline_bbox": bl_imgs[i]["bbox"]})
        for j in range(len(cd_imgs)):
            if j not in used_cd:
                diffs.append({"type": "IMAGE_EXTRA", "element": "image",
                              "candidate_bbox": cd_imgs[j]["bbox"]})

        bl_draws = bl_spatial.get("drawings", [])
        cd_draws = cd_spatial.get("drawings", [])
        # normalize key to rect
        pairs, used_bl, used_cd = self._match_by_iou(bl_draws, cd_draws, "rect")
        for i, j, iou in pairs:
            entry = {
                "type": "DRAWING_DIFF", "element": "drawing",
                "baseline_rect": bl_draws[i]["rect"],
                "candidate_rect": cd_draws[j]["rect"],
                "iou": round(iou, 4),
            }
            if self._bbox_dim_deltas(bl_draws[i]["rect"], cd_draws[j]["rect"], entry):
                diffs.append(entry)
        for i in range(len(bl_draws)):
            if i not in used_bl:
                diffs.append({"type": "DRAWING_MISSING", "element": "drawing",
                              "baseline_rect": bl_draws[i]["rect"]})
        for j in range(len(cd_draws)):
            if j not in used_cd:
                diffs.append({"type": "DRAWING_EXTRA", "element": "drawing",
                              "candidate_rect": cd_draws[j]["rect"]})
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
                                 "categories": bd.categories,
                                 "severity": bd.severity, **d})
                for m in bd.missing_lines:
                    flat.append({"type": "LINE_MISSING", "page": bd.page,
                                 "block_id": bd.block_id, "block_text": bd.block_text,
                                 "line_text": m["text"], "baseline_bbox": m["bbox"],
                                 "severity": "HIGH", "categories": bd.categories})
                for e in bd.extra_lines:
                    flat.append({"type": "LINE_EXTRA", "page": bd.page,
                                 "block_id": bd.block_id, "block_text": bd.block_text,
                                 "line_text": e["text"], "candidate_bbox": e["bbox"],
                                 "severity": "MEDIUM", "categories": bd.categories})
                if bd.block_role == "BLOCK_MISSING":
                    flat.append({"type": "BLOCK_MISSING", "page": bd.page,
                                 "block_id": bd.block_id, "block_text": bd.block_text,
                                 "severity": bd.severity, "categories": bd.categories})
                elif bd.block_role == "BLOCK_EXTRA":
                    flat.append({"type": "BLOCK_EXTRA", "page": bd.page,
                                 "block_id": bd.block_id, "block_text": bd.block_text,
                                 "severity": bd.severity, "categories": bd.categories})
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
                        delta = sub.get("delta_pt", 0)
                        try:
                            d_abs = abs(float(delta))
                        except (TypeError, ValueError):
                            d_abs = 0
                        d_sev = ("CRITICAL" if d_abs > 5 else "HIGH" if d_abs > 2
                                 else "MEDIUM" if d_abs > 1 else "LOW")
                        bl_v = sub.get("baseline", "?")
                        cd_v = sub.get("candidate", "?")
                        if metric in ("FONT_NAME", "TEXT_MISMATCH"):
                            value_bit = f" MS={_escape(str(bl_v)[:60])} LO={_escape(str(cd_v)[:60])}"
                            delta_label = metric
                        else:
                            value_bit = f" MS={bl_v} LO={cd_v}"
                            delta_label = f"Δ={float(delta):+.2f}pt"
                        cats = " ".join(bd.get("categories") or [])
                        html += (f'<div class="line-diff {metric}">'
                                 f'<span class="delta-badge delta-{d_sev}">{delta_label}</span>'
                                 f'<b>{metric}</b> {_escape(ld.get("line_text",""))}'
                                 f' <small>{value_bit}</small>'
                                 f' <small>[{cats}]</small>'
                                 f'</div>')
                if bd.get("ooxml"):
                    html += f'<div class="block-meta">OOXML p#{bd["ooxml"].get("paragraph_index")}: '
                    html += f'{_escape(str(bd["ooxml"].get("pPr", "")))}</div>'
                if bd.get("suggested_lo_modules"):
                    html += '<div class="block-meta">LO: ' + _escape(
                        "; ".join(bd["suggested_lo_modules"][:2])) + '</div>'
                html += '</div>'  # block

            if pg.get("cumulative_y_drift"):
                cyd = pg["cumulative_y_drift"]
                html += (f'<div class="block-meta"><b>Cumulative Y drift:</b> '
                         f'{cyd.get("first_delta_pt")} → {cyd.get("last_delta_pt")} pt '
                         f'({cyd.get("hint")})</div>')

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
                      "line_text", "categories", "block_role"]
        rows = []
        for pd in report.page_diffs.values():
            for bd in pd.block_diffs:
                cats = "|".join(bd.categories or [])
                for ld in bd.line_diffs:
                    for sub in ld.get("differences", []):
                        rows.append({
                            "page": bd.page, "block_id": bd.block_id,
                            "block_text": bd.block_text,
                            "type": "LINE_GEOMETRY_DIFF", "severity": bd.severity,
                            "metric": sub["metric"], "delta_pt": sub.get("delta_pt", ""),
                            "baseline_value": sub.get("baseline", ""),
                            "candidate_value": sub.get("candidate", ""),
                            "line_text": ld.get("line_text", ""),
                            "categories": cats, "block_role": bd.block_role,
                        })
                for m in bd.missing_lines:
                    rows.append({
                        "page": bd.page, "block_id": bd.block_id,
                        "block_text": bd.block_text,
                        "type": "LINE_MISSING", "severity": "HIGH",
                        "metric": "", "delta_pt": "",
                        "baseline_value": str(m.get("bbox", "")),
                        "candidate_value": "",
                        "line_text": m.get("text", ""),
                        "categories": cats, "block_role": bd.block_role,
                    })
                for e in bd.extra_lines:
                    rows.append({
                        "page": bd.page, "block_id": bd.block_id,
                        "block_text": bd.block_text,
                        "type": "LINE_EXTRA", "severity": "MEDIUM",
                        "metric": "", "delta_pt": "",
                        "baseline_value": "",
                        "candidate_value": str(e.get("bbox", "")),
                        "line_text": e.get("text", ""),
                        "categories": cats, "block_role": bd.block_role,
                    })
                if bd.block_role in ("BLOCK_MISSING", "BLOCK_EXTRA") and not bd.line_diffs:
                    rows.append({
                        "page": bd.page, "block_id": bd.block_id,
                        "block_text": bd.block_text,
                        "type": bd.block_role, "severity": bd.severity,
                        "metric": "", "delta_pt": "",
                        "baseline_value": str(bd.baseline_block_bbox or ""),
                        "candidate_value": str(bd.candidate_block_bbox or ""),
                        "line_text": "",
                        "categories": cats, "block_role": bd.block_role,
                    })
            for sd in pd.spatial_diffs:
                rows.append({
                    "page": pd.page, "block_id": "", "block_text": sd.get("element", ""),
                    "type": sd["type"], "severity": "MEDIUM",
                    "metric": sd.get("metric", ""),
                    "delta_pt": sd.get("delta_y_pt", sd.get("delta_x_pt", "")),
                    "baseline_value": str(sd.get("baseline_bbox", sd.get("baseline_rect", ""))),
                    "candidate_value": str(sd.get("candidate_bbox", sd.get("candidate_rect", ""))),
                    "line_text": sd.get("detail", ""),
                    "categories": "|".join(sd.get("categories") or ["4E.1"]),
                    "block_role": "",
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
    parser.add_argument("--docx", default=None,
                        help="Optional source DOCX for OOXML property attach")
    args = parser.parse_args()

    baseline_ext = PDFGeometryExtractor(args.baseline, label="MS_Word")
    candidate_ext = PDFGeometryExtractor(args.candidate, label="LO_Writer")
    print(f"Extracting: {args.baseline}")
    print(f"Extracting: {args.candidate}")
    if args.docx:
        print(f"OOXML attach: {args.docx}")

    engine = GeometryDiffEngine(
        baseline_ext, candidate_ext,
        tolerance_pt=args.tolerance, docx_path=args.docx)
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
