#!/bin/bash
# batch_diff.sh — 批量像素级 PDF 对比
#
# 依赖: diff-pdf, ghostscript, imagemagick
# 安装: sudo apt install diff-pdf ghostscript imagemagick

BASELINE_DIR="./baseline_pdf"
CANDIDATE_DIR="./lo_pdf"
DIFF_DIR="./diff_output"
THRESHOLD=0.01  # 差异像素比例阈值

mkdir -p "$DIFF_DIR"

for docx in ./test_docs/*.docx; do
    name=$(basename "$docx" .docx)
    baseline="${BASELINE_DIR}/${name}_ms.pdf"
    candidate="${CANDIDATE_DIR}/${name}_lo.pdf"
    diff_out="${DIFF_DIR}/${name}_diff.pdf"

    echo "=== Comparing: $name ==="

    # 方法 A: diff-pdf (推荐，支持文本提取)
    diff-pdf --view "$diff_out" \
             --output-diff="$diff_out" \
             "$baseline" "$candidate" 2>&1

    # 方法 B: ImageMagick (逐页光栅化对比)
    # 先渲染为 PNG 再对比
    gs -dNOPAUSE -dBATCH -sDEVICE=png16m -r150 \
       -sOutputFile="${DIFF_DIR}/${name}_ms_%d.png" "$baseline"
    gs -dNOPAUSE -dBATCH -sDEVICE=png16m -r150 \
       -sOutputFile="${DIFF_DIR}/${name}_lo_%d.png" "$candidate"

    # 逐页运行 compare
    for ms_png in "${DIFF_DIR}/${name}_ms_"*.png; do
        page_num=$(echo "$ms_png" | grep -oP '\d+')
        lo_png="${DIFF_DIR}/${name}_lo_${page_num}.png"
        compare -metric AE -fuzz 2% "$ms_png" "$lo_png" \
                "${DIFF_DIR}/${name}_page${page_num}_heatmap.png" 2>&1
    done

    echo "  → diff saved to $diff_out"
done
