"""Unit tests for structured compare fixes (P0–P3) without needing soffice."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pdf_geometry_extractor import GeometryDiffEngine, BlockDiff, _bbox_iou
from diff_classify import classify_block_diff, modules_for_categories


class _FakeEngine(GeometryDiffEngine):
    """Bypass PDF open; only use comparison helpers."""

    def __init__(self, tolerance_pt=0.5):
        self.tolerance = tolerance_pt
        self.baseline = None
        self.candidate = None
        self.docx_path = None
        self._ooxml_paragraphs = None


def _line(text, x0, y0, w, h, font="Calibri", size=11):
    return {
        "page": 0,
        "text": text,
        "bbox": [x0, y0, x0 + w, y0 + h],
        "y0": y0,
        "x0": x0,
        "width": w,
        "spans": [{"text": text, "font": font, "size": size,
                   "bbox": [x0, y0, x0 + w, y0 + h], "origin": [x0, y0],
                   "flags": 0, "color": 0}],
    }


def _block(lines, block_id=0):
    return {
        "block_id": block_id,
        "page": 0,
        "block_text": "\n".join(l["text"] for l in lines),
        "block_bbox": [
            min(l["bbox"][0] for l in lines),
            min(l["bbox"][1] for l in lines),
            max(l["bbox"][2] for l in lines),
            max(l["bbox"][3] for l in lines),
        ],
        "lines": lines,
    }


def test_newline_join_preserves_multiline_block_text():
    eng = _FakeEngine()
    bl = [_block([_line("A", 0, 0, 10, 12), _line("B", 0, 14, 10, 12)], 0)]
    cd = [_block([_line("A", 0, 1, 10, 12), _line("B", 0, 16, 10, 12)], 0)]
    pd = eng._compare_page_blocks(0, bl, cd)
    assert pd.block_diffs
    assert "\n" in pd.block_diffs[0].block_text
    assert "\\n" not in pd.block_diffs[0].block_text


def test_replace_leftover_emits_block_missing_extra():
    eng = _FakeEngine()
    bl = [
        _block([_line("only-ms-1", 0, 0, 40, 12)], 0),
        _block([_line("only-ms-2", 0, 20, 40, 12)], 1),
    ]
    cd = [
        _block([_line("only-lo-1", 0, 0, 40, 12)], 0),
    ]
    pd = eng._compare_page_blocks(0, bl, cd)
    roles = {b.block_role for b in pd.block_diffs}
    assert "BLOCK_MISSING" in roles or any(b.missing_lines for b in pd.block_diffs)
    # With unequal replace counts, leftover baseline must appear
    missing_roles = [b for b in pd.block_diffs if b.block_role == "BLOCK_MISSING"]
    assert len(missing_roles) >= 1


def test_line_height_and_font_metrics():
    eng = _FakeEngine(tolerance_pt=0.5)
    bl = _line("Hello", 10, 20, 50, 14, font="Arial", size=12)
    cd = _line("Hello", 10, 20, 50, 10, font="Calibri", size=11)
    item = eng._diff_single_line(0, 0, bl, cd)
    metrics = {d["metric"] for d in item["differences"]}
    assert "LINE_HEIGHT" in metrics
    assert "FONT_NAME" in metrics
    assert "FONT_SIZE" in metrics


def test_classify_y_offset_is_4a1():
    bd = BlockDiff(0, 0, "x")
    bd.line_diffs = [{
        "differences": [{"metric": "Y_OFFSET", "delta_pt": 3.0}]
    }]
    cats = classify_block_diff(bd)
    assert "4A.1" in cats
    assert modules_for_categories(cats)


def test_bbox_iou_overlap():
    a = [0, 0, 10, 10]
    b = [0, 0, 10, 10]
    assert abs(_bbox_iou(a, b) - 1.0) < 1e-6
    c = [100, 100, 110, 110]
    assert _bbox_iou(a, c) == 0.0


def test_spatial_iou_prefers_overlap_not_index():
    eng = _FakeEngine()
    bl = {"images": [
        {"type": "image", "bbox": [0, 0, 20, 20]},
        {"type": "image", "bbox": [100, 100, 120, 120]},
    ], "drawings": []}
    # candidate swapped order — index match would pair wrong
    cd = {"images": [
        {"type": "image", "bbox": [101, 101, 121, 121]},
        {"type": "image", "bbox": [1, 1, 21, 21]},
    ], "drawings": []}
    diffs = eng._compare_spatial(bl, cd)
    # both should match with high IoU; no MISSING/EXTRA if paired
    types = [d["type"] for d in diffs]
    assert "IMAGE_MISSING" not in types
    assert "IMAGE_EXTRA" not in types
