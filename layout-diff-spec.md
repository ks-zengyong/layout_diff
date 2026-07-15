# LibreOffice Writer 与 Microsoft Word DOCX 布局一致性修复 — 技术规范

> **版本**: 1.0
> **适用代码基线**: LibreOffice core (libo-core)，`sw/source/core/layout/`、`writerfilter/`、`oox/`
> **目标**: 通过 PDF 输出的几何对比，反向定位 Writer 布局引擎缺陷，给出源码级修复方案

---

## 1. 目标与范围

### 1.1 总目标

通过对同一 `.docx` 文件分别在 Microsoft Word 与 LibreOffice Writer 中渲染并导出为 PDF，提取每个字符/行/段落的精确包围盒（bounding box），进行自动化几何对比。当坐标误差超过 **0.5pt**（约 0.176mm）时视为布局差异，反向定位 LO Writer 布局引擎中产生该差异的源码位置，给出修复方案并实现。

### 1.2 范围界定

**包含：**

| 类别 | 具体内容 |
|------|---------|
| 段落布局 | 行距（line spacing）、段前/段后间距、首行缩进、对齐方式 |
| 文本行 | 字符位置 (x/y)、字间距、换行位置、连字符位置 |
| 表格 | 列宽、行高、单元格边距、表格对齐、跨页行为 |
| 图片/图形 | 图文环绕、锚定位置、文本框定位、inline 与 floating 对象 |
| 分页 | 分页位置、widow/orphan 控制、段中不分页 |
| 页面级 | 页边距、页眉页脚位置、栏宽 |

**暂不包含:**

- OLE 嵌入对象、ActiveX 控件
- 动态域（如 `TOC`、`PAGE`、`NUMPAGES` 的计算结果差异）
- 表单字段、内容控件渲染
- 修订标记（Track Changes）的显示差异
- 竖排文字（东亚排版）的详细差异
- PDF/A 合规性差异

---

## 2. 差异获取与基准制备

### 2.1 基准 PDF（Microsoft Word）

**环境要求：**
- Windows 10/11 专业版或企业版
- Microsoft Word 2019 / Microsoft 365（版本需锁定，避免升级引入变化）
- 安装与 LO 环境完全相同的字体文件（见 2.3）

**生成命令（PowerShell）：**

```powershell
# 在 Word 中设置：Layout → Size = A4, Margins = Normal(2.54cm)
# 建议使用 Word COM 自动化实现无头导出
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$doc = $word.Documents.Open("C:\test\sample.docx")
$doc.ExportAsFixedFormat("C:\test\baseline_ms.pdf", 17, $false) # 17 = wdExportFormatPDF
$doc.Close()
$word.Quit()
```

**关键约束：**
- 导出前确认 `Options → Advanced → Display → "Use draft font in Draft and Outline views"` 已关闭
- 导出选项必须包含 **Document structure tags for accessibility**（确保文本可提取）
- 禁止使用 PDF/A 模式（会改变字体嵌入行为）

### 2.2 待测 PDF（LibreOffice Writer）

**环境要求：**
- LibreOffice 版本明确记录（推荐从源码编译的版本，便于回溯）
- 使用 **无头模式** 转换，排除 GUI 渲染管线的干扰

**生成命令：**

```bash
# Linux
soffice --headless --convert-to pdf \
  --infilter="MS Word 2007 XML" \
  --outdir /tmp/lo_output \
  /test/sample.docx

# 或者显式指定宏安全性和字体配置路径
SAL_DISABLE_OPENCL=1 \
SAL_USE_VCLPLUGIN=svp \
soffice --headless --norestore --nofirststartwizard \
  --convert-to pdf:writer_pdf_Export \
  --outdir /tmp/lo_output \
  /test/sample.docx
```

**关键约束：**
- 环境变量 `SAL_DISABLE_OPENCL=1`：禁用 OpenCL 加速以避免数值精度差异
- `SAL_USE_VCLPLUGIN=svp`：使用无 GUI 的虚拟 VCL 后端，确保与 headless 模式一致
- 转换前需确保 `~/.config/libreoffice/4/user/registrymodifications.xcu` 中字体替换表已配置完毕

### 2.3 字体一致性保障

**核心原则：** 字体度量差异是布局对比中最常见的误判来源。必须在两套渲染环境中使用**完全相同的字体文件**。

**实施步骤：**

1. **字体清单采集：**
   ```powershell
   # 列出当前系统的所有字体
   Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'
   ```

2. **核心字体集安装（Linux 下）：**
   ```bash
   # 将 Microsoft Core Fonts 安装到系统
   sudo apt install ttf-mscorefonts-installer
   # 或者手动复制 .ttf/.otf 到 /usr/local/share/fonts/ 并 fc-cache -fv
   ```

3. **LibreOffice 字体替换表配置：**
   编辑 `share/fonts/fonts.substitutions` 或在 UI 中：
   `Tools → Options → LibreOffice Writer → Basic Fonts (Western)` 确认默认字体。

4. **验证字体度量一致性：**
   ```python
   # 使用 fontTools 检查关键度量
   from fontTools.ttLib import TTFont
   import os

   fonts_to_check = ['Calibri', 'Cambria', 'Times New Roman', 'Arial']
   for fname in fonts_to_check:
       font_path = find_font_file(fname)
       tt = TTFont(font_path)
       os2 = tt['OS/2']
       print(f"{fname}: sTypoAscender={os2.sTypoAscender}, "
             f"sTypoDescender={os2.sTypoDescender}, "
             f"sTypoLineGap={os2.sTypoLineGap}, "
             f"usWinAscent={os2.usWinAscent}, "
             f"usWinDescent={os2.usWinDescent}")
   ```

5. **结果判定：**
   两套环境对同一字体文件的 `OS/2` 表和 `hhea` 表度量值必须完全一致。若不一致，检查是否 LO 使用了后备字体或不同版本的字体文件。

---

## 3. 多层级对比工具链与自动化

### 3.1 可视化像素级对比（一级扫描）

**工具：** diff-pdf 或 ImageMagick `compare`

**脚本：**

```bash
#!/bin/bash
# batch_diff.sh — 批量像素级 PDF 对比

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
```

**输出：** 每份文档的差异热力图 PDF + 逐页高亮 PNG。标记差异页面编号，供后续精确提取时聚焦。

### 3.2 文本及坐标精确提取对比（核心）

**工具：** Python 3.10+ + PyMuPDF (fitz) 1.24+

#### 3.2.1 架构设计

```
┌──────────────┐     ┌──────────────┐
│  baseline.pdf│     │ candidate.pdf│
│  (MS Word)   │     │  (LO Writer) │
└──────┬───────┘     └──────┬───────┘
       │                    │
       ▼                    ▼
┌──────────────┐     ┌──────────────┐
│  Extractor   │     │  Extractor   │
│  (pymupdf)   │     │  (pymupdf)   │
└──────┬───────┘     └──────┬───────┘
       │                    │
       ▼                    ▼
  [BaselineData]       [CandidateData]
  dict: page→[Block→[Line→[Span(xy,text)]]]
       │                    │
       └────────┬───────────┘
                ▼
       ┌──────────────────┐
       │ TextAligner      │
       │ (needleman-wunsch│
       │   or diff-match) │
       └────────┬─────────┘
                ▼
       ┌──────────────────┐
       │ DifferenceEngine │
       │  - compare Y pos │
       │  - compare X pos │
       │  - compare width │
       │  - page break    │
       └────────┬─────────┘
                ▼
       ┌──────────────────┐
       │  DiffReport      │
       │  JSON/HTML/CSV   │
       └──────────────────┘
```

#### 3.2.2 提取器核心代码（伪代码 → 可直接运行）

