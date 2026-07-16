#!/bin/bash
# run_geometry_compare.sh — 批量几何对比（与 tests/ 目录布局对齐）
#
# 用法（在 layout_diff 根目录）:
#   bash scripts/run_geometry_compare.sh [tolerance_pt]
#
# 路径约定（与 regenerate.bat 一致）:
#   tests/test_docs/tc*.docx
#   tests/baseline/{name}_ms.pdf
#   tests/lo_pdf/{name}.pdf
#   tests/reports/{name}.*

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TEST_DOCS_DIR="$ROOT/tests/test_docs"
BASELINE_DIR="$ROOT/tests/baseline"
LO_PDF_DIR="$ROOT/tests/lo_pdf"
REPORT_DIR="$ROOT/tests/reports"
TOLERANCE="${1:-0.5}"

mkdir -p "$REPORT_DIR"

for docx in "$TEST_DOCS_DIR"/tc*.docx; do
    [ -f "$docx" ] || continue
    name=$(basename "$docx" .docx)
    baseline="$BASELINE_DIR/${name}_ms.pdf"
    lo_pdf="$LO_PDF_DIR/${name}.pdf"

    if [ ! -f "$baseline" ] || [ ! -f "$lo_pdf" ]; then
        echo "SKIP $name: missing PDF files"
        continue
    fi

    echo "=== Geometry compare: $name ==="
    python3 "$ROOT/src/pdf_geometry_extractor.py" \
        --baseline "$baseline" \
        --candidate "$lo_pdf" \
        --tolerance "$TOLERANCE" \
        --docx "$docx" \
        --output "$REPORT_DIR/${name}"
done

echo ""
echo "All reports in $REPORT_DIR/"
