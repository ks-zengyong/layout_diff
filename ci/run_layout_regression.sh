#!/bin/bash
# run_layout_regression.sh — 在 CI 中运行布局回归测试
#
# 环境变量:
#   LO_INSTDIR — LibreOffice 安装目录 (默认: $PWD/../libo-core/instdir)
#
# 用法: 从 layout_diff/tests/ 目录运行
#   cd tests && ../ci/run_layout_regression.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
TEST_DIR="$PROJECT_DIR/tests"

LO_INSTDIR="${LO_INSTDIR:-$PROJECT_DIR/../libo-core/instdir}"
export LO_INSTDIR

echo "=== Layout Regression CI Runner ==="
echo "LO_INSTDIR: $LO_INSTDIR"
echo "Test dir:   $TEST_DIR"

# 1. 确保 LO 二进制可用
if [ ! -f "$LO_INSTDIR/program/soffice" ]; then
    echo "ERROR: soffice not found at $LO_INSTDIR/program/soffice"
    exit 1
fi

LO_VERSION=$("$LO_INSTDIR/program/soffice" --version 2>/dev/null || echo "unknown")
echo "LO version: $LO_VERSION"

# 2. 确保 Python 依赖
python3 -c "import fitz, yaml, lxml" 2>/dev/null || {
    echo "Installing Python dependencies..."
    pip install pymupdf pyyaml lxml
}

# 3. 创建输出目录
mkdir -p "$TEST_DIR/reports"

# 4. 运行布局回归测试
cd "$TEST_DIR"

python3 -m pytest test_regression.py \
    --junitxml="$TEST_DIR/reports/layout_regression_results.xml" \
    --html="$TEST_DIR/reports/layout_regression_report.html" \
    --self-contained-html \
    -v \
    --timeout=300 \
    "$@"

EXIT_CODE=$?

echo ""
echo "=== Regression test exit code: $EXIT_CODE ==="
echo "Reports: $TEST_DIR/reports/"
exit $EXIT_CODE
