#!/bin/bash
# export_lo_pdf.sh — 使用 LibreOffice 无头模式将 docx 转换为 PDF
#
# 用法: ./scripts/export_lo_pdf.sh <input.docx> [output_dir]
# 默认输出: tests/lo_pdf/

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
INPUT="${1:?Usage: $0 <input.docx> [output_dir]}"
OUTDIR="${2:-$ROOT/tests/lo_pdf}"

mkdir -p "$OUTDIR"

SAL_DISABLE_OPENCL=1 \
SAL_USE_VCLPLUGIN=svp \
soffice --headless --norestore --nofirststartwizard \
  --convert-to pdf:writer_pdf_Export \
  --infilter="MS Word 2007 XML" \
  --outdir "$OUTDIR" \
  "$INPUT"

echo "PDF saved to $OUTDIR/"
