#!/bin/bash
# run_geometry_compare.sh — 批量对指定文档集运行几何对比
#
# 用法: ./run_geometry_compare.sh [test_docs_dir] [tolerance_pt]

TEST_DOCS_DIR="${1:-./test_docs}"
BASELINE_DIR="./baseline_pdf"
LO_PDF_DIR="./lo_pdf"
REPORT_DIR="./reports"
TOLERANCE="${2:-0.5}"

mkdir -p "$REPORT_DIR"

for docx in "$TEST_DOCS_DIR"/*.docx; do
    name=$(basename "$docx" .docx)
    baseline="$BASELINE_DIR/${name}_ms.pdf"
    lo_pdf="$LO_PDF_DIR/${name}_lo.pdf"

    if [ ! -f "$baseline" ] || [ ! -f "$lo_pdf" ]; then
        echo "SKIP $name: missing PDF files"
        continue
    fi

    echo "=== Geometry compare: $name ==="
    python3 ../src/pdf_geometry_extractor.py \
        --baseline "$baseline" \
        --candidate "$lo_pdf" \
        --tolerance "$TOLERANCE" \
        --output "$REPORT_DIR/${name}"
done

echo ""
echo "All reports in $REPORT_DIR/"
