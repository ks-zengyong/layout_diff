"""
diff_classify.py — 将几何差异自动归入 layout-diff-spec 4A–4E，并给出建议 LO 模块。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set


# category → suggested LibreOffice touch points (map-style, verified names)
CATEGORY_MODULES = {
    "4A.1": [
        "sw/source/writerfilter/dmapper/DomainMapper_Impl.cxx (SetLineSpacing)",
        "sw/source/core/text/txtfrm.cxx (SwTextFrame::CalcLineSpace)",
    ],
    "4A.2": [
        "sw/source/writerfilter/dmapper/PropertyMap.cxx (RES_UL_SPACE)",
        "sw/source/core/text/txtfrm.cxx (CalcUpperSpace)",
    ],
    "4A.3": [
        "sw/source/writerfilter/dmapper/DomainMapperTableHandler.cxx",
        "sw/source/core/layout/tabfrm.cxx (SwTabFrame::MakeAll)",
    ],
    "4B.1": [
        "sw/source/writerfilter/dmapper/PropertyMap.cxx (fonts / char spacing)",
        "vcl/source/outdev/font.cxx (GetTextWidth)",
    ],
    "4B.2": [
        "sw/source/writerfilter/dmapper/PropertyMap.cxx (indent)",
        "sw/source/core/text/frmform.cxx (margins)",
    ],
    "4B.3": [
        "sw/source/writerfilter/dmapper/PropertyMap.cxx (RES_PARATR_ADJUST)",
        "sw/source/core/text/frmform.cxx (FormatLine)",
    ],
    "4C.1": [
        "sw/source/core/text/frmform.cxx (FormatLine / hyphenation)",
        "vcl GetTextWidth / font fallback",
    ],
    "4D.1": [
        "sw/source/core/layout/flowfrm.cxx (IsPageBreak)",
        "sw/source/core/layout/pagechg.cxx",
    ],
    "4E.1": [
        "sw/source/writerfilter/dmapper/GraphicImport.cxx",
        "sw/source/core/layout/fly.cxx / anchoredobject.cxx",
    ],
}


def _metrics_in_block(bd: Any) -> Set[str]:
    names: Set[str] = set()
    for ld in getattr(bd, "line_diffs", []) or []:
        for sub in ld.get("differences", []):
            names.add(sub.get("metric", ""))
    return names


def classify_block_diff(bd: Any) -> List[str]:
    """Return ordered unique category tags for a BlockDiff-like object."""
    cats: List[str] = []
    metrics = _metrics_in_block(bd)
    role = getattr(bd, "block_role", "paired") or "paired"

    if role == "BLOCK_MISSING" or role == "BLOCK_EXTRA":
        cats.append("4C.1")

    if bd.missing_lines or bd.extra_lines:
        cats.append("4C.1")

    if "Y_OFFSET" in metrics or "INTERLINE_GAP" in metrics or "LINE_HEIGHT" in metrics:
        cats.append("4A.1")
    if "CUMULATIVE_Y_DRIFT" in metrics:
        cats.append("4A.1")
    if "X_OFFSET" in metrics:
        cats.append("4B.2")
    if "LINE_WIDTH" in metrics:
        cats.append("4B.1")
    if "FONT_NAME" in metrics or "FONT_SIZE" in metrics:
        cats.append("4B.1")
    if "TEXT_MISMATCH" in metrics:
        cats.append("4C.1")

    # de-dupe preserve order
    seen: Set[str] = set()
    out: List[str] = []
    for c in cats:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out or ["4A.1"]  # default vertical if somehow empty with diffs


def classify_spatial(entry: Dict) -> List[str]:
    return ["4E.1"]


def modules_for_categories(categories: List[str]) -> List[str]:
    mods: List[str] = []
    seen: Set[str] = set()
    for c in categories:
        for m in CATEGORY_MODULES.get(c, []):
            if m not in seen:
                seen.add(m)
                mods.append(m)
    return mods


def attach_ooxml_to_block(
    block_text: str,
    paragraphs: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    Best-effort: match block text to a docx paragraph by substring / first-line.
    `paragraphs` is output of extract_paragraph_props or index→props map.
    """
    if not paragraphs or not block_text:
        return None
    needle = block_text.strip().split("\n")[0][:80]
    if not needle:
        return None

    best_idx = None
    best_score = 0
    for idx, props in paragraphs.items():
        runs = props.get("runs") or []
        text = "".join(r.get("text", "") for r in runs if isinstance(r, dict))
        if not text:
            continue
        score = 0
        if needle in text or text[:80] in needle:
            score = min(len(needle), len(text))
        elif needle[:20] and needle[:20] in text:
            score = 20
        if score > best_score:
            best_score = score
            best_idx = idx

    if best_idx is None or best_score < 8:
        return None
    props = paragraphs[best_idx]
    return {
        "paragraph_index": int(best_idx) if str(best_idx).isdigit() else best_idx,
        "pPr": props.get("pPr"),
        "match_score": best_score,
    }


def enrich_report_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Post-process a StructuredReport.to_dict() to ensure category tallies."""
    tally: Dict[str, int] = {}
    for pg in data.get("pages", {}).values():
        for bd in pg.get("blocks", []):
            for c in bd.get("categories") or []:
                tally[c] = tally.get(c, 0) + 1
        for sd in pg.get("spatial_diffs") or []:
            for c in sd.get("categories") or ["4E.1"]:
                tally[c] = tally.get(c, 0) + 1
    gs = data.setdefault("global_summary", {})
    gs["categories"] = tally
    return data
