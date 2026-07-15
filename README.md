# Layout Diff — LibreOffice Writer 与 MS Word DOCX 布局一致性对比工具集

本目录包含完整的技术规范文档及其配套工具代码，用于通过对比 MS Word 与 LibreOffice Writer 对同一 docx 文件的 PDF 渲染输出，精确定位布局差异，进而指导 LibreOffice 源码修复。

## 目录结构

```
layout_diff/
├── layout-diff-spec.md          # 完整技术规范文档 (63KB)
│
├── requirements.txt             # Python 依赖清单
│
├── build/                       # 重编 LO 与 PDF 再生脚本 (Windows)
│   ├── build_lo.bat             # 重编 LibreOffice 模块
│   └── regenerate.bat           # 重编后生成 LO PDF + 运行几何对比
│
├── scripts/                     # Shell/PowerShell 脚本
│   ├── batch_diff.sh            # 批量像素级 PDF 对比 (diff-pdf + ImageMagick)
│   ├── run_geometry_compare.sh  # 批量几何坐标对比
│   ├── export_lo_pdf.sh         # LO 无头 PDF 导出
│   ├── export_ms_pdf.ps1        # MS Word COM 自动化 PDF 导出 (Windows)
│   └── verify_fonts.py          # 字体度量一致性验证 (fontTools)
│
├── src/                         # Python 核心工具库
│   ├── pdf_geometry_extractor.py # PDF 几何提取 + 对比引擎 + 报告生成
│   └── ooxml_property_extractor.py # OOXML 属性提取器
│
├── tests/                       # 测试文档、基准 PDF 与报告
│   ├── test_regression.py       # Pytest 布局回归测试
│   ├── expected_tolerances.yaml # 测试用例的容差配置
│   ├── test_docs/               # 测试文档集 (.docx)
│   │   └── tc01_sample.docx     #   示例：综合样张
│   ├── baseline/                # 基准PDF (MS Word 导出)
│   │   └── tc01_sample_ms.pdf   #   对应的 MS Word 基准 PDF
│   ├── lo_pdf/                  # 待测 PDF (LO Writer 导出)
│   │   └── tc01_sample.pdf      #   对应的 LO 导出 PDF
│   └── reports/                 # 差异报告 (自动生成)
│       ├── tc01_sample.json     #   JSON 格式详情
│       ├── tc01_sample.csv      #   CSV 表
│       └── tc01_sample.html     #   HTML 可视化
│
└── ci/                          # CI 集成
    ├── run_layout_regression.sh # CI 回归测试启动脚本
    └── layout-regression.yml    # GitHub Actions workflow 模板
```

## 快速开始

### 0. 重编 LibreOffice + 再生 PDF + 对比（完整工作流）

```batch
rem 重编 Writer 相关模块 (sw writerfilter vcl oox)
build\build_lo.bat

rem 修改源码后，一键重新生成 LO PDF 并运行几何对比
build\regenerate.bat
```

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 字体一致性检查

```bash
python scripts/verify_fonts.py
```

### 3. 生成基准 PDF (MS Word → 仅在 Windows)

```powershell
powershell -File scripts/export_ms_pdf.ps1 -InputPath tests/test_docs/tc01_sample.docx -OutputPath tests/baseline/tc01_sample_ms.pdf
```

### 4. 生成待测 PDF (LibreOffice)

```bash
soffice --headless --convert-to pdf --outdir tests/lo_pdf/ tests/test_docs/tc01_sample.docx
```

### 5. 几何坐标对比

```bash
python src/pdf_geometry_extractor.py \
    --baseline tests/baseline/tc01_sample_ms.pdf \
    --candidate tests/lo_pdf/tc01_sample.pdf \
    --tolerance 0.5 \
    --output tests/reports/tc01_sample
# 生成: tc01_sample.json, tc01_sample.csv, tc01_sample.html
```

### 6. 运行回归测试 (Pytest)

```bash
export LO_INSTDIR=/path/to/libo-core/instdir
cd tests
python -m pytest test_regression.py -v
```

### 7. 批量运行

```bash
bash scripts/run_geometry_compare.sh ./tests/test_docs/
```

## 规范文档

详见 [layout-diff-spec.md](layout-diff-spec.md)，包含：

- 第 1 章：目标与范围
- 第 2 章：差异获取与基准制备（PDF 生成 + 字体一致性）
- 第 3 章：多层级对比工具链（像素对比 + 坐标提取 + OOXML 属性对比）
- 第 4 章：差异分类与根因映射（分类树 + 源码模块映射表）
- 第 5 章：源码修复工作流（调试 + 修复模式 + 补丁规范）
- 第 6 章：自动化回归验证（Pytest + CI 集成）
- 第 7 章：实施里程碑
- 附录 A-C：开发环境参考、OOXML 属性速查表、排查指南
