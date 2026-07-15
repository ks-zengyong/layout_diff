"""
test_regression.py — 基于 Pytest 的 LO Writer 布局回归测试

前提:
  1. 已通过 MS Word 生成 base PDF 并预提取几何数据为 JSON
  2. 编译好的 LO 位于环境变量 LO_INSTDIR 指向的路径
  3. 本脚本可以调用 LO 无头导出 PDF

用法:
    LO_INSTDIR=/opt/libreoffice-devel python -m pytest test_regression.py -v
"""

import os
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List

import pytest
import yaml

# 从 src 目录导入核心模块
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pdf_geometry_extractor import (
    PDFGeometryExtractor,
    GeometryDiffEngine,
    DiffReportGenerator,
)

# ── 路径配置 ──────────────────────────────────────────────────────────────

LO_INSTDIR = Path(os.environ.get("LO_INSTDIR", "/opt/libreoffice-devel"))
SOFFICE = LO_INSTDIR / "program" / "soffice"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEST_DOCS_DIR = PROJECT_ROOT / "tests" / "test_docs"
BASELINE_DIR = PROJECT_ROOT / "tests" / "baseline"
REPORT_DIR = PROJECT_ROOT / "tests" / "reports"
TOLERANCE_FILE = PROJECT_ROOT / "tests" / "expected_tolerances.yaml"


# ── 辅助函数 ──────────────────────────────────────────────────────────────

def load_expected_tolerances() -> Dict:
    """加载每个测试用例的批准容差配置"""
    if TOLERANCE_FILE.exists():
        with open(TOLERANCE_FILE) as f:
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


# ── 测试集合 ──────────────────────────────────────────────────────────────

class TestLayoutRegression:
    """布局回归测试集合"""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        """每个测试用例独立的临时输出目录"""
        self.output_dir = tmp_path / "output"
        self.output_dir.mkdir()
        REPORT_DIR.mkdir(parents=True, exist_ok=True)

    @pytest.mark.parametrize("docx_file", sorted(
        Path(d).glob("tc*.docx") if (d := str(TEST_DOCS_DIR)) and
        Path(d).exists() else []
    ) if TEST_DOCS_DIR.exists() else [])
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

        # 3. 加载预生成的 MS Word 基准 PDF 提取数据
        baseline_pdf = BASELINE_DIR / f"{name}_ms.pdf"
        if not baseline_pdf.exists():
            pytest.skip(f"No baseline PDF for {name}")

        baseline_ext = PDFGeometryExtractor(str(baseline_pdf), label="MS_Word")

        # 4. 对比
        engine = GeometryDiffEngine(baseline_ext, lo_extractor,
                                     tolerance_pt=global_tolerance)
        diffs = engine.compare_all_pages()

        # 5. 断言
        sev_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for d in diffs:
            sev = d.get("severity", "LOW")
            sev_counts[sev] = sev_counts.get(sev, 0) + 1

        # 生成报告（无论通过与否，都输出以便调试）
        DiffReportGenerator.to_json(diffs,
            str(REPORT_DIR / f"{name}_result.json"))

        # 断言关键差异数量在允许范围内
        assert sev_counts["CRITICAL"] <= max_allowed_critical, \
            f"{name}: {sev_counts['CRITICAL']} CRITICAL diffs exceed " \
            f"allowed {max_allowed_critical}"
        assert sev_counts["HIGH"] <= max_allowed_high, \
            f"{name}: {sev_counts['HIGH']} HIGH diffs exceed " \
            f"allowed {max_allowed_high}"

        baseline_ext.close()
        lo_extractor.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
