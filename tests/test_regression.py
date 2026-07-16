"""
test_regression.py — 基于 Pytest 的 LO Writer 布局回归测试

前提:
  1. 已通过 MS Word 生成 baseline PDF
  2. 编译好的 LO 位于环境变量 LO_INSTDIR
  3. 本脚本可调用 LO 无头导出 PDF

用法:
    LO_INSTDIR=... python -m pytest test_regression.py -v
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import Dict

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pdf_geometry_extractor import (
    PDFGeometryExtractor,
    GeometryDiffEngine,
    DiffReportGenerator,
)

LO_INSTDIR = Path(os.environ.get("LO_INSTDIR", "/opt/libreoffice-devel"))
_soffice_name = "soffice.exe" if os.name == "nt" else "soffice"
SOFFICE = LO_INSTDIR / "program" / _soffice_name

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEST_DOCS_DIR = PROJECT_ROOT / "tests" / "test_docs"
BASELINE_DIR = PROJECT_ROOT / "tests" / "baseline"
REPORT_DIR = PROJECT_ROOT / "tests" / "reports"
TOLERANCE_FILE = PROJECT_ROOT / "tests" / "expected_tolerances.yaml"


def load_expected_tolerances() -> Dict:
    if TOLERANCE_FILE.exists():
        with open(TOLERANCE_FILE, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def pdf_export(docx_path: Path, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    if not SOFFICE.exists():
        pytest.skip(f"soffice not found: {SOFFICE}")
    cmd = [
        str(SOFFICE),
        "--headless", "--norestore", "--nofirststartwizard",
        "--convert-to", "pdf",
        "--outdir", str(output_dir),
        str(docx_path),
    ]
    env = os.environ.copy()
    env["SAL_DISABLE_OPENCL"] = "1"
    env["SAL_USE_VCLPLUGIN"] = "svp"

    result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"PDF export failed: {result.stderr}")

    pdf_path = output_dir / (docx_path.stem + ".pdf")
    assert pdf_path.exists(), f"PDF not generated: {pdf_path}"
    return pdf_path


class TestLayoutRegression:
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.output_dir = tmp_path / "output"
        self.output_dir.mkdir()
        REPORT_DIR.mkdir(parents=True, exist_ok=True)

    @pytest.mark.parametrize(
        "docx_file",
        sorted(TEST_DOCS_DIR.glob("tc*.docx")) if TEST_DOCS_DIR.exists() else [],
    )
    def test_layout_consistency(self, docx_file: Path):
        name = docx_file.stem
        tolerances = load_expected_tolerances()
        allowed = tolerances.get(name, {})
        global_tolerance = allowed.get("global_tolerance_pt", 0.5)
        max_allowed_critical = allowed.get("max_critical_diffs", 0)
        max_allowed_high = allowed.get("max_high_diffs", 3)

        lo_pdf = pdf_export(docx_file, self.output_dir)
        lo_extractor = PDFGeometryExtractor(str(lo_pdf), label="LO")

        baseline_pdf = BASELINE_DIR / f"{name}_ms.pdf"
        if not baseline_pdf.exists():
            pytest.skip(f"No baseline PDF for {name}")

        baseline_ext = PDFGeometryExtractor(str(baseline_pdf), label="MS_Word")
        engine = GeometryDiffEngine(
            baseline_ext, lo_extractor,
            tolerance_pt=global_tolerance,
            docx_path=str(docx_file),
        )
        report = engine.compare_structured()
        DiffReportGenerator.to_json(report, str(REPORT_DIR / f"{name}_result.json"))

        sev = report.to_dict()["global_summary"]["severity"]
        assert sev.get("CRITICAL", 0) <= max_allowed_critical, (
            f"{name}: {sev.get('CRITICAL')} CRITICAL diffs exceed "
            f"allowed {max_allowed_critical}"
        )
        assert sev.get("HIGH", 0) <= max_allowed_high, (
            f"{name}: {sev.get('HIGH')} HIGH diffs exceed allowed {max_allowed_high}"
        )

        baseline_ext.close()
        lo_extractor.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