```python
"""
pdf_geometry_extractor.py — 使用 PyMuPDF 提取 PDF 文本布局几何信息

输出结构:
{
    "pages": {
        "1": {
            "width": 595.0,   # 页面宽度 (pt)
            "height": 842.0,  # 页面高度 (pt)
            "blocks": [
                {
                    "bbox": [x0, y0, x1, y1],  # 块包围盒
                    "lines": [
                        {
                            "bbox": [x0, y0, x1, y1],
                            "spans": [
                                {
                                    "text": "Hello",
                                    "bbox": [x0, y0, x1, y1],
                                    "font": "Calibri",
                                    "size": 11.0,
                                    "origin": [x, y]
                                }
                            ]
                        }
                    ]
                }
            ]
        }
    }
}
"""

import fitz  # PyMuPDF
import json
from pathlib import Path
from typing import Dict, List, Any


class PDFGeometryExtractor:
    """从 PDF 中提取文本及其精确包围盒"""

    def __init__(self, pdf_path: str, label: str = ""):
        self.pdf_path = pdf_path
        self.label = label
        self.doc = fitz.open(pdf_path)

    def extract_all(self) -> Dict[str, Any]:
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

        # 使用 "dict" 模式获取结构化信息
        text_page = page.get_text("dict")
        for block in text_page.get("blocks", []):
            # 只处理文本块 (type 0)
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

    def extract_lines_flat(self, page_num: int) -> List[Dict]:
        """将某页提取为扁平的行列表（方便对比）"""
        page_data = self._extract_page(self.doc[page_num], page_num)
        lines = []
        for block in page_data["blocks"]:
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
        return lines

    def close(self):
        if self.doc:
            self.doc.close()


# ---------------------------------------------------------------------------
# 对比引擎
# ---------------------------------------------------------------------------

class GeometryDiffEngine:
    """比对两份 PDF 的行/段落几何差异"""

    def __init__(self, baseline: PDFGeometryExtractor,
                 candidate: PDFGeometryExtractor,
                 tolerance_pt: float = 0.5):
        self.baseline = baseline       # MS Word 基准
        self.candidate = candidate     # LO Writer 待测
        self.tolerance = tolerance_pt

    def compare_all_pages(self) -> List[Dict]:
        """返回所有差异项列表"""
        diffs = []
        total_pages = min(
            self.baseline.doc.page_count,
            self.candidate.doc.page_count
        )

        for p in range(total_pages):
            bl_lines = self.baseline.extract_lines_flat(p)
            cd_lines = self.candidate.extract_lines_flat(p)

            page_diffs = self._compare_page_lines(p, bl_lines, cd_lines)
            diffs.extend(page_diffs)

        # 页数差异本身也是重要信号
        if self.baseline.doc.page_count != self.candidate.doc.page_count:
            diffs.append({
                "type": "PAGE_COUNT_MISMATCH",
                "baseline_pages": self.baseline.doc.page_count,
                "candidate_pages": self.candidate.doc.page_count,
                "severity": "CRITICAL"
            })

        return diffs

    def _compare_page_lines(self, page: int,
                            bl_lines: List[Dict],
                            cd_lines: List[Dict]) -> List[Dict]:
        """逐行对比，使用文本相似度做行对齐"""
        diffs = []

        # 如果行数相同，按序号直接对比
        if len(bl_lines) == len(cd_lines):
            for i, (bl, cd) in enumerate(zip(bl_lines, cd_lines)):
                item = self._diff_single_line(page, i, bl, cd)
                if item:
                    diffs.append(item)

        # 行数不同 → 使用序列对齐
        else:
            aligned = self._align_lines(bl_lines, cd_lines)
            for pair in aligned:
                if pair["type"] == "match":
                    item = self._diff_single_line(
                        page, pair["idx_bl"], pair["bl"], pair["cd"]
                    )
                    if item:
                        diffs.append(item)
                elif pair["type"] == "missing_in_candidate":
                    diffs.append({
                        "type": "LINE_MISSING",
                        "page": page,
                        "line_text": pair["bl"]["text"][:80],
                        "baseline_bbox": pair["bl"]["bbox"],
                        "severity": "HIGH"
                    })
                elif pair["type"] == "extra_in_candidate":
                    diffs.append({
                        "type": "LINE_EXTRA",
                        "page": page,
                        "line_text": pair["cd"]["text"][:80],
                        "candidate_bbox": pair["cd"]["bbox"],
                        "severity": "MEDIUM"
                    })

        return diffs

    def _align_lines(self, bl_lines: List[Dict],
                     cd_lines: List[Dict]) -> List[Dict]:
        """
        使用基于文本相似度的贪心对齐。
        （生产级实现建议用 difflib.SequenceMatcher 或
           needleman-wunsch 动态规划)
        """
        import difflib

        bl_texts = [l["text"] for l in bl_lines]
        cd_texts = [l["text"] for l in cd_lines]
        matcher = difflib.SequenceMatcher(None, bl_texts, cd_texts)

        pairs = []
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for k in range(i2 - i1):
                    pairs.append({
                        "type": "match",
                        "idx_bl": i1 + k,
                        "bl": bl_lines[i1 + k],
                        "cd": cd_lines[j1 + k]
                    })
            elif tag == "delete":
                for k in range(i1, i2):
                    pairs.append({
                        "type": "missing_in_candidate",
                        "bl": bl_lines[k]
                    })
            elif tag == "insert":
                for k in range(j1, j2):
                    pairs.append({
                        "type": "extra_in_candidate",
                        "cd": cd_lines[k]
                    })
            # 'replace' → 视作 delete + insert
            elif tag == "replace":
                for k in range(i1, i2):
                    pairs.append({
                        "type": "missing_in_candidate",
                        "bl": bl_lines[k]
                    })
                for k in range(j1, j2):
                    pairs.append({
                        "type": "extra_in_candidate",
                        "cd": cd_lines[k]
                    })
        return pairs

    def _diff_single_line(self, page: int, line_idx: int,
                          bl: Dict, cd: Dict) -> Dict | None:
        """对比单行的所有几何维度"""
        diffs = []

        # ── Y 坐标（垂直位置）──
        dy = bl["y0"] - cd["y0"]
        if abs(dy) > self.tolerance:
            diffs.append({
                "metric": "Y_OFFSET",
                "baseline": round(bl["y0"], 3),
                "candidate": round(cd["y0"], 3),
                "delta_pt": round(dy, 3),
                "direction": "down" if dy < 0 else "up"
            })

        # ── X 坐标（水平起始位置）──
        dx = bl["x0"] - cd["x0"]
        if abs(dx) > self.tolerance:
            diffs.append({
                "metric": "X_OFFSET",
                "baseline": round(bl["x0"], 3),
                "candidate": round(cd["x0"], 3),
                "delta_pt": round(dx, 3),
                "direction": "right" if dx < 0 else "left"
            })

        # ── 行宽度 ──
        dw = bl["width"] - cd["width"]
        if abs(dw) > self.tolerance:
            diffs.append({
                "metric": "LINE_WIDTH",
                "baseline": round(bl["width"], 3),
                "candidate": round(cd["width"], 3),
                "delta_pt": round(dw, 3)
            })

        if not diffs:
            return None

        return {
            "type": "LINE_GEOMETRY_DIFF",
            "page": page,
            "line_idx": line_idx,
            "line_text": bl["text"][:120],
            "baseline_bbox": bl["bbox"],
            "candidate_bbox": cd["bbox"],
            "differences": diffs,
            "severity": self._assess_severity(diffs)
        }

    def _assess_severity(self, diffs: List[Dict]) -> str:
        """根据差异大小评估严重程度"""
        max_delta = max(abs(d["delta_pt"]) for d in diffs)
        if max_delta > 5.0:
            return "CRITICAL"
        elif max_delta > 2.0:
            return "HIGH"
        elif max_delta > 1.0:
            return "MEDIUM"
        else:
            return "LOW"


# ---------------------------------------------------------------------------
# 报告生成
# ---------------------------------------------------------------------------

class DiffReportGenerator:
    """生成 JSON、HTML 和 CSV 格式的差异报告"""

    @staticmethod
    def to_json(diffs: List[Dict], output_path: str):
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(diffs, f, indent=2, ensure_ascii=False)
        print(f"JSON report saved to {output_path}")

    @staticmethod
    def to_csv(diffs: List[Dict], output_path: str):
        import csv
        fieldnames = ["type", "page", "line_text", "severity",
                      "metric", "delta_pt",
                      "baseline_value", "candidate_value"]
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for d in diffs:
                if d["type"] == "LINE_GEOMETRY_DIFF":
                    for sub in d.get("differences", []):
                        bv = sub.get("baseline", "")
                        cv = sub.get("candidate", "")
                        writer.writerow({
                            "type": d["type"],
                            "page": d["page"],
                            "line_text": d["line_text"][:80],
                            "severity": d["severity"],
                            "metric": sub["metric"],
                            "delta_pt": sub["delta_pt"],
                            "baseline_value": bv,
                            "candidate_value": cv
                        })
                else:
                    writer.writerow({
                        "type": d["type"],
                        "page": d.get("page", ""),
                        "line_text": d.get("line_text", ""),
                        "severity": d.get("severity", ""),
                        "metric": d["type"],
                        "delta_pt": "",
                        "baseline_value": str(d.get("baseline_bbox", "")),
                        "candidate_value": str(d.get("candidate_bbox", ""))
                    })
        print(f"CSV report saved to {output_path}")

    @staticmethod
    def to_html(diffs: List[Dict], output_path: str):
        """生成带分类统计的 HTML 报告"""
        html = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Layout Diff Report</title>
<style>
body{font-family:system-ui;margin:2em}
.severity-CRITICAL{background:#ffcccc}
.severity-HIGH{background:#ffe0cc}
.severity-MEDIUM{background:#fff3cd}
.severity-LOW{background:#f0f0f0}
.metric-Y_OFFSET{color:#d00}
.metric-X_OFFSET{color:#00d}
.metric-LINE_WIDTH{color:#0a0}
table{border-collapse:collapse;width:100%}
th,td{border:1px solid #ccc;padding:4px 8px;font-size:0.9em}
</style></head><body>
<h1>Layout Diff Report</h1>"""

        # 统计
        from collections import Counter
        types = Counter(d["type"] for d in diffs)
        severities = Counter(d.get("severity", "?") for d in diffs)
        html += "<h2>Summary</h2><ul>"
        html += f"<li>Total diffs: {len(diffs)}</li>"
        for t, c in types.most_common():
            html += f"<li>{t}: {c}</li>"
        html += "</ul><ul>"
        for s, c in severities.most_common():
            html += f"<li>{s}: {c}</li>"
        html += "</ul>"

        html += "<h2>Details</h2><table><tr>"
        html += "<th>Type</th><th>Page</th><th>Line</th><th>Metric</th>"
        html += "<th>Δ(pt)</th><th>Baseline</th><th>Candidate</th><th>Severity</th>"
        html += "</tr>"
        for d in diffs[:500]:
            sev = d.get("severity", "")
            if d["type"] == "LINE_GEOMETRY_DIFF":
                for sub in d.get("differences", []):
                    html += (
                        f'<tr class="severity-{sev}">'
                        f'<td>{d["type"]}</td>'
                        f'<td>{d["page"]}</td>'
                        f'<td title="{d["line_text"]}">{d["line_text"][:60]}</td>'
                        f'<td class="metric-{sub["metric"]}">{sub["metric"]}</td>'
                        f'<td>{sub["delta_pt"]}</td>'
                        f'<td>{sub.get("baseline","")}</td>'
                        f'<td>{sub.get("candidate","")}</td>'
                        f'<td>{sev}</td></tr>'
                    )
            else:
                html += (
                    f'<tr class="severity-{sev}">'
                    f'<td>{d["type"]}</td>'
                    f'<td>{d.get("page","")}</td>'
                    f'<td>{d.get("line_text","")[:60]}</td>'
                    f'<td>{d["type"]}</td><td>-</td><td>-</td><td>-</td>'
                    f'<td>{sev}</td></tr>'
                )
        html += "</table></body></html>"
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"HTML report saved to {output_path}")


# ---------------------------------------------------------------------------
# 主入口示例
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Compare PDF layout geometry between MS Word and LO Writer"
    )
    parser.add_argument("--baseline", required=True,
                        help="Path to baseline PDF (MS Word output)")
    parser.add_argument("--candidate", required=True,
                        help="Path to candidate PDF (LO Writer output)")
    parser.add_argument("--tolerance", type=float, default=0.5,
                        help="Coordinate difference tolerance in pt (default: 0.5)")
    parser.add_argument("--output", default="diff_report",
                        help="Output report base path (without extension)")
    args = parser.parse_args()

    # 提取
    baseline_ext = PDFGeometryExtractor(args.baseline, label="MS_Word")
    candidate_ext = PDFGeometryExtractor(args.candidate, label="LO_Writer")

    print(f"Extracting: {args.baseline}")
    print(f"Extracting: {args.candidate}")

    # 对比
    engine = GeometryDiffEngine(baseline_ext, candidate_ext,
                                tolerance_pt=args.tolerance)
    diffs = engine.compare_all_pages()

    print(f"Found {len(diffs)} geometry differences "
          f"(tolerance = {args.tolerance}pt)")

    # 输出多格式报告
    DiffReportGenerator.to_json(diffs, f"{args.output}.json")
    DiffReportGenerator.to_csv(diffs, f"{args.output}.csv")
    DiffReportGenerator.to_html(diffs, f"{args.output}.html")

    baseline_ext.close()
    candidate_ext.close()
```

