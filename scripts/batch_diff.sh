#!/bin/bash
# batch_diff.sh — 批量像素级 PDF 对比（与 tests/ 目录布局对齐）
#
# 依赖: diff-pdf, ghostscript, imagemagick
# 用法（在 layout_diff 根目录）: bash scripts/batch_diff.sh

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASELINE_DIR="$ROOT/tests/baseline"
CANDIDATE_DIR="$ROOT/tests/lo_pdf"
TEST_DOCS="$ROOT/tests/test_docs"
DIFF_DIR="$ROOT/tests/diff_output"
THRESHOLD=0.01

mkdir -p "$DIFF_DIR"

for docx in "$TEST_DOCS"/tc*.docx; do
    [ -f "$docx" ] || continue
    name=$(basename "$docx" .docx)
    baseline="${BASELINE_DIR}/${name}_ms.pdf"
    candidate="${CANDIDATE_DIR}/${name}.pdf"
    diff_out="${DIFF_DIR}/${name}_diff.pdf"

    if [ ! -f "$baseline" ] || [ ! -f "$candidate" ]; then
        echo "SKIP $name: missing PDF"
        continue
    fi

    echo "=== Comparing: $name ==="

    if command -v diff-pdf >/dev/null 2>&1; then
        diff-pdf --output-diff="$diff_out" "$baseline" "$candidate" 2>&1 || true
    else
        echo "  (diff-pdf not installed, skipping vector diff)"
    fi

    if command -v gs >/dev/null 2>&1 && command -v compare >/dev/null 2>&1; then
        gs -dNOPAUSE -dBATCH -sDEVICE=png16m -r150 \
           -sOutputFile="${DIFF_DIR}/${name}_ms_%d.png" "$baseline"
        gs -dNOPAUSE -dBATCH -sDEVICE=png16m -r150 \
           -sOutputFile="${DIFF_DIR}/${name}_lo_%d.png" "$candidate"

        for ms_png in "${DIFF_DIR}/${name}_ms_"*.png; do
            [ -f "$ms_png" ] || continue
            page_num=$(echo "$ms_png" | grep -oE '[0-9]+' | tail -1)
            lo_png="${DIFF_DIR}/${name}_lo_${page_num}.png"
            [ -f "$lo_png" ] || continue
            compare -metric AE -fuzz 2% "$ms_png" "$lo_png" \
                    "${DIFF_DIR}/${name}_page${page_num}_heatmap.png" 2>&1 || true
        done
    fi

    echo "  → outputs under $DIFF_DIR (threshold note: $THRESHOLD)"
done
