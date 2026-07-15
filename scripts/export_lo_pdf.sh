#!/bin/bash
# export_lo_pdf.sh — 使用 LibreOffice 无头模式将 docx 转换为 PDF
#
# 用法: ./export_lo_pdf.sh <input.docx> [output_dir]
# 示例: ./export_lo_pdf.sh test.docx /tmp/lo_output

INPUT="${1:?Usage: $0 <input.docx> [output_dir]}"
OUTDIR="${2:-./lo_pdf}"

mkdir -p "$OUTDIR"

SAL_DISABLE_OPENCL=1 \
SAL_USE_VCLPLUGIN=svp \
soffice --headless --norestore --nofirststartwizard \
  --convert-to pdf:writer_pdf_Export \
  --infilter="MS Word 2007 XML" \
  --outdir "$OUTDIR" \
  "$INPUT"

echo "PDF saved to $OUTDIR/"