#### 3.2.3 自动化批处理脚本

```bash
#!/bin/bash
# run_geometry_compare.sh — 批量对指定文档集运行几何对比

TEST_DOCS_DIR="./test_docs"
BASELINE_DIR="./baseline_pdf"
LO_PDF_DIR="./lo_pdf"
REPORT_DIR="./reports"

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
    python3 pdf_geometry_extractor.py \
        --baseline "$baseline" \
        --candidate "$lo_pdf" \
        --tolerance 0.5 \
        --output "$REPORT_DIR/${name}"
done

echo "All reports in $REPORT_DIR/"
```

### 3.3 OOXML 内部属性对比

当几何对比定位到差异段落后，需要深入 OOXML 导入层确认根因。

#### 3.3.1 DOCX 解包与 XML 提取

```bash
# docx 本质是 ZIP 归档
unzip -o sample.docx -d sample_docx_unpacked/
# 关键文件:
#   word/document.xml          — 文档正文内容
#   word/styles.xml            — 样式定义
#   word/numbering.xml         — 编号/列表定义
#   word/theme/theme1.xml      — 主题（字体、颜色）
#   word/settings.xml          — 文档设置（兼容性选项）
```

#### 3.3.2 针对性 XML 属性提取脚本

```python
"""
ooxml_property_extractor.py — 从解包的 docx 中提取指定段落的 OOXML 属性

针对差异段落，提取 w:pPr 和 w:rPr，与 LO 导入后的内部属性对照
"""

import zipfile
from lxml import etree
from pathlib import Path
import json

# OOXML namespace map
NS = {
    'w':  'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    'r':  'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'mc': 'http://schemas.openxmlformats.org/markup-compatibility/2006',
    'w14':'http://schemas.microsoft.com/office/word/2010/wordml',
    'w15':'http://schemas.microsoft.com/office/word/2012/wordml',
    'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing',
    'a':  'http://schemas.openxmlformats.org/drawingml/2006/main',
}

def extract_paragraph_props(docx_path: str, para_indices: list[int]) -> dict:
    """从 docx 中提取指定索引的段落属性"""
    result = {}
    with zipfile.ZipFile(docx_path, 'r') as z:
        with z.open('word/document.xml') as f:
            tree = etree.parse(f)
            root = tree.getroot()
            paragraphs = root.findall('.//w:p', NS)

            for idx in para_indices:
                if idx >= len(paragraphs):
                    continue
                para = paragraphs[idx]
                props = {}

                # w:pPr → 段落属性
                pPr = para.find('./w:pPr', NS)
                if pPr is not None:
                    props['pPr'] = parse_pPr(pPr)

                # w:r → 每个 run 的属性
                runs = []
                for run in para.findall('./w:r', NS):
                    run_props = {}
                    rPr = run.find('./w:rPr', NS)
                    if rPr is not None:
                        run_props['rPr'] = parse_rPr(rPr)
                    t = run.find('./w:t', NS)
                    if t is not None and t.text:
                        run_props['text'] = t.text
                    runs.append(run_props)
                props['runs'] = runs
                result[str(idx)] = props

    return result


def parse_pPr(pPr: etree.Element) -> dict:
    """解析段落属性，返回可读字典"""
    props = {}
    for child in pPr:
        tag = etree.QName(child).localname
        if tag == 'spacing':
            # w:before, w:after, w:line, w:lineRule
            props['spacing'] = {k: child.get(f'{{{NS["w"]}}}{k}')
                                for k in ['before', 'after', 'line', 'lineRule']
                                if child.get(f'{{{NS["w"]}}}{k}')}
        elif tag == 'jc':
            props['alignment'] = child.get(f'{{{NS["w"]}}}val')
        elif tag == 'ind':
            props['indent'] = {k: child.get(f'{{{NS["w"]}}}{k}')
                               for k in ['left', 'right', 'firstLine', 'hanging']
                               if child.get(f'{{{NS["w"]}}}{k}')}
        elif tag == 'keepNext':
            props['keepNext'] = True
        elif tag == 'keepLines':
            props['keepLines'] = True
        elif tag == 'pageBreakBefore':
            props['pageBreakBefore'] = True
        elif tag == 'widowControl':
            props['widowControl'] = child.get(f'{{{NS["w"]}}}val') != 'off'
    return props


def parse_rPr(rPr: etree.Element) -> dict:
    """解析 run 属性"""
    props = {}
    for child in rPr:
        tag = etree.QName(child).localname
        if tag == 'rFonts':
            props['font'] = {k: child.get(f'{{{NS["w"]}}}{k}')
                             for k in ['ascii', 'hAnsi', 'eastAsia', 'cs',
                                       'asciiTheme', 'hAnsiTheme']
                             if child.get(f'{{{NS["w"]}}}{k}')}
        elif tag == 'sz':
            props['size'] = child.get(f'{{{NS["w"]}}}val')  # half-points
        elif tag == 'szCs':
            props['sizeCs'] = child.get(f'{{{NS["w"]}}}val')
        elif tag == 'spacing':
            props['charSpacing'] = child.get(f'{{{NS["w"]}}}val')
        elif tag == 'b':
            props['bold'] = True
        elif tag == 'i':
            props['italic'] = True
    return props


def extract_compatibility_settings(docx_path: str) -> dict:
    """提取 word/settings.xml 中的兼容性选项"""
    with zipfile.ZipFile(docx_path, 'r') as z:
        try:
            with z.open('word/settings.xml') as f:
                tree = etree.parse(f)
                root = tree.getroot()
                compat = root.find('.//w:compat', NS)
                if compat is None:
                    return {}
                return {etree.QName(child).localname: child.get(f'{{{NS["w"]}}}val', 'true')
                        for child in compat}
        except KeyError:
            return {}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--docx", required=True, help="Path to .docx")
    parser.add_argument("--paragraphs", default="0,1,2",
                        help="Comma-separated paragraph indices")
    args = parser.parse_args()
    indices = [int(x) for x in args.paragraphs.split(",")]
    props = extract_paragraph_props(args.docx, indices)
    compat = extract_compatibility_settings(args.docx)
    output = {"paragraphs": props, "compatibilitySettings": compat}
    print(json.dumps(output, indent=2, ensure_ascii=False))
```

#### 3.3.3 LO 导入层属性对照

在 LO 源码中，OOXML 属性通过 `writerfilter/dmapper/PropertyMap.cxx` 和 `DomainMapper_Impl.cxx` 转换为 Writer 内部属性（`SvxItemSet`）。对照方法：

1. **启用属性日志：** 在 `DomainMapper_Impl.cxx` 的段落属性 `sprm` 处理函数中，添加 `SAL_INFO("writerfilter", ...)` 输出每个解析到的属性名和值。
2. **使用 `oo::dump` 调试设施：** 在 `sw/source/core/layout/dumpfilter.cxx` 中已有布局 dump 功能，可以在导入完成后 dump 文档模型并与 OOXML 原始属性对比。
3. **使用 Python 脚本同步对比：** 将 `extract_paragraph_props()` 输出与 `PropertyMap` dump 输出做 diff。

---

## 4. 差异分类与根因映射

### 4.1 分类树

```
Layout Difference
├── 4A. 垂直间距差异 (Vertical Spacing)
│   ├── 4A.1 行距 (Line Spacing)
│   │   ├── Single/Multiple/Exactly 与 MS 行为不一致
│   │   └── baseline-to-baseline vs leading 计算方式差异
│   ├── 4A.2 段前/段后间距
│   │   ├── 相邻段落间距合并规则 (collapsing margins)
│   │   └── 同一样式段落的 "Don't add space" 处理
│   └── 4A.3 表格行高
│       ├── w:trHeight 的 'atLeast' vs 'exact' 规则
│       └── 表格内嵌套段落的行距影响
│
├── 4B. 水平间距差异 (Horizontal Spacing)
│   ├── 4B.1 字符/单词间距
│   │   ├── 字体度量（glyph advance width）
│   │   └── w:spacing (character spacing) 的单位解释 (twips/pt)
│   ├── 4B.2 缩进
│   │   ├── 首行缩进 (firstLine) 和悬挂缩进 (hanging) 计算
│   │   └── 列表编号与文本之间的 Tab 位置差异
│   ├── 4B.3 对齐
│   │   ├── Justify 对齐的分词算法差异
│   │   └── 最后一个非满行（last line）处理
│   └── 4B.4 表格列宽
│       ├── w:tblGrid 百分比列宽与绝对列宽转换
│       └── 表格总宽度 > 页边距时的自动缩放行为
│
├── 4C. 文本流/断行差异 (Text Flow)
│   ├── 4C.1 断行位置
│   │   ├── 连字符规则 (hyphenation zone, hyphenation limit)
│   │   └── CJK/拉丁文混合断行规则
│   └── 4C.2 换行符与特殊字符宽度
│       ├── Soft Hyphen (U+00AD) 宽度
│       └── Non-breaking space / Zero-width space
│
├── 4D. 分页差异 (Page Breaking)
│   ├── 4D.1 自动分页位置
│   │   ├── widow/orphan 控制 (w:widowControl)
│   │   ├── keepNext / keepLines 属性
│   │   └── 表格跨页时的标题行重复 (w:tblHeader)
│   └── 4D.2 显式分页符
│       ├── w:br type="page" 前后间距
│       └── 段前分页 (pageBreakBefore) 与前页间距
│
└── 4E. 对象定位差异 (Object Positioning)
    ├── 4E.1 图片/图形锚定
    │   ├── 相对定位 (w:positionH / w:positionV)
    │   └── 与段落/页边距/字符的相对偏移
    ├── 4E.2 图文环绕
    │   ├── wrapping polygon 计算
    │   └── wrapTight vs wrapSquare 边距
    └── 4E.3 文本框
        └── 文本框内边距 (w:textboxTightWrap)
```

### 4.2 差异 → 源码模块映射表

| 差异类别 | OOXML 属性 | LO 导入层源码 | LO 布局引擎源码 | 关键数据结构/函数 |
|----------|-----------|-------------|---------------|-----------------|
| **4A.1 行距** | `w:spacing` (`w:line`, `w:lineRule`) | `sw/source/writerfilter/dmapper/PropertyMap.cxx` → `NS_ooxml::LN_CT_Spacing_line` | `sw/source/core/layout/flowfrm.cxx` → `SwTextFrame::CalcLineSpace()` | `SwLineLayout`, `SwTwips`, `SvxLineSpacingItem` |
| **4A.2 段间距** | `w:spacing` (`w:before`, `w:after`, `w:beforeAutospacing`) | `PropertyMap.cxx` → `RES_UL_SPACE` 转换 | `sw/source/core/layout/flowfrm.cxx` → `SwTextFrame::CalcUpperSpace()` | `SvxInterLineSpaceItem` |
| **4A.3 表格行高** | `w:trHeight` (`w:val`, `w:hRule`) | `sw/source/writerfilter/dmapper/DomainMapperTableHandler.cxx` | `sw/source/core/layout/tabfrm.cxx` → `SwTabFrame::MakeAll()` | `SwTableLine`, `SwFmtFrmSize` |
| **4B.1 字宽/间距** | `w:rPr/w:spacing`, `w:rPr/w:rFonts` | `sw/source/writerfilter/dmapper/PropertyMap.cxx` → 字体属性处理 | `vcl/source/outdev/font.cxx` → `OutputDevice::GetTextWidth()` | `FontMetric`, `ImplFontMetricData` |
| **4B.2 缩进** | `w:ind` (`w:left`, `w:firstLine`, `w:hanging`) | `PropertyMap.cxx` → `RES_MARGIN_LEFT` 等 | `sw/source/core/layout/flowfrm.cxx` → `SwTextFrame::CalcLeftMargin()` | `SvxLRSpaceItem` |
| **4B.3 对齐** | `w:jc` | `PropertyMap.cxx` → `RES_PARATR_ADJUST` | `sw/source/core/layout/flowfrm.cxx` → `SwTextFrame::FormatLine()` | `SvxAdjustItem` |
| **4B.4 表格列宽** | `w:tblGrid/w:gridCol`, `w:tcPr/w:tcW` | `DomainMapperTableHandler.cxx`, `TDefTableHandler.cxx` | `sw/source/core/layout/tabfrm.cxx` → `SwTabFrame::Format()` | `SwTableBox`, `SwFmtFrmSize` |
| **4C.1 断行** | `w:rPr/w:lang` (hyphenation) | — | `sw/source/core/layout/flowfrm.cxx` → `SwTextFrame::FormatLine()` | `SwTextSizeInfo`, `SwLineInfo` |
| **4D.1 分页** | `w:widowControl`, `w:keepNext`, `w:keepLines` | `PropertyMap.cxx` → `RES_PARATR_WIDOWS` | `sw/source/core/layout/pagechg.cxx` → `SwPageFrame::MakeAll()`, `flowfrm.cxx` → `SwTextFrame::WouldFit()` | `SwPageDesc`, `SvxWidowsItem` |
| **4D.2 显式分页符** | `w:br` (`w:type="page"`), `w:pageBreakBefore` | `sw/source/writerfilter/dmapper/DomainMapper_Impl.cxx` | `sw/source/core/layout/flowfrm.cxx` → `SwTextFrame::BreakLine()` | `SvxFormatBreakItem` |
| **4E. 对象定位** | `wp:anchor`, `wp:positionH/V`, `w:drawing` | `sw/source/writerfilter/dmapper/GraphicImport.cxx` | `sw/source/core/layout/fly.cxx`, `frmtool.cxx`, `anchoreddrawobject.cxx` | `SwFlyFrame`, `SwAnchoredObject`, `SwFmtHoriOrient` |

### 4.3 关键源码断点位置

在调试器中设置断点的推荐位置（以 GDB 为例）：

```gdb
# ── 段落行距计算 ──
break flowfrm.cxx:SwTextFrame::CalcLineSpace
condition 1 nLineHeight != expected_ms_value

# ── 段落上间距计算 ──
break flowfrm.cxx:SwTextFrame::CalcUpperSpace

# ── 表格格式化入口 ──
break tabfrm.cxx:SwTabFrame::MakeAll

# ── 表格列宽计算 ──
break tabfrm.cxx:SwTabFrame::Format

# ── 分页检查 ──
break pagechg.cxx:SwPageFrame::MakeAll

# ── 文本行格式化 ──
break flowfrm.cxx:SwTextFrame::FormatLine

# ── 字体度量获取 ──
break font.cxx:OutputDevice::GetTextWidth

# ── OOXML 属性导入 ──
break PropertyMap.cxx:PropertyMap::Insert
# 条件：仅当属性 ID 匹配关注的属性时中断
condition N nPropId == PROP_LINE_SPACING  # 需要先确认具体 PROP ID
```

**日志输出示例（在源码中临时插入）：**

```cpp
// 在 flowfrm.cxx 中，行距计算后添加调试输出
SAL_INFO("sw.layout.line",
    "CalcLineSpace: line=" << nLineNum
    << " height=" << aLineHeight
    << " ascent=" << nAscent
    << " descent=" << nDescent
    << " leading=" << nLeading
    << " frame=" << GetFrame().GetPosition());
```

验证流程：
1. 从差异报告中读取 MS 行高度值（例如 15.8pt）
2. 在 GDB 中运行 LO，命中断点后观察 `aLineHeight` 的值
3. 差值即为修复目标量

---

## 5. 源码修复工作流

### 5.1 复现环境搭建

**推荐环境：**

```bash
# 克隆 LibreOffice 源码
git clone https://git.libreoffice.org/core libo-core
cd libo-core

# 切换到你正在基于的开发分支 (通常 master 或特定版本 tag)
git checkout master

# 安装构建依赖 (Ubuntu/Debian)
sudo apt build-dep libreoffice
./autogen.sh --enable-debug --disable-ccache

# 或者使用不完全优化 + 调试符号
./autogen.sh \
  --enable-debug \
  --enable-symbols \
  --disable-optimized \
  --with-lang=all \
  --without-system-libs

# 编译 (首次全量编译耗时约 2-4 小时)
make -j$(nproc) build-nocheck
```

**快速迭代编译技巧（只编译相关模块）：**

```bash
# 只编译 sw (Writer) 模块
make -j$(nproc) sw

# 只编译 vcl (字体/渲染)
make -j$(nproc) vcl

# 只编译 writerfilter (OOXML/RTF 导入)
make -j$(nproc) writerfilter
```

**本地运行测试：**

```bash
# 无头 PDF 导出并计时
time SAL_DISABLE_OPENCL=1 \
     instdir/program/soffice \
     --headless --norestore \
     --convert-to pdf \
     --outdir /tmp/lo_test \
     /path/to/problematic.docx
```

### 5.2 从差异报告到源码定位的流程

```
差异报告 JSON
  │
  ├─ "metric": "Y_OFFSET", "delta": 2.4pt, "page": 3, "line_text": "Chapter 1..."
  │
  ├─ [Step 1] 确认差异类别
  │   垂直方向偏移 2.4pt → 属于 "4A.1 行距" 或 "4A.2 段间距"
  │
  ├─ [Step 2] 提取 OOXML 属性
  │   python ooxml_property_extractor.py --docx sample.docx --paragraphs 5
  │   → "spacing": {"line": "240", "lineRule": "auto", "before": "120"}
  │   (1.2× 行距, 段前 120 twips = 6pt)
  │
  ├─ [Step 3] 对照映射表 → 定位源文件
  │   → PropertyMap.cxx (导入) + flowfrm.cxx (布局计算)
  │
  ├─ [Step 4] 条件断点调试
  │   GDB → 观察 LO 内部计算值与 MS 期望值的差异
  │
  └─ [Step 5] 确定修复层级
      ├─ Level 1: OOXML 导入映射错误 → 修改 PropertyMap.cxx
      ├─ Level 2: 布局算法不一致 → 修改 flowfrm.cxx / tabfrm.cxx
      └─ Level 3: 需要新增兼容选项 → 修改 officecfg + sw/inc
```

### 5.3 常见修复模式

#### 模式 1：OOXML 导入属性映射修复

**场景：** 差异源于 LO 错误解析了 OOXML 属性值。

**示例（行距 "atLeast" 规则）：**

```cpp
// writerfilter/source/dmapper/PropertyMap.cxx (伪代码示意)
// 问题: MS Word 中 w:lineRule="atLeast" 的行为是:
//   - 如果行内文字高度 < w:line，使用 w:line
//   - 如果行内文字高度 > w:line，使用文字高度
// 但 LO 将其与 "exact" 混淆

// 修复方案: 在 sprm 处理中区分两者
case NS_ooxml::LN_CT_Spacing_line:
{
    OUString sLineRule = rSprm.getProperty("lineRule");
    sal_Int32 nLine = rSprm.getProperty("line").toInt32();
    if (sLineRule == "atLeast") {
        // 使用 SvxLineSpacingItem 的 MIN 模式
        // 而不是 EXACT 模式
        pPropSet->Put(SvxLineSpacingItem(
            convertTo100mm(nLine),
            SvxLineSpacingRule::MIN  // 注意: 不是 FIX
        ));
    }
}
```

#### 模式 2：布局计算修复

**场景：** 差异源于 LO 布局引擎的行距/间距计算公式与 MS Word 不同。

**示例（段间距合并规则）：**

```cpp
// sw/source/core/layout/flowfrm.cxx
// 问题: MS Word 对于相邻同一样式段落有 "Don't add space between
//       paragraphs of the same style" 选项, LO 不合并

// 修复:
SwTwips SwTextFrame::CalcUpperSpace(const SwBorderAttrs *pAttrs) const
{
    // ... existing code ...

    // 新增: 检查兼容性选项 "Collapse paragraph spacing"
    // (对应 OOXML compat 设置: autoSpaceLikeWord95)
    const SwDoc& rDoc = GetAttrSet()->GetDoc();
    if (rDoc.GetDocumentSettingManager()
            .getCompatibilityOptions()
            .bCollapseParagraphSpacing)
    {
        // 如果上一段落样式相同，使用 max(before_this, after_prev)
        // 而不是 before_this + after_prev
        nUpperSpace = std::max(nUpperSpace,
                               GetPrevParaAfterSpace());
    }
    return nUpperSpace;
}
```

#### 模式 3：新增兼容性选项

**场景：** 修复影响范围广，需要做成可配置的兼容性标志。

```cpp
// 1. 在 officecfg/registry/schema/org/openoffice/Office/Writer.xcs
//    中添加新的兼容性布尔属性:
/*
<prop oor:name="CollapseParagraphSpacingSameStyle" oor:type="xs:boolean">
    <info>
        <desc>When true, Writer collapses paragraph spacing between
        consecutive paragraphs of the same style (closer to MS Word behavior).
        </desc>
    </info>
    <value>true</value>   <!-- 默认趋近 Word -->
</prop>
*/

// 2. 在 sw/inc/IDocumentSettingAccess.hxx 中添加 getter:
bool get(DocumentSettingId::COLLAPSE_PARAGRAPH_SPACING_SAME_STYLE) const;

// 3. 在 docx 导入时根据 compat 设置启用:
// writerfilter/source/dmapper/SettingsTable.cxx
if (rCompatSettings.find("autoSpaceDE") != rCompatSettings.end()) {
    // 类似逻辑，映射到新的兼容性选项
}
```

### 5.4 补丁提交要求

每个补丁必须附带以下材料：

```
patchset/
├── 0001-fix-line-spacing-atleast-rule.patch
├── README.md                          # 修复说明
├── test_docs/
│   └── line-spacing-atleast.docx      # 最小复现文档
├── comparison/
│   ├── baseline_ms.pdf                # MS Word 基准
│   ├── before_fix_lo.pdf              # 修复前 LO 输出
│   ├── after_fix_lo.pdf               # 修复后 LO 输出
│   └── diff_heatmap.png               # 修复前差异图
├── geometry_data/
│   ├── before_diff.json               # 修复前坐标对比数据
│   └── after_diff.json                # 修复后坐标对比数据
└── unit_test/
    └── test_line_spacing_atleast.cxx   # 新增/修改的 CppUnit 测试
```

**commit message 规范：**

```
tdf#XXXXXX: sw: fix line spacing "atLeast" rule to match Word behavior

The OOXML w:lineRule="atLeast" was incorrectly mapped to
SvxLineSpacingRule::FIX in writerfilter/PropertyMap.cxx,
causing fixed line height instead of minimum line height.

Changed to use SvxLineSpacingRule::MIN and ensured that
when content exceeds the minimum line height, Writer
uses the content height, matching Word's behavior.

Added unit test in sw/qa/extras/layout/data/line-spacing-atleast.docx
and corresponding layout test in sw/qa/extras/layout/layout.cxx.

Change-Id: ...
Reviewed-on: https://gerrit.libreoffice.org/...
```

---

## 6. 自动化回归验证

### 6.1 测试框架架构

```
test_framework/
├── conftest.py                  # Pytest 配置和 fixtures
├── test_docs/                   # 测试文档集
│   ├── tc01_paragraph_spacing.docx
│   ├── tc02_line_spacing_exact.docx
│   ├── tc03_table_column_width.docx
│   ├── tc04_page_break_widow.docx
│   ├── tc05_image_wrapping.docx
│   └── tc06_justify_align.docx
├── baseline/                    # 预生成的 MS Word 几何数据（JSON）
│   ├── tc01_paragraph_spacing.json
│   ├── tc02_line_spacing_exact.json
│   └── ...
├── expected_tolerances.yaml     # 每个测试用例的允许容差
├── test_regression.py           # 主回归测试脚本
└── utils.py                     # 复用 PDF 提取和对比库
```

### 6.2 测试框架实现

```python
"""
test_regression.py — 基于 Pytest 的 LO Writer 布局回归测试

前提:
  1. 已通过 MS Word 生成 base PDF 并预提取几何数据为 JSON
  2. 编译好的 LO 位于环境变量 LO_INSTDIR 指向的路径
  3. 本脚本可以调用 LO 无头导出 PDF
"""

import pytest
import subprocess
import json
import tempfile
import os
from pathlib import Path
import yaml

# 复用第 3.2 节的提取器和对比引擎
from pdf_geometry_extractor import (
    PDFGeometryExtractor,
    GeometryDiffEngine,
    DiffReportGenerator
)

LO_INSTDIR = Path(os.environ.get("LO_INSTDIR", "/opt/libreoffice-devel"))
SOFFICE = LO_INSTDIR / "program" / "soffice"

TEST_DOCS_DIR = Path(__file__).parent / "test_docs"
BASELINE_DIR = Path(__file__).parent / "baseline"
REPORT_DIR = Path(__file__).parent / "reports"


def load_expected_tolerances():
    """加载每个测试用例的批准容差配置"""
    path = Path(__file__).parent / "expected_tolerances.yaml"
    if path.exists():
        with open(path) as f:
            return yaml.safe_load(f)
    return {}


def pdf_export(docx_path: Path, output_dir: Path) -> Path:
    """使用 LO 无头模式将 docx 转换为 PDF"""
    output_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(SOFFICE),
        "--headless", "--norestore", "--nofirststartwizard",
        "--convert-to", "pdf",
        "--outdir", str(output_dir),
        str(docx_path)
    ]
    env = os.environ.copy()
    env["SAL_DISABLE_OPENCL"] = "1"
    env["SAL_USE_VCLPLUGIN"] = "svp"

    result = subprocess.run(cmd, env=env, capture_output=True, text=True,
                            timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"PDF export failed: {result.stderr}")

    pdf_name = docx_path.stem + ".pdf"
    pdf_path = output_dir / pdf_name
    assert pdf_path.exists(), f"PDF not generated: {pdf_path}"
    return pdf_path


def load_baseline_geometry(docx_stem: str) -> dict:
    """加载预生成的 MS Word 基准几何数据"""
    baseline_file = BASELINE_DIR / f"{docx_stem}.json"
    if not baseline_file.exists():
        pytest.skip(f"No baseline geometry data for {docx_stem}")
    with open(baseline_file) as f:
        return json.load(f)


class TestLayoutRegression:
    """布局回归测试集合"""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        """每个测试用例独立的临时输出目录"""
        self.output_dir = tmp_path / "output"
        self.output_dir.mkdir()
        self.report_dir = REPORT_DIR
        self.report_dir.mkdir(parents=True, exist_ok=True)

    @pytest.mark.parametrize("docx_file", [
        p for p in sorted(TEST_DOCS_DIR.glob("tc*.docx"))
    ])
    def test_layout_consistency(self, docx_file: Path):
        """主测试：验证 LO 与 MS Word 的布局一致性"""
        name = docx_file.stem

        # 0. 加载预期容差
        tolerances = load_expected_tolerances()
        allowed_diffs = tolerances.get(name, {})
        global_tolerance = allowed_diffs.get("global_tolerance_pt", 0.5)
        max_allowed_critical = allowed_diffs.get("max_critical_diffs", 0)
        max_allowed_high = allowed_diffs.get("max_high_diffs", 3)

        # 1. LO 导出 PDF
        lo_pdf = pdf_export(docx_file, self.output_dir)

        # 2. 提取 LO PDF 的几何数据
        lo_extractor = PDFGeometryExtractor(str(lo_pdf), label="LO")
        lo_data = lo_extractor.extract_all()

        # 3. 加载基准几何数据
        baseline_data = load_baseline_geometry(name)

        # 4. 对比
        engine = GeometryDiffEngine(
            PDFGeometryExtractor.__new__(PDFGeometryExtractor),
            lo_extractor,
            tolerance_pt=global_tolerance
        )
        # 注意: 这里需要修改对比引擎以支持直接从 JSON 数据对比
        # 实际实现时，可在 GeometryDiffEngine 中添加 from_dict() 方法
        diffs = engine.compare_all_pages()

        # 5. 断言
        sev_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for d in diffs:
            sev = d.get("severity", "LOW")
            sev_counts[sev] = sev_counts.get(sev, 0) + 1

        # 生成报告（无论通过与否，都输出以便调试）
        DiffReportGenerator.to_json(diffs,
            str(self.report_dir / f"{name}_result.json"))

        # 断言关键差异数量在允许范围内
        assert sev_counts["CRITICAL"] <= max_allowed_critical, \
            f"{name}: {sev_counts['CRITICAL']} CRITICAL diffs exceed " \
            f"allowed {max_allowed_critical}"
        assert sev_counts["HIGH"] <= max_allowed_high, \
            f"{name}: {sev_counts['HIGH']} HIGH diffs exceed " \
            f"allowed {max_allowed_high}"

        lo_extractor.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
```

### 6.3 容差配置文件

```yaml
# expected_tolerances.yaml — 每个测试用例的公差配置

tc01_paragraph_spacing:
  description: "段落间距: 段前/段后、SameStyle 合并"
  global_tolerance_pt: 0.5
  max_critical_diffs: 0
  max_high_diffs: 0  # 所有 HIGH 差异均视为回归

tc02_line_spacing_exact:
  description: "行距: Exactly 15pt / Multiple 1.15 / AtLeast 12pt"
  global_tolerance_pt: 0.5
  max_critical_diffs: 0
  max_high_diffs: 2  # 允许少量 1-2pt 范围内的差异

tc03_table_column_width:
  description: "表格列宽: 百分比宽度 / 固定宽度 / 自动调整"
  global_tolerance_pt: 0.5
  max_critical_diffs: 0
  max_high_diffs: 5  # 表格列宽允许更多微小差异

tc04_page_break_widow:
  description: "分页: widow/orphan control / keepLines"
  global_tolerance_pt: 0.5
  max_critical_diffs: 0   # 分页差异直接影响页数
  max_high_diffs: 0

tc05_image_wrapping:
  description: "图文环绕: tight/square/none/topAndBottom"
  global_tolerance_pt: 1.0  # 图片定位容忍稍大
  max_critical_diffs: 0
  max_high_diffs: 10

tc06_justify_align:
  description: "对齐: Justify with last-line-left"
  global_tolerance_pt: 0.5
  max_critical_diffs: 0
  max_high_diffs: 3
```

### 6.4 集成到 CI 流水线

```bash
#!/bin/bash
# run_layout_regression.sh — 在 CI 中运行布局回归测试

set -e

LO_INSTDIR="${LO_INSTDIR:-$(pwd)/instdir}"
export LO_INSTDIR

# 1. 确保 LO 二进制可用
if [ ! -f "$LO_INSTDIR/program/soffice" ]; then
    echo "ERROR: soffice not found at $LO_INSTDIR/program/soffice"
    exit 1
fi

# 2. 运行布局回归测试
cd test_framework

python -m pytest test_regression.py \
    --junitxml=../layout_regression_results.xml \
    --html=../layout_regression_report.html \
    --self-contained-html \
    -v \
    --timeout=300

# 3. 保存差异报告作为 CI artifacts
# 在 Jenkins/GitLab CI 中直接归档 reports/ 目录
```

**GitHub Actions 片段：**

```yaml
- name: Run Layout Regression Tests
  run: |
    export LO_INSTDIR=${{ github.workspace }}/instdir
    cd test_framework
    python -m pytest test_regression.py \
      --junitxml=layout_results.xml -v

- name: Upload Diff Reports
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: layout-diff-reports
    path: test_framework/reports/
```

---

## 7. 实施里程碑

### 7.1 总体时间线

```
Phase 1          Phase 2           Phase 3                   Phase 4
(2 weeks)        (2 weeks)         (6-8 weeks)              (ongoing)
┌──────────┐    ┌──────────┐     ┌──────────────────┐     ┌──────────────┐
│ 工具链    │───▶│ 差异跑图  │────▶│ 逐类修复          │────▶│ CI 集成      │
│ 搭建      │    │ 分类      │     │ (字体→行距→表格   │     │ 持续回归     │
│           │    │           │     │   →分页→对象)     │     │              │
└──────────┘    └──────────┘     └──────────────────┘     └──────────────┘
```

### 7.2 各阶段详细任务

#### 第一阶段：对比工具链和差异报告生成器（预计 2 周）

| 任务 | 产出 | 验证标准 |
|------|------|---------|
| 1.1 搭建 MS Word PDF 生成环境 | 可复用的 `export_ms_pdf.ps1` 脚本 | 能稳定输出带文本层的 PDF |
| 1.2 搭建 LO headless PDF 生成环境 | LO 编译脚本 + `export_lo_pdf.sh` | 无头导出 PDF 成功，无字体警告 |
| 1.3 字体一致性验证 | 字体度量对比检查脚本 | OS/2 表度量在两环境完全一致 |
| 1.4 实现 `PDFGeometryExtractor` | Python 模块 | 正确提取所有页面的字符/行/块 bbox |
| 1.5 实现 `GeometryDiffEngine` | 对比引擎 | 行对齐算法正确，差异检测准确 |
| 1.6 实现报告生成器 | JSON / CSV / HTML 三种格式 | 报告可读、包含分类统计 |
| 1.7 Shell 批量脚本集成 | `run_all.sh` 端到端脚本 | 一键完成从 docx → PDF → 对比 → 报告 |

#### 第二阶段：差异跑图与分类（预计 2 周）

| 任务 | 产出 | 验证标准 |
|------|------|---------|
| 2.1 建立标准测试文档集 | 15-30 个 `.docx`，覆盖段落/表格/图片/分页等 | 每个文档手动在 MS Word 中确认渲染正确 |
| 2.2 批量跑出全部差异 | 全套差异报告 JSON | 所有文档的几何差异均有记录 |
| 2.3 差异分类与去重 | 按第 4 章分类树归类的差异表 | 每个差异项有类别标签和估计根因 |
| 2.4 优先级排序 | 按影响面和严重度排序的修复清单 | 高频差异优先，字体度量问题排第一 |

#### 第三阶段：逐类修复（预计 6-8 周）

按优先级顺序：

| 子阶段 | 范围 | 预计工期 | 关键源文件 |
|--------|------|---------|-----------|
| 3.1 字体度量 | 字符宽度、字体 fallback、字体度量计算 | 2 周 | `vcl/source/outdev/font.cxx`, `text.cxx` |
| 3.2 段落行距 | 行距规则 (auto/exact/atLeast)、段间距合并 | 2 周 | `PropertyMap.cxx`, `flowfrm.cxx` |
| 3.3 表格布局 | 列宽计算、行高 atLeast、表格宽度缩放 | 1.5 周 | `tabfrm.cxx`, `DomainMapperTableHandler.cxx` |
| 3.4 分页逻辑 | widow/orphan、keepNext/Lines、表格跨页 | 1 周 | `pagechg.cxx`, `flowfrm.cxx` |
| 3.5 对象定位 | 图文环绕边距、锚定偏移 | 1 周 | `fly.cxx`, `frmtool.cxx`, `anchoreddrawobject.cxx` |

每个子阶段的标准工作流：

1. 提取该类别下所有差异文档的 OOXML 属性
2. 在 LO 源码中设置条件断点，观察内部计算值
3. 定位根因（导入层 vs 布局层）
4. 实施修复并重新编译
5. 运行该类别下的几何对比验证差异减少
6. 运行**全部**回归测试确认无新引入的差异
7. 提交补丁（附带完整的最小复现文档和对比数据）

#### 第四阶段：CI 集成与持续回归（持续进行）

| 任务 | 产出 | 验证标准 |
|------|------|---------|
| 4.1 将测试框架接入 GitHub Actions / Jenkins | `.github/workflows/layout-regression.yml` | 每次 PR 自动运行布局测试 |
| 4.2 建立 baseline JSON 仓库 | 版本化的几何基准数据 | 与 LO 版本对应，可追溯 |
| 4.3 制定差异阈值策略 | 各测试用例的 `expected_tolerances.yaml` | 临界差异零容忍，微小差异逐年收紧 |
| 4.4 建立回归告警机制 | 邮件/IM 通知 | CRITICAL 差异出现时自动通知开发者 |

---

## 附录 A：开发环境快速参考

```bash
# Ubuntu 22.04/24.04 构建依赖一键安装
sudo apt install -y \
    git build-essential gdb ccache \
    python3 python3-pip python3-venv \
    libfontconfig1-dev libfreetype6-dev \
    default-jdk libxml2-dev libxslt1-dev \
    libcups2-dev libcairo2-dev libpango1.0-dev \
    libnss3-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev

# Python 依赖
pip install pymupdf fonttools lxml pyyaml pillow

# 编译设置（调试版本）
cd /path/to/libo-core
./autogen.sh --enable-debug --enable-symbols --disable-optimized
make -j$(nproc) build-nocheck  # 首次全量编译

# 增量编译（仅修改了 sw 模块）
make -j$(nproc) sw

# 运行单个 layout 测试
cd sw && make -sr CppunitTest_sw_layoutwriter

# 在 GDB 中运行 LO 无头导出
gdb --args instdir/program/soffice.bin --headless --convert-to pdf test.docx
```

## 附录 B：常用 OOXML 属性速查

| OOXML 元素/属性 | 含义 | 单位 | Writer 内部属性 ID |
|-----------------|------|------|-------------------|
| `w:spacing/@w:before` | 段前间距 | twips (1/20 pt) | `RES_UL_SPACE` |
| `w:spacing/@w:after` | 段后间距 | twips | `RES_UL_SPACE` |
| `w:spacing/@w:line` | 行距值 | 240 = 1× (auto), twips (exact/atLeast) | `RES_LR_SPACE` |
| `w:spacing/@w:lineRule` | 行距规则 | auto/exact/atLeast | — |
| `w:ind/@w:left` | 左缩进 | twips | `RES_MARGIN_LEFT` |
| `w:ind/@w:firstLine` | 首行缩进 | twips | `RES_MARGIN_FIRSTLINE` |
| `w:jc/@w:val` | 对齐方式 | left/center/right/both/distribute | `RES_PARATR_ADJUST` |
| `w:rPr/w:sz` | 字号 | half-points (1/2 pt) | `RES_CHRATR_FONTSIZE` |
| `w:rPr/w:spacing` | 字符间距 | twips | `RES_CHRATR_KERNING` |
| `w:trHeight/@w:val` | 表格行高 | twips | — |
| `w:trHeight/@w:hRule` | 行高规则 | auto/atLeast/exact | — |
| `w:tblGrid/w:gridCol/@w:w` | 列宽 | twips | — |
| `w:widowControl` | 孤行控制 | on/off | `RES_PARATR_WIDOWS` |

## 附录 C：常见问题排查

| 症状 | 可能原因 | 排查方法 |
|------|---------|---------|
| 整个文档的 PDF 页数不同 | 字体度量不一致 或 行距计算差异 | 先用 `fc-match` 检查两平台字体，再用 fontTools 比对 OS/2 表 |
| 每行末尾的换行位置不同 | Justify 对齐的字间距分配算法不同 | 检查 `OutputDevice::GetTextWidth()` 返回值和断行位置 |
| 表格整体宽度偏大/偏小 | `w:tblGrid` 百分比与绝对宽度转换规则不同 | 检查 `DomainMapperTableHandler` 中列宽计算，确认 `w:tblW` 的 type 属性 (auto/pct/dxa) |
| 图片位置整体偏移 | 锚定参照物（段落/页边距/页面）的理解不同 | 检查 `GraphicImport::handlePosition()` 中的 `positionH/V` relativeFrom |
| 段间距全部为 0 | LO 默认关闭了段前/段后间距 | 检查 Normal 样式模板的默认值，或 `AddParaSpacingToTableCells` 兼容设置 |
| 修复后引入新回归 | 修改影响了共享的布局代码路径 | 运行**全套**测试文档集，对比所有文档的前后差异数量 |
